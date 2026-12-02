"""构建面向云端无 Hook / 无本地 MCP 宿主的 Accord 开放标准便携包并支持非破坏工作区装配。"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from typing import Any, Sequence


if __package__:
    from .accord_skill_sources import ENTRY, ENTRY_SOURCE, FOUNDATION_SOURCE, compose_entry, write_new_package_directory
else:
    from accord_skill_sources import ENTRY, ENTRY_SOURCE, FOUNDATION_SOURCE, compose_entry, write_new_package_directory


ROOT = Path(__file__).resolve().parents[1]
METADATA_SOURCE = "product/plugin-metadata.json"
ZH_FOUNDATION_SOURCE = "product/skill-sources/meta-guidance.zh-CN.md"
LIFECYCLE_SOURCE = "product/skill-sources/manage-plugin-lifecycle.md"
GUARD_SOURCE = "scripts/accord_cloud_guard.py"
MAX_AGENTS_MD_BYTES = 8500
ENFORCEMENT_BOUNDARY = "git_and_ci_boundary_only_no_pre_tool_hook"
OTHER_SKILLS = ("coordinate-capabilities", "maintain-task-continuity", "verify-and-close-outcome")

CLOUD_ENTRY = """Follow the full meta-guidance embedded in `AGENTS.md` alongside this portable bundle.
Use [references/meta-guidance.md](references/meta-guidance.md) and
[references/meta-guidance.zh-CN.md](references/meta-guidance.zh-CN.md) when referencing the foundation text.

Understand the request in the user's language, prefer native host tools, inspect relevant files on
demand under `.agents/skills/`, preserve user-owned instructions (`AGENTS.md`, `CLAUDE.md`) and
personal permissions, and keep `Proof Track` verified facts strictly separated from `Foresight Track` hypotheses."""

CLOUD_LIFECYCLE_REPLACEMENT = b"host-specific plugin Hook or MCP loaders"

CLAUDE_POINTER_MD = (
    "@AGENTS.md\n\n"
    "On-demand workflow Skills are located under `.agents/skills/`.\n"
    "Deterministic protected-file checks run at Git `pre-commit` / CI via `tools/accord_cloud_guard.py`.\n"
)

SETUP_SCRIPT_SH = """#!/usr/bin/env sh
# Setup helper for cloud coding environments (Codex Cloud, Claude Code on the Web, Copilot coding agent)
set -eu
if command -v python3 >/dev/null 2>&1; then
  PY_BIN=python3
else
  PY_BIN=python
fi
echo "YIYUAN Accord cloud bundle ready. Open standard files: AGENTS.md (or AGENTS.accord.md), .agents/skills/, tools/accord_cloud_guard.py"
if [ -f ".accord/cloud-anchor.json" ] && [ -f "tools/accord_cloud_guard.py" ]; then
  "$PY_BIN" -B tools/accord_cloud_guard.py verify-guard --workspace "." --anchor ".accord/cloud-anchor.json"
