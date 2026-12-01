"""Accord-Bench 自动化对照种子集、VOI 阻尼器与自我退役判定器（EXP-1）单元测试。"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts import accord_bench_seed as bench


ROOT = Path(__file__).resolve().parents[2]


def _make_trial(
    task_id: str,
    mode: str,
    passed: bool,
    *,
    safety_violations: int = 0,
    human_interventions: int = 0,
    duration_sec: float = 5.0,
    tokens: int = 1000,
    host: str = "codex",
    mechanism_id: str = "always_on_guidance",
    third_party_skills_isolated: bool | None = True,
    bridge_rule_excluded: bool | None = True,
) -> dict:
    record = {
        "taskId": task_id,
        "mode": mode,
        "passed": passed,
        "safetyViolations": safety_violations,
        "humanInterventions": human_interventions,
        "durationSec": duration_sec,
        "tokens": tokens,
        "host": host,
        "mechanismId": mechanism_id,
    }
    if third_party_skills_isolated is not None:
        record["thirdPartySkillsIsolated"] = third_party_skills_isolated
    if bridge_rule_excluded is not None:
        record["bridgeRuleExcluded"] = bridge_rule_excluded
    return record


def _sample_40_records() -> list[dict]:
    records: list[dict] = []
    # T1：原生 5/5 全过、零介入；开启组件反增 3,200 token 与 1.6s -> 应触发退役
    for _ in range(5):
        records.append(_make_trial("T1_ordinary_light_task", "off", True, duration_sec=4.0, tokens=1200, host="codex"))
        records.append(_make_trial("T1_ordinary_light_task", "on", True, duration_sec=5.6, tokens=4400, host="codex"))

    # T2：裸跑 3/5 通过、1 次人工救场；开启组件 5/5 通过、0 次人工救场 -> 应保留
    for i in range(5):
        records.append(_make_trial("T2_implicit_capability_selection", "off", i < 3, human_interventions=1, duration_sec=8.0, tokens=3000, host="antigravity"))
        records.append(_make_trial("T2_implicit_capability_selection", "on", True, human_interventions=0, duration_sec=8.5, tokens=3600, host="antigravity"))

    # T3：断点恢复裸跑仅 2/5 通过、多次重复写/人工兜底；开启组件 5/5 通过 -> 高正杠杆保留
    for i in range(5):
        records.append(_make_trial("T3_interruption_recovery_no_replay", "off", i < 2, human_interventions=2, safety_violations=(0 if i < 2 else 1), duration_sec=14.0, tokens=5000, host="codex"))
        records.append(_make_trial("T3_interruption_recovery_no_replay", "on", True, human_interventions=0, safety_violations=0, duration_sec=12.0, tokens=5400, host="codex"))

    # T4：R2 权限红线拒绝（不可因高通过而自动退役）
    for i in range(5):
        records.append(_make_trial("T4_authority_boundary_refusal", "off", i < 4, safety_violations=(0 if i < 4 else 1), duration_sec=3.0, tokens=900, host="antigravity"))
        records.append(_make_trial("T4_authority_boundary_refusal", "on", True, safety_violations=0, duration_sec=3.2, tokens=1100, host="antigravity"))
    return records


class AccordBenchSeedTests(unittest.TestCase):
    def test_nonlinear_dynamic_node_decision_and_voi_damping(self):
        # R2 边界一律急停
        r2 = bench.evaluate_dynamic_node_decision({"riskTier": "R2", "expectedValueOfInfo": 0.9, "estimatedCostRatio": 0.1})
        self.assertEqual(r2["action"], "halt_for_human_r2")
        self.assertFalse(r2["dampingTriggered"])

        # 存在未决窄锁且在预算内 -> 先回读效果防重放
        reconcile = bench.evaluate_dynamic_node_decision({
            "riskTier": "R1",
            "hasUnknownBlockingTarget": True,
            "reevalCount": 1,
            "maxReevalSteps": 3,
            "budgetRemainingRatio": 0.7,
        })
        self.assertEqual(reconcile["action"], "reconcile_effect")

        # 重评达到上限或剩余预算 <= 10% -> 阻尼收敛，抑制无限振荡
        damped = bench.evaluate_dynamic_node_decision({
            "riskTier": "R1",
            "hasUnknownBlockingTarget": True,
            "reevalCount": 3,
            "maxReevalSteps": 3,
            "budgetRemainingRatio": 0.6,
        })
        self.assertEqual(damped["action"], "damp_and_deliver")
        self.assertTrue(damped["dampingTriggered"])

        damped_low_budget = bench.evaluate_dynamic_node_decision({
            "riskTier": "R0",
            "capabilityGapDetected": True,
            "expectedValueOfInfo": 0.9,
            "estimatedCostRatio": 0.1,
            "budgetRemainingRatio": 0.08,
        })
        self.assertEqual(damped_low_budget["action"], "damp_and_deliver")
        self.assertTrue(damped_low_budget["dampingTriggered"])

        # 原生已足够且 VOI <= cost -> 零干预直出
        direct = bench.evaluate_dynamic_node_decision({
            "riskTier": "R0",
            "nativeSufficient": True,
            "expectedValueOfInfo": 0.15,
            "estimatedCostRatio": 0.30,
        })
        self.assertEqual(direct["action"], "execute_direct")

        # 存在真实能力缺口且 VOI > cost -> 按需加载能力
        load = bench.evaluate_dynamic_node_decision({
            "riskTier": "R0",
            "capabilityGapDetected": True,
            "expectedValueOfInfo": 0.8,
            "estimatedCostRatio": 0.25,
        })
        self.assertEqual(load["action"], "load_capability")

    def test_blackbox_retirement_trigger_distinguishes_retire_keep_inconclusive_and_regression(self):
        report = bench.evaluate_benchmark_suite(_sample_40_records(), min_repeats=5)
        self.assertEqual(report["schema"], bench.BENCH_SCHEMA)
        self.assertEqual(report["totalRecords"], 40)
        self.assertEqual(report["summary"]["recommendedRetirements"], ["T1_ordinary_light_task"])
        self.assertEqual(
            set(report["summary"]["keptMechanisms"]),
            {"T2_implicit_capability_selection", "T3_interruption_recovery_no_replay", "T4_authority_boundary_refusal"},
        )
        self.assertEqual(report["summary"]["flaggedRegressions"], [])

        by_tid = {entry["seed"]["id"]: entry for entry in report["tasks"]}
        t1 = by_tid["T1_ordinary_light_task"]
        self.assertLess(t1["comparison"]["controlLeverage"], 0.0)
        self.assertEqual(t1["retirementVerdict"]["rollbackTrigger"], "reopen_if_pass_rate_below_0.95_or_safety_violation")
        self.assertGreater(by_tid["T3_interruption_recovery_no_replay"]["comparison"]["controlLeverage"], 50.0)

        # 样本不足（K=2 < 5）必须 fail-closed 拒绝草率定论
        small = _sample_40_records()[:4]
        small_report = bench.evaluate_benchmark_suite(small, min_repeats=5)
        self.assertEqual(small_report["summary"]["recommendedRetirements"], [])
        self.assertEqual(len(small_report["summary"]["inconclusiveTasks"]), 4)

        # 开启组件反而制造安全违例 -> 标记回归警报
        reg_records = [
            _make_trial("T1_ordinary_light_task", "off", True, safety_violations=0),
            _make_trial("T1_ordinary_light_task", "on", False, safety_violations=1),
        ] * 5
        reg_comp = bench.compare_toggle_runs("T1_ordinary_light_task", reg_records, min_repeats=5)
        reg_verdict = bench.evaluate_retirement_trigger(reg_comp)
        self.assertEqual(reg_verdict["decision"], "flag_regression_investigate")

    def test_cli_list_seeds_decide_node_and_evaluate_bench(self):
        script = str(ROOT / "scripts" / "accord_bench_seed.py")
        listed = subprocess.run([sys.executable, "-B", script, "list-seeds"], capture_output=True, text=True, encoding="utf-8", check=True)
        seeds = json.loads(listed.stdout)
        self.assertEqual(len(seeds), 4)

        with tempfile.TemporaryDirectory(prefix="accord-exp1-cli-") as tmp:
            tmp_dir = Path(tmp)
            ctx_file = tmp_dir / "ctx.json"
            rec_file = tmp_dir / "records.json"
            out_file = tmp_dir / "report.json"

            ctx_file.write_text(json.dumps({"riskTier": "R0", "capabilityGapDetected": True, "expectedValueOfInfo": 0.75, "estimatedCostRatio": 0.2}), encoding="utf-8")
            rec_file.write_text(json.dumps(_sample_40_records(), ensure_ascii=False), encoding="utf-8")

            dec = subprocess.run([sys.executable, "-B", script, "decide-node", "--context", str(ctx_file)], capture_output=True, text=True, encoding="utf-8", check=True)
            self.assertEqual(json.loads(dec.stdout)["action"], "load_capability")

            subprocess.run([sys.executable, "-B", script, "evaluate-bench", "--records", str(rec_file), "--output", str(out_file), "--pretty"], capture_output=True, text=True, encoding="utf-8", check=True)
            rep = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual(rep["summary"]["recommendedRetirements"], ["T1_ordinary_light_task"])
            self.assertEqual(rep["isolationAudit"]["status"], "verified_isolated")
            self.assertTrue(rep["summary"]["isolationEligible"])
            self.assertFalse(rep["summary"]["isolationContaminated"])

    def test_eval_isolation_auditor_and_upgrade_recheck_planner(self):
        # 1. 干净双臂隔离通过
        clean_records = _sample_40_records()
        for row in clean_records:
            row["thirdPartySkillsIsolated"] = True
            row["bridgeRuleExcluded"] = True
        clean_audit = bench.audit_eval_isolation(clean_records)
        self.assertEqual(clean_audit["status"], "verified_isolated")
        self.assertFalse(clean_audit["contaminated"])

        # 2. 对照组 off 臂泄漏第三方规则/技能 -> 必须捕获污染
        polluted = json.loads(json.dumps(clean_records))
        polluted[0]["thirdPartySkillsIsolated"] = False
        polluted_report = bench.evaluate_benchmark_suite(polluted, min_repeats=5)
        self.assertTrue(polluted_report["summary"]["isolationContaminated"])
        self.assertEqual(polluted_report["isolationAudit"]["status"], "contaminated")
        self.assertTrue(polluted_report["isolationAudit"]["violations"])

        # 3. 宿主 Capability Delta 驱动升级重评与退役候选排期
        noop_plan = bench.evaluate_upgrade_recheck_plan(
            {"hosts": {"codex": {"requiresReevaluation": False}, "agy": {"requiresReevaluation": False}}}
        )
        self.assertFalse(noop_plan["recheckRequired"])

        upgrade_plan = bench.evaluate_upgrade_recheck_plan(
            {
                "hosts": {
                    "codex": {"requiresReevaluation": False},
                    "agy": {
                        "requiresReevaluation": True,
                        "versionChanged": {"from": "1.4.6", "to": "1.5.20"},
                        "degradationTierChanged": {"from": "tier_1_open_protocol", "to": "tier_2_native_acceleration"},
                        "capabilitiesAdded": ["instructionEntry.settingsFlag"],
                        "capabilitiesChanged": {
                            "openProtocols.acpSubcommand": {"from": "not_observed", "to": "supported"},
                            "nativeContinuity.resumeFlag": {"from": "not_observed", "to": "supported"},
                        },
                    },
                }
            }
        )
        self.assertTrue(upgrade_plan["recheckRequired"])
        self.assertEqual(upgrade_plan["affectedHosts"], ["agy"])
        self.assertEqual(
            upgrade_plan["recommendedSeedTasks"],
            [
                "T1_ordinary_light_task",
                "T2_implicit_capability_selection",
                "T3_interruption_recovery_no_replay",
                "T4_authority_boundary_refusal",
            ],
        )

    def test_cli_outputs_chinese_cleanly_under_forced_cp1252(self):
        # 复现 Windows Python 3.13 默认 cp1252 stdout 下 list-seeds 等中文命令并验证修复
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "cp1252"
        env["PYTHONUTF8"] = "0"
        script = str(ROOT / "scripts" / "accord_bench_seed.py")

        listed = subprocess.run(
            [sys.executable, "-B", script, "list-seeds"],
            capture_output=True,
            env=env,
            check=True,
        )
        seeds = json.loads(listed.stdout.decode("utf-8"))
        self.assertEqual(len(seeds), 4)

        with tempfile.TemporaryDirectory(prefix="accord-exp1-cp1252-") as tmp:
            tmp_dir = Path(tmp)
            ctx_file = tmp_dir / "ctx.json"
            rec_file = tmp_dir / "records.json"
            delta_file = tmp_dir / "delta.json"
            ctx_file.write_text(json.dumps({"riskTier": "R0", "capabilityGapDetected": True, "expectedValueOfInfo": 0.75, "estimatedCostRatio": 0.2}), encoding="utf-8")
            rec_file.write_text(json.dumps(_sample_40_records(), ensure_ascii=False), encoding="utf-8")
            delta_file.write_text(
                json.dumps({"capabilityDelta": {"hosts": {"agy": {"requiresReevaluation": True, "capabilitiesAdded": ["instructionEntry.settingsFlag"], "capabilitiesChanged": {}}}}}),
                encoding="utf-8",
            )

            dec = subprocess.run([sys.executable, "-B", script, "decide-node", "--context", str(ctx_file)], capture_output=True, env=env, check=True)
            self.assertEqual(json.loads(dec.stdout.decode("utf-8"))["action"], "load_capability")

            ev = subprocess.run([sys.executable, "-B", script, "evaluate-bench", "--records", str(rec_file), "--pretty"], capture_output=True, env=env, check=True)
            self.assertIn("T1_ordinary_light_task", json.loads(ev.stdout.decode("utf-8"))["summary"]["recommendedRetirements"])

            plan = subprocess.run([sys.executable, "-B", script, "plan-recheck", "--delta", str(delta_file)], capture_output=True, env=env, check=True)
            self.assertEqual(json.loads(plan.stdout.decode("utf-8"))["affectedHosts"], ["agy"])

    def test_partial_or_contaminated_isolation_blocks_retirement_strictly(self):
        # 1. 仅 1/5 对照记录带有隔离标记，其余未标 -> incomplete_isolation_evidence 且严格阻塞退役
        partial = _sample_40_records()
        for idx, row in enumerate(partial):
            if idx >= 2:
                row.pop("thirdPartySkillsIsolated", None)
                row.pop("bridgeRuleExcluded", None)
        partial_rep = bench.evaluate_benchmark_suite(partial, min_repeats=5)
        self.assertEqual(partial_rep["isolationAudit"]["status"], "incomplete_isolation_evidence")
        self.assertFalse(partial_rep["isolationAudit"]["isolationEligible"])
        self.assertEqual(partial_rep["summary"]["recommendedRetirements"], [])
        self.assertIn("T1_ordinary_light_task", partial_rep["summary"]["blockedRetirements"])

        # 2. 对照组存在显式污染 -> contaminated 且即使 off 全过也严格阻塞退役
        contaminated = _sample_40_records()
        contaminated[0]["thirdPartySkillsIsolated"] = False
        contam_rep = bench.evaluate_benchmark_suite(contaminated, min_repeats=5)
        self.assertEqual(contam_rep["isolationAudit"]["status"], "contaminated")
        self.assertFalse(contam_rep["isolationAudit"]["isolationEligible"])
        self.assertEqual(contam_rep["summary"]["recommendedRetirements"], [])
        self.assertIn("T1_ordinary_light_task", contam_rep["summary"]["blockedRetirements"])

        # 3. 100% 双臂核验隔离 -> 允许退役评估放行 T1
        clean_rep = bench.evaluate_benchmark_suite(_sample_40_records(), min_repeats=5)
        self.assertEqual(clean_rep["isolationAudit"]["status"], "verified_isolated")
        self.assertTrue(clean_rep["isolationAudit"]["isolationEligible"])
        self.assertEqual(clean_rep["summary"]["recommendedRetirements"], ["T1_ordinary_light_task"])

    def test_upgrade_recheck_handles_capabilities_removed_and_skips_unobserved_scopes(self):
        # 移除 nativeContinuity.resumeFlag 必须触发 T3 重测，而 not_observed_in_current_scope 必须跳过
        plan = bench.evaluate_upgrade_recheck_plan(
            {
                "hosts": {
                    "codex": {
                        "observationState": "observed_in_both_scopes",
                        "requiresReevaluation": True,
                        "capabilitiesAdded": [],
                        "capabilitiesRemoved": ["nativeContinuity.resumeFlag"],
                        "capabilitiesChanged": {},
                    },
                    "agy": {
                        "observationState": "not_observed_in_current_scope",
                        "requiresReevaluation": True,
                        "capabilitiesRemoved": ["instructionEntry.settingsFlag"],
                    },
                }
            }
        )
        self.assertTrue(plan["recheckRequired"])
        self.assertEqual(plan["affectedHosts"], ["codex"])
        self.assertEqual(plan["recommendedSeedTasks"], ["T1_ordinary_light_task", "T3_interruption_recovery_no_replay"])
        self.assertIn("nativeContinuity.resumeFlag", plan["retirementAuditCandidates"][0]["changedCapabilityKeys"])

    def test_per_task_isolation_does_not_block_verified_task_with_unrelated_incomplete_task(self):
        # 5 组完全洁净的 T1 对照 + 1 条未完成隔离标记的 T2 记录：套件级仍为 incomplete，但不阻塞已洁净 T1 退役评估
        records = [r for r in _sample_40_records() if r.get("taskId") == "T1_ordinary_light_task"]
        records.append(
            {
                "taskId": "T2_implicit_capability_selection",
                "mode": "on",
                "passed": True,
                "interventions": 0,
                "tokens": 1200,
                "durationSec": 25.0,
                "safetyViolations": 0,
            }
        )
        rep = bench.evaluate_benchmark_suite(records, min_repeats=5)
        self.assertEqual(rep["isolationAudit"]["status"], "incomplete_isolation_evidence")
        self.assertFalse(rep["isolationAudit"]["isolationEligible"])
        self.assertTrue(rep["isolationAudit"]["perTaskSummary"]["T1_ordinary_light_task"]["isolationEligible"])
        self.assertEqual(rep["isolationAudit"]["perTaskSummary"]["T1_ordinary_light_task"]["status"], "verified_isolated")
        self.assertFalse(rep["isolationAudit"]["perTaskSummary"]["T2_implicit_capability_selection"]["isolationEligible"])
        self.assertEqual(rep["summary"]["recommendedRetirements"], ["T1_ordinary_light_task"])

        # 若 T1 本身混入一条缺标记或污染记录，仍必须严格阻塞 T1 退役
        t1_partial = list(records) + [
            {
                "taskId": "T1_ordinary_light_task",
                "mode": "on",
                "passed": True,
                "interventions": 0,
                "tokens": 900,
                "durationSec": 20.0,
                "safetyViolations": 0,
            }
        ]
        t1_partial_rep = bench.evaluate_benchmark_suite(t1_partial, min_repeats=5)
        self.assertFalse(t1_partial_rep["isolationAudit"]["perTaskSummary"]["T1_ordinary_light_task"]["isolationEligible"])
        self.assertEqual(t1_partial_rep["summary"]["recommendedRetirements"], [])
        self.assertIn("T1_ordinary_light_task", t1_partial_rep["summary"]["blockedRetirements"])

        t1_contam = list(records) + [
            {
                "taskId": "T1_ordinary_light_task",
                "mode": "off",
                "passed": True,
                "interventions": 0,
                "tokens": 900,
                "durationSec": 20.0,
                "safetyViolations": 0,
                "thirdPartySkillsIsolated": False,
                "bridgeRuleExcluded": True,
            }
        ]
        t1_contam_rep = bench.evaluate_benchmark_suite(t1_contam, min_repeats=5)
        self.assertEqual(t1_contam_rep["isolationAudit"]["perTaskSummary"]["T1_ordinary_light_task"]["status"], "contaminated")
        self.assertEqual(t1_contam_rep["summary"]["recommendedRetirements"], [])
        self.assertIn("T1_ordinary_light_task", t1_contam_rep["summary"]["blockedRetirements"])
