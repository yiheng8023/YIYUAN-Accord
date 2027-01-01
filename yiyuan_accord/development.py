"""Development-contract conformance, not a runtime or a behavior evaluator.

The post-release successor has its own semantics and unverified functional
obligations. Historical validation remains separate and is not promoted by
this check. These versioned checks bind their phase, not every future form.
"""

from pathlib import Path
from datetime import datetime
from hashlib import sha256
import json
import re
import subprocess
from urllib.parse import urlsplit

from .identity import (_bounded_git_bytes, _bounded_regular_bytes, _strict_json_object,
                       external_product_references_errors)
from .guardrails import check_generated_projection, projection_package
from .obligation_evidence import (supplement_basis, _supplement_basis, selected_executor_site,
                                  supplement_current_valid, supplement_executor_matches)
from .admission import (CURRENT_SCHEMA, DUAL_HOST_TARGETS, required_v33_hosts, _git, _integration_blockers,
                        _entry_selection, _entry_selection_report, _text as _admission_text,
                        _PROJECTION_FILE_FIELDS, _assessment_package_snapshot, _batch_blobs,
                        _CURRENT_REVIEW_FILES, _execution_dependencies_changed,
                        _origin_declaration, _reuse_definition, _selected_package_files_unchanged,
                        _PREVIOUS_CONTINUITY_POLICY, _hash, _episode_matches, _execution_id, _recall_summary, _requires_recall,
                        _acceptance_progress, _case_binding_summary, _scope_coverage,
                        _binds_direct_package, _package_reuse, _requires_reuse_record, _sparse_package_files, _scope_cases_covered,
                        admission_contract_errors, case_bindings, declaration_case_binding_summary, entry_evidence_role,
                        evidence_subject, obligation_sources, derived_findings, _entry_selection, _independent_obligation,
                        _INDEPENDENT_OBLIGATION_POLICY, current_applicability_matches, retained_origin_matches)


DEVELOPMENT_FILE = "product/development.json"
PLAN_FILE = "docs/operations/PLAN-v3.2.md"
V5_SCHEMA = "yiyuan-accord-development/v5"
# Reviewed formats only. Release authority and readiness are separate checks.
_V33_REVIEWED_TARGETS = (*(f"3.3.{patch}" for patch in range(22)), *DUAL_HOST_TARGETS)
_QUALIFICATION_TARGETS = ("3.3.21", *DUAL_HOST_TARGETS)
PREVIOUS_DEVELOPMENT = "cf13486db9e5d0e9a6eef2d9df187d5e0405ee88:product/development.json"
V5_DOCUMENTS = {name: f"docs/operations/{name}-v3.3.md"
                for name in ("BASELINE", "PLAN", "PROCEDURE", "ACCEPTANCE")}
_PREDECESSOR = re.compile(
    r"([0-9a-f]{40}):product/program\.json#/maintenanceCycle/closeoutSnapshot"
)
_BASELINE_FILES = (
    "product/constitution.json", "product/program.json",
    "product/acceptance.json", "product/reshaping-guidance.json",
    "evals/golden-tasks.json",
)
# Each supported generation binds one reviewed fixed-order reference retirement.
_RETIRED_PROMPT_DIGESTS = {
    "yiyuan-accord-development/v4": "d2e8411f3f6a8ae9cf0f52109dc74e1c9835fd109a24e6470cbb7aab8f339e78",
    V5_SCHEMA: "fc7d3e8432488c61657549062f26b59652ccc6c4b2c80e01b08f5187cff5884c",
}
_DUTY_FIELDS = set(
    "id name goldenTasks activationWhen requiredOutcome normalEntry "
    "failureOracle dependsOn assessment evidence".split()
)
_SUCCESS_STATES = {
    "responsibilities-accounted", "function-verified", "outcome-complete",
    "safely-stopped", "value-supported",
}
# Coverage of the approved source slice, not a universal or permanent catalogue.
_BASELINE_DUTIES = set(
    "goal-authority-correction environment-and-self-exposure research-learning-and-reuse "
    "relations-routing-and-form execution-configuration-and-code premise-and-consistency "
    "correction-and-evolution recovery-and-rollback context-and-task-continuity "
    "resources-and-cleanup package-lifecycle native-replacement-and-retirement "
    "verification-and-value".split()
)
# Retained publication conditions, distinct from the current user's authority.
_RELEASE_CONDITIONS = {
    "all-in-scope-changes-committed-and-exact-candidate-pushed": "完整改动已提交并推送精确候选",
    "all-required-functional-and-quality-acceptance": "必要功能与质量验收全部成立",
    "fresh-exact-package-and-affected-host-evidence": "精确包及受影响宿主具有新鲜证据",
    "independent-review-and-hosted-checks": "独立评审及托管检查通过",
    "exact-candidate-and-canonical-target-verification": "精确候选与正式发布目标核对一致",
    "ordered-publication-poststate-and-task-residue-closure": "按序发布并核验公共后态及任务残留",
    "release-notes-match-exact-candidate-and-evidence": "更新日志与精确候选及证据相符",
}

# Only this decision binds these further conditions. The historical v4
# renderer and other targets retain their own release authority.
_RELEASE_3325 = {
    "antigravity-review-of-same-candidate-before-pr-merge",
    "pr-integration-and-recheck-of-integrated-revision",
    "existing-scope-installation-and-effect-verification",
}


def development_is_declared(root):
    root = Path(root)
    path = root / DEVELOPMENT_FILE
    instructions, state = _bounded_regular_bytes(root / "AGENTS.md")
    return (path.exists() or path.is_symlink()
            or state is None and DEVELOPMENT_FILE.encode() in instructions)


def development_observations(root, contract):
    """Read explicitly retained history, never current authority or acceptance.

    Inline declarations keep their original form. A reference resolves exactly
    one immutable Git source under the existing source bound, without recursive
    loading or a runtime dependency on history.
    """
    if not isinstance(contract, dict):
        raise ValueError("historical observation declaration is invalid")
    if "historicalDevelopmentObservations" not in contract:
        rows = contract.get("developmentObservations")
        if not isinstance(rows, list):
            raise ValueError("historical observations are not declared")
        return rows
    reference = contract["historicalDevelopmentObservations"]
    if ("developmentObservations" in contract or not isinstance(reference, dict)
            or set(reference) != {"snapshot", "observationsSha256", "observationCount", "claimLimit"}
            or not isinstance(reference.get("snapshot"), str)
            or not isinstance(reference.get("observationsSha256"), str)
            or re.fullmatch(r"[0-9a-f]{64}", reference["observationsSha256"]) is None
            or type(reference.get("observationCount")) is not int or reference["observationCount"] <= 0
            or not _text(reference.get("claimLimit"))):
        raise ValueError("historical observation reference is invalid or ambiguous")
    match = re.fullmatch(r"([0-9a-f]{40}):product/development\.json#/developmentObservations",
                         reference["snapshot"])
    if match is None:
        raise ValueError("historical observation reference must name its exact immutable source")
    try:
        _bounded_git_bytes(root, ("merge-base", "--is-ancestor", match[1], "HEAD"))
        original = _strict_json_object(_bounded_git_bytes(
            root, ("show", f"{match[1]}:{DEVELOPMENT_FILE}"), limit=1_000_000).decode("utf-8"))
    except (OSError, subprocess.SubprocessError, ValueError, UnicodeError) as error:
        raise ValueError("historical observation source is unavailable") from error
    rows = original.get("developmentObservations")
    if not isinstance(rows, list) or len(rows) != reference["observationCount"]:
        raise ValueError("historical observation source or count differs")
    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False).encode("utf-8")
    if sha256(canonical).hexdigest() != reference["observationsSha256"]:
        raise ValueError("historical observation source digest differs")
    return rows


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _strings(value, *, empty=False):
    return (isinstance(value, list) and (empty or bool(value))
            and all(_text(item) for item in value)
            and len(value) == len(set(value)))