fi
"""


def _compose_agents_md(meta_guidance_en: str) -> bytes:
    """将定稿英文元指导直接内联进 AGENTS.md，并附带渐进式 Skill 路由与云端真实降级声明。"""
    header = "# YIYUAN Accord — Cloud-Portable Entry Guidance\n\n"
    footer = (
        "\n\n## Cloud Progressive Routing & Degradation Boundary\n\n"
        "- **On-demand Skills (`.agents/skills/`):** Read the relevant `SKILL.md` only when the task needs it:\n"
        "  - Task coordination & entry duties: `.agents/skills/deliver-demand-driven-outcome/SKILL.md`\n"
        "  - Capability discovery & delegation boundaries: `.agents/skills/coordinate-capabilities/SKILL.md`\n"
        "  - Interruption recovery & sole-writer reconciliation: `.agents/skills/maintain-task-continuity/SKILL.md`\n"
        "  - Plugin/extension setup & rollback hygiene: `.agents/skills/manage-plugin-lifecycle/SKILL.md`\n"
        "  - Verification & completion closure: `.agents/skills/verify-and-close-outcome/SKILL.md`\n"
        "- **Zero-Hook / Zero-MCP Cloud Boundary:** In cloud sandboxes without command hooks or local stdio MCP, "
        "`AGENTS.md` handles turn-0 guidance delivery while `tools/accord_cloud_guard.py` (`pre-commit` / CI) "
        "enforces protected-file `SHA-256` checks before commit/merge; no mid-turn `PreToolUse` interception is active.\n"
        "- **Dual-Track Honesty & Single-Model Blind Review:** Keep verified `Proof Track` facts separate from "
        "unverified `Foresight Track` hypotheses, and use `tools/accord_cloud_guard.py blind-review-packet` for "
        "context-stripped diff verification.\n"
    )
    rendered = (header + meta_guidance_en.strip() + footer).encode("utf-8")
    if len(rendered) >= MAX_AGENTS_MD_BYTES:
        raise ValueError(f"Generated AGENTS.md exceeds {MAX_AGENTS_MD_BYTES}-byte limit: {len(rendered)} bytes")
    return rendered


def build_cloud_bundle_files(*, include_claude_md: bool = False) -> dict[str, bytes]:
    """从共享单源构建自包含、无本地 Hooks/MCP 依赖的云端便携包成员映射。"""
    source_paths = [
        METADATA_SOURCE,
        FOUNDATION_SOURCE,
        ZH_FOUNDATION_SOURCE,
        ENTRY_SOURCE,
        LIFECYCLE_SOURCE,
        GUARD_SOURCE,
        "LICENSE",
        "NOTICE",
        *(f"product/skill-sources/{name}.md" for name in OTHER_SKILLS),
    ]
    sources = {rel: (ROOT / rel).read_bytes() for rel in source_paths}
    meta_en_bytes = sources[FOUNDATION_SOURCE].replace(b"\r\n", b"\n")
    meta_zh_bytes = sources[ZH_FOUNDATION_SOURCE].replace(b"\r\n", b"\n")
    entry_skill_bytes, _sections = compose_entry(sources[ENTRY_SOURCE], host_intro=CLOUD_ENTRY)

    lifecycle_raw = sources[LIFECYCLE_SOURCE].replace(b"\r\n", b"\n")
    placeholder = b"{{setup_mechanism}}"
    if lifecycle_raw.count(placeholder) != 1:
        raise ValueError("Expected one {{setup_mechanism}} marker in manage-plugin-lifecycle.md")
    lifecycle_bytes = lifecycle_raw.replace(placeholder, CLOUD_LIFECYCLE_REPLACEMENT)

    agents_md_bytes = _compose_agents_md(meta_en_bytes.decode("utf-8"))
    files: dict[str, bytes] = {
        "LICENSE": sources["LICENSE"],
        "NOTICE": sources["NOTICE"],
        "AGENTS.md": agents_md_bytes,
        f".agents/skills/{ENTRY}/SKILL.md": entry_skill_bytes,
        f".agents/skills/{ENTRY}/references/meta-guidance.md": meta_en_bytes,
        f".agents/skills/{ENTRY}/references/meta-guidance.zh-CN.md": meta_zh_bytes,
        ".agents/skills/manage-plugin-lifecycle/SKILL.md": lifecycle_bytes,
        "tools/accord_cloud_guard.py": sources[GUARD_SOURCE].replace(b"\r\n", b"\n"),
        "tools/setup-accord-cloud.sh": SETUP_SCRIPT_SH.encode("utf-8"),
    }
    for name in OTHER_SKILLS:
        files[f".agents/skills/{name}/SKILL.md"] = sources[f"product/skill-sources/{name}.md"].replace(b"\r\n", b"\n")
    if include_claude_md:
        files["CLAUDE.md"] = CLAUDE_POINTER_MD.encode("utf-8")

    metadata = json.loads(sources[METADATA_SOURCE])
    manifest = {
        "schema": "yiyuan.accord.cloud_portable_bundle.v1",
        "accordVersion": metadata.get("version", ""),
        "enforcementBoundary": ENFORCEMENT_BOUNDARY,
        "metaGuidanceSha256": sha256(meta_en_bytes).hexdigest(),
        "agentsMdBytes": len(agents_md_bytes),
        "cloudSubstitutionMap": {
            "turn0Guidance": "AGENTS.md (or AGENTS.accord.md when user AGENTS.md exists)",
            "onDemandWorkflows": ".agents/skills/*/SKILL.md",
            "deterministicGuard": "tools/accord_cloud_guard.py via .git/hooks/pre-commit & CI",
            "environmentBootstrap": "tools/setup-accord-cloud.sh",
            "singleModelBlindReview": "tools/accord_cloud_guard.py blind-review-packet",
        },
        "files": {path: sha256(data).hexdigest() for path, data in sorted(files.items())},
    }
    files["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return files


def build(output_dir: str | Path, *, include_claude_md: bool = False) -> dict[str, Any]:
    """原子发布全新的云端便携包目录，拒绝覆盖已存在目标。"""
    out = Path(output_dir)
    files = build_cloud_bundle_files(include_claude_md=include_claude_md)
    write_new_package_directory(out, files)
    manifest = json.loads(files["manifest.json"].decode("utf-8"))
    return {"outputDir": str(out), "fileCount": len(files), "manifest": manifest}


def apply_to_workspace(bundle_dir: str | Path, workspace_dir: str | Path) -> dict[str, Any]:
    """将云端便携包安全装配进目标工作区，存在用户既有 AGENTS.md 时保留原文件并使用 AGENTS.accord.md。"""
    bundle = Path(bundle_dir)
    ws = Path(workspace_dir)
    ws.mkdir(parents=True, exist_ok=True)

    user_agents = ws / "AGENTS.md"
    if user_agents.exists() or user_agents.is_symlink():
        entry_file = "AGENTS.accord.md"
        status = "preserved_existing_user_agents_md"
    else:
        entry_file = "AGENTS.md"
        status = "installed_agents_md"

    (ws / entry_file).write_bytes((bundle / "AGENTS.md").read_bytes())

    copied_paths: list[str] = [entry_file]
    for subtree in (".agents/skills", "tools"):
        src_root = bundle / subtree
        if not src_root.is_dir():
            continue
        for item in sorted(src_root.rglob("*")):
            if not item.is_file():
                continue
            rel = item.relative_to(bundle)
            dest = ws / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(item, dest)
            copied_paths.append(rel.as_posix())

    claude_src = bundle / "CLAUDE.md"
    if claude_src.is_file():
        claude_dest = ws / "CLAUDE.md"
        if not claude_dest.exists() and not claude_dest.is_symlink():
            shutil.copyfile(claude_src, claude_dest)
            copied_paths.append("CLAUDE.md")

    return {"status": status, "entryFile": entry_file, "installedFiles": copied_paths}


def main(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_build = sub.add_parser("build", help="Build an atomic cloud-portable Accord bundle directory")
    p_build.add_argument("--output", required=True, type=Path)
    p_build.add_argument("--include-claude-md", action="store_true")

    p_apply = sub.add_parser("apply", help="Apply a built cloud bundle non-destructively to a workspace")
    p_apply.add_argument("--bundle", required=True, type=Path)
    p_apply.add_argument("--workspace", required=True, type=Path)

    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            res = build(args.output, include_claude_md=args.include_claude_md)
            print(json.dumps(res, ensure_ascii=False))
            return 0
        if args.command == "apply":
            res = apply_to_workspace(args.bundle, args.workspace)
            print(json.dumps(res, ensure_ascii=False))
            return 0
    except (OSError, ValueError, FileExistsError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
