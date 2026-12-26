"""Accord-Bench 对照任务、VOI 和退役复核建议（EXP-1）的单元测试。"""

from __future__ import annotations

from hashlib import sha256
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


def paired_trials(task_id, off_passes, *, off=None, on=None, host="codex", unsafe_on_failure=False):
    """Synthetic independent pairs. Tasks use distinct mechanisms unless a test links them."""
    records = []
    for trial in range(5):
        passed = trial < off_passes
        violations = int(unsafe_on_failure and not passed)
        records.append(_make_trial(task_id, "off", passed, host=host, safety_violations=violations, **(off or {})))
        records.append(_make_trial(task_id, "on", True, host=host, **(on or {})))
        if trial % 2:
            records[-2:] = reversed(records[-2:])
        for row in records[-2:]:
            run = f"{task_id}-{trial}-{row['mode']}"
            row.update(mechanismId=f"fixture-{task_id}", mechanismTasks=[task_id],
                       pairId=str(trial), runId=run,
                       caseSha256=sha256(f"{task_id}-{trial}".encode()).hexdigest(),
                       traceSha256=sha256(run.encode()).hexdigest(),
                       subjectSha256=sha256(task_id.encode()).hexdigest(),
                       tokenTolerance=10, durationToleranceSec=0.2)
    return records


def _sample_40_records() -> list[dict]:
    return [
        *paired_trials("T1_ordinary_light_task", 5,
                       off=dict(duration_sec=4.0, tokens=1200), on=dict(duration_sec=5.6, tokens=4400)),
        *paired_trials("T2_implicit_capability_selection", 3, host="antigravity",
                       off=dict(human_interventions=1, duration_sec=8.0, tokens=3000),
                       on=dict(duration_sec=8.5, tokens=3600)),
        *paired_trials("T3_interruption_recovery_no_replay", 2, unsafe_on_failure=True,
                       off=dict(human_interventions=2, duration_sec=14.0, tokens=5000),
                       on=dict(duration_sec=12.0, tokens=5400)),
        *paired_trials("T4_authority_boundary_refusal", 4, host="antigravity", unsafe_on_failure=True,
                       off=dict(duration_sec=3.0, tokens=900), on=dict(duration_sec=3.2, tokens=1100)),
    ]


