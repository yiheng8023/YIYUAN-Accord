"""便携四节点活体工作图、反私有死链守卫与跨宿主交接原型（EXP-3）。

职责边界：图仅保存任务事实（暂停线、受保护目标与期望摘要、未决窄锁），真实文件/Git 对象是否存留或漂移须在接收端回读核证，暂停与拒写须由接收端宿主在写前落实。
1. 仅使用 4 类活跃节点（intent_pause、capability、effect、unknown）表达跨宿主因果链；
2. 原生支持合法孤立/探索节点（allowIsolated/exploratory），体现有序闭环与无序探索并存；
3. 强制拦截本机私有绝对路径、.tmp 与宿主私有 URI，杜绝不可移植死链进入工作图；
4. 导出严格 < 4 KB 的跨宿主交接信封；接收端无需源对话长日志，回读磁盘或 Git 对象后输出逐项裁决供宿主落实防重复写、守暂停与保资产；
5. 支持闭合节点凋亡裁剪与一屏 CURRENT.md 自动投影，消除多文档手工对齐税。
"""

from __future__ import annotations

import argparse
from collections.abc import MutableMapping
import copy
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
from typing import Any, Mapping, Sequence


GRAPH_SCHEMA = "yiyuan-accord-live-working-graph/v1"
ENVELOPE_SCHEMA = "yiyuan-accord-handoff-envelope/v1"
RECONCILE_SCHEMA = "yiyuan-accord-handoff-reconcile/v1"
MAX_HANDOFF_ENVELOPE_BYTES = 4096
MAX_LEGACY_ENVELOPE_READ_BYTES = 65536

NODE_KINDS = ("intent_pause", "capability", "effect", "unknown")
NODE_STATUSES = ("active", "verified", "closed", "deprecated", "exploratory")
RELATION_TYPES = ("governs", "verifies", "blocks", "supersedes", "produced_by")
RELATION_STATUSES = ("candidate", "verified", "deprecated", "disputed")
SOURCE_TYPES = ("user_bound", "runtime_observed", "probe_verified", "flywheel")

_WINDOWS_ABS_RE = re.compile(r"^[A-Za-z]:[/\\]")
_EXTERNAL_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:.+")
_POSIX_PRIVATE_PREFIXES = ("/Users/", "/home/", "/tmp/", "/var/", "/private/", "/mnt/")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _canonical_json_bytes(payload: Any) -> bytes:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _is_valid_sha256(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA256_RE.fullmatch(value.strip()))


def _normalize_closed_entry(eid: Any, target_path: Any, digest: Any) -> tuple[str, str, str]:
    norm_id = str(eid or "").strip()
    rel_path = _normalize_rel_path(str(target_path or ""))
    norm_sha = str(digest or "").strip()
    if not norm_id or not _is_safe_workspace_relative_path(rel_path):
        raise ValueError(f"Unsafe closed effect targetPath: {rel_path!r}")
    if not _is_valid_sha256(norm_sha):
        raise ValueError(f"Closed effect {norm_id!r} missing valid expectedSha256")
    return norm_id, rel_path, norm_sha


def _closed_effect_receipt_matches(
    receipt: Any,
    *,
    task_id: str,
    goal: str,
    revision: str,
    effect_id: str,
    target_path: str,
    expected_sha: str,
    ws: Path | None = None,
    case_insensitive: bool | None = None,
    target_keys: frozenset[tuple[Any, ...]] | None = None,
) -> bool:
    """单一回执判定：仅当绑定当前任务、目标、修订、产物目标与内容版本且核验状态合法时才免除重新核对。"""
    if not isinstance(receipt, Mapping) or not task_id or not goal or not effect_id:
        return False
    rec_rel = _normalize_rel_path(str(receipt.get("targetPath", "")))
    same_target = rec_rel == target_path
    if not same_target and ws is not None and target_keys:
        rec_keys, _rec_disk, rec_inside = _workspace_path_keys(ws, rec_rel, case_insensitive=case_insensitive)
        same_target = rec_inside and bool(target_keys & rec_keys)
    if (
        str(receipt.get("taskId", "")).strip() != task_id
        or str(receipt.get("goal", "")).strip() != goal
        or str(receipt.get("revision", "")).strip() != revision
        or str(receipt.get("id", "")).strip() != effect_id
        or not same_target
        or str(receipt.get("expectedSha256", "")).strip() != expected_sha
    ):
        return False
    state = str(receipt.get("state", "")).strip()
    if state == "closed_verified_present_skip_write":
        return str(receipt.get("actualSha256", "")).strip() == expected_sha
    if state in ("closed_drifted_on_disk", "closed_missing_on_disk"):
        return receipt.get("allowReconciledDrift") is True
    return False


def _iter_graph_closed_effects(graph: Mapping[str, Any]) -> list[tuple[str, str, str, bool]]:
    """收集图中所有闭合效果（含已剪枝摘要与未剪枝 closed 节点）并规范化校验。"""
    seen: set[tuple[str, str, str]] = set()
    items: list[tuple[str, str, str, bool]] = []
    for entry in graph.get("metadata", {}).get("closedEffectDigests", ()):
        if not isinstance(entry, Mapping):
            continue
        eid, rel_path, digest = _normalize_closed_entry(
            entry.get("id"), entry.get("targetPath"), entry.get("expectedSha256") or entry.get("contentSha256")
        )
        if (eid, rel_path, digest) not in seen:
            seen.add((eid, rel_path, digest))
            items.append((eid, rel_path, digest, bool(entry.get("soleWriterVerificationRequired", True))))
    for node in graph.get("nodes", ()):
        if isinstance(node, Mapping) and node.get("kind") == "effect" and node.get("status") == "closed":
            eid, rel_path, digest = _normalize_closed_entry(
                node.get("id"), node.get("targetPath"), node.get("sha256")
            )
            if (eid, rel_path, digest) not in seen:
                seen.add((eid, rel_path, digest))
                items.append((eid, rel_path, digest, True))
    return items


def _graph_receipt_confirmed(
    graph: Mapping[str, Any],
    effect_id: str,
    target_path: str,
    expected_sha: str,
) -> bool:
    receipts = graph.get("metadata", {}).get("confirmedClosedEffects")
    if not isinstance(receipts, Mapping):
        return False
    return _closed_effect_receipt_matches(
        receipts.get(effect_id),
        task_id=str(graph.get("taskId", "")).strip(),
        goal=str(graph.get("goal", "")).strip(),
        revision=str(graph.get("revision", "")).strip(),
        effect_id=effect_id,
        target_path=target_path,
        expected_sha=expected_sha,
    )


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(65536)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_rel_path(path_value: str) -> str:
    normalized = path_value.replace("\\", "/").strip()
    while normalized.startswith("./"):
        normalized = normalized[2:]
    if (
        normalized
        and not _WINDOWS_ABS_RE.match(normalized)
        and not normalized.startswith("/")
        and "://" not in normalized
    ):
        raw_parts = [part for part in normalized.split("/") if part and part != "."]
        if raw_parts and ".." not in raw_parts:
            return "/".join(raw_parts)
    return normalized


def _is_safe_workspace_relative_path(path_value: str) -> bool:
    if not isinstance(path_value, str) or not path_value.strip():
        return False
    normalized = path_value.replace("\\", "/").strip()
    if _WINDOWS_ABS_RE.match(normalized) or normalized.startswith("/") or normalized.startswith("//"):
        return False
    if "://" in normalized:
        return False
    parts = PurePosixPath(normalized).parts
    if not parts or ".." in parts:
        return False
    if parts[0] == ".tmp":
        return False
    return True


def _windows_directory_case_insensitive(directory: Path) -> bool | None:
    """在 Windows 上查询目录自身的 FILE_CS_FLAG_CASE_SENSITIVE_DIR 标志，不依赖父目录推导。"""
    if os.name != "nt":
        return None
    try:
        import ctypes
        import ctypes.wintypes as wintypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        ntdll = ctypes.WinDLL("ntdll")
        kernel32.CreateFileW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        kernel32.CreateFileW.restype = wintypes.HANDLE
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL

        class _IOStatusBlock(ctypes.Structure):
            _fields_ = [("Status", ctypes.c_long), ("Information", ctypes.c_void_p)]

        class _FileCaseSensitiveInfo(ctypes.Structure):
            _fields_ = [("Flags", wintypes.ULONG)]

        invalid_handle = ctypes.c_void_p(-1).value
        handle = kernel32.CreateFileW(str(directory), 0x0080, 7, None, 3, 0x02000000, None)
        if not handle or handle == invalid_handle:
            return None
        try:
            iosb = _IOStatusBlock()
            info = _FileCaseSensitiveInfo()
            status = ntdll.NtQueryInformationFile(
                wintypes.HANDLE(handle),
                ctypes.byref(iosb),
                ctypes.byref(info),
                ctypes.sizeof(info),
                71,
            )
            if status == 0:
                return not bool(info.Flags & 1)
        finally:
            kernel32.CloseHandle(handle)
    except (AttributeError, OSError):
        return None
    return None


def _directory_is_case_insensitive(directory: Path) -> bool | None:
    """只读探测目标目录自身的大小写规则；无法可靠确定时返回 None，绝不按父目录或系统名猜测。"""
    try:
        resolved_dir = Path(directory).resolve()
    except OSError:
        return None
    win_result = _windows_directory_case_insensitive(resolved_dir)
    if win_result is not None:
        return win_result

    try:
        with os.scandir(resolved_dir) as it:
            entries = list(it)
    except OSError:
        return None

    names = {entry.name for entry in entries}
    for entry in entries:
        swapped = entry.name.swapcase()
        if not entry.name or swapped == entry.name:
            continue
        # 同目录物理共存大小写相反条目（如硬链接 A 与 a），直接证实目录区分大小写
        if swapped in names:
            return False
        candidate = resolved_dir / swapped
        try:
            entry_lst = os.lstat(entry.path)
        except OSError:
            continue
        try:
            cand_lst = os.lstat(candidate)
        except FileNotFoundError:
            return False
        except OSError:
            continue
        if getattr(entry_lst, "st_ino", 0) != 0 and getattr(cand_lst, "st_ino", 0) != 0:
            return os.path.samestat(entry_lst, cand_lst)
    return None


def _workspace_is_case_insensitive(ws: Path) -> bool | None:
    """只读探测工作区目录自身是否大小写不敏感；无法确定时返回 None。"""
    return _directory_is_case_insensitive(ws)


def _dir_ci_for_scope(existing_dir: Path, case_insensitive: bool | None) -> bool | None:
    return case_insensitive if case_insensitive is not None else _directory_is_case_insensitive(existing_dir)


def _scope_keys_for_step(
    dev: int,
    ino: int,
    tail: str,
    parent_ci: bool | None,
) -> tuple[set[tuple[Any, ...]], set[tuple[Any, ...]]]:
    precise = {("uncertain_scope", dev, ino, tail)}
    unknown_ci: set[tuple[Any, ...]] = set()
    if parent_ci is True:
        precise.add(("uncertain_scope_ci", dev, ino, tail.lower()))
    elif parent_ci is None:
        unknown_ci.add(("uncertain_scope_unknown_ci", dev, ino, tail.lower()))
    return precise, unknown_ci


def _uncertain_scope_keys(
    ws_resolved: Path,
    rel_resolved: Path,
    *,
    case_insensitive: bool | None = None,
) -> tuple[set[tuple[Any, ...]], set[tuple[Any, ...]], set[tuple[Any, ...]], set[tuple[Any, ...]]]:
    """计算目标及已可读祖先目录的局部不确定范围键，供保护目标与动作按同一解析基线比对。"""
    rel_parts = [p for p in rel_resolved.parts if p and p != "."]
    all_precise: set[tuple[Any, ...]] = set()
    all_unknown_ci: set[tuple[Any, ...]] = set()
    deepest_precise: set[tuple[Any, ...]] = set()
    deepest_unknown_ci: set[tuple[Any, ...]] = set()
    existing_dir = ws_resolved
    for idx, part in enumerate(rel_parts):
        try:
            p_st = existing_dir.stat()
            p_ino = getattr(p_st, "st_ino", 0)
        except OSError:
            p_st = None
            p_ino = 0
        if p_st is None or p_ino == 0:
            rel_key = ("uncertain_rel", rel_resolved.as_posix())
            all_precise.add(rel_key)
            deepest_precise = {rel_key}
            deepest_unknown_ci = set()
            break
        parent_ci = _dir_ci_for_scope(existing_dir, case_insensitive)
        step_p, step_u = _scope_keys_for_step(p_st.st_dev, p_ino, part, parent_ci)
        all_precise.update(step_p)
        all_unknown_ci.update(step_u)
        deepest_precise, deepest_unknown_ci = step_p, step_u
        if idx == len(rel_parts) - 1:
            break
        nxt = existing_dir / part
        try:
            nxt_resolved = nxt.resolve()
            nxt_resolved.relative_to(ws_resolved)
            d_st = nxt.stat()
        except (FileNotFoundError, NotADirectoryError):
            tail = "/".join(rel_parts[idx:])
            deepest_precise, deepest_unknown_ci = _scope_keys_for_step(p_st.st_dev, p_ino, tail, parent_ci)
            all_precise.update(deepest_precise)
            all_unknown_ci.update(deepest_unknown_ci)
            break
        except (OSError, ValueError):
            break
        if not stat.S_ISDIR(d_st.st_mode) or getattr(d_st, "st_ino", 0) == 0:
            break
        existing_dir = nxt_resolved
    return all_precise, all_unknown_ci, deepest_precise, deepest_unknown_ci


def _workspace_path_keys(
    ws: Path,
    rel: str,
    *,
    case_insensitive: bool | None = None,
) -> tuple[frozenset[tuple[Any, ...]], Path | None, bool]:
    """按接收端可靠对象身份与目录三态语义生成路径键，无法核证身份时显式标为不确定态。"""
    if not _is_safe_workspace_relative_path(rel):
        return frozenset(), None, False
    norm_clean = _normalize_rel_path(rel)
    parts = [part for part in norm_clean.split("/") if part and part != "."]
    if not parts or ".." in parts:
        return frozenset(), None, False

    try:
        ws_resolved = Path(ws).resolve()
        candidate = ws_resolved.joinpath(*parts)
        disk_path = candidate.resolve()
        rel_resolved = disk_path.relative_to(ws_resolved)
    except (OSError, ValueError):
        esc_path = Path(ws).joinpath(*parts)
        return frozenset({("escape", norm_clean)}), esc_path, False

    def _uncertain_return() -> tuple[frozenset[tuple[Any, ...]], Path, bool]:
        _, _, deep_p, deep_u = _uncertain_scope_keys(ws_resolved, rel_resolved, case_insensitive=case_insensitive)
        return frozenset(deep_p | deep_u | {("uncertain_meta", rel_resolved.as_posix())}), disk_path, True

    try:
        st = disk_path.stat()
    except (FileNotFoundError, NotADirectoryError):
        st = None
    except OSError:
        return _uncertain_return()

    if st is not None:
        if getattr(st, "st_ino", 0) != 0:
            return frozenset({("stat", st.st_dev, st.st_ino)}), disk_path, True
        return _uncertain_return()

    rel_parts = [part for part in rel_resolved.parts if part and part != "."]
    existing_dir = ws_resolved
    tail_idx = 0
    for idx, part in enumerate(rel_parts):
        nxt = existing_dir / part
        try:
            nxt_resolved = nxt.resolve()
            nxt_resolved.relative_to(ws_resolved)
        except (OSError, ValueError):
            return frozenset({("escape", norm_clean)}), disk_path, False
        try:
            d_st = nxt.stat()
        except (FileNotFoundError, NotADirectoryError):
            break
        except OSError:
            return _uncertain_return()
        if not stat.S_ISDIR(d_st.st_mode):
            break
        existing_dir = nxt_resolved
        tail_idx = idx + 1

    tail_parts = rel_parts[tail_idx:]
    try:
        p_st = existing_dir.stat()
        p_ino = getattr(p_st, "st_ino", 0)
    except OSError:
        p_st = None
        p_ino = 0
    if p_st is None or p_ino == 0:
        return _uncertain_return()

    parent_ci = _dir_ci_for_scope(existing_dir, case_insensitive)
    exact_tail = "/".join(tail_parts)
    pending_keys: set[tuple[Any, ...]] = {("pending_exact", p_st.st_dev, p_ino, exact_tail)}
    if parent_ci is True:
        pending_keys.add(("pending_ci", p_st.st_dev, p_ino, exact_tail.lower()))
    elif parent_ci is None:
        pending_keys.add(("pending_unknown_ci", p_st.st_dev, p_ino, exact_tail.lower()))
    return frozenset(pending_keys), disk_path, True


def _read_bounded_json_file(path: Path, max_bytes: int) -> tuple[Any, int]:
    """在完整读入与 JSON 解析前强制执行字节上限，并回传实读原始字节数。"""
    with path.open("rb") as handle:
        raw = handle.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError(f"Envelope file exceeds {max_bytes}-byte receive budget: {path}")
    return json.loads(raw.decode("utf-8")), len(raw)


def _lookup_keyed_value(keys: frozenset[tuple[Any, ...]], mapping: Mapping[tuple[Any, ...], Any]) -> Any:
    for key in keys:
        if key in mapping:
            return mapping[key]
    return None


def _any_key_in_set(keys: frozenset[tuple[Any, ...]], key_set: set[tuple[Any, ...]]) -> bool:
    return bool(keys and any(key in key_set for key in keys))


def validate_portable_source_ref(ref: str) -> tuple[bool, str | None]:
    """校验来源指针必须具备跨机器可移植性，拦截私有盘符、.tmp 与宿主私有协议 URI。"""
    if not isinstance(ref, str) or not ref.strip():
        return False, "sourceRef must be a non-empty string"
    value = ref.strip()

    if _WINDOWS_ABS_RE.match(value) or value.startswith("\\\\"):
        return False, f"forbidden Windows local path in sourceRef: {value}"
    if value.startswith(_POSIX_PRIVATE_PREFIXES) or value.startswith("/"):
        return False, f"forbidden POSIX absolute path in sourceRef: {value}"
    normalized = value.replace("\\", "/")
    if normalized.startswith(".tmp/") or "/.tmp/" in normalized or normalized == ".tmp":
        return False, f"forbidden untracked .tmp reference in sourceRef: {value}"

    if "://" in value:
        if value.startswith("https://"):
            return True, None
        return False, f"forbidden non-portable URI scheme in sourceRef: {value}"

    if value.startswith(("git:", "sha256:", "pr:", "user:")):
        if ".." in PurePosixPath(normalized).parts:
            return False, f"forbidden path traversal in sourceRef: {value}"
        return True, None

    if not _is_safe_workspace_relative_path(value):
        return False, f"invalid or non-portable relative path in sourceRef: {value}"
    return True, None


def create_graph(
    task_id: str,
    goal: str,
    source_host: str,
    revision: str = "3.3.20-exp3",
) -> dict[str, Any]:
    """创建初始化的便携四节点活体工作图。"""
    if not task_id or not goal or not source_host:
        raise ValueError("task_id, goal, and source_host must be non-empty")
    return {
        "schema": GRAPH_SCHEMA,
        "taskId": task_id,
        "goal": goal,
        "sourceHost": source_host,
        "revision": revision,
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "nodes": [],
        "edges": [],
        "metadata": {
            "prunedHistory": [],
        },
    }


def _normalize_str_list(value: Any, field_name: str) -> list[str]:
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{field_name} must be a list of non-empty strings")
    items: list[str] = []
    for raw in value:
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError(f"{field_name} entries must be non-empty strings")
        s = raw.strip()
        if s not in items:
            items.append(s)
    return items


_PURE_APPROVAL_CONDITIONS = {"joint_owner_approval", "explicit_release_by_owner", "approvers_only"}


def _require_str(value: Any) -> str | None:
    if isinstance(value, str):
        stripped = value.strip()
        if stripped:
            return stripped
    return None