def delivery_adapter_contract(adapter_id, package_id, *, development_schema=None, startup_entry=False, carrier_handoff=False, native_state_mcp=False, carrier_session=False, meta_guidance=False, input_state_notice=False, native_onboarding=False, tool_failure_feedback=False, desktop_runtime_launcher=False, package_version=None):
    """Describe this development package, not a mandatory product mechanism."""
    if adapter_id == "antigravity":
        return None  # The host reads the generated rule directly.
    package_baseline = (package_version.split("+")[0].split("-")[0]
                        if isinstance(package_version, str) else None)
    contract = {
        "schema": 2, "productId": "yiyuan-accord", "packageId": package_id,
        "adapterId": adapter_id, "entry": "host-skill",
        "ordinaryPrerequisites": [],
        "optionalContinuityHint": "session-start-invalidation",
        "optionalHintDependency": "host-path-node",
        "persistentProcessAdded": False, "persistentStateAdded": True,
        "requiresFixedHostVersion": False, "behaviorEvidenceState": "unverified",
        "optionalTaskCheckpoint": {
            "entry": "runtime/task-checkpoint.cjs",
            "prerequisites": ["host-path-node", "supported-native-task-hooks"],
            "nativeEvents": ["UserPromptSubmit", "Stop", "SessionEnd"]
                + (["Interrupt"] if adapter_id == "codex" else []),
            "scope": "session-and-workspace-bound-file-predicates",
            "effect": "inspect-local-results-and-request-supported-stop-continuation",
            "verification": "same-byte-predicates-and-post-collection-stability; no-external-writer-lock",
            "recovery": "input-failure-watermarks-outside-lock; current-native-replay-with-derived-epoch; unpersistable-loss-remains-unknown",
            "state": "input-hooks-maintain-receipts-even-without-binding; checkpoints-and-failure-watermarks",
            "cleanup": "unbound-reconciled-receipts-on-session-end-or-matched-caller; preserve-unfinished-checkpoints; watermarks-until-owning-state-directory-retirement",
            "authority": "caller-reconciles-user-intent-and-predicate-adequacy",
        },
    }
    if adapter_id == "codex" and development_schema == V5_SCHEMA:
        if native_state_mcp:
            contract["persistentProcessAdded"] = True
            contract["nativeTaskStateMcp"] = {
                "configuration": ".mcp.json", "entry": "runtime/native-state-mcp.cjs",
                "transport": "host-managed-stdio", "tool": "inspect_task_state",
                "inputTool": "read_task_input",
                "stateTool": "manage_task_state",
                "stateWrite": "root-native-metadata-bound bind/pause/retire/reconcile-input/renew-input-origin; caller epoch/revision retained; native turn checked at read and publication; reasons are not authorization; no business-file write or host-mode change",
                "inputRead": "root-native-metadata-bound bounded Unicode pages and selected native source parts with receipt-bound cursors; preserve input-loss/resume/interruption flags; captured input is not complete history, replay or authority",
                "scope": "calling-thread-metadata-and-explicit-caller-selected-workspace",
                "effect": "read-or-manage-existing-task-checkpoint; optional-context-assessment-is-read-only",
                "identity": "Codex callId and x-codex-turn-metadata; root-thread-only-checkpoint-access; descendant-shared-session-remains-unavailable; metadata-is-not-authentication",
                "storage": "existing-task-checkpoint-only",
                "context": "includeContext boolean defaults false; current identity from MCP metadata; recordedHostVersion remains separate; mismatched input stays unknown",
                "assessment": "optional contextAssessment reuses assess-context with caller-bound epoch/revision/generation, original times and sourced forecasts; fresh native counters; existing transient locks only; no persisted-state mutation or dispatch",
                "lifecycle": "host-start-reload-and-close; releases-plugin-cache-cwd-before-serving; pins-available-context-reader-code-at-runtime-load; process-exits-on-stdin-end; no-listener-or-daemon",
                "limits": "no-identity-storage-or-arbitrary-operation-override; no-input-replay-or-lock-recovery-tool; no-authority-or-whole-completion-claim; no-app-server-control-or-handoff-dispatch",
            }
            if package_baseline in _V33_REVIEWED_TARGETS and package_baseline not in ("3.3.0", "3.3.1"):
                contract["nativeTaskStateMcp"].update({
                    "executionTool": "coordinate_task_execution",
                    "transportConfiguration": {
                        "envVars": ["YIYUAN_ACCORD_TASK_STATE_DIR", "CODEX_HOME", "CODEX_CLI_PATH"]
                                   + (["CODEX_APP_RUNTIME_CLI_PATH"] if desktop_runtime_launcher else []),
                        "startupTimeoutSeconds": 10, "toolTimeoutSeconds": 30,
                    },
                    "effect": "checkpoint reads do not write checkpoint/business files or dispatch; shared handler may stop existing owned execution and retain operation evidence on invalid source; separate explicit bounded execution and independent review",
                    "assessment": "optional contextAssessment reuses assess-context with caller-bound epoch/revision/generation, original times and sourced forecasts; fresh native counters; helper query writes no checkpoint; shared execution-observer effects remain applicable",
                    "storage": "existing-task-checkpoint-plus-task-owned-operation-evidence-and-sqlite",
                    "execution": {
                        "entry": "runtime/native-task-execution.cjs",
                        "capabilityEntry": "runtime/codex-capabilities.cjs",
                        "handoffEntry": "runtime/external-handoff.cjs",
                        "prerequisites": "root-native-metadata; current-active-checkpoint-and-complete-input-for-transfer; authorized-local-cli-and-task-owned-storage; available-node-built-in-sqlite-for-transfer; protected-quiescence-source; root-reviewed-exact-observations",
                        "capabilities": "bounded-native-skill-inventory-and-provenance-preserving-input-preparation; optional-exact-typed-skill-in-first-continuation-with-fresh-enabled-source-policy-check; no-configuration-change-or-model-turn-from-inventory",
                        "metadataQueryWindow": "10-second-query-plus-at-most-three-5-second-cleanup-windows; 30-second-host-tool-budget-preserves-natural-exit-and-recovery-margin",
                        "transfer": "explicit-prepare-commit-release-inspect-read-evidence-review-cancel; default-read-only; optional-declared-checkpoint-output-workspace-write-with-independent-authority-baseline-and-write-prepare-review; natural-readonly-peer-close-and-verified-restricted-cold-resume-before-commit-or-writing; selected-file-snapshots-are-not-OS-allowlist-or-outside-effect-proof; source-state-rechecked-before-effects; uncertain-effects-are-not-replayed",
                        "stoppedRecovery": "reconcile-exact-record-revision-and-state-lease-hashes; current-input-and-authority-plus-independent-known-stopped-review; zero-target-turn-dispatch-source-writer-and-natural-close-only; preserve-original-failure-deadline; no-effect-replay",
                        "targetStoppedRecovery": "separate-reconcile-target; transferred-target-or-exactly-one-completed-readonly-intake-with-source-lease-retained; source-intake-only-source-current-no-new-writer-grant; active-current-source-and-protected-effect-material; exact-record-lease-and-public-scope; read-only-target-facts-rechecked-and-reader-naturally-closed; independent-hash-bound-effects-and-owner-review; atomic-settlement-fence-rotation-and-explicit-source-current-or-target-retained-writer; preserve-original-failure-deadline-ACK-and-effects; unknown-settlement-not-retried; no-target-resume-or-old-turn-replay",
                        "review": "root-independent-judgment-binds-review-id-and-observation-sha256; source-references-are-not-authorization-or-writer-exclusion-proof",
                        "lifecycle": "existing-MCP-process; task-owned-operation-evidence-and-SQLite-writer-fencing; exact-known-closed-terminal-or-proven-no-start-slots-reclaimable; pending-unknown-or-unsettled-targets-held; close-cancels-owned-work; retained-evidence-is-not-auto-deleted",
                        "limits": "no-default-GUI-connection-or-timing; no-permission-escalation; no-automatic-authority-inference; no-archive-or-parent-checkpoint-transfer; no-shutdown-survival-or-whole-A05-acceptance-claim",
                    },
                    "limits": "no-identity-storage-or-arbitrary-operation-override; no-input-replay-or-lock-recovery-tool; no-authority-or-whole-completion-claim; no-source-GUI-control-or-automatic-transfer",
                })
                if package_baseline == "3.3.25":
                    contract["nativeTaskStateMcp"]["execution"]["conditionalPreparation"] = (
                        "prepare-if-needed uses the current native window, sourced forecast and in-place recovery "
                        "judgment. A verified reserve and independent review precede delivery. No automatic release.")
        if carrier_handoff:
            contract["optionalCarrierHandoff"] = {
                "entry": "runtime/carrier-handoff.cjs",
                "kind": "caller-injected-native-adapter",
                "prerequisites": ["host-path-node", "surviving-authorized-app-server-controller",
                    "bounded-ordered-native-transport", "durable-scope-aware-cas-recorder",
                    "independent-current-authority-and-effect-verifier"],
                "effect": "quiesce-source; fresh-read-only-intake; verified-writer-transfer; bounded-continuation; verified-source-unsubscribe",
                "sourceProposal": "prepareHandoff records a bound native tool proposal without dispatch; one-shot outer dispatch requires exact successful tool and source-turn receipts plus current bindings; same recorder and lease; no automatic crash replay",
                "continuationReconciliation": "reconcileContinuation correlates a bound unknown first-continuation receipt, full native user inputs for every intake and reviewed continuation, independent verification and any retained owner decision with its original terminal turn and current guard, then uses the existing recorder CAS/readback; retains original failure and writer; repeated matching records are snapshots only; no new turn, source release or execution permission",
                "reconciledFinalization": "finalizeReconciledHandoff requires an acknowledged reconciled revision/lease/receipt digest and fresh independent authority, pause, effect and writer checks; no repeated continuation or source resume; same-connection unsubscribe or independently evidenced prior-controller closure; exact CAS/readback, separate owner release and writer evidence before settlement, correction checks through restoration; uncertain effects are not replayed",
                "proposalEvents": "runHandoffProposal subscribes from the exact request anchor, replies once, correlates ordered native receipts and dispatches through the same core; monitors source drift through completion; releases only its listener; caller retains journal and connection",
                "ownedConnection": "runtime/codex-connection.cjs accepts caller-owned Node stdio streams or an already-open standard WebSocket; bounded RPC, exact request-anchor replay and live events, native context from the same journal; no spawn, authentication, durable recorder, semantic verifier or automatic timing",
                "sourceContextQuery": "optional CONTEXT_OBSERVATION_TOOL and replyContext expose read-only signals to the actual calling source; argument identity overrides and unrelated namespaces are rejected; unknown remains unknown and cannot authorize transfer",
                "limits": "no-process-or-hook-startup; no-automatic-timing-or-default-Desktop-control; no-goal-activation; no-archive-or-delete; ambiguous-effects-require-reconciliation; unsubscribe-is-not-unload",
            }
            if carrier_session:
                contract["optionalCarrierHandoff"]["sourceSession"] = {
                    "entry": "runtime/codex-session.cjs",
                    "effect": "create-source-with-context-and-proposal-tools; bind-scope; start-owner-selected-turns; pump-source-and-intake-requests; dispatch-verified-transfer; explicitly-adopt-verified-target-for-next-transfer",
                    "ownership": "borrow-initialized-authorized-connection-and-recorder; preserve-other-tools; owner-handles-other-requests; do-not-close-borrowed-resources",
                    "targetAdoption": "same-controller-own-completed-transfer-only; exact-final-record-and-tools; fresh-idle-persistent-native-target; independent-current-authority-and-effect-verdict; once-only-settle-with-readback; retain-history-and-fence-old-lease",
                    "controllerRestoration": "settled-transfer-or-owner-reconciled-known-source; explicit-acknowledged-inactive-scope-basis; readScopeTransfer-requires-latest-ordered-transfer-or-verified-empty-history; source-origin-binding-and-native-tool-evidence; retain-owner-correction-on-failed-source-and-settled-target; independently-quiesced-prior-controller-and-reconciled-effects; claim-and-readback-before-native-resume; summary-reads-and-excludeTurns; verified-current-settings-history-and-native-tools; final-token-readback; old-basis-and-stale-executor-rejected",
                    "limits": "caller-supplies-current-authority-plan-and-independent-verifier; uncertain-effects-require-reconciliation-not-retry; no-active-transfer-or-arbitrary-crash-replay; no-arbitrary-thread-adoption; no-ordinary-GUI-control-or-whole-A05-acceptance",
                }
                contract["optionalCarrierHandoff"]["durableRecorder"] = {
                    "entry": "runtime/carrier-recorder.cjs",
                    "storage": "explicit-caller-owned-SQLite-file; lazy-Node-built-in-node:sqlite; synchronous-FULL; bounded-busy-timeout",
                    "effect": "scope-writer-and-transfer-revision-CAS; fencing-token-rotation; consistent-reopen; explicit-verified-shape-settlement-preserves-target-and-history",
                    "controllerClaim": "claimScope-CAS-matches-an-acknowledged-inactive-scope-and-rotates-only-its-token; preserves-writer-and-history; no-timeout-takeover-or-active-transfer-clear",
                    "limits": "requires-available-DatabaseSync; no-background-service-or-automatic-replay; records-are-not-authorization-or-OS-writer-exclusion; no-unknown-schema-migration",
                }
        contract["entry"] = "direct-native-input-duties"
        contract["ordinaryPrerequisites"] = [
            "host-path-node", "supported-native-task-hooks",
            "enabled-currently-trusted-input-hook",
        ]
        contract["optionalTaskCheckpoint"]["nativeEvents"] = [
            "UserPromptSubmit", "SessionEnd", "Interrupt", "SessionStart"]
        contract["optionalTaskCheckpoint"]["effect"] = "inspect-local-results-and-preserve-unfinished-state"
        contract["optionalTaskCheckpoint"]["resumeReconciliation"] = "SessionStart/resume-gates-old-binding; new-native-input-or-retained-input-replay; caller-rechecks-authority-effects-and-writer; input-loss-replay-remains-strict"
        contract["optionalTaskCheckpoint"]["contextAssessment"] = "assess-context: read-only caller-bound forecasts; native-window-not-occupancy; reserve-takeover-and-recovery; unknown-without-evidence; no-dispatch-or-release-authority"
        contract["optionalTaskCheckpoint"]["contextSignals"] = "--context-signals: caller-owned App Server notifications; connection-and-turn-bound capacity; invalidate-on-reroute-compaction-disconnect-expiry; no-live-occupancy-inference"
        contract["optionalTaskCheckpoint"]["nativeContext"] = "observe-context: bounded read of Hook-bound current rollout metadata; assess-context nativeContext=true consumes fresh response counters and retained-input byte reserve against observed response spans and rebuilds; changed-generation-reassess; missing-is-unknown; no-transcript-text-or-dispatch"
        contract["optionalTaskCheckpoint"]["nativeHostObservation"] = "UserPromptSubmit model/permission_mode snapshots; missing-is-unknown; changed-host-continuation-invalidates-old-readiness-without-new-user-authority; no-collaboration-mode-or-all-settings-inference"
        contract["optionalTaskCheckpoint"]["storage"] = {
            "default": "user-home/.yiyuan-accord/task-state",
            "override": "YIYUAN_ACCORD_TASK_STATE_DIR",
            "legacy": "reuse-exact-session-temporary-state; conflicting-locations-fail-without-merge",
            "write": "flush-file-before-atomic-replacement",
            "limits": "no-cross-session-adoption-wakeup-or-power-loss-guarantee; stored-state-grants-no-authority",
        }
        contract["ordinaryInputParticipation"] = {
            "nativeEvent": "UserPromptSubmit",
            "effect": "inject-necessary-task-duties-without-skill-selection-prerequisite",
            "existingCheckpoint": "inspect-status-and-reconcile-current-input-before-continuing-unfinished-or-paused-work",
            "limits": "advisory-agent-guidance; no-state-transition-or-stop-gate-change; prerequisites-must-hold-in-actual-execution-environment; skill-only-use-does-not-prove-ordinary-input-participation",
            "detailGuidance": "demand-driven-host-skill",
            "contextReentry": "SessionStart/compact restores task duties and a source-recovery cue; preserves input identity, pauses and quarantine; no restored-goal, fresh-authority or completed-takeover claim",
        }
        if startup_entry:
            contract["entry"] = "direct-native-startup-and-input-duties"
            contract["ordinaryPrerequisites"].append("enabled-currently-trusted-startup-hook")
            contract["ordinaryInputParticipation"]["startupEntry"] = (
                "SessionStart/startup and clear inject shared core guidance and same-package detail paths "
                "without reading or writing task-state storage; no receipt, restored state or new authority. "
                "Node and current Hook trust remain prerequisites."
            )
        if tool_failure_feedback and native_state_mcp:
            contract["ordinaryInputParticipation"]["toolFailureFeedback"] = "Trusted Bash PostToolUse checks the completed command ID. Bash/MCP PreToolUse checks recent failures. Both read a 16 KiB tail via accord-state, up to 64 KiB for bound model progress. A failure requires up to 64 KiB of header. Only verified failures return advice."
        if input_state_notice:
            contract["ordinaryInputParticipation"]["effect"] = "capture-input-and-inject-bounded-state-reconciliation-notice"
            contract["ordinaryInputParticipation"]["limits"] = (
                "receipt-is-not-guidance-adoption; full-guidance-owned-by-enabled-trusted-SessionStart-and-SubagentStart; "
                "reuse-applicable-guidance-or-recover-missing-changed-guidance-through-authorized-available-entry; "
                "respect-disabled-components; preserve-input-pause-quarantine-and-unfinished-work"
            )
        if meta_guidance:
            contract["ordinaryInputParticipation"]["metaGuidance"] = {
                "source": "skills/deliver-demand-driven-outcome/references/meta-guidance.md",
                "sourceSha256": "511861ec00a15e051c97221d9d62e9586856a5d659724eff2d2953f002f457bc",
                "sourceBytes": 4444,
                "effect": "full-original-foundation-plus-task-coordination-at-supported-entry-events",
                "subagentEvent": "SubagentStart-guidance-only; no-parent-task-state-access",
                "additionalContextLimit": 4000,
                "limits": "host-priority-and-user-authority-preserved; enabled-trusted-host-support-required; injection-is-not-behavior-or-all-surface-coverage",
            }
            if package_baseline in _V33_REVIEWED_TARGETS and package_baseline != "3.3.0":
                build = re.match(r"3\.3\.20-dev\.(\d+)(?:\+|$)", package_version)
                canonical = package_baseline in _QUALIFICATION_TARGETS and package_version.partition("+")[0] != "3.3.21-dev.1"
                if canonical:
                    en = "eb45ed9eb1a598c4c02a8112c4a314bdc437cbcdb9619f3205c5e9f97e26f36c", 5871
                    zh = "7f374ce1fa8b0656d364a5352b3059c9cc22ea0f591bee095ac83d1297d5fa64", 4369
                elif package_version == "3.3.20" or package_baseline == "3.3.21":
                    en = "c11b7cc3448c185fe24911c12b1abffe620478d9bab3dd512edbdce59ed77234", 5865
                    zh = "41024df22f72f82bb11783388275637c401fff97f7f3d0abac3c7295100ba35f", 4157
                elif build and int(build[1]) >= 78:
                    en = "1d339d9757de7bf39bef23ffb85f61ddb7b17749ce4d5965ef337bf057cd18ff", 5825
                    zh = "41024df22f72f82bb11783388275637c401fff97f7f3d0abac3c7295100ba35f", 4157
                else:
                    en = "14f33a094f14cbbe5c721808a2070058f70728c4b0d365ade3cfc7c66b89f026", 4656
                    zh = "9f9019523491d9e41f7d3e41ee5bd3c783b0a1049fb280242959198fb88a439a", 3418
                secondary = "translation" if canonical else "originalSource"
                contract["ordinaryInputParticipation"]["metaGuidance"].update({
                    "sourceSha256": en[0], "sourceBytes": en[1], "sourceLanguage": "en",
                    secondary: "skills/deliver-demand-driven-outcome/references/meta-guidance.zh-CN.md",
                    secondary + "Sha256": zh[0], secondary + "Bytes": zh[1], secondary + "Language": "zh-CN",
                    "effect": ("canonical-english-plus-task-coordination-at-supported-entry-events; Chinese-translation-on-demand"
                               if canonical else "full-english-translation-plus-task-coordination-at-supported-entry-events; Chinese-source-on-demand"),
                })
    if adapter_id == "codex" and native_onboarding:
        contract["nativeOnboarding"] = {
            "manifestField": "extensions.com.openai.onboardingSkill",
            "skill": "./skills/manage-plugin-lifecycle/SKILL.md",
            "executor": "healthy-host-agent-with-authorized-native-tools",
            "runtimeDependency": "text-guidance-readable-without-Accord-Node-or-MCP",
            "effect": "inspect-prerequisites-and-prepare-authorized-setup-through-supported-host-controls",
            "limits": "host-setup-support-and-enabled-skill-required; declaration-is-not-invocation-or-installation; no-self-enablement-auto-trust-or-bundled-runtime",
        }
    if adapter_id == "claude-code":
        contract["optionalToolBatchFeedback"] = {
            "entry": "runtime/accord-hook.cjs", "nativeEvent": "PostToolBatch",
            "prerequisites": ["host-path-node", "supported-native-post-tool-batch"],
            "effect": "brief-reconciliation-hint-on-observed-bash-denial-template",
            "limits": "tool-response-text-is-not-permission-authority; no-state-executor-or-block",
        }
        contract["optionalUpdateInspection"] = {
            "entry": "runtime/inspect-plugin-update.cjs",
            "prerequisites": ["host-path-node", "caller-bound-claude-cli-and-profile"],
            "scope": "native-resolved-relative-directory-user-installation",
            "effect": "inspect-current-source-validation-and-poststate-only",
        }
    return contract


def _entry_surface_errors(entries, additional=()):
    """Validate a revisable review inventory, never cross-entry admission."""
    if not isinstance(entries, dict):
        return ["entry surface review must be an object"]
    errors = []
    if not _text(entries.get("rule")):
        errors.append("entry surface review needs an attribution rule")
    try:
        captured = datetime.fromisoformat(entries.get("reviewedAt", "").replace("Z", "+00:00"))
        if captured.utcoffset() is None:
            raise ValueError("undated")
    except (ValueError, TypeError, AttributeError):
        errors.append("entry surface review needs a timezone-bound date")
    rows = entries.get("rows")
    if not isinstance(rows, list) or not rows:
        return errors + ["entry surface rows are missing"]
    domains = {"codex": {"learn.chatgpt.com", "developers.openai.com", "help.openai.com"},
               "claude-code": {"code.claude.com", "platform.claude.com",
                               "support.claude.com", "academy.claude.com"}}
    domains.update(additional)
    ids, hosts = set(), set()
    for row in rows:
        if not isinstance(row, dict) or not all(_text(row.get(field)) for field in (
                "id", "host", "name", "officialSource", "execution", "environment", "observation")):
            errors.append("entry surface must bind execution, environment, source and observation")
            continue
        if row["id"] in ids:
            errors.append("entry surface ids must be unique")
        ids.add(row["id"])
        hosts.add(row["host"])
        try:
            url = urlsplit(row["officialSource"])
            official = (url.scheme == "https" and url.hostname in domains.get(row["host"], set())
                        and url.username is None and url.password is None)
        except ValueError:
            official = False
        if not official:
            errors.append("entry surface needs the relevant official family source")
        if row.get("currentEffect") != "unverified":
            errors.append("shared engine, documentation or installation is not entry effect evidence")
    if hosts != set(domains):
        errors.append("entry review must cover exactly the bound host families")
    return errors


