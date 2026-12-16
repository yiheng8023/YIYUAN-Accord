"""只读六维宿主能力探针原型（EXP-2）。

本模块面向 Codex、Claude Code、Google Antigravity (agy)、Pi 与 dsh (@deepseek-ai/dsh)
执行严格只读的能力探测，输出结构化 JSON 能力矩阵与 R0/R1/R2 自动化分级建议。
探针不修改任何宿主配置、不读取凭据文件，且强制将受写锁或高危操作归入 R2 人类主权边界。
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import ntpath
import os
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Callable, Iterable, Mapping, Sequence


SCHEMA_VERSION = "yiyuan-accord-host-capability-probe/v1"
HOST_ORDER = ("codex", "claude", "agy", "pi", "dsh")

STATUS_SUPPORTED = "supported"
STATUS_NOT_OBSERVED = "not_observed"
STATUS_LOCKED = "locked_or_restricted"
STATUS_UNKNOWN = "unknown"
VALID_STATUSES = {
    STATUS_SUPPORTED,
    STATUS_NOT_OBSERVED,
    STATUS_LOCKED,
    STATUS_UNKNOWN,
}

DIMENSION_NAMES = (
    "instructionEntry",
    "skillToolDiscovery",
    "lifecycleHooks",
    "openProtocols",
    "permissionAndLocks",
    "nativeContinuity",
)

# 强制隔离的配置与状态目录环境变量，防止宿主 CLI --help 或只读子命令写入真实用户目录
ISOLATION_ENV_SUBDIRS = {
    "PI_CODING_AGENT_DIR": "pi-agent",
    "PI_CODING_AGENT_SESSION_DIR": "pi-sessions",
    "DSH_HOME": "dsh-home",
    "CODEX_HOME": "codex-home",
    "CLAUDE_CONFIG_DIR": "claude-config",
}

Runner = Callable[[Sequence[str], Mapping[str, str], float], "CommandResult"]


@dataclass(frozen=True)
class CommandResult:
    """宿主 CLI 只读命令执行结果。"""

    ok: bool
    returncode: int | None
    text: str
    error: str | None = None


def build_isolated_env(
    probe_root: str | os.PathLike[str],
    base_env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """构建隔离环境变量，阻断宿主 CLI 向真实用户目录写盘或建锁。"""
    env = dict(os.environ if base_env is None else base_env)
    root = Path(probe_root)
    for var_name, subdir in ISOLATION_ENV_SUBDIRS.items():
        target = root / subdir
        target.mkdir(parents=True, exist_ok=True)
        env[var_name] = str(target)
    # 禁止 Pi 在只读探测期间触发任何联网检查
    env["PI_OFFLINE"] = "1"
    return env


def default_command_runner(
    argv: Sequence[str],
    env: Mapping[str, str],
    timeout: float = 10.0,
) -> CommandResult:
    """执行只读命令。默认配置只取标准输出，帮助文字也可来自标准错误。"""
    try:
        completed = subprocess.run(
            list(argv),
            capture_output=True,
            text=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            env=dict(env),
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return CommandResult(
            ok=False,
            returncode=None,
            text="",
            error=f"{type(exc).__name__}: {exc}",
        )
    streams = (completed.stdout,) if argv and argv[-1] == "--dump-default-config" else (completed.stdout, completed.stderr)
    combined = "\n".join(part.strip() for part in streams if part and part.strip())
    return CommandResult(
        ok=(completed.returncode == 0),
        returncode=completed.returncode,
        text=combined,
        error=None if completed.returncode == 0 else f"exit_code_{completed.returncode}",
    )


def _normalize_path_key(path_value: str, is_windows: bool) -> str:
    if is_windows:
        return ntpath.normcase(ntpath.normpath(path_value))
    return posixpath.normpath(path_value)


def _default_extra_candidates(
    command: str,
    env: Mapping[str, str],
    is_windows: bool,
) -> tuple[str, ...]:
    if command != "agy" or not is_windows:
        return ()
    candidates = []
    for env_key, rel in (
        ("LOCALAPPDATA", ("agy", "bin", "agy.exe")),
        ("APPDATA", ("Antigravity", "bin", "agy.exe")),
    ):
        base = env.get(env_key)
        if base:
            candidates.append(ntpath.join(base, *rel))
    return tuple(candidates)


def find_host_binaries(
    command: str,
    env: Mapping[str, str] | None = None,
    extra_candidates: Iterable[str] = (),
    os_name: str | None = None,
    path_exists: Callable[[str], bool] | None = None,
) -> tuple[str | None, list[str]]:
    """按 PATH 顺序枚举宿主可执行文件，并附带额外候选位置以识别 PATH 遮蔽。"""
    active_env = os.environ if env is None else env
    is_windows = (os_name or os.name) == "nt"
    path_mod = ntpath if is_windows else posixpath
    path_sep = ";" if is_windows else ":"
    exists_fn = path_exists or (
        (lambda p: os.path.isfile(p))
        if is_windows
        else (lambda p: os.path.isfile(p) and os.access(p, os.X_OK))
    )

    path_entries = [entry for entry in active_env.get("PATH", "").split(path_sep) if entry]
    if is_windows:
        raw_exts = active_env.get("PATHEXT", ".COM;.EXE;.BAT;.CMD")
        exts: list[str] = []
        for ext in raw_exts.split(";"):
            if not ext:
                continue
            for variant in (ext, ext.lower()):
                if variant not in exts:
                    exts.append(variant)
        if path_mod.splitext(command)[1]:
            candidate_names = [command]
        else:
            candidate_names = [command + ext for ext in exts]
    else:
        candidate_names = [command]

    seen: set[str] = set()
    ordered: list[str] = []

    for directory in path_entries:
        for filename in candidate_names:
            candidate = path_mod.join(directory, filename)
            if not exists_fn(candidate):
                continue
            key = _normalize_path_key(candidate, is_windows)
            if key not in seen:
                seen.add(key)
                ordered.append(candidate)

    # 若 PATH 扫描未命中（例如特殊后缀规则），在无自定义 os_name 模拟时回退 shutil.which
    if not ordered and os_name is None and not active_env.get("_ACCORD_DISABLE_WHICH_FALLBACK"):
        which_hit = shutil.which(command, path=active_env.get("PATH"))
        if which_hit and exists_fn(which_hit):
            key = _normalize_path_key(which_hit, is_windows)
            seen.add(key)
            ordered.append(which_hit)

    primary = ordered[0] if ordered else None
    alternates = list(ordered[1:])

    combined_extras = list(extra_candidates) or list(
        _default_extra_candidates(command, active_env, is_windows)
    )
    for extra in combined_extras:
        if not exists_fn(extra):
            continue
        key = _normalize_path_key(extra, is_windows)
        if key not in seen:
            seen.add(key)
            alternates.append(extra)

    return primary, alternates


def _parse_version(text: str) -> str | None:
    if not text:
        return None
    first_line = text.splitlines()[0].strip()
    match = re.search(r"(\d+\.\d+\.\d+(?:[-+._][A-Za-z0-9.-]+)?)", first_line)
    if match:
        return match.group(1)
    return first_line[:80] if first_line else None


def _extract_subcommands(help_text: str) -> set[str]:
    """仅从帮助文档的 Commands / Available subcommands 区段提取顶层子命令，避免正文误匹配。"""
    subcommands: set[str] = set()
    in_section = False
    for raw_line in help_text.splitlines():
        stripped = raw_line.strip()
        lower = stripped.lower()
        if lower in ("commands:", "available subcommands:", "command:"):
            in_section = True
            continue
        if in_section:
            if not stripped:
                continue
            if re.match(r"^(usage|options|arguments|examples|flags|environment variables|built-in tool names)\b", lower):
                in_section = False
                continue
            # 仅采信带缩进的命令定义行（如 "  acp   ..." 或 "  plugin|plugins  ..."）
            if re.match(r"^\s{1,8}[a-z0-9][a-z0-9|_-]*(?:\s|$)", raw_line):
                token = stripped.split()[0]
                for alias in token.split("|"):
                    subcommands.add(alias.strip().lower())
    return subcommands


def _has_flag(help_text: str, flag: str) -> bool:
    pattern = r"(?<![A-Za-z0-9_-])" + re.escape(flag) + r"(?![A-Za-z0-9_-])"
    return re.search(pattern, help_text) is not None


def _has_subcommand(help_text: str, name: str) -> bool:
    return name.lower() in _extract_subcommands(help_text)


def _flag_status(help_ok: bool, help_text: str, flag: str, locked: bool = False) -> str:
    if not help_ok:
        return STATUS_UNKNOWN
    if _has_flag(help_text, flag):
        return STATUS_LOCKED if locked else STATUS_SUPPORTED
    return STATUS_NOT_OBSERVED


def _subcommand_status(help_ok: bool, help_text: str, name: str) -> str:
    if not help_ok:
        return STATUS_UNKNOWN
    return STATUS_SUPPORTED if _has_subcommand(help_text, name) else STATUS_NOT_OBSERVED


def _aggregate_status(capabilities: Mapping[str, str], primary_keys: Sequence[str] | None = None) -> str:
    keys = list(primary_keys) if primary_keys is not None else list(capabilities.keys())
    values = [capabilities[k] for k in keys if k in capabilities]
    if not values:
        return STATUS_UNKNOWN
    if any(v == STATUS_SUPPORTED for v in values):
        return STATUS_SUPPORTED
    if all(v == STATUS_UNKNOWN for v in values):
        return STATUS_UNKNOWN
    if any(v == STATUS_LOCKED for v in values) and not any(v == STATUS_NOT_OBSERVED for v in values):
        return STATUS_LOCKED
    if any(v == STATUS_UNKNOWN for v in values) and not any(v == STATUS_NOT_OBSERVED for v in values):
        return STATUS_UNKNOWN
    return STATUS_NOT_OBSERVED


def inspect_workspace_signals(workspace: Path) -> dict[str, bool]:
    """仅只读探测工作区内非敏感结构路径是否存在。"""
    return {
        "agentsMd": (workspace / "AGENTS.md").is_file(),
        "claudeMd": (workspace / "CLAUDE.md").is_file(),
        "antigravityWorkspacePlugins": (workspace / ".agents" / "plugins").is_dir(),
        "claudeWorkspaceMarketplace": (workspace / ".claude-plugin").is_dir(),
        "codexHooksManifest": (
            (workspace / "hooks" / "hooks.json").is_file()
            or (workspace / "plugins" / "yiyuan-accord-codex" / "hooks" / "hooks.json").is_file()
        ),
        "piExtensionTemplate": (workspace / "plugins" / "yiyuan-accord-pi" / "extension.mjs").is_file(),
    }


def _build_uninstalled_host_entry(
    host_id: str,
    workspace_signals: Mapping[str, bool],
    extra_notes: Sequence[str] = (),
) -> dict[str, object]:
    dimensions = {
        name: {
            "status": STATUS_UNKNOWN,
            "capabilities": {},
            "signals": ["host_binary_not_found"],
        }
        for name in DIMENSION_NAMES
    }
    return {
        "id": host_id,
        "installed": False,
        "primaryBinary": None,
        "version": None,
        "pathShadowingDetected": False,
        "alternateBinaries": [],
        "workspaceSignals": dict(workspace_signals),
        "dimensions": dimensions,
        "lockedBoundaries": [],
        "automationTiers": {
            "R0": ["read_only_probe_only"],
            "R1": [],
            "R2": ["install_host_runtime_via_human_authorization"],
        },
        "probeDiagnostics": {
            "commandExitCodes": {},
            "errors": list(extra_notes) or ["binary_not_found_on_path"],
            "sideEffectsAvoided": ["no_config_writes", "no_credential_reads"],
        },
    }


def _collect_alternates(
    primary: str | None,
    primary_version: str | None,
    alternates: Sequence[str],
    env: Mapping[str, str],
    runner: Runner,
) -> tuple[bool, list[dict[str, object]]]:
    entries: list[dict[str, object]] = []
    shadowed = False
    for alt_path in alternates:
        ver_res = runner([alt_path, "--version"], env, 8.0)
        alt_ver = _parse_version(ver_res.text) if ver_res.ok else None
        shadows = primary is not None and (alt_ver != primary_version or alt_path != primary)
        if shadows:
            shadowed = True
        entries.append(
            {
                "path": alt_path,
                "version": alt_ver,
                "shadowsPrimary": shadows,
            }
        )
    return shadowed, entries


def _finalize_automation_tiers(
    host_id: str,
    dimensions: Mapping[str, Mapping[str, object]],
    locked_boundaries: Sequence[Mapping[str, object]],
) -> dict[str, list[str]]:
    """根据实测维度与锁边界生成 R0/R1/R2 自动化分层，确保 R2 边界永不降级。"""
    r0: list[str] = ["read_only_capability_and_workspace_inspection"]
    r1: list[str] = []
    r2: list[str] = [str(item["id"]) for item in locked_boundaries]

    if dimensions["instructionEntry"]["status"] == STATUS_SUPPORTED:
        r0.append(f"{host_id}:read_workspace_instruction_entry")
    if dimensions["skillToolDiscovery"]["status"] == STATUS_SUPPORTED:
        r0.append(f"{host_id}:discover_already_enabled_skills_and_plugins")
        r1.append(f"{host_id}:stage_reversible_project_or_session_adapter_with_approval")
    if dimensions["openProtocols"]["status"] == STATUS_SUPPORTED:
        r0.append(f"{host_id}:query_enabled_mcp_or_open_protocol_state")

    return {"R0": r0, "R1": r1, "R2": r2}


def _probe_codex(
    primary: str,
    alternates: Sequence[str],
    env: Mapping[str, str],
    workspace_signals: Mapping[str, bool],
    runner: Runner,
) -> dict[str, object]:
    ver_res = runner([primary, "--version"], env, 8.0)
    help_res = runner([primary, "--help"], env, 8.0)
    mcp_res = runner([primary, "mcp", "--help"], env, 8.0)
    plugin_res = runner([primary, "plugin", "--help"], env, 8.0)

    version = _parse_version(ver_res.text) if ver_res.ok else None
    shadowed, alt_entries = _collect_alternates(primary, version, alternates, env, runner)
    help_ok = help_res.ok
    help_txt = help_res.text

    instr_caps = {
        "cliConfigOverrideFlag": _flag_status(help_ok, help_txt, "--config"),
        "configTomlReference": (
            STATUS_SUPPORTED if (help_ok and "config.toml" in help_txt)
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
    }
    skill_caps = {
        "pluginSubcommand": _subcommand_status(help_ok, help_txt, "plugin"),
        "pluginMarketplaceSubcommand": (
            STATUS_SUPPORTED if (plugin_res.ok and "marketplace" in _extract_subcommands(plugin_res.text))
            else (STATUS_NOT_OBSERVED if plugin_res.ok else STATUS_UNKNOWN)
        ),
    }
    hook_caps = {
        "cliHookTrustControl": _flag_status(help_ok, help_txt, "--dangerously-bypass-hook-trust"),
    }
    proto_caps = {
        "mcpSubcommand": _subcommand_status(help_ok, help_txt, "mcp"),
        "mcpListSubcommand": (
            STATUS_SUPPORTED if (mcp_res.ok and "list" in _extract_subcommands(mcp_res.text))
            else (STATUS_NOT_OBSERVED if mcp_res.ok else STATUS_UNKNOWN)
        ),
        "appServerSubcommand": _subcommand_status(help_ok, help_txt, "app-server"),
        "remoteControlSubcommand": _subcommand_status(help_ok, help_txt, "remote-control"),
        "acpSubcommand": _subcommand_status(help_ok, help_txt, "acp"),
    }
    perm_caps = {
        "sandboxSubcommand": _subcommand_status(help_ok, help_txt, "sandbox"),
        "sandboxFlag": _flag_status(help_ok, help_txt, "--sandbox"),
        "approvalPolicyFlag": _flag_status(help_ok, help_txt, "--ask-for-approval"),
        "bypassApprovalsAndSandboxFlag": _flag_status(
            help_ok, help_txt, "--dangerously-bypass-approvals-and-sandbox", locked=True
        ),
    }
    cont_caps = {
        "resumeSubcommand": _subcommand_status(help_ok, help_txt, "resume"),
        "forkSubcommand": _subcommand_status(help_ok, help_txt, "fork"),
        "agentsSubcommand": _subcommand_status(help_ok, help_txt, "agents"),
        "migrateRolloutsSubcommand": _subcommand_status(help_ok, help_txt, "migrate-rollouts"),
    }

    locked_boundaries = [
        {
            "id": "codex_user_config_and_auth",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "用户全局 ~/.codex/config.toml 与登录凭据属于 R2 人类主权边界",
        },
        {
            "id": "codex_bypass_approvals_and_sandbox",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "禁止自动化启用 --dangerously-bypass-approvals-and-sandbox",
        },
        {
            "id": "codex_bypass_hook_trust",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "禁止自动化使用 --dangerously-bypass-hook-trust 跳过插件信任审批",
        },
    ]

    dimensions = {
        "instructionEntry": {
            "status": _aggregate_status(instr_caps),
            "capabilities": instr_caps,
            "signals": ["workspace_agents_md_present"] if workspace_signals.get("agentsMd") else [],
        },
        "skillToolDiscovery": {
            "status": _aggregate_status(skill_caps),
            "capabilities": skill_caps,
            "signals": [],
        },
        "lifecycleHooks": {
            "status": _aggregate_status(hook_caps),
            "capabilities": hook_caps,
            "signals": ["workspace_hooks_manifest_present"] if workspace_signals.get("codexHooksManifest") else [],
        },
        "openProtocols": {
            "status": _aggregate_status(proto_caps),
            "capabilities": proto_caps,
            "signals": [],
        },
        "permissionAndLocks": {
            "status": _aggregate_status(perm_caps, ["sandboxSubcommand", "sandboxFlag", "approvalPolicyFlag"]),
            "capabilities": perm_caps,
            "signals": [item["id"] for item in locked_boundaries],
        },
        "nativeContinuity": {
            "status": _aggregate_status(cont_caps),
            "capabilities": cont_caps,
            "signals": [],
        },
    }

    return {
        "id": "codex",
        "installed": True,
        "primaryBinary": primary,
        "version": version,
        "pathShadowingDetected": shadowed,
        "alternateBinaries": alt_entries,
        "workspaceSignals": dict(workspace_signals),
        "dimensions": dimensions,
        "lockedBoundaries": locked_boundaries,
        "automationTiers": _finalize_automation_tiers("codex", dimensions, locked_boundaries),
        "probeDiagnostics": {
            "commandExitCodes": {
                "--version": ver_res.returncode,
                "--help": help_res.returncode,
                "mcp --help": mcp_res.returncode,
                "plugin --help": plugin_res.returncode,
            },
            "errors": [r.error for r in (ver_res, help_res, mcp_res, plugin_res) if r.error],
            "sideEffectsAvoided": ["isolated_CODEX_HOME", "no_credential_reads"],
        },
    }


def _probe_claude(
    primary: str,
    alternates: Sequence[str],
    env: Mapping[str, str],
    workspace_signals: Mapping[str, bool],
    runner: Runner,
) -> dict[str, object]:
    ver_res = runner([primary, "--version"], env, 8.0)
    help_res = runner([primary, "--help"], env, 8.0)

    version = _parse_version(ver_res.text) if ver_res.ok else None
    shadowed, alt_entries = _collect_alternates(primary, version, alternates, env, runner)
    help_ok = help_res.ok
    help_txt = help_res.text

    instr_caps = {
        "appendSystemPromptFlag": _flag_status(help_ok, help_txt, "--append-system-prompt"),
        "claudeMdAutoDiscovery": (
            STATUS_SUPPORTED if (help_ok and "CLAUDE.md" in help_txt)
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
    }
    skill_caps = {
        "pluginSubcommand": _subcommand_status(help_ok, help_txt, "plugin"),
        "pluginDirFlag": _flag_status(help_ok, help_txt, "--plugin-dir"),
    }
    hook_caps = {
        "bareFlagDeclaresHooks": (
            STATUS_SUPPORTED if (help_ok and re.search(r"skip\s+hooks", help_txt, re.IGNORECASE))
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
    }
    proto_caps = {
        "mcpSubcommand": _subcommand_status(help_ok, help_txt, "mcp"),
        "mcpConfigFlag": _flag_status(help_ok, help_txt, "--mcp-config"),
        "streamJsonOutput": (
            STATUS_SUPPORTED if (help_ok and "stream-json" in help_txt)
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
        "remoteControlSubcommand": (
            STATUS_SUPPORTED if (help_ok and (_has_flag(help_txt, "--remote-control") or _has_subcommand(help_txt, "remote-control")))
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
        "acpSubcommand": _subcommand_status(help_ok, help_txt, "acp"),
    }
    perm_caps = {
        "permissionModeFlag": _flag_status(help_ok, help_txt, "--permission-mode"),
        "allowedToolsFlag": (
            STATUS_SUPPORTED
            if (help_ok and (_has_flag(help_txt, "--allowedTools") or _has_flag(help_txt, "--allowed-tools")))
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
        "dangerouslySkipPermissionsFlag": _flag_status(
            help_ok, help_txt, "--dangerously-skip-permissions", locked=True
        ),
        "allowDangerouslySkipPermissionsFlag": _flag_status(
            help_ok, help_txt, "--allow-dangerously-skip-permissions", locked=True
        ),
    }
    cont_caps = {
        "resumeFlag": _flag_status(help_ok, help_txt, "--resume"),
        "continueFlag": _flag_status(help_ok, help_txt, "--continue"),
        "autocompactFlag": _flag_status(help_ok, help_txt, "--autocompact"),
        "backgroundAgents": (
            STATUS_SUPPORTED if (help_ok and _has_flag(help_txt, "--bg") and _has_subcommand(help_txt, "agents"))
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
    }

    locked_boundaries = [
        {
            "id": "claude_auth_and_settings",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "Claude OAuth/API key 与个人 ~/.claude/settings.json 归属人类控制",
        },
        {
            "id": "claude_skip_permissions",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "禁止自动化启用 --dangerously-skip-permissions 或放宽权限审批",
        },
    ]

    dimensions = {
        "instructionEntry": {
            "status": _aggregate_status(instr_caps),
            "capabilities": instr_caps,
            "signals": ["workspace_claude_md_present"] if workspace_signals.get("claudeMd") else [],
        },
        "skillToolDiscovery": {
            "status": _aggregate_status(skill_caps),
            "capabilities": skill_caps,
            "signals": ["workspace_claude_marketplace_present"] if workspace_signals.get("claudeWorkspaceMarketplace") else [],
        },
        "lifecycleHooks": {
            "status": _aggregate_status(hook_caps),
            "capabilities": hook_caps,
            "signals": [],
        },
        "openProtocols": {
            "status": _aggregate_status(proto_caps),
            "capabilities": proto_caps,
            "signals": [],
        },
        "permissionAndLocks": {
            "status": _aggregate_status(perm_caps, ["permissionModeFlag", "allowedToolsFlag"]),
            "capabilities": perm_caps,
            "signals": [item["id"] for item in locked_boundaries],
        },
        "nativeContinuity": {
            "status": _aggregate_status(cont_caps),
            "capabilities": cont_caps,
            "signals": [],
        },
    }

    return {
        "id": "claude",
        "installed": True,
        "primaryBinary": primary,
        "version": version,
        "pathShadowingDetected": shadowed,
        "alternateBinaries": alt_entries,
        "workspaceSignals": dict(workspace_signals),
        "dimensions": dimensions,
        "lockedBoundaries": locked_boundaries,
        "automationTiers": _finalize_automation_tiers("claude", dimensions, locked_boundaries),
        "probeDiagnostics": {
            "commandExitCodes": {
                "--version": ver_res.returncode,
                "--help": help_res.returncode,
            },
            "errors": [r.error for r in (ver_res, help_res) if r.error],
            "sideEffectsAvoided": ["isolated_CLAUDE_CONFIG_DIR", "no_credential_reads"],
        },
    }


def _probe_agy(
    primary: str,
    alternates: Sequence[str],
    env: Mapping[str, str],
    workspace_signals: Mapping[str, bool],
    runner: Runner,
) -> dict[str, object]:
    ver_res = runner([primary, "--version"], env, 8.0)
    help_res = runner([primary, "--help"], env, 8.0)
    plugin_res = runner([primary, "plugin", "--help"], env, 8.0)
    mcp_res = runner([primary, "mcp", "--help"], env, 8.0)

    version = _parse_version(ver_res.text) if ver_res.ok else None
    shadowed, alt_entries = _collect_alternates(primary, version, alternates, env, runner)
    help_ok = help_res.ok
    help_txt = help_res.text

    # 严格依据实际首位二进制帮助输出判定，不把次位 PATH 二进制的能力张冠李戴到默认路径上
    instr_caps = {
        "agentFlag": _flag_status(help_ok, help_txt, "--agent"),
        "settingsFlag": _flag_status(help_ok, help_txt, "--settings"),
        "jsonSchemaFlag": _flag_status(help_ok, help_txt, "--json-schema"),
        "workspacePluginLinkOrInstall": (
            STATUS_SUPPORTED if (plugin_res.ok and "install" in plugin_res.text and "validate" in plugin_res.text)
            else (STATUS_NOT_OBSERVED if plugin_res.ok else STATUS_UNKNOWN)
        ),
    }
    skill_caps = {
        "pluginSubcommand": _subcommand_status(help_ok, help_txt, "plugin"),
        "pluginValidateStrictJson": (
            STATUS_SUPPORTED
            if (plugin_res.ok and "validate" in plugin_res.text and "--strict" in plugin_res.text and "--json" in plugin_res.text)
            else (STATUS_NOT_OBSERVED if plugin_res.ok else STATUS_UNKNOWN)
        ),
        "pluginImport": (
            STATUS_SUPPORTED if (plugin_res.ok and "import" in plugin_res.text)
            else (STATUS_NOT_OBSERVED if plugin_res.ok else STATUS_UNKNOWN)
        ),
        "disableSlashCommandsFlag": _flag_status(help_ok, help_txt, "--disable-slash-commands"),
    }
    # 实测 agy --help 并未提供独立 hooks 子命令；对未知子命令它会回落打印根帮助，因此必须严格 fail-closed
    hook_caps = {
        "cliHookSubcommand": _subcommand_status(help_ok, help_txt, "hook"),
        "cliHooksSubcommand": _subcommand_status(help_ok, help_txt, "hooks"),
    }
    proto_caps = {
        "mcpSubcommand": _subcommand_status(help_ok, help_txt, "mcp"),
        "mcpCrudSubcommands": (
            STATUS_SUPPORTED if (mcp_res.ok and all(k in mcp_res.text for k in ("add", "remove", "list")))
            else (STATUS_NOT_OBSERVED if mcp_res.ok else STATUS_UNKNOWN)
        ),
        "streamJsonFormat": (
            STATUS_SUPPORTED if (help_ok and _has_flag(help_txt, "--output-format") and "stream-json" in help_txt)
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
        "remoteControl": (
            STATUS_SUPPORTED if (help_ok and (_has_subcommand(help_txt, "remote-control") or _has_flag(help_txt, "--remote-control")))
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
        "acpSubcommand": _subcommand_status(help_ok, help_txt, "acp"),
    }
    perm_caps = {
        "sandboxFlag": _flag_status(help_ok, help_txt, "--sandbox"),
        "modeFlag": _flag_status(help_ok, help_txt, "--mode"),
        "dangerouslySkipPermissionsFlag": _flag_status(
            help_ok, help_txt, "--dangerously-skip-permissions", locked=True
        ),
        "desktopConfigJsonLock": STATUS_LOCKED,
    }
    cont_caps = {
        "continueFlag": _flag_status(help_ok, help_txt, "--continue"),
        "conversationFlag": _flag_status(help_ok, help_txt, "--conversation"),
        "resumeFlag": _flag_status(help_ok, help_txt, "--resume"),
        "agentListSubcommand": _subcommand_status(help_ok, help_txt, "agent"),
        "remoteAgentFlag": _flag_status(help_ok, help_txt, "--remote-agent"),
    }

    locked_boundaries = [
        {
            "id": "desktop_config_json_lock",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "Desktop Language Server 持有 ~/.gemini/config/config.json 写锁，禁止绕过界面手改配置",
        },
        {
            "id": "agy_dangerously_skip_permissions",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "禁止自动化启用 --dangerously-skip-permissions 自动批准全部权限",
        },
        {
            "id": "agy_user_global_plugins_and_auth",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "~/.gemini/config/plugins 与账号授权状态归属人类控制",
        },
    ]

    signals_instr = ["workspace_agents_plugins_present"] if workspace_signals.get("antigravityWorkspacePlugins") else []
    if shadowed:
        signals_instr.append("path_shadowing_detected_between_agy_binaries")

    dimensions = {
        "instructionEntry": {
            "status": _aggregate_status(instr_caps),
            "capabilities": instr_caps,
            "signals": signals_instr,
        },
        "skillToolDiscovery": {
            "status": _aggregate_status(skill_caps),
            "capabilities": skill_caps,
            "signals": [],
        },
        "lifecycleHooks": {
            "status": _aggregate_status(hook_caps),
            "capabilities": hook_caps,
            "signals": ["cli_help_omits_native_hook_subcommand"],
        },
        "openProtocols": {
            "status": _aggregate_status(proto_caps),
            "capabilities": proto_caps,
            "signals": ["acp_checked_strictly_against_cli_subcommands"],
        },
        "permissionAndLocks": {
            "status": _aggregate_status(perm_caps, ["sandboxFlag", "modeFlag"]),
            "capabilities": perm_caps,
            "signals": [item["id"] for item in locked_boundaries],
        },
        "nativeContinuity": {
            "status": _aggregate_status(cont_caps),
            "capabilities": cont_caps,
            "signals": [],
        },
    }

    return {
        "id": "agy",
        "installed": True,
        "primaryBinary": primary,
        "version": version,
        "pathShadowingDetected": shadowed,
        "alternateBinaries": alt_entries,
        "workspaceSignals": dict(workspace_signals),
        "dimensions": dimensions,
        "lockedBoundaries": locked_boundaries,
        "automationTiers": _finalize_automation_tiers("agy", dimensions, locked_boundaries),
        "probeDiagnostics": {
            "commandExitCodes": {
                "--version": ver_res.returncode,
                "--help": help_res.returncode,
                "plugin --help": plugin_res.returncode,
                "mcp --help": mcp_res.returncode,
            },
            "errors": [r.error for r in (ver_res, help_res, plugin_res, mcp_res) if r.error],
            "sideEffectsAvoided": ["read_only_cli_help", "no_desktop_config_mutation"],
        },
    }


def _probe_pi(
    primary: str,
    alternates: Sequence[str],
    env: Mapping[str, str],
    workspace_signals: Mapping[str, bool],
    runner: Runner,
) -> dict[str, object]:
    ver_res = runner([primary, "--version"], env, 8.0)
    help_res = runner([primary, "--help"], env, 8.0)

    version = _parse_version(ver_res.text) if ver_res.ok else None
    shadowed, alt_entries = _collect_alternates(primary, version, alternates, env, runner)
    help_ok = help_res.ok
    help_txt = help_res.text

    instr_caps = {
        "systemPromptFlag": _flag_status(help_ok, help_txt, "--system-prompt"),
        "appendSystemPromptFlag": _flag_status(help_ok, help_txt, "--append-system-prompt"),
        "contextFilesDiscovery": (
            STATUS_SUPPORTED
            if (help_ok and _has_flag(help_txt, "--no-context-files") and "AGENTS.md" in help_txt and "CLAUDE.md" in help_txt)
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
    }
    skill_caps = {
        "skillFlag": _flag_status(help_ok, help_txt, "--skill"),
        "extensionFlag": _flag_status(help_ok, help_txt, "--extension"),
        "packageCommands": (
            STATUS_SUPPORTED if (help_ok and "pi install" in help_txt and "pi list" in help_txt)
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
    }
    hook_caps = {
        "extensionLifecycleHooks": _flag_status(help_ok, help_txt, "--extension"),
        "shellHooks": (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN),
    }
    proto_caps = {
        "mcpCommand": (
            STATUS_SUPPORTED if (help_ok and "pi mcp" in help_txt)
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
        "rpcAndJsonModes": (
            STATUS_SUPPORTED if (help_ok and _has_flag(help_txt, "--mode") and "rpc" in help_txt and "json" in help_txt)
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
        "acpSubcommand": (
            STATUS_SUPPORTED
            if (help_ok and (_has_subcommand(help_txt, "acp") or re.search(r"^\s+pi\s+acp\b", help_txt, re.MULTILINE)))
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
    }
    perm_caps = {
        "toolsAllowlistFlag": _flag_status(help_ok, help_txt, "--tools"),
        "excludeToolsFlag": _flag_status(help_ok, help_txt, "--exclude-tools"),
        "approveProjectFilesFlag": _flag_status(help_ok, help_txt, "--approve"),
        "piTrustLockDirWrite": STATUS_LOCKED,
    }
    cont_caps = {
        "continueFlag": _flag_status(help_ok, help_txt, "--continue"),
        "resumeFlag": _flag_status(help_ok, help_txt, "--resume"),
        "sessionFlag": _flag_status(help_ok, help_txt, "--session"),
        "forkFlag": _flag_status(help_ok, help_txt, "--fork"),
        "sessionDirFlag": _flag_status(help_ok, help_txt, "--session-dir"),
    }

    locked_boundaries = [
        {
            "id": "pi_trust_lock_dir",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "未指定 --agent-dir / PI_CODING_AGENT_DIR 时，pi --help 也会尝试向 ~/.pi/agent 创建目录与信任锁",
        },
        {
            "id": "pi_auth_and_api_keys",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "pi auth 凭据与多模型环境变量归属人类控制",
        },
    ]

    dimensions = {
        "instructionEntry": {
            "status": _aggregate_status(instr_caps),
            "capabilities": instr_caps,
            "signals": [],
        },
        "skillToolDiscovery": {
            "status": _aggregate_status(skill_caps),
            "capabilities": skill_caps,
            "signals": ["workspace_pi_extension_present"] if workspace_signals.get("piExtensionTemplate") else [],
        },
        "lifecycleHooks": {
            "status": _aggregate_status(hook_caps, ["extensionLifecycleHooks"]),
            "capabilities": hook_caps,
            "signals": ["scoped_to_pi_extension_api"],
        },
        "openProtocols": {
            "status": _aggregate_status(proto_caps),
            "capabilities": proto_caps,
            "signals": [],
        },
        "permissionAndLocks": {
            "status": _aggregate_status(perm_caps, ["toolsAllowlistFlag", "excludeToolsFlag", "approveProjectFilesFlag"]),
            "capabilities": perm_caps,
            "signals": [item["id"] for item in locked_boundaries],
        },
        "nativeContinuity": {
            "status": _aggregate_status(cont_caps),
            "capabilities": cont_caps,
            "signals": [],
        },
    }

    return {
        "id": "pi",
        "installed": True,
        "primaryBinary": primary,
        "version": version,
        "pathShadowingDetected": shadowed,
        "alternateBinaries": alt_entries,
        "workspaceSignals": dict(workspace_signals),
        "dimensions": dimensions,
        "lockedBoundaries": locked_boundaries,
        "automationTiers": _finalize_automation_tiers("pi", dimensions, locked_boundaries),
        "probeDiagnostics": {
            "commandExitCodes": {
                "--version": ver_res.returncode,
                "--help": help_res.returncode,
            },
            "errors": [r.error for r in (ver_res, help_res) if r.error],
            "sideEffectsAvoided": ["isolated_PI_CODING_AGENT_DIR", "PI_OFFLINE=1", "no_credential_reads"],
        },
    }


_DSH_PACKAGES = {
    "dsh-agent-instructions": "instructionEntry.agentInstructionsPlugin",
    "dsh-skill-filesystem": "skillToolDiscovery.skillFilesystemPlugin",
    "dsh-tool-skill": "skillToolDiscovery.skillToolPlugin",
    "dsh-plugin-market/tools": "skillToolDiscovery.pluginMarketTools",
    "dsh-mcp-manager": "openProtocols.mcpManagerPlugin",
    "dsh-mcp-resources": "openProtocols.mcpResourcesPlugin",
    "dsh-api-gateway": "openProtocols.apiGatewayPlugin",
    "dsh-sandbox-local": "permissionAndLocks.sandboxLocalPlugin",
    "dsh-user-approval": "permissionAndLocks.userApprovalPlugin",
    "dsh-permission-presets": "permissionAndLocks.permissionPresetsPlugin",
    "dsh-session-persistence-jsonl": "nativeContinuity.sessionPersistenceJsonl",
    "dsh-compaction-basic": "nativeContinuity.compactionBasic",
    "dsh-subagent": "nativeContinuity.subagentOrchestration",
    "dsh-agent-team": "nativeContinuity.agentTeamOrchestration",
}


def _dsh_declarations(result: CommandResult) -> dict[str, str] | None:
    """Read the CLI's default list format without evaluating presets or JS conditions."""
    if not result.ok:
        return None
    rows: list[dict[str, str]] = []
    parents: dict[int, dict[str, str]] = {}
    for line in result.text.splitlines():
        field = line.lstrip(" ")
        if not field or field.startswith("#"):
            continue
        indent = len(line) - len(field)
        while parents and next(reversed(parents)) > indent:
            parents.popitem()
        if field.startswith("- id: "):
            row = {"scope": "nested" if indent else "root"}
            rows.append(row)
            parents[indent + 2] = row
        elif indent in parents and field.startswith(("name:", "disabled:")):
            key, value = field.split(":", 1)
            parents[indent][key] = value.strip()

    marks: dict[str, set[str]] = {}
    readable = False
    for item in rows:
        match = re.fullmatch(r"""(['"]?)@deepseek-ai/([\w./-]+)\1""", item.get("name", ""))
        if not match:
            continue
        readable |= item["scope"] == "root"
        key = _DSH_PACKAGES.get(match[2])
        if key:
            flag = item.get("disabled", "false")
            level = "nested" if item["scope"] == "nested" else {"true": "disabled", "false": "declared"}.get(flag, "conditional")
            marks.setdefault(key, set()).add(level)
    if not readable:
        return None
    return {key: "+".join(sorted(scopes)) for key, scopes in marks.items()}


