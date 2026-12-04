"""构建面向云端无 Hook / 无本地 MCP 宿主的 Accord 开放标准便携包并支持非破坏工作区装配。"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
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
INSTALL_LEDGER_REL = ".accord/cloud-bundle-installed.json"
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

CLOUD_ENTRY = """Follow the full meta-guidance embedded in `AGENTS.md` alongside this portable bundle.
Use [references/meta-guidance.md](references/meta-guidance.md) and
[references/meta-guidance.zh-CN.md](references/meta-guidance.zh-CN.md) when referencing the foundation text.

Understand the request in the user's language, prefer native host tools, inspect relevant files on
demand under `.agents/skills/` (or `.claude/skills/` when Claude projection is included), preserve
user-owned instructions (`AGENTS.md`, `CLAUDE.md`) and personal permissions, and keep `Proof Track`
verified facts strictly separated from `Foresight Track` hypotheses."""

CLOUD_LIFECYCLE_REPLACEMENT = b"host-specific plugin Hook or MCP loaders"

NATIVE_CAPABILITIES_MD = """# Cloud-Portable Host Capabilities

Use the host's native file, shell, search, and repository-level instruction/Skill discovery
(`AGENTS.md`, `.agents/skills/`, `.claude/skills/` when present, `.github/hooks/` when supported).
Keep `tools/accord_cloud_guard.py` limited to deterministic artifact and Git index boundary checks.

Respect `disable-model-invocation: true`, user-owned `AGENTS.md` / `CLAUDE.md`, and personal
permissions; report unsupported host hooks or missing MCP capabilities explicitly as boundaries.
"""

CLAUDE_POINTER_BODY = (
    "On-demand workflow Skills are installed under `.claude/skills/` and `.agents/skills/`.\n"
    "Deterministic protected-file checks via `tools/accord_cloud_guard.py` execute only when a Git "
    "`pre-commit` hook (`--mode staged`) is installed, CI is wired, or `verify-guard` is run explicitly against an anchor.\n"
)

SETUP_SCRIPT_SH = """#!/usr/bin/env sh
# Setup helper for cloud coding environments (Codex Cloud, Claude Code on the Web, Copilot coding agent)
set -eu
if command -v python3 >/dev/null 2>&1 && python3 --version >/dev/null 2>&1; then
  PY_BIN=python3
else
  PY_BIN=python
fi
echo "YIYUAN Accord cloud bundle files installed: AGENTS.md (or AGENTS.accord.md), .agents/skills/, tools/accord_cloud_guard.py (hooks and CI remain separate until installed/wired)."
if [ -f ".accord/cloud-anchor.json" ] && [ -f "tools/accord_cloud_guard.py" ]; then
  echo "Anchor found (.accord/cloud-anchor.json); executing working-tree guard check..."
  "$PY_BIN" -B tools/accord_cloud_guard.py verify-guard --workspace "." --anchor ".accord/cloud-anchor.json" --mode working-tree
else
  echo "No .accord/cloud-anchor.json found; skipping working-tree guard execution (setup checks the working tree only when the anchor exists)."