def _implementation_order_errors(dependencies):
    """Check direct prerequisites for implementation, allowing runtime feedback loops."""
    invalid = [f"{key} dependencies are invalid" for key, values in dependencies.items()
               if not _strings(values, empty=True)]
    if invalid:
        return invalid
    pending = {key: set(values) for key, values in dependencies.items()}
    if any(not deps <= pending.keys() for deps in pending.values()):
        return ["duty dependency is unresolved"]
    while pending:
        ready = {key for key, deps in pending.items() if not deps & pending.keys()}
        if not ready:
            return ["implementation-order dependency cycle"]
        for key in ready:
            del pending[key]
    return []


def development_contract_errors(contract, golden_task_ids):
    """Check structure/coverage; prose and real effects still require review."""
    errors = []

    def require(condition, message):
        if not condition:
            errors.append(message)

    def section(name, text_fields=()):
        value = contract.get(name)
        if not isinstance(value, dict):
            errors.append(f"{name} must be an object")
            return {}
        for field in text_fields:
            require(_text(value.get(field)), f"{name}.{field} must be nonempty text")
        return value

    if not isinstance(contract, dict):
        return ["development contract must be an object"]
    schema = contract.get("schema")
    successor = schema == V5_SCHEMA
    require(schema in ("yiyuan-accord-development/v4", V5_SCHEMA),
            "unsupported development schema")
    require(contract.get("productId") == "yiyuan-accord", "product identity mismatch")
    phase = "whole-system-optimization-and-functional-closure"
    require(contract.get("phase") == phase
            and contract.get("status") in ("in-development", "candidate-frozen"),
            "source-phase boundary mismatch")
    require(bool(_PREDECESSOR.fullmatch(contract.get("predecessorSnapshot", "")))
            if isinstance(contract.get("predecessorSnapshot"), str) else False,
            "predecessor must be an immutable closed-snapshot locator")
    require(_text(contract.get("baselineRole")), "baseline role must be explicit")
    boundary = section("changeBoundary", ("rule",))
    require(_strings(boundary.get("allowedPaths")), "source change boundary is missing")
    budget = boundary.get("complexityBudget")
    require(isinstance(budget, dict)
            and all(type(budget.get(field)) is int and budget[field] > 0 for field in (
                "maxProductCodeAndTestBytes", "maxTrackedFiles", "maxPrimaryInstructionBytes"))
            and _text(budget.get("rationale")), "phase-local complexity rationale is missing")
    authority = section("authority", ("basis", "rule"))
    for field in ("scope", "notGranted"):
        require(_strings(authority.get(field)), f"authority.{field} must be explicit")
    scope = authority.get("scope")
    granted = {
        "source-semantics", "full-function-acceptance-mapping",
        "local-contract-validation", "matching-navigation-and-glossary",
    }
    granted.update({"whole-system-optimization", "existing-host-functional-closure", "next-version-development",
                    "controlled-existing-host-evaluation", "conditional-v3.2-release",
                    "conditional-existing-accord-upgrade-after-v3.2-release"})
    if successor:
        granted.difference_update({"conditional-v3.2-release",
                                   "conditional-existing-accord-upgrade-after-v3.2-release"})
        granted.add("chatgpt-codex-functional-development")
    release = authority.get("conditionalRelease")
    require(isinstance(release, dict) and release.get("target") in (_V33_REVIEWED_TARGETS if successor else ("3.2.0", "3.2.1"))
            and release.get("decision") in (("not-authorized", "user-authorized-after-acceptance")
                                            if successor else ("user-authorized-after-acceptance",))
            and release.get("ready") is False
            and _strings(release.get("conditions")) and _text(release.get("rule"))
            and _RELEASE_CONDITIONS.keys() <= set(release["conditions"])
            and (release["target"] != "3.3.25" or _RELEASE_3325 <= set(release["conditions"])),
            "conditional publication authority is not present readiness")
    cycle = section("cycle", ("id", "scopeRule", "sourceDecision"))
    target = cycle.get("targetVersion")
    require(isinstance(release, dict) and release.get("target") == target,
            "conditional release target must match the authorized development cycle")
    require(isinstance(target, str)
            and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", target) is not None
            and cycle.get("versionState") in ("development-target-not-published",
                                              "final-candidate-not-publication-proof"),
            "a declared version is not publication evidence")
    qualifying = successor and target in _QUALIFICATION_TARGETS
    additional = {}
    selected_hosts = cycle.get("existingHosts")
    existing = required_v33_hosts(cycle, contract.get("status")) if successor else ["codex", "claude-code"]
    if "antigravity" in existing:
        additional["antigravity"] = {"antigravity.google", "www.antigravity.google"}
    if successor:
        granted.add("selected-host-qualification" if qualifying else "conditional-v3.3-release")
        require(target in _V33_REVIEWED_TARGETS
                and (contract.get("status") != "candidate-frozen"
                     or isinstance(release, dict)
                     and release.get("decision") == "user-authorized-after-acceptance"),
                "3.3 candidate freezing requires the bound conditional release authority")
        require(contract.get("previousDevelopmentSnapshot") == PREVIOUS_DEVELOPMENT,
                "3.2.1 development evidence must retain its immutable identity")
        candidates = cycle.get("futureAdaptationCandidates", [])
        candidate_errors = external_product_references_errors(candidates)
        require(not candidate_errors, "future adaptation candidates must have bounded source references")
        unversioned_future = (target in _V33_REVIEWED_TARGETS
                              and target not in ("3.3.0", "3.3.1", "3.3.2", "3.3.3"))
        require(not candidates and "futureAdaptationVersion" not in cycle
                or cycle.get("futureAdaptationVersion") == ("undecided" if unversioned_future else "3.4"),
                "future candidates must retain their version-bound planning status, not current delivery")
        candidate_ids = {row["id"] for row in candidates} if not candidate_errors else set()
        if qualifying:
            hosts = cycle.get("qualificationHosts")
            require(_strings(hosts) and len(hosts) + len(additional) == 4 and set(hosts).isdisjoint(existing)
                    and set(hosts).union(additional) <= candidate_ids,
                    "each selected preview must reference a distinct host candidate")
        require(cycle.get("priorityHosts") == ["chatgpt", *existing]
                and (cycle.get("claudeAdaptation") == "cancelled-by-user" and "claude" not in candidate_ids
                     or cycle.get("claudeAdaptation") == ("candidate-only" if unversioned_future else "candidate-for-v3.4")
                     and "claude" in candidate_ids),
                "delivery must match the selected host projection; candidates do not grant support")
        require(contract.get("navigation") == V5_DOCUMENTS,
                "3.3 development must resolve the plan and its result, acceptance and historical views")
        node = section("consensusNode", ("id", "revision", "path", "evaluation", "procedures",
                                          "historicalUse", "reviewState"))
        require(isinstance(node.get("id"), str) and re.fullmatch(r"N33-[0-9]{8}", node["id"])
                and isinstance(node.get("revision"), str) and re.fullmatch(r"r[1-9][0-9]*", node["revision"])
                and node.get("path") == V5_DOCUMENTS["PLAN"]
                and node.get("evaluation") == V5_DOCUMENTS["PLAN"] + "#全维度动态评价框架"
                and node.get("procedures") == V5_DOCUMENTS["PLAN"] + "#工序与依赖"
                and node.get("historicalUse") == "reassess-applicability-preserve-original-evidence"
                and node.get("reviewState") == "bounded-source-review-not-functional-acceptance",
                "current consensus owns evaluation and procedures without claiming functional proof")
        user = section("ordinaryUser", ("rule", "necessaryHumanAction"))
        require(user.get("input") == "natural-language-only"
                and user.get("technicalOrchestration") == "agent-owned"
                and user.get("manualRescueAcceptance") is False
                and user.get("modePrerequisites") == []
                and user.get("modeActivation") == "explicit-user-selection-or-request-only",
                "ordinary users cannot supply technical orchestration or rescue acceptance")
    require(_strings(selected_hosts) and set(selected_hosts) == set(existing)
            and cycle.get("additionalHostAdaptation") == ("qualification-only" if qualifying else "deferred"),
            "delivery hosts must match the authorized version scope")
    delivery = section("delivery", ("rule",))
    version = delivery.get("version")
    # Older projections predate the separate reference for public installations.
    if ("publicInstallationSource" in delivery
            or target in _V33_REVIEWED_TARGETS and int(target.rsplit(".", 1)[1]) >= 20):
        public_source = delivery.get("publicInstallationSource")
        require(isinstance(public_source, str) and re.fullmatch(r"[0-9a-f]{40}", public_source)
                and public_source != "0" * 40,
                "public installation source must identify a full, nonzero Git commit")
    development_version = (isinstance(version, str) and isinstance(target, str)
                           and re.fullmatch(re.escape(target) + r"-dev\.[1-9][0-9]*(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?", version) is not None)
    final_version = (isinstance(target, str) and isinstance(release, dict)
                     and version == target == release.get("target"))
    require((development_version and contract.get("status") == "in-development"
             and cycle.get("versionState") == "development-target-not-published")
            or (final_version and contract.get("status") == "candidate-frozen"
                and cycle.get("versionState") == "final-candidate-not-publication-proof"),
            "delivery version and source phase must agree without claiming publication")
    projections = delivery.get("hostProjections")
    delivery_hosts = set(existing)
    require(isinstance(projections, list) and len(projections) == len(delivery_hosts)
            and all(isinstance(item, dict) and isinstance(item.get("id"), str)
                    and item.get("packageVersion") == version
                    for item in projections)
            and {item["id"] for item in projections} == delivery_hosts,
            "current delivery must bind exactly the version-scoped host packages")
    optimization = section("systemOptimization", ("rule",))
    require(optimization.get("aggregation") == "all-applicable-floors-then-contextual-tradeoffs",
            "required system floors cannot be offset by an average score")
    axes = optimization.get("qualityAxes")
    required_axes = {
        "compliance-and-safety", "functional-coverage", "normal-entry-integration",
        "recovery-and-lifecycle", "change-adaptation", "evidence-integrity",
        "user-burden-and-interference", "maintainability-and-resource-cost",
    }
    require(isinstance(axes, list) and len(axes) == len(required_axes)
            and all(isinstance(axis, dict) and _text(axis.get("id"))
                    and _text(axis.get("name"))
                    and _text(axis.get("floor"))
                    and axis.get("assessment") == "unverified" for axis in axes)
            and {axis.get("id") for axis in axes} == required_axes,
            "system quality coverage or unverified claim boundary is invalid")
    environment = section("environmentControl", (
        "productCommitment", "evaluationRule", "handlingRule", "selfUseBoundary", "driftRule",
    ))
    require(environment.get("cleanHostRequiredForProduct") is False
            and _strings(environment.get("factors")),
            "controlled evaluation cannot impose a clean-host product precondition")
    arms = environment.get("arms")
    require(isinstance(arms, list) and len(arms) == 3
            and all(isinstance(arm, dict) and _text(arm.get("id"))
                    and _text(arm.get("when")) and _text(arm.get("boundary")) for arm in arms)
            and {arm["id"] for arm in arms} == {
                "native-control", "deliverable-composition", "controlled-interference",
            }, "evaluation attribution and adaptive operation must remain distinct")
    require(_strings(scope) and set(scope) == granted,
            "phase approval cannot grant additional execution scope")

    source = section("source", ("purpose", "hypothesis", "bootstrapBoundary", "boundCommitment"))
    invariants = source.get("globalInvariants")
    require(isinstance(invariants, list) and len(invariants) == 1
            and isinstance(invariants[0], dict)
            and invariants[0].get("id") == "compliance"
            and invariants[0].get("scope") == "global"
            and _text(invariants[0].get("meaning")),
            "only the compliance boundary is globally invariant in this source contract")
    states = source.get("successStates")
    require(isinstance(states, dict) and set(states) == _SUCCESS_STATES
            and all(_text(value) for value in states.values()),
            "accounting, function, outcome, safe stop and value must remain distinct")
    require(_strings(source.get("variables")), "source variables must be explicit")

    applicability = section("applicability", ("unknown", "conflict", "representation"))
    classes = applicability.get("classes")
    require(isinstance(classes, dict) and set(classes) == {"compliance", "commitment", "strategy"}
            and all(_text(value) for value in classes.values()),
            "global compliance, bound commitments and conditional strategies must be distinct")
    require(_strings(applicability.get("strategyBinding")), "strategy applicability binding is missing")

    implementation = section("implementation", ("rule", "triggerRule", "nativeRule", "reconstructionRule", "runtimeRequirement"))
    modes = implementation.get("modes")
    require(_strings(modes) and set(modes) == {
        "accord-contained", "agent-native", "accord-agent-composed",
    }, "all three implementation modes must remain eligible")
    require(implementation.get("formNeutral") is True
            and implementation.get("runtimeEligible") is True
            and implementation.get("mandatoryMechanisms") == [],
            "form neutrality cannot require a Hook/core or exclude a runtime")
    require(implementation.get("selectionOrder") == [
        "compliance-and-authority", "full-bound-functional-and-quality-sufficiency",
        "total-lifecycle-cost-and-context-fit",
    ], "functional sufficiency must precede cost optimization")
    require(_strings(implementation.get("effectChain")), "effect chain is missing")
    model_route = implementation.get("modelSelection")
    require(isinstance(model_route, dict)
            and model_route.get("roles") == ["main-agent", "subagent"]
            and all(_text(model_route.get(field)) for field in (
                "trigger", "selection", "authority", "nativeReplacement", "verification", "failureOracle",
            )), "model selection must bind main/subagent needs, native coverage, authority and execution evidence")

    principles = section("supportingPrinciples", (
        "precondition", "subtraction", "restraint", "fallback", "gapFilling", "activation",
    ))
    require(principles.get("class") == "strategy",
            "subtraction, restraint, fallback and gap filling are conditional strategies")

    acceptance = section("acceptance", ("coverageRule", "executionBoundary", "historicalEvidenceRule"))
    if successor:
        qualification = acceptance.get("currentQualification")
        require(qualification == "not-bound-for-v3.3" or (
                    qualification == "current-v3.3-policy-bound"
                    and acceptance.get("admission", {}).get("schema") == CURRENT_SCHEMA),
                "historical admission cases cannot qualify current 3.3 development")
    require(_strings(acceptance.get("evidenceUnit")), "per-duty evidence binding is missing")
    duties = acceptance.get("duties")
    if not isinstance(duties, list) or not duties:
        errors.append("acceptance duties must be a nonempty list")
        duties = []
    ids, covered, dependencies = set(), set(), {}
    for duty in duties:
        if not isinstance(duty, dict) or set(duty) != _DUTY_FIELDS:
            errors.append("duty shape is invalid")
            continue
        duty_id = duty.get("id")
        if not _text(duty_id) or duty_id in ids:
            errors.append("duty ids must be nonempty and unique")
            continue
        ids.add(duty_id)
        for field in ("name", "activationWhen", "requiredOutcome", "normalEntry", "failureOracle"):
            require(_text(duty.get(field)), f"{duty_id}.{field} is missing")
        tasks = duty.get("goldenTasks")
        if not _strings(tasks) or not set(tasks) <= set(golden_task_ids):
            errors.append(f"{duty_id} has invalid Golden Task mappings")
        else:
            covered.update(tasks)
        dependencies[duty_id] = duty.get("dependsOn")
        require(duty.get("assessment") == "unverified" and duty.get("evidence") == [],
                f"{duty_id}: source mapping cannot promote historical evidence or functional success")
    retired_ids = set()
    require(_text(acceptance.get("functionReview")), "function necessity review is missing")
    retired = acceptance.get("retiredDuties")
    require(isinstance(retired, list), "retired responsibilities must be explicitly accounted for")
    for item in retired if isinstance(retired, list) else []:
        if (not isinstance(item, dict) or not _text(item.get("id"))
                or not _text(item.get("reason")) or not _text(item.get("acceptanceChange"))
                or not _strings(item.get("goldenTasks"))):
            errors.append("retirement requires a necessity decision and changed acceptance mapping")
            continue
        require(item["id"] not in ids | retired_ids, "active and retired responsibilities overlap")
        require(set(item["goldenTasks"]) <= set(golden_task_ids), "retirement task mapping is invalid")
        retired_ids.add(item["id"])
        covered.update(item["goldenTasks"])
    require(covered == set(golden_task_ids), "historical Golden Task disposition is incomplete")
    require(_BASELINE_DUTIES <= ids | retired_ids, "functional responsibility coverage or disposition is incomplete")
    errors.extend(_implementation_order_errors(dependencies))
    capability_map = section("capabilityMap", (
        "representation", "refreshRule", "allocationRule", "runtimeGap",
    ))
    errors.extend(_entry_surface_errors(capability_map.get("entrySurfaces"), additional))
    require(capability_map.get("scope") == "existing-host-development-review-not-runtime-admission",
            "capability inventory cannot establish runtime admission")
    try:
        captured = datetime.fromisoformat(capability_map.get("reviewedAt", "").replace("Z", "+00:00"))
        require(captured.utcoffset() is not None, "capability snapshot must have a timezone")
    except (ValueError, TypeError, AttributeError):
        errors.append("capability snapshot needs a dated source review")
    observations = capability_map.get("localObservations")
    observation_ids = set()
    for observation in observations if isinstance(observations, list) else []:
        if (not isinstance(observation, dict) or not all(_text(observation.get(field))
                for field in ("id", "host", "subject", "method", "finding", "claimLimit"))):
            errors.append("capability observation must bind subject, method and claim limit")
            continue
        require(observation["id"] not in observation_ids
                and observation["host"] in ("codex", "claude-code", *additional), "capability observation identity is invalid")
        observation_ids.add(observation["id"])
    require(isinstance(observations, list) and bool(observation_ids), "capability local observations are missing")
    native = capability_map.get("native")
    native_ids = set()
    for capability in native if isinstance(native, list) else []:
        if (not isinstance(capability, dict) or not all(_text(capability.get(field))
                for field in ("id", "host", "name", "officialSource", "surface", "conditions"))):
            errors.append("native capability must bind its surface, source and conditions")
            continue
        require(capability["id"] not in native_ids, "native capability ids must be unique")
        native_ids.add(capability["id"])
        require(capability.get("layer") in ("model", "host-runtime", "model-api-composition"),
                "model, host runtime and API composition must remain distinct")
        domains = {"codex": {"learn.chatgpt.com", "developers.openai.com", "help.openai.com"},
                   "claude-code": {"code.claude.com", "platform.claude.com"}, **additional}
        try:
            url = urlsplit(capability["officialSource"])
            official = (url.scheme == "https" and url.hostname in domains.get(capability["host"], set())
                        and url.username is None and url.password is None)
        except ValueError:
            official = False
        require(official, "native capability needs the relevant official host source")
        refs = capability.get("localObservationIds")
        require(_strings(refs, empty=True) and set(refs) <= observation_ids
                and all(observation.get("host") == capability["host"]
                        for observation in observations if isinstance(observation, dict)
                        and observation.get("id") in refs),
                "native capability observation reference is unresolved")
        require(capability.get("currentEffect") == "unverified",
                "documentation or interface presence cannot establish current effects")
    require(isinstance(native, list) and bool(native_ids), "native capability review is missing")
    mapped_duties = set()
    for row in capability_map.get("accord", []) if isinstance(capability_map.get("accord"), list) else []:
        if (not isinstance(row, dict) or not all(_text(row.get(field))
                for field in ("dutyId", "role", "nextProbe"))):
            errors.append("Accord capability mapping needs a duty, role and next effect probe")
            continue
        require(row["dutyId"] not in mapped_duties, "duplicate Accord capability duty")
        mapped_duties.add(row["dutyId"])
        require(_strings(row.get("nativeIds"), empty=True) and set(row["nativeIds"]) <= native_ids,
                "Accord capability mapping has an unresolved native reference")
        require(row.get("assessment") == "unverified", "capability mapping is not functional acceptance")
    require(mapped_duties == ids, "capability matrix must account for all current duties")
    require(isinstance(model_route, dict) and _strings(model_route.get("capabilityRefs"))
            and set(model_route["capabilityRefs"]) <= native_ids,
            "model selection must reference the shared capability facts")
    stages = optimization.get("workSequence")
    require(isinstance(stages, list) and bool(stages),
            "development work sequence is missing")
    mapped, stage_ids, mapped_quality = set(), set(), set()
    for stage in stages if isinstance(stages, list) else []:
        if (not isinstance(stage, dict)
                or not all(_text(stage.get(field)) for field in ("id", "title", "procedure", "exit"))
                or not _strings(stage.get("duties"))):
            errors.append("plan step must map procedure and acceptance to responsibilities")
            continue
        require(stage["id"] not in stage_ids, "plan step ids must be unique")
        stage_ids.add(stage["id"])
        require(set(stage["duties"]) <= ids, "plan step refers to an unknown responsibility")
        quality_refs = stage.get("qualityAxes")
        if not _strings(quality_refs) or not set(quality_refs) <= required_axes:
            errors.append("plan step must reference applicable declared quality floors")
        else:
            mapped_quality.update(quality_refs)
        require(stage.get("state") in ("pending", "active", "implemented-local-unreleased"),
                "plan progress cannot claim functional or release completion")
        mapped.update(stage["duties"])
    require(mapped == ids, "plan, process and acceptance must cover every responsibility")
    require(mapped_quality == required_axes,
            "plan, process and acceptance must cover every quality floor")
    scenarios = environment.get("adaptationScenarios")
    require(isinstance(scenarios, list) and bool(scenarios), "dynamic adaptation acceptance is missing")
    for scenario in scenarios if isinstance(scenarios, list) else []:
        require(isinstance(scenario, dict)
                and all(_text(scenario.get(field)) for field in (
                    "id", "trigger", "requiredEffect", "failureOracle",
                )) and _strings(scenario.get("duties"))
                and set(scenario["duties"]) <= ids,
                "adaptation scenario must bind trigger, effect, failure and responsibilities")

    change = section("changePolicy", ("rule", "versionRule", "replacementRule", "sourceRevisionRule"))
    require(_strings(change.get("materialVariables")), "change-dependent revalidation is missing")
    if not errors:
        errors.extend(admission_contract_errors(contract))
    section("nextBoundary", ("work", "requires"))
    ceiling = section("claimCeiling")
    require(ceiling.get("localContractOnly") is True
            and ceiling.get("functionalCompletion") is False
            and ceiling.get("currentHostBehavior") == "unverified"
            and ceiling.get("incrementalValue") == "unverified"
            and ceiling.get("candidateEligible") is False
            and ceiling.get("releaseIntent") == (
                ("conditional-v3.3-release-after-acceptance"
                 if isinstance(release, dict) and release.get("decision") == "user-authorized-after-acceptance"
                 else "not-authorized") if successor else "conditional-v3.2-release-after-acceptance"),
            "source-phase checks cannot establish behavior, value or release eligibility")
    return errors