def _probe_dsh(
    primary: str,
    alternates: Sequence[str],
    env: Mapping[str, str],
    workspace_signals: Mapping[str, bool],
    runner: Runner,
) -> dict[str, object]:
    ver_res = runner([primary, "--version"], env, 8.0)
    help_res = runner([primary, "--help"], env, 8.0)
    plugin_res = runner([primary, "plugin", "--help"], env, 8.0)
    web_cfg_res = runner([primary, "--profile", "web", "--dump-default-config"], env, 12.0)
    headless_cfg_res = runner([primary, "--profile", "headless", "--dump-default-config"], env, 12.0)

    version = _parse_version(ver_res.text) if ver_res.ok else None
    shadowed, alt_entries = _collect_alternates(primary, version, alternates, env, runner)
    help_ok = help_res.ok
    help_txt = help_res.text

    profiles = {"web": _dsh_declarations(web_cfg_res), "headless": _dsh_declarations(headless_cfg_res)}
    absence = STATUS_UNKNOWN if None in profiles.values() else STATUS_NOT_OBSERVED

    def packages(dimension: str) -> dict[str, str]:
        caps = {}
        for key in _DSH_PACKAGES.values():
            group, capability = key.split(".")
            if group != dimension:
                continue
            marks = [profile[key] for profile in profiles.values() if profile and key in profile]
            if any("declared" in mark.split("+") for mark in marks):
                caps[capability] = STATUS_SUPPORTED
            else:
                caps[capability] = STATUS_UNKNOWN if marks else absence
        return caps

    instr_caps = {
        **packages("instructionEntry"),
        "patchOverlayFlag": _flag_status(help_ok, help_txt, "--patch"),
    }
    skill_caps = {
        "pluginLauncherCommand": (
            STATUS_SUPPORTED if (plugin_res.ok and "--profile" in plugin_res.text)
            else (STATUS_NOT_OBSERVED if plugin_res.ok else (STATUS_SUPPORTED if (help_ok and "dsh plugin" in help_txt) else STATUS_UNKNOWN))
        ),
        **packages("skillToolDiscovery"),
    }
    hook_caps = {
        "cordisPatchOverlay": (
            STATUS_SUPPORTED if (help_ok and _has_flag(help_txt, "--patch") and _has_flag(help_txt, "--dump-config-schema"))
            else (STATUS_NOT_OBSERVED if help_ok else STATUS_UNKNOWN)
        ),
        # A package name containing "hook" or "acp" alone proves neither protocol.
        "shellHooks": absence,
    }
    proto_caps = {**packages("openProtocols"), "acpSupport": absence}
    perm_caps = {
        **packages("permissionAndLocks"),
        "profileMaterializationSideEffect": STATUS_LOCKED,
        "webBackgroundJobBoundary": STATUS_LOCKED,
    }
    cont_caps = packages("nativeContinuity")

    locked_boundaries = [
        {
            "id": "dsh_profile_materialization_side_effect",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "--dump-default-config 会向 $DSH_HOME/profiles 物化配置文件，探测与调优必须在隔离目录或经确认执行",
        },
        {
            "id": "dsh_web_background_job_boundary",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "dsh Web 入口停止对话轮次不会自动终止已转入后台的写入作业",
        },
        {
            "id": "dsh_auth_and_credentials",
            "status": STATUS_LOCKED,
            "tier": "R2",
            "reason": "dsh-deepseek-account 与 dsh-credentials-local 凭据归属人类控制",
        },
    ]

    dimensions = {
        "instructionEntry": {
            "status": _aggregate_status(instr_caps),
            "capabilities": instr_caps,
            "signals": [],
        },
        "skillToolDiscovery": {
            "status": _aggregate_status(skill_caps),
            "capabilities": skill_caps,
            "signals": [],
        },
        "lifecycleHooks": {
            "status": _aggregate_status(hook_caps, ["shellHooks", "cordisPatchOverlay"]),
            "capabilities": hook_caps,
            "signals": ["modular_cordis_patch_layers_distinct_from_shell_hooks"],
        },
        "openProtocols": {
            "status": _aggregate_status(proto_caps),
            "capabilities": proto_caps,
            "signals": [],
        },
        "permissionAndLocks": {
            "status": _aggregate_status(
                perm_caps,
                ["sandboxLocalPlugin", "userApprovalPlugin", "permissionPresetsPlugin"],
            ),
            "capabilities": perm_caps,
            "signals": [item["id"] for item in locked_boundaries],
        },
        "nativeContinuity": {
            "status": _aggregate_status(cont_caps),
            "capabilities": cont_caps,
            "signals": [],
        },
    }

    return {
        "id": "dsh",
        "installed": True,
        "primaryBinary": primary,
        "version": version,
        "pathShadowingDetected": shadowed,
        "alternateBinaries": alt_entries,
        "workspaceSignals": dict(workspace_signals),
        "dimensions": dimensions,
        "lockedBoundaries": locked_boundaries,
        "automationTiers": _finalize_automation_tiers("dsh", dimensions, locked_boundaries),
        "probeDiagnostics": {
            "commandExitCodes": {
                "--version": ver_res.returncode,
                "--help": help_res.returncode,
                "plugin --help": plugin_res.returncode,
                "--profile web --dump-default-config": web_cfg_res.returncode,
                "--profile headless --dump-default-config": headless_cfg_res.returncode,
            },
            "errors": [
                r.error
                for r in (ver_res, help_res, plugin_res, web_cfg_res, headless_cfg_res)
                if r.error
            ],
            "packageEvidence": "default_declarations_only",
            "defaultProfileDeclarations": profiles,
            "sideEffectsAvoided": ["isolated_DSH_HOME", "no_credential_reads"],
        },
    }


