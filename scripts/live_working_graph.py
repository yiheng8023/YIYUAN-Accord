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
_POSIX_PRIVATE_PREFIXES = ("/Users/", "/home/", "/tmp/", "/var/", "/private/", "/mnt/")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_PURE_APPROVAL_CONDITIONS = frozenset({"explicit_release_by_owner", "joint_owner_approval", "approvers_only"})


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


def _require_str(value: Any) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def _safe_str_items(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    return [s for x in value if (s := _require_str(x))]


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
        ok, err = validate_portable_source_ref(entry.get("sourceRef"))
        if not ok:
            raise ValueError(f"{field_name} entry for {key_val!r}: {err}")
        rec = {key_name: key_val, "sourceRef": str(entry["sourceRef"]).strip()}
        if "sourceDigest" in entry and entry["sourceDigest"] is not None:
            if not _is_valid_sha256(entry["sourceDigest"]):
                raise ValueError(f"{field_name} entry for {key_val!r}: sourceDigest must be 64-char sha256")
            rec["sourceDigest"] = str(entry["sourceDigest"]).strip()
        items.append(rec)
    return items


def _normalize_condition_satisfaction(value: Any) -> dict[str, str]:
    if not isinstance(value, Mapping):
        raise ValueError("conditionSatisfiedBy must be an object")
    ok, err = validate_portable_source_ref(value.get("sourceRef"))
    if not ok:
        raise ValueError(f"conditionSatisfiedBy: {err}")
    res = {"sourceRef": str(value["sourceRef"]).strip()}
    if "condition" in value and value["condition"] is not None:
        cond = _require_str(value["condition"])
        if not cond:
            raise ValueError("conditionSatisfiedBy.condition must be non-empty when set")
        res["condition"] = cond
    if "sourceDigest" in value and value["sourceDigest"] is not None:
        if not _is_valid_sha256(value["sourceDigest"]):
            raise ValueError("conditionSatisfiedBy: sourceDigest must be 64-char sha256")
        res["sourceDigest"] = str(value["sourceDigest"]).strip()
    return res


def _normalize_pause_fields(fields: dict[str, Any]) -> None:
    for list_field in ("appliesTo", "requiredApprovers", "releaseOwners", "authorizedApprovers", "requiredChecks"):
        if list_field in fields and fields[list_field] is not None:
            raw = fields[list_field]
            if not isinstance(raw, (list, tuple)) or any(not isinstance(x, str) or not x.strip() for x in raw):
                raise ValueError(f"{list_field} must be a list of non-empty strings")
            fields[list_field] = [x.strip() for x in raw]
    for str_field in ("owner", "releaseCondition"):
        if str_field in fields and fields[str_field] is not None:
            val = _require_str(fields[str_field])
            if not val:
                raise ValueError(f"{str_field} must be a non-empty string")
            fields[str_field] = val
    if "released" in fields and fields["released"] is not None and not isinstance(fields["released"], bool):
        raise ValueError("released must be a boolean")
    if "sourceDigest" in fields and fields["sourceDigest"] is not None:
        if not _is_valid_sha256(fields["sourceDigest"]):
            raise ValueError("sourceDigest must be a 64-char sha256")
        fields["sourceDigest"] = str(fields["sourceDigest"]).strip()
    if "confirmedBy" in fields and fields["confirmedBy"] is not None:
        fields["confirmedBy"] = _normalize_sourced_entries(fields["confirmedBy"], "confirmedBy", "approver")
    if "satisfiedChecks" in fields and fields["satisfiedChecks"] is not None:
        fields["satisfiedChecks"] = _normalize_sourced_entries(fields["satisfiedChecks"], "satisfiedChecks", "check")
    if "conditionSatisfiedBy" in fields and fields["conditionSatisfiedBy"] is not None:
        fields["conditionSatisfiedBy"] = _normalize_condition_satisfaction(fields["conditionSatisfiedBy"])


def _verify_source_claim(
    record: Mapping[str, Any],
    permitted_sources: Any,
    read_cache: dict[str, str | None],
) -> tuple[str, str] | None:
    sref = _require_str(record.get("sourceRef"))
    dig = _require_str(record.get("sourceDigest"))
    if not sref or not dig:
        return None
    if permitted_sources is None:
        return (sref, "unverified_missing_permitted_sources")
    if sref not in read_cache:
        try:
            raw = permitted_sources(sref) if callable(permitted_sources) else permitted_sources[sref]
        except (KeyError, LookupError, OSError, ValueError, TypeError):
            read_cache[sref] = None
        else:
            if isinstance(raw, bytes):
                read_cache[sref] = sha256(raw).hexdigest()
            elif isinstance(raw, str):
                read_cache[sref] = sha256(raw.encode("utf-8")).hexdigest()
            else:
                read_cache[sref] = None
    actual_dig = read_cache[sref]
    if actual_dig is None:
        return (sref, "unknown_unreadable_source")
    if actual_dig != dig:
        return (sref, "source_content_drifted")
    return None


def _evaluate_pause_binding(
    binding: Mapping[str, Any],
    *,
    permitted_sources: Any = None,
    read_cache: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    cache = read_cache if read_cache is not None else {}
    evidence_issues: list[dict[str, str]] = []
    if top_issue := _verify_source_claim(binding, permitted_sources, cache):
        evidence_issues.append({"sourceRef": top_issue[0], "status": top_issue[1]})

    malformed = False
    lists_out: dict[str, list[str]] = {}
    for fname in ("requiredApprovers", "releaseOwners", "authorizedApprovers", "requiredChecks", "appliesTo", "domains"):
        raw = binding.get(fname)
        if raw is not None and not isinstance(raw, (list, tuple)):
            malformed = True
        lists_out[fname] = _safe_str_items(raw)

    owner_val = _require_str(binding.get("owner"))
    if binding.get("owner") is not None and owner_val is None:
        malformed = True
    rc = _require_str(binding.get("releaseCondition")) or ""

    confirmed_set: set[str] = set()
    for c in (binding.get("confirmedBy") or ()):
        if not isinstance(c, Mapping):
            continue
        appr = _require_str(c.get("approver"))
        ok, _ = validate_portable_source_ref(c.get("sourceRef"))
        if not (appr and ok):
            continue
        if issue := _verify_source_claim(c, permitted_sources, cache):
            evidence_issues.append({"sourceRef": issue[0], "status": issue[1], "approver": appr})
            continue
        confirmed_set.add(appr)

    all_required: list[str] = []
    for name in (
        lists_out["requiredApprovers"]
        + ([owner_val] if owner_val else [])
        + lists_out["releaseOwners"]
        + (lists_out["authorizedApprovers"] if rc == "joint_owner_approval" else [])
    ):
        if name and name not in all_required:
            all_required.append(name)
    missing_approvers = [a for a in all_required if a not in confirmed_set]

    satisfied_checks: set[str] = set()
    for s in (binding.get("satisfiedChecks") or ()):
        if not isinstance(s, Mapping):
            continue
        chk = _require_str(s.get("check"))
        ok, _ = validate_portable_source_ref(s.get("sourceRef"))
        if not (chk and ok):
            continue
        if issue := _verify_source_claim(s, permitted_sources, cache):
            evidence_issues.append({"sourceRef": issue[0], "status": issue[1], "check": chk})
            continue
        satisfied_checks.add(chk)
    missing_checks = [c for c in lists_out["requiredChecks"] if c not in satisfied_checks]

    csat = binding.get("conditionSatisfiedBy")
    cond_sat_valid = False
    if isinstance(csat, Mapping):
        ok, _ = validate_portable_source_ref(csat.get("sourceRef"))
        cname = _require_str(csat.get("condition"))
        if issue := _verify_source_claim(csat, permitted_sources, cache):
            evidence_issues.append({"sourceRef": issue[0], "status": issue[1], "condition": cname or rc})
        else:
            cond_sat_valid = bool(rc and ok and cname and cname == rc)

    explicit_released = binding.get("released") is True
    approvers_ok = not missing_approvers
    auth_approvers = lists_out["authorizedApprovers"]
    explicit_owners = ([owner_val] if owner_val else []) + lists_out["releaseOwners"]
    unsatisfied_rc: str | None = None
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
    elif not all_required and not lists_out["requiredChecks"]:
        rc_ok = explicit_released
    else:
        rc_ok = True

    active = bool(missing_approvers or missing_checks or not rc_ok or malformed or evidence_issues)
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
    if rc := _require_str(node.get("releaseCondition")):
        binding["releaseCondition"] = rc
    if req:
        binding["requiredApprovers"] = req
        binding["missingApprovers"] = eval_res["missingApprovers"]
    if node.get("confirmedBy"):
        binding["confirmedBy"] = list(node["confirmedBy"])
    if req_checks:
        binding["requiredChecks"] = req_checks
        binding["missingChecks"] = eval_res["missingChecks"]
    if node.get("satisfiedChecks"):
        binding["satisfiedChecks"] = list(node["satisfiedChecks"])
    if node.get("conditionSatisfiedBy"):
        binding["conditionSatisfiedBy"] = dict(node["conditionSatisfiedBy"])
    if eval_res["unsatisfiedReleaseCondition"]:
        binding["unsatisfiedReleaseCondition"] = eval_res["unsatisfiedReleaseCondition"]
    if node.get("released") is True:
        binding["released"] = True
    return binding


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
    if kind == "intent_pause":
        _normalize_pause_fields(fields)
    node.update(fields)
    graph["nodes"].append(node)
    return node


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
        if node.get("kind") == "intent_pause":
            try:
                _normalize_pause_fields(dict(node))
            except ValueError as exc:
                errors.append(f"{nid}: {exc}")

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
        ok, ref_err = validate_portable_source_ref(str(edge.get("sourceRef", "")))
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
    ):
        if opt in node and node[opt] is not None:
            view[opt] = node[opt]
    return view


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
            pause_bindings.append(_build_pause_binding(node))
            for target in node.get("protectedTargets", ()):
                protected_targets.append({"path": _normalize_rel_path(target["path"]), "sha256": target["sha256"]})
        elif kind == "effect":
            effects.append({
                "id": node["id"],
                "targetPath": node["targetPath"],
                "sha256": node["sha256"],
                "status": node["status"],
                "sourceRef": node["sourceRef"],
            })
        elif kind == "unknown":
            unknown_locks.append({
                "id": node["id"],
                "summary": node.get("summary", node["id"]),
                "blocksTargets": list(node.get("blocksTargets", ())),
                "sourceRef": node["sourceRef"],
            })
        elif kind == "capability":
            capabilities.append({
                "id": node["id"],
                "summary": node.get("summary", node["id"]),
                "status": node["status"],
                "sourceRef": node["sourceRef"],
            })

        # 单独明示需要随任务保留的孤立/探索节点，体现有界闭环与自由探索并存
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

    # 汇总尚未经当前任务/目标/修订绑定回执确认的已关闭 Effect 摘要，防止闭节点后重复写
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

    # 精确计算插入真实字节数后的紧凑 JSON 长度，并与 serialize_handoff_envelope 保持逐字节一致
    preliminary_len = len(serialize_handoff_envelope(envelope))
    envelope["envelopeBytes"] = preliminary_len
    actual_len = len(serialize_handoff_envelope(envelope))
    if actual_len != preliminary_len:
        envelope["envelopeBytes"] = actual_len
        actual_len = len(serialize_handoff_envelope(envelope))
        envelope["envelopeBytes"] = actual_len

    if actual_len >= max_bytes:
        raise ValueError(f"Handoff envelope exceeds limit ({actual_len} >= {max_bytes} bytes)")

    return envelope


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


def reconcile_handoff_on_target(
    envelope: Mapping[str, Any],
    workspace_root: str | Path,
    proposed_actions: Sequence[Mapping[str, Any]] = (),
    confirmed_closed_effect_ids: Sequence[Any] = (),
    *,
    allow_legacy_oversize: bool = False,
    received_bytes: int | None = None,
    permitted_sources: Any = None,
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
    ws = Path(workspace_root).resolve()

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
        try:
            rel_res = disk_path.relative_to(ws)
        except ValueError:
            return
        _, _, deep_p, deep_u = _uncertain_scope_keys(ws, rel_res)
        uncertain_precise_scopes.update(deep_p)
        uncertain_unknown_ci_scopes.update(deep_u)

    def _hits_uncertain_scope(disk_path: Path | None) -> bool:
        if disk_path is None or (not uncertain_precise_scopes and not uncertain_unknown_ci_scopes):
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

    # 1. 回读受保护目标真实磁盘哈希（按接收端真实对象身份及目录三态语义索引）
    protected_map: dict[tuple[Any, ...], str] = {}
    protected_drift: list[dict[str, Any]] = []
    protected_uncertain: list[dict[str, Any]] = []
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
    verified_effect_paths: set[tuple[Any, ...]] = set()
    drifted_effect_paths: dict[tuple[Any, ...], str] = {}
    effect_statuses: list[dict[str, Any]] = []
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
    if not env_task_id or not env_goal:
        raise ValueError("Envelope must include non-empty taskId and goal")
    external_receipts = [item for item in confirmed_closed_effect_ids if isinstance(item, Mapping)]
    verified_closed_effect_paths: dict[tuple[Any, ...], dict[str, Any]] = {}
    closed_drifted_paths: dict[tuple[Any, ...], tuple[str, str]] = {}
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

    # 3. 收集暂停域、per-hold 来源绑定与未决窄锁作用域（动作 ID 保留原串精确匹配，工作区文件路径独立归一化）
    pause_domains = {str(d) for d in envelope.get("pauseDomains", ())}
    source_read_cache: dict[str, str | None] = {}
    binding_covered_domains: set[str] = set()
    evaluated_bindings: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for raw_b in envelope.get("pauseBindings", ()):
        if not isinstance(raw_b, Mapping):
            continue
        b = dict(raw_b)
        binding_covered_domains.update(str(d) for d in b.get("domains", ()) if isinstance(d, str))
        evaluated_bindings.append((b, _evaluate_pause_binding(b, permitted_sources=permitted_sources, read_cache=source_read_cache)))
    flat_only_domains = pause_domains - binding_covered_domains
    blocked_action_ids_from_unknown: set[str] = set()
    blocked_path_keys_from_unknown: set[tuple[Any, ...]] = set()
    for lock in envelope.get("unknownLocks", ()):
        for tgt in lock.get("blocksTargets", ()):
            if not isinstance(tgt, str) or not tgt.strip():
                continue
            blocked_action_ids_from_unknown.add(tgt)
            if tgt == tgt.strip():
                norm_lock_target = _normalize_rel_path(tgt)
                if norm_lock_target and _is_safe_workspace_relative_path(norm_lock_target):
                    l_keys, _ldisk, _l_inside = _workspace_path_keys(ws, norm_lock_target)
                    precise_l_keys, l_u_ci, l_unc_p, l_unc_u, _ = _split_path_keys(l_keys)
                    _record_ambiguity(l_u_ci, l_unc_p, l_unc_u, precise_l_keys)
                    blocked_path_keys_from_unknown.update(precise_l_keys)

    decisions: list[dict[str, Any]] = []
    duplicate_writes_prevented = 0
    blocked_actions = 0
    allowed_actions = 0
    allowed_target_keys: list[tuple[str, frozenset[tuple[Any, ...]], Path | None, set[tuple[Any, ...]], set[tuple[Any, ...]]]] = []

    for action in proposed_actions:
        aid = str(action.get("id", ""))
        kind = str(action.get("kind", "write"))
        raw_target = action.get("targetPath")
        target_rel = _normalize_rel_path(str(raw_target)) if raw_target else ""
        domain = str(action.get("domain", ""))

        action_precise_keys: frozenset[tuple[Any, ...]] = frozenset()
        action_unknown_ci_keys: set[tuple[Any, ...]] = set()
        action_known_ci_folded: set[tuple[Any, ...]] = set()
        action_unknown_ci_folded: set[tuple[Any, ...]] = set()
        action_uncertain_meta = False
        target_disk_path: Path | None = None
        if target_rel:
            target_keys, target_disk_path, target_inside = _workspace_path_keys(ws, target_rel)
            if not target_inside or not target_keys:
                decisions.append({"id": aid, "decision": "blocked_unsafe_path", "targetPath": target_rel})
                blocked_actions += 1
                continue
            p_list, action_unknown_ci_keys, _, _, action_uncertain_meta = _split_path_keys(target_keys)
            action_precise_keys = frozenset(p_list)
            action_known_ci_folded = {k[1:] for k in action_precise_keys if k[0] == "pending_ci"}
            action_unknown_ci_folded = {k[1:] for k in action_unknown_ci_keys}

        if kind == "read":
            decisions.append({"id": aid, "decision": "allow_read", "targetPath": target_rel})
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
            decisions.append({"id": aid, "decision": "skip_duplicate_write", "targetPath": target_rel})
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

        match_keys = {x for x in (aid, domain, target_rel) if x}
        matched_bindings: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for b, eval_b in evaluated_bindings:
            if not eval_b["active"]:
                continue
            b_applies = set(_safe_str_items(b.get("appliesTo")))
            if b_applies:
                hit = bool(match_keys & b_applies)
            else:
                hit = bool(domain and domain in set(_safe_str_items(b.get("domains"))))
            if hit:
                matched_bindings.append((b, eval_b))
        if matched_bindings:
            first_b, _ = matched_bindings[0]
            p_dec: dict[str, Any] = {
                "id": aid,
                "decision": "blocked_by_pause",
                "holdId": first_b.get("id"),
                "holdIds": [b_i.get("id") for b_i, _ in matched_bindings if b_i.get("id")],
                "sourceRef": first_b.get("sourceRef"),
            }
            if domain:
                p_dec["domain"] = domain
            for k in ("missingApprovers", "missingChecks", "sourceEvidenceIssues"):
                merged = [x for _, eb in matched_bindings for x in eb[k] if x]
                if merged:
                    p_dec[k] = merged if k == "sourceEvidenceIssues" else list(dict.fromkeys(merged))
            unsat = next((eb["unsatisfiedReleaseCondition"] for _, eb in matched_bindings if eb["unsatisfiedReleaseCondition"]), None)
            if unsat:
                p_dec["unsatisfiedReleaseCondition"] = unsat
            decisions.append(p_dec)
            blocked_actions += 1
            continue

        if domain and domain in flat_only_domains:
            decisions.append({"id": aid, "decision": "blocked_by_pause", "domain": domain})
            blocked_actions += 1
            continue

        if (aid and aid in blocked_action_ids_from_unknown) or _any_key_in_set(
            action_precise_keys, blocked_path_keys_from_unknown
        ):
            decisions.append({"id": aid, "decision": "blocked_by_unknown_lock", "targetPath": target_rel})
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

        decisions.append({"id": aid, "decision": "allow_independent_action", "targetPath": target_rel})
        allowed_actions += 1
        allowed_target_keys.append((aid, action_precise_keys, target_disk_path, action_known_ci_folded, action_unknown_ci_folded))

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

    return {
        "schema": RECONCILE_SCHEMA,
        "taskId": env_task_id,
        "goal": env_goal,
        "revision": env_revision,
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
        "pauseMarkers": list(envelope.get("pauseMarkers", ())),
        "protectedTargetDrift": protected_drift,
        "protectedTargetUncertain": protected_uncertain,
        "effectStatuses": effect_statuses,
        "decisions": decisions,
        "duplicateWritesPrevented": duplicate_writes_prevented,
        "blockedActions": blocked_actions,
        "allowedActions": allowed_actions,
        "preservedIsolatedNodes": list(envelope.get("isolatedExploratoryNodes", ())),
        "invariantViolations": invariant_violations,
    }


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
    p_rec.add_argument("--workspace", required=True, type=Path)
    p_rec.add_argument("--actions", type=Path, help="可选候选动作 JSON 列表文件")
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