def _inspect_development(root):
    """Return conformance and the same source object that was checked."""
    root = Path(root)
    errors, contract, golden_ids, changed_paths = [], {}, [], []
    try:
        data, state = _bounded_regular_bytes(root / DEVELOPMENT_FILE)
        if state is not None:
            raise ValueError(f"development source is {state}")
        contract = _strict_json_object(data.decode("utf-8"))
        match = _PREDECESSOR.fullmatch(contract.get("predecessorSnapshot", ""))
        if match is None:
            raise ValueError("invalid predecessor locator")
        revision = match[1]
        _bounded_git_bytes(root, ("merge-base", "--is-ancestor", revision, "HEAD"))
        retirement = sha256()
        for locator in _BASELINE_FILES:
            current, state = _bounded_regular_bytes(root / locator)
            previous = _bounded_git_bytes(root, ("show", f"{revision}:{locator}"))
            if state is not None or locator == "evals/golden-tasks.json" and current != previous:
                errors.append(f"historical baseline changed: {locator}")
            elif locator != "evals/golden-tasks.json":
                retirement.update(sha256(previous).digest() + sha256(current).digest())
            if locator == "product/program.json":
                snapshot = _strict_json_object(previous.decode("utf-8"))["maintenanceCycle"]["closeoutSnapshot"]
                if snapshot.get("state") != "closed":
                    errors.append("predecessor snapshot is not closed")
            if locator == "evals/golden-tasks.json":
                golden_ids = [task["id"] for task in _strict_json_object(previous.decode("utf-8"))["tasks"]]
        if retirement.hexdigest() != _RETIRED_PROMPT_DIGESTS.get(contract.get("schema")):
            errors.append("historical reference retirement changed")
        errors.extend(development_contract_errors(contract, golden_ids))
        if not errors and "historicalDevelopmentObservations" in contract:
            development_observations(root, contract)
        if not errors and contract.get("schema") == V5_SCHEMA:
            historical = _strict_json_object(_bounded_git_bytes(
                root, ("show", PREVIOUS_DEVELOPMENT), limit=1_000_000).decode("utf-8"))
            if {p["id"] for p in historical["delivery"]["hostProjections"]} != {"codex", "claude-code"}:
                errors.append("historical host scope lost its original identity")
            # Historical packages stay in immutable Git objects, outside current discovery.
            for locator in ("plugins/yiyuan-accord-claude", ".claude-plugin/marketplace.json"):
                path = root / locator
                if path.exists() or path.is_symlink():
                    errors.append(f"out-of-scope package remains in current distribution: {locator}")
            errors.extend(_successor_navigation_errors(root, contract["consensusNode"], contract["cycle"]))
        elif not errors:
            plan, state = _bounded_regular_bytes(root / PLAN_FILE)
            if state is not None or plan.decode("utf-8").replace("\r\n", "\n") != render_development_plan(contract):
                errors.append("visible plan is missing or out of sync with the development contract")
        changed = _bounded_git_bytes(root, (
            "diff", "--name-only", "-z", "--no-renames", "--no-ext-diff", revision, "--",
        )) + _bounded_git_bytes(root, ("ls-files", "--others", "--exclude-standard", "-z"))
        changed_paths = sorted(set(part.decode("utf-8") for part in changed.split(b"\0") if part))
        boundary = contract.get("changeBoundary")
        allowed = boundary.get("allowedPaths") if isinstance(boundary, dict) else None
        if not _strings(allowed) or set(changed_paths) - set(allowed):
            errors.append("observed changes exceed the development implementation boundary")
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, RecursionError,
            subprocess.SubprocessError) as exc:
        errors.append(f"development source cannot be verified: {exc}")
    acceptance = contract.get("acceptance")
    duties = acceptance.get("duties") if isinstance(acceptance, dict) else None
    report = {
        "valid": not errors,
        "scope": "development-source-conformance-only",
        "phase": contract.get("phase"),
        "predecessorSnapshot": contract.get("predecessorSnapshot"),
        "historicalEvidenceRevision": (match[1] if not errors else None),
        "changedPaths": changed_paths,
        "complexityBudget": (contract.get("changeBoundary", {}).get("complexityBudget")
                             if isinstance(contract.get("changeBoundary"), dict) else None),
        "dutiesMapped": len(duties) if isinstance(duties, list) else 0,
        "goldenTasksCovered": len(golden_ids) if not errors else None,
        "functionalCompletion": False,
        "currentHostBehavior": "unverified",
        "incrementalValue": "unverified",
        "candidateEligible": False,
        "releaseIntent": (contract["claimCeiling"]["releaseIntent"] if not errors else None),
        "errors": errors,
    }
    if contract.get("schema") == V5_SCHEMA:
        report["declarationSummary"] = (declaration_case_binding_summary(contract) if not errors else None)
        if not errors and contract["cycle"]["targetVersion"] == "3.3.25":
            conditions = contract["authority"]["conditionalRelease"]["conditions"]
            report["releaseChecks"] = dict.fromkeys(conditions, "not-evaluated-by-verifier")
    return report, contract


def verify_development(root):
    """Verify the active development source plus its unchanged predecessor data."""
    return _inspect_development(root)[0]


_GRAPH_LABEL_FIELDS = {"host": "host", "entry": "entry", "claim": "claims", "duty": "duties"}
_GRAPH_EVIDENCE_LIMIT = 16 * 1024 * 1024
_RELEASE_3324 = "473ad70bae3ac81a676e9a3e14463796089004c0"
_BUILD_3324 = "docs/releases/v3.3.24-antigravity-build.json"
_BUILD_3324_SHA256 = "d0a76c06525815036a5c946582c6baac23c23732703c309e0f758dbcc9ac01f0"


def _graph_evidence(path, digest):
    raw, error = _bounded_regular_bytes(path, limit=_GRAPH_EVIDENCE_LIMIT)
    if error:
        raise ValueError(f"{path.name}: source is {error}")
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"{path.name}: source digest differs from its pin")
    return raw


def _graph_digest(value, length=64):
    return isinstance(value, str) and len(value) == length and re.fullmatch(r"[0-9a-f]+", value) is not None


def _graph_root_is_bound(receipt, version, legacy_192):
    if (not _text(receipt.get("epoch")) or type(receipt.get("revision")) is not int or receipt["revision"] < 1
            or not _graph_digest(receipt.get("checkpointSha256"))):
        return False
    if legacy_192:
        fingerprints = receipt.get("functionSha256")
        return (all(_text(receipt.get(key)) for key in ("thread", "turn"))
                and receipt.get("runtimeVersion") == version and isinstance(fingerprints, dict)
                and bool(fingerprints) and all(_graph_digest(value) for value in fingerprints.values())
                and isinstance(receipt.get("responsibility"), dict) and bool(receipt["responsibility"]))
    return (all(_text(receipt.get(key)) for key in ("threadId", "turnId"))
            and _graph_digest(receipt.get("promptSha256"))
            and type(receipt.get("inputCount")) is int and receipt["inputCount"] > 0)


def _reported_outcomes_3324(case, criteria, original, rows):
    """Compare the retained v3.3.24 interpretation and its ordered fact hashes.

    That report exported neither source identities nor independent pins.
    It cannot be requalified as current evidence. In particular an individual
    event's recordSha256 was not the digest of the whole accepted case.
    """
    if not isinstance(rows, list):
        raise ValueError("invalid historical outcomes")
    supported, unresolved = set(), set()
    for row in rows:
        key = row["obligation"]
        criterion = criteria[key]
        chain = row["chain"]
        if (key in supported | unresolved or row["case"] != case["id"]
                or criterion["scope"] != case["scope"] or criterion["claim"] not in case["claims"]
                or criterion["source"] != row["criterion"] or criterion["source"]["path"] not in case["oracleFiles"]
                or any(row[k] != original[k] for k in ("episodeId", "packageSha256", "recordSha256"))
                or not _strings(row["currentSources"]) or not _text(row["basis"])
                or not isinstance(chain, list) or not chain or not _strings([n["source"] for n in chain])):
            raise ValueError("historical outcome is not bound to the reported case")
        previous = -1
        for node in chain:
            if (node["episodeId"] != original["episodeId"] or type(node["sequence"]) is not int
                    or node["sequence"] <= previous or not isinstance(node["facts"], dict) or not node["facts"]):
                raise ValueError("historical derivation chain differs")
            previous = node["sequence"]
        if row["disposition"] == "unresolved" and "currentOutcome" not in row:
            unresolved.add(key)
            continue
        finding = row["currentOutcome"]
        facts = finding["facts"]
        if (row["disposition"] != "current-applicable" or finding["source"] not in row["currentSources"]
                or facts["obligation"] != key or facts["episodeId"] != original["episodeId"]
                or facts["originalSha256s"] != [_hash(n["facts"]) for n in chain] or facts["value"] is not True):
            raise ValueError("historical interpretation differs from the retained facts")
        supported.add(key)
    return {"derivedOutcomes": sorted(supported),
            **({"unsupportedOutcomes": sorted(unresolved)} if unresolved else {})}