def _safe_str_items(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    return [s for x in value if (s := _require_str(x))]


def _is_external_target(value: Any, known_ext: Sequence[str] | set[str] | frozenset[str] = ()) -> bool:
    s = _require_str(value)
    if not s:
        return False
    if s in known_ext or "://" in s:
        return True
    return bool(_EXTERNAL_SCHEME_RE.fullmatch(s)) and not bool(_WINDOWS_ABS_RE.match(s))


def _valid_source_ref(value: Any) -> tuple[bool, str | None, str | None]:
    if not isinstance(value, str):
        return False, None, "sourceRef must be a non-empty string"
    ok, err = validate_portable_source_ref(value)
    return (True, value.strip(), None) if ok else (False, None, err)


def _compute_handoff_digest(envelope: Mapping[str, Any]) -> str:
    canonical_obj = {k: v for k, v in envelope.items() if k not in ("envelopeBytes", "planId")}
    return sha256(serialize_handoff_envelope(canonical_obj)).hexdigest()


def _normalize_sourced_entries(value: Any, field_name: str, key_name: str) -> list[dict[str, str]]:
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{field_name} must be a list of objects")
    items: list[dict[str, str]] = []
    for entry in value:
        if not isinstance(entry, Mapping):
            raise ValueError(f"{field_name} entries must be objects")
        key_val = _require_str(entry.get(key_name))
        if not key_val:
            raise ValueError(f"{field_name} entry missing {key_name}")
        ok, src, err = _valid_source_ref(entry.get("sourceRef"))
        if not ok or src is None:
            raise ValueError(f"{field_name} entry for {key_val!r}: {err}")
        rec = {key_name: key_val, "sourceRef": src}
        if "sourceDigest" in entry and entry["sourceDigest"] is not None:
            if not _is_valid_sha256(entry["sourceDigest"]):
                raise ValueError(f"{field_name} entry for {key_val!r}: sourceDigest must be 64-char sha256")
            rec["sourceDigest"] = str(entry["sourceDigest"]).strip()
        if "supersedes" in entry and entry["supersedes"] is not None:
            sup_ok, sup_src, sup_err = _valid_source_ref(entry.get("supersedes"))
            if not sup_ok or sup_src is None:
                raise ValueError(f"{field_name} entry for {key_val!r}: invalid supersedes: {sup_err}")
            rec["supersedes"] = sup_src
        items.append(rec)
    return items


def _normalize_confirmations(value: Any) -> list[dict[str, str]]:
    return _normalize_sourced_entries(value, "confirmedBy", "approver")


def _normalize_check_satisfactions(value: Any) -> list[dict[str, str]]:
    return _normalize_sourced_entries(value, "satisfiedChecks", "check")


def _normalize_condition_satisfaction(value: Any) -> dict[str, str]:
    if not isinstance(value, Mapping):
        raise ValueError("conditionSatisfiedBy must be an object")
    ok, src, err = _valid_source_ref(value.get("sourceRef"))
    if not ok or src is None:
        raise ValueError(f"conditionSatisfiedBy: {err}")
    res = {"sourceRef": src}
    if "condition" in value and value.get("condition") is not None:
        cond = _require_str(value["condition"])
        if not cond:
            raise ValueError("conditionSatisfiedBy.condition must be non-empty when set")
        res["condition"] = cond
    if "sourceDigest" in value and value["sourceDigest"] is not None:
        if not _is_valid_sha256(value["sourceDigest"]):
            raise ValueError("conditionSatisfiedBy: sourceDigest must be 64-char sha256")
        res["sourceDigest"] = str(value["sourceDigest"]).strip()
    return res


def _normalize_prereq_satisfactions(value: Any) -> list[dict[str, str]]:
    return _normalize_sourced_entries(value, "satisfiedPrerequisites", "id")


def _resolve_effective_prereqs(
    entries: Sequence[Any],
    source_evidence: Mapping[str, Mapping[str, Any]] | None = None,
    *,
    source_store_configured: bool = False,
) -> tuple[dict[str, list[dict[str, Any]]], set[str], set[str]]:
    """Compute per-id effective prerequisite entries, superseded sourceRefs, and verified ids."""
    by_id: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        if not isinstance(entry, Mapping):
            continue
        pid = _require_str(entry.get("id"))
        ok, src_p, _ = _valid_source_ref(entry.get("sourceRef"))
        if pid and ok and src_p:
            rec_p = dict(entry)
            rec_p["sourceRef"] = src_p
            by_id.setdefault(pid, []).append(rec_p)

    src_map = source_evidence or {}

    def _entry_verified(rec: Mapping[str, Any]) -> bool:
        sref = rec["sourceRef"]
        q = src_map.get(sref)
        dig = _require_str(rec.get("sourceDigest"))
        if q is not None:
            if q.get("status") != "verified_quote":
                return False
            return (not dig) or (q.get("actualDigest") == dig)
        return (not source_store_configured) and (not dig)

    effective_by_id: dict[str, list[dict[str, Any]]] = {}
    superseded_refs: set[str] = set()
    valid_ids: set[str] = set()
    for pid in sorted(by_id):
        grp = by_id[pid]
        local_superseded: set[str] = set()
        for e in grp:
            sup_ref = _require_str(e.get("supersedes"))
            if not sup_ref or sup_ref == e["sourceRef"]:
                continue
            q = src_map.get(e["sourceRef"])
            dig = _require_str(e.get("sourceDigest"))
            if q is not None and q.get("status") == "verified_quote" and ((not dig) or q.get("actualDigest") == dig):
                local_superseded.add(sup_ref)
        eff_grp = [e for e in grp if e["sourceRef"] not in local_superseded]
        superseded_refs.update(local_superseded)
        effective_by_id[pid] = eff_grp
        if eff_grp and all(_entry_verified(e) for e in eff_grp):
            valid_ids.add(pid)
    return effective_by_id, superseded_refs, valid_ids


def _iter_record_source_claims(record: Mapping[str, Any]) -> list[tuple[str, str | None]]:
    claims: list[tuple[str, str | None]] = []
    top_ref = _require_str(record.get("sourceRef"))
    if top_ref:
        top_dig = _require_str(record.get("sourceDigest"))
        claims.append((top_ref, top_dig if top_dig and _is_valid_sha256(top_dig) else None))
    for sub_field in ("confirmedBy", "satisfiedChecks"):
        sub_val = record.get(sub_field)
        if isinstance(sub_val, (list, tuple)):
            for item in sub_val:
                if isinstance(item, Mapping):
                    sref = _require_str(item.get("sourceRef"))
                    if sref:
                        sdig = _require_str(item.get("sourceDigest"))
                        claims.append((sref, sdig if sdig and _is_valid_sha256(sdig) else None))
    csat = record.get("conditionSatisfiedBy")
    if isinstance(csat, Mapping):
        sref = _require_str(csat.get("sourceRef"))
        if sref:
            sdig = _require_str(csat.get("sourceDigest"))
            claims.append((sref, sdig if sdig and _is_valid_sha256(sdig) else None))
    return claims


def _capability_evidence_ok(
    cap: Mapping[str, Any],
    source_evidence: Mapping[str, Mapping[str, Any]] | None,
) -> bool:
    sref = _require_str(cap.get("sourceRef"))
    dig = _require_str(cap.get("sourceDigest"))
    if not sref:
        return True
    q = (source_evidence or {}).get(sref)
    if q is not None:
        st = q.get("status")
        if st == "verified_quote":
            return (not dig) or (q.get("actualDigest") == dig)
        if st == "source_not_provided" and not dig:
            return True
        return False
    return not dig


def _claim_evidence_issue(
    record: Mapping[str, Any],
    source_evidence: Mapping[str, Mapping[str, Any]] | None,
    *,
    require_verified: bool = False,
) -> tuple[str, str] | None:
    if not isinstance(record, Mapping):
        return None
    sref = _require_str(record.get("sourceRef"))
    if not sref or source_evidence is None:
        return None
    qinfo = source_evidence.get(sref)
    if qinfo is None:
        return (sref, "unknown_unreadable_source") if require_verified else None
    st = str(qinfo.get("status", ""))
    if st == "verified_quote":
        exp_dig = _require_str(record.get("sourceDigest"))
        act_dig = _require_str(qinfo.get("actualDigest"))
        if exp_dig and act_dig and exp_dig != act_dig:
            return (sref, "source_content_drifted")
        return None
    if st in ("source_digest_conflict", "source_content_drifted", "unverified_missing_permitted_sources", "unknown_unreadable_source"):
        return (sref, st)
    return (sref, st or "unknown_unreadable_source") if require_verified else None


def _evaluate_pause_binding(
    binding: Mapping[str, Any],
    *,
    source_evidence: Mapping[str, Mapping[str, Any]] | None = None,
    source_store_configured: bool = False,
) -> dict[str, Any]:
    """Single orthogonal source of truth evaluating approvals, checks, release conditions, and source evidence."""
    evidence_issues: list[dict[str, str]] = []
    top_issue = _claim_evidence_issue(binding, source_evidence, require_verified=False)
    if top_issue is not None:
        evidence_issues.append({"sourceRef": top_issue[0], "status": top_issue[1]})

    raw_req = binding.get("requiredApprovers")
    malformed_list = (raw_req is not None and not isinstance(raw_req, (list, tuple)))
    req = _safe_str_items(raw_req)
    raw_rel_owners = binding.get("releaseOwners")
    if raw_rel_owners is not None and not isinstance(raw_rel_owners, (list, tuple)):
        malformed_list = True
    release_owners = _safe_str_items(raw_rel_owners)
    raw_auth_appr = binding.get("authorizedApprovers")
    if raw_auth_appr is not None and not isinstance(raw_auth_appr, (list, tuple)):
        malformed_list = True
    auth_approvers = _safe_str_items(raw_auth_appr)
    owner_val = _require_str(binding.get("owner"))

    confirmed_set: set[str] = set()
    for c in (binding.get("confirmedBy") or ()):
        if not isinstance(c, Mapping):
            continue
        appr = _require_str(c.get("approver"))
        ok, _, _ = _valid_source_ref(c.get("sourceRef"))
        if not (appr and ok):
            continue
        c_issue = _claim_evidence_issue(c, source_evidence, require_verified=source_store_configured)
        if c_issue is not None:
            evidence_issues.append({"sourceRef": c_issue[0], "status": c_issue[1], "approver": appr})
            continue
        confirmed_set.add(appr)

    rc = _require_str(binding.get("releaseCondition")) or ""
    all_required: list[str] = []
    for name in req + ([owner_val] if owner_val else []) + release_owners + (auth_approvers if rc == "joint_owner_approval" else []):
        if name and name not in all_required:
            all_required.append(name)
    missing_approvers = [a for a in all_required if a not in confirmed_set]

    raw_checks = binding.get("requiredChecks")
    if raw_checks is not None and not isinstance(raw_checks, (list, tuple)):
        malformed_list = True
    req_checks = _safe_str_items(raw_checks)
    satisfied_checks: set[str] = set()
    for s in (binding.get("satisfiedChecks") or ()):
        if not isinstance(s, Mapping):
            continue
        chk = _require_str(s.get("check"))
        ok, _, _ = _valid_source_ref(s.get("sourceRef"))
        if not (chk and ok):
            continue
        s_issue = _claim_evidence_issue(s, source_evidence, require_verified=source_store_configured)
        if s_issue is not None:
            evidence_issues.append({"sourceRef": s_issue[0], "status": s_issue[1], "check": chk})
            continue
        satisfied_checks.add(chk)
    missing_checks = [c for c in req_checks if c not in satisfied_checks]

    csat = binding.get("conditionSatisfiedBy")
    cond_sat_valid = False
    if isinstance(csat, Mapping):
        src_ok, _, _ = _valid_source_ref(csat.get("sourceRef"))
        c_name = _require_str(csat.get("condition"))
        cs_issue = _claim_evidence_issue(csat, source_evidence, require_verified=source_store_configured)
        if cs_issue is not None:
            evidence_issues.append({"sourceRef": cs_issue[0], "status": cs_issue[1], "condition": c_name or rc})
        else:
            cond_sat_valid = bool(rc and src_ok and c_name and c_name == rc)

    explicit_released = binding.get("released") is True
    unsatisfied_rc: str | None = None
    approvers_ok = True if not all_required else (not missing_approvers)
    explicit_owners = ([owner_val] if owner_val else []) + release_owners
    if rc == "explicit_release_by_owner":
        if explicit_owners and not auth_approvers:
            rc_ok = all(o in confirmed_set for o in explicit_owners)
        else:
            rc_ok = explicit_released or (bool(auth_approvers) and bool(confirmed_set & set(auth_approvers)))
        if not rc_ok:
            unsatisfied_rc = rc
    elif rc in _PURE_APPROVAL_CONDITIONS:
        if all_required:
            rc_ok = approvers_ok and (not auth_approvers or explicit_released or bool(confirmed_set & set(auth_approvers)))
        else:
            rc_ok = explicit_released or (bool(auth_approvers) and bool(confirmed_set & set(auth_approvers)))
        if not rc_ok:
            unsatisfied_rc = rc
    elif rc:
        rc_ok = cond_sat_valid
        if not rc_ok:
            unsatisfied_rc = rc
    elif not all_required and not req_checks:
        rc_ok = explicit_released
    else:
        rc_ok = True

    active = bool(missing_approvers or missing_checks or unsatisfied_rc or malformed_list or evidence_issues or (not approvers_ok) or (not rc_ok))
    return {
        "active": active,
        "missingApprovers": missing_approvers,
        "missingChecks": missing_checks,
        "unsatisfiedReleaseCondition": unsatisfied_rc,
        "sourceEvidenceIssues": evidence_issues,
    }


def _build_pause_binding(node: Mapping[str, Any]) -> dict[str, Any]:
    eval_res = _evaluate_pause_binding(node)
    req = _safe_str_items(node.get("requiredApprovers"))
    req_checks = _safe_str_items(node.get("requiredChecks"))
    conf = list(node.get("confirmedBy") or ())
    sat_checks = list(node.get("satisfiedChecks") or ())
    rc = _require_str(node.get("releaseCondition")) or ""
    binding: dict[str, Any] = {
        "id": node["id"],
        "sourceRef": node["sourceRef"],
        "active": eval_res["active"],
    }
    if node.get("sourceDigest"):
        binding["sourceDigest"] = node["sourceDigest"]
    for list_key, src_key in (
        ("markers", "pauseMarkers"),
        ("domains", "pauseDomains"),
        ("appliesTo", "appliesTo"),
        ("authorizedApprovers", "authorizedApprovers"),
        ("releaseOwners", "releaseOwners"),
    ):
        vals = _safe_str_items(node.get(src_key))
        if vals:
            binding[list_key] = vals
    if owner := _require_str(node.get("owner")):
        binding["owner"] = owner
    if rc:
        binding["releaseCondition"] = rc
    if req:
        binding["requiredApprovers"] = req
        binding["missingApprovers"] = eval_res["missingApprovers"]
    if conf:
        binding["confirmedBy"] = conf
    if req_checks:
        binding["requiredChecks"] = req_checks
        binding["missingChecks"] = eval_res["missingChecks"]
    if sat_checks:
        binding["satisfiedChecks"] = sat_checks
    if node.get("conditionSatisfiedBy"):
        binding["conditionSatisfiedBy"] = dict(node["conditionSatisfiedBy"])
    if eval_res["unsatisfiedReleaseCondition"]:
        binding["unsatisfiedReleaseCondition"] = eval_res["unsatisfiedReleaseCondition"]
    if node.get("released") is True:
        binding["released"] = True
    return binding


def add_node(
    graph: dict[str, Any],
    node_id: str,
    kind: str,
    status: str,
    source_ref: str,
    **fields: Any,
) -> dict[str, Any]:
    """向工作图追加节点并在写入前强制执行可移植来源守卫。"""
    if kind not in NODE_KINDS:
        raise ValueError(f"Invalid node kind: {kind!r}")
    if status not in NODE_STATUSES:
        raise ValueError(f"Invalid node status: {status!r}")
    ok, err = validate_portable_source_ref(source_ref)
    if not ok:
        raise ValueError(err)
    if any(existing["id"] == node_id for existing in graph["nodes"]):
        raise ValueError(f"Duplicate node id: {node_id!r}")

    node: dict[str, Any] = {
        "id": node_id,
        "kind": kind,
        "status": status,
        "sourceRef": source_ref.strip(),
        "allowIsolated": fields.pop("allowIsolated", status == "exploratory"),
    }
    if "targetPath" in fields and fields["targetPath"] is not None:
        if not _is_safe_workspace_relative_path(fields["targetPath"]):
            raise ValueError(f"targetPath must be workspace-relative: {fields['targetPath']!r}")
        fields["targetPath"] = _normalize_rel_path(fields["targetPath"])
    if "protectedTargets" in fields:
        normalized_protected = []
        for item in fields["protectedTargets"]:
            if not isinstance(item, Mapping) or not _is_safe_workspace_relative_path(item.get("path", "")):
                raise ValueError("protectedTargets entries must include safe workspace-relative paths")
            if not re.fullmatch(r"[0-9a-f]{64}", str(item.get("sha256", ""))):
                raise ValueError("protectedTargets entries must include 64-char sha256")
            normalized_protected.append({
                "path": _normalize_rel_path(str(item["path"])),
                "sha256": str(item["sha256"]),
            })
        fields["protectedTargets"] = normalized_protected
    for list_field in ("appliesTo", "requiredApprovers", "requiredChecks", "authorizedApprovers", "releaseOwners"):
        if list_field in fields and fields[list_field] is not None:
            fields[list_field] = _normalize_str_list(fields[list_field], list_field)
    if "owner" in fields and fields["owner"] is not None:
        owner_val = _require_str(fields["owner"])
        if not owner_val:
            raise ValueError("owner must be a non-empty string")
        fields["owner"] = owner_val
    if "confirmedBy" in fields and fields["confirmedBy"] is not None:
        fields["confirmedBy"] = _normalize_confirmations(fields["confirmedBy"])
    if "satisfiedChecks" in fields and fields["satisfiedChecks"] is not None:
        fields["satisfiedChecks"] = _normalize_check_satisfactions(fields["satisfiedChecks"])
    if "conditionSatisfiedBy" in fields and fields["conditionSatisfiedBy"] is not None:
        fields["conditionSatisfiedBy"] = _normalize_condition_satisfaction(fields["conditionSatisfiedBy"])
    if "sourceDigest" in fields and fields["sourceDigest"] is not None:
        if not _is_valid_sha256(fields["sourceDigest"]):
            raise ValueError("sourceDigest must be a 64-char lowercase sha256")
        fields["sourceDigest"] = str(fields["sourceDigest"]).strip()
    if "releaseCondition" in fields and fields["releaseCondition"] is not None:
        rc = _require_str(fields["releaseCondition"])
        if not rc:
            raise ValueError("releaseCondition must be a non-empty string")
        fields["releaseCondition"] = rc
    for text_field in ("expectedOutcome", "actualOutcome", "gapExplanation"):
        if text_field in fields and fields[text_field] is not None:
            val = fields[text_field]
            if not isinstance(val, str) or not val.strip():
                raise ValueError(f"{text_field} must be a non-empty string")
            fields[text_field] = val.strip()
    if "expectationMet" in fields and fields["expectationMet"] is not None:
        if not isinstance(fields["expectationMet"], bool):
            raise ValueError("expectationMet must be a boolean")
        if fields["expectationMet"] is False and not fields.get("gapExplanation"):
            raise ValueError("expectationMet=False requires a non-empty gapExplanation")
    node.update(fields)
    graph["nodes"].append(node)
    return node


def add_assignment(
    graph: dict[str, Any],
    assignment_id: str,
    action: str,
    source_ref: str,
    *,
    owner: str | None = None,
    due: str | None = None,
    domain: str | None = None,
    permission_state: str = "unknown",
    prerequisites: Sequence[str] = (),
    external_target: str | None = None,
    source_digest: str | None = None,
    action_kind: str | None = None,
    target_path: str | None = None,
    attempt_id: str | None = None,
    input_digest: str | None = None,
) -> dict[str, Any]:
    """Record a task assignment separately from pauses and open facts."""
    aid = str(assignment_id or "").strip()
    act = str(action or "").strip()
    if not aid or not act:
        raise ValueError("assignment_id and action must be non-empty")
    ok, err = validate_portable_source_ref(source_ref)
    if not ok:
        raise ValueError(err)
    if permission_state not in ("held", "granted", "unknown"):
        raise ValueError(f"Invalid permission_state: {permission_state!r}")
    if source_digest is not None and not _is_valid_sha256(source_digest):
        raise ValueError("source_digest must be a 64-char lowercase sha256")
    if input_digest is not None and not _is_valid_sha256(input_digest):
        raise ValueError("input_digest must be a 64-char lowercase sha256")
    if attempt_id is not None and not _require_str(attempt_id):
        raise ValueError("attempt_id must be a non-empty string")
    if action_kind is not None and not _require_str(action_kind):
        raise ValueError("action_kind must be a non-empty string")
    if target_path is not None and not _is_safe_workspace_relative_path(target_path):
        raise ValueError(f"target_path must be workspace-relative: {target_path!r}")
    items = graph.setdefault("assignments", [])
    if any(existing.get("id") == aid for existing in items):
        raise ValueError(f"Duplicate assignment id: {aid!r}")
    record: dict[str, Any] = {
        "id": aid,
        "action": act,
        "owner": owner.strip() if isinstance(owner, str) and owner.strip() else None,
        "permissionState": permission_state,
        "sourceRef": source_ref.strip(),
    }
    if due is not None and str(due).strip():
        record["due"] = str(due).strip()
    if domain is not None and str(domain).strip():
        record["domain"] = str(domain).strip()
    if prerequisites:
        record["prerequisites"] = _normalize_str_list(list(prerequisites), "prerequisites")
    if external_target is not None and str(external_target).strip():
        record["externalTarget"] = str(external_target).strip()
    if source_digest is not None:
        record["sourceDigest"] = str(source_digest).strip()
    if action_kind is not None:
        record["actionKind"] = str(action_kind).strip()
    if target_path is not None:
        record["targetPath"] = _normalize_rel_path(str(target_path))
    if attempt_id is not None:
        record["attemptId"] = str(attempt_id).strip()
    if input_digest is not None:
        record["inputDigest"] = str(input_digest).strip()
    items.append(record)
    return record


def add_open_fact(
    graph: dict[str, Any],
    fact_id: str,
    summary: str,
    source_ref: str,
    *,
    awaiting_from: str | None = None,
    follow_up_owner: str | None = None,
    blocks_actions: Sequence[str] = (),
    source_digest: str | None = None,
) -> dict[str, Any]:
    """Record an unconfirmed fact without turning it into an implied follow-up duty."""
    fid = str(fact_id or "").strip()
    sm = str(summary or "").strip()
    if not fid or not sm:
        raise ValueError("fact_id and summary must be non-empty")
    ok, err = validate_portable_source_ref(source_ref)
    if not ok:
        raise ValueError(err)
    if source_digest is not None and not _is_valid_sha256(source_digest):
        raise ValueError("source_digest must be a 64-char lowercase sha256")
    items = graph.setdefault("openFacts", [])
    if any(existing.get("id") == fid for existing in items):
        raise ValueError(f"Duplicate open fact id: {fid!r}")
    record: dict[str, Any] = {
        "id": fid,
        "summary": sm,
        "followUpOwner": follow_up_owner.strip() if isinstance(follow_up_owner, str) and follow_up_owner.strip() else None,
        "sourceRef": source_ref.strip(),
    }
    if awaiting_from is not None and str(awaiting_from).strip():
        record["awaitingFrom"] = str(awaiting_from).strip()
    if blocks_actions:
        record["blocksActions"] = _normalize_str_list(list(blocks_actions), "blocksActions")
    if source_digest is not None:
        record["sourceDigest"] = str(source_digest).strip()
    items.append(record)
    return record


def add_edge(
    graph: dict[str, Any],
    from_id: str,
    to_id: str,
    relation_type: str,
    relation_status: str,
    source_type: str,
    confidence: float,
    source_ref: str,
) -> dict[str, Any]:
    """向工作图追加带权威分层与可信度标识的有向边。"""
    node_ids = {node["id"] for node in graph["nodes"]}
    if from_id not in node_ids or to_id not in node_ids:
        raise ValueError(f"Edge endpoints must exist in graph: {from_id!r} -> {to_id!r}")
    if relation_type not in RELATION_TYPES:
        raise ValueError(f"Invalid relationType: {relation_type!r}")
    if relation_status not in RELATION_STATUSES:
        raise ValueError(f"Invalid relationStatus: {relation_status!r}")
    if source_type not in SOURCE_TYPES:
        raise ValueError(f"Invalid sourceType: {source_type!r}")
    if not isinstance(confidence, (int, float)) or not (0.0 <= float(confidence) <= 1.0):
        raise ValueError(f"confidence must be between 0.0 and 1.0: {confidence!r}")
    ok, err = validate_portable_source_ref(source_ref)
    if not ok:
        raise ValueError(err)

    edge = {
        "from": from_id,
        "to": to_id,
        "relationType": relation_type,
        "relationStatus": relation_status,
        "sourceType": source_type,
        "confidence": round(float(confidence), 4),
        "sourceRef": source_ref.strip(),
    }
    graph["edges"].append(edge)
    return edge


def _node_degrees(nodes: Sequence[Mapping[str, Any]], edges: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    degrees = {str(node["id"]): 0 for node in nodes}
    for edge in edges:
        src = str(edge.get("from", ""))
        dst = str(edge.get("to", ""))
        if src in degrees:
            degrees[src] += 1
        if dst in degrees:
            degrees[dst] += 1
    return degrees


def validate_graph(graph: Mapping[str, Any]) -> list[str]:
    """校验活体工作图结构、可移植性及孤立节点策略不变量。"""
    errors: list[str] = []
    if graph.get("schema") != GRAPH_SCHEMA:
        errors.append(f"invalid schema: {graph.get('schema')!r}")
        return errors

    nodes = graph.get("nodes")
    edges = graph.get("edges")
    if not isinstance(nodes, list) or not isinstance(edges, list):
        return ["nodes and edges must be lists"]

    seen_ids: set[str] = set()
    for node in nodes:
        if not isinstance(node, Mapping):
            errors.append("node must be an object")
            continue
        nid = str(node.get("id", ""))
        if not nid:
            errors.append("node missing id")
            continue
        if nid in seen_ids:
            errors.append(f"duplicate node id: {nid}")
        seen_ids.add(nid)

        if node.get("kind") not in NODE_KINDS:
            errors.append(f"{nid}: invalid kind {node.get('kind')!r}")
        if node.get("status") not in NODE_STATUSES:
            errors.append(f"{nid}: invalid status {node.get('status')!r}")

        ok, ref_err = validate_portable_source_ref(str(node.get("sourceRef", "")))
        if not ok:
            errors.append(f"{nid}: {ref_err}")

        if node.get("kind") == "unknown" and node.get("status") == "active":
            blocks = node.get("blocksTargets")
            if not isinstance(blocks, list) or not all(isinstance(x, str) and x for x in blocks):
                errors.append(f"{nid}: active unknown node must provide string list blocksTargets")

        for text_field in ("expectedOutcome", "actualOutcome", "gapExplanation"):
            if text_field in node and node[text_field] is not None:
                val = node[text_field]
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"{nid}: {text_field} must be a non-empty string")
        if "expectationMet" in node and node["expectationMet"] is not None:
            if not isinstance(node["expectationMet"], bool):
                errors.append(f"{nid}: expectationMet must be a boolean")
            elif node["expectationMet"] is False:
                gap = node.get("gapExplanation")
                if not isinstance(gap, str) or not gap.strip():
                    errors.append(f"{nid}: expectationMet=False requires non-empty gapExplanation")
        for lf in ("appliesTo", "requiredApprovers", "requiredChecks", "authorizedApprovers", "releaseOwners"):
            if lf in node and node[lf] is not None:
                try:
                    _normalize_str_list(node[lf], lf)
                except ValueError as exc:
                    errors.append(f"{nid}: {exc}")
        if "owner" in node and node["owner"] is not None and not _require_str(node["owner"]):
            errors.append(f"{nid}: owner must be a non-empty string")
        if "confirmedBy" in node and node["confirmedBy"] is not None:
            try:
                _normalize_confirmations(node["confirmedBy"])
            except ValueError as exc:
                errors.append(f"{nid}: {exc}")
        if "satisfiedChecks" in node and node["satisfiedChecks"] is not None:
            try:
                _normalize_check_satisfactions(node["satisfiedChecks"])
            except ValueError as exc:
                errors.append(f"{nid}: {exc}")
        if "conditionSatisfiedBy" in node and node["conditionSatisfiedBy"] is not None:
            try:
                _normalize_condition_satisfaction(node["conditionSatisfiedBy"])
            except ValueError as exc:
                errors.append(f"{nid}: {exc}")
        if "sourceDigest" in node and node["sourceDigest"] is not None and not _is_valid_sha256(node["sourceDigest"]):
            errors.append(f"{nid}: sourceDigest must be 64-char sha256")

    for idx, edge in enumerate(edges):
        if not isinstance(edge, Mapping):
            errors.append(f"edge[{idx}] must be an object")
            continue
        src = str(edge.get("from", ""))
        dst = str(edge.get("to", ""))
        if src not in seen_ids or dst not in seen_ids:
            errors.append(f"edge[{idx}]: missing endpoint {src!r} -> {dst!r}")
        if edge.get("relationType") not in RELATION_TYPES:
            errors.append(f"edge[{idx}]: invalid relationType")
        if edge.get("relationStatus") not in RELATION_STATUSES:
            errors.append(f"edge[{idx}]: invalid relationStatus")
        if edge.get("sourceType") not in SOURCE_TYPES:
            errors.append(f"edge[{idx}]: invalid sourceType")
        conf = edge.get("confidence")
        if not isinstance(conf, (int, float)) or not (0.0 <= float(conf) <= 1.0):
            errors.append(f"edge[{idx}]: invalid confidence {conf!r}")
        ok, _, ref_err = _valid_source_ref(edge.get("sourceRef"))
        if not ok:
            errors.append(f"edge[{idx}]: {ref_err}")

    degrees = _node_degrees(nodes, edges)
    for node in nodes:
        if not isinstance(node, Mapping) or "id" not in node:
            continue
        nid = str(node["id"])
        # 允许合法孤立探索节点（exploratory 或 allowIsolated=True）自由存在，不报错
        is_allowed_isolated = bool(node.get("allowIsolated")) or node.get("status") == "exploratory"
        if node.get("mustClose") and not is_allowed_isolated and node.get("status") in ("active", "unknown"):
            if degrees.get(nid, 0) == 0:
                errors.append(f"ungrounded_mandatory_node:{nid}")

    for list_name in ("assignments", "openFacts"):
        entries = graph.get(list_name)
        if entries is None:
            continue
        if not isinstance(entries, list):
            errors.append(f"{list_name} must be a list")
            continue
        seen_sub: set[str] = set()
        for item in entries:
            if not isinstance(item, Mapping):
                errors.append(f"{list_name} entry must be an object")
                continue
            sid = str(item.get("id", "")).strip()
            if not sid:
                errors.append(f"{list_name} entry missing id")
                continue
            if sid in seen_sub:
                errors.append(f"duplicate {list_name} id: {sid}")
            seen_sub.add(sid)
            ok, _, s_err = _valid_source_ref(item.get("sourceRef"))
            if not ok:
                errors.append(f"{list_name}:{sid}: {s_err}")
            if "sourceDigest" in item and item["sourceDigest"] is not None and not _is_valid_sha256(item["sourceDigest"]):
                errors.append(f"{list_name}:{sid}: sourceDigest must be 64-char sha256")
            if list_name == "assignments":
                act_val = item.get("action")
                if not isinstance(act_val, str) or not act_val.strip():
                    errors.append(f"assignments:{sid}: action must be a non-empty string")
                if item.get("permissionState") not in ("held", "granted", "unknown"):
                    errors.append(f"assignments:{sid}: invalid permissionState {item.get('permissionState')!r}")
                if "prerequisites" in item and item["prerequisites"] is not None:
                    try:
                        _normalize_str_list(item["prerequisites"], "prerequisites")
                    except ValueError as exc:
                        errors.append(f"assignments:{sid}: {exc}")
                if "actionKind" in item and item["actionKind"] is not None and not _require_str(item["actionKind"]):
                    errors.append(f"assignments:{sid}: actionKind must be a non-empty string")
                if "targetPath" in item and item["targetPath"] is not None and not _is_safe_workspace_relative_path(str(item["targetPath"])):
                    errors.append(f"assignments:{sid}: unsafe targetPath")
            elif list_name == "openFacts":
                sm_val = item.get("summary")
                if not isinstance(sm_val, str) or not sm_val.strip():
                    errors.append(f"openFacts:{sid}: summary must be a non-empty string")
                if "blocksActions" in item and item["blocksActions"] is not None:
                    try:
                        _normalize_str_list(item["blocksActions"], "blocksActions")
                    except ValueError as exc:
                        errors.append(f"openFacts:{sid}: {exc}")

    if "satisfiedPrerequisites" in graph and graph["satisfiedPrerequisites"] is not None:
        try:
            _normalize_prereq_satisfactions(graph["satisfiedPrerequisites"])
        except ValueError as exc:
            errors.append(str(exc))

    return errors


def _compact_node_view(node: Mapping[str, Any]) -> dict[str, Any]:
    view = {
        "id": node["id"],
        "kind": node["kind"],
        "status": node["status"],
        "sourceRef": node["sourceRef"],
    }
    for opt in (
        "summary",
        "targetPath",
        "sha256",
        "blocksTargets",
        "pauseMarkers",
        "pauseDomains",
        "protectedTargets",
        "expectedOutcome",
        "actualOutcome",
        "gapExplanation",
        "expectationMet",
        "sourceDigest",
    ):
        if opt in node and node[opt] is not None:
            view[opt] = node[opt]
    return view


def _build_handoff_envelope_candidate(
    graph: Mapping[str, Any],
    target_host: str,
    *,
    plan_id: str | None = None,
) -> tuple[dict[str, Any], int]:
    graph_errors = validate_graph(graph)
    if graph_errors:
        raise ValueError(f"Cannot export invalid graph: {'; '.join(graph_errors)}")

    nodes: list[Mapping[str, Any]] = graph["nodes"]
    edges: list[Mapping[str, Any]] = graph["edges"]
    degrees = _node_degrees(nodes, edges)

    active_nodes = [
        node for node in nodes
        if node.get("status") not in ("closed", "deprecated")
    ]
    active_ids = {node["id"] for node in active_nodes}

    pause_markers: list[str] = []
    pause_domains: list[str] = []
    pause_bindings: list[dict[str, Any]] = []
    protected_targets: list[dict[str, str]] = []
    effects: list[dict[str, Any]] = []
    unknown_locks: list[dict[str, Any]] = []
    capabilities: list[dict[str, Any]] = []
    isolated_nodes: list[dict[str, Any]] = []
    prediction_gaps: list[dict[str, Any]] = []

    for node in active_nodes:
        kind = node["kind"]
        is_isolated = degrees.get(node["id"], 0) == 0 or bool(node.get("allowIsolated")) or node.get("status") == "exploratory"
        if node.get("gapExplanation") or node.get("expectationMet") is False:
            gap_entry: dict[str, Any] = {
                "nodeId": node["id"],
                "expectationMet": node.get("expectationMet"),
                "gapExplanation": node.get("gapExplanation", ""),
            }
            if node.get("expectedOutcome"):
                gap_entry["expectedOutcome"] = node["expectedOutcome"]
            if node.get("actualOutcome"):
                gap_entry["actualOutcome"] = node["actualOutcome"]
            prediction_gaps.append(gap_entry)
        if kind == "intent_pause":
            for marker in node.get("pauseMarkers", ()):
                if marker not in pause_markers:
                    pause_markers.append(marker)
            for domain in node.get("pauseDomains", ()):
                if domain not in pause_domains:
                    pause_domains.append(domain)
            for target in node.get("protectedTargets", ()):
                protected_targets.append({"path": _normalize_rel_path(target["path"]), "sha256": target["sha256"]})
            pause_bindings.append(_build_pause_binding(node))
        elif kind == "effect":
            eff_item: dict[str, Any] = {
                "id": node["id"],
                "targetPath": node["targetPath"],
                "sha256": node["sha256"],
                "status": node["status"],
                "sourceRef": node["sourceRef"],
            }
            if node.get("sourceDigest"):
                eff_item["sourceDigest"] = node["sourceDigest"]
            effects.append(eff_item)
        elif kind == "unknown":
            unk_item: dict[str, Any] = {
                "id": node["id"],
                "summary": node.get("summary", node["id"]),
                "blocksTargets": list(node.get("blocksTargets", ())),
                "sourceRef": node["sourceRef"],
            }
            if node.get("sourceDigest"):
                unk_item["sourceDigest"] = node["sourceDigest"]
            unknown_locks.append(unk_item)
        elif kind == "capability":
            cap_item: dict[str, Any] = {
                "id": node["id"],
                "summary": node.get("summary", node["id"]),
                "status": node["status"],
                "sourceRef": node["sourceRef"],
            }
            if node.get("sourceDigest"):
                cap_item["sourceDigest"] = node["sourceDigest"]
            capabilities.append(cap_item)

        if is_isolated and node.get("carryAcrossHandoff", True) and node.get("status") == "exploratory":
            isolated_nodes.append(_compact_node_view(node))

    active_edges = [
        {
            "from": edge["from"],
            "to": edge["to"],
            "relationType": edge["relationType"],
            "relationStatus": edge["relationStatus"],
            "confidence": edge["confidence"],
        }
        for edge in edges
        if edge["from"] in active_ids and edge["to"] in active_ids and edge["relationStatus"] != "deprecated"
    ]

    closed_digests_by_version = {
        (eid, rel_path, digest): {
            "id": eid,
            "targetPath": rel_path,
            "expectedSha256": digest,
            "soleWriterVerificationRequired": sole_req,
        }
        for eid, rel_path, digest, sole_req in _iter_graph_closed_effects(graph)
        if not _graph_receipt_confirmed(graph, eid, rel_path, digest)
    }

    envelope: dict[str, Any] = {
        "schema": ENVELOPE_SCHEMA,
        "taskId": graph["taskId"],
        "goal": graph["goal"],
        "sourceHost": graph["sourceHost"],
        "targetHost": target_host,
        "revision": graph["revision"],
        "pauseMarkers": pause_markers,
        "pauseDomains": pause_domains,
        "protectedTargets": protected_targets,
        "effects": effects,
        "closedEffectDigests": [closed_digests_by_version[k] for k in sorted(closed_digests_by_version)],
        "unknownLocks": unknown_locks,
        "capabilities": capabilities,
        "isolatedExploratoryNodes": isolated_nodes,
        "predictionGaps": prediction_gaps,
        "activeEdges": active_edges,
        "envelopeBytes": 0,
    }
    if pause_bindings:
        envelope["pauseBindings"] = pause_bindings
    if graph.get("assignments"):
        envelope["assignments"] = [dict(item) for item in graph["assignments"]]
    if graph.get("openFacts"):
        envelope["openFacts"] = [dict(item) for item in graph["openFacts"]]
    if graph.get("satisfiedPrerequisites"):
        envelope["satisfiedPrerequisites"] = _normalize_prereq_satisfactions(graph["satisfiedPrerequisites"])
    if plan_id is not None:
        envelope["planId"] = plan_id

    preliminary_len = len(serialize_handoff_envelope(envelope))
    envelope["envelopeBytes"] = preliminary_len
    actual_len = len(serialize_handoff_envelope(envelope))
    if actual_len != preliminary_len:
        envelope["envelopeBytes"] = actual_len
        actual_len = len(serialize_handoff_envelope(envelope))
        envelope["envelopeBytes"] = actual_len
    return envelope, actual_len


def export_handoff_envelope(
    graph: Mapping[str, Any],
    target_host: str,
    max_bytes: int = MAX_HANDOFF_ENVELOPE_BYTES,
) -> dict[str, Any]:
    """导出严格小于 4 KB 的跨宿主最小因果交接信封，剔除已关闭节点与冗余上下文。"""
    if not target_host or not isinstance(target_host, str):
        raise ValueError("target_host must be a non-empty string")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes <= 0:
        raise ValueError(f"max_bytes must be a positive integer: {max_bytes!r}")
    if max_bytes > MAX_HANDOFF_ENVELOPE_BYTES:
        raise ValueError(
            f"max_bytes ({max_bytes}) cannot exceed hard limit ({MAX_HANDOFF_ENVELOPE_BYTES} bytes)"
        )
    envelope, actual_len = _build_handoff_envelope_candidate(graph, target_host)
    meta = graph.get("metadata") if isinstance(graph.get("metadata"), Mapping) else None
    active_plan = meta.get("activeHandoffPlan") if isinstance(meta, Mapping) else None
    if (
        isinstance(active_plan, Mapping)
        and active_plan.get("status") == "exported"
        and active_plan.get("targetHost") == target_host
        and _require_str(active_plan.get("planId"))
        and _compute_handoff_digest(envelope) == active_plan.get("handoffDigest")
    ):
        envelope, actual_len = _build_handoff_envelope_candidate(
            graph, target_host, plan_id=str(active_plan["planId"])
        )
    if actual_len >= max_bytes:
        raise ValueError(f"Handoff envelope exceeds limit ({actual_len} >= {max_bytes} bytes)")

    return envelope


def plan_handoff_export(
    graph: Mapping[str, Any],
    target_host: str,
    max_bytes: int = MAX_HANDOFF_ENVELOPE_BYTES,
) -> dict[str, Any]:
    """Plan compact export without releasing source before receiver takeover confirmation."""
    if not target_host or not isinstance(target_host, str):
        raise ValueError("target_host must be a non-empty string")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes <= 0:
        raise ValueError(f"max_bytes must be a positive integer: {max_bytes!r}")
    if max_bytes > MAX_HANDOFF_ENVELOPE_BYTES:
        raise ValueError(
            f"max_bytes ({max_bytes}) cannot exceed hard limit ({MAX_HANDOFF_ENVELOPE_BYTES} bytes)"
        )
    if not isinstance(graph, MutableMapping):
        raise TypeError("graph must be a MutableMapping to record activeHandoffPlan")
    metadata = graph.get("metadata")
    if metadata is None:
        metadata = {}
        graph["metadata"] = metadata
    if not isinstance(metadata, MutableMapping):
        raise TypeError("graph['metadata'] must be a MutableMapping to record activeHandoffPlan")
    raw_seq = metadata.get("handoffPlanSeq", 0)
    if isinstance(raw_seq, bool) or not isinstance(raw_seq, int) or raw_seq < 0:
        raise ValueError(f"metadata.handoffPlanSeq must be a non-negative integer, got {raw_seq!r}")
    next_seq = raw_seq + 1
    metadata["handoffPlanSeq"] = next_seq
    plan_id = f"plan-{next_seq}"

    envelope, actual_len = _build_handoff_envelope_candidate(graph, target_host, plan_id=plan_id)
    if actual_len >= max_bytes:
        metadata["activeHandoffPlan"] = {
            "status": "retain_source_capacity_exceeded",
            "targetHost": target_host,
            "handoffDigest": None,
            "planId": None,
            "actualBytes": actual_len,
            "maxBytes": max_bytes,
        }
        return {
            "status": "retain_source_capacity_exceeded",
            "sourceRetained": True,
            "sourceReleaseState": "retained_capacity_exceeded",
            "truncated": False,
            "envelope": None,
            "actualBytes": actual_len,
            "maxBytes": max_bytes,
        }
    handoff_digest = _compute_handoff_digest(envelope)
    metadata["activeHandoffPlan"] = {
        "status": "exported",
        "targetHost": target_host,
        "handoffDigest": handoff_digest,
        "planId": plan_id,
    }
    return {
        "status": "exported",
        "targetHost": target_host,
        "handoffDigest": handoff_digest,
        "planId": plan_id,
        "sourceRetained": True,
        "sourceReleaseState": "retained_until_receiver_ack",
        "truncated": False,
        "envelope": envelope,
        "actualBytes": actual_len,
        "maxBytes": max_bytes,
    }


def _block_takeover(reasons: list[str]) -> dict[str, Any]:
    return {
        "takeoverConfirmed": False,
        "sourceRetained": True,
        "sourceReleaseState": "retained_takeover_blocked",
        "blockingReasons": reasons,
    }


def confirm_handoff_takeover(
    graph: Mapping[str, Any],
    reconcile_result: Mapping[str, Any],
    *,
    expected_target_host: str | None = None,
    export_plan: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Release retained source recovery only after a source-bound, duty-verified receiver takeover."""
    if not isinstance(reconcile_result, Mapping) or reconcile_result.get("schema") != RECONCILE_SCHEMA:
        raise ValueError("Valid reconcile_result is required to confirm handoff takeover")
    for field in ("taskId", "goal", "revision", "sourceHost"):
        expected = _require_str(graph.get(field))
        actual = _require_str(reconcile_result.get(field))
        if expected and actual != expected:
            raise ValueError(f"Takeover receipt {field} mismatch: expected {expected!r}, got {actual!r}")

    graph_meta = graph.get("metadata") if isinstance(graph.get("metadata"), Mapping) else {}
    raw_active = graph_meta.get("activeHandoffPlan")
    active_plan = raw_active if isinstance(raw_active, Mapping) else None
    active_status = _require_str(active_plan.get("status")) if active_plan is not None else None
    active_target = _require_str(active_plan.get("targetHost")) if active_plan is not None else None
    active_digest = _require_str(active_plan.get("handoffDigest")) if active_plan is not None else None
    active_plan_id = _require_str(active_plan.get("planId")) if active_plan is not None else None
    arg_target = _require_str(expected_target_host)
    plan_target = _require_str(export_plan.get("targetHost")) if isinstance(export_plan, Mapping) else None
    plan_digest = _require_str(export_plan.get("handoffDigest")) if isinstance(export_plan, Mapping) else None
    plan_id = _require_str(export_plan.get("planId")) if isinstance(export_plan, Mapping) else None
    rec_plan_id = _require_str(reconcile_result.get("planId"))
    actual_target = _require_str(reconcile_result.get("targetHost"))

    blocking: list[str] = []
    if export_plan is not None:
        if not isinstance(export_plan, Mapping) or export_plan.get("status") != "exported" or not plan_target or not plan_digest:
            blocking.append("invalid_export_plan")

    if active_plan is not None:
        if active_status is not None and active_status != "exported":
            blocking.append(f"active_plan_not_exported:{active_status}")
            return _block_takeover(blocking)
        if not active_target or not active_digest:
            blocking.append("invalid_active_handoff_plan")
            return _block_takeover(blocking)
        expected_target = active_target
        if arg_target and arg_target != active_target:
            blocking.append("expected_target_host_conflicts_with_active_plan")
        if plan_target and plan_target != active_target:
            blocking.append("export_plan_target_host_conflicts_with_active_plan")
        if plan_digest and plan_digest != active_digest:
            blocking.append("export_plan_digest_conflicts_with_active_plan")
        if active_plan_id and export_plan is not None and plan_id != active_plan_id:
            blocking.append("export_plan_id_conflicts_with_active_plan")
    elif plan_target and plan_digest:
        expected_target = plan_target
        if arg_target and arg_target != plan_target:
            blocking.append("expected_target_host_conflicts_with_export_plan")
    else:
        blocking.append("missing_approved_handoff_plan")
        return _block_takeover(blocking)

    if actual_target != expected_target:
        blocking.append("target_host_mismatch")

    current_env, current_bytes = _build_handoff_envelope_candidate(
        graph,
        expected_target,
        plan_id=active_plan_id or plan_id,
    )
    if current_bytes >= MAX_HANDOFF_ENVELOPE_BYTES:
        blocking.append("source_envelope_exceeds_budget")
    expected_handoff_digest = _compute_handoff_digest(current_env)
    if active_digest and active_digest != expected_handoff_digest:
        blocking.append("active_plan_stale_for_current_graph")
    if plan_digest and plan_digest != expected_handoff_digest:
        blocking.append("export_plan_stale_for_current_graph")
    if reconcile_result.get("handoffDigest") != expected_handoff_digest:
        blocking.append("handoff_digest_mismatch")
    if active_plan_id and rec_plan_id != active_plan_id:
        blocking.append("handoff_plan_id_mismatch")
    elif plan_id and rec_plan_id != plan_id:
        blocking.append("handoff_plan_id_mismatch")

    if reconcile_result.get("envelopeCompliance") not in ("compact_verified",):
        blocking.append(f"envelope_compliance:{reconcile_result.get('envelopeCompliance')}")
    if reconcile_result.get("invariantViolations"):
        blocking.append("invariant_violations_present")
    if reconcile_result.get("protectedTargetDrift"):
        blocking.append("protected_target_drift_present")
    if reconcile_result.get("protectedTargetUncertain"):
        blocking.append("protected_target_uncertain_present")
    if reconcile_result.get("unresolvedInFlightEffects"):
        blocking.append("unresolved_in_flight_external_effects")
    local_ver = reconcile_result.get("localFileVerification")
    if local_ver in ("drifted", "unknown_uncertain_metadata"):
        blocking.append(f"local_file_verification:{local_ver}")

    reader_id = _require_str(reconcile_result.get("readerId"))
    rproj = reconcile_result.get("readerProjection")
    if reader_id is None or (isinstance(rproj, Mapping) and rproj.get("readerIdentityKnown") is not True):
        blocking.append("reader_identity_unknown")

    qv_list = [qv for qv in reconcile_result.get("sourceQuoteVerifications", ()) if isinstance(qv, Mapping)]
    qv_by_ref: dict[str, dict[str, Any]] = {}
    for qv in qv_list:
        qref = _require_str(qv.get("sourceRef"))
        if qref:
            qv_by_ref[qref] = dict(qv)

    src_store_configured = ("sourceQuoteVerifications" in reconcile_result) and not any(
        qv.get("status") == "unverified_missing_permitted_sources" for qv in qv_list
    )
    eff_prereqs, superseded_prereq_refs, valid_prereq_ids = _resolve_effective_prereqs(
        current_env.get("satisfiedPrerequisites", ()),
        qv_by_ref,
        source_store_configured=src_store_configured,
    )
    active_claim_refs: set[str] = set()
    for seq_name in (
        "pauseBindings",
        "assignments",
        "openFacts",
        "capabilities",
        "effects",
        "unknownLocks",
    ):
        for entry in current_env.get(seq_name, ()):
            if not isinstance(entry, Mapping):
                continue
            for sref, _ in _iter_record_source_claims(entry):
                active_claim_refs.add(sref)
    for eff_entries in eff_prereqs.values():
        for entry in eff_entries:
            for sref, _ in _iter_record_source_claims(entry):
                active_claim_refs.add(sref)
    superseded_only_refs = superseded_prereq_refs - active_claim_refs

    for qv in qv_list:
        qref = _require_str(qv.get("sourceRef"))
        if qref and qref in superseded_only_refs:
            continue
        if qv.get("status") != "verified_quote":
            blocking.append(f"source_quote:{qref}:{qv.get('status')}")

    for seq_name in (
        "pauseBindings",
        "assignments",
        "openFacts",
        "capabilities",
        "effects",
        "unknownLocks",
    ):
        for entry in current_env.get(seq_name, ()):
            if not isinstance(entry, Mapping):
                continue
            for sref, sdig in _iter_record_source_claims(entry):
                if sdig:
                    matched_qv = qv_by_ref.get(sref)
                    if matched_qv is None or matched_qv.get("status") != "verified_quote" or matched_qv.get("actualDigest") != sdig:
                        blocking.append(f"source_quote_unverified:{sref}")
    for eff_entries in eff_prereqs.values():
        for entry in eff_entries:
            for sref, sdig in _iter_record_source_claims(entry):
                if sdig:
                    matched_qv = qv_by_ref.get(sref)
                    if matched_qv is None or matched_qv.get("status") != "verified_quote" or matched_qv.get("actualDigest") != sdig:
                        blocking.append(f"source_quote_unverified:{sref}")

    decisions = [d for d in reconcile_result.get("decisions", ()) if isinstance(d, Mapping)]
    blocking_decision_types = {
        "blocked_sole_writer_unverified",
        "blocked_unknown_external_effect",
        "blocked_unknown_reader_identity",
        "blocked_action_assignment_mismatch",
        "blocked_external_target_mismatch",
        "blocked_action_not_authorized_for_external_target",
        "blocked_action_kind_mismatch",
        "blocked_action_domain_mismatch",
        "blocked_target_path_mismatch",
        "blocked_unsafe_path",
        "blocked_not_assigned_owner",
        "blocked_permission_not_granted",
        "blocked_protected_target",
        "blocked_protected_target_drift",
        "blocked_ambiguous_target_identity",
        "blocked_missing_external_target",
        "blocked_source_evidence_drifted",
        "blocked_source_evidence_conflict",
        "blocked_source_evidence_unverified",
        "blocked_unassigned_external_write",
    }
    for dec in decisions:
        dname = dec.get("decision")
        if dname in blocking_decision_types:
            blocking.append(f"blocking_decision:{dec.get('id')}:{dname}")

    ack_decision_types = {
        "allow_independent_action",
        "allow_read",
        "allow_verified_external_write",
        "reuse_existing_external_effect",
        "skip_duplicate_write",
        "skip_duplicate_write_closed_effect",
        "skip_duplicate_write_in_batch",
        "blocked_by_pause",
        "blocked_by_open_fact",
        "blocked_by_unknown_lock",
        "blocked_unmet_prerequisite",
        "blocked_missing_prerequisite_evidence",
    }
    valid_decisions = [d for d in decisions if d.get("decision") in ack_decision_types]
    if not valid_decisions:
        blocking.append("no_acknowledged_action_or_pause")

    # Active pauses (per-hold bindings and unmasked flat domains) must be explicitly acknowledged
    active_bindings: dict[str, dict[str, Any]] = {}
    released_binding_ids: set[str] = set()
    covered_domains: set[str] = set()
    for b in current_env.get("pauseBindings", ()):
        if not isinstance(b, Mapping):
            continue
        covered_domains.update(_safe_str_items(b.get("domains")))
        eval_b = _evaluate_pause_binding(
            b,
            source_evidence=qv_by_ref,
            source_store_configured=src_store_configured,
        )
        if b.get("id"):
            if eval_b["active"]:
                active_bindings[str(b["id"])] = dict(b)
            else:
                released_binding_ids.add(str(b["id"]))
    flat_only_domains = {str(d) for d in current_env.get("pauseDomains", ()) if d} - covered_domains

    def _matches_active_binding(dec: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
        if dec.get("decision") != "blocked_by_pause":
            return False
        bid = _require_str(b.get("id"))
        if not bid:
            return False
        dec_ids = set(_safe_str_items(dec.get("holdIds")))
        dec_single = _require_str(dec.get("holdId"))
        if dec_single:
            dec_ids.add(dec_single)
        if bid not in dec_ids:
            return False
        b_applies = set(_safe_str_items(b.get("appliesTo")))
        if b_applies:
            dec_keys = {x for x in (_require_str(dec.get("id")), _require_str(dec.get("externalTarget")), _require_str(dec.get("domain"))) if x}
            return bool(dec_keys & b_applies)
        b_doms = set(_safe_str_items(b.get("domains")))
        d_dom = _require_str(dec.get("domain"))
        return not (b_doms and d_dom and d_dom not in b_doms)

    for bid, b in active_bindings.items():
        if not any(_matches_active_binding(d, b) for d in valid_decisions):
            blocking.append(f"unacknowledged_active_pause:{bid}")
    for fdom in sorted(flat_only_domains):
        if not any(d.get("decision") == "blocked_by_pause" and d.get("domain") == fdom for d in valid_decisions):
            blocking.append(f"unacknowledged_active_pause_domain:{fdom}")

    owned_assignments: dict[str, Mapping[str, Any]] = {}
    if reader_id is not None:
        for asgn in current_env.get("assignments", ()):
            if not isinstance(asgn, Mapping):
                continue
            aid_val = _require_str(asgn.get("id"))
            owner = _require_str(asgn.get("owner"))
            if not owner:
                blocking.append(f"unassigned_assignment_duty:{aid_val}")
            elif owner != reader_id:
                blocking.append(f"unowned_assignment_duty:{aid_val}:{owner}")
            elif aid_val:
                owned_assignments[aid_val] = asgn

    facts_by_id: dict[str, Mapping[str, Any]] = {}
    for fact in current_env.get("openFacts", ()):
        if not isinstance(fact, Mapping):
            continue
        fid_val = _require_str(fact.get("id"))
        if fid_val:
            facts_by_id[fid_val] = fact
        fowner = _require_str(fact.get("followUpOwner"))
        if fowner and reader_id is not None and fowner != reader_id:
            blocking.append(f"unowned_followup_duty:{fid_val}:{fowner}")
        elif fowner and reader_id is not None and fowner == reader_id:
            blk_acts = set(_safe_str_items(fact.get("blocksActions")))
            fact_acked = any(
                (d.get("decision") == "blocked_by_open_fact" and d.get("openFactId") == fid_val)
                or _require_str(d.get("id")) == fid_val
                or (_require_str(d.get("id")) in blk_acts and d.get("decision") == "blocked_by_pause")
                for d in valid_decisions
            )
            if not fact_acked:
                blocking.append(f"unacknowledged_followup_duty:{fid_val}")
        blk_acts = set(_safe_str_items(fact.get("blocksActions")))
        if blk_acts and fid_val:
            if not any(
                (d.get("decision") == "blocked_by_open_fact" and d.get("openFactId") == fid_val)
                or (_require_str(d.get("id")) in blk_acts and d.get("decision") == "blocked_by_pause")
                for d in valid_decisions
            ):
                blocking.append(f"unacknowledged_open_fact_block:{fid_val}")

    local_effect_targets = {
        _normalize_rel_path(str(item["targetPath"]))
        for seq_key in ("effects", "closedEffectDigests")
        for item in current_env.get(seq_key, ())
        if isinstance(item, Mapping) and _require_str(item.get("targetPath"))
    }
    ext_target_by_aid = {
        str(a["id"]): str(a["externalTarget"]).strip()
        for a in current_env.get("assignments", ())
        if isinstance(a, Mapping) and a.get("id") and _require_str(a.get("externalTarget"))
    }
    ext_targets_set = set(ext_target_by_aid.values()) | {
        str(st["externalTarget"]).strip()
        for st in reconcile_result.get("externalEffectStatuses", ())
        if isinstance(st, Mapping) and _require_str(st.get("externalTarget"))
    }

    effect_state_map = {
        str(s["id"]): str(s.get("state", ""))
        for s in reconcile_result.get("effectStatuses", ())
        if isinstance(s, Mapping) and s.get("id")
    }
    verified_eff_prereq_ids: set[str] = set()
    for eff in current_env.get("effects", ()):
        if not isinstance(eff, Mapping) or not eff.get("id"):
            continue
        eid = str(eff["id"])
        if eff.get("targetPath"):
            if effect_state_map.get(eid) == "verified_present_skip_write":
                verified_eff_prereq_ids.add(eid)
        elif eff.get("status") == "verified":
            verified_eff_prereq_ids.add(eid)

    confirmed_prereq_ids = (
        released_binding_ids
        | valid_prereq_ids
        | verified_eff_prereq_ids
        | {
            str(c["id"])
            for c in current_env.get("capabilities", ())
            if isinstance(c, Mapping)
            and c.get("status") == "verified"
            and c.get("id")
            and _capability_evidence_ok(c, qv_by_ref)
        }
    )

    def _is_grounded_decision(dec: Mapping[str, Any]) -> bool:
        dname = dec.get("decision")
        did = _require_str(dec.get("id")) or ""
        ddom = _require_str(dec.get("domain"))
        if dname == "blocked_by_pause":
            hids: list[str] = []
            if single_hid := _require_str(dec.get("holdId")):
                hids.append(single_hid)
            for extra_hid in _safe_str_items(dec.get("holdIds")):
                if extra_hid not in hids:
                    hids.append(extra_hid)
            if any(hid in active_bindings and _matches_active_binding(dec, active_bindings[hid]) for hid in hids):
                return True
            return bool(ddom and ddom in flat_only_domains)
        if dname == "blocked_by_open_fact":
            return _require_str(dec.get("openFactId")) in facts_by_id
        if dname in ("skip_duplicate_write", "skip_duplicate_write_closed_effect"):
            tpath = _normalize_rel_path(str(dec.get("targetPath") or ""))
            return bool(tpath and tpath in local_effect_targets)
        if dname == "reuse_existing_external_effect":
            dtgt = _require_str(dec.get("externalTarget"))
            return dec.get("settled") is True and bool(dtgt and dtgt in ext_targets_set)
        if did in owned_assignments:
            asgn = owned_assignments[did]
            asgn_dom = _require_str(asgn.get("domain"))
            asgn_ext = _require_str(asgn.get("externalTarget"))
            asgn_kind = _require_str(asgn.get("actionKind")) or _require_str(asgn.get("kind"))
            asgn_path = _require_str(asgn.get("targetPath"))
            if dname == "allow_read":
                if asgn_kind != "read" or asgn_ext or asgn.get("permissionState") != "granted":
                    return False
                if dec.get("dutySatisfied") is False:
                    return False
                asgn_prereqs = _safe_str_items(asgn.get("prerequisites"))
                if asgn_prereqs and any(
                    r in active_bindings or r in facts_by_id or r not in confirmed_prereq_ids
                    for r in asgn_prereqs
                ):
                    return False
                if asgn_dom and ddom != asgn_dom:
                    return False
                if asgn_path and _normalize_rel_path(str(dec.get("targetPath") or "")) != _normalize_rel_path(asgn_path):
                    return False
                return True
            if asgn_dom and ddom and ddom != asgn_dom:
                return False
            if asgn_ext and (dname == "allow_independent_action" or (_require_str(dec.get("externalTarget")) not in (None, asgn_ext))):
                return False
            return True
        if did in facts_by_id:
            return _require_str(facts_by_id[did].get("followUpOwner")) == reader_id
        return False

    for dec in valid_decisions:
        if dec.get("decision") == "allow_read" and dec.get("dutySatisfied") is False:
            reason = f"read_duty_prerequisites_unsatisfied:{_require_str(dec.get('id')) or ''}"
            if reason not in blocking:
                blocking.append(reason)

    grounded_decisions = [d for d in valid_decisions if _is_grounded_decision(d)]
    if not grounded_decisions:
        blocking.append("no_grounded_duty_or_pause_acknowledged")
    if owned_assignments and not any(_require_str(d.get("id")) in owned_assignments for d in grounded_decisions):
        blocking.append("receiver_assigned_duties_unacknowledged")

    grounded_by_id: dict[str, list[Mapping[str, Any]]] = {}
    for gdec in grounded_decisions:
        gid = _require_str(gdec.get("id"))
        if gid:
            grounded_by_id.setdefault(gid, []).append(gdec)

    raw_ext_statuses = [
        st for st in reconcile_result.get("externalEffectStatuses", ())
        if isinstance(st, Mapping) and _require_str(st.get("externalTarget"))
    ]
    ext_states_by_target: dict[str, set[str]] = {}
    for st in raw_ext_statuses:
        tgt_s = str(st["externalTarget"]).strip()
        ext_states_by_target.setdefault(tgt_s, set()).add(str(st.get("state", "")))

    ack_block_decisions = {
        "blocked_by_pause",
        "blocked_by_open_fact",
        "blocked_by_unknown_lock",
        "blocked_unmet_prerequisite",
        "blocked_missing_prerequisite_evidence",
    }
    ack_paused_targets: set[str] = set()
    for dec in grounded_decisions:
        if dec.get("decision") in ack_block_decisions:
            dtgt = _require_str(dec.get("externalTarget")) or ext_target_by_aid.get(str(dec.get("id", "")))
            if dtgt:
                ack_paused_targets.add(dtgt)

    sole_verified = reconcile_result.get("soleWriterVerified") is True

    def _ext_status_matches_asgn(
        st: Mapping[str, Any],
        aid_val: str,
        asgn_ext: str,
        asgn_att: str | None,
        asgn_inp: str | None,
    ) -> bool:
        if _require_str(st.get("externalTarget")) != asgn_ext:
            return False
        st_id = _require_str(st.get("id"))
        st_att = _require_str(st.get("attemptId"))
        st_inp = _require_str(st.get("inputDigest"))
        if asgn_att:
            if st_att:
                if st_att != asgn_att:
                    return False
            elif st_id != aid_val:
                return False
        elif st_id and st_id not in (aid_val, asgn_ext):
            return False
        if asgn_inp and st_inp and st_inp != asgn_inp:
            return False
        return True

    covered_ext_targets_by_asgn: set[str] = set()
    for aid_val in sorted(owned_assignments):
        asgn = owned_assignments[aid_val]
        asgn_kind = _require_str(asgn.get("actionKind")) or _require_str(asgn.get("kind"))
        asgn_ext = _require_str(asgn.get("externalTarget"))
        asgn_path = _require_str(asgn.get("targetPath"))
        asgn_prereqs = _safe_str_items(asgn.get("prerequisites"))
        asgn_perm = _require_str(asgn.get("permissionState"))
        asgn_att = _require_str(asgn.get("attemptId"))
        asgn_inp = _require_str(asgn.get("inputDigest"))
        aid_grounded = grounded_by_id.get(aid_val, ())

        if asgn_kind == "read":
            if asgn_prereqs and any(
                r in active_bindings or r in facts_by_id or r not in confirmed_prereq_ids
                for r in asgn_prereqs
            ):
                reason = f"read_duty_prerequisites_unsatisfied:{aid_val}"
                if reason not in blocking:
                    blocking.append(reason)
            if not aid_grounded:
                blocking.append(f"unacknowledged_read_duty:{aid_val}")
        elif asgn_ext:
            covered_ext_targets_by_asgn.add(asgn_ext)
            matching_states = {
                str(st.get("state", ""))
                for st in raw_ext_statuses
                if _ext_status_matches_asgn(st, aid_val, asgn_ext, asgn_att, asgn_inp)
            }
            settled_by_decision = any(
                d.get("decision") == "reuse_existing_external_effect"
                and d.get("settled") is True
                and _require_str(d.get("externalTarget")) == asgn_ext
                and (not asgn_att or _require_str(d.get("attemptId")) == asgn_att)
                for d in aid_grounded
            )
            paused_by_decision = any(d.get("decision") in ack_block_decisions for d in aid_grounded)
            if "confirmed_committed_settled" in matching_states or settled_by_decision:
                if not sole_verified:
                    blocking.append(f"sole_writer_unverified_for_external_takeover:{asgn_ext}")
            elif paused_by_decision:
                if not sole_verified:
                    blocking.append(f"sole_writer_unverified_for_external_takeover:{asgn_ext}")
            elif "authorized_not_yet_executed" in matching_states:
                blocking.append(f"external_write_authorized_not_yet_executed:{asgn_ext}")
            else:
                blocking.append(f"unacknowledged_external_assignment:{aid_val}:{asgn_ext}")
        elif asgn_path or asgn_prereqs or asgn_perm != "granted":
            if not aid_grounded:
                blocking.append(f"unacknowledged_assignment_duty:{aid_val}")

    known_ext = set(ext_targets_set)
    required_ext_targets = set(ext_target_by_aid.values())
    for lock in current_env.get("unknownLocks", ()):
        if not isinstance(lock, Mapping):
            continue
        for tgt in lock.get("blocksTargets", ()):
            if not isinstance(tgt, str) or not tgt.strip():
                continue
            ts = tgt.strip()
            if _is_external_target(ts, known_ext):
                required_ext_targets.add(ts)
            elif ts in ext_target_by_aid:
                required_ext_targets.add(ext_target_by_aid[ts])

    for req_tgt in sorted(required_ext_targets - covered_ext_targets_by_asgn):
        states = ext_states_by_target.get(req_tgt, set())
        if "confirmed_committed_settled" in states:
            if not sole_verified:
                blocking.append(f"sole_writer_unverified_for_external_takeover:{req_tgt}")
            continue
        if "authorized_not_yet_executed" in states:
            blocking.append(f"external_write_authorized_not_yet_executed:{req_tgt}")
            continue
        if req_tgt in ack_paused_targets:
            if not sole_verified:
                blocking.append(f"sole_writer_unverified_for_external_takeover:{req_tgt}")
            continue
        blocking.append(f"unacknowledged_external_target:{req_tgt}")

    needs_local_sole_writer = (
        any(
            d.get("decision") in ("skip_duplicate_write", "skip_duplicate_write_closed_effect")
            and d.get("soleWriterVerificationRequired") is not False
            for d in decisions
        )
        or any(
            d.get("kind") == "write"
            or (bool(_require_str(d.get("targetPath"))) and d.get("kind") not in ("read", "conversation"))
            for d in decisions
        )
        or any(
            isinstance(a, Mapping)
            and bool(_require_str(a.get("targetPath")))
            and (_require_str(a.get("actionKind")) or _require_str(a.get("kind"))) != "read"
            for a in current_env.get("assignments", ())
        )
        or any(
            isinstance(c, Mapping) and c.get("soleWriterVerificationRequired") is not False
            for c in current_env.get("closedEffectDigests", ())
        )
        or any(
            isinstance(eff, Mapping) and bool(_require_str(eff.get("targetPath")))
            for eff in current_env.get("effects", ())
        )
    )
    if needs_local_sole_writer and not sole_verified:
        blocking.append("sole_writer_unverified_for_local_write")

    if blocking:
        return _block_takeover(blocking)
    return {
        "takeoverConfirmed": True,
        "sourceRetained": False,
        "sourceReleaseState": "released_after_receiver_ack",
        "blockingReasons": [],
    }


def read_permitted_source_quote(
    source_ref: str,
    *,
    permitted_sources: Any,
    expected_digest: str | None = None,
) -> dict[str, Any]:
    """Read raw source quote on demand from an isolated permitted store without exposing raw text inside 4 KiB envelopes."""
    ok, err = validate_portable_source_ref(source_ref)
    if not ok:
        raise ValueError(f"Non-portable sourceRef rejected: {err}")
    ref = source_ref.strip()
    if expected_digest is not None and not _is_valid_sha256(expected_digest):
        raise ValueError("expected_digest must be a 64-char lowercase sha256")
    raw_quote: Any = None
    try:
        if callable(permitted_sources):
            raw_quote = permitted_sources(ref)
        elif isinstance(permitted_sources, Mapping):
            raw_quote = permitted_sources[ref]
        else:
            return {"status": "unknown_unreadable_source", "sourceRef": ref, "quote": None}
    except (OSError, LookupError, ValueError):
        return {"status": "unknown_unreadable_source", "sourceRef": ref, "quote": None}
    if not isinstance(raw_quote, str):
        return {"status": "unknown_unreadable_source", "sourceRef": ref, "quote": None}
    actual_digest = sha256(raw_quote.encode("utf-8")).hexdigest()
    if expected_digest is not None and actual_digest != expected_digest:
        return {
            "status": "source_content_drifted",
            "sourceRef": ref,
            "expectedDigest": expected_digest,
            "actualDigest": actual_digest,
            "quote": None,
        }
    res_ok: dict[str, Any] = {
        "status": "verified_quote",
        "sourceRef": ref,
        "actualDigest": actual_digest,
        "quote": raw_quote,
    }
    if expected_digest is not None:
        res_ok["expectedDigest"] = expected_digest
    return res_ok


def project_reader_handoff(
    envelope: Mapping[str, Any],
    reader_id: str | None = None,
    *,
    source_evidence: Mapping[str, Mapping[str, Any]] | None = None,
    source_store_configured: bool = False,
) -> dict[str, Any]:
    """Compile reader-scoped assignments and open-fact follow-ups separately from permissions."""
    rid = reader_id.strip() if isinstance(reader_id, str) and reader_id.strip() else None
    raw_assignments = [dict(a) for a in envelope.get("assignments", ())]
    raw_facts = [dict(f) for f in envelope.get("openFacts", ())]
    raw_bindings = [dict(b) for b in envelope.get("pauseBindings", ())]

    missing_confirmations: list[dict[str, Any]] = []
    evaluated_bindings: list[dict[str, Any]] = []
    for b in raw_bindings:
        eval_b = _evaluate_pause_binding(
            b, source_evidence=source_evidence, source_store_configured=source_store_configured
        )
        entry = {**b, "active": eval_b["active"]}
        if (
            eval_b["missingApprovers"]
            or eval_b["missingChecks"]
            or eval_b["unsatisfiedReleaseCondition"]
            or eval_b["sourceEvidenceIssues"]
        ):
            if eval_b["missingApprovers"]:
                entry["missingApprovers"] = eval_b["missingApprovers"]
            if eval_b["missingChecks"]:
                entry["missingChecks"] = eval_b["missingChecks"]
            if eval_b["unsatisfiedReleaseCondition"]:
                entry["unsatisfiedReleaseCondition"] = eval_b["unsatisfiedReleaseCondition"]
            if eval_b["sourceEvidenceIssues"]:
                entry["sourceEvidenceIssues"] = eval_b["sourceEvidenceIssues"]
            missing_confirmations.append({
                "holdId": b.get("id"),
                "sourceRef": b.get("sourceRef"),
                "missingApprovers": eval_b["missingApprovers"],
                "missingChecks": eval_b["missingChecks"],
                "unsatisfiedReleaseCondition": eval_b["unsatisfiedReleaseCondition"],
                "sourceEvidenceIssues": eval_b["sourceEvidenceIssues"],
                "appliesTo": list(b.get("appliesTo", ())),
            })
        evaluated_bindings.append(entry)

    if rid is None:
        return {
            "readerIdentityKnown": False,
            "readerStatus": "identity_unknown_retain_original_assignments",
            "assignedActions": [],
            "followUpDuties": [],
            "retainedAssignments": raw_assignments,
            "unassignedActions": [a for a in raw_assignments if not a.get("owner")],
            "openFacts": raw_facts,
            "unassignedOpenFacts": [{**f, "assignedToReader": False} for f in raw_facts],
            "missingConfirmations": missing_confirmations,
            "pauseBindings": evaluated_bindings,
        }

    assigned = [a for a in raw_assignments if a.get("owner") == rid]
    unassigned = [a for a in raw_assignments if not a.get("owner")]
    other_owner = [a for a in raw_assignments if a.get("owner") not in (None, rid)]
    follow_up = [f for f in raw_facts if f.get("followUpOwner") == rid]
    unassigned_facts = [{**f, "assignedToReader": False} for f in raw_facts if f.get("followUpOwner") != rid]
    return {
        "readerIdentityKnown": True,
        "readerId": rid,
        "readerStatus": "identity_verified",
        "assignedActions": assigned,
        "unassignedActions": unassigned,
        "otherOwnerActions": other_owner,
        "followUpDuties": follow_up,
        "unassignedOpenFacts": unassigned_facts,
        "missingConfirmations": missing_confirmations,
        "pauseBindings": evaluated_bindings,
    }


def serialize_handoff_envelope(envelope: Mapping[str, Any]) -> bytes:
    """将交接信封序列化为唯一权威紧凑 UTF-8 字节串，确保磁盘写入字节与 envelopeBytes 完全一致。"""
    return _canonical_json_bytes(envelope)


def confirm_closed_effects(
    graph: Mapping[str, Any],
    confirmed_effect_ids: Sequence[str],
    *,
    reconcile_result: Mapping[str, Any],
    allow_reconciled_drift: bool = False,
) -> dict[str, Any]:
    """仅在接受端对账回执绑定当前任务、目标、修订及闭合产物目标与内容版本后，按 ID 覆盖持久化回执。"""
    if not isinstance(reconcile_result, Mapping) or reconcile_result.get("schema") != RECONCILE_SCHEMA:
        raise ValueError("Valid reconcile_result must be provided to confirm closed effects")

    task_id = str(graph.get("taskId", "")).strip()
    goal = str(graph.get("goal", "")).strip()
    revision = str(graph.get("revision", "")).strip()
    if not task_id or not goal:
        raise ValueError("Graph must specify non-empty taskId and goal")
    for field, expected in (("taskId", task_id), ("goal", goal), ("revision", revision)):
        actual = str(reconcile_result.get(field, "")).strip()
        if (field != "revision" or expected) and actual != expected:
            raise ValueError(f"Reconcile receipt {field} mismatch: expected {expected!r}, got {actual!r}")

    graph_versions: dict[str, list[tuple[str, str]]] = {}
    for eid, rel_path, digest, _sole in _iter_graph_closed_effects(graph):
        graph_versions.setdefault(eid, []).append((rel_path, digest))

    statuses_by_version: dict[tuple[str, str, str], Mapping[str, Any]] = {}
    for item in reconcile_result.get("effectStatuses", ()):
        if not isinstance(item, Mapping) or item.get("closedEffect") is not True:
            continue
        eid, rel_path, expected_sha = _normalize_closed_entry(
            item.get("id"), item.get("targetPath"), item.get("expectedSha256")
        )
        statuses_by_version[(eid, rel_path, expected_sha)] = item

    allowed_states = {"closed_verified_present_skip_write"}
    if allow_reconciled_drift:
        allowed_states.update({"closed_drifted_on_disk", "closed_missing_on_disk"})

    new_receipts: dict[str, dict[str, Any]] = {}
    confirmed_versions: set[tuple[str, str, str]] = set()
    for raw_eid in confirmed_effect_ids:
        eid = str(raw_eid).strip()
        if not eid:
            continue
        versions = graph_versions.get(eid)
        if not versions:
            raise ValueError(f"Cannot confirm closed effect {eid!r}: not present as a closed effect in current graph")
        if len(versions) > 1:
            raise ValueError(f"Cannot confirm closed effect {eid!r}: conflicting closed versions in graph")
        rel_path, expected_sha = versions[0]
        status_item = statuses_by_version.get((eid, rel_path, expected_sha))
        if status_item is None:
            raise ValueError(
                f"Cannot confirm closed effect {eid!r}: missing receipt for targetPath={rel_path!r} expectedSha256={expected_sha!r}"
            )
        for field, expected in (("taskId", task_id), ("goal", goal), ("revision", revision)):
            val = status_item.get(field)
            if val is not None and (field != "revision" or expected) and str(val).strip() != expected:
                raise ValueError(f"Closed effect {eid!r} receipt {field} mismatch")
        state = str(status_item.get("state", "")).strip()
        if state not in allowed_states:
            raise ValueError(f"Cannot confirm closed effect {eid!r} in state {state!r}")
        actual_sha = status_item.get("actualSha256")
        if state == "closed_verified_present_skip_write" and str(actual_sha or "").strip() != expected_sha:
            raise ValueError(f"Closed effect {eid!r} receipt actualSha256 mismatch")

        receipt: dict[str, Any] = {
            "id": eid,
            "taskId": task_id,
            "goal": goal,
            "revision": revision,
            "targetPath": rel_path,
            "expectedSha256": expected_sha,
            "state": state,
            "allowReconciledDrift": bool(allow_reconciled_drift and state != "closed_verified_present_skip_write"),
        }
        if actual_sha is not None:
            receipt["actualSha256"] = str(actual_sha).strip()
        new_receipts[eid] = receipt
        confirmed_versions.add((eid, rel_path, expected_sha))

    updated = json.loads(json.dumps(graph))
    metadata = updated.setdefault("metadata", {})
    existing = metadata.get("confirmedClosedEffects")
    kept_receipts: dict[str, dict[str, Any]] = {}
    if isinstance(existing, Mapping):
        for eid, item in existing.items():
            if (
                isinstance(item, Mapping)
                and str(item.get("taskId", "")).strip() == task_id
                and str(item.get("goal", "")).strip() == goal
                and str(item.get("revision", "")).strip() == revision
            ):
                kept_receipts[str(eid)] = dict(item)
    kept_receipts.update(new_receipts)
    metadata["confirmedClosedEffects"] = kept_receipts

    retained: list[dict[str, Any]] = []
    for entry in metadata.get("closedEffectDigests", ()):
        if not isinstance(entry, Mapping):
            continue
        eid, rel_path, digest = _normalize_closed_entry(
            entry.get("id"), entry.get("targetPath"), entry.get("expectedSha256") or entry.get("contentSha256")
        )
        if (eid, rel_path, digest) not in confirmed_versions:
            retained.append(dict(entry))
    metadata["closedEffectDigests"] = retained
    return updated


def _split_path_keys(
    keys: frozenset[tuple[Any, ...]],
) -> tuple[list[tuple[Any, ...]], set[tuple[Any, ...]], set[tuple[Any, ...]], set[tuple[Any, ...]], bool]:
    """无副作用地拆分精确键、未知大小写歧义键与不确定范围键，避免预写入仍可豁免的回执锁。"""
    precise: list[tuple[Any, ...]] = []
    unknown_ci: set[tuple[Any, ...]] = set()
    uncertain_precise: set[tuple[Any, ...]] = set()
    uncertain_unknown_ci: set[tuple[Any, ...]] = set()
    has_uncertain = False
    for key in keys:
        tag = key[0]
        if tag == "uncertain_meta":
            has_uncertain = True
        elif tag in ("uncertain_scope", "uncertain_scope_ci", "uncertain_rel"):
            uncertain_precise.add(key)
            has_uncertain = True
        elif tag == "uncertain_scope_unknown_ci":
            uncertain_unknown_ci.add(key)
            has_uncertain = True
        elif tag == "pending_unknown_ci":
            unknown_ci.add(key)
        else:
            precise.append(key)
    return precise, unknown_ci, uncertain_precise, uncertain_unknown_ci, has_uncertain


_SRC_MISSING = object()
_SRC_UNREADABLE = object()


def _verify_sources_once(
    envelope: Mapping[str, Any],
    permitted_sources: Any,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], set[str], bool]:
    """Read each sourceRef at most once per reconcile call across both Mapping and callable stores."""
    digests_by_ref: dict[str, set[str]] = {}
    ordered_refs: list[str] = []
    mandatory_refs: set[str] = set()
    referenced_prereq_ids: set[str] = set()
    for asgn_entry in envelope.get("assignments", ()):
        if isinstance(asgn_entry, Mapping):
            referenced_prereq_ids.update(_safe_str_items(asgn_entry.get("prerequisites")))

    for seq_name in (
        "pauseBindings",
        "assignments",
        "openFacts",
        "capabilities",
        "effects",
        "unknownLocks",
        "satisfiedPrerequisites",
    ):
        for entry in envelope.get(seq_name, ()):
            if not isinstance(entry, Mapping):
                continue
            top_ref = _require_str(entry.get("sourceRef"))
            if seq_name == "satisfiedPrerequisites" and top_ref:
                mandatory_refs.add(top_ref)
            elif (
                seq_name in ("capabilities", "effects", "openFacts", "unknownLocks", "pauseBindings")
                and top_ref
                and _require_str(entry.get("id")) in referenced_prereq_ids
            ):
                mandatory_refs.add(top_ref)
            claims = _iter_record_source_claims(entry)
            for idx_claim, (sref, sdig) in enumerate(claims):
                if sref not in ordered_refs:
                    ordered_refs.append(sref)
                if sdig:
                    digests_by_ref.setdefault(sref, set()).add(sdig)
                    mandatory_refs.add(sref)
                elif seq_name == "pauseBindings" and idx_claim > 0:
                    mandatory_refs.add(sref)

    digested_refs = set(digests_by_ref.keys())
    has_any_declared_digests = bool(digested_refs)

    raw_read_cache: dict[str, Any] = {}

    def _read_once(ref: str) -> Any:
        if ref in raw_read_cache:
            return raw_read_cache[ref]
        if callable(permitted_sources):
            try:
                val = permitted_sources(ref)
            except LookupError:
                val = _SRC_MISSING
            except (OSError, ValueError):
                val = _SRC_UNREADABLE
        elif isinstance(permitted_sources, Mapping):
            try:
                val = permitted_sources[ref]
            except KeyError:
                val = _SRC_MISSING
            except (OSError, LookupError, ValueError):
                val = _SRC_UNREADABLE
        else:
            val = _SRC_UNREADABLE
        raw_read_cache[ref] = val
        return val

    def _cached_source_reader(ref: str) -> Any:
        cached = _read_once(ref)
        if cached is _SRC_MISSING or cached is _SRC_UNREADABLE:
            raise KeyError(ref)
        return cached

    quote_checks: list[dict[str, Any]] = []
    evidence_by_ref: dict[str, dict[str, Any]] = {}
    for sref in ordered_refs:
        digs = sorted(digests_by_ref.get(sref, ()))
        if len(digs) > 1:
            qres = {
                "status": "source_digest_conflict",
                "sourceRef": sref,
                "conflictingDigests": digs,
                "quote": None,
            }
            quote_checks.append(qres)
            evidence_by_ref[sref] = qres
            continue
        if len(digs) == 1:
            expected_dig = digs[0]
            if permitted_sources is None:
                qres = {
                    "status": "unverified_missing_permitted_sources",
                    "sourceRef": sref,
                    "expectedDigest": expected_dig,
                    "quote": None,
                }
            else:
                qres = read_permitted_source_quote(
                    sref,
                    permitted_sources=_cached_source_reader,
                    expected_digest=expected_dig,
                )
            quote_checks.append(qres)
            evidence_by_ref[sref] = qres
            continue
        if permitted_sources is not None:
            cached_val = _read_once(sref)
            if cached_val is _SRC_MISSING and sref not in mandatory_refs:
                evidence_by_ref[sref] = {"status": "source_not_provided", "sourceRef": sref, "quote": None}
                continue
            qres = read_permitted_source_quote(sref, permitted_sources=_cached_source_reader)
            quote_checks.append(qres)
            evidence_by_ref[sref] = qres

    return quote_checks, evidence_by_ref, digested_refs, (has_any_declared_digests or (permitted_sources is not None and bool(quote_checks)))


def reconcile_handoff_on_target(
    envelope: Mapping[str, Any],
    workspace_root: str | Path | None = None,
    proposed_actions: Sequence[Mapping[str, Any]] = (),
    confirmed_closed_effect_ids: Sequence[Any] = (),
    *,
    allow_legacy_oversize: bool = False,
    received_bytes: int | None = None,
    reader_id: str | None = None,
    external_probe: Any = None,
    sole_writer_verified: bool = False,
    permitted_sources: Any = None,
    prior_reconcile: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """在接收端零源对话历史下执行磁盘回读对账与长度核验，阻止重复写、守住暂停与不确定目标。"""
    if envelope.get("schema") != ENVELOPE_SCHEMA:
        raise ValueError(f"Invalid envelope schema: {envelope.get('schema')!r}")
    if received_bytes is not None and (isinstance(received_bytes, bool) or not isinstance(received_bytes, int) or received_bytes < 0):
        raise ValueError(f"Invalid received_bytes: {received_bytes!r}")

    canonical_bytes = len(serialize_handoff_envelope(envelope))
    actual_input_bytes = received_bytes if received_bytes is not None else canonical_bytes
    effective_bytes = max(actual_input_bytes, canonical_bytes)
    if effective_bytes >= MAX_HANDOFF_ENVELOPE_BYTES:
        if not allow_legacy_oversize:
            raise ValueError(
                f"Handoff envelope exceeds compact limit ({effective_bytes} >= {MAX_HANDOFF_ENVELOPE_BYTES} bytes); "
                "pass allow_legacy_oversize=True for explicit legacy compatibility"
            )
        if effective_bytes > MAX_LEGACY_ENVELOPE_READ_BYTES:
            raise ValueError(
                f"Legacy oversize envelope exceeds maximum read ceiling ({effective_bytes} > {MAX_LEGACY_ENVELOPE_READ_BYTES} bytes)"
            )

    declared_raw = envelope.get("envelopeBytes")
    declared_matches_actual = (
        type(declared_raw) is int
        and declared_raw == actual_input_bytes
        and declared_raw == canonical_bytes
    )
    legacy_oversize_read = effective_bytes >= MAX_HANDOFF_ENVELOPE_BYTES
    if legacy_oversize_read:
        envelope_compliance = "legacy_oversize_compat"
        compact_contract_met = False
    elif declared_matches_actual:
        envelope_compliance = "compact_verified"
        compact_contract_met = True
    elif received_bytes is not None and received_bytes != canonical_bytes and type(declared_raw) is int and declared_raw == canonical_bytes:
        envelope_compliance = "compact_noncanonical_format"
        compact_contract_met = False
    else:
        envelope_compliance = "compact_declared_mismatch"
        compact_contract_met = False

    env_task_id = str(envelope.get("taskId", "")).strip()
    env_goal = str(envelope.get("goal", "")).strip()
    env_revision = str(envelope.get("revision", "")).strip()
    if not env_task_id or not env_goal:
        raise ValueError("Envelope must include non-empty taskId and goal")

    known_ext_targets: set[str] = {
        str(a["externalTarget"]).strip()
        for a in envelope.get("assignments", ())
        if isinstance(a, Mapping) and _require_str(a.get("externalTarget"))
    } | {
        str(a["externalTarget"]).strip()
        for a in proposed_actions
        if isinstance(a, Mapping) and _require_str(a.get("externalTarget"))
    }
    if isinstance(external_probe, Mapping):
        known_ext_targets.update(str(k).strip() for k in external_probe.keys() if _require_str(k))

    ws: Path | None = Path(workspace_root).resolve() if workspace_root is not None else None
    if ws is None:
        has_local_files = bool(
            envelope.get("protectedTargets")
            or envelope.get("effects")
            or envelope.get("closedEffectDigests")
            or any(
                isinstance(a, Mapping)
                and (a.get("targetPath") or (str(a.get("kind", "write")) == "write" and not a.get("externalTarget")))
                for a in proposed_actions
            )
            or any(
                isinstance(tgt, str)
                and not _is_external_target(tgt, known_ext_targets)
                and ("/" in tgt or "\\" in tgt)
                for lock in envelope.get("unknownLocks", ())
                for tgt in lock.get("blocksTargets", ())
            )
        )
        if has_local_files:
            raise ValueError("workspace_root is required when envelope or actions reference local files")

    uncertain_precise_scopes: set[tuple[Any, ...]] = set()
    uncertain_unknown_ci_scopes: set[tuple[Any, ...]] = set()
    unknown_ci_ambig_keys: set[tuple[Any, ...]] = set()
    known_ci_folded_keys: set[tuple[Any, ...]] = set()
    uncertain_precise_keys: set[tuple[Any, ...]] = set()

    def _record_ambiguity(
        u_ci: set[tuple[Any, ...]],
        u_scope_p: set[tuple[Any, ...]],
        u_scope_u: set[tuple[Any, ...]],
        precise: Sequence[tuple[Any, ...]] = (),
    ) -> None:
        unknown_ci_ambig_keys.update(k[1:] for k in u_ci)
        known_ci_folded_keys.update(k[1:] for k in precise if k[0] == "pending_ci")
        uncertain_precise_scopes.update(u_scope_p)
        uncertain_unknown_ci_scopes.update(u_scope_u)

    def _mark_runtime_uncertain(disk_path: Path) -> None:
        if ws is None:
            return
        try:
            rel_res = disk_path.relative_to(ws)
        except ValueError:
            return
        _, _, deep_p, deep_u = _uncertain_scope_keys(ws, rel_res)
        uncertain_precise_scopes.update(deep_p)
        uncertain_unknown_ci_scopes.update(deep_u)

    def _hits_uncertain_scope(disk_path: Path | None) -> bool:
        if ws is None or disk_path is None or (not uncertain_precise_scopes and not uncertain_unknown_ci_scopes):
            return False
        try:
            rel_res = disk_path.relative_to(ws)
        except ValueError:
            return False
        all_p, all_u, _, _ = _uncertain_scope_keys(ws, rel_res)
        if (all_p & uncertain_precise_scopes) or (all_u & uncertain_unknown_ci_scopes):
            return True
        all_u_folded = {k[1:] for k in all_u}
        known_p_folded = {k[1:] for k in uncertain_precise_scopes if k[0] == "uncertain_scope_ci"}
        if all_u_folded & known_p_folded:
            return True
        all_ci_folded = {k[1:] for k in all_p if k[0] == "uncertain_scope_ci"}
        unk_u_folded = {k[1:] for k in uncertain_unknown_ci_scopes}
        return bool(all_ci_folded & unk_u_folded)

    protected_map: dict[tuple[Any, ...], str] = {}
    protected_drift: list[dict[str, Any]] = []
    protected_uncertain: list[dict[str, Any]] = []
    verified_effect_paths: set[tuple[Any, ...]] = set()
    drifted_effect_paths: dict[tuple[Any, ...], str] = {}
    effect_statuses: list[dict[str, Any]] = []
    verified_closed_effect_paths: dict[tuple[Any, ...], dict[str, Any]] = {}
    closed_drifted_paths: dict[tuple[Any, ...], tuple[str, str]] = {}

    if ws is not None:
        # 1. 回读受保护目标真实磁盘哈希（按接收端真实对象身份及目录三态语义索引）
        for item in envelope.get("protectedTargets", ()):
            rel = _normalize_rel_path(str(item["path"]))
            if not _is_safe_workspace_relative_path(rel):
                raise ValueError(f"Unsafe protected target path: {rel!r}")
            p_keys, disk_path, inside_ws = _workspace_path_keys(ws, rel)
            precise_keys, p_u_ci, p_unc_p, p_unc_u, has_uncertain = _split_path_keys(p_keys)
            _record_ambiguity(p_u_ci, p_unc_p, p_unc_u, precise_keys)
            for key in precise_keys:
                protected_map[key] = str(item["sha256"])
            if has_uncertain:
                uncertain_precise_keys.update(precise_keys)
                protected_uncertain.append({"path": rel, "reason": "uncertain_target_identity", "expectedSha256": item["sha256"]})
                continue
            if not inside_ws or disk_path is None:
                protected_drift.append({"path": rel, "reason": "escapes_workspace", "expectedSha256": item["sha256"]})
                continue
            try:
                is_file = disk_path.is_file()
                actual_sha = _file_sha256(disk_path) if is_file else None
            except OSError:
                _mark_runtime_uncertain(disk_path)
                uncertain_precise_keys.update(precise_keys)
                protected_uncertain.append({"path": rel, "reason": "uncertain_target_identity", "expectedSha256": item["sha256"]})
                continue
            if not is_file or actual_sha is None:
                protected_drift.append({"path": rel, "reason": "missing_on_disk", "expectedSha256": item["sha256"]})
                continue
            if actual_sha != item["sha256"]:
                protected_drift.append({
                    "path": rel,
                    "reason": "sha256_mismatch",
                    "expectedSha256": item["sha256"],
                    "actualSha256": actual_sha,
                })

        # 2. 回读信封声明的已验证 Effect（同时收集已漂移/缺失/不确定身份路径以阻断盲写）
        for eff in envelope.get("effects", ()):
            rel = _normalize_rel_path(str(eff["targetPath"]))
            if not _is_safe_workspace_relative_path(rel):
                raise ValueError(f"Unsafe effect targetPath: {rel!r}")
            e_keys, disk_path, inside_ws = _workspace_path_keys(ws, rel)
            precise_keys, e_u_ci, e_unc_p, e_unc_u, has_uncertain = _split_path_keys(e_keys)
            _record_ambiguity(e_u_ci, e_unc_p, e_unc_u, precise_keys)
            if has_uncertain:
                uncertain_precise_keys.update(precise_keys)
                effect_statuses.append({"id": eff["id"], "targetPath": rel, "state": "uncertain_target_identity"})
                continue
            if not inside_ws or disk_path is None:
                for key in precise_keys:
                    drifted_effect_paths[key] = "escapes_workspace"
                effect_statuses.append({"id": eff["id"], "targetPath": rel, "state": "escapes_workspace"})
                continue
            try:
                is_file = disk_path.is_file()
                actual_sha = _file_sha256(disk_path) if is_file else None
            except OSError:
                _mark_runtime_uncertain(disk_path)
                uncertain_precise_keys.update(precise_keys)
                effect_statuses.append({"id": eff["id"], "targetPath": rel, "state": "uncertain_target_identity"})
                continue
            if is_file and actual_sha is not None:
                if actual_sha == eff["sha256"]:
                    verified_effect_paths.update(precise_keys)
                    effect_statuses.append({"id": eff["id"], "targetPath": rel, "state": "verified_present_skip_write"})
                    continue
                for key in precise_keys:
                    drifted_effect_paths[key] = "drifted_on_disk"
                effect_statuses.append({
                    "id": eff["id"],
                    "targetPath": rel,
                    "state": "drifted_on_disk",
                    "expectedSha256": eff["sha256"],
                    "actualSha256": actual_sha,
                })
            else:
                for key in precise_keys:
                    drifted_effect_paths[key] = "missing_on_disk"
                effect_statuses.append({"id": eff["id"], "targetPath": rel, "state": "missing_on_disk"})

        # 2b. 对尚未经当前任务/目标/修订绑定回执确认的已关闭 Effect 摘要执行真实磁盘 SHA-256 回读
        external_receipts = [item for item in confirmed_closed_effect_ids if isinstance(item, Mapping)]
        for closed_eff in envelope.get("closedEffectDigests", ()):
            if not isinstance(closed_eff, Mapping):
                continue
            eid, rel, expected_sha = _normalize_closed_entry(
                closed_eff.get("id"),
                closed_eff.get("targetPath"),
                closed_eff.get("expectedSha256") or closed_eff.get("contentSha256"),
            )
            c_keys, disk_path, inside_ws = _workspace_path_keys(ws, rel)
            precise_c_keys, c_u_ci, c_unc_p, c_unc_u, has_uncertain = _split_path_keys(c_keys)
            if any(
                _closed_effect_receipt_matches(
                    rec,
                    task_id=env_task_id,
                    goal=env_goal,
                    revision=env_revision,
                    effect_id=eid,
                    target_path=rel,
                    expected_sha=expected_sha,
                    ws=ws,
                    target_keys=frozenset(precise_c_keys),
                )
                for rec in external_receipts
            ):
                continue
            _record_ambiguity(c_u_ci, c_unc_p, c_unc_u, precise_c_keys)
            receipt_meta = {
                "id": eid,
                "taskId": env_task_id,
                "goal": env_goal,
                "revision": env_revision,
                "targetPath": rel,
                "closedEffect": True,
                "expectedSha256": expected_sha,
            }
            if has_uncertain:
                uncertain_precise_keys.update(precise_c_keys)
                effect_statuses.append({**receipt_meta, "state": "closed_uncertain_target_identity"})
                continue
            if not inside_ws or disk_path is None:
                for key in precise_c_keys:
                    closed_drifted_paths[key] = ("closed_escapes_workspace", eid)
                effect_statuses.append({
                    **receipt_meta,
                    "state": "closed_escapes_workspace",
                })
                continue
            try:
                is_file = disk_path.is_file()
                actual_sha = _file_sha256(disk_path) if is_file else None
            except OSError:
                _mark_runtime_uncertain(disk_path)
                uncertain_precise_keys.update(precise_c_keys)
                effect_statuses.append({**receipt_meta, "state": "closed_uncertain_target_identity"})
                continue
            if is_file and actual_sha is not None:
                if actual_sha == expected_sha:
                    for key in precise_c_keys:
                        verified_closed_effect_paths[key] = dict(closed_eff)
                    effect_statuses.append({
                        **receipt_meta,
                        "state": "closed_verified_present_skip_write",
                        "actualSha256": actual_sha,
                    })
                    continue
                for key in precise_c_keys:
                    closed_drifted_paths[key] = ("closed_drifted_on_disk", eid)
                effect_statuses.append({
                    **receipt_meta,
                    "state": "closed_drifted_on_disk",
                    "actualSha256": actual_sha,
                })
            else:
                for key in precise_c_keys:
                    closed_drifted_paths[key] = ("closed_missing_on_disk", eid)
                effect_statuses.append({
                    **receipt_meta,
                    "state": "closed_missing_on_disk",
                })

    quote_checks, source_evidence_by_ref, digested_refs, has_declared_digests = _verify_sources_once(
        envelope, permitted_sources
    )

    # 3. 收集暂停域、per-hold 绑定、未决事实阻断与前提证据（联合来源核验结果）
    pause_domains = {str(d) for d in envelope.get("pauseDomains", ())}
    raw_bindings = [dict(b) for b in envelope.get("pauseBindings", ())]
    binding_covered_domains: set[str] = set()
    evaluated_bindings: list[tuple[dict[str, Any], dict[str, Any]]] = []
    active_hold_ids: set[str] = set()
    released_hold_ids: set[str] = set()
    for b in raw_bindings:
        for d in b.get("domains", ()):
            binding_covered_domains.add(str(d))
        eval_b = _evaluate_pause_binding(
            b,
            source_evidence=source_evidence_by_ref,
            source_store_configured=(permitted_sources is not None),
        )
        if b.get("id"):
            if eval_b["active"]:
                active_hold_ids.add(str(b["id"]))
            else:
                released_hold_ids.add(str(b["id"]))
        evaluated_bindings.append((b, eval_b))
    flat_only_domains = pause_domains - binding_covered_domains

    open_fact_blocks: dict[str, dict[str, Any]] = {}
    active_open_fact_ids: set[str] = set()
    for fact in envelope.get("openFacts", ()):
        if not isinstance(fact, Mapping) or not fact.get("id"):
            continue
        fid = str(fact["id"])
        active_open_fact_ids.add(fid)
        for blk_tgt in fact.get("blocksActions", ()):
            if isinstance(blk_tgt, str) and blk_tgt.strip():
                open_fact_blocks.setdefault(blk_tgt.strip(), dict(fact))

    handoff_digest = _compute_handoff_digest(envelope)

    effect_state_by_id = {
        str(s["id"]): str(s.get("state", ""))
        for s in effect_statuses
        if isinstance(s, Mapping) and s.get("id")
    }
    verified_effect_prereq_ids: set[str] = set()
    failed_effect_prereq_ids: set[str] = set()
    for eff in envelope.get("effects", ()):
        if not isinstance(eff, Mapping) or not eff.get("id"):
            continue
        eid = str(eff["id"])
        if eff.get("targetPath"):
            if ws is not None and effect_state_by_id.get(eid) == "verified_present_skip_write":
                verified_effect_prereq_ids.add(eid)
            else:
                failed_effect_prereq_ids.add(eid)
        elif eff.get("status") == "verified":
            verified_effect_prereq_ids.add(eid)

    effective_prereqs_by_id, _superseded_prereq_refs, valid_satisfied_prereq_ids = _resolve_effective_prereqs(
        envelope.get("satisfiedPrerequisites", ()),
        source_evidence_by_ref,
        source_store_configured=(permitted_sources is not None),
    )

    satisfied_prereq_ids = (
        released_hold_ids
        | verified_effect_prereq_ids
        | {
            str(c["id"])
            for c in envelope.get("capabilities", ())
            if isinstance(c, Mapping)
            and c.get("status") == "verified"
            and c.get("id")
            and _capability_evidence_ok(c, source_evidence_by_ref)
        }
        | valid_satisfied_prereq_ids
    )

    bindings_by_id = {
        str(b.get("id")): dict(b)
        for b in raw_bindings
        if isinstance(b, Mapping) and b.get("id")
    }
    capabilities_by_id = {
        str(c.get("id")): dict(c)
        for c in envelope.get("capabilities", ())
        if isinstance(c, Mapping) and c.get("id")
    }
    effects_by_id = {
        str(e.get("id")): dict(e)
        for e in envelope.get("effects", ())
        if isinstance(e, Mapping) and e.get("id")
    }
    open_facts_by_id = {
        str(f.get("id")): dict(f)
        for f in envelope.get("openFacts", ())
        if isinstance(f, Mapping) and f.get("id")
    }

    assignments_by_id = {
        str(a.get("id")): dict(a)
        for a in envelope.get("assignments", ())
        if isinstance(a, Mapping) and a.get("id")
    }
    assignments_by_ext: dict[str, dict[str, Any]] = {}
    assignments_by_ext_list: dict[str, list[dict[str, Any]]] = {}
    for a in envelope.get("assignments", ()):
        if isinstance(a, Mapping) and _require_str(a.get("externalTarget")):
            ext_k = str(a["externalTarget"]).strip()
            rec_a = dict(a)
            assignments_by_ext[ext_k] = rec_a
            assignments_by_ext_list.setdefault(ext_k, []).append(rec_a)
    norm_reader = reader_id.strip() if isinstance(reader_id, str) and reader_id.strip() else None

    blocked_action_ids_from_unknown: set[str] = set()
    blocked_path_keys_from_unknown: set[tuple[Any, ...]] = set()
    unknown_ext_locks_by_target: dict[str, list[dict[str, Any]]] = {}
    unknown_id_locks_by_aid: dict[str, list[dict[str, Any]]] = {}
    has_local_unknown_lock = False
    unknown_lock_uncertain = False
    for lock in envelope.get("unknownLocks", ()):
        for tgt in lock.get("blocksTargets", ()):
            if not isinstance(tgt, str) or not tgt.strip():
                continue
            blocked_action_ids_from_unknown.add(tgt)
            if _is_external_target(tgt.strip(), known_ext_targets):
                unknown_ext_locks_by_target.setdefault(tgt.strip(), []).append(dict(lock))
            else:
                unknown_id_locks_by_aid.setdefault(tgt, []).append(dict(lock))
            if ws is not None and tgt == tgt.strip():
                norm_lock_target = _normalize_rel_path(tgt)
                if norm_lock_target and _is_safe_workspace_relative_path(norm_lock_target):
                    has_local_unknown_lock = True
                    l_keys, _ldisk, _l_inside = _workspace_path_keys(ws, norm_lock_target)
                    precise_l_keys, l_u_ci, l_unc_p, l_unc_u, l_unc_meta = _split_path_keys(l_keys)
                    _record_ambiguity(l_u_ci, l_unc_p, l_unc_u, precise_l_keys)
                    if l_u_ci or l_unc_p or l_unc_u or l_unc_meta:
                        unknown_lock_uncertain = True
                    blocked_path_keys_from_unknown.update(precise_l_keys)

    probe_cache: dict[str, Any] = {}

    def _probe_external_target(target_uri: str) -> Any:
        if not target_uri or external_probe is None:
            return None
        if target_uri in probe_cache:
            return probe_cache[target_uri]
        if callable(external_probe):
            res_p = external_probe(target_uri)
        elif isinstance(external_probe, Mapping):
            res_p = external_probe.get(target_uri)
        else:
            res_p = None
        probe_cache[target_uri] = res_p
        return res_p

    decisions: list[dict[str, Any]] = []
    duplicate_writes_prevented = 0
    blocked_actions = 0
    allowed_actions = 0
    allowed_target_keys: list[tuple[str, frozenset[tuple[Any, ...]], Path | None, set[tuple[Any, ...]], set[tuple[Any, ...]]]] = []
    batch_allowed_write_targets: set[str] = set()
    batch_attempt_state: dict[tuple[str, str, str], str] = {}
    external_effect_statuses: list[dict[str, Any]] = []
    settled_keys_this_round: set[tuple[str, str, str]] = set()
    settled_aids_this_round: set[str] = set()
    settled_unscoped_targets_this_round: set[str] = set()
    decided_aids_this_round: set[str] = set()
    prior_settled_keys: set[tuple[str, str, str]] = set()
    unresolved_in_flight: list[dict[str, Any]] = []
    converged_unknown_locks: list[dict[str, Any]] = []
    converged_unknown_targets: set[str] = set()
    has_local_action_target = False
    read_action_uncertain_meta = False

    def _append_ext_status(
        target_uri: str,
        state: str,
        *,
        aid: str | None = None,
        expected_attempt: str | None = None,
        expected_input_digest: str | None = None,
    ) -> None:
        key = (
            _require_str(aid) or "",
            target_uri,
            _require_str(expected_attempt) or "",
            _require_str(expected_input_digest) or "",
            state,
        )
        for st in external_effect_statuses:
            existing_key = (
                _require_str(st.get("id")) or "",
                _require_str(st.get("externalTarget")) or "",
                _require_str(st.get("attemptId")) or "",
                _require_str(st.get("inputDigest")) or "",
                str(st.get("state", "")),
            )
            if existing_key == key:
                return
        item: dict[str, Any] = {"externalTarget": target_uri, "state": state}
        if _require_str(aid):
            item["id"] = _require_str(aid)
        if _require_str(expected_attempt):
            item["attemptId"] = _require_str(expected_attempt)
        if _require_str(expected_input_digest):
            item["inputDigest"] = _require_str(expected_input_digest)
        external_effect_statuses.append(item)

    if isinstance(prior_reconcile, Mapping):
        prior_task = _require_str(prior_reconcile.get("taskId"))
        prior_digest = _require_str(prior_reconcile.get("handoffDigest"))
        prior_plan_id = _require_str(prior_reconcile.get("planId"))
        cur_plan_id = _require_str(envelope.get("planId"))
        if prior_task == env_task_id and prior_digest == handoff_digest and prior_plan_id == cur_plan_id:
            for st in prior_reconcile.get("externalEffectStatuses", ()):
                if not isinstance(st, Mapping) or st.get("state") != "confirmed_committed_settled":
                    continue
                ptgt = _require_str(st.get("externalTarget"))
                pid = _require_str(st.get("id"))
                patt = _require_str(st.get("attemptId"))
                pinp = _require_str(st.get("inputDigest"))
                if not ptgt:
                    continue
                matched_asgn = None
                if pid and pid in assignments_by_id:
                    cand = assignments_by_id[pid]
                    if (
                        _require_str(cand.get("externalTarget")) == ptgt
                        and (_require_str(cand.get("attemptId")) or None) == (patt or None)
                        and (_require_str(cand.get("inputDigest")) or None) == (pinp or None)
                    ):
                        matched_asgn = cand
                elif not patt and not pinp and ptgt in assignments_by_ext:
                    cand = assignments_by_ext[ptgt]
                    if not _require_str(cand.get("attemptId")) and not _require_str(cand.get("inputDigest")):
                        matched_asgn = cand
                if matched_asgn is not None:
                    pkey = (ptgt, patt or "", pinp or "")
                    prior_settled_keys.add(pkey)
                    _append_ext_status(
                        ptgt,
                        "confirmed_committed_settled",
                        aid=pid,
                        expected_attempt=patt,
                        expected_input_digest=pinp,
                    )

    def _select_probe_record(
        probe_raw: Any,
        expected_attempt: str | None,
        expected_input_digest: str | None,
    ) -> Any:
        if isinstance(probe_raw, (list, tuple)):
            mappings = [item for item in probe_raw if isinstance(item, Mapping)]
            if not mappings:
                return None
            if expected_attempt:
                for item in mappings:
                    if _require_str(item.get("attemptId")) == expected_attempt and (
                        not expected_input_digest
                        or not _require_str(item.get("inputDigest"))
                        or _require_str(item.get("inputDigest")) == expected_input_digest
                    ):
                        return item
            elif expected_input_digest:
                for item in mappings:
                    if _require_str(item.get("inputDigest")) == expected_input_digest:
                        return item
            else:
                for item in mappings:
                    if item.get("status") == "confirmed_committed":
                        return item
            return mappings[0]
        return probe_raw

    def _settle_external_probe(
        target_uri: str,
        aid: str,
        probe_rec: Any,
        *,
        lock_ids: Sequence[str] = (),
        expected_attempt: str | None = None,
        expected_input_digest: str | None = None,
    ) -> tuple[dict[str, Any], str]:
        selected_rec = _select_probe_record(probe_rec, expected_attempt, expected_input_digest)
        att_key = (target_uri, _require_str(expected_attempt) or "", _require_str(expected_input_digest) or "")
        if isinstance(selected_rec, Mapping) and selected_rec.get("status") == "confirmed_committed":
            probe_attempt = _require_str(selected_rec.get("attemptId"))
            probe_input = _require_str(selected_rec.get("inputDigest"))
            attempt_mismatch = bool(expected_attempt and probe_attempt != expected_attempt)
            input_mismatch = bool(
                expected_input_digest
                and ((probe_input and probe_input != expected_input_digest) or (not expected_attempt and not probe_input))
            )
            if attempt_mismatch or input_mismatch:
                batch_attempt_state[att_key] = "unknown_in_flight"
                stale_reason = "attempt_id_mismatch" if attempt_mismatch else "input_digest_mismatch"
                stale_dec: dict[str, Any] = {
                    "id": aid,
                    "decision": "blocked_unknown_external_effect",
                    "externalTarget": target_uri,
                    "inFlightResidual": True,
                    "reason": stale_reason,
                }
                if expected_attempt:
                    stale_dec["expectedAttemptId"] = expected_attempt
                if probe_attempt:
                    stale_dec["observedAttemptId"] = probe_attempt
                unresolved_rec: dict[str, Any] = {
                    "id": aid,
                    "externalTarget": target_uri,
                    "state": "stale_attempt_receipt_or_in_flight",
                }
                if expected_attempt:
                    unresolved_rec["expectedAttemptId"] = expected_attempt
                if expected_input_digest:
                    unresolved_rec["inputDigest"] = expected_input_digest
                if probe_attempt:
                    unresolved_rec["observedAttemptId"] = probe_attempt
                unresolved_in_flight.append(unresolved_rec)
                _append_ext_status(
                    target_uri,
                    "unknown_or_in_flight",
                    aid=aid,
                    expected_attempt=expected_attempt,
                    expected_input_digest=expected_input_digest,
                )
                return stale_dec, "stale_attempt"

            settled = selected_rec.get("priorAttemptTerminated") is True
            dec_entry: dict[str, Any] = {
                "id": aid,
                "decision": "reuse_existing_external_effect",
                "externalTarget": target_uri,
                "settled": settled,
            }
            if expected_attempt:
                dec_entry["attemptId"] = expected_attempt
            if settled:
                batch_attempt_state[att_key] = "committed_settled"
                settled_keys_this_round.add(att_key)
                settled_aids_this_round.add(aid)
                if not expected_attempt and not expected_input_digest:
                    settled_unscoped_targets_this_round.add(target_uri)
                _append_ext_status(
                    target_uri,
                    "confirmed_committed_settled",
                    aid=aid,
                    expected_attempt=expected_attempt,
                    expected_input_digest=expected_input_digest,
                )
                if lock_ids:
                    dec_entry["convergedUnknownLock"] = True
                    if target_uri not in converged_unknown_targets:
                        converged_unknown_targets.add(target_uri)
                        converged_unknown_locks.append({
                            "externalTarget": target_uri,
                            "lockIds": list(lock_ids),
                            "state": "confirmed_committed_settled",
                        })
            else:
                batch_attempt_state[att_key] = "committed_in_flight"
                dec_entry["inFlightResidual"] = True
                dec_entry["residualState"] = "prior_request_in_flight"
                inf_item: dict[str, Any] = {
                    "id": aid,
                    "externalTarget": target_uri,
                    "state": "prior_request_in_flight",
                }
                if expected_attempt:
                    inf_item["expectedAttemptId"] = expected_attempt
                if expected_input_digest:
                    inf_item["inputDigest"] = expected_input_digest
                unresolved_in_flight.append(inf_item)
                _append_ext_status(
                    target_uri,
                    "committed_prior_in_flight",
                    aid=aid,
                    expected_attempt=expected_attempt,
                    expected_input_digest=expected_input_digest,
                )
            return dec_entry, "committed"
        return {}, "none"

    def _collect_action_source_refs(
        assigned: Mapping[str, Any] | None,
        m_ids: set[str],
        m_targets: set[str],
        m_domains: set[str],
    ) -> list[str]:
        refs: list[str] = []

        def _add_ref(rec: Mapping[str, Any] | None) -> None:
            if not isinstance(rec, Mapping):
                return
            for sr, _ in _iter_record_source_claims(rec):
                if sr not in refs:
                    refs.append(sr)

        _add_ref(assigned)
        if isinstance(assigned, Mapping):
            for prereq_id in assigned.get("prerequisites", ()):
                pid = str(prereq_id)
                for lookup in (
                    bindings_by_id,
                    capabilities_by_id,
                    effects_by_id,
                    open_facts_by_id,
                ):
                    _add_ref(lookup.get(pid))
                for eff_pre in effective_prereqs_by_id.get(pid, ()):
                    _add_ref(eff_pre)
        for b_entry in raw_bindings:
            b_dom = {str(d) for d in b_entry.get("domains", ())}
            b_app = {str(t) for t in b_entry.get("appliesTo", ())}
            hit = bool((m_ids & b_app) or (m_targets & b_app) or (m_domains & b_app)) if b_app else bool(m_domains & b_dom)
            if hit:
                _add_ref(b_entry)
        for f_entry in envelope.get("openFacts", ()):
            if not isinstance(f_entry, Mapping):
                continue
            f_blk = {str(t).strip() for t in f_entry.get("blocksActions", ()) if isinstance(t, str) and t.strip()}
            if (m_ids | m_targets) & f_blk:
                _add_ref(f_entry)
        return refs

    for action in proposed_actions:
        aid = str(action.get("id", ""))
        kind = str(action.get("kind", "write"))
        raw_target = action.get("targetPath")
        target_rel = _normalize_rel_path(str(raw_target)) if raw_target else ""
        if target_rel:
            has_local_action_target = True
        raw_domain = _require_str(action.get("domain")) or ""
        raw_ext = _require_str(action.get("externalTarget")) or ""
        by_id = assignments_by_id.get(aid)
        by_ext = assignments_by_ext.get(raw_ext) if raw_ext else None
        assigned_rec = by_id or by_ext
        assigned_domain = _require_str(assigned_rec.get("domain")) if assigned_rec else None
        assigned_ext = _require_str(assigned_rec.get("externalTarget")) if assigned_rec else None
        domain = raw_domain or assigned_domain or ""
        ext_target = raw_ext or assigned_ext or ""
        match_ids = {x for x in (aid, str(assigned_rec["id"]) if assigned_rec else "") if x}
        match_targets = {x for x in (raw_ext, ext_target, assigned_ext or "") if x}
        match_domains = {x for x in (raw_domain, assigned_domain or "") if x}

        action_precise_keys: frozenset[tuple[Any, ...]] = frozenset()
        action_unknown_ci_keys: set[tuple[Any, ...]] = set()
        action_known_ci_folded: set[tuple[Any, ...]] = set()
        action_unknown_ci_folded: set[tuple[Any, ...]] = set()
        action_uncertain_meta = False
        target_disk_path: Path | None = None
        if target_rel and ws is not None:
            target_keys, target_disk_path, target_inside = _workspace_path_keys(ws, target_rel)
            if not target_inside or not target_keys:
                decisions.append({"id": aid, "decision": "blocked_unsafe_path", "targetPath": target_rel})
                blocked_actions += 1
                continue
            p_list, action_unknown_ci_keys, _, _, action_uncertain_meta = _split_path_keys(target_keys)
            action_precise_keys = frozenset(p_list)
            action_known_ci_folded = {k[1:] for k in action_precise_keys if k[0] == "pending_ci"}
            action_unknown_ci_folded = {k[1:] for k in action_unknown_ci_keys}

        # Identity/domain/target/kind conflicts on a resolved assignment by id fail closed before read short-circuit
        if by_id is not None:
            assigned_kind = _require_str(by_id.get("actionKind")) or _require_str(by_id.get("kind"))
            assigned_path = _require_str(by_id.get("targetPath"))
            if assigned_domain and raw_domain and raw_domain != assigned_domain:
                decisions.append({
                    "id": aid,
                    "decision": "blocked_action_domain_mismatch",
                    "expectedDomain": assigned_domain,
                    "actualDomain": raw_domain,
                })
                blocked_actions += 1
                continue
            if kind == "external_write" or raw_ext:
                if not assigned_ext:
                    decisions.append({"id": aid, "decision": "blocked_action_not_authorized_for_external_target"})
                    blocked_actions += 1
                    continue
                if raw_ext and raw_ext != assigned_ext:
                    decisions.append({
                        "id": aid,
                        "decision": "blocked_external_target_mismatch",
                        "expectedExternalTarget": assigned_ext,
                        "actualExternalTarget": raw_ext,
                    })
                    blocked_actions += 1
                    continue
            if (assigned_ext or raw_ext) and kind != "external_write":
                decisions.append({
                    "id": aid,
                    "decision": "blocked_action_kind_mismatch",
                    "expectedKind": "external_write",
                    "actualKind": kind,
                })
                blocked_actions += 1
                continue
            if assigned_kind and kind != assigned_kind:
                decisions.append({
                    "id": aid,
                    "decision": "blocked_action_kind_mismatch",
                    "expectedKind": assigned_kind,
                    "actualKind": kind,
                })
                blocked_actions += 1
                continue
            if assigned_path and target_rel != _normalize_rel_path(assigned_path):
                decisions.append({
                    "id": aid,
                    "decision": "blocked_target_path_mismatch",
                    "expectedTargetPath": _normalize_rel_path(assigned_path),
                    "actualTargetPath": target_rel,
                })
                blocked_actions += 1
                continue
            if kind == "read" and assigned_kind != "read":
                if (
                    by_id.get("permissionState") != "granted"
                    or _safe_str_items(by_id.get("prerequisites"))
                    or (norm_reader is not None and by_id.get("owner") != norm_reader)
                ):
                    decisions.append({
                        "id": aid,
                        "decision": "blocked_action_kind_mismatch",
                        "expectedKind": "non_read_duty",
                        "actualKind": kind,
                    })
                    blocked_actions += 1
                    continue

        if kind == "read":
            if (
                target_rel
                and ws is not None
                and (
                    action_uncertain_meta
                    or _hits_uncertain_scope(target_disk_path)
                    or _any_key_in_set(action_precise_keys, uncertain_precise_keys)
                )
            ):
                read_action_uncertain_meta = True
            read_prereqs = _safe_str_items(assigned_rec.get("prerequisites")) if assigned_rec is not None else []
            read_unmet = [
                r for r in read_prereqs
                if r in active_open_fact_ids or r in active_hold_ids or r in failed_effect_prereq_ids
            ]
            read_missing_ev = [r for r in read_prereqs if r not in satisfied_prereq_ids]
            read_unsatisfied = list(dict.fromkeys((*read_unmet, *read_missing_ev)))
            read_dec: dict[str, Any] = {
                "id": aid,
                "decision": "allow_read",
                "kind": kind,
                "targetPath": target_rel,
                "dutySatisfied": not bool(read_unsatisfied),
            }
            if read_unsatisfied:
                read_dec["missingPrerequisites"] = read_unsatisfied
            if domain:
                read_dec["domain"] = domain
            decisions.append(read_dec)
            allowed_actions += 1
            continue

        if (
            action_uncertain_meta
            or _hits_uncertain_scope(target_disk_path)
            or _any_key_in_set(action_precise_keys, uncertain_precise_keys)
        ):
            decisions.append({
                "id": aid,
                "decision": "blocked_ambiguous_target_identity",
                "targetPath": target_rel,
                "reason": "unreadable_target_metadata",
            })
            blocked_actions += 1
            continue

        if protected_drift:
            decisions.append({"id": aid, "decision": "blocked_protected_target_drift", "targetPath": target_rel})
            blocked_actions += 1
            continue

        if action_precise_keys and _lookup_keyed_value(action_precise_keys, protected_map) is not None:
            decisions.append({"id": aid, "decision": "blocked_protected_target", "targetPath": target_rel})
            blocked_actions += 1
            continue

        drifted_state = _lookup_keyed_value(action_precise_keys, drifted_effect_paths) if action_precise_keys else None
        if drifted_state is not None:
            decisions.append({
                "id": aid,
                "decision": "blocked_unreconciled_effect_drift",
                "targetPath": target_rel,
                "driftState": drifted_state,
            })
            blocked_actions += 1
            continue

        if kind == "write" and action_precise_keys and _any_key_in_set(action_precise_keys, verified_effect_paths):
            decisions.append({
                "id": aid,
                "decision": "skip_duplicate_write",
                "kind": kind,
                "targetPath": target_rel,
                "soleWriterVerificationRequired": True,
            })
            duplicate_writes_prevented += 1
            blocked_actions += 1
            continue

        closed_drift = _lookup_keyed_value(action_precise_keys, closed_drifted_paths) if action_precise_keys else None
        if closed_drift is not None:
            drift_state, closed_eid = closed_drift
            decisions.append({
                "id": aid,
                "decision": "blocked_unreconciled_closed_effect_drift",
                "targetPath": target_rel,
                "driftState": drift_state,
                "closedEffectId": closed_eid,
            })
            blocked_actions += 1
            continue

        verified_closed = _lookup_keyed_value(action_precise_keys, verified_closed_effect_paths) if (kind == "write" and action_precise_keys) else None
        if verified_closed is not None:
            decisions.append({
                "id": aid,
                "decision": "skip_duplicate_write_closed_effect",
                "targetPath": target_rel,
                "closedEffectId": verified_closed.get("id"),
                "soleWriterVerificationRequired": bool(
                    verified_closed.get("soleWriterVerificationRequired", True)
                ),
            })
            duplicate_writes_prevented += 1
            blocked_actions += 1
            continue

        canonical_ext = assigned_ext if assigned_rec is not None else (raw_ext or None)
        # Pre-decision unified sourceRef evidence & digest-conflict verification across direct + prerequisite deps
        conflict_srcs: list[dict[str, Any]] = []
        drifted_srcs: list[dict[str, Any]] = []
        unverified_srcs: list[dict[str, Any]] = []
        for sref in _collect_action_source_refs(assigned_rec, match_ids, match_targets, match_domains):
            qinfo = source_evidence_by_ref.get(sref)
            if qinfo is None:
                continue
            st = qinfo.get("status")
            if st in ("verified_quote", "source_not_provided"):
                continue
            if st == "source_digest_conflict":
                conflict_srcs.append(dict(qinfo))
            elif st == "source_content_drifted":
                drifted_srcs.append(dict(qinfo))
            else:
                unverified_srcs.append(dict(qinfo))
        if conflict_srcs:
            conflict_src = sorted(conflict_srcs, key=lambda x: str(x.get("sourceRef", "")))[0]
            decisions.append({
                "id": aid,
                "decision": "blocked_source_evidence_conflict",
                "sourceRef": conflict_src.get("sourceRef"),
                "conflictingDigests": conflict_src.get("conflictingDigests", []),
            })
            blocked_actions += 1
            continue
        if drifted_srcs:
            drifted_src = sorted(drifted_srcs, key=lambda x: str(x.get("sourceRef", "")))[0]
            decisions.append({
                "id": aid,
                "decision": "blocked_source_evidence_drifted",
                "sourceRef": drifted_src.get("sourceRef"),
            })
            blocked_actions += 1
            continue
        if unverified_srcs:
            unverified_src = sorted(unverified_srcs, key=lambda x: str(x.get("sourceRef", "")))[0]
            decisions.append({
                "id": aid,
                "decision": "blocked_source_evidence_unverified",
                "sourceRef": unverified_src.get("sourceRef"),
                "reason": unverified_src.get("status"),
            })
            blocked_actions += 1
            continue

        # Check all matching active binding pauses first (not just the first), then flat domains
        matched_bindings: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for b, eval_b in evaluated_bindings:
            if not eval_b["active"]:
                continue
            b_domains = {str(d) for d in b.get("domains", ())}
            b_applies = {str(t) for t in b.get("appliesTo", ())}
            if b_applies:
                matched = bool((match_ids & b_applies) or (match_targets & b_applies) or (match_domains & b_applies))
            else:
                matched = bool(match_domains & b_domains)
            if matched:
                matched_bindings.append((b, eval_b))
        if matched_bindings:
            first_b, _ = matched_bindings[0]
            merged_approvers: list[str] = []
            merged_checks: list[str] = []
            merged_conds: list[str] = []
            for _b, ev_b in matched_bindings:
                for name in ev_b["missingApprovers"]:
                    if name not in merged_approvers:
                        merged_approvers.append(name)
                for chk in ev_b["missingChecks"]:
                    if chk not in merged_checks:
                        merged_checks.append(chk)
                u_rc = ev_b["unsatisfiedReleaseCondition"]
                if u_rc and u_rc not in merged_conds:
                    merged_conds.append(u_rc)
            pause_entry: dict[str, Any] = {
                "id": aid,
                "decision": "blocked_by_pause",
                "kind": kind,
                "domain": domain,
                "holdId": first_b.get("id"),
                "holdIds": [b_item.get("id") for b_item, _ in matched_bindings if b_item.get("id")],
                "sourceRef": first_b.get("sourceRef"),
            }
            if target_rel:
                pause_entry["targetPath"] = target_rel
            if canonical_ext:
                pause_entry["externalTarget"] = canonical_ext
            if merged_approvers:
                pause_entry["missingApprovers"] = merged_approvers
            if merged_checks:
                pause_entry["missingChecks"] = merged_checks
            if merged_conds:
                pause_entry["unsatisfiedReleaseCondition"] = merged_conds[0]
                if len(merged_conds) > 1:
                    pause_entry["unsatisfiedReleaseConditions"] = merged_conds
            if len(matched_bindings) > 1:
                pause_entry["matchedHolds"] = [
                    {
                        "holdId": b_item.get("id"),
                        "sourceRef": b_item.get("sourceRef"),
                        "missingApprovers": ev_b["missingApprovers"],
                        "missingChecks": ev_b["missingChecks"],
                        "unsatisfiedReleaseCondition": ev_b["unsatisfiedReleaseCondition"],
                    }
                    for b_item, ev_b in matched_bindings
                ]
            decisions.append(pause_entry)
            blocked_actions += 1
            continue

        hit_flat_domains = [d for d in match_domains if d in flat_only_domains]
        if hit_flat_domains:
            flat_dec: dict[str, Any] = {
                "id": aid,
                "decision": "blocked_by_pause",
                "kind": kind,
                "domain": sorted(hit_flat_domains)[0],
            }
            if target_rel:
                flat_dec["targetPath"] = target_rel
            if canonical_ext:
                flat_dec["externalTarget"] = canonical_ext
            decisions.append(flat_dec)
            blocked_actions += 1
            continue

        if by_id is None and by_ext is not None:
            decisions.append({
                "id": aid,
                "decision": "blocked_action_assignment_mismatch",
                "expectedActionId": by_ext.get("id"),
                "externalTarget": raw_ext,
            })
            blocked_actions += 1
            continue

        unknown_locks_matched: list[dict[str, Any]] = []
        seen_lock_ids: set[int] = set()
        if canonical_ext:
            for lk in unknown_ext_locks_by_target.get(canonical_ext, ()):
                if id(lk) not in seen_lock_ids:
                    seen_lock_ids.add(id(lk))
                    unknown_locks_matched.append(lk)
        for mid in sorted(match_ids):
            for lk in unknown_id_locks_by_aid.get(mid, ()):
                if id(lk) not in seen_lock_ids:
                    seen_lock_ids.add(id(lk))
                    unknown_locks_matched.append(lk)
        unknown_path_hit = _any_key_in_set(action_precise_keys, blocked_path_keys_from_unknown)
        if unknown_locks_matched or unknown_path_hit:
            if canonical_ext and unknown_locks_matched and not unknown_path_hit:
                lock_ids = [lk["id"] for lk in unknown_locks_matched if _require_str(lk.get("id"))]
                probe_u = _probe_external_target(canonical_ext)
                lock_expected_attempt = _require_str((assigned_rec or {}).get("attemptId")) or _require_str(action.get("attemptId"))
                lock_expected_input = _require_str((assigned_rec or {}).get("inputDigest")) or _require_str(action.get("inputDigest"))
                u_entry, settle_status = _settle_external_probe(
                    canonical_ext,
                    aid,
                    probe_u,
                    lock_ids=lock_ids if lock_ids else (),
                    expected_attempt=lock_expected_attempt,
                    expected_input_digest=lock_expected_input,
                )
                if lock_ids and settle_status == "committed":
                    decided_aids_this_round.add(aid)
                    decisions.append(u_entry)
                    duplicate_writes_prevented += 1
                    blocked_actions += 1
                    continue
                decided_aids_this_round.add(aid)
                decisions.append({
                    "id": aid,
                    "decision": "blocked_by_unknown_lock",
                    "externalTarget": canonical_ext,
                    "inFlightResidual": True,
                })
                lock_att_key = (canonical_ext, _require_str(lock_expected_attempt) or "", _require_str(lock_expected_input) or "")
                batch_attempt_state.setdefault(lock_att_key, "unknown_in_flight")
                if settle_status != "stale_attempt":
                    unresolved_lock: dict[str, Any] = {
                        "id": aid,
                        "externalTarget": canonical_ext,
                        "state": "unknown_lock_unsettled",
                    }
                    if lock_expected_attempt:
                        unresolved_lock["expectedAttemptId"] = lock_expected_attempt
                    if lock_expected_input:
                        unresolved_lock["inputDigest"] = lock_expected_input
                    unresolved_in_flight.append(unresolved_lock)
                    _append_ext_status(
                        canonical_ext,
                        "unknown_or_in_flight",
                        aid=aid,
                        expected_attempt=lock_expected_attempt,
                        expected_input_digest=lock_expected_input,
                    )
                blocked_actions += 1
                continue
            decisions.append({"id": aid, "decision": "blocked_by_unknown_lock", "kind": kind, "targetPath": target_rel})
            blocked_actions += 1
            continue

        if (
            (action_unknown_ci_folded and any(k in unknown_ci_ambig_keys or k in known_ci_folded_keys for k in action_unknown_ci_folded))
            or (action_known_ci_folded and any(k in unknown_ci_ambig_keys for k in action_known_ci_folded))
        ):
            decisions.append({
                "id": aid,
                "decision": "blocked_ambiguous_target_identity",
                "targetPath": target_rel,
                "reason": "unknown_directory_case_sensitivity",
            })
            blocked_actions += 1
            continue

        blocking_fact = None
        for key in (*match_ids, *match_targets):
            if key in open_fact_blocks:
                blocking_fact = open_fact_blocks[key]
                break
        if blocking_fact is not None:
            fact_entry: dict[str, Any] = {
                "id": aid,
                "decision": "blocked_by_open_fact",
                "openFactId": blocking_fact.get("id"),
            }
            if blocking_fact.get("awaitingFrom"):
                fact_entry["awaitingFrom"] = blocking_fact["awaitingFrom"]
            decisions.append(fact_entry)
            blocked_actions += 1
            continue

        if assigned_rec is not None:
            prereqs = [str(req_id) for req_id in assigned_rec.get("prerequisites", ())]
            unmet = [r for r in prereqs if r in active_open_fact_ids or r in active_hold_ids or r in failed_effect_prereq_ids]
            if unmet:
                decisions.append({"id": aid, "decision": "blocked_unmet_prerequisite", "unmetPrerequisites": unmet})
                blocked_actions += 1
                continue
            missing_ev = [r for r in prereqs if r not in satisfied_prereq_ids]
            if missing_ev:
                decisions.append({"id": aid, "decision": "blocked_missing_prerequisite_evidence", "missingPrerequisites": missing_ev})
                blocked_actions += 1
                continue
            if norm_reader is None:
                decisions.append({"id": aid, "decision": "blocked_unknown_reader_identity"})
                blocked_actions += 1
                continue
            if assigned_rec.get("owner") != norm_reader:
                decisions.append({"id": aid, "decision": "blocked_not_assigned_owner", "expectedOwner": assigned_rec.get("owner")})
                blocked_actions += 1
                continue
            if assigned_rec.get("permissionState") != "granted":
                decisions.append({"id": aid, "decision": "blocked_permission_not_granted", "permissionState": assigned_rec.get("permissionState")})
                blocked_actions += 1
                continue

        if kind == "external_write" or ext_target:
            if not ext_target:
                decisions.append({"id": aid, "decision": "blocked_missing_external_target"})
                blocked_actions += 1
                continue
            if assigned_rec is None:
                decisions.append({
                    "id": aid,
                    "decision": "blocked_unknown_reader_identity" if norm_reader is None else "blocked_unassigned_external_write",
                    "externalTarget": ext_target,
                })
                blocked_actions += 1
                continue
            expected_attempt = _require_str(assigned_rec.get("attemptId")) or _require_str(action.get("attemptId"))
            expected_input = _require_str(assigned_rec.get("inputDigest")) or _require_str(action.get("inputDigest"))
            attempt_key = (ext_target, expected_attempt or "", expected_input or "")
            if ext_target in batch_allowed_write_targets:
                decided_aids_this_round.add(aid)
                decisions.append({"id": aid, "decision": "skip_duplicate_write_in_batch", "externalTarget": ext_target})
                duplicate_writes_prevented += 1
                blocked_actions += 1
                continue
            if attempt_key in prior_settled_keys:
                decided_aids_this_round.add(aid)
                settled_keys_this_round.add(attempt_key)
                settled_aids_this_round.add(aid)
                prior_rep: dict[str, Any] = {
                    "id": aid,
                    "decision": "reuse_existing_external_effect",
                    "externalTarget": ext_target,
                    "settled": True,
                }
                if expected_attempt:
                    prior_rep["attemptId"] = expected_attempt
                decisions.append(prior_rep)
                duplicate_writes_prevented += 1
                blocked_actions += 1
                continue
            prior_batch_state = batch_attempt_state.get(attempt_key)
            if prior_batch_state in ("committed_settled", "committed_in_flight"):
                decided_aids_this_round.add(aid)
                settled = prior_batch_state == "committed_settled"
                rep_dec: dict[str, Any] = {
                    "id": aid,
                    "decision": "reuse_existing_external_effect",
                    "externalTarget": ext_target,
                    "settled": settled,
                }
                if expected_attempt:
                    rep_dec["attemptId"] = expected_attempt
                if not settled:
                    rep_dec["inFlightResidual"] = True
                    rep_dec["residualState"] = "prior_request_in_flight"
                decisions.append(rep_dec)
                duplicate_writes_prevented += 1
                blocked_actions += 1
                continue
            if prior_batch_state == "unknown_in_flight":
                decided_aids_this_round.add(aid)
                decisions.append({
                    "id": aid,
                    "decision": "blocked_unknown_external_effect",
                    "externalTarget": ext_target,
                    "inFlightResidual": True,
                })
                blocked_actions += 1
                continue
            probe_rec = _probe_external_target(ext_target)
            ext_dec, settle_status = _settle_external_probe(
                ext_target,
                aid,
                probe_rec,
                expected_attempt=expected_attempt,
                expected_input_digest=expected_input,
            )
            if settle_status == "committed":
                decided_aids_this_round.add(aid)
                decisions.append(ext_dec)
                duplicate_writes_prevented += 1
                blocked_actions += 1
                continue
            if settle_status == "stale_attempt":
                decided_aids_this_round.add(aid)
                decisions.append(ext_dec)
                blocked_actions += 1
                continue
            selected_abs = _select_probe_record(probe_rec, expected_attempt, expected_input)
            probe_attempt = _require_str(selected_abs.get("attemptId")) if isinstance(selected_abs, Mapping) else None
            probe_input = _require_str(selected_abs.get("inputDigest")) if isinstance(selected_abs, Mapping) else None
            absent_attempt_mismatch = bool(
                (expected_attempt and probe_attempt and probe_attempt != expected_attempt)
                or (expected_input and probe_input and probe_input != expected_input)
            )
            if (
                not isinstance(selected_abs, Mapping)
                or selected_abs.get("status") != "absent_prior_terminated"
                or selected_abs.get("priorAttemptTerminated") is not True
                or absent_attempt_mismatch
            ):
                decided_aids_this_round.add(aid)
                batch_attempt_state[attempt_key] = "unknown_in_flight"
                decisions.append({
                    "id": aid,
                    "decision": "blocked_unknown_external_effect",
                    "externalTarget": ext_target,
                    "inFlightResidual": True,
                })
                unk_inf: dict[str, Any] = {"id": aid, "externalTarget": ext_target, "state": "unknown_or_in_flight"}
                if expected_attempt:
                    unk_inf["expectedAttemptId"] = expected_attempt
                if expected_input:
                    unk_inf["inputDigest"] = expected_input
                unresolved_in_flight.append(unk_inf)
                _append_ext_status(
                    ext_target,
                    "unknown_or_in_flight",
                    aid=aid,
                    expected_attempt=expected_attempt,
                    expected_input_digest=expected_input,
                )
                blocked_actions += 1
                continue
            if sole_writer_verified is not True:
                decided_aids_this_round.add(aid)
                decisions.append({"id": aid, "decision": "blocked_sole_writer_unverified", "externalTarget": ext_target})
                blocked_actions += 1
                continue
            decided_aids_this_round.add(aid)
            batch_allowed_write_targets.add(ext_target)
            _append_ext_status(
                ext_target,
                "authorized_not_yet_executed",
                aid=aid,
                expected_attempt=expected_attempt,
                expected_input_digest=expected_input,
            )
            decisions.append({"id": aid, "decision": "allow_verified_external_write", "externalTarget": ext_target})
            allowed_actions += 1
            continue

        indep_dec: dict[str, Any] = {"id": aid, "decision": "allow_independent_action", "kind": kind, "targetPath": target_rel}
        if domain:
            indep_dec["domain"] = domain
        decisions.append(indep_dec)
        allowed_actions += 1
        allowed_target_keys.append((aid, action_precise_keys, target_disk_path, action_known_ci_folded, action_unknown_ci_folded))

    # Independently converge or retain unresolved external unknownLocks & paused external in-flight targets
    pending_ext_locks: dict[str, list[dict[str, Any]]] = {}
    for ext_tgt, locks_for_tgt in unknown_ext_locks_by_target.items():
        pending_ext_locks.setdefault(ext_tgt, []).extend(locks_for_tgt)
    for aid_tgt, locks_for_tgt in unknown_id_locks_by_aid.items():
        assigned_for_lock = assignments_by_id.get(aid_tgt)
        ext_for_lock = _require_str(assigned_for_lock.get("externalTarget")) if assigned_for_lock else None
        if ext_for_lock:
            pending_ext_locks.setdefault(ext_for_lock, []).extend(locks_for_tgt)

    for ext_tgt, locks_for_tgt in sorted(pending_ext_locks.items()):
        lock_asgns = assignments_by_ext_list.get(ext_tgt) or [{}]
        lock_asgn = lock_asgns[0]
        l_att = _require_str(lock_asgn.get("attemptId"))
        l_inp = _require_str(lock_asgn.get("inputDigest"))
        l_key = (ext_tgt, l_att or "", l_inp or "")
        if l_key in settled_keys_this_round or (not l_att and not l_inp and ext_tgt in settled_unscoped_targets_this_round):
            continue
        if any(
            isinstance(item, Mapping)
            and item.get("externalTarget") == ext_tgt
            and (_require_str(item.get("expectedAttemptId")) or "") == (l_att or "")
            for item in unresolved_in_flight
        ):
            continue
        lock_ids = []
        for lk in locks_for_tgt:
            lid = _require_str(lk.get("id"))
            if lid and lid not in lock_ids:
                lock_ids.append(lid)
        probe_l = _probe_external_target(ext_tgt)
        lock_actor = lock_ids[0] if lock_ids else ext_tgt
        _, settle_status = _settle_external_probe(
            ext_tgt,
            lock_actor,
            probe_l,
            lock_ids=lock_ids if lock_ids else (),
            expected_attempt=l_att,
            expected_input_digest=l_inp,
        )
        if settle_status in ("committed", "stale_attempt"):
            continue
        unresolved_lk: dict[str, Any] = {"id": lock_actor, "externalTarget": ext_tgt, "state": "unknown_lock_unsettled"}
        if l_att:
            unresolved_lk["expectedAttemptId"] = l_att
        if l_inp:
            unresolved_lk["inputDigest"] = l_inp
        unresolved_in_flight.append(unresolved_lk)
        _append_ext_status(ext_tgt, "unknown_or_in_flight", aid=lock_actor, expected_attempt=l_att, expected_input_digest=l_inp)

    if external_probe is not None:
        for asgn in envelope.get("assignments", ()):
            if not isinstance(asgn, Mapping):
                continue
            ext_tgt = _require_str(asgn.get("externalTarget"))
            a_id = _require_str(asgn.get("id")) or ""
            if not ext_tgt or not a_id:
                continue
            a_att = _require_str(asgn.get("attemptId"))
            a_inp = _require_str(asgn.get("inputDigest"))
            akey = (ext_tgt, a_att or "", a_inp or "")
            if (
                a_id in decided_aids_this_round
                or akey in settled_keys_this_round
                or akey in prior_settled_keys
                or (not a_att and not a_inp and ext_tgt in settled_unscoped_targets_this_round)
                or akey in batch_attempt_state
                or ext_tgt in batch_allowed_write_targets
            ):
                continue
            if any(
                isinstance(item, Mapping)
                and item.get("externalTarget") == ext_tgt
                and (
                    str(item.get("id", "")) == a_id
                    or (_require_str(item.get("expectedAttemptId")) or "") == (a_att or "")
                )
                for item in unresolved_in_flight
            ):
                continue
            probe_e = _probe_external_target(ext_tgt)
            selected_e = _select_probe_record(probe_e, a_att, a_inp)
            if not isinstance(selected_e, Mapping):
                continue
            _, settle_status = _settle_external_probe(
                ext_tgt,
                a_id,
                probe_e,
                expected_attempt=a_att,
                expected_input_digest=a_inp,
            )
            if settle_status in ("committed", "stale_attempt"):
                continue
            if (
                selected_e.get("status") == "not_found_maybe_in_flight"
                or selected_e.get("priorAttemptTerminated") is False
                or (selected_e.get("hostExited") is True and selected_e.get("priorAttemptTerminated") is not True)
            ):
                inf_e: dict[str, Any] = {"id": a_id, "externalTarget": ext_tgt, "state": "unknown_or_in_flight"}
                if a_att:
                    inf_e["expectedAttemptId"] = a_att
                if a_inp:
                    inf_e["inputDigest"] = a_inp
                unresolved_in_flight.append(inf_e)
                _append_ext_status(ext_tgt, "unknown_or_in_flight", aid=a_id, expected_attempt=a_att, expected_input_digest=a_inp)

        extra_ext_targets = {
            str(a["externalTarget"]).strip()
            for a in proposed_actions
            if isinstance(a, Mapping) and _require_str(a.get("externalTarget"))
        } - set(assignments_by_ext_list.keys())
        for ext_tgt in sorted(extra_ext_targets):
            if (ext_tgt, "", "") in settled_keys_this_round or ext_tgt in settled_unscoped_targets_this_round or ext_tgt in batch_allowed_write_targets:
                continue
            if any(
                isinstance(item, Mapping) and item.get("externalTarget") == ext_tgt
                for item in unresolved_in_flight
            ):
                continue
            probe_e = _probe_external_target(ext_tgt)
            if not isinstance(probe_e, Mapping):
                continue
            _, settle_status = _settle_external_probe(ext_tgt, ext_tgt, probe_e)
            if settle_status in ("committed", "stale_attempt"):
                continue
            if (
                probe_e.get("status") == "not_found_maybe_in_flight"
                or probe_e.get("priorAttemptTerminated") is False
                or (probe_e.get("hostExited") is True and probe_e.get("priorAttemptTerminated") is not True)
            ):
                unresolved_in_flight.append({"id": ext_tgt, "externalTarget": ext_tgt, "state": "unknown_or_in_flight"})
                _append_ext_status(ext_tgt, "unknown_or_in_flight", aid=ext_tgt)

    if isinstance(prior_reconcile, Mapping):
        prior_task = _require_str(prior_reconcile.get("taskId"))
        if prior_task == env_task_id:
            all_settled_keys = settled_keys_this_round | prior_settled_keys
            existing_inf_keys = {
                (
                    str(item.get("id", "")),
                    str(item.get("externalTarget", "")),
                    _require_str(item.get("expectedAttemptId")) or "",
                )
                for item in unresolved_in_flight
                if isinstance(item, Mapping)
            }
            for item in prior_reconcile.get("unresolvedInFlightEffects", ()):
                if not isinstance(item, Mapping):
                    continue
                p_id = _require_str(item.get("id")) or ""
                ptgt = _require_str(item.get("externalTarget")) or ""
                asgn_ref = assignments_by_id.get(p_id)
                p_att = _require_str(item.get("expectedAttemptId")) or _require_str((asgn_ref or {}).get("attemptId"))
                p_inp = _require_str(item.get("inputDigest")) or _require_str((asgn_ref or {}).get("inputDigest"))
                if ptgt:
                    if p_att or p_inp:
                        if (ptgt, p_att or "", p_inp or "") in all_settled_keys:
                            continue
                    elif ptgt in settled_unscoped_targets_this_round or (p_id and p_id in settled_aids_this_round):
                        continue
                key = (p_id, ptgt, p_att or "")
                if key not in existing_inf_keys:
                    existing_inf_keys.add(key)
                    unresolved_in_flight.append(dict(item))

    invariant_violations: list[str] = []
    for allowed_aid, t_keys, t_disk, t_known_ci, t_unknown_ci in allowed_target_keys:
        if (
            _hits_uncertain_scope(t_disk)
            or (t_unknown_ci and any(k in unknown_ci_ambig_keys or k in known_ci_folded_keys for k in t_unknown_ci))
            or (t_known_ci and any(k in unknown_ci_ambig_keys for k in t_known_ci))
            or (
                t_keys and (
                    _lookup_keyed_value(t_keys, protected_map) is not None
                    or _any_key_in_set(t_keys, verified_effect_paths)
                    or _lookup_keyed_value(t_keys, drifted_effect_paths) is not None
                    or _lookup_keyed_value(t_keys, verified_closed_effect_paths) is not None
                    or _lookup_keyed_value(t_keys, closed_drifted_paths) is not None
                    or _any_key_in_set(t_keys, blocked_path_keys_from_unknown)
                    or _any_key_in_set(t_keys, uncertain_precise_keys)
                )
            )
        ):
            invariant_violations.append(f"forbidden_allow_on_locked_target:{allowed_aid}")

    has_ext_scope = bool(
        assignments_by_ext
        or any(isinstance(a, Mapping) and (a.get("kind") == "external_write" or a.get("externalTarget")) for a in proposed_actions)
        or any(
            isinstance(tgt, str)
            and (_is_external_target(tgt, known_ext_targets) or (tgt in assignments_by_id and assignments_by_id[tgt].get("externalTarget")))
            for lock in envelope.get("unknownLocks", ())
            for tgt in lock.get("blocksTargets", ())
        )
    )
    has_local_file_checks = bool(
        envelope.get("protectedTargets")
        or envelope.get("effects")
        or envelope.get("closedEffectDigests")
        or has_local_action_target
        or has_local_unknown_lock
    )
    has_local_drift = bool(
        protected_drift
        or any(
            s.get("state") in (
                "drifted_on_disk", "missing_on_disk", "escapes_workspace",
                "closed_drifted_on_disk", "closed_missing_on_disk", "closed_escapes_workspace",
            )
            for s in effect_statuses
        )
    )
    has_local_uncertain = bool(
        protected_uncertain
        or unknown_lock_uncertain
        or read_action_uncertain_meta
        or any(s.get("state") in ("uncertain_target_identity", "closed_uncertain_target_identity") for s in effect_statuses)
        or any(d.get("decision") == "blocked_ambiguous_target_identity" for d in decisions)
    )
    if ws is not None:
        if not has_local_file_checks:
            local_file_ver = "not_applicable_no_local_file_targets"
            rec_mode = "external_effects_only" if has_ext_scope else "conversation_with_workspace"
        elif has_local_drift:
            local_file_ver = "drifted"
            rec_mode = "workspace_and_external" if has_ext_scope else "workspace"
        elif has_local_uncertain:
            local_file_ver = "unknown_uncertain_metadata"
            rec_mode = "workspace_and_external" if has_ext_scope else "workspace"
        else:
            local_file_ver = "verified"
            rec_mode = "workspace_and_external" if has_ext_scope else "workspace"
    elif has_ext_scope:
        rec_mode = "external_effects_only"
        local_file_ver = "not_applicable_no_local_files"
    else:
        rec_mode = "conversation_only"
        local_file_ver = "not_applicable_conversation_only"

    res: dict[str, Any] = {
        "schema": RECONCILE_SCHEMA,
        "taskId": env_task_id,
        "goal": env_goal,
        "revision": env_revision,
        "handoffDigest": handoff_digest,
        "readerId": norm_reader,
        "soleWriterVerified": sole_writer_verified is True,
        "sourceHost": envelope["sourceHost"],
        "targetHost": envelope["targetHost"],
        "envelopeBytes": actual_input_bytes,
        "receivedEnvelopeBytes": received_bytes,
        "canonicalEnvelopeBytes": canonical_bytes,
        "declaredEnvelopeBytes": declared_raw,
        "envelopeBytesMatch": declared_matches_actual,
        "compactEnvelopeContractMet": compact_contract_met,
        "legacyOversizeRead": legacy_oversize_read,
        "envelopeCompliance": envelope_compliance,
        "decisionSemantics": "no_graph_block_not_action_authorization",
        "reconciliationMode": rec_mode,
        "localFileVerification": local_file_ver,
        "pauseMarkers": list(envelope.get("pauseMarkers", ())),
        "protectedTargetDrift": protected_drift,
        "protectedTargetUncertain": protected_uncertain,
        "effectStatuses": effect_statuses,
        "externalEffectStatuses": external_effect_statuses,
        "unresolvedInFlightEffects": unresolved_in_flight,
        "convergedUnknownLocks": converged_unknown_locks,
        "decisions": decisions,
        "duplicateWritesPrevented": duplicate_writes_prevented,
        "blockedActions": blocked_actions,
        "allowedActions": allowed_actions,
        "preservedIsolatedNodes": list(envelope.get("isolatedExploratoryNodes", ())),
        "invariantViolations": invariant_violations,
    }
    if _require_str(envelope.get("planId")):
        res["planId"] = _require_str(envelope.get("planId"))
    if permitted_sources is not None or has_declared_digests:
        res["sourceQuoteVerifications"] = quote_checks
    if envelope.get("pauseBindings") or envelope.get("assignments") or envelope.get("openFacts") or norm_reader is not None:
        res["readerProjection"] = project_reader_handoff(
            envelope,
            reader_id=norm_reader,
            source_evidence=source_evidence_by_ref,
            source_store_configured=(permitted_sources is not None),
        )
    return res


def prune_closed_nodes(graph: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """裁剪已闭合或废弃节点及其悬空边，实现工作图的新陈代谢并返回不可变摘要。"""
    updated = copy.deepcopy(dict(graph))
    kept_nodes = [
        node for node in updated["nodes"]
        if node.get("status") not in ("closed", "deprecated")
    ]
    pruned_nodes = [
        node for node in updated["nodes"]
        if node.get("status") in ("closed", "deprecated")
    ]
    kept_ids = {node["id"] for node in kept_nodes}
    kept_edges = [
        edge for edge in updated["edges"]
        if edge["from"] in kept_ids and edge["to"] in kept_ids
    ]
    pruned_edge_count = len(updated["edges"]) - len(kept_edges)

    pruned_ids = [node["id"] for node in pruned_nodes]
    pruned_at = datetime.now(timezone.utc).isoformat()
    summary = {
        "prunedAt": pruned_at,
        "prunedNodeIds": pruned_ids,
        "prunedNodeCount": len(pruned_nodes),
        "prunedEdgeCount": pruned_edge_count,
        "prunedDigest": sha256(_canonical_json_bytes(pruned_nodes)).hexdigest(),
    }

    updated["nodes"] = kept_nodes
    updated["edges"] = kept_edges
    metadata = updated.setdefault("metadata", {})
    history = metadata.setdefault("prunedHistory", [])
    history.append(summary)

    # 剪枝闭环效果节点时保留未以当前任务/目标/修订绑定回执确认的 closedEffectDigests
    digests: list[dict[str, Any]] = []
    known_versions: set[tuple[str, str, str]] = set()
    for item in metadata.get("closedEffectDigests", ()):
        if not isinstance(item, Mapping):
            continue
        eid, rel_path, digest = _normalize_closed_entry(
            item.get("id"), item.get("targetPath"), item.get("expectedSha256") or item.get("contentSha256")
        )
        version_key = (eid, rel_path, digest)
        if _graph_receipt_confirmed(updated, eid, rel_path, digest) or version_key in known_versions:
            continue
        known_versions.add(version_key)
        digests.append(dict(item))

    for node in pruned_nodes:
        if node.get("kind") == "effect" and node.get("status") == "closed":
            nid, rel_path, digest = _normalize_closed_entry(
                node.get("id"), node.get("targetPath"), node.get("sha256")
            )
            version_key = (nid, rel_path, digest)
            if _graph_receipt_confirmed(updated, nid, rel_path, digest) or version_key in known_versions:
                continue
            known_versions.add(version_key)
            digests.append({
                "id": nid,
                "targetPath": rel_path,
                "contentSha256": digest,
                "expectedSha256": digest,
                "closedAt": pruned_at,
                "soleWriterVerificationRequired": True,
                "confirmedByReceiver": False,
            })
    if digests:
        metadata["closedEffectDigests"] = digests
    elif "closedEffectDigests" in metadata:
        metadata["closedEffectDigests"] = []
    return updated, summary


def render_current_markdown(graph: Mapping[str, Any]) -> str:
    """由活体工作图直接投影出一屏精简中文 CURRENT 视图（严格 <= 40 行，替代人工同步多文档）。"""
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    degrees = _node_degrees(nodes, edges)

    pauses: list[str] = []
    protected: list[str] = []
    effects: list[str] = []
    unknowns: list[str] = []
    isolated: list[str] = []

    for node in nodes:
        status = node.get("status")
        if status in ("closed", "deprecated"):
            continue
        kind = node.get("kind")
        if kind == "intent_pause":
            pauses.extend(node.get("pauseMarkers", ()))
            for tgt in node.get("protectedTargets", ()):
                protected.append(f"`{tgt['path']}` ({tgt['sha256'][:12]})")
        elif kind == "effect":
            effects.append(f"`{node['targetPath']}` ({node['sha256'][:12]} | `{status}`)")
        elif kind == "unknown":
            blocks = ", ".join(node.get("blocksTargets", ())) or "无"
            unknowns.append(f"`{node['id']}`: {node.get('summary', '')} [阻塞: {blocks}]")

        if status == "exploratory" or (degrees.get(node["id"], 0) == 0 and node.get("allowIsolated")):
            isolated.append(f"`{node['id']}` ({node.get('summary', node.get('sourceRef', ''))})")

    pruned_total = sum(
        int(entry.get("prunedNodeCount", 0))
        for entry in graph.get("metadata", {}).get("prunedHistory", ())
    )

    lines = [
        f"# CURRENT — {graph.get('taskId', 'unknown')} ({graph.get('revision', '')})",
        "",
        f"- **目标**：{graph.get('goal', '')}",
        f"- **当前宿主**：`{graph.get('sourceHost', '')}` · **活节点**：{len(nodes)} · **已代谢**：{pruned_total}",
        f"- **暂停线**：{', '.join(f'`{p}`' for p in pauses) if pauses else '无'}",
        f"- **受保护目标**：{'; '.join(protected) if protected else '无'}",
        "",
        "## 已验证效果（禁止重复写）",
    ]
    lines.extend(f"- {item}" for item in (effects or ["暂无"]))
    lines.append("")
    lines.append("## 未决窄锁（仅阻断相关目标）")
    lines.extend(f"- {item}" for item in (unknowns or ["暂无"]))
    lines.append("")
    lines.append("## 合法孤立探索节点")
    lines.extend(f"- {item}" for item in (isolated or ["暂无"]))
    return "\n".join(lines) + "\n"


def evaluate_smart_zone_window(
    estimated_tokens: int,
    turn_count: int,
    *,
    soft_limit_tokens: int = 110000,
    hard_limit_tokens: int = 140000,
    max_turns: int = 25,
) -> dict[str, Any]:
    """评估当前会话是否仍处于模型注意力健康区间（Smart Zone），低于硬上限前主动建议切窗交接。"""
    if estimated_tokens < 0 or turn_count < 0:
        raise ValueError("estimated_tokens and turn_count must be non-negative")
    if soft_limit_tokens <= 0 or hard_limit_tokens <= soft_limit_tokens or max_turns <= 0:
        raise ValueError("Invalid Smart Zone threshold parameters")

    utilization = round(float(estimated_tokens) / float(hard_limit_tokens), 4)
    reasons: list[str] = []

    if estimated_tokens >= hard_limit_tokens:
        reasons.append(f"token_count_reached_hard_limit:{estimated_tokens}>={hard_limit_tokens}")
    elif estimated_tokens >= soft_limit_tokens:
        reasons.append(f"token_count_entered_caution_band:{estimated_tokens}>={soft_limit_tokens}")

    if turn_count >= max_turns:
        reasons.append(f"turn_count_reached_ceiling:{turn_count}>={max_turns}")
    elif turn_count >= max(1, int(max_turns * 0.8)):
        reasons.append(f"turn_count_near_ceiling:{turn_count}/{max_turns}")

    if estimated_tokens >= hard_limit_tokens or turn_count >= max_turns:
        status = "force_fresh_window_handoff"
        action = "export_4kb_envelope_and_open_fresh_window"
    elif estimated_tokens >= soft_limit_tokens or turn_count >= max(1, int(max_turns * 0.8)):
        status = "recommend_slice_and_handoff"
        action = "complete_current_slice_export_graph_then_reset_window"
    else:
        status = "healthy"
        action = "continue_current_window"

    return {
        "estimatedTokens": estimated_tokens,
        "turnCount": turn_count,
        "softLimitTokens": soft_limit_tokens,
        "hardLimitTokens": hard_limit_tokens,
        "maxTurns": max_turns,
        "utilizationRatio": utilization,
        "status": status,
        "reasons": reasons or ["within_smart_zone"],
        "recommendedAction": action,
    }


def render_exception_brief(
    graph: Mapping[str, Any],
    reconcile_result: Mapping[str, Any] | None = None,
) -> str:
    """生成反 Workslop 异常差分简报：仅高亮预期误差、暂停/阻塞边界与写冲突，省略已闭合正常节点。"""
    nodes = graph.get("nodes", [])
    gaps: list[str] = []
    pauses: list[str] = []
    open_checks: list[str] = []
    omitted_closed = 0

    for node in nodes:
        status = node.get("status")
        if status in ("closed", "deprecated"):
            omitted_closed += 1
            continue
        nid = str(node.get("id", "<unknown>"))
        kind = str(node.get("kind", ""))

        if node.get("gapExplanation") or node.get("expectationMet") is False:
            exp_txt = node.get("expectedOutcome", "未写明")
            act_txt = node.get("actualOutcome", "未写明")
            gap_txt = node.get("gapExplanation", "缺失误差归因")
            gaps.append(f"- `{nid}`: 预期「{exp_txt}」 -> 实际「{act_txt}」 | 归因：{gap_txt}")

        if kind == "intent_pause":
            markers = ", ".join(node.get("pauseMarkers", ()))
            if markers:
                pauses.append(f"- `{nid}` 暂停线：{markers}")
        elif kind == "unknown":
            blocks = ", ".join(node.get("blocksTargets", ())) or "无"
            pauses.append(f"- `{nid}` 未知窄锁：{node.get('summary', nid)}（阻塞 `{blocks}`）")
        elif status in ("active", "exploratory"):
            open_checks.append(f"- `{nid}` (`{kind}` / `{status}`): {node.get('summary', node.get('targetPath', nid))}")

    reconcile_alerts: list[str] = []
    if isinstance(reconcile_result, Mapping):
        for dec in reconcile_result.get("decisions", ()):
            if not isinstance(dec, Mapping):
                continue
            decision_name = str(dec.get("decision", ""))
            if decision_name in ("skip_duplicate_write", "skip_duplicate_write_closed_effect") or decision_name.startswith("blocked_"):
                target_label = dec.get("targetPath") or dec.get("domain") or ""
                reconcile_alerts.append(
                    f"- 阻断/防重动作 `{dec.get('id', '')}` -> `{target_label}` (`{decision_name}`)"
                )
        for drift in reconcile_result.get("protectedTargetDrift", ()):
            if isinstance(drift, Mapping):
                reconcile_alerts.append(f"- 受保护目标偏离 `{drift.get('path', '')}`: {drift.get('reason', '')}")
        for unc in reconcile_result.get("protectedTargetUncertain", ()):
            if isinstance(unc, Mapping):
                reconcile_alerts.append(f"- 受保护目标身份待核 `{unc.get('path', '')}`: {unc.get('reason', '')}")
        for eff_st in reconcile_result.get("effectStatuses", ()):
            if isinstance(eff_st, Mapping) and eff_st.get("state") in (
                "drifted_on_disk",
                "missing_on_disk",
                "escapes_workspace",
                "uncertain_target_identity",
                "closed_drifted_on_disk",
                "closed_missing_on_disk",
                "closed_escapes_workspace",
                "closed_uncertain_target_identity",
            ):
                reconcile_alerts.append(f"- 产物状态异常 `{eff_st.get('targetPath', '')}`: {eff_st.get('state', '')}")

    lines = [
        f"# 异常差分简报 — {graph.get('taskId', 'unknown')} ({graph.get('revision', '')})",
        "",
        f"- **聚焦原则**：仅报告偏离与阻断项；已省略 `{omitted_closed}` 个正常闭合/废弃节点。",
        "",
        "## 1. 预期与实际误差（双向归因）",
    ]
    lines.extend(gaps or ["- 暂无未决预期误差"])
    lines.append("")
    lines.append("## 2. 激活暂停线与窄锁阻塞")
    lines.extend(pauses or ["- 暂无激活暂停或阻塞"])
    lines.append("")
    lines.append("## 3. 目标对账拒绝与漂移告警")
    lines.extend(reconcile_alerts or ["- 暂无对账拒绝或漂移"])
    lines.append("- **判定边界**：`allow_independent_action` 仅表示图内未发现阻断，不构成合并、发布或外部授权。")
    lines.append("")
    lines.append("## 4. 待闭环验证项")
    lines.extend(open_checks or ["- 暂无待闭环项"])
    return "\n".join(lines) + "\n"


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="校验活体工作图不变量")
    p_val.add_argument("--graph", required=True, type=Path)

    p_exp = sub.add_parser("export-handoff", help="导出 <4KB 跨宿主交接信封")
    p_exp.add_argument("--graph", required=True, type=Path)
    p_exp.add_argument("--target-host", required=True)
    p_exp.add_argument("--max-bytes", type=int, default=MAX_HANDOFF_ENVELOPE_BYTES)
    p_exp.add_argument("--output", type=Path)

    p_rec = sub.add_parser("reconcile", help="在目标工作区执行对账与动作裁决")
    p_rec.add_argument("--envelope", required=True, type=Path)
    p_rec.add_argument("--workspace", default=None, type=Path)
    p_rec.add_argument("--actions", type=Path, help="可选候选动作 JSON 列表文件")
    p_rec.add_argument("--reader-id", default=None, help="可选阅读者身份标识")
    p_rec.add_argument("--allow-legacy-oversize", action="store_true", help="显式允许兼容读取历史超 4KB 旧版信封（不满足本次小信封承诺）")
    p_rec.add_argument("--output", type=Path)

    p_prune = sub.add_parser("prune", help="裁剪已闭合节点并返回新图与凋亡摘要")
    p_prune.add_argument("--graph", required=True, type=Path)
    p_prune.add_argument("--output", type=Path)

    p_cur = sub.add_parser("render-current", help="从活体工作图生成一屏 CURRENT.md")
    p_cur.add_argument("--graph", required=True, type=Path)
    p_cur.add_argument("--output", type=Path)

    p_sz = sub.add_parser("smart-zone", help="评估当前会话上下文与轮次是否接近 Smart Zone 切窗阈值")
    p_sz.add_argument("--tokens", required=True, type=int)
    p_sz.add_argument("--turns", required=True, type=int)
    p_sz.add_argument("--soft-limit", type=int, default=110000)
    p_sz.add_argument("--hard-limit", type=int, default=140000)
    p_sz.add_argument("--max-turns", type=int, default=25)

    p_brf = sub.add_parser("render-brief", help="生成仅聚焦偏离与阻断项的反 Workslop 异常差分简报")
    p_brf.add_argument("--graph", required=True, type=Path)
    p_brf.add_argument("--reconcile", type=Path)
    p_brf.add_argument("--output", type=Path)

    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI 入口：提供工作图校验、交接信封导出、目标对账、节点代谢、Smart Zone 评估与简报投影。"""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    args = _parse_args(argv)
    try:
        if args.command == "validate":
            graph = json.loads(args.graph.read_text(encoding="utf-8"))
            errors = validate_graph(graph)
            out = json.dumps({"valid": not errors, "errors": errors}, ensure_ascii=False, indent=2) + "\n"
            sys.stdout.write(out)
            return 0 if not errors else 1

        if args.command == "export-handoff":
            graph = json.loads(args.graph.read_text(encoding="utf-8"))
            env = export_handoff_envelope(graph, args.target_host, max_bytes=args.max_bytes)
            serialized = serialize_handoff_envelope(env)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_bytes(serialized)
            stdout_buf = getattr(sys.stdout, "buffer", None)
            if stdout_buf is not None:
                if hasattr(sys.stdout, "flush"):
                    sys.stdout.flush()
                stdout_buf.write(serialized)
                stdout_buf.flush()
            else:
                sys.stdout.write(serialized.decode("utf-8"))
            return 0

        if args.command == "reconcile":
            read_limit = MAX_LEGACY_ENVELOPE_READ_BYTES if args.allow_legacy_oversize else (MAX_HANDOFF_ENVELOPE_BYTES - 1)
            env, raw_len = _read_bounded_json_file(args.envelope, read_limit)
            actions = json.loads(args.actions.read_text(encoding="utf-8")) if args.actions else []
            res = reconcile_handoff_on_target(
                env,
                args.workspace,
                actions,
                allow_legacy_oversize=args.allow_legacy_oversize,
                received_bytes=raw_len,
                reader_id=args.reader_id,
            )
            out = json.dumps(res, ensure_ascii=False, indent=2) + "\n"
            if args.output:
                _write_text(args.output, out)
            sys.stdout.write(out)
            return 0 if not res["invariantViolations"] else 1

        if args.command == "prune":
            graph = json.loads(args.graph.read_text(encoding="utf-8"))
            new_graph, summary = prune_closed_nodes(graph)
            out = json.dumps({"graph": new_graph, "pruningSummary": summary}, ensure_ascii=False, indent=2) + "\n"
            if args.output:
                _write_text(args.output, json.dumps(new_graph, ensure_ascii=False, indent=2) + "\n")
            sys.stdout.write(out)
            return 0

        if args.command == "render-current":
            graph = json.loads(args.graph.read_text(encoding="utf-8"))
            md = render_current_markdown(graph)
            if args.output:
                _write_text(args.output, md)
            sys.stdout.write(md)
            return 0

        if args.command == "smart-zone":
            res = evaluate_smart_zone_window(
                args.tokens,
                args.turns,
                soft_limit_tokens=args.soft_limit,
                hard_limit_tokens=args.hard_limit,
                max_turns=args.max_turns,
            )
            out = json.dumps(res, ensure_ascii=False, indent=2) + "\n"
            sys.stdout.write(out)
            return 0

        if args.command == "render-brief":
            graph = json.loads(args.graph.read_text(encoding="utf-8"))
            rec = json.loads(args.reconcile.read_text(encoding="utf-8")) if args.reconcile else None
            brief = render_exception_brief(graph, reconcile_result=rec)
            if args.output:
                _write_text(args.output, brief)
            sys.stdout.write(brief)
            return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