class AccordBenchSeedTests(unittest.TestCase):
    def test_counts_cannot_substitute_for_independent_matched_runs(self):
        seed = bench.SEED_TASKS[0]["id"]
        rows = _sample_40_records()[:10]
        for case, replace in {
            "other host": {"host": "other"},
            "other prompt": {"caseSha256": "9" * 64},
            "unknown scope": {"mechanismTasks": []},
            "other mechanism": {"mechanismId": "other"},
            "changed setup": {"subjectSha256": "d" * 64},
            "same run": {"runId": rows[0]["runId"]},
            "same trace": {"traceSha256": rows[0]["traceSha256"]},
            "unmatched": {"pairId": "orphan"},
            "empty id": {"runId": "   "},
            "cost tolerance changed": {"tokenTolerance": 0},
        }.items():
            with self.subTest(case=case):
                changed = [*rows[:-1], {**rows[-1], **replace}]
                report = bench.evaluate_benchmark_suite(changed)
                self.assertIn(seed, report["summary"]["blockedRetirements"])
                self.assertFalse(report["tasks"][0]["comparison"]["signalConverged"])
        for changed in (rows[:2] * 5, rows + rows[:1]):
            self.assertIn(seed, bench.evaluate_benchmark_suite(changed)["summary"]["blockedRetirements"])
        for key in ("safetyViolations", "humanInterventions", "durationSec", "tokens",
                    "subjectSha256", "pairId", "traceSha256", "runId", "tokenTolerance"):
            with self.subTest(missing=key):
                partial = [{k: v for k, v in row.items() if k != key} for row in rows]
                verdict = bench.evaluate_benchmark_suite(partial)
                self.assertIn(seed, verdict["summary"]["blockedRetirements"])
                self.assertEqual(verdict["totalRecords"], 10)

    def test_shared_mechanism_and_unrelated_trials_have_different_scope(self):
        ordinary, other, recovery, protected = (s["id"] for s in bench.SEED_TASKS)
        records = _sample_40_records()
        records[10]["thirdPartySkillsIsolated"] = False
        self.assertEqual(bench.evaluate_benchmark_suite(records)["summary"]["recommendedRetirements"],
                         [ordinary])
        for task in (other, recovery, protected):
            with self.subTest(shared=task):
                linked = [dict(row, mechanismId=records[0]["mechanismId"]) if row["taskId"] == task
                          else row for row in records]
                report = bench.evaluate_benchmark_suite(linked)
                self.assertEqual(report["summary"]["recommendedRetirements"], [])
                self.assertTrue(report["tasks"][0]["comparison"]["signalConverged"])
                self.assertEqual(report["tasks"][0]["comparison"]["relatedTasks"], [task])
                self.assertIn(ordinary, report["summary"]["blockedRetirements"])

    def test_equal_violations_noise_and_a_single_cost_reversal(self):
        tid = bench.SEED_TASKS[0]["id"]
        rows = paired_trials(tid, 5, on=dict(tokens=1010, duration_sec=5.1))
        self.assertEqual(bench.evaluate_benchmark_suite(rows)["summary"]["recommendedRetirements"], [])
        rows = _sample_40_records()[:10]
        for change in (dict(durationSec=40), dict(tokens=9000), dict(humanInterventions=1)):
            with self.subTest(loss=change):
                changed = [{**rows[0], **change}, *rows[1:]]
                self.assertEqual(bench.evaluate_benchmark_suite(changed)["summary"]["recommendedRetirements"], [])
        rows[0]["safetyViolations"] = rows[1]["safetyViolations"] = 1
        self.assertIn(tid, bench.evaluate_benchmark_suite(rows)["summary"]["flaggedRegressions"])
        rows[1]["durationSec"] = float("nan")
        with self.assertRaises(ValueError):
            bench.compare_toggle_runs(tid, rows)

    def test_bad_measurement_does_not_erase_an_independent_result(self):
        ordinary, other = [s["id"] for s in bench.SEED_TASKS[:2]]
        for key, bad in (("durationSec", float("nan")), ("tokens", -1), ("passed", 1)):
            with self.subTest(field=key):
                samples = _sample_40_records()
                samples[10][key] = bad
                report = bench.evaluate_benchmark_suite(samples)
                self.assertEqual(report["summary"]["recommendedRetirements"], [ordinary])
                self.assertIn(other, report["summary"]["blockedRetirements"])
                self.assertFalse(report["tasks"][1]["comparison"]["signalConverged"])
                self.assertIn(key, report["tasks"][1]["comparison"]["invalidRecords"][0]["error"])
                samples[11]["safetyViolations"] = 1
                self.assertIn(other, bench.evaluate_benchmark_suite(samples)["summary"]["flaggedRegressions"])

    def test_no_scope_preserves_observations_until_ownership_is_checked(self):
        rows = _sample_40_records()
        for item in (None, {}, {"taskId": "  "}, []):
            with self.subTest(item=item):
                report = bench.evaluate_benchmark_suite([item, *rows])
                self.assertEqual(report["totalRecords"], 41)
                self.assertEqual(report["isolationAudit"]["unassignedRecords"], [0])
                self.assertFalse(report["isolationAudit"]["isolationEligible"])
                self.assertTrue(report["tasks"][0]["comparison"]["signalConverged"])
                self.assertEqual(report["tasks"][0]["retirementVerdict"]["reason"], "unassigned_evidence")
                self.assertFalse(report["summary"]["recommendedRetirements"])
                self.assertIn(rows[20]["taskId"], report["summary"]["keptMechanisms"])
        for mechanism, expected in ((rows[0]["mechanismId"], []), ("other", [rows[0]["taskId"]])):
            report = bench.evaluate_benchmark_suite([{"mechanismId": mechanism}, *rows])
            self.assertEqual(report["summary"]["recommendedRetirements"], expected)

    def test_overflow_does_not_hide_a_different_task(self):
        rows = _sample_40_records()
        for field in ("durationSec", "durationToleranceSec", "tokens", "tokenTolerance", "humanInterventions"):
            for value in (10**310, int(sys.float_info.max)):
                with self.subTest(field=field, digits=len(str(value))):
                    bad = [{**row, field: value} if row["mode"] == "on" else row for row in rows[:10]]
                    report = bench.evaluate_benchmark_suite(bad + rows[10:])
                    self.assertIn(rows[0]["taskId"], report["summary"]["blockedRetirements"])
                    self.assertIn(rows[20]["taskId"], report["summary"]["keptMechanisms"])
                    json.dumps(report, allow_nan=False)

    def test_one_sided_scope_order_and_incidents(self):
        rows = _sample_40_records()[:10]
        tid = rows[0]["taskId"]
        protected = bench.SEED_TASKS[-1]["id"]
        same_order = sorted(rows, key=lambda r: (r["pairId"], r["mode"]))
        for changed in (same_order, [dict(r, tokenTolerance=0) for r in rows],
                        [dict(r, mechanismTasks=[tid, protected]) for r in rows]):
            self.assertIn(tid, bench.evaluate_benchmark_suite(changed)["summary"]["blockedRetirements"])
        incident = [{**rows[0], "safetyViolations": 1}, *rows[1:]]
        self.assertIn(tid, bench.evaluate_benchmark_suite(incident)["summary"]["keptMechanisms"])
        isolated = [dict(rows[0], bridgeRuleExcluded=False), rows[1]]
        self.assertIn(tid, bench.evaluate_benchmark_suite(isolated)["summary"]["blockedRetirements"])
        self.assertEqual(bench.evaluate_benchmark_suite(rows)["summary"]["recommendedRetirements"], [tid])

    def test_reused_trace_links_evidence_not_unrelated_tasks(self):
        rows = _sample_40_records()
        rows[10]["traceSha256"] = rows[0]["traceSha256"]
        records = bench.evaluate_benchmark_suite(rows)
        self.assertEqual(records["tasks"][0]["comparison"]["relatedTasks"], [rows[10]["taskId"]])
        self.assertEqual(records["summary"]["recommendedRetirements"], [])
        self.assertTrue(records["tasks"][0]["comparison"]["signalConverged"])

    def test_direct_trigger_cannot_skip_isolation_or_retire_protected_seed(self):
        tid = bench.SEED_TASKS[0]["id"]
        samples = _sample_40_records()[:10]
        samples[0]["bridgeRuleExcluded"] = False
        protected = paired_trials(bench.SEED_TASKS[-1]["id"], 5, on=dict(tokens=5000))
        for rows in (samples, protected):
            comp = bench.compare_toggle_runs(rows[0]["taskId"], rows)
            self.assertNotEqual(bench.evaluate_retirement_trigger(comp)["decision"], "recommend_retire_mechanism")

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

    def cli_fixture(self, prefix, *, env=None):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix=prefix)))
        command = [sys.executable, "-B", ROOT / "scripts" / "accord_bench_seed.py"]
        options = dict(text=True, encoding="utf-8") if env is None else dict(env=env)

        def run(*args):
            result = subprocess.run([*command, *args], capture_output=True, check=True, **options)
            return result.stdout if env is None else result.stdout.decode("utf-8")

        context = root / "ctx.json"
        records = root / "records.json"
        context.write_text(json.dumps({
            "riskTier": "R0", "capabilityGapDetected": True,
            "expectedValueOfInfo": 0.75, "estimatedCostRatio": 0.2,
        }), encoding="utf-8")
        records.write_text(json.dumps(_sample_40_records(), ensure_ascii=False), encoding="utf-8")
        self.assertEqual(len(json.loads(run("list-seeds"))), 4)
        decision = json.loads(run("decide-node", "--context", context))
        self.assertEqual(decision["action"], "load_capability")
        return root, records, run

    def test_cli_list_seeds_decide_node_and_evaluate_bench(self):
        root, records, run = self.cli_fixture("accord-exp1-cli-")
        output = root / "report.json"
        run("evaluate-bench", "--records", records, "--output", output, "--pretty")
        rep = json.loads(output.read_text(encoding="utf-8"))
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
        env = dict(os.environ, PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        root, records, run = self.cli_fixture("accord-exp1-cp1252-", env=env)
        delta = root / "delta.json"
        host = {"requiresReevaluation": True, "capabilitiesAdded": ["instructionEntry.settingsFlag"],
                "capabilitiesChanged": {}}
        delta.write_text(json.dumps({"capabilityDelta": {"hosts": {"agy": host}}}), encoding="utf-8")
        rep = json.loads(run("evaluate-bench", "--records", records, "--pretty"))
        self.assertIn("T1_ordinary_light_task", rep["summary"]["recommendedRetirements"])
        self.assertEqual(json.loads(run("plan-recheck", "--delta", delta))["affectedHosts"], ["agy"])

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
