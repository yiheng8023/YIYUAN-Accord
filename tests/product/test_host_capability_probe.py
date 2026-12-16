"""六维宿主能力探针（EXP-2）的跨平台零跳过单元测试。"""

from __future__ import annotations

import copy
import json
import ntpath
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import probe_host_capabilities as probe


ROOT = Path(__file__).resolve().parents[2]

_CODEX_HELP = """Codex CLI

Usage: codex [OPTIONS] [PROMPT]

Commands:
  agents            Open the agent command center
  mcp               Manage external MCP servers for Codex
  plugin            Manage Codex plugins
  app-server        [experimental] Run the app server
  remote-control    [experimental] Manage remote control daemon
  sandbox           Run commands within a Codex-provided sandbox
  resume            Resume a previous interactive session
  fork              Fork a previous interactive session
  migrate-rollouts  Inspect or migrate legacy local sessions

Options:
  -c, --config <key=value>              Override ~/.codex/config.toml
  -s, --sandbox <SANDBOX_MODE>          Select sandbox mode
  -a, --ask-for-approval <POLICY>       Approval policy
      --dangerously-bypass-approvals-and-sandbox
      --dangerously-bypass-hook-trust
"""

_CODEX_MCP_HELP = """Commands:
  list
  add
"""

_CODEX_PLUGIN_HELP = """Commands:
  add
  list
  marketplace
  remove
"""

_CLAUDE_HELP = """Usage: claude [options] [command] [prompt]

Options:
  --allow-dangerously-skip-permissions  Allow bypassing checks
  --allowedTools, --allowed-tools <tools...>
  --append-system-prompt <prompt>       Append system prompt
  --autocompact <auto|tokens>
  --bare                                Skip hooks, LSP, CLAUDE.md discovery
  --bg, --background
  -c, --continue
  --dangerously-skip-permissions
  --mcp-config <configs...>
  --permission-mode <mode>
  --plugin-dir <paths...>
  --print                               Use with --output-format=stream-json
  --remote-control [name]
  --resume [value]

Commands:
  agents [options]                      Manage background agents
  mcp                                   Configure and manage MCP servers
  plugin|plugins                        Manage Claude Code plugins
"""

_AGY_146_HELP = """Usage of agy.EXE:
  --agent                         Agent for the current CLI session
  --continue                      Continue the most recent conversation
  --conversation                  Resume a previous conversation by ID
  --dangerously-skip-permissions  Auto-approve all permission requests
  --disable-slash-commands        Disable slash command and skill expansion
  --json-schema                   Enforce structured output
  --mode                          Set agent execution mode
  --output-format                 Output format (text, json, stream-json)
  --remote-control                Create remote connection
  --sandbox                       Run in sandbox

Available subcommands:
  agent           List available agents
  agents          List available agents
  mcp             Manage MCP servers
  plugin          Manage plugins
  remote-control  Manage remote-control daemon
"""

_AGY_1520_HELP = _AGY_146_HELP + """  --remote-agent                  Use remote agents
  --resume                        Alias for --conversation
  --settings                      Session-only settings override
  acp                             Agent Client Protocol
"""

_AGY_PLUGIN_HELP = """Commands:
  list [--json]
  import [source]
  install <target>
  validate [path] [--strict] [--json]
"""

_AGY_MCP_HELP = """Available subcommands:
  add
  remove
  list
"""

_PI_HELP = """pi - AI coding assistant

Commands:
  pi install <source> [-l]     Install extension source
  pi list                      List installed extensions
  pi mcp <command>             Manage MCP servers

Options:
  --system-prompt <text>         System prompt
  --append-system-prompt <text>  Append text
  --mode <mode>                  Output mode: text, json, or rpc
  --continue, -c                 Continue session
  --resume, -r                   Pick a session
  --session <path|id>            Open session
  --fork <path|id>               Fork session
  --session-dir <dir>            Session storage directory
  --tools, -t <tools>            Tool allowlist
  --exclude-tools, -xt <tools>   Tool denylist
  --extension, -e <path>         Load an extension
  --skill <path>                 Load a skill
  --no-context-files, -nc        Disable AGENTS.md and CLAUDE.md discovery
  --approve, -a                  Trust project-local files
"""