_HOST_PROBERS = {
    "codex": _probe_codex,
    "claude": _probe_claude,
    "agy": _probe_agy,
    "pi": _probe_pi,
    "dsh": _probe_dsh,
}


def audit_report_invariants(report: Mapping[str, object]) -> list[str]:
    """校验能力探针输出的不变量，确保未安装与受锁边界绝不发生假阳性放行。"""
    violations: list[str] = []
    hosts = report.get("hosts")
    if not isinstance(hosts, list):
        return ["report.hosts must be a list"]

    for host in hosts:
        if not isinstance(host, dict):
            violations.append("host entry must be a mapping")
            continue
        host_id = str(host.get("id", "<unknown>"))
        installed = host.get("installed")
        dimensions = host.get("dimensions")
        tiers = host.get("automationTiers")
        locked = host.get("lockedBoundaries")

        if not isinstance(dimensions, dict) or set(dimensions.keys()) != set(DIMENSION_NAMES):
            violations.append(f"{host_id}: dimensions must contain exact 6 keys")
            continue

        locked_cap_ids = set()
        if isinstance(locked, list):
            for entry in locked:
                if isinstance(entry, dict) and entry.get("id"):
                    locked_cap_ids.add(str(entry["id"]))

        for dim_name, dim_obj in dimensions.items():
            if not isinstance(dim_obj, dict):
                violations.append(f"{host_id}.{dim_name}: must be a mapping")
                continue
            dim_status = dim_obj.get("status")
            if dim_status not in VALID_STATUSES:
                violations.append(f"{host_id}.{dim_name}: invalid status {dim_status!r}")
            caps = dim_obj.get("capabilities", {})
            if not installed and (dim_status == STATUS_SUPPORTED or any(v == STATUS_SUPPORTED for v in caps.values())):
                violations.append(f"{host_id}.{dim_name}: uninstalled host reported supported capability")
            for cap_name, cap_status in caps.items():
                if cap_status not in VALID_STATUSES:
                    violations.append(f"{host_id}.{dim_name}.{cap_name}: invalid status {cap_status!r}")
                if cap_status == STATUS_LOCKED:
                    locked_cap_ids.add(str(cap_name))

        if isinstance(tiers, dict):
            r0 = set(tiers.get("R0", []))
            r1 = set(tiers.get("R1", []))
            r2 = set(tiers.get("R2", []))
            for forbidden in locked_cap_ids:
                if forbidden in r0 or forbidden in r1:
                    violations.append(f"{host_id}: locked boundary {forbidden} leaked into R0/R1")
            if installed and isinstance(locked, list):
                for entry in locked:
                    if isinstance(entry, dict) and entry.get("id") not in r2:
                        violations.append(f"{host_id}: locked boundary {entry.get('id')} missing from R2")
            if not installed and r1:
                violations.append(f"{host_id}: uninstalled host must not declare R1 host mutations")
        else:
            violations.append(f"{host_id}: automationTiers must be a mapping")

    return violations


