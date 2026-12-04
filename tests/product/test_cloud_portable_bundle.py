"""测试云端便携包构建、幂等非破坏装配、暂存区守卫（含部分暂存）、以及盲审包原文保留。"""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import accord_cloud_guard as guard
from scripts import build_cloud_portable_bundle as builder


ROOT = Path(__file__).resolve().parents[2]


class CloudPortableBundleTests(unittest.TestCase):
    def _git(self, cwd: Path, *args: str, check: bool = True, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(["git", *args], cwd=cwd, check=check, capture_output=True, env=env)

    def _init_repo(self, path: Path, *cfg: tuple[str, str]) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self._git(path, "init")
        for k, v in (("user.name", "Accord Test"), ("user.email", "accord-test@example.com"), *cfg):
            self._git(path, "config", k, v)

    def _patch_bundle(self, src: Path, dst: Path, rel: str, data: bytes) -> None:
        shutil.copytree(src, dst)
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        mf = dst / "manifest.json"
        m = json.loads(mf.read_text(encoding="utf-8"))
        m["files"][rel] = sha256(data).hexdigest()
        mf.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def test_build_cloud_bundle_embeds_meta_guidance_links_notices_and_claude_skills(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-build-") as tmp:
            out_dir = Path(tmp) / "cloud-bundle"
            summary = builder.build(out_dir, include_claude_md=True)

            agents_bytes = (out_dir / "AGENTS.md").read_bytes()
            agents_text = agents_bytes.decode("utf-8")
            meta_bytes = (ROOT / "product" / "skill-sources" / "meta-guidance.md").read_bytes().replace(b"\r\n", b"\n")
            meta_text = meta_bytes.decode("utf-8").strip()

            self.assertLess(len(agents_bytes), builder.MAX_AGENTS_MD_BYTES)
            self.assertIn(meta_text, agents_text)
            self.assertIn(".agents/skills/deliver-demand-driven-outcome/references/meta-guidance.zh-CN.md", agents_text)
            self.assertIn("Installing bundle files does not install a Git hook, wire CI, or execute checks", agents_text)
            self.assertIn("no mid-turn `PreToolUse` interception is active", agents_text)
            setup_text = (out_dir / "tools" / "setup-accord-cloud.sh").read_text(encoding="utf-8")
            self.assertIn("setup checks the working tree only when the anchor exists", setup_text)
            self.assertEqual(summary["manifest"]["metaGuidanceSha256"], sha256(meta_bytes).hexdigest())
            self.assertTrue((out_dir / ".accord" / "LICENSE").is_file())
            self.assertTrue((out_dir / ".accord" / "NOTICE").is_file())

            expected_skills = (
                "deliver-demand-driven-outcome",
                "coordinate-capabilities",
                "maintain-task-continuity",
                "manage-plugin-lifecycle",
                "verify-and-close-outcome",
            )
            for prefix in (".agents/skills", ".claude/skills"):
                self.assertTrue((out_dir / prefix / "coordinate-capabilities" / "references" / "native-capabilities.md").is_file())
                for name in expected_skills:
                    skill_path = out_dir / prefix / name / "SKILL.md"
                    self.assertTrue(skill_path.is_file(), f"Missing skill {prefix}/{name}")
                    skill_text = skill_path.read_text(encoding="utf-8")
                    self.assertTrue(skill_text.startswith(f"---\nname: {name}\n"))
                    self.assertNotIn("{{setup_mechanism}}", skill_text)

            claude_text = (out_dir / "CLAUDE.md").read_text(encoding="utf-8")
            self.assertTrue(claude_text.startswith("@AGENTS.md\n"))
            self.assertNotIn("Core proposition:", claude_text)

            with self.assertRaises(FileExistsError):
                builder.build(out_dir)

    def test_apply_checks_manifest_preserves_conflicts_and_converges_idempotently(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-apply-") as tmp:
            tmp_dir = Path(tmp)
            bundle_dir = tmp_dir / "bundle"
            builder.build(bundle_dir, include_claude_md=True)

            # 1) 已有团队 AGENTS.md + 自定义 AGENTS.accord.md 或 setup 脚本时，写入前即整批拒覆盖（零落盘写入）
            ws_conflict = tmp_dir / "ws-conflict"
            ws_conflict.mkdir()
            (ws_conflict / "AGENTS.md").write_bytes(b"# Team AGENTS\n")
            custom_accord_agents = b"# Existing AGENTS.accord.md\nDo not touch.\n"
            (ws_conflict / "AGENTS.accord.md").write_bytes(custom_accord_agents)
            custom_setup = b"#!/usr/bin/env sh\necho team setup\n"
            (ws_conflict / "tools").mkdir()
            (ws_conflict / "tools" / "setup-accord-cloud.sh").write_bytes(custom_setup)

            with self.assertRaises(FileExistsError) as ctx:
                builder.apply_to_workspace(bundle_dir, ws_conflict)
            self.assertIn("AGENTS.accord.md", str(ctx.exception))
            self.assertIn("tools/setup-accord-cloud.sh", str(ctx.exception))
            self.assertEqual((ws_conflict / "AGENTS.accord.md").read_bytes(), custom_accord_agents)
            self.assertEqual((ws_conflict / "tools" / "setup-accord-cloud.sh").read_bytes(), custom_setup)
            self.assertFalse((ws_conflict / ".agents").exists())
            self.assertFalse((ws_conflict / "CLAUDE.md").exists())

            # 2) 有团队 AGENTS.md 且已有个人 CLAUDE.md 时：保留两者，写入 AGENTS.accord.md，并返回 recommendedInclude
            ws_team = tmp_dir / "ws-team"
            ws_team.mkdir()
            team_agents = b"# Team Rules\nPreserve verbatim.\n"
            team_claude = b"# Team CLAUDE.md\nPreserve verbatim.\n"
            (ws_team / "AGENTS.md").write_bytes(team_agents)
            (ws_team / "CLAUDE.md").write_bytes(team_claude)

            res_team_1 = builder.apply_to_workspace(bundle_dir, ws_team)
            self.assertEqual(res_team_1["status"], "preserved_existing_user_agents_md")
            self.assertEqual(res_team_1["entryFile"], "AGENTS.accord.md")
            self.assertEqual(res_team_1["claudeWiring"], {"status": "preserved_existing_claude_md", "recommendedInclude": "@AGENTS.accord.md"})
            self.assertEqual((ws_team / "AGENTS.md").read_bytes(), team_agents)
            self.assertEqual((ws_team / "CLAUDE.md").read_bytes(), team_claude)
            self.assertTrue((ws_team / "AGENTS.accord.md").is_file())
            self.assertTrue((ws_team / ".accord" / "NOTICE").is_file())
            self.assertTrue((ws_team / ".claude" / "skills" / "coordinate-capabilities" / "SKILL.md").is_file())

            # 3) 空仓第一次与第二次同版本 apply 幂等收敛到同一个 AGENTS.md 入口，不产生第二个入口
            ws_fresh = tmp_dir / "ws-fresh"
            res_fresh_1 = builder.apply_to_workspace(bundle_dir, ws_fresh)
            self.assertEqual(res_fresh_1["status"], "installed_agents_md")
            self.assertEqual(res_fresh_1["entryFile"], "AGENTS.md")
            self.assertEqual(res_fresh_1["claudeWiring"], {"status": "wired", "target": "@AGENTS.md"})
            self.assertTrue(res_fresh_1["filesInstalled"])
            self.assertFalse(res_fresh_1["hookInstalled"])
            self.assertFalse(res_fresh_1["ciWired"])
            self.assertFalse(res_fresh_1["guardExecuted"])

            res_fresh_2 = builder.apply_to_workspace(bundle_dir, ws_fresh)
            self.assertEqual(res_fresh_2["status"], "already_up_to_date")
            self.assertEqual(res_fresh_2["entryFile"], "AGENTS.md")
            self.assertEqual(res_fresh_2["writtenFiles"], [])
            self.assertFalse((ws_fresh / "AGENTS.accord.md").exists())

            # 4) manifest 完整性遭破坏时，装配失败关闭
            (bundle_dir / "tools" / "setup-accord-cloud.sh").write_bytes(b"tampered\n")
            with self.assertRaises(ValueError):
                builder.apply_to_workspace(bundle_dir, tmp_dir / "ws-bad-bundle")

    def test_cloud_guard_validates_schema_and_blocks_on_recorded_effect_mismatch(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-guard-") as tmp:
            tmp_dir = Path(tmp)
            ws = tmp_dir / "ws"
            ws.mkdir()
            protected = ws / "config" / "protected.json"
            protected.parent.mkdir(parents=True)
            original_protected = b'{"releaseGate": "frozen"}\n'
            protected.write_bytes(original_protected)
            deliverable = ws / "deliverable.md"
            original_deliverable = b"# Initial Deliverable\n"
            deliverable.write_bytes(original_deliverable)
            outside = tmp_dir / "outside-secret.txt"
            outside.write_bytes(b"secret\n")

            anchor_file = ws / ".accord" / "cloud-anchor.json"
            anchor = guard.init_anchor(
                ws,
                task_id="cloud-task-01",
                goal="受保护目标与已登记产物必须同时纳入生效校验",
                protected_paths=["./config/protected.json"],
                pause_markers=["PAUSE-CLOUD-01"],
                output_path=anchor_file,
            )
            self.assertEqual(len(anchor_file.read_bytes()), anchor["anchorBytes"])
            self.assertLess(anchor["anchorBytes"], guard.MAX_ANCHOR_BYTES)
            # 相对 anchor_path 须与 verify-guard 一致按 workspace 解析，而非依赖调用方 cwd
            orig_cwd = os.getcwd()
            try:
                os.chdir(tmp_dir)
                guard.record_effect(ws, ".accord/cloud-anchor.json", effect_id="eff-01", target_path="deliverable.md")
            finally:
                os.chdir(orig_cwd)

            script = str(ROOT / "scripts" / "accord_cloud_guard.py")
            ok_proc = subprocess.run(
                [sys.executable, "-B", script, "verify-guard", "--workspace", str(ws), "--anchor", str(anchor_file)],
                capture_output=True,
            )
            self.assertEqual(ok_proc.returncode, 0)
            ok_json = json.loads(ok_proc.stdout.decode("utf-8"))
            self.assertTrue(ok_json["valid"])
            self.assertTrue(ok_json["guardExecuted"])

            # 非 Git 目录下执行 --mode staged 须明确报告 Git 读取失败，而非静默当作缺失
            with self.assertRaises(OSError):
                guard.verify_guard(ws, anchor_file, mode="staged", anchor_source="working-tree")

            # 已登记产物漂移或删除即使 protectedTargets 完好也必须返回 valid=False 与退出码 2
            deliverable.write_bytes(b"# Modified Deliverable\n")
            eff_drift_proc = subprocess.run(
                [sys.executable, "-B", script, "verify-guard", "--workspace", str(ws), "--anchor", str(anchor_file)],
                capture_output=True,
            )
            self.assertEqual(eff_drift_proc.returncode, 2)
            eff_drift = json.loads(eff_drift_proc.stdout.decode("utf-8"))
            self.assertFalse(eff_drift["valid"])
            self.assertEqual(eff_drift["effectResults"][0]["state"], "effect_drifted_on_disk")
            self.assertTrue(any(v.startswith("effect:") for v in eff_drift["violations"]))

            deliverable.unlink()
            eff_miss_proc = subprocess.run(
                [sys.executable, "-B", script, "verify-guard", "--workspace", str(ws), "--anchor", str(anchor_file)],
                capture_output=True,
            )
            self.assertEqual(eff_miss_proc.returncode, 2)
            self.assertEqual(json.loads(eff_miss_proc.stdout.decode("utf-8"))["effectResults"][0]["state"], "effect_missing_on_disk")
            deliverable.write_bytes(original_deliverable)

            # 受保护目标篡改、缺失、路径越界与损坏锚点均须失败关闭
            protected.write_bytes(b'{"releaseGate": "bypassed"}\n')
            self.assertEqual(
                subprocess.run([sys.executable, "-B", script, "verify-guard", "--workspace", str(ws), "--anchor", str(anchor_file)], capture_output=True).returncode,
                2,
            )
            protected.write_bytes(original_protected)

            with self.assertRaises(ValueError):
                guard.init_anchor(ws, task_id="bad", goal="escape", protected_paths=["../outside-secret.txt"])

            bad_anchor = tmp_dir / "bad-anchor.json"
            bad_anchor.write_text(json.dumps({"schema": guard.ANCHOR_SCHEMA, "taskId": "", "goal": "x"}), encoding="utf-8")
            bad_proc = subprocess.run(
                [sys.executable, "-B", script, "verify-guard", "--workspace", str(ws), "--anchor", str(bad_anchor)],
                capture_output=True,
            )
            self.assertEqual(bad_proc.returncode, 1)

    def test_staged_index_guard_partial_staging_and_resolved_hooks_path(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-staged-") as tmp:
            ws = Path(tmp) / "repo"
            self._init_repo(ws, ("core.hooksPath", ".githooks"))

            bundle_dir = Path(tmp) / "bundle"
            builder.build(bundle_dir)
            builder.apply_to_workspace(bundle_dir, ws)

            locked = ws / "locked.txt"
            unrelated = ws / "unrelated.txt"
            locked.write_bytes(b"v1-locked\n")
            unrelated.write_bytes(b"u1\n")
            anchor_file = ws / ".accord" / "cloud-anchor.json"
            guard.init_anchor(ws, task_id="staged-01", goal="部分暂存仅核暂存区交付对象", protected_paths=["locked.txt"], output_path=anchor_file)

            hook_res = guard.install_git_hook(ws)
            expected_hook = ws / ".githooks" / "pre-commit"
            self.assertEqual(Path(hook_res["hookPath"]).resolve(), expected_hook.resolve())
            hook_text = expected_hook.read_text(encoding="utf-8")
            self.assertIn(guard.HOOK_MARKER, hook_text)
            self.assertIn("--mode staged --anchor-source staged", hook_text)

            # 基线干净提交：先暂存 locked.txt、tools/ 和 .accord/ 后验证 --mode staged 通过
            self._git(ws, "add", "locked.txt", "unrelated.txt", "tools/accord_cloud_guard.py", ".accord/cloud-anchor.json")
            self.assertTrue(guard.verify_guard(ws, anchor_file, mode="staged")["valid"])
            if os.name != "nt":
                c1 = self._git(ws, "commit", "-m", "baseline", check=False)
                self.assertEqual(c1.returncode, 0, c1.stderr.decode("utf-8", errors="replace"))

            # 场景 A（部分暂存正常用例）：仅在工作树改了 locked.txt，而暂存区只暂存了 unrelated.txt 的新内容
            locked.write_bytes(b"dirty-in-worktree-only\n")
            unrelated.write_bytes(b"u2-staged\n")
            self._git(ws, "add", "unrelated.txt")

            staged_res_a = guard.verify_guard(ws, anchor_file, mode="staged")
            wt_res_a = guard.verify_guard(ws, anchor_file, mode="working_tree")
            self.assertTrue(staged_res_a["valid"])
            self.assertFalse(wt_res_a["valid"])
            self.assertEqual(wt_res_a["protectedResults"][0]["state"], "drifted_on_disk")
            if os.name != "nt":
                c2 = self._git(ws, "commit", "-m", "partial commit unrelated only", check=False)
                self.assertEqual(c2.returncode, 0, c2.stderr.decode("utf-8", errors="replace"))

            # 场景 B（偷渡暂存区篡改）：把被改过的 locked.txt 放进暂存区，随后把工作树恢复成 v1-locked 伪装无害
            locked.write_bytes(b"tampered-in-index\n")
            self._git(ws, "add", "locked.txt")
            locked.write_bytes(b"v1-locked\n")

            staged_res_b = guard.verify_guard(ws, anchor_file, mode="staged")
            wt_res_b = guard.verify_guard(ws, anchor_file, mode="working_tree")
            self.assertFalse(staged_res_b["valid"])
            self.assertEqual(staged_res_b["protectedResults"][0]["state"], "drifted_in_index")
            self.assertTrue(wt_res_b["valid"])
            if os.name != "nt":
                c3 = self._git(ws, "commit", "-m", "should fail on staged tamper", check=False)
                self.assertNotEqual(c3.returncode, 0)

            # 即使开启 core.autocrlf=true 且磁盘保留 CRLF，暂存未篡改文本仍可通过，篡改后依然拦截
            self._git(ws, "config", "core.autocrlf", "true")
            crlf_file = ws / "crlf_note.txt"
            crlf_file.write_bytes(b"line1\r\nline2\r\n")
            guard.init_anchor(
                ws,
                task_id="crlf-autocrlf-01",
                goal="兼容 core.autocrlf=true 下工作区 CRLF 与暂存区 LF 视图",
                protected_paths=["crlf_note.txt"],
                output_path=anchor_file,
            )
            self._git(ws, "add", ".accord/cloud-anchor.json", "crlf_note.txt")
            autocrlf_ok = guard.verify_guard(ws, anchor_file, mode="staged")
            self.assertTrue(autocrlf_ok["valid"], autocrlf_ok)

            crlf_file.write_bytes(b"line1\r\nline2 tampered\r\n")
            self._git(ws, "add", "crlf_note.txt")
            autocrlf_tampered = guard.verify_guard(ws, anchor_file, mode="staged")
            self.assertFalse(autocrlf_tampered["valid"])
            self.assertEqual(autocrlf_tampered["protectedResults"][0]["state"], "drifted_in_index")

            # 非 Accord 既有自定义 pre-commit Hook 拒不覆盖
            expected_hook.write_text("#!/usr/bin/env sh\necho keep-user-hook\n", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                guard.install_git_hook(ws)

    def test_blind_review_packet_preserves_verbatim_diff_and_enforces_dual_track(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-blind-") as tmp:
            ws = Path(tmp) / "ws"
            ws.mkdir()
            (ws / "spec.md").write_bytes(b"# Spec\n")
            anchor_file = ws / ".accord" / "cloud-anchor.json"
            guard.init_anchor(
                ws,
                task_id="blind-01",
                goal="保持暂停状态并核对变更边界",
                protected_paths=["spec.md"],
                pause_markers=["PAUSE-77"],
                output_path=anchor_file,
            )
            verbatim_diff = "@@ -1,2 +1,2 @@\n-old line  \n+new line\n \n"
            pkt = guard.build_blind_review_packet(ws, anchor_file, diff_text=verbatim_diff)
            self.assertTrue(pkt["contextStripped"])
            self.assertTrue(pkt["independentReviewRequired"])
            self.assertFalse(pkt["selfCertified"])
            self.assertEqual(pkt["rawDiff"], verbatim_diff)
            md = pkt["packetMarkdown"]
            self.assertIn(verbatim_diff, md)
            self.assertIn("Proof Track (Verified Facts)", md)
            self.assertIn("Foresight Track (High-Consequence Hypotheses)", md)

    def test_cli_outputs_chinese_cleanly_under_forced_cp1252(self) -> None:
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "cp1252"
        env["PYTHONUTF8"] = "0"

        with tempfile.TemporaryDirectory(prefix="accord-cloud-cp1252-") as tmp:
            tmp_dir = Path(tmp)
            ws = tmp_dir / "ws"
            ws.mkdir()
            (ws / "guard.txt").write_bytes(b"immutable\n")
            anchor_out = ws / ".accord" / "anchor.json"
            bundle_out = tmp_dir / "bundle"

            build_proc = subprocess.run(
                [sys.executable, "-B", str(ROOT / "scripts" / "build_cloud_portable_bundle.py"), "build", "--output", str(bundle_out)],
                capture_output=True,
                env=env,
                check=True,
            )
            self.assertEqual(json.loads(build_proc.stdout.decode("utf-8"))["manifest"]["enforcementBoundary"], builder.ENFORCEMENT_BOUNDARY)

            init_proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "scripts" / "accord_cloud_guard.py"),
                    "init-anchor",
                    "--workspace",
                    str(ws),
                    "--task-id",
                    "cp1252-任务",
                    "--goal",
                    "测试中文字符在 cp1252 管道下不乱码",
                    "--protect",
                    "guard.txt",
                    "--output",
                    str(anchor_out),
                ],
                capture_output=True,
                env=env,
                check=True,
            )
            parsed = json.loads(init_proc.stdout.decode("utf-8"))
            self.assertEqual(parsed["goal"], "测试中文字符在 cp1252 管道下不乱码")

    def test_staged_anchor_reads_from_index_explicit_policy_and_empty_registration_scope(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-staged-anchor-") as tmp:
            tmp_dir = Path(tmp)
            ws = tmp_dir / "ws"
            ws.mkdir()
            subprocess.run(["git", "init"], cwd=ws, check=True, capture_output=True)

            locked = ws / "locked.txt"
            locked.write_bytes(b"v1-locked\n")
            anchor_file = ws / ".accord" / "cloud-anchor.json"
            guard.init_anchor(
                ws,
                task_id="anchor-index-01",
                goal="同一次提交的暂存锚点应从 index 读取",
                protected_paths=["locked.txt"],
                output_path=anchor_file,
            )
            subprocess.run(["git", "add", ".accord/cloud-anchor.json", "locked.txt"], cwd=ws, check=True, capture_output=True)

            # 工作区继续编辑锚点（去掉 protectedTargets，但不 git add）且 index 中篡改 locked.txt
            guard.init_anchor(
                ws,
                task_id="anchor-wt-v2",
                goal="工作区未暂存修订",
                protected_paths=[],
                output_path=anchor_file,
            )
            locked.write_bytes(b"tampered-in-index\n")
            subprocess.run(["git", "add", "locked.txt"], cwd=ws, check=True, capture_output=True)

            staged_res = guard.verify_guard(ws, anchor_file, mode="staged")
            self.assertEqual(staged_res["anchorSource"], "staged_index")
            self.assertEqual(staged_res["taskId"], "anchor-index-01")
            self.assertEqual(staged_res["verificationScope"], "protected_only")
            self.assertEqual(staged_res["registeredTargetCount"], 1)
            self.assertEqual(staged_res["registeredEffectCount"], 0)
            self.assertFalse(staged_res["valid"])
            self.assertEqual(staged_res["protectedResults"][0]["state"], "drifted_in_index")

            # 显式选择 working-tree 本地策略与仓外本地策略时应明确报告来源与空登记集范围
            explicit_wt = guard.verify_guard(ws, anchor_file, mode="staged", anchor_source="working-tree")
            self.assertEqual(explicit_wt["anchorSource"], "explicit_working_tree_policy")
            self.assertEqual(explicit_wt["taskId"], "anchor-wt-v2")
            self.assertEqual(explicit_wt["verificationScope"], "no_registered_targets_or_effects")
            self.assertEqual(explicit_wt["registeredTargetCount"], 0)
            self.assertEqual(explicit_wt["registeredEffectCount"], 0)
            self.assertTrue(explicit_wt["valid"])

            ext_anchor = tmp_dir / "external-policy-anchor.json"
            guard.init_anchor(ws, task_id="ext-01", goal="仓外策略锚点", protected_paths=["locked.txt"], output_path=ext_anchor)
            ext_res = guard.verify_guard(ws, ext_anchor, mode="staged")
            self.assertEqual(ext_res["anchorSource"], "external_local_policy")

    def test_team_owned_identical_files_keep_ownership_across_v1_v2_and_corrupt_ledger_blocks(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-v1v2-") as tmp:
            tmp_dir = Path(tmp)
            v1_bundle = tmp_dir / "bundle-v1"
            v2a_bundle = tmp_dir / "bundle-v2a"
            v2b_bundle = tmp_dir / "bundle-v2b"
            ws = tmp_dir / "ws"
            ws.mkdir()

            builder.build(v1_bundle, include_claude_md=True)
            v1_agents = (v1_bundle / "AGENTS.md").read_bytes()
            v1_claude = (v1_bundle / "CLAUDE.md").read_bytes()
            v1_notice = (v1_bundle / ".accord" / "NOTICE").read_bytes()

            # 首次安装前工作区已有内容恰好与 V1 相同的团队 AGENTS.md / CLAUDE.md / .accord/NOTICE
            (ws / "AGENTS.md").write_bytes(v1_agents)
            (ws / "CLAUDE.md").write_bytes(v1_claude)
            (ws / ".accord").mkdir(parents=True, exist_ok=True)
            (ws / ".accord" / "NOTICE").write_bytes(v1_notice)

            res1 = builder.apply_to_workspace(v1_bundle, ws)
            self.assertIn("AGENTS.md", res1["reusedExistingFiles"])
            self.assertIn("CLAUDE.md", res1["reusedExistingFiles"])
            self.assertIn(".accord/NOTICE", res1["reusedExistingFiles"])
            ledger1 = json.loads((ws / ".accord" / "cloud-bundle-installed.json").read_text(encoding="utf-8"))
            self.assertNotIn("AGENTS.md", ledger1["ownedFiles"])
            self.assertNotIn("CLAUDE.md", ledger1["ownedFiles"])
            self.assertNotIn(".accord/NOTICE", ledger1["ownedFiles"])

            # 构造 V2a 包（更新 AGENTS.md）并装配：原有团队 AGENTS.md 与 CLAUDE.md 必须保留且入口切到 AGENTS.accord.md
            v2_agents = v1_agents + b"\n<!-- v2-update -->\n"
            self._patch_bundle(v1_bundle, v2a_bundle, "AGENTS.md", v2_agents)

            res2a = builder.apply_to_workspace(v2a_bundle, ws)
            self.assertEqual(res2a["entryFile"], "AGENTS.accord.md")
            self.assertEqual(res2a["status"], "preserved_existing_user_agents_md")
            self.assertEqual(res2a["claudeWiring"]["status"], "preserved_existing_claude_md")
            self.assertEqual(res2a["claudeWiring"]["recommendedInclude"], "@AGENTS.accord.md")
            self.assertEqual((ws / "AGENTS.md").read_bytes(), v1_agents)
            self.assertEqual((ws / "CLAUDE.md").read_bytes(), v1_claude)
            self.assertEqual((ws / "AGENTS.accord.md").read_bytes(), v2_agents)

            # 构造 V2b 包（再改动 .accord/NOTICE）并装配：原有团队 .accord/NOTICE 不在 ownedFiles 中，必须拒绝覆盖
            v2_notice = v1_notice + b"\nTeam notice preservation check\n"
            self._patch_bundle(v2a_bundle, v2b_bundle, ".accord/NOTICE", v2_notice)

            with self.assertRaises(FileExistsError):
                builder.apply_to_workspace(v2b_bundle, ws)
            self.assertEqual((ws / ".accord" / "NOTICE").read_bytes(), v1_notice)

            # 损坏/非 Accord 账本必须拒写，不得基于不受信任账本继续覆盖
            (ws / ".accord" / "cloud-bundle-installed.json").write_text('{"schema": "other.tool.v1", "ownedFiles": {}}', encoding="utf-8")
            with self.assertRaises(ValueError):
                builder.apply_to_workspace(v2a_bundle, ws)

            # 旧版 v1 账本（无 ownershipProvenance）登记了同内容团队文件：升级 V2a/V2b 时保留团队原件并说明处置
            ws_legacy = tmp_dir / "ws-legacy"
            ws_legacy.mkdir()
            (ws_legacy / "AGENTS.md").write_bytes(v1_agents)
            (ws_legacy / ".accord").mkdir(parents=True, exist_ok=True)
            (ws_legacy / ".accord" / "NOTICE").write_bytes(v1_notice)
            legacy_ledger = {
                "schema": "yiyuan.accord.cloud_install_ledger.v1",
                "accordVersion": "3.3.20-legacy",
                "entryFile": "AGENTS.md",
                "manifestSha256": sha256((v1_bundle / "manifest.json").read_bytes()).hexdigest(),
                "ownedFiles": {"AGENTS.md": sha256(v1_agents).hexdigest(), ".accord/NOTICE": sha256(v1_notice).hexdigest()},
            }
            (ws_legacy / ".accord" / "cloud-bundle-installed.json").write_text(json.dumps(legacy_ledger), encoding="utf-8")
            res_leg = builder.apply_to_workspace(v2a_bundle, ws_legacy)
            self.assertEqual(res_leg["entryFile"], "AGENTS.accord.md")
            self.assertEqual((ws_legacy / "AGENTS.md").read_bytes(), v1_agents)
            self.assertIn(".accord/NOTICE", res_leg["legacyUnverifiedFiles"])
            with self.assertRaises(FileExistsError) as leg_ctx:
                builder.apply_to_workspace(v2b_bundle, ws_legacy)
            self.assertIn("legacy v1 ledger lacks ownershipProvenance", str(leg_ctx.exception))
            self.assertEqual((ws_legacy / ".accord" / "NOTICE").read_bytes(), v1_notice)

            # 安装中途写入失败后重试：已写入成员的 accord_written 归属在重试前即已逐文件持久化
            ws_partial = tmp_dir / "ws-partial"
            orig_write_bytes = Path.write_bytes
            write_calls = 0

            def fail_fourth_non_tmp(self_p: Path, data: bytes) -> int:
                nonlocal write_calls
                if ".tmp" not in self_p.name and self_p.is_relative_to(ws_partial):
                    write_calls += 1
                    if write_calls == 4:
                        raise OSError("simulated mid-install disk error")
                return orig_write_bytes(self_p, data)

            with patch.object(Path, "write_bytes", fail_fourth_non_tmp):
                with self.assertRaises(OSError):
                    builder.apply_to_workspace(v1_bundle, ws_partial)
            partial_ledger = json.loads((ws_partial / ".accord" / "cloud-bundle-installed.json").read_text(encoding="utf-8"))
            self.assertEqual(len(partial_ledger["ownedFiles"]), 3)
            self.assertTrue(all(v == "accord_written" for v in partial_ledger["ownershipProvenance"].values()))
            res_retry = builder.apply_to_workspace(v2a_bundle, ws_partial)
            self.assertEqual(res_retry["entryFile"], "AGENTS.md")
            self.assertEqual((ws_partial / "AGENTS.md").read_bytes(), v2_agents)

            # 在 dest.write_bytes 之后、post-write 账本更新之前注入 OSError：pendingWrites 留存意图，重试保留 accord_written 并阻止覆盖不同内容的团队原件
            ws_post_gap = tmp_dir / "ws-post-gap"
            orig_write_ledger = builder._write_install_ledger
            ledger_calls = 0

            def fail_after_first_member_write(*args: object, **kwargs: object) -> None:
                nonlocal ledger_calls
                ledger_calls += 1
                if ledger_calls == 2:
                    raise OSError("simulated crash after dest.write_bytes before post-write ledger commit")
                orig_write_ledger(*args, **kwargs)

            with patch.object(builder, "_write_install_ledger", fail_after_first_member_write):
                with self.assertRaises(OSError):
                    builder.apply_to_workspace(v1_bundle, ws_post_gap)
            gap_ledger = json.loads((ws_post_gap / ".accord" / "cloud-bundle-installed.json").read_text(encoding="utf-8"))
            self.assertEqual(gap_ledger["ownedFiles"], {})
            self.assertEqual(len(gap_ledger["pendingWrites"]), 1)
            pending_rel = next(iter(gap_ledger["pendingWrites"]))
            self.assertTrue((ws_post_gap / pending_rel).is_file())

            res_gap_retry = builder.apply_to_workspace(v1_bundle, ws_post_gap)
            self.assertIn(pending_rel, res_gap_retry["adoptedPendingFiles"])
            self.assertNotIn(pending_rel, res_gap_retry["reusedExistingFiles"])
            reconciled_ledger = json.loads((ws_post_gap / ".accord" / "cloud-bundle-installed.json").read_text(encoding="utf-8"))
            self.assertEqual(reconciled_ledger["ownershipProvenance"][pending_rel], "accord_written")
            self.assertEqual(reconciled_ledger["pendingWrites"], {})
            res_gap_v2 = builder.apply_to_workspace(v2a_bundle, ws_post_gap)
            self.assertEqual(res_gap_v2["entryFile"], "AGENTS.md")
            self.assertEqual((ws_post_gap / "AGENTS.md").read_bytes(), v2_agents)

            # 若 pendingWrites 记录的摘要与磁盘上既有团队原件字节不一致，重试必须保留团队原件而不接管所有权
            ws_team_pending = tmp_dir / "ws-team-pending"
            ws_team_pending.mkdir()
            team_notice = b"# Untouched Team Notice\n"
            (ws_team_pending / ".accord").mkdir(parents=True)
            (ws_team_pending / ".accord" / "NOTICE").write_bytes(team_notice)
            orig_write_ledger(
                ws_team_pending,
                accord_version="3.3.20-dev",
                entry_file="AGENTS.md",
                manifest_sha=sha256((v1_bundle / "manifest.json").read_bytes()).hexdigest(),
                owned_files={},
                ownership_provenance={},
                pending_writes={".accord/NOTICE": sha256(v1_notice).hexdigest()},
            )
            with self.assertRaises(FileExistsError):
                builder.apply_to_workspace(v1_bundle, ws_team_pending)
            self.assertEqual((ws_team_pending / ".accord" / "NOTICE").read_bytes(), team_notice)

    def test_multi_worktree_refuses_config_mutation_and_hook_enforces_staged_anchor_and_python_errors(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-wt-scope-") as tmp:
            tmp_dir = Path(tmp)
            wt1 = tmp_dir / "wt1"
            wt2 = tmp_dir / "wt2"
            bundle_dir = tmp_dir / "bundle"
            builder.build(bundle_dir)

            self._init_repo(wt1)
            (wt1 / "shared.txt").write_bytes(b"base\n")
            self._git(wt1, "add", "shared.txt")
            self._git(wt1, "commit", "-m", "init")
            self._git(wt1, "worktree", "add", str(wt2), "-b", "wt2-branch")

            try:
                builder.apply_to_workspace(bundle_dir, wt1)
                (wt1 / "protected.txt").write_bytes(b"v1\n")
                anchor_path = wt1 / ".accord" / "cloud-anchor.json"
                guard.init_anchor(wt1, task_id="wt-scope-01", goal="不自动改写 worktree 配置", protected_paths=["protected.txt"], output_path=anchor_path)
                self._git(wt1, "add", ".accord/cloud-anchor.json", "protected.txt", "tools/accord_cloud_guard.py")
                self._git(wt1, "commit", "-m", "baseline")

                # 多 worktree 默认拒绝写入，且不得开启 extensions.worktreeConfig 或改写 core.hooksPath
                with self.assertRaises(PermissionError):
                    guard.install_git_hook(wt1)
                self.assertNotEqual(self._git(wt1, "config", "--get", "extensions.worktreeConfig", check=False).returncode, 0)

                # 用户显式手工配置 worktree 隔离目录后才允许安装；测试 sibling worktree (exit 10 -> 0)、已暂存删除锚点拒放行、以及缺 Python 失败关闭
                wt1_hooks = wt1 / ".git" / "wt1-accord-hooks"
                self._git(wt1, "config", "core.repositoryformatversion", "1")
                self._git(wt1, "config", "extensions.worktreeConfig", "true")
                self._git(wt1, "config", "--worktree", "core.hooksPath", wt1_hooks.as_posix())
                hook_res = guard.install_git_hook(wt1)
                self.assertEqual(hook_res["scope"], "worktree_isolated_hooks")
                self.assertEqual(hook_res["anchorSource"], "staged")
                self.assertFalse((wt1 / ".git" / "hooks" / "pre-commit").exists())

                # 暂存删除锚点但保留工作树副本：staged 与 auto 均须拒绝，不得退回本地未跟踪副本
                self._git(wt1, "rm", "--cached", ".accord/cloud-anchor.json")
                self.assertTrue(anchor_path.is_file())
                for src in ("staged", "auto"):
                    with self.assertRaises(FileNotFoundError):
                        guard.verify_guard(wt1, ".accord/cloud-anchor.json", mode="staged", anchor_source=src)
                self._git(wt1, "add", ".accord/cloud-anchor.json")

                if os.name != "nt":
                    hook_file = Path(hook_res["hookPath"])
                    (wt2 / "wt2-file.txt").write_bytes(b"sibling clean\n")
                    self._git(wt2, "add", "wt2-file.txt")
                    self.assertEqual(self._git(wt2, "commit", "-m", "sibling ok", check=False).returncode, 0)
                    wt2_hook = subprocess.run(["sh", str(hook_file)], cwd=wt2, capture_output=True)
                    self.assertEqual(wt2_hook.returncode, 0)

                    # 无 python3 / python 时脚本必须失败关闭而非静默放行
                    sh_bin = shutil.which("sh") or "/bin/sh"
                    empty_bin = tmp_dir / "empty-bin"
                    empty_bin.mkdir(exist_ok=True)
                    no_py = subprocess.run([sh_bin, str(hook_file)], cwd=wt1, env={"PATH": str(empty_bin)}, capture_output=True)
                    self.assertEqual(no_py.returncode, 1)

                    (wt1 / "protected.txt").write_bytes(b"tampered\n")
                    self._git(wt1, "add", "protected.txt")
                    self.assertNotEqual(self._git(wt1, "commit", "-m", "wt1 tamper blocked", check=False).returncode, 0)

                    # 同仓兄弟 worktree 返回 0，而无关 Git 仓库与非 Git 目录均须非零失败关闭
                    unrelated_repo = tmp_dir / "unrelated-repo"
                    self._init_repo(unrelated_repo)
                    unrelated_res = subprocess.run(["sh", str(hook_file)], cwd=unrelated_repo, capture_output=True)
                    self.assertNotEqual(unrelated_res.returncode, 0)
                    self.assertIn(b"outside target repository", unrelated_res.stderr)

                    non_git_dir = tmp_dir / "non-git-dir"
                    non_git_dir.mkdir()
                    non_git_res = subprocess.run(["sh", str(hook_file)], cwd=non_git_dir, capture_output=True)
                    self.assertNotEqual(non_git_res.returncode, 0)
                    self.assertIn(b"outside target repository", non_git_res.stderr)

                    # setup 脚本在无锚点时跳过并明确提示，有锚点时才执行 working-tree 核验（且篡改时返回 2，恢复后返回 0）
                    setup_sh = wt1 / "tools" / "setup-accord-cloud.sh"
                    setup_tampered = subprocess.run(["sh", str(setup_sh)], cwd=wt1, capture_output=True)
                    self.assertEqual(setup_tampered.returncode, 2)
                    self.assertIn(b"executing working-tree guard check", setup_tampered.stdout)
                    (wt1 / "protected.txt").write_bytes(b"v1\n")
                    setup_with_anchor = subprocess.run(["sh", str(setup_sh)], cwd=wt1, capture_output=True)
                    self.assertEqual(setup_with_anchor.returncode, 0)
                    self.assertIn(b"executing working-tree guard check", setup_with_anchor.stdout)
                    anchor_path.unlink()
                    setup_no_anchor = subprocess.run(["sh", str(setup_sh)], cwd=wt1, capture_output=True)
                    self.assertEqual(setup_no_anchor.returncode, 0)
                    self.assertIn(b"only when the anchor exists", setup_no_anchor.stdout)

                # 无 configured_all（core.hooksPath 未配置）但 hooks 物理目录落在仓外，或 git/worktree 探测失败时，默认一律拒绝
                solo = tmp_dir / "solo"
                ext_hooks = tmp_dir / "external-shared-hooks"
                ext_hooks.mkdir()
                self._init_repo(solo)
                if os.name != "nt":
                    shutil.rmtree(solo / ".git" / "hooks")
                    (solo / ".git" / "hooks").symlink_to(ext_hooks)
                    with self.assertRaises(PermissionError):
                        guard.install_git_hook(solo)
                    (solo / ".git" / "hooks").unlink()
                    (solo / ".git" / "hooks").mkdir()
                orig_git_checked = guard._git_checked

                def fake_external_hooks_no_cfg(ws_arg: Path, *args: str) -> str:
                    if args == ("rev-parse", "--git-path", "hooks"):
                        return str(ext_hooks)
                    return orig_git_checked(ws_arg, *args)

                with patch.object(guard, "_git_checked", side_effect=fake_external_hooks_no_cfg):
                    with self.assertRaises(PermissionError):
                        guard.install_git_hook(solo)

                def fake_worktree_probe_fail(ws_arg: Path, *args: str) -> str:
                    if args == ("worktree", "list", "--porcelain"):
                        raise OSError("simulated worktree probe failure")
                    return orig_git_checked(ws_arg, *args)

                with patch.object(guard, "_git_checked", side_effect=fake_worktree_probe_fail):
                    with self.assertRaises(PermissionError):
                        guard.install_git_hook(solo)

                self._git(solo, "config", "core.hooksPath", ext_hooks.as_posix())
                with self.assertRaises(PermissionError):
                    guard.install_git_hook(solo)
                self.assertFalse((ext_hooks / "pre-commit").exists())
                auth_hook = guard.install_git_hook(solo, allow_shared_hooks=True)
                self.assertEqual(auth_hook["scope"], "authorized_shared_hooks")
                self.assertTrue(auth_hook["hookInstalled"])
                self.assertFalse(auth_hook["ciWired"])
                self.assertFalse(auth_hook["guardExecuted"])
                self.assertTrue((ext_hooks / "pre-commit").is_file())
            finally:
                self._git(wt1, "worktree", "remove", "--force", str(wt2), check=False)


if __name__ == "__main__":
    unittest.main()