_DSH_HELP = """Usage: dsh [--profile] <name> [options] [app-args...]
       dsh plugin --profile <name> <pnpm-args...>

Options:
  -V, --version                  output version
  --profile <name>
  --patch <path>
  --dump-config-schema
  --dump-default-config

Examples:
  dsh tui --resume <session>
  dsh plugin --profile tui add <package>
"""

_DSH_PLUGIN_HELP = """Options:
  --profile <name>  the profile whose plugins to manage
"""

_DSH_DUMP_CONFIG = """
- id: agent-instructions
  name: '@deepseek-ai/dsh-agent-instructions'
- id: skill-filesystem
  name: '@deepseek-ai/dsh-skill-filesystem'
- id: tool-skill
  name: '@deepseek-ai/dsh-tool-skill'
- id: plugin-market
  name: '@deepseek-ai/dsh-plugin-market/tools'
- id: mcp-manager
  name: '@deepseek-ai/dsh-mcp-manager'
- id: typert-gateway
  name: '@deepseek-ai/dsh-api-gateway'
- id: sandbox
  name: '@deepseek-ai/dsh-sandbox-local'
- id: approval
  name: '@deepseek-ai/dsh-user-approval'
- id: permission
  name: '@deepseek-ai/dsh-permission-presets'
- id: session-persistence
  name: '@deepseek-ai/dsh-session-persistence-jsonl'
- id: compaction-basic
  name: '@deepseek-ai/dsh-compaction-basic'
- id: subagent
  name: '@deepseek-ai/dsh-subagent'
- id: agent-team
  name: '@deepseek-ai/dsh-agent-team'
"""


def _ok(text: str) -> probe.CommandResult:
    return probe.CommandResult(ok=True, returncode=0, text=text, error=None)