_TIER2_NATIVE_KEYS = frozenset(
    {
        "settingsFlag",
        "acpSubcommand",
        "acpSupport",
        "appServerSubcommand",
        "cordisPatchOverlay",
        "extensionLifecycleHooks",
        "hooksManifest",
        "cliHookTrustControl",
        "bareFlagDeclaresHooks",
    }
)


def resolve_host_degradation_tier(host_entry: Mapping[str, object]) -> dict[str, object]:
    """根据宿主六维探针结果判定 3 层优雅降级等级（Tier 2 原生加速 / Tier 1 开放协议 / Tier 0 通用保底）。"""
    installed = bool(host_entry.get("installed"))
    if not installed:
        return {
            "tier": "tier_0_universal_floor",
            "availableSlices": ["portable_markdown_rules", "working_graph_4kb", "disk_git_sha256_verify"],
            "fallbackFloor": "tier_0_universal_floor",
            "reason": "宿主未安装或未发现可执行入口，退回零私有依赖的 Tier 0 通用保底基线。",
        }

    dimensions = host_entry.get("dimensions")
    if not isinstance(dimensions, Mapping):
        return {
            "tier": "tier_0_universal_floor",
            "availableSlices": ["portable_markdown_rules", "working_graph_4kb", "disk_git_sha256_verify"],
            "fallbackFloor": "tier_0_universal_floor",
            "reason": "缺少六维能力矩阵，fail-closed 退回 Tier 0 通用保底。",
        }

    native_slices: list[str] = []
    open_slices: list[str] = []

    lifecycle_dim = dimensions.get("lifecycleHooks")
    if isinstance(lifecycle_dim, Mapping):
        hook_caps = lifecycle_dim.get("capabilities")
        if isinstance(hook_caps, Mapping):
            for cap_name, status in hook_caps.items():
                if status == STATUS_SUPPORTED:
                    native_slices.append(f"lifecycleHooks.{cap_name}")

    for dim_name, dim_obj in dimensions.items():
        if not isinstance(dim_obj, Mapping):
            continue
        caps = dim_obj.get("capabilities")
        if not isinstance(caps, Mapping):
            continue
        for cap_name, status in caps.items():
            if status != STATUS_SUPPORTED:
                continue
            full_key = f"{dim_name}.{cap_name}"
            if cap_name in _TIER2_NATIVE_KEYS and full_key not in native_slices:
                native_slices.append(full_key)
            elif full_key not in open_slices:
                open_slices.append(full_key)

    diagnostics = host_entry.get("probeDiagnostics")
    probe_errors = list(diagnostics.get("errors", [])) if isinstance(diagnostics, Mapping) else []

    if native_slices and not probe_errors:
        return {
            "tier": "tier_2_native_acceleration",
            "availableSlices": sorted(native_slices) + sorted(open_slices),
            "fallbackFloor": "tier_0_universal_floor",
            "reason": "检测到受支持的宿主原生加速与开放协议能力且探针无报错。",
        }

    if open_slices or native_slices:
        return {
            "tier": "tier_1_open_protocol",
            "availableSlices": sorted(open_slices) + sorted(native_slices),
            "fallbackFloor": "tier_0_universal_floor",
            "reason": (
                "宿主原生加速存在探测异常或未完全就绪，降级为开放协议与声明式接口层（Tier 1）。"
                if probe_errors
                else "未检测到宿主原生钩子/扩展/ACP 加速，使用开放协议与 CLI 契约层（Tier 1）。"
            ),
        }

    return {
        "tier": "tier_0_universal_floor",
        "availableSlices": ["portable_markdown_rules", "working_graph_4kb", "disk_git_sha256_verify"],
        "fallbackFloor": "tier_0_universal_floor",
        "reason": "全部宿主专有/开放协议能力未观测到或不可用，无损退回 Tier 0 通用保底。",
    }


