"""第三方生态卡带只读发现、弱依赖路由与上下文税审计器（EXP-4）单元测试。"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import ecosystem_cartridge_audit as eco


ROOT = Path(__file__).resolve().parents[2]


class EcosystemCartridgeAuditTests(unittest.TestCase):
    def _write_skill(self, root: Path, dirname: str, content: str) -> Path:
        skill_dir = root / dirname
        skill_dir.mkdir(parents=True, exist_ok=True)
        md = skill_dir / "SKILL.md"
        md.write_text(content, encoding="utf-8")
        return md

    def test_frontmatter_parsing_preserves_disable_flag_and_source_bytes(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp4-fm-") as tmp:
            root = Path(tmp) / "skills"
            skill_md = self._write_skill(
                root,
                "grill-with-docs",
                "---\n"
                "name: grill-with-docs\n"
                "description: >-\n"
                "  Reverse interview before coding and persist architecture decisions into ADR and GLOSSARY.\n"
                "disable-model-invocation: true\n"
                "---\n"
                "# Body\n"
                "Interactive reverse interview workflow.\n",
            )
            before_bytes = skill_md.read_bytes()
            parsed = eco.parse_skill_frontmatter(skill_md)
            after_bytes = skill_md.read_bytes()

            self.assertEqual(before_bytes, after_bytes)
            self.assertEqual(parsed["name"], "grill-with-docs")
            self.assertTrue(parsed["disableModelInvocation"])
            self.assertEqual(parsed["invocationPolicy"], "explicit_authorization_required")
            self.assertIn("ADR and GLOSSARY", parsed["description"])

    def test_missing_directory_falls_back_gracefully_to_host_native(self):
        missing = Path(tempfile.gettempdir()) / "accord-nonexistent-skills-dir-99999"
        disc = eco.discover_cartridges([missing])
        self.assertTrue(disc["readOnlyVerified"])
        self.assertEqual(disc["cartridgeCount"], 0)
        self.assertEqual(disc["fallbackMode"], "host_native")
        self.assertEqual(len(disc["missingRoots"]), 1)

        routed = eco.route_cartridge_for_task("grill architecture decisions", disc["cartridges"], voi_score=0.9)
        self.assertEqual(routed["fallbackMode"], "host_native")
        self.assertEqual(routed["selectedCartridges"], [])

    def test_routing_honors_disable_model_invocation_and_max_loaded_cap(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp4-route-") as tmp:
            root = Path(tmp) / "skills"
            self._write_skill(
                root,
                "protected-implement",
                "---\nname: protected-implement\ndescription: implement code architecture review tdd spec\ndisable-model-invocation: true\n---\nBody\n",
            )
            self._write_skill(
                root,
                "open-review",
                "---\nname: open-review\ndescription: code architecture review spec standards\n---\nBody\n",
            )
            self._write_skill(
                root,
                "open-design",
                "---\nname: open-design\ndescription: architecture design modules interface seam\n---\nBody\n",
            )
            self._write_skill(
                root,
                "open-extra",
                "---\nname: open-extra\ndescription: architecture spec review checklist extra\n---\nBody\n",
            )

            disc = eco.discover_cartridges([root])
            self.assertEqual(disc["cartridgeCount"], 4)

            # 默认自动路由绝不私自越权触发 disable-model-invocation: true 的卡带，且最多装入 2 个
            routed_default = eco.route_cartridge_for_task(
                "implement code architecture review spec",
                disc["cartridges"],
                voi_score=0.8,
                max_loaded=2,
            )
            self.assertEqual(routed_default["fallbackMode"], "cartridge_augmented")
            self.assertIn("protected-implement", routed_default["skippedProtectedCartridges"])
            self.assertLessEqual(len(routed_default["selectedCartridges"]), 2)
            self.assertNotIn("protected-implement", [c["name"] for c in routed_default["selectedCartridges"]])

            # 仅在显式点名或开启高 VOI 门控时允许选中受保护卡带
            routed_explicit = eco.route_cartridge_for_task(
                "run protected workflow",
                disc["cartridges"],
                explicit_skill="protected-implement",
                voi_score=0.5,
            )
            self.assertEqual(routed_explicit["selectedCartridges"][0]["name"], "protected-implement")

    def test_dual_script_context_tax_auditor_passes_thin_kernel_and_warns_heavy_surface(self):
        thin_entries = [
            {
                "label": "thin-kernel-zh",
                "text": "常驻内核只保留安全边界、真实校验与工作图指针，详细规则按需加载。\n",
            },
            {
                "label": "thin-kernel-en",
                "text": "Keep always-on kernel under 1000 tokens; lazy-load domain skills by VOI.\n",
            },
        ]
        thin_audit = eco.audit_context_tax(thin_entries, resident_budget_tokens=1000)
        self.assertEqual(thin_audit["status"], "within_budget")
        self.assertEqual(thin_audit["overBudgetByTokens"], 0)
        self.assertTrue(thin_audit["readOnlyAudit"])

        heavy_entries = [
            {
                "label": "legacy-heavy-surface",
                "text": "Always-on instruction block with duplicated operational clauses. " * 180,
            }
        ]
        heavy_audit = eco.audit_context_tax(heavy_entries, resident_budget_tokens=1000)
        self.assertEqual(heavy_audit["status"], "over_budget_audit_warning")
        self.assertGreater(heavy_audit["overBudgetByTokens"], 0)

    def test_cli_outputs_chinese_cleanly_under_forced_cp1252(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp4-cli-") as tmp:
            tmp_dir = Path(tmp)
            skills_root = tmp_dir / "skills"
            self._write_skill(
                skills_root,
                "中文卡带",
                "---\nname: zh-cartridge\ndescription: 中文架构设计与规格审校工作流\ndisable-model-invocation: true\n---\n正文\n",
            )
            rule_file = tmp_dir / "AGENTS.md"
            rule_file.write_text("# 精简规则\n先证后断，保持可逆。\n", encoding="utf-8")

            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "cp1252"
            env["PYTHONUTF8"] = "0"
            script = str(ROOT / "scripts" / "ecosystem_cartridge_audit.py")

            disc = subprocess.run(
                [sys.executable, "-B", script, "discover-cartridges", "--root", str(skills_root)],
                capture_output=True,
                env=env,
                check=True,
            )
            disc_payload = json.loads(disc.stdout.decode("utf-8"))
            self.assertEqual(disc_payload["cartridgeCount"], 1)

            audit = subprocess.run(
                [sys.executable, "-B", script, "audit-tax", "--file", str(rule_file), "--budget", "1000"],
                capture_output=True,
                env=env,
                check=True,
            )
            audit_payload = json.loads(audit.stdout.decode("utf-8"))
            self.assertEqual(audit_payload["status"], "within_budget")

            routed_cli = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    script,
                    "route-cartridge",
                    "--task",
                    "请检查这次改动是否符合规范",
                    "--root",
                    str(skills_root),
                    "--explicit-skill",
                    "zh-cartridge",
                    "--load-originals",
                ],
                capture_output=True,
                env=env,
                check=True,
            )
            routed_payload = json.loads(routed_cli.stdout.decode("utf-8"))
            self.assertEqual(routed_payload["selectedCartridges"][0]["observedEffect"], "verified_original_loaded")

    def test_chinese_prompt_surfaces_english_catalog_and_loads_verified_original(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp4-zh-en-") as tmp:
            root = Path(tmp) / "skills"
            review_md = self._write_skill(
                root,
                "code-review",
                "---\nname: code-review\ndescription: Review diffs against documented engineering standards and original task specification.\n---\n# Code Review\nCheck standards and spec.\n",
            )
            self._write_skill(
                root,
                "protected-workflow",
                "---\nname: protected-workflow\ndescription: Sensitive production deployment workflow requiring explicit approval.\ndisable-model-invocation: true\n---\n# Protected\nRequire explicit authorization.\n",
            )
            disc = eco.discover_cartridges([root])
            zh_prompt = "审查这次修改是否满足需求和编码规范"

            # 无宿主语义选通结果时，不靠词法硬匹配瞎猜，而是透明交出纯英文目录供宿主语义选通
            handoff = eco.route_cartridge_for_task(zh_prompt, disc["cartridges"], voi_score=0.6)
            self.assertEqual(handoff["status"], "host_semantic_selection_required")
            self.assertEqual(handoff["fallbackMode"], "delegate_to_host_semantic_selection")
            self.assertEqual(handoff["selectedCartridges"], [])
            catalog_names = [item["name"] for item in handoff["selectionCatalog"]]
            self.assertEqual(catalog_names, ["code-review", "protected-workflow"])

            # 宿主语义选通选中 code-review 后，按需加载并按 SHA-256 核验原件
            loaded = eco.route_cartridge_for_task(
                zh_prompt,
                disc["cartridges"],
                host_selected_skills=["code-review"],
                voi_score=0.6,
                load_originals=True,
            )
            self.assertEqual(loaded["status"], "cartridges_selected")
            selected = loaded["selectedCartridges"][0]
            self.assertEqual(selected["name"], "code-review")
            self.assertEqual(selected["selectedBy"], "host_semantic_selection")
            self.assertEqual(selected["authorizationBasis"], "auto_eligible")
            self.assertEqual(selected["loadedOriginalPath"], review_md.as_posix())
            self.assertTrue(selected["originalVerified"])
            self.assertEqual(selected["observedEffect"], "verified_original_loaded")
            self.assertIn("Check standards and spec.", selected["originalContent"])

    def test_high_voi_or_host_selection_cannot_bypass_explicit_authorization(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp4-auth-") as tmp:
            root = Path(tmp) / "skills"
            self._write_skill(
                root,
                "protected-deploy",
                "---\nname: protected-deploy\ndescription: Deploy artifacts after approval.\ndisable-model-invocation: true\n---\n# Protected\nBody\n",
            )
            disc = eco.discover_cartridges([root])

            blocked = eco.route_cartridge_for_task(
                "请执行受保护发布工作流",
                disc["cartridges"],
                host_selected_skills=["protected-deploy"],
                voi_score=0.99,
                allow_voi_escalation=True,
                load_originals=True,
            )
            self.assertEqual(blocked["selectedCartridges"], [])
            self.assertEqual(blocked["skippedProtectedCartridges"], ["protected-deploy"])
            self.assertEqual(blocked["authorizationRequiredCartridges"], ["protected-deploy"])

            authorized = eco.route_cartridge_for_task(
                "请执行受保护发布工作流",
                disc["cartridges"],
                host_selected_skills=["protected-deploy"],
                authorized_protected_skills=["protected-deploy"],
                voi_score=0.99,
                load_originals=True,
            )
            self.assertEqual(len(authorized["selectedCartridges"]), 1)
            self.assertEqual(authorized["selectedCartridges"][0]["authorizationBasis"], "explicit_authorized_protected")
            self.assertTrue(authorized["selectedCartridges"][0]["originalVerified"])

    def test_context_tax_reports_missing_files_as_unknown_and_separates_on_demand_entries(self):
        with tempfile.TemporaryDirectory(prefix="accord-exp4-tax-") as tmp:
            tmp_dir = Path(tmp)
            resident_file = tmp_dir / "AGENTS.md"
            resident_file.write_text("Keep active baseline small.\n", encoding="utf-8")
            heavy_ondemand = tmp_dir / "SKILL.md"
            heavy_ondemand.write_text("Detailed checklist clause. " * 250, encoding="utf-8")
            missing_file = tmp_dir / "MISSING.md"

            missing_audit = eco.audit_context_tax(
                [
                    {"label": "AGENTS.md", "path": resident_file, "loadingMode": "resident"},
                    {"label": "MISSING.md", "path": missing_file, "loadingMode": "resident"},
                ],
                resident_budget_tokens=1000,
            )
            self.assertEqual(missing_audit["status"], "incomplete_coverage_unknown")
            self.assertFalse(missing_audit["coverageComplete"])
            self.assertIsNone(missing_audit["overBudgetByTokens"])
            self.assertGreater(missing_audit["totalBytes"], 0)
            self.assertGreater(missing_audit["totalEstimatedTokens"], 0)
            self.assertEqual(missing_audit["missingEntries"], [missing_file.as_posix()])

            unloaded_audit = eco.audit_context_tax(
                [
                    {"label": "AGENTS.md", "path": resident_file, "loadingMode": "resident"},
                    {"label": "SKILL.md", "path": heavy_ondemand, "loadingMode": "on_demand"},
                ],
                resident_budget_tokens=1000,
            )
            self.assertTrue(unloaded_audit["coverageComplete"])
            self.assertEqual(unloaded_audit["status"], "within_budget")
            self.assertGreater(unloaded_audit["sourceFileEstimateTokens"], 1000)
            self.assertLess(unloaded_audit["observedInjectedTokens"], 100)
            self.assertEqual(unloaded_audit["totalEstimatedTokens"], unloaded_audit["observedInjectedTokens"])

            loaded_audit = eco.audit_context_tax(
                [
                    {"label": "AGENTS.md", "path": resident_file, "loadingMode": "resident"},
                    {
                        "label": "SKILL.md",
                        "path": heavy_ondemand,
                        "loadingMode": "on_demand",
                        "loadedEvidence": True,
                    },
                ],
                resident_budget_tokens=1000,
            )
            self.assertEqual(loaded_audit["status"], "over_budget_audit_warning")
            self.assertGreater(loaded_audit["observedInjectedTokens"], 1000)