class HostCapabilityProbeTests(unittest.TestCase):
    @staticmethod
    def dsh(web, headless):
        def run(args, env, timeout):
            if args[-1] != "--dump-default-config":
                return _ok("")
            return web if args[2] == "web" else headless
        return probe._probe_dsh("dsh", (), {}, {}, run)

    def test_dsh_declarations_stay_with_the_reporting_profile(self):
        web = _ok("""- id: tool
  name: '@deepseek-ai/dsh-tool-skill'
  disabled: true
  presets:
    - id: tool
      name: '@deepseek-ai/dsh-tool-skill'
- id: manager
  name: '@deepseek-ai/dsh-mcp-resources'
# name: '@deepseek-ai/dsh-mcp-manager'
""")
        failure = probe.CommandResult(False, 1, "- id: fail\n  name: @deepseek-ai/dsh-mcp-manager")
        for result in (failure, _ok("unknown format")):
            host = self.dsh(web, result)
            profiles = host["probeDiagnostics"]["defaultProfileDeclarations"]
            self.assertIsNone(profiles["headless"])
            self.assertEqual(profiles["web"]["skillToolDiscovery.skillToolPlugin"], "disabled+nested")
            dims = host["dimensions"]
            self.assertEqual(dims["skillToolDiscovery"]["capabilities"]["skillToolPlugin"], probe.STATUS_UNKNOWN)
            mcp = dims["openProtocols"]["capabilities"]
            self.assertEqual(mcp["mcpManagerPlugin"], probe.STATUS_UNKNOWN)
            self.assertEqual(mcp["mcpResourcesPlugin"], probe.STATUS_SUPPORTED)

    def test_dsh_reads_only_package_fields_and_preserves_conditions(self):
        dump = _ok("""- id: first
  name: '@deepseek-ai/dsh-tool-skill'
  config:
    - id: nested
      name: '@deepseek-ai/dsh-skill-filesystem'
  disabled: true
- id: second
  name: '@deepseek-ai/dsh-user-approval'
  disabled: !!js "!ctx"
- id: third
  name: '@deepseek-ai/dsh-webhook-display'
""")
        host = self.dsh(dump, dump)
        marks = host["probeDiagnostics"]["defaultProfileDeclarations"]["web"]
        self.assertEqual(marks["skillToolDiscovery.skillToolPlugin"], "disabled")
        self.assertEqual(marks["permissionAndLocks.userApprovalPlugin"], "conditional")
        self.assertNotEqual(host["dimensions"]["lifecycleHooks"]["capabilities"]["shellHooks"], probe.STATUS_SUPPORTED)

    def test_dsh_profile_change_triggers_recheck_even_when_union_is_unchanged(self):
        from scripts.accord_bench_seed import evaluate_upgrade_recheck_plan

        def report(text):
            return {"hosts": [self.dsh(_ok(text), _ok(_DSH_DUMP_CONFIG))]}

        before = report(_DSH_DUMP_CONFIG)
        other = report("- id: another\n  name: @deepseek-ai/other")
        self.assertEqual(before["hosts"][0]["dimensions"]["skillToolDiscovery"],
                         other["hosts"][0]["dimensions"]["skillToolDiscovery"])
        delta = probe.compute_capability_delta(before, other)
        host = delta["hosts"]["dsh"]
        self.assertFalse(host["capabilitiesRemoved"])
        key = "defaultProfile.web.skillToolDiscovery.skillToolPlugin"
        self.assertEqual(host["capabilitiesChanged"][key]["to"], probe.STATUS_NOT_OBSERVED)
        self.assertEqual(len(evaluate_upgrade_recheck_plan(delta)["recommendedSeedTasks"]), 4)
        lost = probe.compute_capability_delta(other, report(""))
        self.assertEqual(lost["hosts"]["dsh"]["capabilitiesChanged"]["defaultProfile.web.observation"]["to"],
                         probe.STATUS_UNKNOWN)

    def test_five_host_matrix_and_zero_false_positives_under_simulation(self):
        primary_bins = {
            r"C:\fake-bin\codex.CMD",
            r"C:\fake-bin\claude.CMD",
            r"C:\fake-bin\agy.exe",
            r"C:\fake-alt\agy.exe",
            r"C:\fake-bin\pi.CMD",
            r"C:\fake-bin\dsh.CMD",
        }
        seen_envs: list[dict[str, str]] = []

        def fake_runner(argv, env, timeout):
            seen_envs.append(dict(env))
            exe = ntpath.basename(argv[0]).lower()
            sub = tuple(argv[1:])
            if exe.startswith("codex"):
                if sub == ("--version",):
                    return _ok("codex-cli 0.172.0")
                if sub == ("--help",):
                    return _ok(_CODEX_HELP)
                if sub == ("mcp", "--help"):
                    return _ok(_CODEX_MCP_HELP)
                if sub == ("plugin", "--help"):
                    return _ok(_CODEX_PLUGIN_HELP)
            if exe.startswith("claude"):
                if sub == ("--version",):
                    return _ok("2.1.332 (Claude Code)")
                if sub == ("--help",):
                    return _ok(_CLAUDE_HELP)
            if exe.startswith("agy"):
                is_alt = "fake-alt" in argv[0]
                if sub == ("--version",):
                    return _ok("1.5.20" if is_alt else "1.4.6")
                if sub == ("--help",):
                    return _ok(_AGY_1520_HELP if is_alt else _AGY_146_HELP)
                if sub == ("plugin", "--help"):
                    return _ok(_AGY_PLUGIN_HELP)
                if sub == ("mcp", "--help"):
                    return _ok(_AGY_MCP_HELP)
            if exe.startswith("pi"):
                if sub == ("--version",):
                    return _ok("1.7.0")
                if sub == ("--help",):
                    return _ok(_PI_HELP)
            if exe.startswith("dsh"):
                if sub == ("--version",):
                    return _ok("0.2.2-rc.5")
                if sub == ("--help",):
                    return _ok(_DSH_HELP)
                if sub == ("plugin", "--help"):
                    return _ok(_DSH_PLUGIN_HELP)
                if sub in (("--profile", "web", "--dump-default-config"), ("--profile", "headless", "--dump-default-config")):
                    return _ok(_DSH_DUMP_CONFIG)
            return probe.CommandResult(ok=False, returncode=1, text="", error="unexpected_call")

        fake_base_env = {
            "PATH": r"C:\fake-bin",
            "PATHEXT": ".COM;.EXE;.BAT;.CMD",
            "PI_CODING_AGENT_DIR": r"C:\Users\real\.pi\agent",
            "DSH_HOME": r"C:\Users\real\.dsh",
            "_ACCORD_DISABLE_WHICH_FALLBACK": "1",
        }
        report = probe.probe_hosts(
            workspace=ROOT,
            runner=fake_runner,
            base_env=fake_base_env,
            extra_candidates_by_host={"agy": [r"C:\fake-alt\agy.exe"]},
            os_name="nt",
            path_exists=lambda p: p in primary_bins,
        )

        self.assertEqual(report["schema"], probe.SCHEMA_VERSION)
        self.assertEqual(report["invariantViolations"], [])
        by_id = {host["id"]: host for host in report["hosts"]}
        self.assertEqual(set(by_id.keys()), {"codex", "claude", "agy", "pi", "dsh"})

        # 确认每个宿主都识别到正确版本且隔离环境变量生效并事后清除
        self.assertEqual(by_id["codex"]["version"], "0.172.0")
        self.assertEqual(by_id["claude"]["version"], "2.1.332")
        self.assertEqual(by_id["agy"]["version"], "1.4.6")
        self.assertEqual(by_id["pi"]["version"], "1.7.0")
        self.assertEqual(by_id["dsh"]["version"], "0.2.2-rc.5")

        # 校验 agy 1.4.6 的零误报与 PATH 遮蔽检测（绝不把 1.5.20 的 --resume 算给 1.4.6）
        agy = by_id["agy"]
        self.assertTrue(agy["pathShadowingDetected"])
        self.assertEqual(agy["alternateBinaries"][0]["version"], "1.5.20")
        self.assertEqual(agy["dimensions"]["openProtocols"]["capabilities"]["acpSubcommand"], probe.STATUS_NOT_OBSERVED)
        self.assertEqual(agy["dimensions"]["nativeContinuity"]["capabilities"]["resumeFlag"], probe.STATUS_NOT_OBSERVED)
        self.assertEqual(agy["dimensions"]["lifecycleHooks"]["status"], probe.STATUS_NOT_OBSERVED)
        self.assertEqual(agy["dimensions"]["permissionAndLocks"]["capabilities"]["desktopConfigJsonLock"], probe.STATUS_LOCKED)
        self.assertIn("desktop_config_json_lock", agy["automationTiers"]["R2"])
        self.assertNotIn("desktop_config_json_lock", agy["automationTiers"]["R0"])
        self.assertNotIn("desktop_config_json_lock", agy["automationTiers"]["R1"])

        # 校验 dsh 识别插件栈与壳钩子区别，不把 Cordis patch 混为 shell hook
        dsh = by_id["dsh"]
        self.assertEqual(dsh["dimensions"]["lifecycleHooks"]["capabilities"]["shellHooks"], probe.STATUS_NOT_OBSERVED)
        self.assertEqual(dsh["dimensions"]["lifecycleHooks"]["capabilities"]["cordisPatchOverlay"], probe.STATUS_SUPPORTED)
        self.assertEqual(dsh["dimensions"]["openProtocols"]["capabilities"]["acpSupport"], probe.STATUS_NOT_OBSERVED)
        self.assertEqual(dsh["dimensions"]["openProtocols"]["capabilities"]["mcpManagerPlugin"], probe.STATUS_SUPPORTED)

        # 校验隔离目录被覆写且退出后临时目录自动删除
        self.assertTrue(seen_envs)
        isolated_roots = {Path(env["PI_CODING_AGENT_DIR"]).parent for env in seen_envs}
        for env in seen_envs:
            self.assertEqual(env["PI_OFFLINE"], "1")
            self.assertNotEqual(env["PI_CODING_AGENT_DIR"], r"C:\Users\real\.pi\agent")
            self.assertNotEqual(env["DSH_HOME"], r"C:\Users\real\.dsh")
            for var_name in probe.ISOLATION_ENV_SUBDIRS:
                self.assertIn(var_name, env)
        for iso_dir in isolated_roots:
            self.assertFalse(iso_dir.exists())

    def test_uninstalled_and_failing_hosts_fail_closed_to_unknown(self):
        # 场景 A：空 PATH -> 所有宿主未安装且全部维度为 unknown
        empty_report = probe.probe_hosts(
            workspace=ROOT,
            base_env={"PATH": "", "_ACCORD_DISABLE_WHICH_FALLBACK": "1"},
            os_name="posix",
            path_exists=lambda _p: False,
        )
        self.assertEqual(empty_report["invariantViolations"], [])
        for host in empty_report["hosts"]:
            self.assertFalse(host["installed"])
            self.assertEqual(host["automationTiers"]["R1"], [])
            for dim in host["dimensions"].values():
                self.assertEqual(dim["status"], probe.STATUS_UNKNOWN)

        # 场景 B：已找到二进制但命令返回非零/超时 -> 降级 unknown，禁止假阳性
        def failing_runner(_argv, _env, _timeout):
            return probe.CommandResult(ok=False, returncode=1, text="TimeoutExpired: simulated", error="TimeoutExpired")

        fail_report = probe.probe_hosts(
            hosts=("agy", "pi"),
            workspace=ROOT,
            runner=failing_runner,
            base_env={"PATH": "/fake/bin", "_ACCORD_DISABLE_WHICH_FALLBACK": "1"},
            os_name="posix",
            path_exists=lambda p: p in {"/fake/bin/agy", "/fake/bin/pi"},
        )
        self.assertEqual(fail_report["invariantViolations"], [])
        for host in fail_report["hosts"]:
            self.assertTrue(host["installed"])
            self.assertIsNone(host["version"])
            self.assertTrue(host["probeDiagnostics"]["errors"])
            for dim_name in ("instructionEntry", "skillToolDiscovery", "lifecycleHooks", "openProtocols", "nativeContinuity"):
                self.assertEqual(host["dimensions"][dim_name]["status"], probe.STATUS_UNKNOWN)

    def test_invariant_auditor_rejects_locked_leak_and_uninstalled_supported(self):
        clean = probe.probe_hosts(hosts=("agy", "pi"), workspace=ROOT, no_live_exec=True)
        self.assertEqual(clean["invariantViolations"], [])

        tampered_uninstalled = copy.deepcopy(clean)
        tampered_uninstalled["hosts"][0]["dimensions"]["openProtocols"]["status"] = probe.STATUS_SUPPORTED
        violations_a = probe.audit_report_invariants(tampered_uninstalled)
        self.assertTrue(any("uninstalled host reported supported" in msg for msg in violations_a))

        tampered_leak = copy.deepcopy(clean)
        tampered_leak["hosts"][0]["installed"] = True
        tampered_leak["hosts"][0]["lockedBoundaries"] = [
            {"id": "desktop_config_json_lock", "status": probe.STATUS_LOCKED, "tier": "R2", "reason": "lock"}
        ]
        tampered_leak["hosts"][0]["automationTiers"] = {"R0": ["desktop_config_json_lock"], "R1": [], "R2": []}
        violations_b = probe.audit_report_invariants(tampered_leak)
        self.assertTrue(any("leaked into R0/R1" in msg for msg in violations_b))

    def test_cli_no_live_exec_outputs_valid_json_without_writing_home(self):
        with tempfile.TemporaryDirectory(prefix="accord-probe-cli-") as tmp:
            out_file = Path(tmp) / "probe-out.json"
            completed = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts" / "probe_host_capabilities.py"),
                    "--hosts",
                    "agy,pi,dsh",
                    "--workspace",
                    str(ROOT),
                    "--output",
                    str(out_file),
                    "--json",
                    "--no-live-exec",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
                timeout=15,
            )
            payload = json.loads(completed.stdout)
            self.assertEqual(payload["schema"], probe.SCHEMA_VERSION)
            self.assertEqual(payload["invariantViolations"], [])
            self.assertEqual([h["id"] for h in payload["hosts"]], ["agy", "pi", "dsh"])
            self.assertTrue(out_file.is_file())
            self.assertEqual(json.loads(out_file.read_text(encoding="utf-8"))["schema"], probe.SCHEMA_VERSION)

    def test_degradation_tiers_settings_flag_and_capability_delta(self):
        # 校验 agy --settings 会话级能力识别、三层优雅降级及 Capability Delta 增量差分
        primary_146 = {r"C:\fake-bin\agy.exe"}
        primary_1520 = {r"C:\fake-alt\agy.exe"}

        def make_runner(agy_help: str, agy_ver: str):
            def _runner(argv, _env, _timeout):
                exe = ntpath.basename(argv[0]).lower()
                if exe == "agy.exe":
                    if argv[1:] == ["--version"]:
                        return probe.CommandResult(ok=True, returncode=0, text=agy_ver)
                    if argv[1:] == ["--help"]:
                        return probe.CommandResult(ok=True, returncode=0, text=agy_help)
                    if argv[1:] == ["plugin", "--help"]:
                        return probe.CommandResult(ok=True, returncode=0, text=_AGY_PLUGIN_HELP)
                    if argv[1:] == ["mcp", "--help"]:
                        return probe.CommandResult(ok=True, returncode=0, text=_AGY_MCP_HELP)
                return probe.CommandResult(ok=False, returncode=1, text="")
            return _runner

        base_env = {"PATH": r"C:\fake-bin", "_ACCORD_DISABLE_WHICH_FALLBACK": "1"}
        report_old = probe.probe_hosts(
            hosts=("agy", "pi"),
            workspace=ROOT,
            runner=make_runner(_AGY_146_HELP, "1.4.6"),
            base_env=base_env,
            os_name="nt",
            path_exists=lambda p: p in primary_146,
        )
        old_by_id = {h["id"]: h for h in report_old["hosts"]}
        self.assertEqual(old_by_id["agy"]["dimensions"]["instructionEntry"]["capabilities"]["settingsFlag"], probe.STATUS_NOT_OBSERVED)
        self.assertEqual(old_by_id["agy"]["degradationTier"]["tier"], "tier_1_open_protocol")
        self.assertEqual(old_by_id["pi"]["degradationTier"]["tier"], "tier_0_universal_floor")

        report_new = probe.probe_hosts(
            hosts=("agy", "pi"),
            workspace=ROOT,
            runner=make_runner(_AGY_1520_HELP, "1.5.20"),
            base_env={"PATH": r"C:\fake-alt", "_ACCORD_DISABLE_WHICH_FALLBACK": "1"},
            os_name="nt",
            path_exists=lambda p: p in primary_1520,
        )
        new_by_id = {h["id"]: h for h in report_new["hosts"]}
        self.assertEqual(new_by_id["agy"]["dimensions"]["instructionEntry"]["capabilities"]["settingsFlag"], probe.STATUS_SUPPORTED)
        self.assertEqual(new_by_id["agy"]["dimensions"]["openProtocols"]["capabilities"]["acpSubcommand"], probe.STATUS_SUPPORTED)
        self.assertEqual(new_by_id["agy"]["degradationTier"]["tier"], "tier_2_native_acceleration")

        # 无变化自比应关闭 recheck
        noop_delta = probe.compute_capability_delta(report_new, report_new)
        self.assertFalse(noop_delta["requiresReevaluation"])
        self.assertEqual(noop_delta["changedHosts"], [])

        # 升级差分应精确捕获版本、降级层级跃迁与能力变化
        delta = probe.compute_capability_delta(report_old, report_new)
        self.assertTrue(delta["requiresReevaluation"])
        self.assertEqual(delta["changedHosts"], ["agy"])
        agy_delta = delta["hosts"]["agy"]
        self.assertEqual(agy_delta["versionChanged"], {"from": "1.4.6", "to": "1.5.20"})
        self.assertEqual(agy_delta["degradationTierChanged"], {"from": "tier_1_open_protocol", "to": "tier_2_native_acceleration"})
        self.assertEqual(
            agy_delta["capabilitiesChanged"]["instructionEntry.settingsFlag"],
            {"from": probe.STATUS_NOT_OBSERVED, "to": probe.STATUS_SUPPORTED},
        )
        self.assertEqual(
            agy_delta["capabilitiesChanged"]["openProtocols.acpSubcommand"],
            {"from": probe.STATUS_NOT_OBSERVED, "to": probe.STATUS_SUPPORTED},
        )

    def test_cli_diff_against_under_forced_cp1252_stdout(self):
        with tempfile.TemporaryDirectory(prefix="accord-probe-delta-") as tmp:
            tmp_dir = Path(tmp)
            prev_file = tmp_dir / "prev.json"
            prev_payload = probe.probe_hosts(hosts=("agy", "pi"), workspace=ROOT, no_live_exec=True)
            prev_file.write_text(json.dumps(prev_payload, ensure_ascii=False), encoding="utf-8")

            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "cp1252"
            env["PYTHONUTF8"] = "0"

            completed = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts" / "probe_host_capabilities.py"),
                    "--hosts",
                    "agy,pi",
                    "--workspace",
                    str(ROOT),
                    "--diff-against",
                    str(prev_file),
                    "--json",
                    "--no-live-exec",
                ],
                capture_output=True,
                env=env,
                check=True,
                timeout=15,
            )
            payload = json.loads(completed.stdout.decode("utf-8"))
            self.assertIn("capabilityDelta", payload)
            self.assertFalse(payload["capabilityDelta"]["requiresReevaluation"])
            self.assertEqual(payload["hosts"][0]["degradationTier"]["tier"], "tier_0_universal_floor")

    def test_narrowed_and_widened_probe_scopes_avoid_false_uninstall_or_install(self):
        # 宽作用域 (codex, agy) 与窄作用域 (codex) 互比时，未列入的宿主必须标为未观测，绝不误报卸载或新装
        wide = probe.probe_hosts(hosts=("codex", "agy"), workspace=ROOT, no_live_exec=True)
        narrow = probe.probe_hosts(hosts=("codex",), workspace=ROOT, no_live_exec=True)

        self.assertEqual(wide["probedHosts"], ["codex", "agy"])
        self.assertEqual(narrow["probedHosts"], ["codex"])

        narrowed_delta = probe.compute_capability_delta(wide, narrow)
        self.assertFalse(narrowed_delta["requiresReevaluation"])
        self.assertEqual(narrowed_delta["changedHosts"], [])
        self.assertEqual(narrowed_delta["hosts"]["codex"]["observationState"], "observed_in_both_scopes")
        self.assertEqual(narrowed_delta["hosts"]["agy"]["observationState"], "not_observed_in_current_scope")
        self.assertFalse(narrowed_delta["hosts"]["agy"]["installedChanged"])
        self.assertFalse(narrowed_delta["hosts"]["agy"]["requiresReevaluation"])

        widened_delta = probe.compute_capability_delta(narrow, wide)
        self.assertFalse(widened_delta["requiresReevaluation"])
        self.assertEqual(widened_delta["changedHosts"], [])
        self.assertEqual(widened_delta["hosts"]["agy"]["observationState"], "not_observed_in_previous_scope")
        self.assertFalse(widened_delta["hosts"]["agy"]["installedChanged"])
        self.assertFalse(widened_delta["hosts"]["agy"]["requiresReevaluation"])

    def test_capability_removal_in_both_scopes_triggers_reevaluation(self):
        # 同一宿主在两次观测中真实移除能力键（如 nativeContinuity.resumeFlag）时，必须如实记入 capabilitiesRemoved
        prev = probe.probe_hosts(hosts=("codex",), workspace=ROOT, no_live_exec=True)
        curr = json.loads(json.dumps(prev))
        prev["hosts"][0]["dimensions"]["nativeContinuity"]["capabilities"]["resumeFlag"] = probe.STATUS_SUPPORTED
        curr["hosts"][0]["dimensions"]["nativeContinuity"]["capabilities"].pop("resumeFlag", None)

        delta = probe.compute_capability_delta(prev, curr)
        self.assertTrue(delta["requiresReevaluation"])
        self.assertEqual(delta["changedHosts"], ["codex"])
        self.assertEqual(delta["hosts"]["codex"]["observationState"], "observed_in_both_scopes")
        self.assertIn("nativeContinuity.resumeFlag", delta["hosts"]["codex"]["capabilitiesRemoved"])