def _check_supplements(policy, admission):
    # Admission removes a rejected witness by ID. Other observations in
    # the same report may still support their own obligations.
    retained = admission.get("obligationEvidence", {})
    rejected = admission.get("obligationEvidenceRejections", {})
    if (not isinstance(retained, dict) or not isinstance(rejected, dict)
            or retained.keys() & rejected.keys()
            or not all(_admission_text(key) for key in retained)
            or not all(_admission_text(key) and _admission_text(reason) for key, reason in rejected.items())):
        raise ValueError("supplementary rejections conflict with the reported observations")
    for row in retained.values():
        if not isinstance(row, dict) or not supplement_current_valid(
                policy, row.get("current"), independent="baseCase" not in row):
            raise ValueError("invalid supplementary current observation")


def _checked_reviews(admission, accepted, entries):
    direct, parents = admission.get("currentApplicability", {}), admission.get("currentParentApplicability", {})
    if not isinstance(direct, dict) or not isinstance(parents, dict) or direct.keys() & parents.keys():
        raise ValueError("ambiguous applicability owner")
    facts = direct | parents
    # The reviewed material identifies one original case. The report retains
    # its digest but omits the full set of sources needed to recompute it.
    seen = set()
    for case, item in facts.items():
        if case not in accepted or not isinstance(item, dict):
            raise ValueError("applicability lacks an admitted case")
        digest = item.get("evidenceSha256")
        if not _graph_digest(digest) or digest in seen:
            raise ValueError("applicability lacks a distinct evidence digest")
        seen.add(digest)
    # A supplement describes a different execution. It may refer to
    # the same source, but its reviewed body cannot be the applicability
    # review itself. Check both formats together even on direct projection.
    supplements = admission.get("obligationEvidence", {})
    if not isinstance(supplements, dict):
        raise ValueError("invalid supplementary observations")
    for item in supplements.values():
        if not isinstance(item, dict):
            raise ValueError("invalid supplemental evidence")
        if "baseCase" not in item:
            entry = item.get("entry")
            if not isinstance(entry, str) or entry not in entries:
                raise ValueError("independent observation cites an undeclared entry")
        digest = item.get("evidenceSha256")
        if not _graph_digest(digest) or digest in seen:
            raise ValueError("supplement lacks a distinct evidence digest")
        seen.add(digest)
    return facts, parents


def _check_reused_files(root, contract, case, item, files, budget, *, review):
    """Replay sparse reuse even when there is no separate applicability review."""
    old, target = item["evaluatedRevision"], item["currentRevision"]
    prior = _origin_declaration(root, contract, old, target, budget)["contract"]
    original, = [c for c in prior["acceptance"]["admission"]["cases"] if c["id"] == case["id"]]
    if original["host"] != case["host"] or _sparse_package_files(prior, original) != files:
        raise ValueError("package reuse differs from the original case")
    reasons = []
    if _reuse_definition(prior, original) != _reuse_definition(contract, case):
        reasons.append("reuse-definition-mismatch")
    if _execution_dependencies_changed(root, case, old, _CURRENT_REVIEW_FILES, target=target):
        reasons.append("execution-dependency-changed")
    # A separately reviewed difference may be legitimate. The retained
    # explanation still has to describe the actual pair of commits.
    if reasons != (review.get("reconciledReasons", []) if review is not None else []):
        raise ValueError("package reuse differs from the reviewed execution dependencies")
    host = case["host"]
    projection, = [p for p in prior["delivery"]["hostProjections"] if p["id"] == host]
    snapshots = budget.setdefault("packageSnapshots", {})
    previous = _declared_packages(root, old, {**prior["delivery"], "hostProjections": [projection]},
                                  budget=budget)[host]
    current_host, = [p for p in contract["delivery"]["hostProjections"] if p["id"] == host]
    current = _assessment_package_snapshot(root, target, projection_package(current_host), budget, snapshots)
    if (previous["sha256"] != item["evaluatedPackageSha256"] or current["sha256"] != item["currentPackageSha256"]
            or not _selected_package_files_unchanged(previous, current, files, current_host["manifest"])):
        raise ValueError("package reuse differs from the original or current Git package")


def _check_case_bindings(contract, packages, admission, readback, pinned, *, published_3324=False, root=None,
                         replay_budget=None):
    """Compare both pinned views with the original case, scope and entry owners."""
    policy = contract["acceptance"]["admission"]
    if published_3324 and (readback["subject"]["revision"] != _RELEASE_3324
                           or contract["cycle"]["targetVersion"] != "3.3.24"
                           or contract["delivery"]["version"] != "3.3.24"
                           or policy["supplementalContinuityEvidence"] != _PREVIOUS_CONTINUITY_POLICY):
        raise ValueError("historical evidence does not belong to this release")
    cases = {row["id"]: row for row in policy["cases"]}
    scopes = {row["id"]: row for row in policy["scopes"]}
    surfaces = contract["capabilityMap"]["entrySurfaces"]
    rows = surfaces["rows"]
    entries = {row["id"]: row["host"] for row in rows}
    accepted = case_bindings(cases, admission["acceptedCases"], packages)
    if (not _strings(admission["acceptedCases"], empty=True)
            or len(entries) != len(rows) or len(cases) != len(policy["cases"]) or len(scopes) != len(policy["scopes"])
            or any(entries[c["entry"]] != c["host"] or any(
                c[k] != scopes[c["scope"]][k] for k in ("host", "entry")) for c in cases.values())
            or admission["candidateEligible"] and {v["host"] for v in accepted.values()} != packages.keys()):
        raise ValueError("observed case differs from its declared host, entry or package")
    traces = admission.get("recallEvidence", {})
    required = {k for k in accepted if _requires_recall(cases[k])}
    if not isinstance(traces, dict) or traces.keys() != required:
        raise ValueError("recall receipts differ from the admitted transfer cases")
    decisions = set()
    for key, item in traces.items():
        if (not isinstance(item, dict) or set(item) != {"host", "entry", "recordSha256", "evidenceSha256", "trace"}
                or any(item[k] != accepted[key][k] for k in ("host", "entry"))
                or not _graph_digest(item["recordSha256"]) or not isinstance(item["trace"], dict)
                or item["evidenceSha256"] != _hash(item["trace"])):
            raise ValueError("invalid recall receipt identity")
        trace = item["trace"]
        episode = trace.get("episodeId")
        _recall_summary(trace, key, episode)
        delivery = trace["decision"]["eventSha256"]
        if not _episode_matches(cases[key]["conditions"], episode) or delivery in decisions:
            raise ValueError("recall decision belongs to a different execution")
        accepted[key].update(episodeId=episode, recordSha256=item["recordSha256"])
        decisions.add(delivery)
    extra = admission.get("obligationEvidence", {})
    if not isinstance(extra, dict):
        raise ValueError("invalid supplementary observations")
    bases = set()
    if contract.get("cycle", {}).get("targetVersion") == "3.3.25":
        _check_supplements(policy, admission)
        for row in extra.values():
            if not isinstance(row, dict) or "baseCase" not in row:
                continue
            key = row["baseCase"]
            if not isinstance(key, str) or key not in accepted:
                raise ValueError("supplement lacks an admitted original")
            episode, digest = row.get("baseEpisodeId"), row.get("baseRecordSha256")
            if (not _episode_matches(cases[key]["conditions"], episode) or not _graph_digest(digest)
                    or "episodeId" in accepted[key] and (accepted[key]["episodeId"] != episode
                                                       or accepted[key]["recordSha256"] != digest)):
                raise ValueError("supplement disagrees with its original")
            accepted[key].update(episodeId=episode, recordSha256=digest)
            bases.add(key)
    criteria = {o["id"]: o for r in policy["acceptanceRequirements"] for o in r["outcomeObligations"]}
    mapping = readback.get("obligationToCase")
    if (not isinstance(mapping, dict) or not _strings(readback["observedObligations"], empty=True)
            or admission.get("obligationToCase", mapping) != mapping
            or mapping.keys() != set(readback["observedObligations"])):
        raise ValueError("observed obligations differ")
    facts, parents = _checked_reviews(admission, accepted, entries)
    if replay_budget is None:
        replay_budget = {"calls": 0, "files": 0, "bytes": 0}
    reuse = admission.get("packageReuse", {})
    if not isinstance(reuse, dict) or not reuse.keys() <= accepted.keys():
        raise ValueError("package reuse lacks an admitted case")
    direct = {key for key in accepted.keys() - facts.keys() if _binds_direct_package(contract, cases[key])}
    bindings = readback.get("caseBindings")
    if direct and not isinstance(bindings, dict):
        raise ValueError("selected files lack the original observation")
    for key in sorted(reuse.keys() | direct):
        # The independent readback extracts the evaluated commit and package
        # from the observed record, not the optional file comparison.
        item = bindings.get(key) if key in direct else reuse[key]
        files = _sparse_package_files(contract, cases[key])
        subject = readback.get("subject")
        if not isinstance(subject, dict) or not _graph_digest(subject.get("revision"), 40):
            raise ValueError("package comparison lacks a current revision")
        revision = subject["revision"]
        package = accepted[key]["packageSha256"]
        if not files or not isinstance(item, dict):
            raise ValueError("package reuse requires a declared file set")
        old, prior = item.get("evaluatedRevision"), item.get("evaluatedPackageSha256")
        if not _graph_digest(old, 40) or not _graph_digest(prior) or old == revision and prior != package:
            raise ValueError("invalid evaluated package identity")
        if key in direct:
            accepted[key].update(evaluatedRevision=old, evaluatedPackageSha256=prior)
            if _requires_reuse_record(files, prior, package, ()) != (key in reuse):
                raise ValueError("package comparison differs from the observed file selection")
        comparison = _package_reuse(old, prior, revision, package, files)
        if key in reuse and (prior == package or reuse[key] != comparison):
            raise ValueError("package reuse differs from the reviewed case or current package")
        if key in facts:
            original = facts[key]["original"]
            if original["subject"]["revision"] != old or original["packageSha256"] != prior:
                raise ValueError("package reuse contradicts the retained original")
        # Equal package digests across different commits still require
        # checking the earlier declaration and execution dependencies.
        if root is not None and old != revision:
            try:
                _check_reused_files(root, contract, cases[key], comparison, files, replay_budget, review=facts.get(key))
            except (OSError, subprocess.SubprocessError) as exc:
                raise ValueError("cannot verify the original Git package locally for " + key) from exc
    if (pinned or required or bases or direct) and any(
            view.get("caseBindings") != accepted for view in (admission, readback)):
        raise ValueError("observed case differs from its declared host, entry, package or original")
    for key in (required | bases) & facts.keys():
        original = facts[key].get("original")
        if (not isinstance(original, dict)
                or any(original.get(field) != accepted[key][field] for field in ("episodeId", "recordSha256"))):
            raise ValueError("observation differs from the retained case original")
    finding_fields = {"derivedOutcomes", "unsupportedOutcomes", "contradictedOutcomes", "derivedSourcePins"}
    for case, item in facts.items():
        # Older graph-only records predate the cycle and context fields.
        # Replaying a current report requires the same declaration and entry
        # as initial admission, even when no derived finding is supplied.
        bound = "cycle" in contract and ("subject" in readback or "current" in item or pinned)
        if bound:
            if not current_applicability_matches(contract, cases[case], item.get("current"),
                                                 readback.get("subject"), packages[cases[case]["host"]]):
                raise ValueError("applicability differs from the current subject, entry or definition")
            selection = _entry_selection(policy, entries, surfaces.get("modeCatalog")) if case in parents else None
            try:
                matched = retained_origin_matches(
                    contract, cases[case], item, parent=case in parents, selection=selection,
                    root=None if published_3324 else root, budget=replay_budget)
            except (OSError, subprocess.SubprocessError) as exc:
                raise ValueError("cannot verify the original Git history locally for " + case
                                 + ". Retained fields alone cannot establish the complete change set.") from exc
            if not matched:
                raise ValueError("applicability differs from the original qualification, assigned roles or changes")
            if root is not None and not published_3324:
                # At this point the reasons have been rebuilt from both named commits.
                expected = _requires_reuse_record(
                    _sparse_package_files(contract, cases[case]), item["original"]["packageSha256"],
                    item["current"]["packageSha256"], item["reconciledReasons"])
                if expected != (case in reuse):
                    raise ValueError("package comparison differs from the reviewed file selection")
        section = item.get("contemporary", {})
        if not isinstance(section, dict):
            raise ValueError("invalid contemporary review")
        comparison = item.get("definitionComparison", {})
        if not isinstance(comparison, dict):
            raise ValueError("invalid applicability comparison")
        # Graph-only projections lack the binding needed to replay the changes.
        if not bound and ("contemporary" in item or comparison.get("kind") == "contemporary-original-contribution"):
            delta = section.get("sourceDelta")
            if (not isinstance(delta, dict) or set(delta) != {"sha256", "source"}
                    or not _graph_digest(delta["sha256"]) or not _text(delta["source"])):
                raise ValueError("contemporary review lacks a source delta")
        supplied = {name: item[name] for name in finding_fields & item.keys()}
        if not supplied and "derivedOutcomes" not in section:
            continue
        # Older published projections retained local keys, not alias groups.
        target = contract.get("cycle", {}).get("targetVersion")
        prior = target in ("3.3.22", "3.3.23", "3.3.24") and contract["delivery"]["version"] == target
        if published_3324:
            findings = _reported_outcomes_3324(cases[case], criteria, item["original"], section["derivedOutcomes"])
        else:
            findings = derived_findings(cases[case], criteria, item.get("original"),
                                        section.get("derivedOutcomes"), item.get("derivedSourcePins", {}),
                                        legacy_pins=prior)
        if supplied != findings:
            raise ValueError("derived obligation lacks a matching source")
    standalone = []
    reported = {}
    episodes, operations, obligations = set(), set(), set()
    prior = contract.get("cycle", {}).get("targetVersion")
    legacy = published_3324 or (prior in ("3.3.22", "3.3.23") and contract["delivery"]["version"] == prior)
    for row in extra.values():
        episode, digest = row.get("episodeId"), row.get("evidenceSha256")
        operation, keys = row.get("operationId"), row.get("supportedObligations")
        # Older base-linked reports did not retain operation IDs. Newer
        # ones and the independent correction carry both parts of the key.
        historic = legacy and "baseCase" in row
        if (not _execution_id(episode)
                or not _strings(keys) or obligations.intersection(keys)
                or not historic and (not _execution_id(operation) or (episode, operation) in operations)
                or historic and ("operationId" in row or episode in episodes)):
            raise ValueError("supplement lacks a distinct execution on this subject")
        if prior == "3.3.25":
            site = row.get("executor")
            host = accepted[row["baseCase"]]["host"] if "baseCase" in row else entries[row["entry"]]
            if (not selected_executor_site(contract, host, site)
                    or "baseCase" not in row and row["entry"] != site["entry"]):
                raise ValueError("supplement lacks a selected execution site")
        obligations.update(keys)
        operations.add((episode, operation))
        episodes.add(episode)
        if "baseCase" not in row:
            standalone.append(row)
            continue
        if "evidenceKind" in row or row["baseCase"] not in accepted:
            raise ValueError("invalid supplementary base")
        base = row["baseCase"]
        keys, current = row.get("supportedObligations"), row.get("current")
        if prior == "3.3.25" and not supplement_executor_matches(cases[base], site["entry"]):
            raise ValueError("supplement must execute at its declared entry")
        if (prior == "3.3.25" and cases[base]["scope"] == "v33-dynamic-model-routing"
                and not selected_executor_site(contract, host, row.get("writer"))):
            raise ValueError("managed selection lacks a selected writer site")
        if published_3324:
            _supplement_basis(contract, cases[base], keys, _PREVIOUS_CONTINUITY_POLICY)
        else:
            supplement_basis(contract, cases[base], keys)
        declared = cases[base]["conditions"]
        original = facts.get(base, {}).get("original", {})
        if (not isinstance(current, dict) or current.get("subject") != readback["subject"]
                or current.get("packageSha256") != accepted[base]["packageSha256"]
                or digest == original.get("recordSha256") or digest == accepted[base].get("recordSha256")
                or episode == original.get("episodeId") or episode == accepted[base].get("episodeId")
                or any(episode == declared.get(k, {}).get("episodeId")
                       for k in ("currentDecisionBinding", "liveDevelopmentBinding"))):
            raise ValueError("supplement lacks a distinct execution on this subject")
        if published_3324:
            for key in keys:
                reported.setdefault(key, set()).add(base)
    if standalone:
        rule = _INDEPENDENT_OBLIGATION_POLICY
        declared = _entry_selection(policy, entries, surfaces.get("modeCatalog"))
        if (not declared or policy.get("independentObligationEvidence") != rule or any(
                row.get("entry") not in declared["selected"] or row["entry"] not in admission["entrySelection"]["selected"]
                or not _independent_obligation(row, criteria[rule["obligation"]]) for row in standalone)):
            raise ValueError("independent observation cites an undeclared entry or criterion")
    contradicted = {oid for key in accepted for oid in facts.get(key, {}).get("contradictedOutcomes", [])}
    for oid, keys in mapping.items():
        sources, _, independent = obligation_sources(cases, accepted, criteria[oid], facts, extra)
        sources.update(reported.get(oid, ()))
        if oid in contradicted or not _strings(keys, empty=independent) or not set(keys) <= sources:
            raise ValueError("observed obligation lacks matching evidence")
    return accepted, entries


