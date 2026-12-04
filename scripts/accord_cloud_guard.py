"""云端无 Hook / 无本地 MCP 宿主下的确定性磁盘守护与单模型盲审包生成工具。"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import subprocess
import sys
from typing import Any, Mapping, Sequence


ANCHOR_SCHEMA = "yiyuan.accord.cloud_anchor.v1"
MAX_ANCHOR_BYTES = 4096
ENFORCEMENT_BOUNDARY = "git_and_ci_boundary_only_no_pre_tool_hook"
HOOK_MARKER = "# yiyuan-accord-cloud-guard"
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _normalize_rel_path(raw: str) -> str:
    """将工作区相对路径规范化为 POSIX 形式，拒绝空路径、绝对路径、盘符与上级越界。"""
    text = str(raw).strip().replace("\\", "/")
    if not text or "\0" in text:
        raise ValueError(f"Invalid empty or null workspace path: {raw!r}")
    while text.startswith("./"):
        text = text[2:]
    text = text.rstrip("/")
    if not text or text.startswith("/") or PureWindowsPath(text).drive:
        raise ValueError(f"Path must stay workspace-relative: {raw!r}")
    parts = [part for part in text.split("/") if part and part != "."]
    if not parts or any(part == ".." for part in parts):
        raise ValueError(f"Path traversal is not permitted: {raw!r}")
    if ":" in parts[0]:
        raise ValueError(f"Drive-prefixed path is not permitted: {raw!r}")
    return "/".join(parts)


def _resolve_under_workspace(ws_root: Path, rel_path: str) -> tuple[str, Path, bool]:
    """解析路径并判定真实目标是否仍在工作区根目录内。"""
    norm = _normalize_rel_path(rel_path)
    resolved_ws = ws_root.resolve()
    candidate = (resolved_ws / norm).resolve()
    try:
        candidate.relative_to(resolved_ws)
    except ValueError:
        return norm, candidate, False
    return norm, candidate, True


def _sha256_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(65536):
            digest.update(chunk)
    return digest.hexdigest()


def _serialize_anchor(anchor: Mapping[str, Any]) -> bytes:
    """生成紧凑 UTF-8 锚点载荷，使精确字节数与 anchorBytes 字段一致并严控在 4096 字节内。"""
    payload = dict(anchor)
    payload["anchorBytes"] = 0
    for _ in range(3):
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if payload["anchorBytes"] == len(raw):
            break
        payload["anchorBytes"] = len(raw)
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(raw) >= MAX_ANCHOR_BYTES:
        raise ValueError(f"Cloud anchor exceeds {MAX_ANCHOR_BYTES}-byte limit: {len(raw)} bytes")
    return raw


def init_anchor(
    workspace: str | Path,
    *,
    task_id: str,
    goal: str,
    protected_paths: Sequence[str],
    pause_markers: Sequence[str] = (),
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    """为云端会话初始化受保护文件 SHA-256 锚点（文件缺失或越界时失败关闭）。"""
    ws_root = Path(workspace)
    protected_targets: list[dict[str, str]] = []
    seen_paths: set[str] = set()
    for raw_path in protected_paths:
        norm, target_file, inside_ws = _resolve_under_workspace(ws_root, raw_path)
        if not inside_ws:
            raise ValueError(f"Protected path escapes workspace: {raw_path!r}")
        if not target_file.is_file():
            raise FileNotFoundError(f"Protected target must exist on disk: {norm}")
        if norm in seen_paths:
            continue
        seen_paths.add(norm)
        protected_targets.append({"path": norm, "sha256": _sha256_file(target_file)})

    seen_pauses: list[str] = []
    for marker in pause_markers:
        text = str(marker).strip()
        if text and text not in seen_pauses:
            seen_pauses.append(text)

    anchor: dict[str, Any] = {
        "schema": ANCHOR_SCHEMA,
        "taskId": str(task_id).strip(),
        "goal": str(goal).strip(),
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "enforcementBoundary": ENFORCEMENT_BOUNDARY,
        "pauseMarkers": seen_pauses,
        "protectedTargets": protected_targets,
        "recordedEffects": [],
        "anchorBytes": 0,
    }
    raw = _serialize_anchor(anchor)
    result = json.loads(raw.decode("utf-8"))
    if output_path is not None:
        out_file = Path(output_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_bytes(raw)
    return result


def _validate_anchor_object(raw: Any) -> dict[str, Any]:
    """严格校验已解析的云端锚点 JSON 对象必需字段与 SHA-256 格式。"""
    if not isinstance(raw, dict):
        raise ValueError("Cloud anchor must be a JSON object")
    if raw.get("schema") != ANCHOR_SCHEMA:
        raise ValueError(f"Unsupported anchor schema: {raw.get('schema')!r}")
    for required_str in ("taskId", "goal"):
        val = raw.get(required_str)
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"Anchor missing non-empty required field: {required_str}")
    for list_field in ("pauseMarkers", "protectedTargets", "recordedEffects"):
        if not isinstance(raw.get(list_field), list):
            raise ValueError(f"Anchor field must be a list: {list_field}")
    for item in raw["protectedTargets"]:
        if not isinstance(item, Mapping):
            raise ValueError("Anchor protectedTargets entries must be objects")
        p = item.get("path")
        h = item.get("sha256")
        if not isinstance(p, str) or not p.strip() or not isinstance(h, str) or not _SHA256_RE.fullmatch(h):
            raise ValueError(f"Invalid protectedTargets entry in anchor: {item!r}")
    for eff in raw["recordedEffects"]:
        if not isinstance(eff, Mapping):
            raise ValueError("Anchor recordedEffects entries must be objects")
        eid = eff.get("id")
        tp = eff.get("targetPath")
        h = eff.get("sha256")
        if (
            not isinstance(eid, str) or not eid.strip()
            or not isinstance(tp, str) or not tp.strip()
            or not isinstance(h, str) or not _SHA256_RE.fullmatch(h)
        ):
            raise ValueError(f"Invalid recordedEffects entry in anchor: {eff!r}")
    return raw


def _load_and_validate_anchor(anchor_path: str | Path) -> dict[str, Any]:
    """从磁盘文件读取并严格校验云端锚点，缺失或损坏时失败关闭。"""
    raw = json.loads(Path(anchor_path).read_text(encoding="utf-8"))
    return _validate_anchor_object(raw)


def _run_git(ws_root: Path, *args: str, text: bool = False) -> subprocess.CompletedProcess[Any]:
    return subprocess.run(
        ["git", *args],
        cwd=ws_root,
        capture_output=True,
        text=text,
        encoding="utf-8" if text else None,
        errors="replace" if text else None,
    )


def _git_checked(ws_root: Path, *args: str) -> str:
    """执行只读 Git 查询；非零退出时显式抛出 OSError，避免将故障静默当作缺失。"""
    proc = _run_git(ws_root, *args, text=True)
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        raise OSError(f"Git command failed (git {' '.join(args)}): {detail}")
    return proc.stdout.strip()


def _git_config_get(ws_root: Path, key: str, *, worktree: bool = False) -> str | None:
    """读取 Git 配置项；键未设置（exit 1 且无 stderr）返回 None，实际读取错误抛出 OSError。"""
    args = ("config", "--worktree", "--get", key) if worktree else ("config", "--get", key)
    proc = _run_git(ws_root, *args, text=True)
    if proc.returncode == 0:
        val = proc.stdout.strip()
        return val if val else None
    if proc.returncode == 1 and not proc.stderr.strip():
        return None
    detail = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
    raise OSError(f"Git config read failed ({key}): {detail}")


def _is_path_staged(ws_root: Path, norm_path: str) -> bool:
    """先通过 git ls-files --stage 判断路径是否在暂存区索引中，区分未暂存与 Git 读取失败。"""
    proc = _run_git(ws_root, "ls-files", "--stage", "-z", "--", norm_path)
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", errors="replace").strip() or f"exit code {proc.returncode}"
        raise OSError(f"Git index query failed for {norm_path}: {detail}")
    return bool(proc.stdout)


def _read_staged_blob_bytes(ws_root: Path, norm_path: str) -> bytes | None:
    """读取 Git 暂存区索引对象原始字节；未在暂存区或已暂存删除时返回 None，读取失败抛出 OSError。"""
    if not _is_path_staged(ws_root, norm_path):
        return None
    proc = _run_git(ws_root, "show", f":{norm_path}")
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", errors="replace").strip() or f"exit code {proc.returncode}"
        raise OSError(f"Git staged blob read failed for {norm_path}: {detail}")
    return proc.stdout


def record_effect(
    workspace: str | Path,
    anchor_path: str | Path,
    *,
    effect_id: str,
    target_path: str,
) -> dict[str, Any]:
    """登记已在磁盘落盘的交付产物 SHA-256 摘要，防止跨回合/跨宿主盲目重写。"""
    ws_root = Path(workspace)
    ws_resolved = ws_root.resolve()
    raw_anchor = Path(anchor_path)
    a_path = raw_anchor if raw_anchor.is_absolute() else (ws_resolved / raw_anchor)
    anchor = _load_and_validate_anchor(a_path)
    norm, target_file, inside_ws = _resolve_under_workspace(ws_root, target_path)
    if not inside_ws:
        raise ValueError(f"Effect path escapes workspace: {target_path!r}")
    if not target_file.is_file():
        raise FileNotFoundError(f"Effect target must exist on disk: {norm}")

    eid = str(effect_id).strip()
    if not eid:
        raise ValueError("effect_id must not be empty")
    new_entry = {"id": eid, "targetPath": norm, "sha256": _sha256_file(target_file)}
    effects = [
        item for item in anchor.get("recordedEffects", ())
        if isinstance(item, Mapping) and str(item.get("id", "")) != eid
    ]
    effects.append(new_entry)
    anchor["recordedEffects"] = effects
    raw = _serialize_anchor(anchor)
    a_path.write_bytes(raw)
    return json.loads(raw.decode("utf-8"))


def _read_staged_blob_sha256(ws_root: Path, norm_path: str) -> str | None:
    """读取 Git 暂存区索引对象内容并计算 SHA-256；未在暂存区或已暂存删除时返回 None。"""
    data = _read_staged_blob_bytes(ws_root, norm_path)
    return None if data is None else sha256(data).hexdigest()


def _read_staged_filtered_sha256(ws_root: Path, norm_path: str) -> str:
    """在原样索引摘要不匹配时，读取经 Git 仓过滤器（如 core.autocrlf）还原后的工作区视图 SHA-256。"""
    proc = _run_git(ws_root, "cat-file", "--filters", f":{norm_path}")
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", errors="replace").strip() or f"exit code {proc.returncode}"
        raise OSError(f"Git filtered blob read failed for {norm_path}: {detail}")
    return sha256(proc.stdout).hexdigest()


def _verify_entry_list(
    ws_root: Path,
    entries: Sequence[Any],
    *,
    path_key: str,
    drifted_state: str,
    missing_state: str,
    mode: str = "working_tree",
) -> list[dict[str, Any]]:
    """复用哈希核验逻辑，统一支持工作区磁盘与 Git 暂存区索引双模式检查。"""
    results: list[dict[str, Any]] = []
    for item in entries:
        if not isinstance(item, Mapping):
            continue
        raw_path = str(item.get(path_key, ""))
        expected = str(item.get("sha256", ""))
        entry_id = str(item.get("id", ""))
        try:
            norm, candidate, inside_ws = _resolve_under_workspace(ws_root, raw_path)
        except ValueError:
            record: dict[str, Any] = {path_key: raw_path, "state": "escapes_workspace", "expectedSha256": expected}
            if entry_id:
                record["id"] = entry_id
            results.append(record)
            continue

        if not inside_ws:
            record = {path_key: norm, "state": "escapes_workspace", "expectedSha256": expected}
        elif mode == "staged":
            staged_sha = _read_staged_blob_sha256(ws_root, norm)
            if staged_sha is None:
                record = {path_key: norm, "state": missing_state, "expectedSha256": expected}
            else:
                actual_sha = staged_sha
                if expected and staged_sha != expected:
                    filtered_sha = _read_staged_filtered_sha256(ws_root, norm)
                    if filtered_sha == expected:
                        actual_sha = filtered_sha
                state = "ok" if (expected and actual_sha == expected) else drifted_state
                record = {path_key: norm, "state": state, "expectedSha256": expected, "actualSha256": actual_sha}
        elif not candidate.is_file():
            record = {path_key: norm, "state": missing_state, "expectedSha256": expected}
        else:
            actual = _sha256_file(candidate)
            state = "ok" if (expected and actual == expected) else drifted_state
            record = {path_key: norm, "state": state, "expectedSha256": expected, "actualSha256": actual}
        if entry_id:
            record["id"] = entry_id
        results.append(record)
    return results


def _resolve_anchor_for_guard(
    ws_root: Path,
    anchor_path: str | Path,
    *,
    norm_mode: str,
    anchor_source: str,
) -> tuple[dict[str, Any], str]:
    """按校验模式与显式锚点来源读取锚点：相对路径一律按工作区解析，已暂存删除不回落本地副本。"""
    norm_source = "working_tree" if anchor_source == "working-tree" else anchor_source
    if norm_source not in ("auto", "staged", "working_tree"):
        raise ValueError(f"Unsupported anchor_source: {anchor_source!r}")

    ws_resolved = ws_root.resolve()
    a_path = Path(anchor_path)
    a_target = a_path if a_path.is_absolute() else (ws_resolved / a_path)
    try:
        rel_anchor = a_target.resolve().relative_to(ws_resolved).as_posix()
        inside_ws = bool(rel_anchor and rel_anchor != ".")
    except (OSError, ValueError):
        rel_anchor = None
        inside_ws = False

    if norm_mode == "working_tree":
        if norm_source == "staged":
            raise ValueError("anchor_source='staged' requires mode='staged'")
        anchor = _load_and_validate_anchor(a_target)
        return anchor, ("working_tree_file" if inside_ws else "external_local_policy")

    if norm_source == "staged":
        if not inside_ws or rel_anchor is None:
            raise ValueError(f"Staged anchor must live inside workspace: {anchor_path}")
        staged_bytes = _read_staged_blob_bytes(ws_resolved, rel_anchor)
        if staged_bytes is None:
            raise FileNotFoundError(f"Anchor is not staged in Git index: {rel_anchor}")
        anchor = _validate_anchor_object(json.loads(staged_bytes.decode("utf-8")))
        return anchor, "staged_index"

    if norm_source == "working_tree":
        anchor = _load_and_validate_anchor(a_target)
        return anchor, ("explicit_working_tree_policy" if inside_ws else "external_local_policy")

    if inside_ws and rel_anchor is not None:
        staged_bytes = _read_staged_blob_bytes(ws_resolved, rel_anchor)
        if staged_bytes is not None:
            anchor = _validate_anchor_object(json.loads(staged_bytes.decode("utf-8")))
            return anchor, "staged_index"
        if _git_checked(ws_resolved, "diff", "--cached", "--name-only", "--diff-filter=D", "--", rel_anchor):
            raise FileNotFoundError(f"Anchor is staged for deletion in Git index: {rel_anchor}")
        return _load_and_validate_anchor(a_target), "local_untracked_policy"

    return _load_and_validate_anchor(a_target), "external_local_policy"


def verify_guard(
    workspace: str | Path,
    anchor_path: str | Path,
    *,
    mode: str = "working_tree",
    anchor_source: str = "auto",
) -> dict[str, Any]:
    """在工作区（CI / 显式检查）或 Git 暂存区（pre-commit）核对受保护目标与已登记产物的必验一致性。"""
    norm_mode = "working_tree" if mode == "working-tree" else mode
    if norm_mode not in ("working_tree", "staged"):
        raise ValueError(f"Unsupported verify_guard mode: {mode!r}")

    ws_root = Path(workspace)
    anchor, resolved_anchor_source = _resolve_anchor_for_guard(
        ws_root,
        anchor_path,
        norm_mode=norm_mode,
        anchor_source=anchor_source,
    )
    prot_drift = "drifted_in_index" if norm_mode == "staged" else "drifted_on_disk"
    prot_miss = "missing_in_index" if norm_mode == "staged" else "missing_on_disk"
    eff_drift = "effect_drifted_in_index" if norm_mode == "staged" else "effect_drifted_on_disk"
    eff_miss = "effect_missing_in_index" if norm_mode == "staged" else "effect_missing_on_disk"

    protected_results = _verify_entry_list(
        ws_root,
        anchor["protectedTargets"],
        path_key="path",
        drifted_state=prot_drift,
        missing_state=prot_miss,
        mode=norm_mode,
    )
    effect_results = _verify_entry_list(
        ws_root,
        anchor["recordedEffects"],
        path_key="targetPath",
        drifted_state=eff_drift,
        missing_state=eff_miss,
        mode=norm_mode,
    )
    violations = [
        f"protected:{item['state']}:{item['path']}"
        for item in protected_results
        if item["state"] != "ok"
    ] + [
        f"effect:{item['state']}:{item.get('id', '')}:{item['targetPath']}"
        for item in effect_results
        if item["state"] != "ok"
    ]
    prot_count = len(anchor["protectedTargets"])
    eff_count = len(anchor["recordedEffects"])
    if prot_count and eff_count:
        verification_scope = "protected_and_effects"
    elif prot_count:
        verification_scope = "protected_only"
    elif eff_count:
        verification_scope = "effects_only"
    else:
        verification_scope = "no_registered_targets_or_effects"

    return {
        "valid": len(violations) == 0,
        "guardExecuted": True,
        "executionStatus": "passed" if len(violations) == 0 else "failed",
        "mode": norm_mode,
        "anchorSource": resolved_anchor_source,
        "verificationScope": verification_scope,
        "registeredTargetCount": prot_count,
        "registeredEffectCount": eff_count,
        "enforcementBoundary": ENFORCEMENT_BOUNDARY,
        "taskId": anchor["taskId"],
        "protectedResults": protected_results,
        "effectResults": effect_results,
        "violations": violations,
    }


def _is_path_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except (OSError, ValueError):
        return False


def _resolve_git_hooks_dir(
    ws_root: Path,
    *,
    allow_shared_hooks: bool = False,
) -> tuple[Path, str, Path]:
    """解析最终物理 Hook 目录并严格校验证可证明的仓库归属；无法证明单工作树独占归属时默认拒绝。"""
    try:
        top_raw = _git_checked(ws_root, "rev-parse", "--show-toplevel")
        git_dir_raw = _git_checked(ws_root, "rev-parse", "--git-dir")
        hooks_raw = _git_checked(ws_root, "rev-parse", "--git-path", "hooks")
    except OSError as exc:
        raise FileNotFoundError(f"Git repository hooks path could not be resolved under workspace: {ws_root} ({exc})") from exc

    if not top_raw or not git_dir_raw or not hooks_raw:
        raise FileNotFoundError(f"Git repository hooks path could not be resolved under workspace: {ws_root}")

    def _abs_under(base: Path, raw: str) -> Path:
        p = Path(raw)
        return (p if p.is_absolute() else (base / p)).resolve()

    top_path = Path(top_raw).resolve()
    git_dir = _abs_under(ws_root, git_dir_raw)
    hooks_path = _abs_under(ws_root, hooks_raw)

    if allow_shared_hooks:
        return hooks_path, "authorized_shared_hooks", top_path

    unproven_reasons: list[str] = []
    shared_reasons: list[str] = []

    common_dir: Path | None = None
    try:
        common_dir_raw = _git_checked(ws_root, "rev-parse", "--git-common-dir")
        if not common_dir_raw:
            unproven_reasons.append("empty --git-common-dir")
        else:
            common_dir = _abs_under(ws_root, common_dir_raw)
    except OSError as exc:
        unproven_reasons.append(f"--git-common-dir failed: {exc}")

    wt_roots: list[Path] = []
    try:
        wt_list_raw = _git_checked(ws_root, "worktree", "list", "--porcelain")
        wt_roots = [Path(line[9:]).resolve() for line in wt_list_raw.splitlines() if line.startswith("worktree ")]
        if not wt_roots or top_path not in wt_roots:
            unproven_reasons.append("worktree list did not affirmatively include target toplevel")
    except OSError as exc:
        unproven_reasons.append(f"worktree list failed: {exc}")

    shares_sibling_hooks = False
    for wt in wt_roots:
        if wt == top_path:
            continue
        try:
            other_raw = _git_checked(wt, "rev-parse", "--git-path", "hooks")
            if not other_raw:
                unproven_reasons.append(f"sibling worktree hook path empty for {wt}")
                break
            other_resolved = _abs_under(wt, other_raw)
        except OSError as exc:
            unproven_reasons.append(f"sibling worktree hook probe failed for {wt}: {exc}")
            break
        if other_resolved == hooks_path:
            shares_sibling_hooks = True
            break

    core_bare = False
    core_worktree: str | None = None
    configured_all: str | None = None
    configured_wt: str | None = None
    try:
        core_bare = (_git_config_get(ws_root, "core.bare") or "").lower() == "true"
        core_worktree = _git_config_get(ws_root, "core.worktree")
        configured_all = _git_config_get(ws_root, "core.hooksPath")
        configured_wt = _git_config_get(ws_root, "core.hooksPath", worktree=True)
    except OSError as exc:
        unproven_reasons.append(f"git config probe failed: {exc}")

    in_current_worktree = _is_path_within(hooks_path, top_path) or _is_path_within(hooks_path, git_dir)
    is_multi_worktree = (
        len(wt_roots) > 1
        or common_dir is None
        or git_dir != common_dir
        or not _is_path_within(git_dir, common_dir)
    )

    if core_bare:
        shared_reasons.append("core.bare=true")
    if core_worktree:
        shared_reasons.append(f"core.worktree={core_worktree}")
    if not in_current_worktree:
        shared_reasons.append(f"hooks_path {hooks_path} resolves outside current repo/worktree")
    if shares_sibling_hooks:
        shared_reasons.append("hooks_path is shared with a sibling worktree")

    if configured_wt and not unproven_reasons and not shared_reasons:
        return hooks_path, "worktree_isolated_hooks", top_path

    if is_multi_worktree:
        shared_reasons.append("multi-worktree repository without worktree-isolated core.hooksPath")

    if unproven_reasons or shared_reasons:
        reasons = "; ".join([*shared_reasons, *unproven_reasons])
        raise PermissionError(
            f"Refusing to mutate shared Git config or write unverified/shared hooks ({hooks_path}: {reasons}); "
            "configure worktree-local core.hooksPath manually, run verify-guard in CI (--mode staged --anchor-source staged), "
            "or pass allow_shared_hooks=True (--allow-shared-hooks)"
        )

    return hooks_path, ("repo_local_hooks_path" if configured_all else "single_worktree_git_hooks"), top_path


def install_git_hook(
    workspace: str | Path,
    *,
    anchor_rel: str = ".accord/cloud-anchor.json",
    guard_rel: str = "tools/accord_cloud_guard.py",
    force: bool = False,
    allow_shared_hooks: bool = False,
) -> dict[str, Any]:
    """在安全作用域安装 staged pre-commit 守卫；不改动 Git 配置、不覆盖已有钩子且缺解释器时失败关闭。"""
    ws_root = Path(workspace)
    safe_anchor = _normalize_rel_path(anchor_rel)
    safe_guard = _normalize_rel_path(guard_rel)

    hooks_dir, hook_scope, target_toplevel = _resolve_git_hooks_dir(
        ws_root,
        allow_shared_hooks=allow_shared_hooks,
    )
    hook_file = hooks_dir / "pre-commit"
    if hook_file.exists() or hook_file.is_symlink():
        existing = hook_file.read_text(encoding="utf-8", errors="replace")
        if HOOK_MARKER not in existing and not force:
            raise FileExistsError(f"Refusing to overwrite existing user pre-commit hook: {hook_file}")

    hooks_dir.mkdir(parents=True, exist_ok=True)
    target_top_escaped = (
        target_toplevel.as_posix()
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("$", "\\$")
        .replace("`", "\\`")
    )
    script_body = (
        "#!/usr/bin/env sh\n"
        f"{HOOK_MARKER}\n"
        "set -eu\n"
        "if command -v python3 >/dev/null 2>&1 && python3 --version >/dev/null 2>&1; then\n"
        "  PY_BIN=python3\n"
        "elif command -v python >/dev/null 2>&1 && python --version >/dev/null 2>&1; then\n"
        "  PY_BIN=python\n"
        "else\n"
        '  echo "YIYUAN Accord guard error: Python executable not found." >&2\n'
        "  exit 1\n"
        "fi\n"
        "rc=0\n"
        '"$PY_BIN" -c \'import os, pathlib, subprocess, sys\n'
        "target = pathlib.Path(sys.argv[1]).resolve()\n"
        'cwd = pathlib.Path(".").resolve()\n'
        "if os.path.samefile(target, cwd):\n"
        "    sys.exit(0)\n"
        "def common_dir(p):\n"
        "    try:\n"
        '        r = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=str(p), capture_output=True, text=True)\n'
        "    except OSError:\n"
        "        return None\n"
        "    if r.returncode != 0 or not r.stdout.strip():\n"
        "        return None\n"
        "    d = pathlib.Path(r.stdout.strip())\n"
        "    return (d if d.is_absolute() else (p / d)).resolve()\n"
        "tc = common_dir(target)\n"
        "cc = common_dir(cwd)\n"
        "if tc is not None and cc is not None and os.path.samefile(tc, cc):\n"
        "    sys.exit(10)\n"
        'sys.stderr.write(f"YIYUAN Accord guard error: current directory ({cwd}) is outside target repository ({target}) or repository identity could not be confirmed.\\n")\n'
        f'sys.exit(12)\' "{target_top_escaped}" || rc=$?\n'
        'if [ "$rc" -eq 10 ]; then\n'
        "  exit 0\n"
        "fi\n"
        'if [ "$rc" -ne 0 ]; then\n'
        '  exit "$rc"\n'
        "fi\n"
        f'exec "$PY_BIN" -B "{safe_guard}" verify-guard --workspace "." --anchor "{safe_anchor}" --mode staged --anchor-source staged\n'
    )
    with hook_file.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(script_body)
    if os.name != "nt":
        current_mode = hook_file.stat().st_mode
        hook_file.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return {
        "hookPath": str(hook_file),
        "scope": hook_scope,
        "targetWorkspace": str(target_toplevel),
        "crossWorktreeGuard": True,
        "status": "installed",
        "hookInstalled": True,
        "ciWired": False,
        "guardExecuted": False,
        "mode": "staged",
        "anchorSource": "staged",
        "enforcementBoundary": ENFORCEMENT_BOUNDARY,
    }


def build_blind_review_packet(
    workspace: str | Path,
    anchor_path: str | Path,
    *,
    diff_text: str,
) -> dict[str, Any]:
    """为单模型最坏条件生成剥离上下文的盲审输入包：只输出约定摘要并原文保留 diff。"""
    del workspace
    anchor = _load_and_validate_anchor(anchor_path)
    protected_summaries = [
        {"path": str(item["path"]), "sha256": str(item["sha256"])}
        for item in anchor["protectedTargets"]
    ]
    pauses = [str(item) for item in anchor["pauseMarkers"]]
    task_id = anchor["taskId"]
    goal = anchor["goal"]

    diff_fence_end = "" if diff_text.endswith("\n") else "\n"
    protected_label = (
        ", ".join(f"`{p['path']}` ({p['sha256'][:12]})" for p in protected_summaries)
        if protected_summaries
        else "(none)"
    )
    markdown = (
        "# Independent Context-Reset Blind Review Packet\n\n"
        f"- **Task ID:** `{task_id}`\n"
        f"- **Declared Goal:** {goal}\n"
        f"- **Pause Markers:** {', '.join(f'`{p}`' for p in pauses) if pauses else '(none)'}\n"
        f"- **Protected Digests:** {protected_label}\n"
        f"- **Enforcement Boundary:** `{ENFORCEMENT_BOUNDARY}`\n\n"
        "## Review Instructions (Structural Inversion & Zero Prior Context)\n"
        "1. Fresh-session intake and independent review judgment must come from the receiving reviewer (not self-certified).\n"
        "2. Derive actual behavior, side effects, and edge-case assumptions directly from the verbatim diff below.\n"
        "3. Separate findings into two tracks:\n"
        "   - **Proof Track (Verified Facts):** Claims directly backed by observed diff lines, commands, or hashes.\n"
        "   - **Foresight Track (High-Consequence Hypotheses):** Unverified failure risks with explicit trigger condition and impact.\n\n"
        "## Raw Diff\n"
        "```diff\n"
        f"{diff_text}{diff_fence_end}"
        "```\n"
    )
    return {
        "taskId": task_id,
        "goal": goal,
        "pauseMarkers": pauses,
        "protectedTargets": protected_summaries,
        "tracksRequired": ["proof_track_verified_facts", "foresight_track_high_consequence_hypotheses"],
        "contextStripped": True,
        "independentReviewRequired": True,
        "selfCertified": False,
        "rawDiff": diff_text,
        "packetMarkdown": markdown,
    }


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-anchor", help="Create a <4KB protected-file SHA-256 anchor")
    p_init.add_argument("--workspace", required=True, type=Path)
    p_init.add_argument("--task-id", required=True)
    p_init.add_argument("--goal", required=True)
    p_init.add_argument("--protect", action="append", default=[])
    p_init.add_argument("--pause", action="append", default=[])
    p_init.add_argument("--output", required=True, type=Path)

    p_eff = sub.add_parser("record-effect", help="Record an existing workspace artifact digest")
    p_eff.add_argument("--workspace", required=True, type=Path)
    p_eff.add_argument("--anchor", required=True, type=Path)
    p_eff.add_argument("--effect-id", required=True)
    p_eff.add_argument("--target", required=True)

    p_ver = sub.add_parser("verify-guard", help="Verify protected targets and recorded effects")
    p_ver.add_argument("--workspace", required=True, type=Path)
    p_ver.add_argument("--anchor", required=True, type=Path)
    p_ver.add_argument("--mode", choices=("working-tree", "working_tree", "staged"), default="working-tree")
    p_ver.add_argument("--anchor-source", choices=("auto", "staged", "working-tree", "working_tree"), default="auto")

    p_hook = sub.add_parser("install-git-hook", help="Install scope-bounded .git pre-commit guard")
    p_hook.add_argument("--workspace", required=True, type=Path)
    p_hook.add_argument("--anchor-rel", default=".accord/cloud-anchor.json")
    p_hook.add_argument("--guard-rel", default="tools/accord_cloud_guard.py")
    p_hook.add_argument("--force", action="store_true")
    p_hook.add_argument("--allow-shared-hooks", action="store_true")

    p_rev = sub.add_parser("blind-review-packet", help="Emit a single-model context-reset blind review packet")
    p_rev.add_argument("--workspace", required=True, type=Path)
    p_rev.add_argument("--anchor", required=True, type=Path)
    diff_grp = p_rev.add_mutually_exclusive_group(required=True)
    diff_grp.add_argument("--diff", type=Path)
    diff_grp.add_argument("--diff-text")

    args = parser.parse_args(argv)
    try:
        if args.command == "init-anchor":
            res = init_anchor(
                args.workspace,
                task_id=args.task_id,
                goal=args.goal,
                protected_paths=args.protect,
                pause_markers=args.pause,
                output_path=args.output,
            )
            print(json.dumps(res, ensure_ascii=False))
            return 0
        if args.command == "record-effect":
            res = record_effect(args.workspace, args.anchor, effect_id=args.effect_id, target_path=args.target)
            print(json.dumps(res, ensure_ascii=False))
            return 0
        if args.command == "verify-guard":
            res = verify_guard(args.workspace, args.anchor, mode=args.mode, anchor_source=args.anchor_source)
            print(json.dumps(res, ensure_ascii=False))
            return 0 if res["valid"] else 2
        if args.command == "install-git-hook":
            res = install_git_hook(
                args.workspace,
                anchor_rel=args.anchor_rel,
                guard_rel=args.guard_rel,
                force=args.force,
                allow_shared_hooks=args.allow_shared_hooks,
            )
            print(json.dumps(res, ensure_ascii=False))
            return 0
        if args.command == "blind-review-packet":
            diff_str = args.diff.read_text(encoding="utf-8") if args.diff else str(args.diff_text)
            res = build_blind_review_packet(args.workspace, args.anchor, diff_text=diff_str)
            print(json.dumps(res, ensure_ascii=False))
            return 0
    except (OSError, ValueError, FileExistsError, PermissionError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