fi
"""


def _render_claude_pointer(entry_file: str) -> bytes:
    return f"@{entry_file}\n\n{CLAUDE_POINTER_BODY}".encode("utf-8")


def _compose_agents_md(meta_guidance_en: str) -> bytes:
    """将定稿英文元指导与中文原件索引内联进 AGENTS.md，并附带渐进式路由与云端降级边界。"""
    header = (
        "# YIYUAN Accord — Cloud-Portable Entry Guidance\n\n"
        "> Chinese meta-guidance source: `.agents/skills/deliver-demand-driven-outcome/references/meta-guidance.zh-CN.md` "
        "(attribution: `.accord/LICENSE`, `.accord/NOTICE`).\n\n"
    )
    footer = (
        "\n\n## Cloud Progressive Routing & Degradation Boundary\n\n"
        "- **On-demand Skills (`.agents/skills/`, and `.claude/skills/` when installed):** Read the relevant `SKILL.md` only when needed:\n"
        "  - Task coordination & entry duties: `.agents/skills/deliver-demand-driven-outcome/SKILL.md`\n"
        "  - Capability discovery & delegation boundaries: `.agents/skills/coordinate-capabilities/SKILL.md`\n"
        "  - Interruption recovery & sole-writer reconciliation: `.agents/skills/maintain-task-continuity/SKILL.md`\n"
        "  - Plugin/extension setup & rollback hygiene: `.agents/skills/manage-plugin-lifecycle/SKILL.md`\n"
        "  - Verification & completion closure: `.agents/skills/verify-and-close-outcome/SKILL.md`\n"
        "- **Zero-Hook / Zero-MCP Cloud Boundary:** In cloud sandboxes without command hooks or local stdio MCP, "
        "`AGENTS.md` delivers turn-0 guidance only. Installing bundle files does not install a Git hook, wire CI, "
        "or execute checks: `tools/accord_cloud_guard.py` enforces protected-file `SHA-256` checks only when a "
        "`pre-commit` hook is installed (`install-git-hook`, `--mode staged`), CI is wired (`verify-guard`), or "
        "`tools/setup-accord-cloud.sh` runs with an existing `.accord/cloud-anchor.json` (`--mode working-tree`); "
        "no mid-turn `PreToolUse` interception is active.\n"
        "- **Dual-Track Honesty & Single-Model Blind Review:** Keep verified `Proof Track` facts separate from "
        "unverified `Foresight Track` hypotheses, and use `tools/accord_cloud_guard.py blind-review-packet` for "
        "context-stripped diff verification.\n"
    )
    rendered = (header + meta_guidance_en.strip() + footer).encode("utf-8")
    if len(rendered) >= MAX_AGENTS_MD_BYTES:
        raise ValueError(f"Generated AGENTS.md exceeds {MAX_AGENTS_MD_BYTES}-byte limit: {len(rendered)} bytes")
    return rendered


def _add_skill_tree(
    files: dict[str, bytes],
    prefix: str,
    *,
    entry_skill_bytes: bytes,
    lifecycle_bytes: bytes,
    meta_en_bytes: bytes,
    meta_zh_bytes: bytes,
    other_skill_map: dict[str, bytes],
) -> None:
    """将完整五项 Skill 及所需参考资料写入指定开放标准目录前缀（.agents/skills 或 .claude/skills）。"""
    files[f"{prefix}/{ENTRY}/SKILL.md"] = entry_skill_bytes
    files[f"{prefix}/{ENTRY}/references/meta-guidance.md"] = meta_en_bytes
    files[f"{prefix}/{ENTRY}/references/meta-guidance.zh-CN.md"] = meta_zh_bytes
    files[f"{prefix}/coordinate-capabilities/references/native-capabilities.md"] = NATIVE_CAPABILITIES_MD.encode("utf-8")
    files[f"{prefix}/manage-plugin-lifecycle/SKILL.md"] = lifecycle_bytes
    for name, body in other_skill_map.items():
        files[f"{prefix}/{name}/SKILL.md"] = body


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
    other_skill_map = {name: sources[f"product/skill-sources/{name}.md"].replace(b"\r\n", b"\n") for name in OTHER_SKILLS}

    agents_md_bytes = _compose_agents_md(meta_en_bytes.decode("utf-8"))
    files: dict[str, bytes] = {
        "LICENSE": sources["LICENSE"],
        "NOTICE": sources["NOTICE"],
        ".accord/LICENSE": sources["LICENSE"],
        ".accord/NOTICE": sources["NOTICE"],
        "AGENTS.md": agents_md_bytes,
        "tools/accord_cloud_guard.py": sources[GUARD_SOURCE].replace(b"\r\n", b"\n"),
        "tools/setup-accord-cloud.sh": SETUP_SCRIPT_SH.encode("utf-8"),
    }
    _add_skill_tree(
        files,
        ".agents/skills",
        entry_skill_bytes=entry_skill_bytes,
        lifecycle_bytes=lifecycle_bytes,
        meta_en_bytes=meta_en_bytes,
        meta_zh_bytes=meta_zh_bytes,
        other_skill_map=other_skill_map,
    )
    if include_claude_md:
        files["CLAUDE.md"] = _render_claude_pointer("AGENTS.md")
        _add_skill_tree(
            files,
            ".claude/skills",
            entry_skill_bytes=entry_skill_bytes,
            lifecycle_bytes=lifecycle_bytes,
            meta_en_bytes=meta_en_bytes,
            meta_zh_bytes=meta_zh_bytes,
            other_skill_map=other_skill_map,
        )

    metadata = json.loads(sources[METADATA_SOURCE])
    manifest = {
        "schema": "yiyuan.accord.cloud_portable_bundle.v1",
        "accordVersion": metadata.get("version", ""),
        "enforcementBoundary": ENFORCEMENT_BOUNDARY,
        "metaGuidanceSha256": sha256(meta_en_bytes).hexdigest(),
        "agentsMdBytes": len(agents_md_bytes),
        "cloudSubstitutionMap": {
            "turn0Guidance": "AGENTS.md (or AGENTS.accord.md when user AGENTS.md exists)",
            "onDemandWorkflows": ".agents/skills/*/SKILL.md (plus .claude/skills/*/SKILL.md when CLAUDE files installed)",
            "deterministicGuard": "tools/accord_cloud_guard.py (executes only when git hook installed, CI wired, or invoked explicitly)",
            "environmentBootstrap": "tools/setup-accord-cloud.sh (runs verify-guard --mode working-tree only when .accord/cloud-anchor.json exists)",
            "singleModelBlindReview": "tools/accord_cloud_guard.py blind-review-packet",
        },
        "files": {path: sha256(data).hexdigest() for path, data in sorted(files.items())},
    }
    files["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return files


def _verify_bundle_manifest(bundle: Path) -> tuple[dict[str, Any], bytes, dict[str, bytes]]:
    """装配前先行校验便携包 manifest 与全部成员 SHA-256 摘要。"""
    manifest_path = bundle / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing manifest.json in bundle: {bundle}")
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    if manifest.get("schema") != "yiyuan.accord.cloud_portable_bundle.v1":
        raise ValueError(f"Unsupported cloud bundle manifest schema: {manifest.get('schema')!r}")
    file_hashes = manifest.get("files")
    if not isinstance(file_hashes, dict) or "AGENTS.md" not in file_hashes:
        raise ValueError("Invalid manifest files map in bundle")

    loaded: dict[str, bytes] = {}
    for rel, expected_sha in file_hashes.items():
        rel_path = Path(rel)
        if not rel_path.parts or rel_path.anchor or ".." in rel_path.parts:
            raise ValueError(f"Unsafe manifest path: {rel!r}")
        member = bundle / rel_path
        if not member.is_file():
            raise FileNotFoundError(f"Missing bundle member listed in manifest: {rel}")
        data = member.read_bytes()
        actual_sha = sha256(data).hexdigest()
        if actual_sha != expected_sha:
            raise ValueError(f"Bundle integrity mismatch at {rel}: expected {expected_sha}, got {actual_sha}")
        loaded[rel] = data
    return manifest, manifest_bytes, loaded


def _validate_ledger_rel(rel: Any, label: str) -> None:
    if not isinstance(rel, str) or not rel.strip() or rel.startswith("/") or ":" in rel:
        raise ValueError(f"Unsafe {label} key in install ledger: {rel!r}")
    parts = PurePosixPath(rel.replace("\\", "/")).parts
    if not parts or ".." in parts:
        raise ValueError(f"Invalid relative {label} path in install ledger: {rel!r}")


def _load_install_ledger(ws: Path) -> dict[str, Any]:
    """读取并严格校验既有 Accord 安装账本的 schema、所有权与来源字段；缺少来源的旧 v1 账本降级为只读保护。"""
    ledger_path = ws / INSTALL_LEDGER_REL
    if not (ledger_path.exists() or ledger_path.is_symlink()):
        return {}
    if ledger_path.is_symlink() or not ledger_path.is_file():
        raise FileExistsError(f"Refusing to use non-regular existing install ledger: {INSTALL_LEDGER_REL}")
    try:
        raw = json.loads(ledger_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid JSON in existing Accord install ledger {INSTALL_LEDGER_REL}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"Existing Accord install ledger must be a JSON object: {INSTALL_LEDGER_REL}")
    if raw.get("schema") != "yiyuan.accord.cloud_install_ledger.v1":
        raise ValueError(f"Untrusted or unsupported install ledger schema: {raw.get('schema')!r}")
    if raw.get("entryFile") not in ("AGENTS.md", "AGENTS.accord.md"):
        raise ValueError(f"Invalid entryFile in install ledger: {raw.get('entryFile')!r}")
    owned = raw.get("ownedFiles")
    if not isinstance(owned, dict):
        raise ValueError("Install ledger missing ownedFiles object")
    for rel, digest in owned.items():
        _validate_ledger_rel(rel, "ownedFiles")
        if not isinstance(digest, str) or not _SHA256_RE.fullmatch(digest):
            raise ValueError(f"Invalid SHA-256 digest in install ledger for {rel!r}")
    prov_raw = raw.get("ownershipProvenance")
    if prov_raw is None:
        raw["ownershipProvenance"] = {rel: "legacy_unverified" for rel in owned}
    elif not isinstance(prov_raw, dict):
        raise ValueError("Invalid ownershipProvenance object in install ledger")
    else:
        for rel, prov in prov_raw.items():
            _validate_ledger_rel(rel, "ownershipProvenance")
            if prov not in ("accord_written", "legacy_unverified"):
                raise ValueError(f"Invalid provenance value in install ledger for {rel!r}: {prov!r}")
    pending_raw = raw.get("pendingWrites")
    if pending_raw is None:
        raw["pendingWrites"] = {}
    elif not isinstance(pending_raw, dict):
        raise ValueError("Invalid pendingWrites object in install ledger")
    else:
        for rel, digest in pending_raw.items():
            _validate_ledger_rel(rel, "pendingWrites")
            if not isinstance(digest, str) or not _SHA256_RE.fullmatch(digest):
                raise ValueError(f"Invalid SHA-256 digest in pendingWrites for {rel!r}")
    return raw


def _write_install_ledger(
    ws: Path,
    *,
    accord_version: str,
    entry_file: str,
    manifest_sha: str,
    owned_files: dict[str, str],
    ownership_provenance: dict[str, str],
    pending_writes: dict[str, str] | None = None,
) -> None:
    payload = {
        "schema": "yiyuan.accord.cloud_install_ledger.v1",
        "accordVersion": accord_version,
        "entryFile": entry_file,
        "manifestSha256": manifest_sha,
        "ownedFiles": dict(sorted(owned_files.items())),
        "ownershipProvenance": dict(sorted(ownership_provenance.items())),
        "pendingWrites": dict(sorted((pending_writes or {}).items())),
    }
    ledger_path = ws / INSTALL_LEDGER_REL
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = ledger_path.with_name(f".{ledger_path.name}.{os.getpid()}.tmp")
    tmp_path.write_bytes((json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    os.replace(tmp_path, ledger_path)


def build(output_dir: str | Path, *, include_claude_md: bool = False) -> dict[str, Any]:
    """原子发布全新的云端便携包目录，拒绝覆盖已存在目标。"""
    out = Path(output_dir)
    files = build_cloud_bundle_files(include_claude_md=include_claude_md)
    write_new_package_directory(out, files)
    manifest = json.loads(files["manifest.json"].decode("utf-8"))
    return {"outputDir": str(out), "fileCount": len(files), "manifest": manifest}


def apply_to_workspace(bundle_dir: str | Path, workspace_dir: str | Path) -> dict[str, Any]:
    """前置核验清单、所有权与冲突后再写入；保留既有团队规则且重复执行幂等收敛至同一入口。"""
    bundle = Path(bundle_dir)
    ws = Path(workspace_dir)
    manifest, manifest_bytes, bundle_members = _verify_bundle_manifest(bundle)
    ws.mkdir(parents=True, exist_ok=True)

    ledger = _load_install_ledger(ws)
    owned_files_raw = ledger.get("ownedFiles", {})
    owned_files: dict[str, str] = {
        str(k): str(v) for k, v in owned_files_raw.items()
    } if isinstance(owned_files_raw, dict) else {}
    provenance_raw = ledger.get("ownershipProvenance", {})
    ownership_provenance: dict[str, str] = {
        str(k): str(v) for k, v in provenance_raw.items()
    } if isinstance(provenance_raw, dict) else {}
    pending_raw = ledger.get("pendingWrites", {})
    pending_writes: dict[str, str] = {
        str(k): str(v) for k, v in pending_raw.items()
    } if isinstance(pending_raw, dict) else {}
    had_pending_writes = bool(pending_writes)
    adopted_pending_files: list[str] = []
    # 若上次在落盘后、提交账本前中断且磁盘字节匹配待写摘要，则承接为 accord_written；字节不符则保留既有文件
    for rel, pending_sha in list(pending_writes.items()):
        _validate_ledger_rel(rel, "pendingWrites")
        dest = ws / rel
        if dest.is_file() and not dest.is_symlink():
            if sha256(dest.read_bytes()).hexdigest() == pending_sha:
                owned_files[rel] = pending_sha
                ownership_provenance[rel] = "accord_written"
                adopted_pending_files.append(rel)
        pending_writes.pop(rel, None)
    legacy_unverified = [k for k, v in ownership_provenance.items() if v == "legacy_unverified"]

    def _is_verified_owned(rel: str, disk: bytes) -> bool:
        return (
            rel in owned_files
            and ownership_provenance.get(rel) == "accord_written"
            and sha256(disk).hexdigest() == owned_files.get(rel)
        )

    agents_bytes = bundle_members["AGENTS.md"]
    prev_entry = ledger.get("entryFile")
    user_agents = ws / "AGENTS.md"

    if (
        prev_entry in ("AGENTS.md", "AGENTS.accord.md")
        and (ws / prev_entry).is_file()
        and ownership_provenance.get(str(prev_entry)) == "accord_written"
        and (
            (ws / prev_entry).read_bytes() == agents_bytes
            or _is_verified_owned(str(prev_entry), (ws / prev_entry).read_bytes())
        )
    ):
        entry_file = str(prev_entry)
        base_status = "already_up_to_date" if (ws / entry_file).read_bytes() == agents_bytes else "updated_existing_accord_entry"
    elif not user_agents.exists() and not user_agents.is_symlink():
        entry_file = "AGENTS.md"
        base_status = "installed_agents_md"
    elif user_agents.is_file() and user_agents.read_bytes() == agents_bytes:
        entry_file = "AGENTS.md"
        base_status = "already_up_to_date"
    else:
        entry_file = "AGENTS.accord.md"
        base_status = "preserved_existing_user_agents_md"

    planned: dict[str, bytes] = {entry_file: agents_bytes}
    for rel, data in bundle_members.items():
        if rel.startswith((".agents/skills/", ".claude/skills/", "tools/", ".accord/")):
            planned[rel] = data

    claude_wiring: dict[str, Any] = {"status": "not_requested"}
    if "CLAUDE.md" in bundle_members:
        claude_bytes = _render_claude_pointer(entry_file)
        claude_dest = ws / "CLAUDE.md"
        if claude_dest.is_symlink() or claude_dest.exists():
            if claude_dest.is_file() and not claude_dest.is_symlink():
                claude_disk = claude_dest.read_bytes()
                if ownership_provenance.get("CLAUDE.md") == "accord_written" and (
                    claude_disk == claude_bytes or _is_verified_owned("CLAUDE.md", claude_disk)
                ):
                    planned["CLAUDE.md"] = claude_bytes
                    claude_wiring = {"status": "wired", "target": f"@{entry_file}"}
                elif claude_disk == claude_bytes:
                    planned["CLAUDE.md"] = claude_bytes
                    claude_wiring = {"status": "reused_existing_claude_md", "target": f"@{entry_file}"}
                else:
                    claude_wiring = {"status": "preserved_existing_claude_md", "recommendedInclude": f"@{entry_file}"}
            else:
                claude_wiring = {"status": "preserved_existing_claude_md", "recommendedInclude": f"@{entry_file}"}
        else:
            planned["CLAUDE.md"] = claude_bytes
            claude_wiring = {"status": "wired", "target": f"@{entry_file}"}

    # 写入前对计划目标做归属与冲突检查；缺来源旧 v1 账本条目仅在内容一致时复用，不同内容保留团队原件并报错
    conflicts: list[str] = []
    legacy_conflicts: list[str] = []
    created_files: list[str] = []
    updated_files: list[str] = []
    reused_existing_files: list[str] = []
    unchanged_owned_files: list[str] = []
    for rel, expected_bytes in sorted(planned.items()):
        dest = ws / rel
        if not (dest.exists() or dest.is_symlink()):
            created_files.append(rel)
            continue
        if not dest.is_file() or dest.is_symlink():
            conflicts.append(rel)
            continue
        disk_bytes = dest.read_bytes()
        prov = ownership_provenance.get(rel)
        if rel in owned_files and prov == "accord_written":
            if sha256(disk_bytes).hexdigest() == owned_files[rel]:
                if disk_bytes == expected_bytes:
                    unchanged_owned_files.append(rel)
                else:
                    updated_files.append(rel)
            elif disk_bytes == expected_bytes:
                unchanged_owned_files.append(rel)
            else:
                conflicts.append(rel)
        elif disk_bytes == expected_bytes:
            reused_existing_files.append(rel)
        else:
            conflicts.append(rel)
            if prov == "legacy_unverified":
                legacy_conflicts.append(rel)

    if conflicts:
        msg = "Refusing to overwrite existing non-Accord workspace files: " + ", ".join(conflicts)
        if legacy_conflicts:
            msg += f" (legacy v1 ledger lacks ownershipProvenance; preserving potential team files: {', '.join(legacy_conflicts)})"
        raise FileExistsError(msg)

    accord_version = str(manifest.get("accordVersion", ""))
    manifest_sha = sha256(manifest_bytes).hexdigest()
    next_owned = dict(owned_files)
    next_prov = dict(ownership_provenance)
    next_pending: dict[str, str] = {}
    written_files: list[str] = []
    for rel in sorted([*created_files, *updated_files]):
        expected_bytes = planned[rel]
        expected_sha = sha256(expected_bytes).hexdigest()
        dest = ws / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        next_pending[rel] = expected_sha
        _write_install_ledger(
            ws,
            accord_version=accord_version,
            entry_file=entry_file,
            manifest_sha=manifest_sha,
            owned_files=next_owned,
            ownership_provenance=next_prov,
            pending_writes=next_pending,
        )
        dest.write_bytes(expected_bytes)
        written_files.append(rel)
        next_pending.pop(rel, None)
        next_owned[rel] = expected_sha
        next_prov[rel] = "accord_written"
        _write_install_ledger(
            ws,
            accord_version=accord_version,
            entry_file=entry_file,
            manifest_sha=manifest_sha,
            owned_files=next_owned,
            ownership_provenance=next_prov,
            pending_writes=next_pending,
        )

    for rel in unchanged_owned_files:
        next_owned[rel] = sha256(planned[rel]).hexdigest()
        next_prov[rel] = "accord_written"
    if not written_files or unchanged_owned_files or had_pending_writes:
        _write_install_ledger(
            ws,
            accord_version=accord_version,
            entry_file=entry_file,
            manifest_sha=manifest_sha,
            owned_files=next_owned,
            ownership_provenance=next_prov,
            pending_writes=next_pending,
        )

    status = "already_up_to_date" if (not written_files and base_status != "preserved_existing_user_agents_md") else base_status
    return {
        "status": status,
        "entryFile": entry_file,
        "claudeWiring": claude_wiring,
        "createdFiles": sorted(created_files),
        "updatedFiles": sorted(updated_files),
        "reusedExistingFiles": sorted(reused_existing_files),
        "adoptedPendingFiles": sorted(adopted_pending_files),
        "legacyUnverifiedFiles": sorted(legacy_unverified),
        "writtenFiles": written_files,
        "installedFiles": sorted(planned.keys()),
        "ledgerPath": INSTALL_LEDGER_REL,
        "filesInstalled": True,
        "hookInstalled": False,
        "ciWired": False,
        "guardExecuted": False,
        "activationBoundary": "bundle_files_installed_only_hooks_ci_and_execution_separate",
    }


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