def _graph_run(run, pins, subject, contract, packages, *, published_3324=False, root=None, replay_budget=None):
    policy = contract["acceptance"]["admission"]
    if len(packages) > 1 and (not _strings(policy.get("requiredHosts"))
                              or set(policy["requiredHosts"]) != packages.keys()):
        raise ValueError("multi-host observations require host-specific admission evidence")
    report, readback = [
        _strict_json_object(_graph_evidence(run / f"{name}.json", digest).decode("utf-8-sig"))
        for name, digest in pins.items()
    ]
    admission = report["evidenceAdmission"]
    package_sha = next(iter(packages.values()))
    version = contract["delivery"]["version"]
    legacy_193 = version == "3.3.20-dev.47+r193"
    legacy_192 = version == "3.3.20-dev.46+r192"
    cases_field = "accepted" if legacy_193 else "acceptedCases"
    phases = readback["phases"]
    receipt = phases[0]["root"]
    if (report["valid"] is not True or report["productId"] != contract["productId"]
            or report["release"] != version
            or {k: v["identity"]["packageSha256"] for k, v in report["hostChecks"].items()} != packages
            or readback["subject"] != subject or readback["reportSha256"] != pins["report"]
            or [phase["phase"] for phase in phases] != ["observe", "recheck"]
            or receipt != phases[1]["root"] or not _graph_root_is_bound(receipt, version, legacy_192)
            or any(len({phase[key] for phase in phases}) != 2 or any(
                not _graph_digest(phase[key]) for phase in phases)
                for key in ("nativeSha256", "controlSha256"))
            or admission["acceptedCases"] != readback[cases_field]
            or type(admission["candidateEligible"]) is not bool
            or admission["candidateEligible"] is not readback["candidateEligible"]):
        raise ValueError("report and readback do not bind to the same acceptance subject")
    if not legacy_193 and (phases[0]["nonce"] == phases[1]["nonce"]
        or not all(_graph_digest(phase["nonce"], 32) for phase in phases)):
        raise ValueError("readback stage identity is invalid")
    if legacy_192:
        if readback["passed"] is not True:
            raise ValueError("the historical readback did not pass")
    elif (admission["progress"] != readback["progress"]
          or not legacy_193 and readback["projectionMatchesOfficial"] is not True):
        raise ValueError("readback progress or projection differs from the official report")
    if not (legacy_192 or legacy_193) and not _graph_digest(readback["scopeSha256"]):
        raise ValueError("readback intake identity is invalid")
    if legacy_193 and "requirementA01" in readback and (
        readback["requirementA01"] != admission["acceptanceRequirements"]["A01"]
    ):
        raise ValueError("the historical A01 readback disagrees with the official report")
    # Single-host readbacks can predate explicit case pins but still assert obligation links.
    pinned = len(packages) > 1 or any("caseBindings" in view for view in (admission, readback))
    linked = pinned or any("obligationToCase" in view for view in (admission, readback))
    if not linked and admission.get("packageReuse", {}) != {}:
        raise ValueError("package reuse lacks an observed case binding")
    if linked:
        accepted, entries = _check_case_bindings(contract, packages, admission, readback, pinned,
                                                 published_3324=published_3324, root=root, replay_budget=replay_budget)
    for section in ("currentApplicability", "currentParentApplicability", "obligationEvidence"):
        for key, item in admission.get(section, {}).items():
            current = item["current"]
            if linked:
                if section == "obligationEvidence":
                    host = accepted[item["baseCase"]]["host"] if "baseCase" in item else entries[item["entry"]]
                else:
                    host = accepted[key]["host"]
                package_sha = packages[host]
            if current["subject"] != subject or current["packageSha256"] != package_sha:
                raise ValueError("an admitted observation belongs to a different subject or package")
    return admission, None if legacy_192 or legacy_193 else readback


_PACKAGE_LINKS = {"mechanismFiles": "declares-package-mechanism-file",
                  "referenceFiles": "declares-package-reference-file"}


def _release_relations(contract, admission, readback, *, published_3324=False):
    nodes, edges = {}, []
    policy = contract["acceptance"]["admission"]
    requirements = policy["acceptanceRequirements"]
    base = "/acceptance/admission"
    if any("entryEvidenceModel" in row.get("conditions", {}) for row in [*policy["scopes"], *policy["cases"]]):
        if errors := admission_contract_errors(contract, historical=published_3324):
            raise ValueError(errors[0])

    def node(kind, key, row, pointer, properties, *evidence):
        node_id = f"{kind}:{key}"
        labels = {}
        for label, field in _GRAPH_LABEL_FIELDS.items():
            if field in row:
                values = row[field]
                labels[label] = [values] if isinstance(values, str) else sorted(set(values))
        labels.update(kind=[kind])
        if "state" in properties:
            labels["state"] = [properties["state"]]
        if node_id in nodes:
            raise ValueError("duplicate graph node in development declaration")
        nodes[node_id] = {"id": node_id, "kind": kind, "key": key, "labels": labels,
                          "properties": properties,
                          "sourceRefs": [{"source": "development", "pointer": pointer}, *evidence]}
        if kind in ("scope", "case"):
            for i, scenario in enumerate(row.get("scenarios", [])):
                edge(node_id, "selects-scenario", f"scenario:{scenario}", f"{pointer}/scenarios/{i}")
        return node_id

    def edge(source, relation, target, pointer, properties=None, evidence=None):
        refs = [{"source": "development", "pointer": pointer}] if pointer else []
        if evidence:
            refs.append(evidence)
        edges.append({"from": source, "type": relation, "to": target, "sourceRefs": refs,
                      "properties": properties or {}})

    def file_ref(filename, pointer, *, package_only=False, state="declared"):
        file_id = f"file:{filename}"
        if file_id not in nodes:
            properties = {"path": filename, "state": state}
            if package_only:
                properties["behavioralImpact"] = "unknown"
            node("file", filename, {}, pointer, properties)
        return file_id

    def report_ref(pointer):
        return {"source": "report", "pointer": "/evidenceAdmission/" + pointer}

    accepted = set(admission["acceptedCases"]) if admission else set()
    if admission:
        surfaces = contract.get("capabilityMap", {}).get("entrySurfaces", {})
        entries = {row["id"]: row["host"] for row in surfaces.get("rows", [])}
        _checked_reviews(admission, accepted, entries)
    cases_by_id = {row["id"]: row for row in policy["cases"]}
    observed = set(readback["observedObligations"]) if readback else set()
    verdicts = admission["acceptanceRequirements"] if admission else {}
    current = contract.get("cycle", {}).get("targetVersion") == "3.3.25"
    if admission and current:
        selection = _entry_selection(policy, entries, surfaces.get("modeCatalog"))
        if (selection is None or _hash(admission.get("entrySelection")) != _hash(_entry_selection_report(selection))
                or not selection["final"] and accepted.intersection(selection["caseIds"])):
            raise ValueError("entry selection disagrees with the declaration or accepted cases")
        rejections = admission.get("caseRejections", {})
        if (not isinstance(rejections, dict) or not rejections.keys() <= cases_by_id.keys()
                or accepted.intersection(rejections) or not all(_strings(reasons) for reasons in rejections.values())):
            raise ValueError("case rejections conflict with the declaration or accepted cases")
        _check_supplements(policy, admission)
        declaration_summary = _case_binding_summary(contract, policy)
        gaps = declaration_summary["scenarioDutyGaps"]
        if (admission.get("scenarioDutyGaps") != gaps
                or gaps and (verdicts["A08"]["complete"] or admission["functionalCompletion"])):
            raise ValueError("scenario duty coverage conflicts with the current declaration")
    if admission and (
        verdicts.keys() != {row["id"] for row in requirements}
        or any(type(verdict["complete"]) is not bool for verdict in verdicts.values())
        or sum(verdict["complete"] for verdict in verdicts.values()) != admission["progress"]["requirementsComplete"]
        or ("A08" in verdicts and verdicts["A08"].get("blockedBy") != _integration_blockers(verdicts))
        or not accepted <= cases_by_id.keys()
        or len(admission["acceptedCases"]) != len(accepted)
        or len(accepted) != admission["progress"]["casesAccepted"]
        or readback and (len(observed) != len(readback["observedObligations"])
                         or len(observed) != readback["obligationCount"])
    ):
        raise ValueError("acceptance counts or identifiers disagree with the declaration")

    duties = contract["acceptance"].get("duties", [])
    # Published graph readbacks retain their original relation vocabulary.
    if current:
        issues = _implementation_order_errors({d["id"]: d.get("dependsOn") for d in duties})
        if issues:
            raise ValueError(issues[0])
    for index, duty in enumerate(duties):
        fields = ("name", "activationWhen", "requiredOutcome", "normalEntry", "failureOracle")
        node("duty", duty["id"], {"duties": [duty["id"]]}, f"/acceptance/duties/{index}",
             {"state": "declared", **{field: duty[field] for field in fields}})
        if current:
            for offset, prerequisite in enumerate(duty["dependsOn"]):
                edge(f"duty:{duty['id']}", "implementation-depends-on", f"duty:{prerequisite}",
                     f"/acceptance/duties/{index}/dependsOn/{offset}")

    for index, scenario in enumerate(contract.get("environmentControl", {}).get("adaptationScenarios", [])):
        pointer = f"/environmentControl/adaptationScenarios/{index}"
        fields = ("trigger", "requiredEffect", "failureOracle")
        key = node("scenario", scenario["id"], scenario, pointer,
                   {"state": "declared", **{k: scenario[k] for k in fields}})
        for offset, duty in enumerate(scenario["duties"]):
            edge(key, "scenario-maps-to-duty", f"duty:{duty}", f"{pointer}/duties/{offset}")

    # The capability map is a dated design review. Only the admission sources
    # below may attach acceptance observations to this maintenance view.
    capability_map = contract.get("capabilityMap", {})
    for index, native in enumerate(capability_map.get("native", [])):
        fields = ("name", "surface", "conditions", "officialSource")
        node("native-capability", native["id"], native, f"/capabilityMap/native/{index}",
             {"state": "declared", **{field: native[field] for field in fields}})
    for index, mapping in enumerate(capability_map.get("accord", [])):
        duty_id = f"duty:{mapping['dutyId']}"
        pointer = f"/capabilityMap/accord/{index}"
        if duty_id not in nodes or "designReview" in nodes[duty_id]["properties"]:
            raise ValueError("capability map must resolve to one declared duty")
        duty_node = nodes[duty_id]
        duty_node["properties"]["designReview"] = {
            "reviewedAt": capability_map["reviewedAt"],
            **{key: mapping[key] for key in ("role", "nextProbe", "assessment")}}
        duty_node["sourceRefs"].extend([{"source": "development", "pointer": pointer},
                                       {"source": "development", "pointer": "/capabilityMap/reviewedAt"}])
        for offset, capability_id in enumerate(mapping["nativeIds"]):
            edge(duty_id, "maps-to-native-capability", f"native-capability:{capability_id}",
                 f"{pointer}/nativeIds/{offset}")

    role_scopes = {scope["id"] for scope in policy["scopes"]
                   if scope.get("conditions", {}).get("entryEvidenceModel") == "responsibility-v1"}
    for index, scope in enumerate(policy["scopes"]):
        node("scope", scope["id"], scope, f"{base}/scopes/{index}", {})
    for index, case in enumerate(policy["cases"]):
        key, pointer = case["id"], f"{base}/cases/{index}"
        state = ("accepted" if key in accepted else "not-admitted") if admission else "unobserved"
        props = {"state": state}
        refs = [report_ref("acceptedCases")] if admission else []
        if admission and key in admission.get("recallEvidence", {}):
            item = admission["recallEvidence"][key]
            props["recallEvidence"] = {"channels": item["trace"]["channels"],
                                       "route": item["trace"]["decision"]["route"],
                                       "recordSha256": item["recordSha256"], "evidenceSha256": item["evidenceSha256"]}
            refs.append(report_ref(f"recallEvidence/{key}"))
        for section in ("currentApplicability", "currentParentApplicability"):
            if admission and key in admission.get(section, {}):
                item = admission[section][key]
                props[section] = {"originalSubject": item["original"]["subject"],
                                  "evidenceSha256": item["evidenceSha256"],
                                  "sourceDelta": item.get("contemporary", {}).get("sourceDelta")}
                refs.append(report_ref(f"{section}/{key}"))
        case_id = node("case", key, case, pointer, props, *refs)
        edge(case_id, "case-in-scope", f"scope:{case['scope']}", pointer + "/scope")
        for field, relation in (("oracleFiles", "uses-oracle-file"),
                                ("packageFiles", "declares-package-file")):
            for offset, filename in enumerate(case.get(field, [])):
                ref = f"{pointer}/{field}/{offset}"
                edge(case_id, relation, file_ref(filename, ref), ref)
        if duties:
            for offset, duty_id in enumerate(case.get("duties", [])):
                edge(case_id, "case-tests-duty", f"duty:{duty_id}", f"{pointer}/duties/{offset}")
    defined, missing_pairs = set(), set()
    for index, rule in enumerate(requirements):
        key, pointer = rule["id"], f"{base}/acceptanceRequirements/{index}"
        verdict = verdicts.get(key, {})
        evidence = report_ref(f"acceptanceRequirements/{key}")
        obligations = {item["id"] for item in rule["outcomeObligations"]}
        missing = set(verdict["missingObligations"]) if admission and obligations else set()
        reasons = verdict["missingObligationReasons"] if admission and obligations else {}
        coverage = rule["requiredCoverage"]
        gaps = verdict["missingScopes"] if admission else {}
        if admission and (not missing <= obligations or reasons.keys() != missing
                          or any(not _text(reason) for reason in reasons.values())
                          or readback and observed & obligations != obligations - missing
                          or gaps.keys() != coverage.keys()
                          or any(item["scope"] not in gaps[item["claim"]]
                                 for item in rule["outcomeObligations"] if item["id"] in missing)
                          or verdict["complete"] and (missing or any(gaps.values()) or verdict.get("blockedBy"))):
            raise ValueError(f"{key}: obligation verdicts disagree with the readback")
        defined.update(obligations)
        requirement = node("requirement", key, {}, pointer, {"complete": verdict.get("complete")},
                           *([evidence] if admission else []))
        for claim, scopes in coverage.items():
            missing_scopes = set(gaps[claim]) if admission else set()
            if not missing_scopes <= set(scopes):
                raise ValueError(f"{key}: report gap is absent from the declaration")
            missing_pairs.update((claim, scope) for scope in missing_scopes)
            for offset, scope in enumerate(scopes):
                state = ("missing" if scope in missing_scopes else "covered") if admission else "unobserved"
                if state == "covered" and not _scope_cases_covered(cases_by_id, accepted, scope, claim, admission):
                    raise ValueError(f"{key}: scope coverage lacks its required cases")
                edge(requirement, "requires-scope", f"scope:{scope}",
                     f"{pointer}/requiredCoverage/{claim}/{offset}", {"claim": claim, "state": state},
                     evidence if admission else None)
        for offset, item in enumerate(rule["outcomeObligations"]):
            item_id, item_ref = item["id"], f"{pointer}/outcomeObligations/{offset}"
            state = ("missing" if item_id in missing else "supported") if admission else "unobserved"
            refs = [evidence] if admission else []
            if readback:
                refs.append({"source": "readback", "pointer": "/observedObligations"})
            properties = {"state": state}
            if (published_3324 and readback and item_id in observed
                    and item_id in _PREVIOUS_CONTINUITY_POLICY["obligations"]
                    and any(item_id in row["supportedObligations"]
                            for row in admission.get("obligationEvidence", {}).values()
                            if row.get("baseCase") == _PREVIOUS_CONTINUITY_POLICY["baseCase"])):
                properties.update(historicalOnly=True, reportedSupplementEntry="cx-sdk")
                refs.append(report_ref("obligationEvidence"))
            labels = {"claims": [item["claim"]]}
            parts = item.get("pointer", "").split("/")
            if "pointer" in item:
                properties["predicate"] = item["pointer"]
            if item["scope"] in role_scopes and len(parts) >= 5 and parts[1:3] == ["effect", "entryCapabilityCoverage"]:
                entry = parts[3]
                mode = parts[5] if len(parts) == 7 and parts[4] == "modes" else None
                labels["entry"] = entry
                properties["role"] = entry_evidence_role(entry, mode)
                if mode:
                    properties["mode"] = mode
            if item_id in missing:
                properties["reason"] = reasons[item_id]
            obligation = node("obligation", item_id, labels, item_ref, properties, *refs)
            if "source" in item:
                criterion = item["source"]
                criterion_file = file_ref(criterion["path"], item_ref + "/source/path")
                edge(obligation, "has-criterion-in-file", criterion_file, item_ref + "/source",
                     {"anchor": criterion["anchor"]})
            edge(requirement, "has-obligation", obligation, item_ref)
            edge(obligation, "obligation-in-scope", f"scope:{item['scope']}", item_ref + "/scope")
        for dependency in verdict.get("blockedBy", []):
            edge(requirement, "blocked-by", f"requirement:{dependency}", None, evidence=evidence)
    # Package declarations add provenance without implying case or obligation links.
    cycle = contract.get("cycle", {})
    targets = cycle.get("qualificationHosts", [])
    if not _strings(targets, empty=True):
        raise ValueError("invalid qualification hosts")
    candidates = cycle.get("futureAdaptationCandidates", [])
    if errors := external_product_references_errors(candidates):
        raise ValueError(errors[0])
    if not targets and cycle.get("additionalHostAdaptation") == "qualification-only":
        candidates = []  # Older plans named the selected hosts only in prose.
    active = set(targets) | {p["id"] for p in contract["delivery"]["hostProjections"]}
    for index, row in enumerate(candidates):
        if row["id"] not in active:
            node("candidate-host", row["id"], {"host": row["id"]},
                 f"/cycle/futureAdaptationCandidates/{index}", {"state": "candidate-only"})
    for index, host in enumerate(targets):
        node("qualification-host", host, {"host": host}, f"/cycle/qualificationHosts/{index}",
             {"state": "qualification-only"})
    for offset, projection in enumerate(contract["delivery"]["hostProjections"]):
        pointer = f"/delivery/hostProjections/{offset}"
        host = projection["id"]
        if host in targets:
            raise ValueError("qualification-only host also declares a delivery package")
        host_projection = node("host-projection", host, {"host": host}, pointer, {
            "state": "declared", "packageVersion": projection["packageVersion"],
            "packageSha256": projection["packageSha256"],
        })
        ref = pointer + "/manifest"
        edge(host_projection, "declares-package-manifest",
             file_ref(projection["manifest"], ref, package_only=True), ref)
        for field, relation in _PACKAGE_LINKS.items():
            for index, filename in enumerate(projection.get(field, [])):
                ref = f"{pointer}/{field}/{index}"
                edge(host_projection, relation, file_ref(filename, ref, package_only=True), ref)
    # Add guidance last. Files already tied to delivery keep that role.
    if "coordinationEntry" in capability_map:
        entry = capability_map["coordinationEntry"]
        prefix = "/capabilityMap/coordinationEntry"
        steps = {"composer": "composed-by", "exporter": "exports-entry-via",
                 "fileWriter": "writes-entry-file-via", "packageWriter": "writes-entry-package-via"}
        for index, row in enumerate(entry["sections"]):
            pointer = f"{prefix}/sections/{index}"
            path = row.get("source", entry["source"])
            if (not _text(path) or not _strings(row["host"]) or not set(row["host"]) <= active
                    or not _strings(row["duties"]) or not _text(row["id"])):
                raise ValueError("invalid guidance section")
            key = node("guidance-section", row["id"], row, pointer, {"state": "review-only"})
            ref = (pointer if "source" in row else prefix) + "/source"
            edge(key, "reads-guidance-source", file_ref(path, ref, state="review-only"), ref)
            for field, relation in steps.items():
                if field in row:
                    if not _text(row[field]):
                        raise ValueError("invalid guidance build source")
                    ref = f"{pointer}/{field}"
                    edge(key, relation, file_ref(row[field], ref, state="review-only"), ref)
            for offset, duty in enumerate(row["duties"]):
                edge(key, "guides-duty", f"duty:{duty}", f"{pointer}/duties/{offset}")
    if not observed <= defined or any(rel["to"] not in nodes for rel in edges):
        raise ValueError("graph refers to an undeclared node")
    if admission:
        required_pairs = {(claim, scope) for claim, scopes in policy["requiredCoverage"].items() for scope in scopes}
        progress = admission["progress"]
        if (not missing_pairs <= required_pairs or len(required_pairs) != progress["coverageTotal"]
                or len(required_pairs - missing_pairs) != progress["coverageVerified"]):
            raise ValueError("scope totals disagree with the report gaps")
        if current:
            # Rebuild both summaries before filtering. Multiple requirements
            # can share a scope, each with its own missing obligations.
            missing = {key: row.get("missingObligations", []) for key, row in verdicts.items()}
            coverage, _, bound = _scope_coverage(contract, cases_by_id, accepted, missing)
            coverage["caseBindingGaps"] = declaration_summary["caseBindingGaps"]
            actual = {key: admission.get(key) for key in coverage}
            if _hash(actual, limit=_GRAPH_EVIDENCE_LIMIT) != _hash(coverage, limit=_GRAPH_EVIDENCE_LIMIT):
                raise ValueError("scope coverage disagrees with the admitted cases or missing obligations")
            expected = _acceptance_progress(policy, verdicts, declaration_summary, accepted, bound)
            if _hash(progress) != _hash(expected) or readback and _hash(readback["progress"]) != _hash(expected):
                raise ValueError("progress disagrees with the declaration or report gaps")
        if admission["candidateEligible"] and (len(accepted) != len(policy["cases"]) or missing_pairs
                or not all(verdict["complete"] for verdict in verdicts.values())
                or admission["functionalCompletion"] is not True or admission["errors"]):
            raise ValueError("candidate eligibility conflicts with recorded acceptance gaps")
    return nodes, edges