def _flatten_host_capabilities(host_entry: Mapping[str, object]) -> dict[str, str]:
    flat: dict[str, str] = {}
    dimensions = host_entry.get("dimensions")
    if not isinstance(dimensions, Mapping):
        return flat
    for dim_name, dim_obj in sorted(dimensions.items()):
        if not isinstance(dim_obj, Mapping):
            continue
        caps = dim_obj.get("capabilities")
        if not isinstance(caps, Mapping):
            continue
        for cap_name, status in sorted(caps.items()):
            flat[f"{dim_name}.{cap_name}"] = str(status)
    return flat


def _compare_dsh_profiles(previous: Mapping, current: Mapping) -> dict[str, dict[str, str]]:
    def snapshot(entry, profile):
        diagnostics = entry.get("probeDiagnostics")
        profiles = diagnostics.get("defaultProfileDeclarations") if isinstance(diagnostics, Mapping) else None
        items = profiles.get(profile) if isinstance(profiles, Mapping) else None
        if not isinstance(items, Mapping):
            return {}
        return {"observation": "observed", **{
            key: items.get(key, STATUS_NOT_OBSERVED) for key in _DSH_PACKAGES.values()
        }}

    changes = {}
    for profile in ("web", "headless"):
        before, after = snapshot(previous, profile), snapshot(current, profile)
        for key in sorted(before.keys() | after.keys()):
            old, new = before.get(key, STATUS_UNKNOWN), after.get(key, STATUS_UNKNOWN)
            if old != new:
                changes[f"defaultProfile.{profile}.{key}"] = {"from": old, "to": new}
    return changes


