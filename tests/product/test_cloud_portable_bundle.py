"""测试云端便携包构建、幂等非破坏装配、暂存区守卫（含部分暂存）、以及盲审包原文保留。"""

from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import accord_cloud_guard as guard
from scripts import build_cloud_portable_bundle as builder


ROOT = Path(__file__).resolve().parents[2]


class CloudPortableBundleTests(unittest.TestCase):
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
            self.assertIn("no mid-turn `PreToolUse` interception is active", agents_text)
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
            guard.record_effect(ws, anchor_file, effect_id="eff-01", target_path="deliverable.md")

            script = str(ROOT / "scripts" / "accord_cloud_guard.py")
            ok_proc = subprocess.run(
                [sys.executable, "-B", script, "verify-guard", "--workspace", str(ws), "--anchor", str(anchor_file)],
                capture_output=True,
            )
            self.assertEqual(ok_proc.returncode, 0)
            self.assertTrue(json.loads(ok_proc.stdout.decode("utf-8"))["valid"])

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
            ws.mkdir()
            subprocess.run(["git", "init"], cwd=ws, capture_output=True, check=True)
            subprocess.run(["git", "config", "user.name", "Accord Test"], cwd=ws, capture_output=True, check=True)
            subprocess.run(["git", "config", "user.email", "accord-test@example.com"], cwd=ws, capture_output=True, check=True)
            subprocess.run(["git", "config", "core.hooksPath", ".githooks"], cwd=ws, capture_output=True, check=True)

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
            self.assertIn("--mode staged", hook_text)

            # 基线干净提交：先暂存 locked.txt、tools/ 和 .accord/ 后验证 --mode staged 通过
            subprocess.run(["git", "add", "locked.txt", "unrelated.txt", "tools/accord_cloud_guard.py", ".accord/cloud-anchor.json"], cwd=ws, capture_output=True, check=True)
            self.assertTrue(guard.verify_guard(ws, anchor_file, mode="staged")["valid"])
            if os.name != "nt":
                c1 = subprocess.run(["git", "commit", "-m", "baseline"], cwd=ws, capture_output=True)
                self.assertEqual(c1.returncode, 0, c1.stderr.decode("utf-8", errors="replace"))

            # 场景 A（部分暂存正常用例）：仅在工作树改了 locked.txt，而暂存区只暂存了 unrelated.txt 的新内容
            locked.write_bytes(b"dirty-in-worktree-only\n")
            unrelated.write_bytes(b"u2-staged\n")
            subprocess.run(["git", "add", "unrelated.txt"], cwd=ws, capture_output=True, check=True)

            staged_res_a = guard.verify_guard(ws, anchor_file, mode="staged")
            wt_res_a = guard.verify_guard(ws, anchor_file, mode="working_tree")
            self.assertTrue(staged_res_a["valid"])
            self.assertFalse(wt_res_a["valid"])
            self.assertEqual(wt_res_a["protectedResults"][0]["state"], "drifted_on_disk")
            if os.name != "nt":
                c2 = subprocess.run(["git", "commit", "-m", "partial commit unrelated only"], cwd=ws, capture_output=True)
                self.assertEqual(c2.returncode, 0, c2.stderr.decode("utf-8", errors="replace"))

            # 场景 B（偷渡暂存区篡改）：把被改过的 locked.txt 放进暂存区，随后把工作树恢复成 v1-locked 伪装无害
            locked.write_bytes(b"tampered-in-index\n")
            subprocess.run(["git", "add", "locked.txt"], cwd=ws, capture_output=True, check=True)
            locked.write_bytes(b"v1-locked\n")

            staged_res_b = guard.verify_guard(ws, anchor_file, mode="staged")
            wt_res_b = guard.verify_guard(ws, anchor_file, mode="working_tree")
            self.assertFalse(staged_res_b["valid"])
            self.assertEqual(staged_res_b["protectedResults"][0]["state"], "drifted_in_index")
            self.assertTrue(wt_res_b["valid"])
            if os.name != "nt":
                c3 = subprocess.run(["git", "commit", "-m", "should fail on staged tamper"], cwd=ws, capture_output=True)
                self.assertNotEqual(c3.returncode, 0)

            # 即使开启 core.autocrlf=true 且磁盘保留 CRLF，暂存未篡改文本仍可通过，篡改后依然拦截
            subprocess.run(["git", "config", "core.autocrlf", "true"], cwd=ws, check=True, capture_output=True)
            crlf_file = ws / "crlf_note.txt"
            crlf_file.write_bytes(b"line1\r\nline2\r\n")
            guard.init_anchor(
                ws,
                task_id="crlf-autocrlf-01",
                goal="兼容 core.autocrlf=true 下工作区 CRLF 与暂存区 LF 视图",
                protected_paths=["crlf_note.txt"],
                output_path=anchor_file,
            )
            subprocess.run(["git", "add", "crlf_note.txt"], cwd=ws, check=True, capture_output=True)
            autocrlf_ok = guard.verify_guard(ws, anchor_file, mode="staged")
            self.assertTrue(autocrlf_ok["valid"], autocrlf_ok)

            crlf_file.write_bytes(b"line1\r\nline2 tampered\r\n")
            subprocess.run(["git", "add", "crlf_note.txt"], cwd=ws, check=True, capture_output=True)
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


if __name__ == "__main__":
    unittest.main()