def _declared_packages(root, revision, delivery, *, check_checkout=False, budget=None):
    """Verify every declared package under one read budget, before narrowing the view."""
    projections = delivery["hostProjections"]
    if not isinstance(projections, list) or not _strings([p["id"] for p in projections]):
        raise ValueError("expected one package per distinct host")
    if budget is None:
        budget = {"calls": 0, "files": 0, "bytes": 0}
    packages, paths = {}, set()
    for projection in projections:
        package = projection_package(projection)
        snapshot = _assessment_package_snapshot(root, revision, package, budget, budget.get("packageSnapshots"))
        if not paths.isdisjoint(snapshot["files"]):
            raise ValueError("host package trees overlap")
        paths.update(snapshot["files"])
        manifest = _strict_json_object(snapshot["files"][projection["manifest"]].decode("utf-8"))
        check_generated_projection(projection, snapshot["files"], snapshot["sha256"], manifest["version"],
                                   checkout=root if check_checkout else None)
        if (snapshot["sha256"] != projection["packageSha256"]
                or projection["packageId"] != manifest.get("name")
                or projection["packageVersion"] != manifest["version"]
                or projection["packageVersion"] != delivery["version"]):
            raise ValueError("Git package contents or version disagree with the development declaration")
        for field in ("skill", "contract"):
            if field in projection and projection[field] not in snapshot["files"]:
                raise ValueError(f"host {field} is outside its package")
        for field in _PROJECTION_FILE_FIELDS:
            members = projection.get(field, [])
            if (not isinstance(members, list)
                    or any(not isinstance(path, str) or path not in snapshot["files"] for path in members)):
                raise ValueError(f"host projection member in {field} is absent from the Git package")
        packages[projection["id"]] = snapshot
    return packages


def read_delivery_package(root, host):
    """Build only from declared Git bytes. Packaging grants no release or installation."""
    subject = evidence_subject(root)
    revision = subject["revision"]
    contract = _strict_json_object(_git(root, "show", f"{revision}:{DEVELOPMENT_FILE}").decode("utf-8"))
    delivery = contract["delivery"]
    required = contract["acceptance"]["admission"]["requiredHosts"]
    selected = contract["cycle"]["existingHosts"]
    previews = contract["cycle"]["qualificationHosts"]
    if (contract.get("schema") != V5_SCHEMA or contract["acceptance"]["admission"]["schema"] != CURRENT_SCHEMA
            or not _strings(selected) or not _strings(required) or host not in required or set(required) != set(selected)
            or not _strings(previews, empty=True) or not set(required).isdisjoint(previews)
            or set(required) != {row["id"] for row in delivery["hostProjections"]}):
        raise ValueError("host is outside the declared delivery scope")
    return subject, _declared_packages(root, revision, delivery, check_checkout=True)[host]


def _published_graph_packages(root, subject, contract, *, budget=None):
    """Check v3.3.24's published build receipt. Never execute Git-supplied renderers.

    This read-only path supplies hashes, never files to package, admit or install.
    The build.json member is copied verbatim from the official release archive.
    """
    raw = _graph_evidence(Path(__file__).resolve().parents[1] / _BUILD_3324, _BUILD_3324_SHA256)
    build = _strict_json_object(raw.decode("utf-8"))
    delivery = contract["delivery"]
    codex, ag = delivery["hostProjections"]
    prefix = projection_package(ag) + "/"
    members = {prefix + name: value for name, value in build["packageFiles"].items()}
    paths = {ag["manifest"], ag["contract"], ag["skill"]}
    for group in _PROJECTION_FILE_FIELDS:
        paths.update(ag[group])
    digest = sha256(b"".join(name.encode() + b"\0" + bytes.fromhex(members[name])
                             for name in sorted(members))).hexdigest()
    if (subject != build["subject"] or subject["revision"] != _RELEASE_3324
            or contract["cycle"]["targetVersion"] != "3.3.24" or delivery["version"] != "3.3.24"
            or contract["acceptance"]["admission"]["supplementalContinuityEvidence"] != _PREVIOUS_CONTINUITY_POLICY
            or (codex["id"], ag["id"]) != ("codex", build["hostAdapter"])
            or ag["packageVersion"] != build["packageVersion"] or paths != members.keys()
            or digest != build["packageSha256"] or digest != ag["packageSha256"]):
        raise ValueError("published build does not match this release")
    inputs = build["sources"]
    data, _ = _batch_blobs(root, [f"{_RELEASE_3324}:{name}" for name in inputs])
    if [sha256(blob).hexdigest() for blob in data] != list(inputs.values()):
        raise ValueError("published build does not match the original Git sources")
    snapshots = _declared_packages(root, _RELEASE_3324, {**delivery, "hostProjections": [codex]}, budget=budget)
    snapshots[ag["id"]] = {"sha256": digest, "publishedFiles": members, "prefix": prefix}
    return snapshots


def _focused_file_digest(root, revision, path, snapshots):
    locator = f"{revision}:{path}"
    for package in snapshots.values():
        if path in package.get("publishedFiles", {}):
            key = path.removeprefix(package["prefix"]).replace("~", "~0").replace("/", "~1")
            return f"{_BUILD_3324}#/packageFiles/{key}", package["publishedFiles"][path]
        if "files" not in package:
            continue
        if path in package["files"]:
            if "sources" in package:
                locator = "generated:" + locator
            return locator, sha256(package["files"][path]).hexdigest()
    entry = _git(root, "ls-tree", "-z", revision, "--", path)
    metadata, _, name = entry.partition(b"\t")
    if (name != path.encode() + b"\0"
            or metadata.split()[:2] not in ([b"100644", b"blob"], [b"100755", b"blob"])):
        raise ValueError("focused file must be a regular Git blob at the selected revision")
    return locator, sha256(_git(root, "cat-file", "blob", locator)).hexdigest()