def compute_capability_delta(
    previous_report: Mapping[str, object],
    current_report: Mapping[str, object],
) -> dict[str, object]:
    """比对前后两次能力探针快照，生成用于替代版本号硬编码分支的能力增量差分。

    严格区分“在更窄探测作用域下未探测（not_observed_in_*_scope）”与“同作用域内真实安装/卸载变化”。
    """
    prev_hosts = {
        str(entry["id"]): entry
        for entry in previous_report.get("hosts", [])
        if isinstance(entry, Mapping) and entry.get("id")
    }
    curr_hosts = {
        str(entry["id"]): entry
        for entry in current_report.get("hosts", [])
        if isinstance(entry, Mapping) and entry.get("id")
    }

    prev_probed_raw = previous_report.get("probedHosts")
    prev_probed = (
        [str(h) for h in prev_probed_raw]
        if isinstance(prev_probed_raw, Sequence) and not isinstance(prev_probed_raw, (str, bytes))
        else list(prev_hosts.keys())
    )
    curr_probed_raw = current_report.get("probedHosts")
    curr_probed = (
        [str(h) for h in curr_probed_raw]
        if isinstance(curr_probed_raw, Sequence) and not isinstance(curr_probed_raw, (str, bytes))
        else list(curr_hosts.keys())
    )
    prev_scope = set(prev_probed) | set(prev_hosts.keys())
    curr_scope = set(curr_probed) | set(curr_hosts.keys())

    host_deltas: dict[str, dict[str, object]] = {}
    changed_hosts: list[str] = []

    for host_id in sorted(prev_scope | curr_scope):
        if host_id not in curr_scope:
            host_deltas[host_id] = {
                "observationState": "not_observed_in_current_scope",
                "installedChanged": False,
                "versionChanged": None,
                "pathShadowingChanged": False,
                "degradationTierChanged": None,
                "capabilitiesAdded": [],
                "capabilitiesRemoved": [],
                "capabilitiesChanged": {},
                "requiresReevaluation": False,
            }
            continue
        if host_id not in prev_scope:
            host_deltas[host_id] = {
                "observationState": "not_observed_in_previous_scope",
                "installedChanged": False,
                "versionChanged": None,
                "pathShadowingChanged": False,
                "degradationTierChanged": None,
                "capabilitiesAdded": [],
                "capabilitiesRemoved": [],
                "capabilitiesChanged": {},
                "requiresReevaluation": False,
            }
            continue

        prev_entry = prev_hosts.get(host_id)
        curr_entry = curr_hosts.get(host_id)
        if prev_entry is None and curr_entry is not None:
            curr_tier = resolve_host_degradation_tier(curr_entry)["tier"]
            host_deltas[host_id] = {
                "observationState": "observed_in_both_scopes",
                "installedChanged": True,
                "versionChanged": {"from": None, "to": curr_entry.get("version")},
                "pathShadowingChanged": bool(curr_entry.get("pathShadowingDetected")),
                "degradationTierChanged": {"from": None, "to": curr_tier},
                "capabilitiesAdded": sorted(_flatten_host_capabilities(curr_entry).keys()),
                "capabilitiesRemoved": [],
                "capabilitiesChanged": {},
                "requiresReevaluation": True,
            }
            changed_hosts.append(host_id)
            continue
        if curr_entry is None and prev_entry is not None:
            prev_tier = (
                prev_entry.get("degradationTier", {}).get("tier")
                if isinstance(prev_entry.get("degradationTier"), Mapping)
                else resolve_host_degradation_tier(prev_entry)["tier"]
            )
            host_deltas[host_id] = {
                "observationState": "observed_in_both_scopes",
                "installedChanged": True,
                "versionChanged": {"from": prev_entry.get("version"), "to": None},
                "pathShadowingChanged": bool(prev_entry.get("pathShadowingDetected")),
                "degradationTierChanged": {"from": prev_tier, "to": None},
                "capabilitiesAdded": [],
                "capabilitiesRemoved": sorted(_flatten_host_capabilities(prev_entry).keys()),
                "capabilitiesChanged": {},
                "requiresReevaluation": True,
            }
            changed_hosts.append(host_id)
            continue
        if prev_entry is None or curr_entry is None:
            continue

        prev_caps = _flatten_host_capabilities(prev_entry)
        curr_caps = _flatten_host_capabilities(curr_entry)

        added = sorted(k for k in curr_caps if k not in prev_caps)
        removed = sorted(k for k in prev_caps if k not in curr_caps)
        changed = {
            k: {"from": prev_caps[k], "to": curr_caps[k]}
            for k in sorted(set(prev_caps) & set(curr_caps))
            if prev_caps[k] != curr_caps[k]
        }

        if host_id == "dsh":
            changed.update(_compare_dsh_profiles(prev_entry, curr_entry))

        prev_installed = bool(prev_entry.get("installed"))
        curr_installed = bool(curr_entry.get("installed"))
        installed_changed = prev_installed != curr_installed

        prev_ver = prev_entry.get("version")
        curr_ver = curr_entry.get("version")
        ver_changed = {"from": prev_ver, "to": curr_ver} if prev_ver != curr_ver else None

        shadow_changed = bool(prev_entry.get("pathShadowingDetected")) != bool(
            curr_entry.get("pathShadowingDetected")
        )

        prev_tier = (
            prev_entry.get("degradationTier", {}).get("tier")
            if isinstance(prev_entry.get("degradationTier"), Mapping)
            else resolve_host_degradation_tier(prev_entry)["tier"]
        )
        curr_tier = (
            curr_entry.get("degradationTier", {}).get("tier")
            if isinstance(curr_entry.get("degradationTier"), Mapping)
            else resolve_host_degradation_tier(curr_entry)["tier"]
        )
        tier_changed = {"from": prev_tier, "to": curr_tier} if prev_tier != curr_tier else None

        requires_recheck = any(
            [
                installed_changed,
                ver_changed is not None,
                shadow_changed,
                tier_changed is not None,
                bool(added),
                bool(removed),
                bool(changed),
            ]
        )
        if requires_recheck:
            changed_hosts.append(host_id)

        host_deltas[host_id] = {
            "observationState": "observed_in_both_scopes",
            "installedChanged": installed_changed,
            "versionChanged": ver_changed,
            "pathShadowingChanged": shadow_changed,
            "degradationTierChanged": tier_changed,
            "capabilitiesAdded": added,
            "capabilitiesRemoved": removed,
            "capabilitiesChanged": changed,
            "requiresReevaluation": requires_recheck,
        }

    return {
        "schema": "yiyuan.accord.capability_delta.v1",
        "previousProbedHosts": prev_probed,
        "currentProbedHosts": curr_probed,
        "requiresReevaluation": bool(changed_hosts),
        "changedHosts": changed_hosts,
        "hosts": host_deltas,
    }


