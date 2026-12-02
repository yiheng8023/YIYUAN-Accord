"""云端无 Hook / 无本地 MCP 宿主下的确定性磁盘守护与单模型盲审包生成工具。"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path, PureWindowsPath
import stat
import sys
from typing import Any, Mapping, Sequence


ANCHOR_SCHEMA = "yiyuan.accord.cloud_anchor.v1"
MAX_ANCHOR_BYTES = 4096
ENFORCEMENT_BOUNDARY = "git_and_ci_boundary_only_no_pre_tool_hook"
HOOK_MARKER = "# yiyuan-accord-cloud-guard"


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


def record_effect(
    workspace: str | Path,
    anchor_path: str | Path,
    *,
    effect_id: str,
    target_path: str,
) -> dict[str, Any]:
    """登记已在磁盘落盘的交付产物 SHA-256 摘要，防止跨回合/跨宿主盲目重写。"""
    ws_root = Path(workspace)
    a_path = Path(anchor_path)
    anchor = json.loads(a_path.read_text(encoding="utf-8"))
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


def _verify_entry_list(
    ws_root: Path,
    entries: Sequence[Any],
    *,
    path_key: str,
    drifted_state: str,
    missing_state: str,
) -> list[dict[str, Any]]:
    """复用磁盘哈希核验逻辑，统一检查受保护目标与已登记产物。"""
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


def verify_guard(workspace: str | Path, anchor_path: str | Path) -> dict[str, Any]:
    """在 Git pre-commit 或 CI 边界重新核对受保护目标与已登记产物的真实磁盘状态。"""
    ws_root = Path(workspace)
    anchor = json.loads(Path(anchor_path).read_text(encoding="utf-8"))
    protected_results = _verify_entry_list(
        ws_root,
        anchor.get("protectedTargets", ()),
        path_key="path",
        drifted_state="drifted_on_disk",
        missing_state="missing_on_disk",
    )
    effect_results = _verify_entry_list(
        ws_root,
        anchor.get("recordedEffects", ()),
        path_key="targetPath",
        drifted_state="effect_drifted_on_disk",
        missing_state="effect_missing_on_disk",
    )
    violations = [
        f"protected:{item['state']}:{item['path']}"
        for item in protected_results
        if item["state"] != "ok"
    ]
    return {
        "valid": len(violations) == 0,
        "enforcementBoundary": ENFORCEMENT_BOUNDARY,
        "taskId": str(anchor.get("taskId", "")),
        "protectedResults": protected_results,
        "effectResults": effect_results,
        "violations": violations,
    }


def install_git_hook(
    workspace: str | Path,
    *,
    anchor_rel: str = ".accord/cloud-anchor.json",
    guard_rel: str = "tools/accord_cloud_guard.py",
    force: bool = False,
) -> dict[str, Any]:
    """以非破坏方式安装标准 Git pre-commit 守卫，拒绝对用户既有 Hook 静默覆盖。"""
    ws_root = Path(workspace)
    git_dir = ws_root / ".git"
    if not git_dir.is_dir():
        raise FileNotFoundError(f"Git repository directory not found under workspace: {ws_root}")
    safe_anchor = _normalize_rel_path(anchor_rel)
    safe_guard = _normalize_rel_path(guard_rel)

    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    hook_file = hooks_dir / "pre-commit"
    if hook_file.exists() or hook_file.is_symlink():
        existing = hook_file.read_text(encoding="utf-8", errors="replace")
        if HOOK_MARKER not in existing and not force:
            raise FileExistsError(f"Refusing to overwrite existing user pre-commit hook: {hook_file}")

    script_body = (
        "#!/usr/bin/env sh\n"
        f"{HOOK_MARKER}\n"
        "set -eu\n"
        "if command -v python3 >/dev/null 2>&1; then\n"
        "  PY_BIN=python3\n"
        "else\n"
        "  PY_BIN=python\n"
        "fi\n"
        f'exec "$PY_BIN" -B "{safe_guard}" verify-guard --workspace "." --anchor "{safe_anchor}"\n'
    )
    with hook_file.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(script_body)
    if os.name != "nt":
        current_mode = hook_file.stat().st_mode
        hook_file.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return {
        "hookPath": str(hook_file),
        "status": "installed",
        "enforcementBoundary": ENFORCEMENT_BOUNDARY,
    }


def build_blind_review_packet(
    workspace: str | Path,
    anchor_path: str | Path,
    *,
    diff_text: str,
) -> dict[str, Any]:
    """为单模型最坏条件生成剥离上下文的盲审输入包，并强制区分实证轨与前瞻轨。"""
    del workspace
    anchor = json.loads(Path(anchor_path).read_text(encoding="utf-8"))
    protected_paths = [str(item.get("path", "")) for item in anchor.get("protectedTargets", ()) if isinstance(item, Mapping)]
    pauses = [str(item) for item in anchor.get("pauseMarkers", ())]
    task_id = str(anchor.get("taskId", ""))
    goal = str(anchor.get("goal", ""))

    markdown = (
        "# Independent Context-Reset Blind Review Packet\n\n"
        f"- **Task ID:** `{task_id}`\n"
        f"- **Declared Goal:** {goal}\n"
        f"- **Pause Markers:** {', '.join(f'`{p}`' for p in pauses) if pauses else '(none)'}\n"
        f"- **Protected Paths:** {', '.join(f'`{p}`' for p in protected_paths) if protected_paths else '(none)'}\n"
        f"- **Enforcement Boundary:** `{ENFORCEMENT_BOUNDARY}`\n\n"
        "## Review Instructions (Structural Inversion & Zero Prior Context)\n"
        "1. Derive the actual behavior, side effects, and edge-case assumptions directly from the diff below.\n"
        "2. Cross-check inferred behavior against the declared goal, pause markers, and protected paths.\n"
        "3. Separate all findings strictly into two tracks:\n"
        "   - **Proof Track (Verified Facts):** Claims directly backed by observed diff lines, commands, or hashes.\n"
        "   - **Foresight Track (High-Consequence Hypotheses):** Unverified failure risks with explicit trigger condition and impact.\n\n"
        "## Raw Diff\n"
        "```diff\n"
        f"{diff_text.rstrip()}\n"
        "```\n"
    )
    return {
        "taskId": task_id,
        "goal": goal,
        "pauseMarkers": pauses,
        "protectedTargets": anchor.get("protectedTargets", []),
        "tracksRequired": ["proof_track_verified_facts", "foresight_track_high_consequence_hypotheses"],
        "contextStripped": True,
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

    p_ver = sub.add_parser("verify-guard", help="Verify protected targets against disk SHA-256")
    p_ver.add_argument("--workspace", required=True, type=Path)
    p_ver.add_argument("--anchor", required=True, type=Path)

    p_hook = sub.add_parser("install-git-hook", help="Install non-destructive .git/hooks/pre-commit")
    p_hook.add_argument("--workspace", required=True, type=Path)
    p_hook.add_argument("--anchor-rel", default=".accord/cloud-anchor.json")
    p_hook.add_argument("--guard-rel", default="tools/accord_cloud_guard.py")
    p_hook.add_argument("--force", action="store_true")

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
            res = verify_guard(args.workspace, args.anchor)
            print(json.dumps(res, ensure_ascii=False))
            return 0 if res["valid"] else 2
        if args.command == "install-git-hook":
            res = install_git_hook(args.workspace, anchor_rel=args.anchor_rel, guard_rel=args.guard_rel, force=args.force)
            print(json.dumps(res, ensure_ascii=False))
            return 0
        if args.command == "blind-review-packet":
            diff_str = args.diff.read_text(encoding="utf-8") if args.diff else str(args.diff_text)
            res = build_blind_review_packet(args.workspace, args.anchor, diff_text=diff_str)
            print(json.dumps(res, ensure_ascii=False))
            return 0
    except (OSError, ValueError, FileExistsError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