def query_release_graph(root, revision="HEAD", *, run=None, report_sha256=None,
                        readback_sha256=None, focus=None, labels=()):
    """Derive a read-only maintenance view from one Git subject and optional pinned evidence."""
    graph = {"schema": "yiyuan-accord-relation-graph/v1", "domain": "maintenance",
             "valid": False, "state": "unavailable", "subject": None, "sources": {},
             "nodes": [], "edges": []}
    try:
        pins = {"report": report_sha256, "readback": readback_sha256}
        if run is None and any(value is not None for value in pins.values()):
            raise ValueError("supply the run directory with both evidence pins")
        if run is not None and not all(_graph_digest(value) for value in pins.values()):
            raise ValueError("supply independent SHA-256 pins for both evidence files")
        selections = []
        for expression in labels:
            dimension, equals, value = expression.partition("=")
            if not equals or not value or dimension not in (*_GRAPH_LABEL_FIELDS, "kind", "state"):
                raise ValueError("use a host, entry, claim, duty, kind or state label with DIMENSION=VALUE")
            selections.append((dimension, value))
        root = Path(root).resolve()
        subject = evidence_subject(root, revision)
        locator = f"{subject['revision']}:{DEVELOPMENT_FILE}"
        raw = _git(root, "show", locator)
        contract = _strict_json_object(raw.decode("utf-8"))
        if contract["schema"] != V5_SCHEMA or contract["acceptance"]["admission"]["schema"] != CURRENT_SCHEMA:
            raise ValueError("the Git subject uses an unsupported development or acceptance format")
        delivery = contract["delivery"]
        published_3324 = subject["revision"] == _RELEASE_3324
        replay_budget = {"calls": 0, "files": 0, "bytes": 0, "packageSnapshots": {}} if run is not None else None
        snapshots = (_published_graph_packages(root, subject, contract, budget=replay_budget) if published_3324
                     else _declared_packages(root, subject["revision"], delivery, budget=replay_budget))
        packages = {k: v["sha256"] for k, v in snapshots.items()}
        sources = {"development": {"locator": locator, "sha256": sha256(raw).hexdigest()}}
        if published_3324:
            sources["publishedBuild"] = {"locator": _BUILD_3324, "sha256": _BUILD_3324_SHA256}
        admission = readback = None
        if run is not None:
            run = Path(run).absolute()
            admission, readback = _graph_run(run, pins, subject, contract, packages, published_3324=published_3324,
                                             root=root, replay_budget=replay_budget)
            for name, digest in pins.items():
                sources[name] = {"locator": str(run / f"{name}.json"), "sha256": digest}
        nodes, edges = _release_relations(contract, admission, readback, published_3324=published_3324)
        selected = set(nodes)
        if focus:
            matches = [node_id for node_id, node in nodes.items() if focus in (node_id, node["key"])]
            if len(matches) != 1:
                raise ValueError("focus must resolve to one declared node")
            focal, = matches
            selected = {focal}
            for rel in edges:
                if focal == rel["from"]:
                    selected.add(rel["to"])
                if focal == rel["to"]:
                    selected.add(rel["from"])
            if nodes[focal]["kind"] == "file":
                # A file identifies review candidates. The case contract owns the
                # duty and scope links, and only the criterion owns its anchor.
                case_ids = {key for key in selected if nodes[key]["kind"] == "case"}
                selected.update(rel["to"] for rel in edges if rel["from"] in case_ids
                                and rel["type"] in {"case-tests-duty", "case-in-scope"})
                scopes = {rel["to"] for rel in edges if rel["from"] in case_ids
                          and rel["type"] == "case-in-scope"}
                selected.update(rel["from"] for rel in edges if rel["to"] in scopes
                                and rel["type"] == "obligation-in-scope")
                locator, digest = _focused_file_digest(root, subject["revision"], nodes[focal]["key"], snapshots)
                sources["focusedFile"] = {"locator": locator, "sha256": digest}
                nodes[focal]["sourceRefs"].append({"source": "focusedFile", "pointer": ""})
            elif nodes[focal]["kind"] != "scenario":
                # Other cases in a selected scope may exercise different conditions.
                scope_ids = {key for key in selected if nodes[key]["kind"] == "scope"}
                selected.update(rel["from"] for rel in edges
                                if rel["type"] == "case-in-scope" and rel["to"] in scope_ids)
        selected = {key for key in selected if all(
            value in nodes[key]["labels"].get(dimension, ()) for dimension, value in selections)}
        if run is not None:
            planning = {key for key, node in nodes.items()
                        if node["properties"].get("state") in ("candidate-only", "qualification-only", "review-only")}
            if (focus and focal in planning) or selected <= planning:
                raise ValueError("selection has no applicable delivery evidence")
            for name, digest in pins.items():
                _graph_evidence(run / f"{name}.json", digest)
        if revision == "HEAD" and evidence_subject(root) != subject:
            raise ValueError("HEAD changed during graph derivation")
        identity = ({"packageSha256": next(iter(packages.values()))} if len(packages) == 1
                    else {"packageSha256ByHost": packages})
        graph.update(valid=True, state="observed" if admission else "declared",
                     subject={**subject, "version": delivery["version"], **identity}, sources=sources,
                     nodes=[node for key, node in nodes.items() if key in selected],
                     edges=[rel for rel in edges if rel["from"] in selected and rel["to"] in selected],
                     acceptance=({**({"host": next(iter(packages))} if len(packages) == 1 else {"hosts": sorted(packages)}),
                                  **{key: admission[key] for key in ("progress", "candidateEligible")},
                          "obligationsRechecked": readback is not None and not published_3324} if admission else None))
        if published_3324 and admission:
            graph["acceptance"]["historicalOnly"] = True
            graph["acceptance"]["claimLimit"] = (
                "Original v3.3.24 report only. Source pins were not retained. "
                "The A05 SDK supplement does not establish a current Desktop takeover.")
    except ValueError as error:
        graph["error"] = str(error)
    except (LookupError, AttributeError, TypeError, OSError, subprocess.SubprocessError):
        graph["error"] = "a required source, Git object or graph field is unavailable"
    return graph


def _successor_navigation_errors(root, node, cycle=None):
    """Check bounded cross-document identifiers, not prose adequacy or behavior."""
    errors = []
    expected = {"BASELINE": {f"F{i:02}" for i in range(1, 9)},
                "PLAN": {f"{p}{i:02}" for p in ("F", "W", "A") for i in range(1, 9)}
                        | {f"S{i}" for i in range(6)},
                "PROCEDURE": set(),
                "ACCEPTANCE": {f"A{i:02}" for i in range(1, 9)}}
    for name, locator in V5_DOCUMENTS.items():
        data, state = _bounded_regular_bytes(Path(root) / locator)
        if state is not None:
            errors.append(f"current development document unavailable: {locator}")
            continue
        text = data.decode("utf-8")
        if name == "PLAN":
            if cycle and cycle["targetVersion"] in _QUALIFICATION_TARGETS:
                def names(anchor):
                    section = text.partition(f'<a id="{anchor}">')[2].partition('<a id=')[0]
                    return sorted(re.findall(r"^\|\s*([^|\n]+?)\s*\|", section, re.M)[2:])

                hosts = {r["id"]: r["name"] for r in cycle["futureAdaptationCandidates"]}
                selected = [hosts[k] for k in cycle["qualificationHosts"] + cycle["existingHosts"] if k in hosts]
                if (names("host-work-3321") != sorted(["ChatGPT/Codex", *selected])
                        or names("host-candidates") != sorted(selected)):
                    errors.append("preview hosts differ between plan and machine projection")
                future = hosts.keys() - set(cycle["qualificationHosts"]) - set(cycle["existingHosts"])
                if names("future-hosts") != sorted(hosts[k] for k in future):
                    errors.append("future hosts differ between plan and machine projection")
            identity = re.search(r"^节点：([^\s·]+) · 修订：([^\s·]+) ·", text, re.MULTILINE)
            if not identity or identity.groups() != (node["id"], node["revision"]):
                errors.append("current consensus node metadata differs between plan and machine projection")
        ids = set(re.findall(r"\b(?:[FWA][0-9]{2}|S[0-9])\b", text))
        links = ([other for key, other in V5_DOCUMENTS.items() if key != name]
                 if name == "PLAN" else [V5_DOCUMENTS["PLAN"]])
        if not expected[name] <= ids or any(Path(other).name not in text for other in links):
            errors.append(f"current development navigation or mappings unresolved: {locator}")
    return errors


def render_development_plan(contract):
    """Historical v4 derived view; v5 uses independently maintained documents."""
    if contract.get("schema") == V5_SCHEMA:
        raise ValueError("3.3 uses human-maintained dynamic documents, not the historical plan renderer")
    states = {"pending": "待完成", "active": "进行中", "implemented-local-unreleased": "本地实现，未发布"}
    duties = {item["id"]: item for item in contract["acceptance"]["duties"]}
    target = contract["cycle"]["targetVersion"]
    lines = [f"# YIYUAN Accord {target} 开发计划与进度", "",
             "由 `product/development.json` 派生；修改源数据后同步本页，校验会拒绝不一致。", "",
             (f"当前为冻结的 {target} 候选；版本冻结不证明外部验收或发布，不改写历史版本。"
              if contract.get("status") == "candidate-frozen" else
              f"当前为未冻结的开发基线；技术目标 {target} 不构成发布决定，最终路线服从当前用户决定，不改写历史版本。"),
             contract["cycle"]["sourceDecision"], "",
             "动态自适应是原有核心承诺；驱动宿主实现必要结果，按证据保留、合并、删除或补强，暂缓增加宿主适配。", "",
             contract["systemOptimization"].get("continuousCorrection", ""), "",
             "## 工序与验收映射", "",
             "| 工序 | 当前进度 | 执行步骤 | 验收出口 |", "|---|---|---|---|"]
    for stage in contract["systemOptimization"]["workSequence"]:
        lines.append(f"| {stage['title']} | {states[stage['state']]} | {stage['procedure']} | {stage['exit']} |")
    lines += ["", "## 系统质量与工序映射", "",
              contract["systemOptimization"]["rule"], "",
              "| 质量维度 | 必要底线 | 承担工序 | 当前验收 |", "|---|---|---|---|"]
    for axis in contract["systemOptimization"]["qualityAxes"]:
        stages = "、".join(stage["title"] for stage in contract["systemOptimization"]["workSequence"]
                          if axis["id"] in stage["qualityAxes"])
        lines.append(f"| {axis['name']} | {axis['floor']} | {stages} | 未验证 |")
    lines += ["", "## 完整职责覆盖", "",
              contract["acceptance"]["coverageRule"], "",
              "| 职责 | 所属工序 | 历史需求与反例参考 |", "|---|---|---|"]
    for duty_id, duty in duties.items():
        stages = "、".join(stage["title"] for stage in contract["systemOptimization"]["workSequence"]
                          if duty_id in stage["duties"])
        lines.append(f"| {duty['name']} | {stages} | {', '.join(duty['goldenTasks'])} |")
    for retired in contract["acceptance"]["retiredDuties"]:
        lines.append(f"| {retired['id']}（已处置） | {retired['reason']}；{retired['acceptanceChange']} | {', '.join(retired['goldenTasks'])} |")
    admission = contract["acceptance"]["admission"]
    lines += ["", "## 当前证据准入", "",
              f"准入契约：`{admission['schema']}`；已声明 {len(admission['scopes'])} 个作用域、{len(admission['cases'])} 个用例。数量不是通过记录。", "",
              admission["rule"], "",
              f"开发评审：覆盖 {', '.join(admission['reviewPolicy']['requiredAxes'])}；至少 {admission['reviewPolicy']['minimumReviewers']} 名独立评审者。", "",
              admission["reviewPolicy"]["rule"], "",
              "计划只投影验收定义；实际资格由受检来源、精确主体和当前条件计算。静态 CLI 与合成测试不证明实际功能。", ""]
    for claim, ids in admission["requiredCoverage"].items():
        lines.append(f"- `{claim}` 必需作用域：{', '.join(ids)}；未绑定或缺证据仍未完成。" if ids else
                     f"- `{claim}` 当前不提出支持声明；评估完成不能推得增量价值已支持。")
    lines.append("")
    for scope in admission["scopes"]:
        case_ids = [c["id"] for c in admission["cases"] if c["scope"] == scope["id"]]
        lines.append(f"- `{scope['id']}` — `{scope['host']}/{scope['entry']}`；{scope['rule']} 用例：{', '.join(case_ids) or '尚未绑定'}。")
    capability_map = contract["capabilityMap"]
    entries = capability_map["entrySurfaces"]
    lines += ["", "## 宿主家族与入口边界", "",
              f"入口资料核对时间：`{entries['reviewedAt']}`。以下是开发盘点，不是各入口已适配或验收通过。", "",
              entries["rule"], "",
              "| 入口 / 官方来源 | 执行位置 | 环境与权限边界 | 当前观察与未实测项 |",
              "|---|---|---|---|"]
    for row in entries["rows"]:
        lines.append(f"| `{row['id']}` [{row['name']}]({row['officialSource']}) | {row['execution']} | {row['environment']} | {row['observation']} |")
    lines += ["", "## 原生能力与 Accord 职责矩阵", "",
              f"资料核对时间：`{capability_map['reviewedAt']}`。这是现有两宿主的开发评审快照，不是永久能力目录或当前行为验收。",
              "原生项的条件和效果尚需在实际客户端、模型路线及权限下核对。接口存在、配置可见、实际执行和结果成立分别取证。", "",
              "| 原生能力 / 来源 | 能力层 | 已核对的接口或能力 | 适用条件与未证实边界 |",
              "|---|---|---|---|"]
    for capability in capability_map["native"]:
        lines.append(f"| `{capability['id']}` [{capability['name']}]({capability['officialSource']}) | {capability['layer']} | {capability['surface']} | {capability['conditions']} |")
    lines += ["", "| Accord 职责 | 原生候选关系 | Accord 必要介入的假设 | 下一效果验证 |",
              "|---|---|---|---|"]
    for row in capability_map["accord"]:
        lines.append(f"| {duties[row['dutyId']]['name']} | {', '.join(row['nativeIds'])} | {row['role']} | {row['nextProbe']} |")
    lines += ["", "### 当前能力依据与执行边界", "",
              capability_map["representation"], "", capability_map["refreshRule"], "",
              capability_map["runtimeGap"], "",
              "运行时分配要求：" + contract["implementation"]["runtimeRequirement"], "",
              "源数据中的职责依赖、工序、场景和能力引用构成评审关系；它们不证明插件已经执行该链路。", "",
              "### 本机接口观察（非行为验收）", ""]
    for observation in capability_map["localObservations"]:
        lines.append(f"- `{observation['id']}` — {observation['subject']}。{observation['finding']} {observation['claimLimit']}")
    lines += ["", "## 动态适应的必查链路", "",
              "按具体声明选择原生对照、可交付最小组合和受控干扰；不把干净宿主规定为通用运行前提。",
              "环境处理：" + contract["environmentControl"]["handlingRule"], "",
              "| 环境变化 | 要观察的功能效果 | 失败判据 |", "|---|---|---|"]
    for scenario in contract["environmentControl"]["adaptationScenarios"]:
        lines.append(f"| {scenario['trigger']} | {scenario['requiredEffect']} | {scenario['failureOracle']} |")
    lines += ["", "## 当前短板及证据边界", ""]
    for finding in contract["systemOptimization"]["priorityFindings"]:
        lines.append(f"- `{finding['id']}` — `{finding['status']}`：{finding['basis']}")
    lines += ["", "## 发布与收尾约束", "",
              "以下逐项来自当前发布条件；列出不等于通过。发布前证据和发布后收尾按下节顺序落实，不能相互替代。", ""]
    for condition in contract["authority"]["conditionalRelease"]["conditions"]:
        lines.append("- " + _RELEASE_CONDITIONS.get(condition, condition))
    lines += ["", "## 发布顺序", "",
              "更新日志：[CHANGELOG.md](../../CHANGELOG.md)。当前为未发布开发摘要；定版时以精确候选及验收证据核对，不混入历史发布账本。", "",
              "版本内改动提交 → 推送精确候选 → 精确提交的验收与独立评审 → 发布同一提交 → 公共结果及清理核验。",
              "提交不能夹带无关工作；推送成功、工作区干净或本地测试通过都不能单独代替发布验收。", "",
              "开发对话可能保留先前 Accord 暴露、其他能力及继承上下文；停用登记不会抹去既有上下文，不能用开发对话证明普通用户环境下的效果。",
              "本页是计划的可见投影，不是宿主原生计划面板修复，也不是功能完成或发布凭证。", ""]
    return "\n".join(lines)