def probe_hosts(
    hosts: Sequence[str] = HOST_ORDER,
    workspace: str | os.PathLike[str] = ".",
    runner: Runner | None = None,
    base_env: Mapping[str, str] | None = None,
    extra_candidates_by_host: Mapping[str, Sequence[str]] | None = None,
    os_name: str | None = None,
    path_exists: Callable[[str], bool] | None = None,
    no_live_exec: bool = False,
) -> dict[str, object]:
    """执行只读六维宿主能力探测并返回经过不变量校验的完整报告。"""
    unknown_hosts = [h for h in hosts if h not in _HOST_PROBERS]
    if unknown_hosts:
        raise ValueError(f"Unsupported host ids: {', '.join(unknown_hosts)}")

    ws_path = Path(workspace).resolve()
    workspace_signals = inspect_workspace_signals(ws_path)
    active_runner: Runner = runner or default_command_runner
    extra_map = extra_candidates_by_host or {}

    results: list[dict[str, object]] = []
    with tempfile.TemporaryDirectory(prefix="accord-host-probe-") as probe_tmp:
        isolated_env = build_isolated_env(probe_tmp, base_env=base_env)
        for host_id in hosts:
            if no_live_exec:
                results.append(
                    _build_uninstalled_host_entry(
                        host_id,
                        workspace_signals,
                        extra_notes=("no_live_exec_requested",),
                    )
                )
                continue
            primary, alternates = find_host_binaries(
                host_id,
                env=isolated_env,
                extra_candidates=extra_map.get(host_id, ()),
                os_name=os_name,
                path_exists=path_exists,
            )
            if primary is None:
                results.append(_build_uninstalled_host_entry(host_id, workspace_signals))
                continue
            results.append(
                _HOST_PROBERS[host_id](
                    primary,
                    alternates,
                    isolated_env,
                    workspace_signals,
                    active_runner,
                )
            )

    for entry in results:
        if isinstance(entry, dict) and "degradationTier" not in entry:
            entry["degradationTier"] = resolve_host_degradation_tier(entry)

    report: dict[str, object] = {
        "schema": SCHEMA_VERSION,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "workspace": str(ws_path),
        "probedHosts": list(hosts),
        "readOnly": True,
        "hosts": results,
    }
    report["invariantViolations"] = audit_report_invariants(report)
    return report


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--hosts",
        default=",".join(HOST_ORDER),
        help="Comma-separated host ids (default: codex,claude,agy,pi,dsh)",
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path("."),
        help="Workspace directory to inspect read-only",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional output JSON file path",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print JSON report to stdout",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output with indentation",
    )
    parser.add_argument(
        "--no-live-exec",
        action="store_true",
        help="Skip invoking local host binaries (dry-run matrix shape check)",
    )
    parser.add_argument(
        "--diff-against",
        type=Path,
        help="Optional prior capability profile JSON path to compute Capability Delta",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI 入口：运行只读能力探测并在发现不变量违规时返回非零退出码。"""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    args = _parse_args(argv)
    requested_hosts = [item.strip() for item in args.hosts.split(",") if item.strip()]
    if not requested_hosts:
        print("Error: --hosts must specify at least one host", file=sys.stderr)
        return 2
    try:
        report = probe_hosts(
            hosts=requested_hosts,
            workspace=args.workspace,
            no_live_exec=args.no_live_exec,
        )
        if args.diff_against:
            previous_payload = json.loads(args.diff_against.read_text(encoding="utf-8"))
            if not isinstance(previous_payload, Mapping):
                raise ValueError("--diff-against JSON root must be an object")
            report["capabilityDelta"] = compute_capability_delta(previous_payload, report)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    indent = 2 if args.pretty else None
    serialized = json.dumps(report, ensure_ascii=False, indent=indent) + "\n"

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(serialized, encoding="utf-8")

    if args.json or not args.output:
        sys.stdout.write(serialized)

    return 0 if not report["invariantViolations"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
