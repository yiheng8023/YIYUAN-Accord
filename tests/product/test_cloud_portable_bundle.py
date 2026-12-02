"""测试云端便携包构建、非破坏工作区装配、零 Hook 磁盘守护与单模型盲审包生成。"""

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
    def test_build_cloud_bundle_embeds_finalized_meta_guidance_and_open_skills(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-build-") as tmp:
            out_dir = Path(tmp) / "cloud-bundle"
            summary = builder.build(out_dir, include_claude_md=True)

            agents_bytes = (out_dir / "AGENTS.md").read_bytes()
            agents_text = agents_bytes.decode("utf-8")
            meta_bytes = (ROOT / "product" / "skill-sources" / "meta-guidance.md").read_bytes().replace(b"\r\n", b"\n")
            meta_text = meta_bytes.decode("utf-8").strip()

            self.assertLess(len(agents_bytes), builder.MAX_AGENTS_MD_BYTES)
            self.assertIn(meta_text, agents_text)
            self.assertIn("no mid-turn `PreToolUse` interception is active", agents_text)
            self.assertEqual(summary["manifest"]["metaGuidanceSha256"], sha256(meta_bytes).hexdigest())
            self.assertEqual(summary["manifest"]["enforcementBoundary"], builder.ENFORCEMENT_BOUNDARY)

            # 校验 5 项开放标准 Skill 与模板占位符替换，以及 CLAUDE.md 不重复内联元指导全文
            expected_skills = (
                "deliver-demand-driven-outcome",
                "coordinate-capabilities",
                "maintain-task-continuity",
                "manage-plugin-lifecycle",
                "verify-and-close-outcome",
            )
            for name in expected_skills:
                skill_path = out_dir / ".agents" / "skills" / name / "SKILL.md"
                self.assertTrue(skill_path.is_file(), f"Missing open skill: {name}")
                skill_text = skill_path.read_text(encoding="utf-8")
                self.assertTrue(skill_text.startswith(f"---\nname: {name}\n"))
                self.assertNotIn("{{setup_mechanism}}", skill_text)

            claude_text = (out_dir / "CLAUDE.md").read_text(encoding="utf-8")
            self.assertTrue(claude_text.startswith("@AGENTS.md"))
            self.assertNotIn("Core proposition:", claude_text)
            self.assertTrue((out_dir / "tools" / "accord_cloud_guard.py").is_file())
            self.assertTrue((out_dir / "tools" / "setup-accord-cloud.sh").is_file())

            # 原子发布绝不允许覆盖已存在目录
            with self.assertRaises(FileExistsError):
                builder.build(out_dir)

    def test_apply_to_workspace_preserves_existing_user_agents_md(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-apply-") as tmp:
            tmp_dir = Path(tmp)
            bundle_dir = tmp_dir / "bundle"
            builder.build(bundle_dir, include_claude_md=True)

            # 1) 已有用户 AGENTS.md 的仓库必须逐字节保留原文件，并写入 AGENTS.accord.md
            ws_existing = tmp_dir / "ws-existing"
            ws_existing.mkdir()
            user_agents = b"# User Custom Repo Rules\nKeep my personal build commands untouched.\n"
            (ws_existing / "AGENTS.md").write_bytes(user_agents)

            res_existing = builder.apply_to_workspace(bundle_dir, ws_existing)
            self.assertEqual(res_existing["status"], "preserved_existing_user_agents_md")
            self.assertEqual(res_existing["entryFile"], "AGENTS.accord.md")
            self.assertEqual((ws_existing / "AGENTS.md").read_bytes(), user_agents)
            self.assertTrue((ws_existing / "AGENTS.accord.md").is_file())
            self.assertTrue((ws_existing / "tools" / "accord_cloud_guard.py").is_file())

            # 2) 全新无 AGENTS.md 工作区直接部署 AGENTS.md
            ws_fresh = tmp_dir / "ws-fresh"
            res_fresh = builder.apply_to_workspace(bundle_dir, ws_fresh)
            self.assertEqual(res_fresh["status"], "installed_agents_md")
            self.assertEqual(res_fresh["entryFile"], "AGENTS.md")
            self.assertEqual((ws_fresh / "AGENTS.md").read_bytes(), (bundle_dir / "AGENTS.md").read_bytes())

    def test_cloud_guard_anchor_drift_missing_traversal_and_effect_recording(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-guard-") as tmp:
            tmp_dir = Path(tmp)
            ws = tmp_dir / "ws"
            ws.mkdir()
            protected = ws / "config" / "protected.json"
            protected.parent.mkdir(parents=True)
            original_protected = b'{"releaseGate": "frozen"}\n'
            protected.write_bytes(original_protected)
            deliverable = ws / "deliverable.md"
            deliverable.write_bytes(b"# Initial Deliverable\n")
            outside = tmp_dir / "outside-secret.txt"
            outside.write_bytes(b"secret\n")

            anchor_file = ws / ".accord" / "cloud-anchor.json"
            anchor = guard.init_anchor(
                ws,
                task_id="cloud-task-01",
                goal="在无 Hook 云端边界守住受保护配置并防重放交付",
                protected_paths=["./config/protected.json"],
                pause_markers=["PAUSE-CLOUD-01"],
                output_path=anchor_file,
            )
            raw_anchor = anchor_file.read_bytes()
            self.assertEqual(len(raw_anchor), anchor["anchorBytes"])
            self.assertLess(len(raw_anchor), guard.MAX_ANCHOR_BYTES)
            self.assertEqual(anchor["enforcementBoundary"], guard.ENFORCEMENT_BOUNDARY)

            updated = guard.record_effect(ws, anchor_file, effect_id="eff-01", target_path="deliverable.md")
            self.assertEqual(updated["recordedEffects"][0]["targetPath"], "deliverable.md")

            script = str(ROOT / "scripts" / "accord_cloud_guard.py")
            ok_proc = subprocess.run(
                [sys.executable, "-B", script, "verify-guard", "--workspace", str(ws), "--anchor", str(anchor_file)],
                capture_output=True,
            )
            self.assertEqual(ok_proc.returncode, 0)
            self.assertTrue(json.loads(ok_proc.stdout.decode("utf-8"))["valid"])

            # 篡改与删除受保护文件均须稳定触发非零阻断退出码 2
            protected.write_bytes(b'{"releaseGate": "bypassed"}\n')
            drift_proc = subprocess.run(
                [sys.executable, "-B", script, "verify-guard", "--workspace", str(ws), "--anchor", str(anchor_file)],
                capture_output=True,
            )
            self.assertEqual(drift_proc.returncode, 2)
            drift_res = json.loads(drift_proc.stdout.decode("utf-8"))
            self.assertFalse(drift_res["valid"])
            self.assertEqual(drift_res["protectedResults"][0]["state"], "drifted_on_disk")

            protected.unlink()
            miss_proc = subprocess.run(
                [sys.executable, "-B", script, "verify-guard", "--workspace", str(ws), "--anchor", str(anchor_file)],
                capture_output=True,
            )
            self.assertEqual(miss_proc.returncode, 2)
            self.assertEqual(json.loads(miss_proc.stdout.decode("utf-8"))["protectedResults"][0]["state"], "missing_on_disk")

            # 越界路径必须失败关闭
            with self.assertRaises(ValueError):
                guard.init_anchor(
                    ws,
                    task_id="bad-escape",
                    goal="reject traversal",
                    protected_paths=["../outside-secret.txt"],
                )

            # 恢复原始受保护文件字节后重新通过
            protected.write_bytes(original_protected)
            restored_proc = subprocess.run(
                [sys.executable, "-B", script, "verify-guard", "--workspace", str(ws), "--anchor", str(anchor_file)],
                capture_output=True,
            )
            self.assertEqual(restored_proc.returncode, 0)

    def test_install_git_hook_non_destructive_and_verifies_commit_gate(self) -> None:
        with tempfile.TemporaryDirectory(prefix="accord-cloud-hook-") as tmp:
            ws = Path(tmp) / "repo"
            ws.mkdir()
            subprocess.run(["git", "init"], cwd=ws, capture_output=True, check=True)

            bundle_dir = Path(tmp) / "bundle"
            builder.build(bundle_dir)
            builder.apply_to_workspace(bundle_dir, ws)
            (ws / "locked.txt").write_bytes(b"v1\n")
            anchor_file = ws / ".accord" / "cloud-anchor.json"
            guard.init_anchor(ws, task_id="hook-01", goal="Git pre-commit guard", protected_paths=["locked.txt"], output_path=anchor_file)

            res = guard.install_git_hook(ws)
            self.assertEqual(res["status"], "installed")
            hook_file = ws / ".git" / "hooks" / "pre-commit"
            hook_text = hook_file.read_text(encoding="utf-8")
            self.assertIn(guard.HOOK_MARKER, hook_text)
            self.assertIn('verify-guard --workspace "." --anchor ".accord/cloud-anchor.json"', hook_text)
            if os.name != "nt":
                self.assertTrue(os.access(hook_file, os.X_OK))

            # 直接按生成的 pre-commit 守卫命令验证通过与篡改阻断（跨 Windows 沙箱与 POSIX 无缝运行）
            guard_cmd = [
                sys.executable,
                "-B",
                "tools/accord_cloud_guard.py",
                "verify-guard",
                "--workspace",
                ".",
                "--anchor",
                ".accord/cloud-anchor.json",
            ]
            ok_gate = subprocess.run(guard_cmd, cwd=ws, capture_output=True)
            self.assertEqual(ok_gate.returncode, 0, ok_gate.stderr.decode("utf-8", errors="replace"))

            (ws / "locked.txt").write_bytes(b"tampered\n")
            blocked_gate = subprocess.run(guard_cmd, cwd=ws, capture_output=True)
            self.assertEqual(blocked_gate.returncode, 2)
            (ws / "locked.txt").write_bytes(b"v1\n")

            # 若用户存在自定义 pre-commit（不含 Accord 标记），绝不允许静默覆盖
            custom_hook = "#!/usr/bin/env sh\necho custom-user-hook\n"
            hook_file.write_text(custom_hook, encoding="utf-8")
            with self.assertRaises(FileExistsError):
                guard.install_git_hook(ws)
            self.assertEqual(hook_file.read_text(encoding="utf-8"), custom_hook)

    def test_blind_review_packet_strips_context_and_enforces_dual_track(self) -> None:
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

            pkt = guard.build_blind_review_packet(ws, anchor_file, diff_text="+ def f(): return 1\n")
            self.assertTrue(pkt["contextStripped"])
            self.assertEqual(pkt["pauseMarkers"], ["PAUSE-77"])
            md = pkt["packetMarkdown"]
            self.assertIn("Structural Inversion & Zero Prior Context", md)
            self.assertIn("Proof Track (Verified Facts)", md)
            self.assertIn("Foresight Track (High-Consequence Hypotheses)", md)
            self.assertIn("+ def f(): return 1", md)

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
