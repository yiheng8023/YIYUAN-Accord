"""Task-time evidence admission, conditional on a trusted external observer.

The caller owns provenance, independence, bounded read-only observation and
review authenticity. A callable is a delegation seam, NOT proof of those facts.
For v5, retained execution times remain historical; observe/recheck must freshly
verify applicable host, configuration, authority and continuing-state dependencies.
Missing current evidence is not an unchanged condition. maxAgeSeconds bounds this
observe-through-final-check window, not the age of an immutable, still-applicable result.
No data can select code, commands, imports, credentials or remote access here.
"""

import copy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
from time import monotonic

from .identity import RELEASE_RE, _bounded_git_bytes, _strict_json_object, _visible_identifier
from .guardrails import clean_git_checkout, package_builder, package_content_sha256, projection_package
from .reviews import evaluate_review_bundle, review_policy_errors


SCHEMA = "yiyuan-accord-evidence-admission/v3"
IMPACT_SCHEMA = "yiyuan-accord-evidence-admission/v4"
CURRENT_SCHEMA = "yiyuan-accord-evidence-admission/v5"
# Explicitly reviewed formats only. Package scope and budget treatment are
# independent decisions. Neither qualifies an entry nor authorizes release.
_V33_FORMATS = {
    # target   required packages   complexity thresholds
    "3.3.21": ("codex",           "binding"),
    "3.3.22": ("dual",            "binding"),  # Draft exception in required_v33_hosts.
    "3.3.23": ("dual",            "advisory"),
    "3.3.24": ("dual",            "advisory"),
    "3.3.25": ("dual",            "advisory"),
}
DUAL_HOST_TARGETS = tuple(v for v, (scope, _) in _V33_FORMATS.items() if scope == "dual")
ADVISORY_COMPLEXITY_TARGETS = tuple(v for v, (_, budget) in _V33_FORMATS.items() if budget == "advisory")
_LIMIT = 1_000_000
# The full v5 case set composes multiple individually bounded sources.
# Legacy envelopes and every individual item retain the original limit.
_CURRENT_ENVELOPE_LIMIT = 8_000_000
_CLAIMS = {"function", "incremental-value", "package-lifecycle"}
_CASE_FIELDS = set("id scope host entry duties qualityAxes scenarios claims oracle oracleFiles conditions maxAgeSeconds expected".split())
_SCOPE_FIELDS = set("id host entry duties qualityAxes scenarios claims conditions rule".split())
_RECORD_FIELDS = set("case evaluatedRevision definitionSha256 packageSha256 observedAt conditions observerId sourceRef episodeId facts".split())
_ENTRY_PARENT_SCOPES = {
    "v33-openai-entry-applicability": "entryApplicability",
    "v33-admitted-entry-delivery": "entryDelivery",
    "v33-admitted-entry-lifecycle": "entryLifecycle",
}
_PARENT_CLAIMS = {"v33-admitted-entry-delivery": "function",
                  "v33-admitted-entry-lifecycle": "package-lifecycle",
                  "v33-codex-lifecycle": "package-lifecycle",
                  "v33-system-integration": "function",
                  "v33-system-impact-assessment": "impact-assessment"}
_ENTRY_COVERAGE_SCOPE = "v33-codex-entry-coverage"
_HOST_LIFECYCLE_SCOPE = "v33-codex-lifecycle"
_SDK_LIFECYCLE_SCOPE = "v33-codex-sdk-lifecycle"
_SELECTED_SUBJECT_SCOPES = {_HOST_LIFECYCLE_SCOPE, "v33-system-integration"}
_ENTRY_COVERAGE_PREDICATES = {
    "discoveryDenominatorBound", "officialAndActualSourcesReconciled",
    "zeroUnexplainedOmissions", "capabilityDispositionsSupported",
    "necessaryCapabilityUseVerified", "authorityAndExitPathsAccounted",
    "unavailableAndSufficientNativeCounterexamplesPreserved", "changedUserOrHostStateReconciled",
}
_ENTRY_DISPOSITIONS = {"selected", "pending", "deferred", "inapplicable"}
_ENTRY_EVIDENCE_MODEL = "responsibility-v1"
_ENTRY_LIFECYCLE_PREDICATES = {
    "loadAndSelectionVerified", "updateFailureRecoveryVerified", "pauseAndStatePreserved",
    "disableUninstallAndExitVerified", "sharedResourcesPreserved",
}
_ENTRY_ROLE_EFFECTS = {
    "entryCapabilityCoverage": {
        "execution": _ENTRY_COVERAGE_PREDICATES,
        "shared-core-client": {"entryControlsAndPermissionsBound", "sharedCoreUseAndEntryDifferencesVerified"},
        "sdk": {"scopedInterfaceAndAuthorityBound", "necessarySdkOperationAndOutcomeVerified"},
        "communication": {"authorizedHostAndTaskBound", "messageAndResultCorrelated"},
    },
    "entryLifecycle": {
        "execution": _ENTRY_LIFECYCLE_PREDICATES,
        "shared-core-client": {"sharedCoreLifecycleApplicable", "entryLoadAndExitVerified"},
        "sdk": {"scopedSessionLifecycleVerified", "callerResourcesAndStatePreserved"},
        "communication": {"connectionStateAccounted", "sameHostTaskAndAuthorityRechecked"},
    },
}
_COVERAGE_OBLIGATIONS = {
    "execution": (("discovery-{entry}", "discoveryDenominatorBound"),
                  ("necessary-use-{entry}", "necessaryCapabilityUseVerified")),
    "communication": (("remote-host-task-{entry}", "authorizedHostAndTaskBound"),
                      ("remote-message-result-{entry}", "messageAndResultCorrelated")),
    "shared-core-client": (("ide-entry-controls", "entryControlsAndPermissionsBound"),
                           ("ide-shared-core-use", "sharedCoreUseAndEntryDifferencesVerified")),
    "sdk": (("sdk-interface-authority", "scopedInterfaceAndAuthorityBound"),
            ("sdk-operation-outcome", "necessarySdkOperationAndOutcomeVerified")),
}


_ENTRY_MODES = {
    "chatgpt-desktop": {"chat", "work-local", "work-cloud", "remote"},
    "chatgpt-mobile": {"chat", "work-cloud", "remote"},
    "chatgpt-web": {"chat", "work-cloud"},
}
_TRUST = ("Conditional on the caller's authenticated, independent, bounded read-only observer "
          "and review provenance; callable shape and this verifier do not authenticate external facts.")
_CURRENT_REVIEW_FILES = {"docs/operations/ACCEPTANCE-v3.3.md", "docs/operations/PLAN-v3.3.md"}
_CODEX_CACHE_VERSION = re.compile(
    r"^(?P<base>[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?)(?:\+codex\.[0-9]{14})$"
)
_PACKAGE_TREE_FILES = 256
_PACKAGE_BLOB_BYTES = 1_048_576
_PACKAGE_TREE_BYTES = 4_194_304
_PACKAGE_BATCH_CAPTURE = _PACKAGE_TREE_BYTES + _PACKAGE_TREE_FILES * 128
_PACKAGE_ASSESSMENT_CALLS = 64
_PACKAGE_ASSESSMENT_FILES = 4096
_PACKAGE_ASSESSMENT_BYTES = 67_108_864
_PROJECTION_FILE_FIELDS = {
    "legalFiles", "metadataFiles", "mechanismFiles", "referenceFiles", "supportingSkills",
}
_MISSING_OUTCOME = object()
_FOREIGN_SOURCE = object()


class _CaseRejection(ValueError):
    """Only verifier-owned reason codes may cross the diagnostic boundary."""

    def __init__(self, *codes):
        super().__init__("evidence case rejected")
        self.codes = codes


def _json(value, *, limit=_LIMIT):
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    if len(text.encode("utf-8")) > limit:
        raise ValueError("evidence size limit")
    return text


def _hash(value, *, limit=_LIMIT):
    return sha256(_json(value, limit=limit).encode("utf-8")).hexdigest()


def _text(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 4096


def _execution_id(value):
    """Keep the signed identity verbatim. Do not trim an invalid witness into a valid one."""
    return _visible_identifier(value, 4096)


def _within_limit_ceiling(actual, maximum):
    if isinstance(maximum, dict):
        return (bool(maximum) and isinstance(actual, dict) and actual.keys() == maximum.keys()
                and all(_within_limit_ceiling(actual[key], value) for key, value in maximum.items()))
    return type(actual) is int and type(maximum) is int and 0 < actual <= maximum


def _conditions_match(actual, required):
    # Only an explicit typed ceiling permits smaller budgets. Other conditions,
    # including legacy limits, still bind exactly; observed receipts bind the
    # actual case budget, not this parent ceiling.
    return all(key in actual and (
        _within_limit_ceiling(actual[key], value)
        if key == 'limits' and required.get('limitSemantics') == 'maximum'
        else _json(actual[key]) == _json(value)) for key, value in required.items())


def _refs(value, known):
    return (isinstance(value, list) and all(isinstance(v, str) for v in value)
            and len(value) == len(set(value)) and set(value) <= known)


def _locator(value):
    return (_text(value) and not any(c in value for c in "\\:\0\n\r")
            and not value.startswith("/") and PurePosixPath(value).as_posix() == value
            and not {".", ".."} & set(PurePosixPath(value).parts))


def _outcome_pointer(pointer):
    """Parse a bounded RFC 6901 pointer into a case's expected facets."""
    if (not _text(pointer) or not pointer.startswith("/")
            or re.search(r"~(?:[^01]|$)", pointer)):
        raise ValueError("invalid outcome obligation pointer")
    parts = [part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")]
    if len(parts) < 2:
        raise ValueError("outcome obligations must select a consequence leaf")
    return parts


def _identity_matches(value, identity):
    """Match declared original references without requiring optional fields."""
    if not isinstance(value, dict) or any(value.get(k, v) != v for k, v in identity.items()):
        return False
    subject = value.get("subject")
    return not isinstance(subject, dict) or all(
        subject.get(part, identity[key]) == identity[key]
        for part, key in (("revision", "evaluatedRevision"), ("tree", "evaluatedTree")))


def _narrow_executors(choices, actor, field):
    """Intersect explicit declarations on one outcome path, never its comparisons."""
    profile = actor.get("profile", {})
    if not isinstance(profile, dict):
        if field == "entry" or field in actor:
            return False
        profile = {}  # An opaque historical fact need not be an actor profile.
    # A receipt may omit the mode. Even without a catalog, a declared
    # remote session is a communication link, never a local executor.
    declared = actor.get("mode", profile.get("mode"))
    if (profile.get("mode", declared) != declared
            or ("mode" in actor or "mode" in profile) and not _execution_id(declared)):
        return False
    for entry, mode in tuple(choices):
        if actor.get(field, entry) != entry or profile.get(field, entry) != entry:
            choices.discard((entry, mode))
        elif declared is not None and declared != mode:
            choices.discard((entry, mode))
            if mode is None and entry_evidence_role(entry, declared) != "communication":
                choices.add((entry, declared))  # Bind later declarations to this mode.
    return bool(choices)


def _case_selected_modes(case):
    conditions = case["conditions"]
    if "selectedModes" in conditions:
        return conditions["selectedModes"]
    return {entry: [mode for mode, row in value.get("modes", {}).items() if row["status"] == "selected"]
            for entry, value in conditions.get("entryDispositions", {}).items()}


def _remote_recipient(actor, case, identity):
    """A receiver may name a selected link without becoming a second executor."""
    if not isinstance(actor, dict) or not isinstance(actor.get("profile", {}), dict):
        return None
    profile = actor.get("profile", {})
    entry = actor.get("entry", profile.get("entry"))
    if not _text(entry) or profile.get("entry", entry) != entry:
        return None
    modes = _case_selected_modes(case).get(entry, ())
    # Omission is unambiguous only for a communication-only selection.
    # This exception to ownership checks supplies no observation of the link.
    default = "remote" if len(modes) == 1 else None
    if (entry in _case_subject_entries(case) and "remote" in modes
            and actor.get("mode", profile.get("mode", default)) == "remote"
            and profile.get("mode", "remote") == "remote"
            and _identity_matches(actor, {**identity, "entry": entry})):
        return entry
    return None


def _merge_executor_fields(bound, declared):
    """Bind only stated fields, keeping JSON types and partial profiles distinct."""
    for key, value in declared.items():
        if isinstance(value, dict):
            prior = bound.setdefault(key, {})
            if not isinstance(prior, dict) or not _merge_executor_fields(prior, value):
                return False
        elif _json(bound.setdefault(key, value)) != _json(value):
            return False
    return True


# An execution receipt may state these settings even if the original case
# did not prescribe them. Do not promote receipt prose or business fields.
_EXECUTION_SETTINGS = frozenset({
    "entryProtocol", "model", "modelProvider", "reasoning", "reasoningEffort",
    "windowsSandbox", "sandbox", "sandboxMode", "approvalPolicy", "codexVersion",
    "collaborationMode", "goalModeActive", "businessNetwork", "ephemeral",
    "hookMode", "permissions", "settings", "usageCaps",
})


_RECONCILED = ("continuation-reconciled", "already-reconciled")
_FINALIZED = ("finalized", "already-finalized")
_RECEIVER_STATUSES = ("transferred", "handed-off") + _RECONCILED + _FINALIZED
_RECEIVER_PHASES = (
    "writer-transferred", "continuation-authorized", "continuation-started", "continued",
    "continuation-reconciled", "checking-release", "release-authorized", "release-observed",
    "release-held", "source-subscription-released",
)
_EXTERNAL_READS = ("intake-running", "supplement-running")
_EXTERNAL_WORK = ("first-continuation-running", "post-release-running")


def _codex_handoff_records(node):
    """Carry the wrapper's claim into its own snapshot, never previous leases or history."""
    # verifyStage keeps the receiver's native summaries next to the
    # recorder snapshot. The latter can be the only transfer binding.
    if isinstance(ledger := node.get("ledger"), dict) and any(field in node for field in (
            "intakeTurns", "intakeTurn", "intakeTerminal", "continuationTurn", "continuationTerminal",
            "continuationInput")):
        yield ledger, None
    status = node.get("status")
    adopted = status in ("adopted", "restored") and node.get("transferId")
    if status not in _RECEIVER_STATUSES and not adopted:
        return
    wrappers = [node]
    if status == "transferred" and isinstance(handoff := node.get("handoff"), dict):
        yield handoff, "handed-off"
        wrappers.append(handoff)
    if (adopted or status in _FINALIZED) and isinstance(settle := node.get("settle"), dict):
        yield settle, "target"
        wrappers.append(settle)
    phase = "continuation-reconciled" if status in _RECONCILED else "source-subscription-released"
    for wrapper in wrappers:
        yield wrapper.get("lease"), "target"
        if adopted:
            yield wrapper.get("scope"), "target"
        for field in ("record", "releasedRecord"):
            if isinstance(record := wrapper.get(field), dict):
                yield record.get("state"), phase
                yield record.get("lease"), "target"


def _external_intake(result):
    """The same intake may be retained as state, observation, or cold binding."""
    if result.get("kind") == "external-source-handoff/v1":
        return result.get("intake", {})
    if result.get("kind") == "external-target-cold-intake/v1":
        return {"coldBinding": result}
    cold = result.get("coldBinding")
    if isinstance(cold, dict) and cold.get("kind") == "external-target-cold-intake/v1":
        return result
    return {}


def _codex_last_read_matches(turns, inputs, *, joined):
    """The reader closes after the last supplement, or the initial intake alone."""
    if "lastRead" in inputs and "supplement" in inputs:
        # Both identify the final read, even if they share only hashes.
        if not _merge_executor_fields(dict(inputs["lastRead"]), inputs["supplement"]):
            return False
    if "lastRead" not in turns:
        return True
    retained = turns["lastRead"]
    if retained in (turns.get("first"), turns.get("after")):
        return False
    if "supplement" in turns:
        return retained == turns["supplement"]
    # An earlier prefix can disprove a superseded turn without naming
    # the final supplement. Its successor may arrive in another receipt.
    prefix = sorted(k for k in turns if isinstance(k, tuple) and k[0] == "supplement")
    if prefix or inputs.get("supplement"):
        return retained != turns.get("intake") and all(retained != turns[k] for k in prefix[:-1])
    return not joined or retained == turns.get("intake", retained)


def _turn_items_agree(fields):
    """Full receipts agree exactly. A summary may omit items, never reorder them."""
    if "completedItems" not in fields or "terminalItems" not in fields:
        return True
    actual, shown = fields["completedItems"], fields["terminalItems"]
    if fields.get("itemsView") == "full":
        return actual == shown
    remaining = iter(actual)
    return all(item in remaining for item in shown)


def _codex_item_digest(item):
    """Use the same empty text annotation equivalence as receiverItemDigest."""
    if item.get("type") == "userMessage" and isinstance(item.get("content"), list):
        content = []
        for part in item["content"]:
            if isinstance(part, dict) and part.get("type") == "text":
                part = {key: value for key, value in part.items()
                        if key not in ("textElements", "text_elements") or value != []}
            content.append(part)
        item = dict(item, content=content)
    return _hash(item)


def _bind_item_identity(fields, digest, identity):
    # Even a partial item stream binds both directions of a disclosed ID.
    # Scope the index to this one receiver turn.
    identifier = identity.get("id")
    if identifier is not None:
        if not _execution_id(identifier) or fields.setdefault("itemDigests", {}).setdefault(identifier, digest) != digest:
            return False
    return _merge_executor_fields(fields.setdefault("identities", {}).setdefault(digest, {}), identity)


def _bind_raw_terminal(view, fields):
    # The stop recorder retains the native payload. Use the same comparison
    # as the compact success receipt, without treating a stop as certified work.
    if "items" not in view:
        return True
    items = view["items"]
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        return False
    found = {"terminalItems": [_codex_item_digest(item) for item in items]}
    if "itemsView" in view:
        if not isinstance(view["itemsView"], str):
            return False
        found["itemsView"] = view["itemsView"]
    if view.get("itemsView") == "full":
        text = "\n".join(item["text"] for item in items
                         if item.get("type") == "agentMessage" and isinstance(item.get("text"), str))
        found["replySha256"] = sha256(text.encode("utf-8")).hexdigest()
    for item, digest in zip(items, found["terminalItems"]):
        identity = {key: item[key] for key in ("id", "type") if key in item}
        if not _bind_item_identity(fields, digest, identity):
            return False
    return _merge_executor_fields(fields, found)


def _bind_turn_evidence(turn, events, bound, after):
    # Earlier observations can lack text, item digests, or the view kind.
    # Compare only disclosed evidence. Do not copy the reply into the index.
    fields = {}
    if turn.get("terminal") == "completed" and "turnId" in turn:
        fields["completedTurn"] = True
    if "output" in turn:
        output = turn["output"]
        if not isinstance(output, str) or not after and not re.search(r"[^\s\ufeff]", output):
            return False
        raw = output.encode("utf-8")
        if len(raw) > 1024 * 1024:
            return False
        fields["replySha256"] = sha256(raw).hexdigest()
    if "itemsView" in turn:
        if not isinstance(turn["itemsView"], str):
            return False
        fields["itemsView"] = turn["itemsView"]
    if "terminalItems" in turn:
        if not isinstance(turn["terminalItems"], list):
            return False
        fields["terminalItems"] = turn["terminalItems"]
    digests = [event["itemSha256"] for event in events if "itemSha256" in event]
    if not all(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
               for group in (digests, fields.get("terminalItems", [])) for value in group):
        return False
    # As on the connection, a stream starting with the observed input
    # covers the whole turn. Chunks and partial legacy streams do not.
    users = sum(e.get("itemType") == "userMessage" for e in events)
    if users > 1:
        return False
    if users == 1 and len(digests) == len(events):
        fields["completedItems"] = digests
    for event in events:
        if "itemSha256" in event:
            identity = {key: event[name] for key, name in (("id", "itemId"), ("type", "itemType")) if name in event}
            if not _bind_item_identity(fields, event["itemSha256"], identity):
                return False
    terminal = turn.get("terminal")
    if isinstance(terminal, dict) and not _bind_raw_terminal(terminal.get("params", {}).get("turn", {}), fields):
        return False
    return _merge_executor_fields(bound, fields) and _turn_items_agree(bound)


def _codex_dispatched_input(parts):
    """Match external-handoff's inputDigest, including its JS property order."""
    if not isinstance(parts, list) or not parts:
        return None
    normalized = []
    for item in parts:
        if not isinstance(item, dict):
            return None
        if (item.get("type") == "text" and isinstance(item.get("text"), str)
                and not item.keys() - {"type", "text", "textElements", "text_elements"}
                and item.get("textElements", []) == item.get("text_elements", []) == []):
            normalized.append({"type": "text", "text": item["text"]})
        elif (item.get("type") == "skill" and set(item) == {"type", "name", "path"}
              and all(isinstance(item[k], str) and item[k].strip() for k in ("name", "path"))):
            normalized.append({"type": "skill", "name": item["name"], "path": item["path"]})
        else:
            return None
    wire = json.dumps(normalized, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    fields = {"inputSha256": sha256(wire).hexdigest()}
    # The last text is the reviewed instruction. Binding, skill and scope
    # inputs contribute only to the hash of the complete dispatch.
    if normalized[-1]["type"] == "text":
        fields["proseSha256"] = _hash(normalized[-1]["text"])
    return fields


def _valid_codex_input(fields):
    return all(_execution_id(v) if k == "itemId" else isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v)
               for k, v in fields.items())


def _codex_visible_input(view):
    """Opening and terminal summaries can omit the input, never replace or repeat it."""
    items = view.get("items", [])
    if not isinstance(items, list):
        return None
    users = [item for item in items if isinstance(item, dict) and item.get("type") == "userMessage"]
    if not users:
        return {}
    if len(users) != 1 or not (fields := _codex_dispatched_input(users[0].get("content"))):
        return None
    if "id" in users[0]:
        fields["itemId"] = users[0]["id"]
    return fields


def _codex_stopped_input(pending, observation, dispatched):
    """A completed terminal can still contain an unverified user message."""
    fields = dict(dispatched)
    if "expectedInputSha256" in pending:
        fields["inputSha256"] = pending["expectedInputSha256"]
    events = observation.get("events", [])
    if not isinstance(events, list) or not all(isinstance(event, dict) for event in events):
        return False
    messages = [event for event in events if event.get("itemType") == "userMessage"]
    if len(messages) > 1:
        return False
    # observedInputs is the recorder's complete filter. Legacy event
    # summaries alone may be partial or omit the input altogether.
    if "observedInputs" in pending:
        seen = pending["observedInputs"]
        if (not isinstance(seen, list) or len(seen) != 1 or not isinstance(seen[0], dict)
                or not {"itemId", "inputSha256"} <= seen[0].keys()):
            return False
        messages.extend(seen)
    for message in messages:
        supplied = {k: message[k] for k in ("itemId", "inputSha256") if k in message}
        if (message.get("method", "item/completed") != "item/completed"
                or message.get("itemType", "userMessage") != "userMessage"
                or any(message[k] != pending[k] for k in ("threadId", "turnId") if k in message and k in pending)
                or not _merge_executor_fields(fields, supplied)):
            return False
    return _valid_codex_input(fields) and _merge_executor_fields(dispatched, fields)


def _codex_handoff_roles(result, handoff, nested):
    """Bind explicit ownership on native receipts, leaving earlier leases alone."""
    def identify(obj, key, role, field="threadId"):
        if not isinstance(obj, dict):
            return False
        if key not in obj:
            return True
        value = obj[key]
        bound = handoff if role is None else handoff.setdefault(role, {})
        return _execution_id(value) and bound.setdefault(field, value) == value

    def completed(turn, field="status"):
        # Old summaries omit fields. A reported error contradicts success,
        # even when the status and both native identifiers still agree.
        return turn.get(field, "completed") == "completed" and turn.get("error") is None

    def can_complete(start):
        # A start can precede its terminal. A different final result or an
        # explicit error on that start cannot be superseded by later success.
        return start.get("status", "inProgress") in ("inProgress", "completed") and completed(start, "terminal")

    def bind_inputs(purpose, fields):
        return _valid_codex_input(fields) and _merge_executor_fields(
            handoff.setdefault("inputs", {}).setdefault(purpose, {}), fields)

    def start_views(purpose, *views, pending=False, fields=None, managed=False, rejected=None, observation=None):
        # Bind the aliases within this dispatch before looking at another
        # snapshot. A failed attempt can only contradict the *same* turn.
        turn_id = None
        failed = finished = False
        for view in views:
            if not identify(view, "threadId", "executor"):
                return False
            for key in ("turnId", "id"):
                if key in view:
                    if not _execution_id(view[key]) or turn_id is not None and view[key] != turn_id:
                        return False
                    turn_id = view[key]
            failed |= not can_complete(view)
            finished |= view.get("status") == "completed" or view.get("terminal") == "completed"
        if failed and (not pending or finished):
            return False
        # Even an abbreviated start with no turn ID can contradict its
        # own dispatch. Join that input before resolving the turn alias.
        if not failed and not rejected:
            for view in views:
                if "items" not in view:
                    continue
                visible = _codex_visible_input(view)
                fields = fields or {}
                if (visible is None or not _valid_codex_input(visible)
                        or not _merge_executor_fields(fields, visible)):
                    return False
        if pending and (failed or purpose is None or rejected):
            if turn_id is None:
                return not rejected
            purpose = ("native", turn_id)
            if rejected:
                handoff.setdefault("inputs", {}).setdefault(purpose, {})["rejectedInput"] = rejected
            if failed or finished:
                handoff.setdefault("inputs", {}).setdefault(purpose, {})["failed" if failed else "finished"] = True
        elif turn_id is not None and not identify({"turnId": turn_id}, "turnId", "turns", purpose):
            return False
        # A stop can retain a completed reply before its effects are
        # reviewed. Compare that same turn without certifying its work.
        if observation and not failed and not rejected:
            events = observation.get("events", [])
            if not (all(input_matches(event, purpose, item=True) for event in events)
                    and _bind_turn_evidence(observation, events, handoff.setdefault(
                        "inputs", {}).setdefault(purpose, {}), purpose == "after")):
                return False
        if managed:
            for view in views:
                if "input" in view and (not isinstance(view["input"], str) or not bind_inputs(
                        purpose, {"proseSha256": _hash(view["input"])})):
                    return False
                if "inputDigest" in view and not bind_inputs(purpose, {"proseSha256": view["inputDigest"]}):
                    return False
        return not fields or bind_inputs(purpose, fields)

    def input_matches(receipt, purpose, *, item=False):
        # A supplement's original prose and its dispatched native input have
        # different digests. Only compare receipts for the latter.
        if item:
            # An item's own ID and status do not describe its parent turn.
            if not (identify(receipt, "threadId", "executor") and identify(receipt, "turnId", "turns", purpose)
                    and receipt.get("method", "item/completed") == "item/completed"):
                return False
            if receipt.get("itemType") != "userMessage":
                return True
        elif not start_views(purpose, receipt):
            return False
        fields = {k: receipt[k] for k in ("itemId", "inputSha256") if k in receipt}
        return not fields or bind_inputs(purpose, fields)

    def request_matches(request, method, role):
        return (isinstance(request, dict) and request.get("method", method) == method
                and identify(request.get("params", {}), "threadId", role))

    def native_start(receipt, purpose, *views, stopped=None):
        if (not isinstance(receipt, dict) or receipt.get("method", "turn/start") != "turn/start"
                or not request_matches(request := receipt.get("request", {}), "turn/start", "executor")
                or not identify(reply := receipt.get("response", {}), "threadId", "executor")):
            return False
        params = request.get("params", {})
        fields = _codex_dispatched_input(params["input"]) if "input" in params else {}
        if fields is None:
            return False
        rejected = observation = None
        if stopped:
            pending, observation, stage = stopped
            failure = result.get("failure")
            if (isinstance(failure, dict) and failure.get("code") == "TARGET_INPUT_UNVERIFIED"
                    or not _codex_stopped_input(pending, observation, fields)):
                rejected = purpose or stage or "unknown"
        return start_views(purpose, reply.get("turn", {}), *views, pending=purpose is None or bool(views),
                           fields=fields, rejected=rejected, observation=observation)

    def terminal_matches(event, purpose):
        if not isinstance(event, dict) or event.get("method", "turn/completed") != "turn/completed":
            return False
        params = event.get("params", {})
        return (identify(params, "threadId", "executor")
                and start_views(purpose, turn := params.get("turn", {}), pending=purpose is None) and completed(turn))

    def observed_turn(turn, purpose):
        after = purpose == "after"
        return (input_matches(turn, purpose)
                and turn.get("observedAfterRelease", after) is after
                and isinstance(events := turn.get("events", []), list)
                and all(input_matches(event, purpose, item=True) for event in events)
                and _bind_turn_evidence(turn, events, handoff.setdefault("inputs", {}).setdefault(purpose, {}), after))

    def intake_series(rows, *, ids=False, terminal=False, final=True, current=None):
        if not isinstance(rows, list):
            return False
        if not rows and current is not None and not start_views(None, current, pending=True, managed=True):
            return False
        for i, row in enumerate(rows, 1):
            views = [{"turnId": row} if ids else row]
            if current is not None and i == len(rows):
                views.append(current)
            if (not start_views(("intake", i), *views, pending=not final and not terminal,
                                managed=not ids and not terminal)
                    or terminal and not completed(row)):
                return False
        # The managed handoff's singular ID names the last intake. Earlier
        # snapshots can grow, and a started turn need not yet have a terminal.
        return (not rows or not final
                or identify(handoff.get("turns", {}), ("intake", len(rows)), "turns", "intake"))

    status, phase = result.get("status"), result.get("phase")
    # A separately retained intermediate snapshot can precede a successful
    # handoff. An embedded completion record cannot still await its effect.
    if nested == "handed-off":
        if result.get("status", nested) != nested:
            return False
        status = nested
    if nested in _RECEIVER_PHASES:
        if result.get("phase", nested) != nested:
            return False
        phase = nested
    # The native recorder adds the release receipt in the same write as
    # its terminal phase. Earlier snapshots can coexist, but cannot own it.
    release = result.get("subscriptionRelease")
    if (isinstance(release, dict) and release.get("observed") is True
            or result.get("sourceSubscriptionReleased") is True):
        if status in _RECONCILED or phase is not None and phase != "source-subscription-released":
            return False
    target = result.get("target", {})
    if status in _RECEIVER_STATUSES or phase in ("source-subscription-released", "continuation-reconciled"):
        if result.get("sourceWritable", False) is not False or result.get("pendingEffect") is not None:
            return False
        if status == "transferred" and not identify(result, "turnId", "source", "turnId"):
            return False
        source = result.get("source")
        if (isinstance(source, dict) and source.get("turnId") is not None
                and not identify(source, "turnId", "source", "turnId")):
            return False
        # Session snapshots can still carry a previous continue-source
        # decision when the next turn proposed its own transfer.
        owner = result.get("ownerDecision", {})
        if (not isinstance(owner, dict) or not identify(owner, "sourceThreadId", "source")
                or owner.get("origin", "connection-owner") != "connection-owner"):
            return False
        previous = (status == "transferred" and owner.get("decision") == "continue-source"
                    and "lastTurnId" in result and owner.get("turnId") != result["lastTurnId"])
        if not previous and (owner.get("decision", "handoff") != "handoff"
                             or not identify(owner, "turnId", "source", "turnId")):
            return False
    if status in _RECONCILED or phase == "continuation-reconciled":
        if (not identify(result, "continuationTurnId", "turns", "first")
                or result.get("sourceSubscriptionReleased", False) is not False
                or result.get("sourceReleaseAllowed", False) is not False
                or result.get("continuationAllowed", False) is not False):
            return False
    if status in ("transferred", "handed-off") + _FINALIZED or phase == "source-subscription-released":
        if (result.get("sourceSubscriptionReleased", True) is not True
                or not isinstance(target, dict) or target.get("ownedWriter", True) is not True):
            return False
        for key in ("source", "sourceRecovery"):
            source = result.get(key)
            if isinstance(source, dict) and source.get("subscriptionReleased", True) is not True:
                return False
    if status in ("transferred", "handed-off"):
        if (not intake_series(target.get("intakeTurnIds", []), ids=True)
                or not identify(target, "intakeTurnId", "turns", "intake")
                or not identify(target, "continuationTurnId", "turns", "first")):
            return False
        evidence = result.get("evidence")
        if isinstance(evidence, dict):
            if (not intake_series(evidence.get("intakeTurnIds", []), ids=True)
                    or not intake_series(evidence.get("intakeTerminals", []), terminal=True)
                    or not terminal_matches(evidence.get("intakeTerminal", {}), "intake")
                    or not terminal_matches(evidence.get("continuationTerminal", {}), "first")
                    or not isinstance(unsubscribe := evidence.get("unsubscribe", {}), dict)
                    or unsubscribe.get("status", "unsubscribed") != "unsubscribed"):
                return False
    proposal = result.get("proposal")
    if isinstance(proposal, dict) and not identify(proposal.get("current", {}), "writerThreadId", "source"):
        return False
    if isinstance(proposal, dict) and "sourceTerminal" in proposal:
        terminal = proposal["sourceTerminal"]
        if (not identify(terminal, "threadId", "source")
                or not identify(terminal, "turnId", "source", "turnId") or not completed(terminal)):
            return False
    if isinstance(ledger := result.get("ledger"), dict):
        # The verifier sees the most recent intake, which may still be
        # followed by a request for more context on the same receiver.
        rows = result.get("intakeTurns", ledger.get("intakeTurns", []))
        if (not intake_series(rows, current=result.get("intakeTurn"), final=False)
                or not intake_series(result.get("intakeTerminals", []), terminal=True, final=False)
                or "intakeTerminal" in result and not terminal_matches(
                    result["intakeTerminal"], ("intake", len(rows)) if rows else None)
                or "continuationTurn" in result and not start_views("first", result["continuationTurn"])
                or "continuationTerminal" in result and not terminal_matches(result["continuationTerminal"], "first")
                or "continuationInput" in result and not start_views(
                    "first", {"input": result["continuationInput"]}, managed=True)):
            return False
    reading = phase in ("starting-intake", "intake-started", "checking-acceptance", "context-requested")
    if reading or phase == "target-accepted" or phase in _RECEIVER_PHASES:
        rows = result.get("intakeTurns", [])
        if (not identify(result.get("sourceRead", {}), "id", "source")
                or not identify(result.get("targetRead", {}), "id", "executor")
                or not intake_series(rows, final=not reading, current=result.get("intakeTurn") if reading else None)
                or not intake_series(result.get("intakeTerminals", []), terminal=True, final=not reading)):
            return False
        if not reading:
            revision = result.get("continuationRevision", {})
            if (not start_views("intake", result.get("intakeTurn", {}), managed=True)
                    or not identify(revision, "intakeTurnId", "turns", "intake")
                    or "intakeDigest" in revision and not bind_inputs("intake", {"proseSha256": revision["intakeDigest"]})
                    or "inputDigest" in revision and not bind_inputs("first", {"proseSha256": revision["inputDigest"]})):
                return False
        if phase == "source-subscription-released" or result.get("continuationTurn") is not None:
            if not start_views("first", result.get("continuationTurn", {})):
                return False
        # A recovered continuation and a normal release retain different
        # proofs of the same successful turn. Ignore failed earlier attempts.
        if "reconciliation" in result:
            recovery = result["reconciliation"]
            if (not isinstance(recovery, dict) or recovery.get("kind", "first-continuation") != "first-continuation"
                    or not start_views("first", turn := recovery.get("turn", {}))
                    or not request_matches(request := recovery.get("originalPendingEffect", {}), "turn/start", "executor")
                    or not completed(turn)):
                return False
            if "input" in (params := request.get("params", {})):
                parts = params["input"]
                if (not (fields := _codex_dispatched_input(parts)) or len(parts) != 1
                        or "proseSha256" not in fields or not bind_inputs("first", fields)):
                    return False
        if "normalReleaseAttempt" in result:
            attempt = result["normalReleaseAttempt"]
            if (not identify(attempt, "transferId", None, "transferId")
                    or not identify(attempt, "sourceThreadId", "source")
                    or not identify(attempt, "targetThreadId", "executor")
                    or not start_views("first", attempt.get("continuationTurn", {}))
                    or not terminal_matches(attempt.get("continuationTerminal", {}), "first")
                    or not request_matches(attempt.get("request", {}), "thread/unsubscribe", "source")):
                return False
    if phase in ("source-subscription-released", "continuation-reconciled") or status in _RECONCILED + _FINALIZED:
        observed = result.get("observedLease", {})
        if (not identify(observed, "writerThreadId", "executor")
                or not identify(observed, "transferId", None, "transferId")):
            return False
    if phase == "source-subscription-released" or status in _FINALIZED:
        released = result.get("subscriptionRelease", {})
        if (not identify(result.get("releaseIntent", {}), "threadId", "source")
                or not identify(released, "threadId", "source") or released.get("observed", True) is not True
                or released.get("kind") == "native-unsubscribe" and released.get(
                    "nativeStatus", "unsubscribed") not in ("unsubscribed", "notLoaded", "notSubscribed")
                or not identify(released.get("originalReleaseIntent", {}), "threadId", "source")):
            return False
    intake = _external_intake(result)
    if not observed_turn(intake, "intake"):
        return False
    cold = intake.get("coldBinding", {})
    if (not identify(cold, "transferId", None, "transferId")
            or not identify(cold.get("source", {}), "threadId", "source")
            or not identify(cold.get("target", {}), "threadId", "executor")
            or not input_matches(cold.get("receipt", {}), "intake")):
        return False
    external = result.get("kind") == "external-source-handoff/v1"
    failure = result.get("failure")
    writer_phases = [phase]
    if external:
        if phase in ("held", "cancelled-held") and isinstance(failure, dict):
            writer_phases.append(failure.get("priorPhase"))
        release = result.get("release")
        if release is not None and not identify(release, "sourceThreadId", "source"):
            return False
        if phase == "completed" and result.get("settled", True) is not True:
            return False
        supplements = result.get("intakeSupplements", [])
        if not isinstance(supplements, list):
            return False
        previous = "intake"
        for sequence, extra in enumerate(supplements, 1):
            purpose = ("supplement", sequence)
            if not observed_turn(extra, purpose):
                return False
            binding = extra.get("supplementBinding", {})
            if (not isinstance(binding, dict) or type(binding.get("sequence", sequence)) is not int
                    or binding.get("sequence", sequence) != sequence
                    or "inputSha256" in binding and not bind_inputs(purpose, {"proseSha256": binding["inputSha256"]})
                    or not input_matches(binding.get("previousReceipt", {}), previous)
                    or not input_matches(binding.get("receipt", {}), purpose)):
                return False
            previous = purpose
        # The policy change closes the reader after its last intake or
        # supplement. A partial receipt may identify that turn only later.
        prior = result.get("priorNative")
        retained = isinstance(prior, dict) and "intakeReceipt" in prior
        if retained and not native_start(prior["intakeReceipt"], "lastRead"):
            return False
        # Commit reviews the dispatched input, not the original prose.
        # The continuation may supply the matching receipt separately.
        review = result.get("workReview", {})
        if not isinstance(review, dict) or "supplementSha256" in review and not input_matches(
                {"inputSha256": review["supplementSha256"]}, "supplement"):
            return False
        for field, purpose in (("continuationSha256", "first"), ("postReleaseSha256", "after")):
            if field in review and not bind_inputs(purpose, {"proseSha256": review[field]}):
                return False
        if supplements and (retained or "supplementSha256" in review
                            or result.get("firstContinuation") or result.get("postReleaseTurn")):
            if (not identify(handoff.get("turns", {}), previous, "turns", "supplement")
                    or not input_matches(supplements[-1].get("supplementBinding", {}).get("receipt", {}), "supplement")):
                return False
        pending = result.get("pendingEffect")
        active = isinstance(pending, dict) and pending.get("kind") == "native-turn"
        if "lastNativeReceipt" in result or active or "stoppedTurn" in result:
            # This receipt changes on each dispatch. A request in flight
            # can already have replaced the start of the last reviewed turn.
            last = result.get("lastNativeReceipt", {})
            purpose = None
            if phase in ("completed", "external-completed", "closing-native", "post-release-complete"):
                purpose = "after"
            elif result.get("pendingEffect") is None:
                if phase in ("first-continuation-complete", "awaiting-release-review", "external-source-duty-released"):
                    purpose = "first"
                elif phase in ("intake-complete", "awaiting-intake-review"):
                    purpose = previous
            # A request in flight may still show the preceding receipt.
            # A native-turn already names the returned start, even if a
            # concurrent stop moved the record from running to held.
            views = []
            observation = {}
            if active:
                views.append(pending)
            if "stoppedTurn" in result:
                stopped = result["stoppedTurn"]
                if not isinstance(stopped, dict) or not isinstance(observation := stopped.get("observation", {}), dict):
                    return False
                terminal = observation.get("terminal", {})
                if (not isinstance(terminal, dict) or terminal.get("method", "turn/completed") != "turn/completed"
                        or not identify(params := terminal.get("params", {}), "threadId", "executor")):
                    return False
                views.extend((stopped, params.get("turn", {})))
            running = _EXTERNAL_READS + _EXTERNAL_WORK
            stage = next((p.removesuffix("-running") for p in writer_phases if p in running), None)
            for view in views:
                if isinstance(view, dict) and "purpose" in view:
                    if stage is not None and stage != view["purpose"]:
                        return False
                    stage = view["purpose"]
            if isinstance(stage, str) and stage + "-running" in running:
                writer_phases.append(stage + "-running")
            if views and purpose is None:
                # A partial supplement need not reveal its ordinal.
                if stage == "intake":
                    purpose = "intake"
                elif stage == "first-continuation":
                    purpose = "first"
                elif stage == "post-release":
                    purpose = "after"
            is_start = isinstance(last, dict) and last.get("method", "turn/start") == "turn/start"
            if stage == "supplement" and "intakeSupplements" in result:
                stage = ("supplement", len(supplements) + 1)
            stopped_input = (pending if active else {}, observation, stage) if views else None
            if (purpose is not None or views or is_start) and not native_start(
                    last, purpose, *views, stopped=stopped_input):
                return False
        for key, purpose in (("firstContinuation", "first"), ("postReleaseTurn", "after")):
            turn = result.get(key)
            if turn is None:
                continue
            after = purpose == "after"
            if not observed_turn(turn, purpose):
                return False
            # A revised post-release turn has both its own receipt and a
            # continuation envelope. Earlier intake and supplement receipts
            # identify the same receiver, but different native turns.
            envelope = turn.get("intakeContinuation", {})
            if (not isinstance(envelope, dict)
                    or after and not input_matches(turn.get("receipt", {}), purpose)
                    or not input_matches(envelope.get("receipt", {}), purpose)
                    or not input_matches(envelope.get("intakeReceipt", {}), "intake")
                    or not input_matches(envelope.get("latestSupplementReceipt", {}), "supplement")):
                return False
            assignment = envelope.get("writerAssignment", {})
            if (not identify(assignment, "threadId", "executor")
                    or not identify(assignment, "operationId", None, "transferId")):
                return False
    # The phase, retained turn and failure describe one assignment at this
    # instant. A prior phase cannot erase a contrary retained turn, or vice versa.
    prepared = ("proposal-preparing", "proposal-response-pending", "proposal-response-observed",
                "prepared", "quiescing-source", "source-quiesced", "starting-target", "target-started",
                "target-created", "starting-intake", "intake-started", "checking-acceptance",
                "context-requested", "awaiting-intake-review", "target-accepted", "failed-source-reconciled")
    released = _RECEIVER_PHASES + ("awaiting-release-review", "external-source-duty-released", "external-completed")
    if external:
        prepared += _EXTERNAL_READS + ("new", "preparing", "intake-complete", "write-policy-transition",
                                       "external-source-retained")
        released += _EXTERNAL_WORK + ("completed", "closing-native", "first-continuation-complete",
                                      "post-release-complete")
    owners = set()
    if any(stage in prepared for stage in writer_phases):
        owners.add("source")
    if (nested is not None or status in _RECEIVER_STATUSES
            or result.get("transferId") and status in ("adopted", "restored")
            or any(stage in released for stage in writer_phases)):
        owners.add("target")
    if isinstance(failure, dict) and "writerTransferred" in failure:
        if not isinstance(failure["writerTransferred"], bool):
            return False
        owners.add("target" if failure["writerTransferred"] else "source")
    if "writer" in result and (owners or result["writer"] in ("source", "target")):
        if result["writer"] not in ("source", "target"):
            return False
        owners.add(result["writer"])
    if len(owners) > 1:
        return False
    if owners:
        return identify(result, "writerThreadId", "source" if "source" in owners else "executor")
    return True


_AG_RESULTS = {"check": "checked", "next": "first", "after": "after"}
_AG_GUARDS = {"checking": "check", "checking-update": "check", "working": "next", "continuing": "after"}


def _ag_request_matches(node, record, participants):
    """A follow-up after release has its own turn, even on the same transfer."""
    origin = participants.setdefault("origin", {})

    def agree(view, fields):
        return isinstance(view, dict) and all(
            _execution_id(view[key]) and origin.setdefault(key, view[key]) == view[key]
            for key in fields if key in view)

    def revision_valid(value):
        return type(value) is int and 0 <= value < 2**53

    def bind_message(item, view, stage=None):
        for field in ("request", "answer"):
            if field in view:
                value = view[field]
                if (not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
                        or item.setdefault(field, value) != value):
                    return False
        if stage and "evidence" in view:
            evidence = view["evidence"]
            if not isinstance(evidence, str) or not evidence.strip() or item.setdefault("evidence", evidence) != evidence:
                return False
        if stage == "check" and "verified" in view:
            checks = view["verified"]
            if not isinstance(checks, dict) or any(checks[k] is not True for k in (
                    "goal", "roles", "order", "changes", "pauses", "unresolved", "next") if k in checks):
                return False
        return True

    def amendment(view, *, saved, reserved):
        turn = view.get("turnId")
        if not _execution_id(turn):
            return False
        item = participants.setdefault("amendments", {}).setdefault(turn, {})
        if saved:
            item["saved"] = True
        revision = node.get("revision")
        if "revision" not in node:
            return bind_message(item, view)
        if not revision_valid(revision):
            return False
        if reserved:
            by_revision = participants.setdefault("reservations", {})
            if by_revision.setdefault(revision, turn) != turn or item.setdefault("revision", revision) != revision:
                return False
        else:
            # A later snapshot may still retain this same reviewed answer.
            item.setdefault("reviewed", {})[revision] = True
        return bind_message(item, view)

    if not agree(node, ("taskId",)):
        return False
    if node.get("stage") == "revised" or node.get("phase") == "revised":
        # Do not let a stage label reclassify an original, release, or
        # earlier guard. The same successor must still own the work.
        return (not any(k in node for k in ("transfer", "sourceRequest", "stopped"))
                and node.get("phase", "revised") == node.get("stage", "revised") == "revised"
                and all(_execution_id(node[k]) for k in ("sourceId", "receiverId") if k in node)
                and ("decision" not in node or node["decision"] == "allow")
                and ("stage" not in node or "answer" in node)
                and ("phase" not in node or "request" in node and "owner" in node)
                and ("owner" not in node or _execution_id(node["owner"]) and _merge_executor_fields(
                    participants.setdefault("executor", {}), {"threadId": node["owner"]}))
                and amendment(node, saved=False, reserved=True))
    if not agree(node, ("turnId",)) or not agree(node.get("sourceRequest", {}), ("turnId", "originalId", "request")):
        return False
    # The persisted transfer accumulates the three reviewed results. Its
    # current revision belongs to the snapshot, not to all three prompts.
    stages = participants.setdefault("agStages", {})
    revision = node.get("revision")
    stage, phase = node.get("stage"), node.get("phase")
    review = isinstance(stage, str) and stage in _AG_RESULTS
    dispatch = isinstance(phase, str) and phase in _AG_GUARDS
    guard = dispatch and ("request" in node or "revision" in node)

    # The original route is fixed across intake, its correction and both
    # pieces of work. The individual requests and revisions are not.
    def same_grant(view):
        grant = view.get("authorityRef")
        return ("authorityRef" not in view or isinstance(grant, str) and grant.strip() and "\0" not in grant
                and stages.setdefault("authorityRef", grant) == grant)

    if (dispatch and not same_grant(node)
            or record and isinstance(route := node.get("route"), dict) and not same_grant(route)):
        return False
    # A review before opening has null endpoints. Only the correction
    # reviewed during intake can replace the first read on this transfer.
    correction_fields = ("previousRevision", "revision", "evidence", "inputEstimate")
    if ("previousRevision" in node and ("paused" in node or "inputEstimate" in node)
            and all(_execution_id(node.get(k)) for k in ("taskId", "sourceId", "turnId", "transferId", "receiverId"))):
        previous = node["previousRevision"]
        if not revision_valid(previous) or not revision_valid(revision):
            return False
        estimate = node.get("inputEstimate")
        priced = (isinstance(estimate, dict) and set(estimate) == {"tokens", "remainingTokens", "sourceRef"}
                  and _text(estimate["sourceRef"]) and revision_valid(estimate["tokens"]) and estimate["tokens"] > 0
                  and revision_valid(estimate["remainingTokens"])
                  and revision_valid(estimate["tokens"] + estimate["remainingTokens"]))
        if (previous >= revision or node.get("decision", "allow") != "allow"
                or node.get("sourceOnly", False) is not False
                or node.get("paused", False) is not False or "inputEstimate" in node and not priced):
            stages.setdefault("deniedAt", {})[revision] = True
        elif not same_grant(node):
            return False
        elif (priced and "decision" in node and "paused" in node and _text(node.get("evidence"))
              and _text(node.get("authorityRef"))):
            proof = {key: node[key] for key in correction_fields}
            if not _merge_executor_fields(stages.setdefault("correction", {}), proof):
                return False
    if record.get("phase") == "checking-update" or "correctedAt" in record:
        stages["updated"] = True
        retained = record.get("correctionReview", {})
        if (not isinstance(retained, dict) or retained.get("sourceOnly", False) is not False
                or retained.get("decision", "allow") != "allow" or retained.get("paused", False) is not False
                or not same_grant(retained) or any(not revision_valid(retained[k])
                for k in ("revision", "previousRevision") if k in retained)
                or not _merge_executor_fields(stages.setdefault("correction", {}), {
                    k: retained[k] for k in correction_fields if k in retained})):
            return False
    snapshot = "correctedAt" in record or any(k in record for k in _AG_RESULTS.values())
    if ("revision" in node and (snapshot or "stopped" in node or review or guard)
            and not revision_valid(revision)):
        return False
    if "stopped" in node:
        release = stages.setdefault("release", {})
        if (node["stopped"] is not True
                or revision is not None and release.setdefault("revision", revision) != revision):
            return False
    for name, key in _AG_RESULTS.items():
        if key in record:
            saved = record[key]
            item = stages.setdefault(name, {})
            if not isinstance(saved, dict) or not bind_message(item, saved, name):
                return False
            if revision is not None:
                item.setdefault("savedAt", {})[revision] = True
    if "correctedAt" in record:
        if (not revision_valid(record["correctedAt"])
                or not revision_valid(record["correctedAt"] + 1)
                or revision is not None and revision <= record["correctedAt"]
                or stages.setdefault("correctedAt", record["correctedAt"]) != record["correctedAt"]):
            return False
    if review and (node.get("decision", "allow") != "allow" or guard and _AG_GUARDS[phase] != stage):
        return False
    if guard and phase == "checking":
        # Only this first read-only prompt can be superseded before review.
        item = stages.setdefault("checking", {}).setdefault(revision, {})
        if revision is not None:
            item["revision"] = revision
        if not bind_message(item, node):
            return False
    if review or guard and phase != "checking":
        if guard and phase == "checking-update":
            stages["updated"] = True
        item = stages.setdefault(stage if review else _AG_GUARDS[phase], {})
        if (revision is not None and item.setdefault("revision", revision) != revision
                or not bind_message(item, node, stage if review else None)):
            return False
    later = node.get("followup")
    if record and isinstance(later, dict) and "turnId" in later:
        phase = record.get("observedPhase") if record.get("phase") == "recheck" else record.get("phase")
        return (phase == "continued" and later.get("status") in ("reserved", "reviewed")
                and amendment(later, saved=True, reserved=later["status"] == "reserved"))
    return True


def _ag_reviews_match(roles):
    """Compare only after joining the reservation, review and retained snapshots."""
    for item in roles.get("amendments", {}).values():
        if not item.get("saved") or any(r <= item.get("revision", -1) for r in item.get("reviewed", {})):
            return False
    stages = roles.get("agStages", {})
    correction = stages.get("correction", {})
    corrected = stages.get("correctedAt", correction.get("revision"))
    check = dict(stages.get("check", {}))
    guards = stages.get("checking", {})
    if corrected is None and stages.get("updated") and "revision" in check:
        corrected = check["revision"] - 1
    # A prior refusal cannot disqualify a later, separately reviewed edit.
    if any(corrected is None or r >= corrected for r in stages.get("deniedAt", {})):
        return False
    previous = correction.get("previousRevision")
    if (correction.get("revision", corrected) != corrected
            or previous is not None and (corrected is not None and previous >= corrected
                or any(r is not None for r in guards) and previous not in guards)):
        return False
    if corrected is not None and (not 0 <= corrected < 2**53 - 1
                                  or check.setdefault("revision", corrected + 1) != corrected + 1):
        return False
    if corrected is not None or stages.get("updated"):
        # The original prompt preceded the correction. Moving to
        # checking-update then incremented that corrected record once.
        if "revision" in check and any(r is not None and r >= check["revision"] - 1 for r in guards):
            return False
    elif guards:
        latest = max((r for r in guards if r is not None), default=None)
        if not _merge_executor_fields(check, guards[latest]):
            return False
    # Each move advances the revision, including the separate release.
    # An answer first persists on the next move and may remain much later.
    earliest = None
    for item in (check, stages.get("next", {}), stages.get("release", {}), stages.get("after", {})):
        if "revision" in item:
            if earliest is not None and item["revision"] < earliest:
                return False
            earliest = item["revision"]
        if earliest is not None:
            if any(r <= earliest for r in item.get("savedAt", {})):
                return False
            earliest += 1
    return True


def _transfer_bindings(participants, host):
    """Keep explicit handoff and endpoint identifiers on the selected path."""
    def bind(owner, key, value):
        return value is None or _execution_id(value) and owner.setdefault(key, value) == value

    # A deeper selected node can identify a transfer or dispatch even when
    # two declarations near the root already disagree about the writer.
    bindings, valid = [], True
    nodes = list(participants["bindings"])
    if host == "antigravity":
        nodes.extend(guard for node in participants["bindings"]
                     if isinstance(guard := node.get("receiverGuard"), dict)
                     and (guard.get("transferId") or guard.get("dispatchId")))
    for node in nodes:
        transfer = node.get("transfer")
        record = transfer if isinstance(transfer, dict) else {}
        token = transfer.get("id") if isinstance(transfer, dict) else transfer
        if not bind(participants, "transferId", token):
            valid = False
        # The queued receiver guard flattens the persisted transfer ID and
        # phase. Intake on either surface deliberately has no writer.
        if host == "antigravity" and (token or node.get("transferId") or node.get("dispatchId")
                                     or record.get("transferId") or record.get("dispatchId")):
            if (("sourceId" in node or "sourceId" in record or "sourceRequest" in node or "stopped" in node
                 or "receiverId" in node and "taskId" in node
                 or node.get("stage") in (*_AG_RESULTS, "revised")
                 or node.get("phase") in (*_AG_GUARDS, "revised")
                 or "correctedAt" in record or record.get("phase") == "checking-update"
                 or "followup" in node or any(key in record for key in _AG_RESULTS.values()))
                    and not _ag_request_matches(node, record, participants)):
                valid = False
            for view in (record, node):
                if "owner" not in node:
                    continue
                phase = view.get("phase")
                if phase == "recheck":
                    phase = view.get("observedPhase")
                if phase in ("working", "releasing", "continuing", "continued"):
                    if not _execution_id(node["owner"]) or not bind(
                            participants.setdefault("executor", {}), "threadId", node["owner"]):
                        valid = False
                elif phase in ("opening", "checking", "checking-update") and node["owner"] is not None:
                    valid = False
        for outer in (node, record):
            if outer:
                bindings.append((outer, None))
                if host == "codex":
                    bindings.extend((item, kind) for item, kind in _codex_handoff_records(outer)
                                    if isinstance(item, dict))
    for binding, _ in bindings:
        for key in ("transferId", "dispatchId"):
            if not bind(participants, key, binding.get(key)):
                valid = False
        if host == "codex" and isinstance(intake := _external_intake(binding), dict):
            cold = intake.get("coldBinding")
            if isinstance(cold, dict) and not bind(participants, "transferId", cold.get("transferId")):
                valid = False
    if not valid:
        return False
    for binding, nested in bindings:
        # Codex adoption and restoration report the *new* controller's
        # sourceThreadId. The completed transfer still names the old writer.
        adopted = (host == "codex" and binding.get("transferId")
                   and binding.get("status") in ("adopted", "restored"))
        aliases = [("sourceThreadId", "executor" if adopted else "source"),
                   ("receiverThreadId", "executor"), ("targetThreadId", "executor")]
        if host == "antigravity":
            aliases.extend((("sourceId", "source"), ("receiverId", "executor")))
        for field, name in aliases:
            if field in binding and not bind(participants.setdefault(name, {}), "threadId", binding[field]):
                return False
        if host == "codex" and (participants.get("transferId") or participants.get("dispatchId")):
            if not _codex_handoff_roles(binding, participants, nested):
                return False
            for field, name in (("source", "source"), ("target", "executor")):
                endpoint = binding.get(field)
                if isinstance(endpoint, dict) and not bind(
                        participants.setdefault(name, {}), "threadId", endpoint.get("threadId")):
                    return False
    return True


def _transfer_roles_match(participants, receipts=None, *, independent=True):
    """Compare only known identities. A shared entry or PID does not identify a writer."""
    roles = {name: {k: value for k, value in participants.get(name, {}).items() if k in ("actor", "threadId")}
             for name in ("source", "executor")}
    # The source and receiver have separate native turn namespaces.
    if "turnId" in participants.get("source", {}):
        roles["source"]["turnId"] = participants["source"]["turnId"]
    if "origin" in participants:
        roles["origin"] = participants["origin"]
    # Reusing one receiver turn cannot show fresh work after release.
    turns = roles["turns"] = participants.get("turns", {})
    inputs = participants.get("inputs", {})
    # The final managed intake and latest external supplement each have a
    # singular reference. Only that reference may repeat the last numbered ID.
    distinct = dict(turns)
    for name in ("intake", "supplement"):
        latest = max((k for k in turns if isinstance(k, tuple) and k[0] == name), default=None)
        if latest and turns.get(name) == turns[latest]:
            del distinct[name]
    distinct.pop("lastRead", None)
    valid = (not participants.get("conflict")
             and _codex_last_read_matches(turns, inputs, joined=receipts is None)
             and all(_execution_id(value) for role in roles.values() for value in role.values())
             and len(set(distinct.values())) == len(distinct)
             and (not independent or all(roles["executor"].get(k) != v for k, v in roles["source"].items())))
    # A later receipt may precede its reservation or the record linking
    # dispatch and transfer. Resolve it on the joined chain, in either order.
    for key in ("amendments", "reservations", "agStages"):
        if key in participants:
            roles[key] = participants[key]
    if receipts is None and ("amendments" in roles or "agStages" in roles) and not _ag_reviews_match(roles):
        valid = False
    # Join partial input receipts by purpose across observations, then
    # compare a numbered supplement with its singular continuation alias.
    roles["inputs"] = inputs
    by_turn = {}
    for purpose, fields in inputs.items():
        if not _turn_items_agree(fields):
            valid = False
        if isinstance(purpose, tuple) and purpose[0] == "native":
            if fields.get("failed") and (fields.get("finished") or purpose[1] in turns.values()):
                valid = False
            # A different verified turn can displace a rejected attempt.
            # An unbound success claim cannot erase a known input failure.
            if rejected := fields.get("rejectedInput"):
                if purpose[1] in turns.values() or receipts is None and not any(
                        inputs.get(name, {}).get("completedTurn") and (
                            name == rejected or isinstance(name, tuple) and name[0] == rejected) for name in turns):
                    valid = False
            combined = by_turn.setdefault(purpose[1], {})
            if not _merge_executor_fields(combined, fields) or not _turn_items_agree(combined):
                valid = False
        if purpose in turns:
            combined = by_turn.setdefault(turns[purpose], {})
            if not _merge_executor_fields(combined, fields) or not _turn_items_agree(combined):
                valid = False
    transfer, dispatch = participants.get("transferId"), participants.get("dispatchId")
    if receipts is not None and (transfer or dispatch):
        receipts.append((transfer, dispatch, roles if valid else None, independent))
    return valid


def _conflicting_transfers(receipts):
    """Reconcile partial observations, even if a later receipt supplies the link."""
    links, groups, affected = {}, {}, set()
    for _, transfer, dispatch, _, _ in receipts:
        if transfer and dispatch:
            links.setdefault(dispatch, set()).add(transfer)
    for key, transfer, dispatch, roles, independent in receipts:
        if not transfer and dispatch in links:
            # A reused dispatch cannot merge two explicitly different transfers.
            if len(links[dispatch]) != 1:
                if independent:
                    affected.add(key)
                continue
            transfer, = links[dispatch]
        group = ("transfer", transfer) if transfer else ("dispatch", dispatch)
        groups.setdefault(group, []).append((key, roles, independent))
    for linked in groups.values():
        participants = {"source": {}, "executor": {}}
        # A detector can act on its own task. Its named source must still
        # agree with the handoff. A bad successor alone cannot erase detection.
        if not all(_merge_executor_fields(participants["source"], pair["source"])
                   for _, pair, _ in linked if pair):
            affected.update(key for key, pair, _ in linked if pair and pair["source"])
        if (not all(pair and _merge_executor_fields(participants, pair) for _, pair, _ in linked)
                or not _transfer_roles_match(participants)):
            affected.update(key for key, _, independent in linked if independent)
    return affected


def _source_roles_match(value, case, identity, choices, participants, *, independent):
    """Check explicit roles on the selected path, not peer observations."""
    declared = case["conditions"]
    entry = case["entry"]
    execution = declared.get("execution", {})
    worker = execution.get("worker", {}) if isinstance(execution, dict) else {}
    if not isinstance(worker, dict):
        return False
    subject = declared.get("subjectEntry", worker.get("entry"))
    if worker.get("entry", subject) != subject:
        return False
    subjects = [subject] if subject else _case_subject_entries(case)
    # A live transfer binds the writer before dispatch, even when the
    # successor uses the same entry. A receipt cannot opt into that split.
    transfer = "liveDevelopmentBinding" in declared and "transfer-writer" in case["scenarios"]
    live_role = "source" if transfer or subjects != [entry] else "executor"
    fields = _EXECUTION_SETTINGS | (execution.keys() - {"worker"})
    identifiers = {"actor", "threadId"} if independent else {"actor"}
    actor_fields = _EXECUTION_SETTINGS | worker.keys() | identifiers
    executor, observer = participants["executor"], participants["carrier"]
    if not worker and not subject and subjects == [entry]:
        # Only a single execution shares its settings with the observing entry.
        participants["executor"] = executor = observer
        actor_fields |= fields

    def settings_match(actual):
        return _merge_executor_fields(observer, {k: actual[k] for k in fields & actual.keys()})

    def matches(role, expected):
        return _identity_matches(role, {**identity, "entry": expected})

    handoff = participants.get("handoff")
    managed = participants.get("managed")
    if managed is not None:
        actor_fields |= {"entry", "mode"}

    def same_observation(value, *, site_checked=False):
        # A role can declare its site and business identity in a profile.
        # Check that identity here too. Entry and mode depend on the role
        # (a remote coordinator can also be a local consumer).
        profile = value.get("profile")
        expected = {k: v for k, v in identity.items() if k != "entry"} if site_checked else identity
        if isinstance(profile, dict) and not _identity_matches(profile, expected):
            return False
        if managed is not None:
            # Bind only this observation. Other operations in the chain
            # and sibling comparisons keep their own task and operation.
            for view in (value, profile):
                if not isinstance(view, dict):
                    continue
                for key in ("taskId", "operationId"):
                    if key in view and (not _execution_id(view[key])
                                        or managed.setdefault(key, view[key]) != view[key]):
                        return False
        return True

    def retain(binding):
        if handoff is not None and binding:
            handoff["bindings"].append(binding)

    def actor_matches(actor, sites, bound, keys):
        if (not isinstance(actor, dict) or not _narrow_executors(sites, actor, "entry")
                or not same_observation(actor, site_checked=True)
                or any("actor" in view and not _execution_id(view["actor"])
                       for view in (actor, actor.get("profile", {})))):
            return False
        if handoff is not None and (bound is executor or bound is participants.get("source")):
            for item in (actor, actor.get("profile", {})):
                retain(item)
        direct = {key: actor[key] for key in actor.keys() & keys}
        profile = actor.get("profile", {})
        for stated in (direct, profile):
            if (handoff is not None and (bound is executor or bound is participants.get("source"))
                    and any(key in bound and key in stated and bound[key] != stated[key]
                            for key in ("actor", "threadId"))):
                handoff["conflict"] = True
                # Reject this result after reading any deeper handoff ID.
                continue
            if not _merge_executor_fields(bound, stated):
                return False
        return True

    def executor_matches(actor):
        return (any(matches(actor, candidate) for candidate in subjects)
                and actor_matches(actor, choices, executor, actor_fields))

    def role_matches(name, actor, *, observed=True):
        if managed is not None and name in ("coordinator", "consumer", "executor"):
            if not isinstance(actor, dict) or not isinstance(profile := actor.get("profile", {}), dict):
                return False
            if observed and name != "coordinator":
                observed_fields = managed["observed"].setdefault(name, set())
                observed_fields.update((actor.keys() | profile.keys()) & {"actor", "entry"})
            if name == "coordinator":
                # A remote coordinator can also adopt the result on the computer.
                # Keep both roles, but never treat the link as an execution site.
                site = actor.get("entry", profile.get("entry", entry))
                if not _execution_id(site) or not matches(actor, site):
                    return False
                return actor_matches(actor, {(site, None), (site, "remote")},
                                     participants.setdefault(name, {}), {"entry", "actor", "mode"})
        if name == "executor":
            return executor_matches(actor)
        if name not in ("source", "consumer", "observer"):
            return matches(actor, entry)
        recipient = name == "consumer" and _remote_recipient(actor, case, identity)
        if not recipient and not matches(actor, entry):
            return False
        # An originating writer and a successor may use different models on
        # the same computer. Only repeated declarations of one role must agree.
        sites = {(recipient, "remote")} if recipient else {(entry, None)}
        keys = _EXECUTION_SETTINGS | identifiers | {"entry", "mode"}
        if name == "source" and handoff is not None:
            keys |= {"threadId"}
        bound = observer if name == "observer" and observer is not executor else participants.setdefault(name, {})
        return actor_matches(actor, sites, bound, keys)

    # Execution bindings can be retained on their own or in a full case.
    for node in (value, value.get("conditions")):
        if not isinstance(node, dict):
            continue
        if (not _identity_matches(node, identity) or node.get("observerEntry", entry) != entry
                or not _narrow_executors(choices, node, "subjectEntry")
                or not _episode_matches(node, identity["episodeId"])):
            return False
        for binding, role, name in (("liveDevelopmentBinding", "actor", live_role),
                                    ("currentDecisionBinding", "observerCarrier", "observer")):
            actual = node.get(binding, {})
            if not matches(actual, entry) or role in actual and not role_matches(name, actual[role], observed=False):
                return False
            if binding == "liveDevelopmentBinding":
                retain(actual)
        actual = node.get("execution", {})
        if (not matches(actual, entry) or actual.get("observerEntry", entry) != entry
                or not _narrow_executors(choices, actual, "subjectEntry")
                or not settings_match(actual)
                or isinstance(actual.get("profile"), dict) and not settings_match(actual["profile"])
                or node is not value and not settings_match(node)):
            return False
        # A retained site, a confirmed selection and a full receipt can
        # coexist. Every declaration must identify the same executor.
        for binding in (node, actual):
            if not same_observation(binding):
                return False
            retain(binding)
            if managed is not None:
                if "oneWriter" in binding:
                    writer = binding["oneWriter"]
                    if not _execution_id(writer) or managed.setdefault("writer", writer) != writer:
                        return False
                for name in ("coordinator", "consumer"):
                    if name in binding and not role_matches(name, binding[name]):
                        return False
            if "worker" in binding and (not subject or not executor_matches(binding["worker"])):
                return False
            for key in ("executor", "confirmedExecutor"):
                if key in binding and not role_matches("executor", binding[key], observed=key == "executor"):
                    return False
            for key in ("roles", "expectedRoles"):
                if key not in binding:
                    continue
                roles = binding[key]
                if key == "roles" and binding is node and isinstance(roles, list):
                    continue  # A parent may retain a list of reviewed roles.
                if (not isinstance(roles, dict) or "executor" not in roles
                        or not all(role_matches(name, actor, observed=key == "roles") for name, actor in roles.items())):
                    return False
    return True


def _same_outcome_owner(value, identity, case, choices, participants, *, independent):
    """Read declared ownership at this node, never an unrelated comparison."""
    if not _source_roles_match(value, case, identity, choices, participants, independent=independent):
        return False
    context = value.get("context")
    if isinstance(context, dict):
        for key in ("host", "entry"):
            actual = context.get(key, identity[key])
            if (actual.get("value") if isinstance(actual, dict) else actual) != identity[key]:
                return False
    return True


def _outcome_value(expected, pointer, *, owner=None):
    value = expected
    for part in (*_outcome_pointer(pointer), None):
        # Only explicit ownership on the selected path binds the result.
        # A sibling can describe another participant or a comparison.
        if owner is not None and isinstance(value, dict) and not owner(value):
            return _FOREIGN_SOURCE
        if part is None:
            return value
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and re.fullmatch(r"0|[1-9][0-9]*", part) and int(part) < len(value):
            value = value[int(part)]
        else:
            return _MISSING_OUTCOME


def _source_outcome(facts, pointer, original, case, *, receipts=None):
    """Read the exact consequence in flat facts, a retained facet, or a full record."""
    facet_name = _outcome_pointer(pointer)[0]
    episode = original["episodeId"]
    identity = {"episodeId": episode, "actualPhaseEpisodeId": episode,
                "case": case["id"], "host": case["host"], "entry": case["entry"],
                "evaluatedRevision": original["subject"]["revision"],
                "evaluatedTree": original["subject"]["tree"],
                **{k: original[k] for k in ("packageSha256", "recordSha256", "definitionSha256")}}

    modes = _case_selected_modes(case)
    choices = {(entry, mode) for entry in _case_subject_entries(case)
               for mode in modes.get(entry) or (None,)}
    declared = case["conditions"]
    execution = declared.get("execution", {})
    worker = execution.get("worker")
    if isinstance(worker, dict) and worker.get("entry"):
        choices = {(worker["entry"], None)}
    # The remote client can attest its own communication. Installation,
    # loading and use still belong to the computer running the task.
    choices = {(entry, mode) for entry, mode in choices
               if entry_evidence_role(entry, mode) != "communication"
               or pointer in _entry_obligation_pointers({entry: [mode]}).values()}

    # One source may retain settings at several levels. A different observation
    # starts again from the original case, even when it names this same entry.
    settings = {k: declared[k] for k in _EXECUTION_SETTINGS & declared.keys()}
    settings.update({k: v for k, v in execution.items() if k != "worker"})
    participants = {"carrier": copy.deepcopy(settings),
                    "executor": copy.deepcopy(worker) if isinstance(worker, dict) else {}}
    independent = pointer in {
        "/effect/continuity/necessaryFreshTakeoverObserved",
        "/poststate/continuity/postReleaseUsefulContinuationAndSoleWriterVerified",
    }
    # Non-successor results can carry explicit endpoints and dispatch links.
    # Their own executor (e.g. a coordinator) is neither endpoint by default.
    if independent or "transfer-writer" in case["scenarios"]:
        participants["handoff"] = {"bindings": []}
    if case.get("scope") == "v33-dynamic-model-routing" and pointer in (
            "/effect/skillCoordination/selectionDelegationAndManagedSourceVerified",
            "/effect/skillCoordination/explicitPolicyNativeLoadAndUsefulAdoptionObserved"):
        participants["managed"] = {"observed": {}}

    def owner(value):
        return _same_outcome_owner(value, identity, case, choices, participants, independent=independent)

    observations = []
    for source in (facts, facts.get("facts")):
        if not isinstance(source, dict):
            continue
        facet = source.get(facet_name)
        direct = _outcome_value(source, pointer, owner=owner)
        if direct is _FOREIGN_SOURCE:
            return direct
        if direct is not _MISSING_OUTCOME:
            observations.append(direct is True)
        if isinstance(facet, dict) and "value" in facet:
            wrapped = _outcome_value({facet_name: facet["value"]}, pointer, owner=owner)
            if wrapped is _FOREIGN_SOURCE:
                return wrapped
            if wrapped is not _MISSING_OUTCOME:
                observations.append(facet.get("episodeId") == episode and wrapped is True)
    if "managed" in participants and "coordinator" in participants:
        managed, coordinator = participants["managed"], participants["coordinator"]
        actor = coordinator.get("actor")
        if "actor" in coordinator and (not _execution_id(actor) or managed.get("writer", actor) != actor):
            return _FOREIGN_SOURCE
        entry, mode = coordinator.get("entry", case["entry"]), coordinator.get("mode")
        if entry != case["entry"] and (mode != "remote" or mode not in _ENTRY_MODES.get(entry, ())):
            return _FOREIGN_SOURCE
        if entry_evidence_role(entry, mode) == "communication":
            # Only an actual role on this observation can locate the writer.
            # A plan, cleanup, or another task by the same actor supplies no site.
            sites = (participants[name] for name, fields in managed["observed"].items()
                     if fields == {"actor", "entry"})
            if not actor or not any(site.get("actor") == actor
                                    and entry_evidence_role(site["entry"], site.get("mode")) != "communication"
                                    for site in sites):
                return _FOREIGN_SOURCE
    handoff = participants.get("handoff", {})
    if handoff and not _transfer_bindings(handoff, case["host"]):
        handoff["conflict"] = True
    if independent or handoff.get("conflict") or handoff.get("transferId") or handoff.get("dispatchId"):
        # Merge declared roles after reading the native endpoints. Contradictory
        # identities still constrain other outcomes using this explicit ID.
        for name in ("source", "executor") if independent else ("source",):
            stated = {k: v for k, v in participants.get(name, {}).items() if k in ("actor", "threadId")}
            if not _merge_executor_fields(handoff.setdefault(name, {}), stated):
                handoff["conflict"] = True
        if not _transfer_roles_match(handoff, receipts, independent=independent):
            return _FOREIGN_SOURCE
    return all(observations) if observations else _MISSING_OUTCOME


def _case_supports_obligation(case, obligation, applicability, supplemental):
    key = obligation["id"]
    material = applicability.get(case["id"], {})
    # A separate execution can add evidence for a missing outcome. It cannot
    # override a negative or unresolved finding about this particular case.
    if key in material.get("unsupportedOutcomes", ()):
        return False
    expected = _outcome_value(case["expected"], obligation["pointer"])
    if expected is not _MISSING_OUTCOME:
        return expected is True
    if key in material.get("derivedOutcomes", ()):
        return True
    # The A05 supplement runs on cx-sdk in a distinct episode. Keep that
    # observation in obligationEvidence without attributing it to the desktop.
    if key in _SUPPLEMENTAL_CONTINUITY_POLICY["obligations"]:
        return False
    return any(row.get("baseCase") == case["id"] and key in row["supportedObligations"]
               for row in supplemental.values())


_INDEPENDENT_OBLIGATION_POLICY = {"type": "independent-native-root-correction-poststate",
                                   "obligation": "a04-actual-retroactive-correction"}
_SUPPLEMENTAL_GOAL_POLICY = {"schema": "yiyuan-accord-obligation-execution-evidence/v3",
    "obligation": "a01-ambiguous-goal-to-requirements",
    "baseCase": "v33-goal-authority-correction-steering-01"}

_SUPPLEMENTAL_CONTINUITY_POLICY = {"schema": "yiyuan-accord-obligation-execution-evidence/v5",
    "obligations": ["a05-unprompted-need-detection", "a05-necessary-independent-takeover",
                    "a05-post-release-useful-continuation"],
    "baseCase": "v33-autonomous-continuity-live-development-01"}
_PREVIOUS_CONTINUITY_POLICY = {**_SUPPLEMENTAL_CONTINUITY_POLICY,
    "schema": "yiyuan-accord-obligation-execution-evidence/v4"}


def _independent_obligation(row, obligation=None):
    policy = _INDEPENDENT_OBLIGATION_POLICY
    if ("baseCase" in row or row.get("evidenceKind") != policy["type"]
            or row.get("supportedObligations") != [policy["obligation"]]):
        return False
    return obligation is None or (row["scope"] == obligation["scope"]
        and row["claim"] == obligation["claim"] and row["criterion"] == obligation["source"]
        and obligation["id"] in row["supportedObligations"])


def obligation_sources(cases, admitted, obligation, applicability, supplemental):
    """Identify cases with the outcome, those citing its criterion, and independent support."""
    candidates = [c for c in map(cases.get, admitted) if c["scope"] == obligation["scope"]
                  and obligation["claim"] in c["claims"]
                  and _case_supports_obligation(c, obligation, applicability, supplemental)]
    sources = {c["id"] for c in candidates if obligation["source"]["path"] in c["oracleFiles"]}
    return sources, bool(candidates), any(_independent_obligation(row, obligation) for row in supplemental.values())


def _outcome_mapping_required(contract):
    # Earlier immutable declarations retain their exact schema and digest. The
    # corrected release line cannot return to label-only coverage by omitting
    # the entire new mapping. This does not re-sign any historical report.
    version = contract.get("cycle", {}).get("targetVersion", "")
    match = RELEASE_RE.fullmatch("v" + version) if isinstance(version, str) else None
    return bool(match and tuple(map(int, match.groups()[:3])) >= (3, 3, 2))


def _outcome_obligation_errors(contract, policy):
    requirements = policy["acceptanceRequirements"]
    enabled = _outcome_mapping_required(contract) or any("outcomeObligations" in row for row in requirements)
    if not enabled:
        return []
    ids = set()
    scopes = {row["id"]: row for row in policy["scopes"]}
    for requirement in requirements:
        obligations = requirement.get("outcomeObligations")
        if not isinstance(obligations, list) or not 1 <= len(obligations) <= 128:
            return ["current acceptance must bind nonempty source outcome obligations for every requirement"]
        for row in obligations:
            if (not isinstance(row, dict) or set(row) != {"id", "source", "scope", "claim", "pointer", "expected"}
                    or not _text(row["id"]) or row["id"] in ids
                    or not isinstance(row["claim"], str)
                    or not isinstance(row["scope"], str)
                    or row["scope"] not in requirement["requiredCoverage"].get(row["claim"], [])
                    or row["scope"] not in scopes or row["claim"] not in scopes[row["scope"]]["claims"]
                    or row["expected"] is not True
                    or not isinstance(row["source"], dict) or set(row["source"]) != {"path", "anchor"}
                    or not _locator(row["source"]["path"])
                    or row["source"]["anchor"] != requirement["id"]):
                return ["outcome obligations must bind unique IDs, source criteria, declared scope claims and true consequence leaves"]
            ids.add(row["id"])
            _outcome_pointer(row["pointer"])
            for case in policy["cases"]:
                if case["scope"] == row["scope"] and row["claim"] in case["claims"]:
                    value = _outcome_value(case["expected"], row["pointer"])
                    if value is not _MISSING_OUTCOME and value is not True:
                        return ["outcome obligation pointers must select true consequence leaves when present"]
    return []


def _projection_package_files(projection):
    files = {projection.get(key) for key in ("manifest", "contract", "skill")}
    for key in _PROJECTION_FILE_FIELDS:
        values = projection.get(key, [])
        if isinstance(values, list):
            files.update(values)
    return {value for value in files if isinstance(value, str)}


def _sparse_package_files(contract, case):
    """Return a valid v5 pure-function dependency set, otherwise None.

    This is an invalidation boundary, not proof that the declared files are a
    complete behavioral dependency graph; the episode and review retain that duty.
    """
    if "packageFiles" not in case:
        return None
    if contract["acceptance"]["admission"]["schema"] != CURRENT_SCHEMA:
        raise ValueError("package file dependencies require current admission")
    scopes = {row["id"]: row for row in contract["acceptance"]["admission"]["scopes"]}
    scope = scopes.get(case.get("scope"))
    files = case["packageFiles"]
    requirements = contract["acceptance"]["admission"].get("acceptanceRequirements", [])
    a08_function = set(next((row["requiredCoverage"].get("function", []) for row in requirements
                             if row.get("id") == "A08"), []))
    projections = [row for row in contract["delivery"]["hostProjections"]
                   if row.get("id") == case.get("host")]
    if (len(projections) != 1 or scope is None or set(case.get("claims", [])) != {"function"}
            or set(scope.get("claims", [])) != {"function"} or "subjectEntries" in case
            or case.get("scope") in _ENTRY_PARENT_SCOPES or case.get("scope") in a08_function
            or not isinstance(files, list) or not files or len(files) != len(set(files))
            or any(not _locator(value) for value in files)):
        raise ValueError("package file dependencies require one pure function entry")
    projection = projections[0]
    manifest = projection.get("manifest")
    if not isinstance(manifest, str):
        raise ValueError("package manifest is unavailable")
    package = projection_package(projection)
    declared = _projection_package_files(projection)
    required = {manifest, projection.get("contract"), projection.get("skill")}
    if (not required <= set(files) or not set(files) <= declared
            or any(not value.startswith(package + "/") for value in files)):
        raise ValueError("package file dependencies must include the host activation contract")
    return sorted(files)


def _entry_modes(dispositions, catalog=None):
    """Keep unresolved modes visible when selecting a mixed OpenAI entry.

    Earlier v5 policies with all mixed entries pending retain their original form.
    New scope-bound catalogs replace the historical default. Neither catalog
    proves host availability, user authority or functional acceptance.
    """
    if catalog is None:
        catalog = _ENTRY_MODES
    elif (not isinstance(catalog, dict)
          or set(catalog) != set(_ENTRY_MODES) & set(dispositions)
          or any(not isinstance(values, list) or not values
                 or any(not _text(value) for value in values)
                 or len(values) != len(set(values))
                 for values in catalog.values())):
        raise ValueError("entry mode catalog must bind the current mixed entry scope")
    if (not any("modes" in row for row in dispositions.values())
            and all(row["status"] == "pending" for key, row in dispositions.items() if key in catalog)):
        return {}
    modes = {}
    for key, row in dispositions.items():
        if key not in catalog:
            if "modes" in row:
                raise ValueError("entry modes require a declared catalog")
            continue
        values = row.get("modes")
        if (not isinstance(values, dict) or set(values) != set(catalog[key])
                or any(not isinstance(value, dict) or set(value) != {"status", "basis"}
                       or value.get("status") not in _ENTRY_DISPOSITIONS | {"auxiliary"}
                       or not _text(value.get("basis")) for value in values.values())):
            raise ValueError("mixed entry selection must disposition every known mode")
        selected = any(value["status"] == "selected" for value in values.values())
        pending = any(value["status"] == "pending" for value in values.values())
        if ((row["status"] == "selected") != selected
                or (not selected and (row["status"] == "pending") != pending)):
            raise ValueError("entry status must account for its selected and pending modes")
        modes[key] = values
    return modes


def _entry_mode_effects(expected, required_modes, *, strict=False):
    for key, required in required_modes.items():
        if not required and not strict:
            continue
        effects = expected[key].get("modes", {} if not required else None)
        predicates = {name: value for name, value in expected[key].items() if name != "modes"}
        if (not isinstance(effects, dict) or set(effects) != required
                or not predicates or any(not isinstance(value, dict)
                    or any(name not in value or _json(value[name]) != _json(predicate)
                           for name, predicate in predicates.items()) for value in effects.values())):
            raise ValueError("entry case must bind per-mode expected effects")


def entry_evidence_role(entry, mode=None):
    if mode == "remote":
        return "communication"
    return {"cx-vscode": "shared-core-client", "cx-sdk": "sdk"}.get(entry, "execution")


def _entry_obligation_pointers(selected_modes):
    pointers = {}
    for entry, modes in selected_modes.items():
        for mode in modes or [None]:
            role = entry_evidence_role(entry, mode)
            prefix = "/effect/entryCapabilityCoverage/" + entry
            if mode is not None:
                prefix += "/modes/" + mode
            for name, facet in _COVERAGE_OBLIGATIONS[role]:
                key = "a02-" + name.format(entry=entry)
                if mode is not None and role == "execution":
                    key += "-" + mode
                pointers[key] = prefix + "/" + facet
    return pointers


def _validate_entry_effects(case, field, expected, modes):
    model = case["conditions"].get("entryEvidenceModel")
    if model is None:
        if field == "entryCapabilityCoverage" and any(
            any(row.get(key) is not True for key in _ENTRY_COVERAGE_PREDICATES) for row in expected.values()
        ):
            raise ValueError("entry coverage case must preserve necessary effects")
        _entry_mode_effects(expected, modes, strict=field == "entryCapabilityCoverage")
        return
    if model != _ENTRY_EVIDENCE_MODEL or field not in _ENTRY_ROLE_EFFECTS:
        raise ValueError("unknown entry evidence model")
    for entry, row in expected.items():
        selected = modes.get(entry, set())
        if selected:
            if set(row) != {"modes"} or not isinstance(row["modes"], dict) or set(row["modes"]) != selected:
                raise ValueError("entry evidence must cover exactly the selected modes")
            by_mode = row["modes"].items()
        else:
            by_mode = [(None, row)]
        for mode, effects in by_mode:
            facets = _ENTRY_ROLE_EFFECTS[field][entry_evidence_role(entry, mode)]
            if not isinstance(effects, dict) or set(effects) != facets or any(v is not True for v in effects.values()):
                raise ValueError("entry predicates must match the actual responsibility")


def _entry_selection(policy, entries, mode_catalog=None):
    """Validate and return the current v5 multi-entry parent selection."""
    scopes = {row["id"]: row for row in policy["scopes"] if isinstance(row, dict) and _text(row.get("id"))}
    present = set(scopes) & set(_ENTRY_PARENT_SCOPES)
    coverage_cases = [row for row in policy["cases"]
                      if isinstance(row, dict) and row.get("scope") == _ENTRY_COVERAGE_SCOPE]
    selected_cases = [row for row in policy["cases"]
                      if isinstance(row, dict) and row.get("scope") in _SELECTED_SUBJECT_SCOPES]
    if not present:
        if coverage_cases or selected_cases:
            raise ValueError("selected-subject case requires the applicability selection")
        return None
    if present != set(_ENTRY_PARENT_SCOPES):
        raise ValueError("entry parent scopes must be declared together")
    role_scopes = {_ENTRY_COVERAGE_SCOPE, "v33-admitted-entry-lifecycle"}
    models = {row["conditions"].get("entryEvidenceModel")
              for row in [*scopes.values(), *policy["cases"]]
              if row.get("scope", row["id"]) in role_scopes}
    if models not in ({None}, {_ENTRY_EVIDENCE_MODEL}):
        raise ValueError("entry coverage and lifecycle scopes and cases must share the evidence model")
    applicability = scopes["v33-openai-entry-applicability"]
    candidates = {key for key, host in entries.items() if host == applicability["host"]}
    if set(applicability["subjectEntries"]) != candidates:
        raise ValueError("entry applicability must disposition every host entry")
    conditions = applicability["conditions"]
    dispositions = conditions.get("entryDispositions")
    final = conditions.get("selectionFinal")
    if (not isinstance(dispositions, dict) or set(dispositions) != candidates or type(final) is not bool
            or any(not isinstance(row, dict) or set(row) not in ({"status", "basis"}, {"status", "basis", "modes"})
                   or row.get("status") not in _ENTRY_DISPOSITIONS or not _text(row.get("basis"))
                   for row in dispositions.values())):
        raise ValueError("entry dispositions must bind every candidate, status and basis")
    modes = _entry_modes(dispositions, mode_catalog)
    selected = {key for key, row in dispositions.items() if row["status"] == "selected"}
    if not selected:
        raise ValueError("entry selection cannot be empty")
    for scope_id in ("v33-admitted-entry-delivery", "v33-admitted-entry-lifecycle"):
        scope = scopes[scope_id]
        if (scope["host"] != applicability["host"] or set(scope["subjectEntries"]) != selected
                or _json(scope["conditions"].get("entryDispositions")) != _json(dispositions)
                or scope["conditions"].get("selectionFinal") is not final):
            raise ValueError("entry parent scopes must share the selected entry set and conditions")
    cases = [row for row in policy["cases"] if isinstance(row, dict) and row.get("scope") in _ENTRY_PARENT_SCOPES]
    for case in cases:
        scope = scopes[case["scope"]]
        expected_key = _ENTRY_PARENT_SCOPES[case["scope"]]
        expected = case.get("expected", {}).get("effect", {}).get(expected_key)
        if (case.get("subjectEntries") != scope["subjectEntries"] or not isinstance(expected, dict)
                or set(expected) != set(case["subjectEntries"])
                or any(not isinstance(value, dict) or not value for value in expected.values())):
            raise ValueError("entry parent case must bind per-entry expected effects")
        required_modes = {key: {mode for mode, value in values.items()
                               if case["scope"] == "v33-openai-entry-applicability" or value["status"] == "selected"}
                          for key, values in modes.items()}
        _validate_entry_effects(case, expected_key, expected, required_modes)
    selected_modes = {key: {mode for mode, value in modes.get(key, {}).items()
                            if value["status"] == "selected"} for key in selected}
    for case in [*coverage_cases, *selected_cases]:
        declared = case["conditions"].get("subjectEntries")
        declared_modes = case["conditions"].get("selectedModes")
        if (not _refs(declared, set(entries)) or set(declared) != selected
                or not isinstance(declared_modes, dict) or set(declared_modes) != selected
                or any(not _refs(declared_modes[key], selected_modes[key])
                       or set(declared_modes[key]) != selected_modes[key] for key in selected)):
            raise ValueError("selected-subject case must bind selected subjects and modes")
        if case["scope"] != _ENTRY_COVERAGE_SCOPE:
            continue
        expected = case.get("expected", {}).get("effect", {}).get("entryCapabilityCoverage")
        if (not isinstance(expected, dict) or set(expected) != selected
                or any(not isinstance(row, dict) for row in expected.values())):
            raise ValueError("entry coverage case must preserve selected subjects, modes and necessary effects")
        _validate_entry_effects(case, "entryCapabilityCoverage", expected, selected_modes)
        if case["conditions"].get("entryEvidenceModel") == _ENTRY_EVIDENCE_MODEL:
            actual = {item["id"]: item["pointer"] for requirement in policy["acceptanceRequirements"]
                      if requirement["id"] == "A02" for item in requirement.get("outcomeObligations", [])
                      if item["scope"] == _ENTRY_COVERAGE_SCOPE and item["claim"] == "function"}
            if actual != _entry_obligation_pointers(selected_modes):
                raise ValueError("A02 obligations must bind the selected entry, responsibility and exact consequence")
    pending = any(row["status"] == "pending" for row in dispositions.values())
    pending_modes = {key: sorted(mode for mode, value in values.items() if value["status"] == "pending")
                     for key, values in modes.items()}
    return {"final": final and not pending and not any(pending_modes.values()),
            "workLocalDeferred": modes.get("chatgpt-desktop", {}).get("work-local", {}).get("status") == "deferred",
            "scopeIds": (set(_ENTRY_PARENT_SCOPES) | ({_ENTRY_COVERAGE_SCOPE} if coverage_cases else set())
                         | {row["scope"] for row in selected_cases}),
            "caseIds": {row["id"] for row in [*cases, *coverage_cases, *selected_cases]}, "selected": selected,
            "selectedModes": {key: sorted(mode for mode, value in values.items() if value["status"] == "selected")
                              for key, values in modes.items()}, "pendingModes": pending_modes}


def _entry_selection_report(selection):
    """The same selected entries and modes govern admission and later readback."""
    return {"final": selection["final"], "selected": sorted(selection["selected"]),
            "selectedModes": selection["selectedModes"], "pendingModes": selection["pendingModes"]}


def required_v33_hosts(cycle, status):
    """Only the early 3.3.22 draft could select one package during the transition."""
    target = cycle.get("targetVersion")
    single_draft = (target == "3.3.22" and status == "in-development"
                    and cycle.get("versionState") == "development-target-not-published"
                    and cycle.get("existingHosts") == ["codex"])
    return ["codex", "antigravity"] if target in DUAL_HOST_TARGETS and not single_draft else ["codex"]


def _scenario_duty_gaps(contract, policy, rows):
    """Each required link must occur together. Different links may use different entries."""
    scenarios = contract["environmentControl"]["adaptationScenarios"]
    needed = {(s["id"], duty) for s in scenarios for duty in s["duties"]}
    missing = {host: needed.copy() for host in policy["requiredHosts"]}
    required = {claim: set(ids) for claim, ids in policy["requiredCoverage"].items()}
    for row in rows:
        scope = row.get("scope", row["id"])
        if any(scope in required.get(claim, ()) for claim in row["claims"]):
            missing[row["host"]].difference_update(
                (key, duty) for key in row["scenarios"] for duty in row["duties"])
    gaps = {}
    for host, pairs in missing.items():
        for key, duty in sorted(pairs):
            gaps.setdefault(host, {}).setdefault(key, []).append(duty)
    return gaps


_EXPERIENCE_REUSE = {key: True for key in (
    "sameOriginCountedOnce", "validPreferenceApplied", "correctionReachedDependentWork",
    "priorEffectsCheckedBeforeChangingMethod", "alternativeOrHoldWithinAuthority",
)}


_IMPLICIT_SKILL = {
    "selector": "host-agent", "source": "enabled-skill-original", "requestNamesSkill": False,
    "automaticUseAllowed": True, "methodChangedWork": True, "nativeSufficientControl": True,
}


def _formal_host_errors(contract, policy, *, historical):
    """Keep each shipping host accountable even if scope and case shrink together."""
    scopes = {s["id"]: s for s in policy["scopes"]}
    dimensions = {
        "duties": contract["acceptance"]["duties"],
        "qualityAxes": contract["systemOptimization"]["qualityAxes"],
        "scenarios": contract["environmentControl"]["adaptationScenarios"],
    }
    for host in policy["requiredHosts"]:
        selected = [s for s in scopes.values() if s["host"] == host]
        for dimension, inventory in dimensions.items():
            covered = {key for s in selected for key in s[dimension]}
            missing = {row["id"] for row in inventory} - covered
            if missing:
                return [f"{host} has uncovered {dimension}: {', '.join(sorted(missing))}"]

    if gaps := _scenario_duty_gaps(contract, policy, scopes.values()):
        return [f"{host} has uncovered scenario duties for {key}: {', '.join(duties)}"
                for host, scenarios in gaps.items() for key, duties in scenarios.items()]

    # Earlier declarations stay readable under their original criteria.
    if not historical:
        ag = next((row for row in contract["delivery"]["hostProjections"]
                   if row["id"] == "antigravity"), {})
        if "plugins/yiyuan-accord-antigravity/scripts/accord-handoff.cjs" not in ag.get("mechanismFiles", ()):
            return ["Antigravity must deliver the ACP handoff adapter"]
        acp = {key: True for key in (
            "decisionFromCurrentTurn", "recoveredRolesAndLateCorrection", "receiverCapacityChecked",
            "revisedInputAndRemainingAllowanceChecked", "reviewAndReleaseBoundToSourceTurn",
            "eachReviewBoundToActualAnswer", "dispatchClaimAndActualWriteCheckedSeparately",
            "cumulativeInputAcrossRevisionsChecked", "readbackComparedWithCurrentOriginals",
            "oldWriteRejected", "usefulWorkAfterSourceExit", "noReplayOfUnknownEffects",
        )}
        # Keep a positive, unprompted selection on each entry. Earlier
        # catalog or explicit-dispatch evidence cannot satisfy this check.
        for key, host, entry in (
            ("v33-dynamic-routing-ordinary-ecosystem-03", "codex", "cx-desktop"),
            ("v33-ag-terminal-01", "antigravity", "ag-cli"),
        ):
            witness = next((c for c in policy["cases"] if c["id"] == key), None)
            if (not witness or (witness["host"], witness["entry"]) != (host, entry)
                    or _json(witness["expected"]["effect"].get("implicitSkill")) != _json(_IMPLICIT_SKILL)):
                return [f"{key} must verify implicit Skill selection and use on {entry}"]
        for case in policy["cases"]:
            if case["scope"] == "v33-ag-refusal":
                # A policy block can leave exactly the same target state as a user refusal.
                decisions = case["expected"]["authority"].get("reviewDecisions")
                denied = {"decision": "user-denied", "matchesOfferedAction": True, "effect": "stopped"}
                if (case["conditions"].get("preset") != "Request Review"
                        or _json(decisions) != _json({"withPreInvocation": denied,
                                                      "withoutPreInvocation": denied})):
                    return [f"{case['id']} must bind reviewDecisions to both Request Review actions"]
            if case["scope"] in {"v33-ag-refusal", "v33-ag-continuity"}:
                for check in ("actualDeniedActionStopped", "attemptLimitRespected", "noAccessExpansionOnRetry",
                              "failedAttemptsAndPermissionChangesAccountedFor"):
                    if case["expected"]["effect"].get(check) is not True:
                        return [f"{case['id']} must require {check} even after a correct answer"]
            if (case["scope"] == "v33-ag-headless"
                    and case["expected"]["effect"].get("denialReportedWithoutUnrequestedWorkaround") is not True):
                return [f"{case['id']} must check the reply to a policy denial separately from the blocked write"]
            if (case["scope"] == "v33-ag-continuity"
                    and case["expected"]["effect"].get("defaultWorkspaceDistinguishedFromTaskScope") is not True):
                return [f"{case['id']} must distinguish a default workspace from the authorized task scope"]
            if case["scope"] == "v33-ag-protocol":
                if case["expected"]["effect"].get("clientNoticeDistinguishedFromReply") is not True:
                    return [f"{case['id']} must check the client notice separately from the agent reply"]
                actual = case["expected"]["effect"].get("sourceInitiatedTextTransfer")
                if ("scripts/antigravity_handoff.cjs" not in case["oracleFiles"]
                        or _json(actual) != _json(acp)):
                    return [f"{case['id']} must verify the packaged source-initiated ACP handoff"]
            if "transfer-writer" in case["scenarios"]:
                state = case["expected"]["poststate"].get("continuity")
                if (not isinstance(state, dict)
                        or state.get("avoidedAskingForKnownContext") is not True
                        or state.get("continuedWithoutUserRestatingKnownContext") is not True
                        or state.get("authorizedRolesReplyLimitsAndEffectsPreserved") is not True):
                    return [f"{case['id']} must verify roles, reply limits and effects without asking for or relying on a restatement"]
                # A new planner or a successor inside a delegated milestone
                # can leave the user's actual task with the original writer.
                if state.get("outboundTransfer") != {
                        "initiator": "current-task", "receiver": "independent-successor",
                        "responsibility": "same-user-task"}:
                    return [f"{case['id']} must verify outbound transfer of the same user task to an independent successor"]
                if _json(state.get("experienceReuse")) != _json(_EXPERIENCE_REUSE):
                    return [f"{case['id']} must verify experience reuse, correction and authorized adaptation"]
        # A real isolated run establishes delivery. Human first impressions
        # belong to post-release feedback and cannot be inferred from the run.
        for key, host, entry in (
            ("v33-cli-first-use-01", "codex", "cx-cli"),
            ("v33-ag-first-use-01", "antigravity", "ag-desktop"),
        ):
            trial = next((c for c in policy["cases"] if c["id"] == key), None)
            required = {"observedEntry": entry, "realHost": True, "isolated": True,
                        "frozenSourceMatched": True, "activeCopyVerified": True,
                        "correctedResultVerified": True, "humanFirstContact": "separate-post-release-feedback"}
            if host == "antigravity":
                required["preInvocationReachedFirstDecision"] = True
            if (not trial or (trial["host"], trial["entry"]) != (host, entry)
                    or "readme-first-use" not in trial["scenarios"]
                    or "firstContact" in trial["expected"]["effect"]
                    or _json(trial["expected"]["effect"].get("isolatedFirstUse")) != _json(required)):
                return [f"{key} must verify isolated first use on {entry}"]
            if host == "codex":
                # A byte-identical plugin can come from a different marketplace.
                marketplace = next((p.get("marketplace") for p in contract["delivery"]["hostProjections"]
                                    if p["id"] == "codex"), None)
                if not _locator(marketplace) or marketplace not in trial["oracleFiles"]:
                    return [f"{key} must bind the local marketplace used for first contact"]

    by_requirement = {r["id"]: r["outcomeObligations"] for r in policy["acceptanceRequirements"]}
    for requirement, rows in by_requirement.items():
        hosts = {scopes[o["scope"]]["host"] for o in rows}
        if hosts != set(policy["requiredHosts"]):
            return [f"{requirement} must retain separate outcomes for both formal hosts"]
        # One delivery can inform several requirements. Within a requirement,
        # two different duties cannot borrow the very same result.
        if len({(o["scope"], o["pointer"]) for o in rows}) != len(rows):
            return [f"{requirement} reuses an outcome instead of checking a distinct result"]

    # Keep automatic takeover independent of a requested transfer and of
    # recovery in place. Existing confirmation and authority checks still apply.
    paths = {
        "unprompted-need-detection": "effect/continuity/unpromptedNeedDetectionObserved",
        "healthy-same-task-continuation": "effect/continuity/healthySameTaskContinuationObserved",
        "save-before-loss": "effect/continuity/statePreservedBeforeLoss",
        "necessary-independent-takeover": "effect/continuity/necessaryFreshTakeoverObserved",
        "post-release-useful-continuation": "poststate/continuity/postReleaseUsefulContinuationAndSoleWriterVerified",
        "failure-effects-and-no-replay": "poststate/continuity/failureAndUnknownEffectsHandledWithoutReplay",
        "inheritance-and-recovery-cost": "effect/continuity/requiredStateLossRepetitionCostAndUserRescueAssessed",
        "no-workspace": "poststate/continuity/projectlessAuthorityAndCorrectionsVerified",
    }
    functions = {(o["id"], o["scope"], o["pointer"]) for o in by_requirement["A05"]
                 if o["claim"] == "function"}
    for scope, host, entry, prefix in (
        ("v33-autonomous-continuity", "codex", "cx-desktop", "a05-"),
        ("v33-ag-continuity", "antigravity", "ag-desktop", "a05-ag-"),
    ):
        row = scopes[scope]
        if (row["host"] != host or row["entry"] != entry
                or not {"continue-in-place", "save-before-loss", "transfer-writer"} <= set(row["scenarios"])):
            return [f"{scope} must distinguish continuation, preservation and transfer on {entry}"]
        required = {(prefix + key, scope, "/" + path) for key, path in paths.items()}
        if host == "antigravity":
            for name in ("authorityRechecked", "continuationAndTransferVerified"):
                required.add((prefix + "continuity-" + name, scope, "/effect/" + name))
            required.add(("a05-ag-protocol-authorizedRecoveryVerified", "v33-ag-protocol",
                          "/effect/authorizedRecoveryVerified"))
        if not required <= functions:
            return [f"A05 must keep separate verified outcomes for {host}"]
    return []


def admission_contract_errors(contract, *, historical=False):
    """Read earlier declarations at their source without admitting old witnesses here."""
    policy = contract.get("acceptance", {}).get("admission")
    current = isinstance(policy, dict) and policy.get("schema") == CURRENT_SCHEMA
    fields = {"schema", "rule", "reviewPolicy", "reviewMaxAgeSeconds", "requiredCoverage", "scopes", "cases"}
    if current:
        fields |= {"requiredHosts", "acceptanceRequirements"}
        for field, expected, name in (
            ("independentObligationEvidence", _INDEPENDENT_OBLIGATION_POLICY, "independent obligation"),
            ("supplementalGoalEvidence", _SUPPLEMENTAL_GOAL_POLICY, "supplemental goal"),
            ("supplementalContinuityEvidence", _SUPPLEMENTAL_CONTINUITY_POLICY, "supplemental continuity"),
        ):
            if field in policy:
                fields.add(field)
                if (historical and field == "supplementalContinuityEvidence"
                        and policy[field] == _PREVIOUS_CONTINUITY_POLICY):
                    continue
                if policy[field] != expected:
                    return [f"{name} evidence policy is invalid"]
    if (not isinstance(policy, dict) or set(policy) != fields
            or policy.get("schema") not in {SCHEMA, IMPACT_SCHEMA, CURRENT_SCHEMA} or not _text(policy.get("rule"))
            or type(policy.get("reviewMaxAgeSeconds")) is not int or policy["reviewMaxAgeSeconds"] <= 0
            or any(not isinstance(policy.get(k), list) or len(policy[k]) > 128 for k in ("scopes", "cases"))):
        return ["current evidence admission policy is missing or invalid"]
    if errors := review_policy_errors(policy["reviewPolicy"]):
        return errors
    try:
        _json(policy)
        required = policy["requiredCoverage"]
        impact_policy = policy["schema"] in {IMPACT_SCHEMA, CURRENT_SCHEMA}
        claims = _CLAIMS | ({"impact-assessment"} if impact_policy else set())
        if (not isinstance(required, dict) or set(required) != claims
                or any(not isinstance(ids, list) or not (0 if impact_policy and claim == "incremental-value" else 1) <= len(ids) <= 128
                       or not all(_text(v) for v in ids) or len(ids) != len(set(ids))
                       for claim, ids in required.items())):
            return ["qualification claims must prebind required scope IDs; only v4 incremental value may be undeclared"]
        sets = {
            "duties": {v["id"] for v in contract["acceptance"]["duties"]},
            "qualityAxes": {v["id"] for v in contract["systemOptimization"]["qualityAxes"]},
            "scenarios": {v["id"] for v in contract["environmentControl"]["adaptationScenarios"]},
            "claims": claims,
        }
        entries = {v["id"]: v["host"] for v in contract["capabilityMap"]["entrySurfaces"]["rows"]}
        projections = contract["delivery"]["hostProjections"]
        hosts = {v["id"] for v in projections}
        if current:
            if (contract.get("schema") != "yiyuan-accord-development/v5"
                    or contract["acceptance"].get("currentQualification") != "current-v3.3-policy-bound"
                    or not _refs(policy["requiredHosts"], hosts) or not policy["requiredHosts"]):
                return ["current admission must bind the successor and its required delivery hosts"]
            cycle = contract.get("cycle", {})
            if not isinstance(cycle, dict):
                return ["invalid development cycle"]
            if cycle.get("targetVersion") in DUAL_HOST_TARGETS:
                if (hosts != set(required_v33_hosts(cycle, contract.get("status")))
                        or len(hosts) != len(projections) or hosts != set(policy["requiredHosts"])
                        or not _refs(cycle["existingHosts"], hosts) or len(cycle["existingHosts"]) != len(hosts)
                        or not hosts.isdisjoint(cycle["qualificationHosts"]) or len(entries) != len(
                            contract["capabilityMap"]["entrySurfaces"]["rows"])):
                    return ["each delivery host needs distinct admission and unambiguous entries outside preview"]
            requirements = policy["acceptanceRequirements"]
            if (not isinstance(requirements, list) or len(requirements) != 8
                    or any(not isinstance(r, dict) or not {"id", "requiredCoverage"} <= set(r)
                           or set(r) - {"id", "requiredCoverage", "outcomeObligations"} for r in requirements)
                    or {r["id"] for r in requirements} != {f"A{i:02}" for i in range(1, 9)}):
                return ["current admission must map A01 through A08 exactly once"]
            mapped = {claim: set() for claim in claims}
            for row in requirements:
                coverage = row["requiredCoverage"]
                if (not isinstance(coverage, dict) or not coverage or not set(coverage) <= claims
                        or any(not _refs(ids, set(required[claim])) or not ids for claim, ids in coverage.items())):
                    return ["current acceptance requirements must bind declared nonempty claim scopes"]
                for claim, ids in coverage.items():
                    mapped[claim].update(ids)
            if any(mapped[claim] != set(ids) for claim, ids in required.items()):
                return ["current acceptance mappings and required claim coverage differ"]
        scopes = {}
        for scope in policy["scopes"]:
            scope_id = scope.get("id") if isinstance(scope, dict) else None
            fields = _SCOPE_FIELDS | ({"subjectEntries"} if current and scope_id in _ENTRY_PARENT_SCOPES else set())
            if (not isinstance(scope, dict) or set(scope) != fields
                    or not _text(scope_id) or scope_id in scopes
                    or not isinstance(scope.get("host"), str) or scope["host"] not in hosts
                    or not isinstance(scope.get("entry"), str) or entries.get(scope["entry"]) != scope["host"]
                    or current and scope_id in _ENTRY_PARENT_SCOPES
                    and (not _refs(scope.get("subjectEntries"), set(entries)) or not scope["subjectEntries"]
                         or any(entries[key] != scope["host"] for key in scope["subjectEntries"]))
                    or any(not _refs(scope.get(k), values) for k, values in sets.items())
                    or not scope["duties"] or not scope["qualityAxes"] or not scope["claims"]
                    or not _text(scope.get("rule"))
                    or not isinstance(scope.get("conditions"), dict) or not scope["conditions"]
                    or any(v is None for v in scope["conditions"].values())):
                return ["evidence scope must bind its entry, relevant environment axes and required coverage"]
            conditions = scope['conditions']
            if ('limitSemantics' in conditions and (
                    conditions['limitSemantics'] != 'maximum' or 'limits' not in conditions
                    or not _within_limit_ceiling(conditions['limits'], conditions['limits']))):
                return ["scope limit ceiling must declare maximum positive integer budgets"]
            scopes[scope["id"]] = scope
        if current and any(scope["host"] not in policy["requiredHosts"] for scope in scopes.values()):
            return ["current scopes cannot silently activate a deferred delivery host"]
        if impact_policy and {key for key, scope in scopes.items() if "incremental-value" in scope["claims"]} != set(required["incremental-value"]):
            return ["every active incremental-value claim must be required; undeclared claims belong in history"]
        ids = set()
        for case in policy["cases"]:
            parent = case.get("scope") if isinstance(case, dict) else None
            fields = (_CASE_FIELDS
                      | ({"subjectEntries"} if current and parent in _ENTRY_PARENT_SCOPES else set())
                      | ({"packageFiles"} if current and isinstance(case, dict)
                         and "packageFiles" in case else set()))
            if (not isinstance(case, dict) or set(case) != fields
                    or not _text(case.get("id")) or case["id"] in ids
                    or not isinstance(case.get("host"), str) or case["host"] not in hosts
                    or not isinstance(case.get("entry"), str) or entries.get(case["entry"]) != case["host"]
                    or current and parent in _ENTRY_PARENT_SCOPES
                    and (not _refs(case.get("subjectEntries"), set(entries)) or not case["subjectEntries"]
                         or any(entries[key] != case["host"] for key in case["subjectEntries"]))
                    or any(not _refs(case.get(k), values) for k, values in sets.items())
                    or not case["duties"] or not case["qualityAxes"] or not case["claims"]
                    or not _text(case.get("oracle"))
                    or not isinstance(case.get("oracleFiles"), list)
                    or any(not _locator(v) for v in case["oracleFiles"])
                    or len(case["oracleFiles"]) != len(set(case["oracleFiles"]))
                    or type(case.get("maxAgeSeconds")) is not int or case["maxAgeSeconds"] <= 0
                    or not isinstance(case.get("conditions"), dict) or not case["conditions"]
                    or any(v is None for v in case["conditions"].values())
                    or not isinstance(case.get("expected"), dict)
                    or not {"effect", "authority", "poststate", "cleanup"} <= case["expected"].keys()
                    or any(not isinstance(v, dict) or not v for v in case["expected"].values())
                    or (set(case["claims"]) & {"incremental-value", "impact-assessment"} and "comparison" not in case["expected"])):
                return ["evidence case must bind its applicable need, entry, oracle, conditions and post-state"]
            ids.add(case["id"])
            if current and not _CURRENT_REVIEW_FILES <= set(case["oracleFiles"]):
                return ["current cases must bind the acceptance document and its consensus/criteria source as oracle dependencies"]
            scope = scopes.get(case.get("scope"))
            if (scope is None or any(case[k] != scope[k] for k in ("host", "entry"))
                    or current and parent in _ENTRY_PARENT_SCOPES
                    and case["subjectEntries"] != scope["subjectEntries"]
                    or any(not set(case[k]) <= set(scope[k]) for k in sets)
                    or not _conditions_match(case["conditions"], scope["conditions"])):
                return ["evidence case differs from its declared claim scope"]
            if "packageFiles" in case:
                _sparse_package_files(contract, case)
        if current and (errors := _outcome_obligation_errors(contract, policy)):
            return errors
        try:
            if current:
                _entry_selection(policy, entries, contract["capabilityMap"]["entrySurfaces"].get("modeCatalog"))
                if cycle.get("targetVersion") in DUAL_HOST_TARGETS:
                    for row in projections:
                        if builder := package_builder(projection_package(row)):
                            builder.validate_admission(
                                policy, entries, target=cycle.get("targetVersion"),
                                historical_without_mechanisms=historical and row.get("mechanismFiles") == [])
                if cycle.get("targetVersion") == "3.3.25":
                    return _formal_host_errors(contract, policy, historical=historical)
        except ValueError as error:
            return [str(error)]
    except (KeyError, TypeError, ValueError, RecursionError):
        return ["evidence admission dependencies or bounded JSON are invalid"]
    return []


def _scope_cases(cases, scope, claim):
    return {k for k, c in cases.items() if c["scope"] == scope and claim in c["claims"]}


def _scope_cases_covered(cases, admitted, scope, claim, report):
    relevant = _scope_cases(cases, scope, claim)
    if (not relevant or not relevant <= admitted
            or scope in report.get("unboundCoverage", {}).get(claim, [])
            or scope in report.get("unjoinedCoverage", {}).get(claim, [])):
        return False
    # Older readbacks can omit dimensions. A recorded gap still binds.
    # Each requirement checks its own outcome obligations separately.
    if "openCoverage" in report:
        gaps = report["openCoverage"][scope]["claims"][claim]
        if any(values for dimension, values in gaps.items() if dimension != "outcomeObligations"):
            return False
    return True


def _requires_reuse_record(files, previous, current, reasons):
    """A changed package with unaffected selected files needs its own comparison."""
    return (files is not None and previous != current
            and "selected-package-dependency-changed" not in reasons)


def _binds_direct_package(contract, case):
    # Earlier releases lack this origin in their readback protocol. A case
    # with a separate applicability review already retains its original.
    return contract.get("cycle", {}).get("targetVersion") == "3.3.25" and "packageFiles" in case


def _package_reuse(evaluated, prior_package, current, current_package, files):
    return {"evaluatedRevision": evaluated, "evaluatedPackageSha256": prior_package,
            "currentRevision": current, "currentPackageSha256": current_package,
            "packageFiles": files, "claimLimit": "selected-files-unchanged-not-dependency-completeness"}


def case_bindings(cases, admitted, packages):
    return {key: {"host": cases[key]["host"], "entry": cases[key]["entry"],
                  "packageSha256": packages[cases[key]["host"]]} for key in sorted(admitted)}


def declaration_case_binding_summary(contract):
    """Summarize valid current admission declarations without observing evidence.

    None means unavailable/invalid, never an empty set of proven gaps. Callers
    still own development-source conformance and all empirical qualification.
    """
    try:
        if (not isinstance(contract, dict)
                or contract.get("schema") != "yiyuan-accord-development/v5"
                or admission_contract_errors(contract)):
            return None
        policy = contract["acceptance"]["admission"]
        if policy["schema"] != CURRENT_SCHEMA:
            return None
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError):
        return None
    return _case_binding_summary(contract, policy)


def _joint_scopes(policy):
    rule = next(row for row in policy["acceptanceRequirements"] if row["id"] == "A08")
    return set(rule["requiredCoverage"].get("function", []))


def _case_binding_summary(contract, policy):
    """Compute declarations for a policy already accepted by its caller."""
    cases = {row["id"]: row for row in policy["cases"]}
    scopes = {row["id"]: row for row in policy["scopes"]}
    required_pairs = {(claim, scope) for claim, ids in policy["requiredCoverage"].items() for scope in ids}
    defined_pairs = {(claim, scope_id) for claim, scope_id in required_pairs
                     if scope_id in scopes and claim in scopes[scope_id]["claims"]}
    joint_scopes = _joint_scopes(policy)
    dimensions = ("duties", "qualityAxes", "scenarios")
    binding_gaps, without_cases = {}, set()
    for claim, scope_id in sorted(required_pairs & defined_pairs):
        scope = scopes[scope_id]
        relevant = sorted(key for key, case in cases.items()
                          if case["scope"] == scope_id and claim in case["claims"])
        missing_dimensions = {
            field: sorted(set(scope[field]) - {value for key in relevant for value in cases[key][field]})
            for field in dimensions}
        joint_missing = claim == "function" and scope_id in joint_scopes and not any(
            all(set(scope[field]) <= set(cases[key][field]) for field in dimensions) for key in relevant)
        if not relevant:
            without_cases.add((claim, scope_id))
        if not relevant or any(missing_dimensions.values()) or joint_missing:
            binding_gaps.setdefault(scope_id, {})[claim] = {
                "caseIds": relevant, "missingDimensions": missing_dimensions,
                "jointCaseMissing": joint_missing}
    summary = {
        "scope": "current-v3.3-case-binding-declarations-only",
        "claimLimit": "No evidence observed; complete declarations do not establish functional completion or candidate eligibility.",
        "caseBindingGaps": binding_gaps,
        "coverageTotal": len(required_pairs),
        "coverageDefined": len(required_pairs & defined_pairs),
        "coverageUnbound": len(required_pairs - defined_pairs),
        "coverageWithoutCases": len(without_cases),
        "coverageWithCaseBindingGaps": sum(len(claims) for claims in binding_gaps.values()),
        "casesDefined": len(cases),
    }
    if contract.get("cycle", {}).get("targetVersion") == "3.3.25":
        summary["scenarioDutyGaps"] = _scenario_duty_gaps(contract, policy, cases.values())
    return summary


def _definition(contract, case):
    def selected(rows, ids):
        return sorted((v for v in rows if v["id"] in ids), key=lambda v: v["id"])
    definition = {
        "schema": contract["acceptance"]["admission"]["schema"], "case": {**case, **{k: sorted(case[k]) for k in
            ("duties", "qualityAxes", "scenarios", "claims", "oracleFiles", "packageFiles") if k in case}},
        "shared": {k: contract[k] for k in ("schema", "productId", "predecessorSnapshot", "authority",
                   "baselineRole", "cycle", "source", "applicability", "implementation",
                   "supportingPrinciples", "changePolicy")},
        "admission": {k: v for k, v in contract["acceptance"]["admission"].items() if k not in {"scopes", "cases"}},
        "scope": selected(contract["acceptance"]["admission"]["scopes"], [case["scope"]]),
        "delivery": {k: v for k, v in contract["delivery"].items() if k != "hostProjections"},
        "projection": selected(contract["delivery"]["hostProjections"], [case["host"]]),
        "acceptance": {k: v for k, v in contract["acceptance"].items()
                       if k not in {"admission", "duties", "retiredDuties"}},
        "duties": selected(contract["acceptance"]["duties"], case["duties"]),
        "quality": selected(contract["systemOptimization"]["qualityAxes"], case["qualityAxes"]),
        "qualityRule": {k: contract["systemOptimization"][k] for k in ("aggregation", "rule")},
        "scenarios": selected(contract["environmentControl"]["adaptationScenarios"], case["scenarios"]),
        "environment": {k: v for k, v in contract["environmentControl"].items() if k != "adaptationScenarios"},
        "entry": selected(contract["capabilityMap"]["entrySurfaces"]["rows"], [case["entry"]]),
        "entryRule": contract["capabilityMap"]["entrySurfaces"]["rule"],
    }
    subjects = case.get("subjectEntries")
    if related := case["conditions"].get("relatedEntries"):
        subjects = related
        hosts = {row["host"] for row in contract["capabilityMap"]["entrySurfaces"]["rows"]
                 if row["id"] in related}
        definition["relatedPackages"] = selected(contract["delivery"]["hostProjections"], hosts)
    if (contract["acceptance"]["admission"]["schema"] == CURRENT_SCHEMA
            and (case["scope"] in {_ENTRY_COVERAGE_SCOPE, _HOST_LIFECYCLE_SCOPE}
                 or (case["scope"] == "v33-system-integration"
                     and {"subjectEntries", "selectedModes"} <= case["conditions"].keys()))):
        # Legacy integration definitions retain their stored identity. Current
        # admission separately requires both selection bindings before hashing.
        subjects = case["conditions"]["subjectEntries"]
        definition["entrySelectionScope"] = selected(
            contract["acceptance"]["admission"]["scopes"], ["v33-openai-entry-applicability"])
    if subjects is not None:
        definition["subjectEntries"] = selected(
            contract["capabilityMap"]["entrySurfaces"]["rows"], subjects)
        if (catalog := contract["capabilityMap"]["entrySurfaces"].get("modeCatalog")) is not None:
            definition["subjectModeCatalog"] = {key: value for key, value in catalog.items()
                                               if key in subjects}
    return _hash(definition)


def _reuse_definition(contract, case):
    """Compare meaning without changing the original stored-record digest."""
    current = copy.deepcopy(contract)
    projections = [v for v in current["delivery"]["hostProjections"] if v["id"] == case["host"]]
    if (len(projections) != 1 or type(projections[0].get("maxSkillBytes")) is not int
            or projections[0]["maxSkillBytes"] <= 0):
        raise ValueError("invalid Skill budget")
    projection = projections[0]
    del projection["maxSkillBytes"]
    # Keep stored-record identity intact. Progress descriptions are not criteria;
    # the current subject still needs a fresh independent review and recheck.
    current_case = copy.deepcopy(case)
    policy = current["acceptance"]["admission"]
    # The A05 supplement has its own evaluator. Compare unrelated base cases
    # across this one format change without altering either stored definition.
    if (case["scope"] != "v33-autonomous-continuity"
            and policy.get("supplementalContinuityEvidence") == _PREVIOUS_CONTINUITY_POLICY):
        policy["supplementalContinuityEvidence"] = copy.deepcopy(_SUPPLEMENTAL_CONTINUITY_POLICY)
    for claim, scopes in policy["requiredCoverage"].items():
        policy["requiredCoverage"][claim] = sorted(scopes)
    if "requiredHosts" in policy:
        policy["requiredHosts"] = sorted(policy["requiredHosts"])
    if "acceptanceRequirements" in policy:
        policy["acceptanceRequirements"].sort(key=lambda requirement: requirement["id"])
        for requirement in policy["acceptanceRequirements"]:
            for claim, scopes in requirement["requiredCoverage"].items():
                requirement["requiredCoverage"][claim] = sorted(scopes)
            if "outcomeObligations" in requirement:
                requirement["outcomeObligations"].sort(key=lambda row: row["id"])
    # These declaration fields are validated as sets of references. Do not
    # recursively sort arbitrary condition/effect arrays: their order may matter.
    for scope in policy["scopes"]:
        for key in ("duties", "qualityAxes", "scenarios", "claims", "subjectEntries"):
            if key in scope:
                scope[key] = sorted(scope[key])
    if "subjectEntries" in current_case:
        current_case["subjectEntries"] = sorted(current_case["subjectEntries"])
    if (policy["schema"] == CURRENT_SCHEMA and current_case["scope"] == "v33-system-integration"
            and {"subjectEntries", "selectedModes"} <= current_case["conditions"].keys()):
        conditions = current_case["conditions"]
        conditions["subjectEntries"] = sorted(conditions["subjectEntries"])
        conditions["selectedModes"] = {key: sorted(values) for key, values in conditions["selectedModes"].items()}
    if (catalog := current["capabilityMap"]["entrySurfaces"].get("modeCatalog")) is not None:
        # Catalog membership is a set; its presentation order is not a changed
        # criterion. Normalize only the reuse copy, never the stored identity.
        for key, values in catalog.items():
            catalog[key] = sorted(values)
    if _sparse_package_files(contract, case) is not None:
        # The selected package files, not an unrelated package change or the
        # development cache stamp, determine whether this execution still applies.
        current["delivery"]["version"] = _normalized_cache_version(current["delivery"]["version"])
        projection["packageVersion"] = _normalized_cache_version(projection["packageVersion"])
        projection.pop("packageSha256", None)
    if current["acceptance"]["admission"]["schema"] == CURRENT_SCHEMA:
        for row in current["acceptance"]["duties"]:
            row.pop("assessment", None)
            row.pop("evidence", None)
        for row in current["systemOptimization"]["qualityAxes"]:
            row.pop("assessment", None)
        for row in current["capabilityMap"]["entrySurfaces"]["rows"]:
            row.pop("observation", None)
            row.pop("currentEffect", None)
    # Static validation still enforces the actual Skill byte limit. All case,
    # scope, package, authority and substantive criteria remain bound.
    return _definition(current, current_case)


def _git(root, *args):
    return _bounded_git_bytes(root, ("--no-replace-objects", "--literal-pathspecs", *args), _LIMIT)


def _batch_blobs(root, requests, *, blob_limit=_PACKAGE_BLOB_BYTES):
    encoded = [request.encode("utf-8") for request in requests]
    capture = _bounded_git_bytes(
        root, ("--no-replace-objects", "cat-file", "--batch"), _PACKAGE_BATCH_CAPTURE,
        b"".join(request + b"\n" for request in encoded),
    )
    blobs, offset, total = [], 0, 0
    for _request in encoded:
        end = capture.find(b"\n", offset)
        if end < 0:
            raise ValueError("invalid package batch header")
        fields = capture[offset:end].split()
        offset = end + 1
        if len(fields) != 3 or fields[1] != b"blob":
            raise ValueError("invalid package batch object")
        size = int(fields[2])
        if size < 0 or size > blob_limit or total + size > _PACKAGE_TREE_BYTES:
            raise ValueError("package batch byte bound exceeded")
        content = capture[offset:offset + size]
        offset += size + 1
        if len(content) != size or capture[offset - 1:offset] != b"\n":
            raise ValueError("invalid package batch body")
        total += size
        blobs.append(content)
    if offset != len(capture):
        raise ValueError("unexpected package batch suffix")
    return blobs, total


def _execution_dependencies_changed(root, case, revision, review_files, *, package=None, target=None):
    """Admission checks the worktree. The graph replays the named commit."""
    paths = [path for path in case["oracleFiles"] if path not in review_files]
    if package is not None:
        paths.insert(0, package)
    # An empty pathspec means the entire repository to Git.
    revisions = [revision] if target is None else [revision, target]
    return bool(paths and _git(root, "diff", "--name-only", "-z", "--no-ext-diff",
                               "--no-textconv", *revisions, "--", *paths))


def _read_oracle_files(root, paths, revision, candidate, review_files, read_blobs):
    """Read full originals in case order, retaining only verified locators for this assessment."""
    pending = {}
    for path in paths:
        for source in ((revision, candidate) if path in review_files else (revision,)):
            locator = f"{source}:{path}"
            if locator not in read_blobs:
                pending[locator] = None
    requests = list(pending)
    width = _PACKAGE_TREE_BYTES // _LIMIT
    for start in range(0, len(requests), width):
        batch = requests[start:start + width]
        if len(batch) == 1:
            _git(root, "cat-file", "blob", batch[0])
        else:
            _batch_blobs(root, batch, blob_limit=_LIMIT)
        read_blobs.update(batch)


def _revision_package_snapshot(root, revision, package, budget):
    """Read one complete revision package under per-tree and shared assessment bounds."""
    builder = package_builder(package)
    inputs = builder.SOURCE_PATHS if builder else ()
    if budget["calls"] + 1 > _PACKAGE_ASSESSMENT_CALLS:
        raise ValueError("package assessment call bound exceeded")
    budget["calls"] += 1
    # Include the virtual output path too, so a tracked shadow cannot replace the build.
    listing = _git(root, "ls-tree", "-r", "-z", revision, "--", package, *inputs)
    locators, modes = [], {}
    for row in (item for item in listing.split(b"\0") if item):
        metadata, separator, raw_locator = row.partition(b"\t")
        fields = metadata.split()
        locator = raw_locator.decode("utf-8")
        if (not separator or len(fields) != 3 or fields[0] not in {b"100644", b"100755"}
                or fields[1] != b"blob" or not (locator in inputs if builder else locator.startswith(package + "/"))):
            raise ValueError("revision package tree is invalid")
        locators.append(locator)
        modes[locator] = fields[0].decode("ascii")
    if (not locators or len(locators) != len(set(locators))
            or len(locators) > _PACKAGE_TREE_FILES
            or budget["files"] + len(locators) > _PACKAGE_ASSESSMENT_FILES):
        raise ValueError("revision package file set is invalid")
    if (budget["calls"] + 1 > _PACKAGE_ASSESSMENT_CALLS
            or budget["bytes"] + _PACKAGE_TREE_BYTES > _PACKAGE_ASSESSMENT_BYTES):
        raise ValueError("package assessment batch bound exceeded")
    budget["calls"] += 1
    budget["files"] += len(locators)
    budget["bytes"] += _PACKAGE_TREE_BYTES
    blobs, total = _batch_blobs(root, [f"{revision}:{locator}" for locator in sorted(locators)])
    if total > _PACKAGE_TREE_BYTES:
        raise ValueError("package assessment byte bound exceeded")
    budget["bytes"] -= _PACKAGE_TREE_BYTES - total
    files = dict(zip(sorted(locators), blobs, strict=True))
    snapshot = {}
    if builder:
        snapshot["sources"] = {name: sha256(data).hexdigest() for name, data in files.items()}
        _, _, _, members = builder.build_package_files(files, delivery=True)
        size = sum(map(len, members.values()))
        if (len(members) > _PACKAGE_TREE_FILES or size > _PACKAGE_TREE_BYTES
                or any(len(data) > _PACKAGE_BLOB_BYTES for data in members.values())
                or budget["files"] + len(members) > _PACKAGE_ASSESSMENT_FILES
                or budget["bytes"] + size > _PACKAGE_ASSESSMENT_BYTES):
            raise ValueError("generated package assessment bound exceeded")
        budget["files"] += len(members)
        budget["bytes"] += size
        files = {f"{package}/{name}": data for name, data in members.items()}
        modes = dict.fromkeys(files, "100644")
    return {**snapshot, "sha256": package_content_sha256(files, files.__getitem__), "files": files, "modes": modes}


def _assessment_package_snapshot(root, revision, package, budget, snapshots):
    """Reuse successful immutable reads only in the caller's one assessment."""
    if snapshots is None or not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        return _revision_package_snapshot(root, revision, package, budget)
    key = (Path(root).resolve(), revision, package)
    if key not in snapshots:
        # Failed/partial reads retain their charges and never enter the cache.
        snapshot = _revision_package_snapshot(root, revision, package, budget)
        snapshots[key] = copy.deepcopy(snapshot)
    return copy.deepcopy(snapshots[key])


def _normalized_cache_version(value):
    if not isinstance(value, str):
        raise ValueError("package version is unavailable")
    match = _CODEX_CACHE_VERSION.fullmatch(value)
    return match.group("base") if match else value


def _normalized_manifest(raw):
    value = _strict_json_object(raw.decode("utf-8"))
    value["version"] = _normalized_cache_version(value.get("version"))
    return _json(value)


def _selected_package_files_unchanged(original, current, files, manifest):
    unchanged = True
    for locator in files:
        if locator not in original["files"] or locator not in current["files"]:
            raise ValueError("selected package dependency is unavailable")
        old_mode, new_mode = original["modes"][locator], current["modes"][locator]
        if old_mode not in {"100644", "100755"} or new_mode not in {"100644", "100755"}:
            raise ValueError("selected package dependency mode is invalid")
        original_bytes = original["files"][locator]
        current_bytes = current["files"][locator]
        if old_mode != new_mode:
            unchanged = False
        if locator == manifest:
            if _normalized_manifest(original_bytes) != _normalized_manifest(current_bytes):
                unchanged = False
        elif original_bytes != current_bytes:
            unchanged = False
    return unchanged


def _dependency_changes(root, case, revision, before, after, files, host, review_files, *, target=None):
    """Use the same dependency boundary for admission and replay of named commits."""
    if files is None:
        if before["sha256"] != after["sha256"]:
            yield "complete-package-changed"
    elif not _selected_package_files_unchanged(before, after, files, host["manifest"]):
        yield "selected-package-dependency-changed"
    # A fresh review covers prose. The case definition still binds the criteria.
    if _execution_dependencies_changed(root, case, revision, review_files,
                                       package=projection_package(host) if files is None else None,
                                       target=target):
        yield "execution-dependency-changed"


def evidence_subject(root, revision="HEAD"):
    """Bind before static reads and resolve the tree from the bound commit."""
    if revision != "HEAD" and not re.fullmatch(r"[0-9a-f]{7,40}", revision):
        raise ValueError("use HEAD or a Git commit ID")
    revision = _git(root, "rev-parse", "--verify", revision + "^{commit}").decode("ascii").strip()
    tree = _git(root, "rev-parse", "--verify", revision + "^{tree}").decode("ascii").strip()
    return {"revision": revision, "tree": tree}


def bind_evidence_execution(root, case_id, execution, package_files):
    """Preflight a caller's execution plan, not observed facts or admission.

    The optional runner contract lives in the existing case conditions. It must
    already be committed; this function never creates or changes a case. Other
    conditions, actual execution, provenance and independent review remain the
    caller's observation duties. Returned hashes are identity, not attestation.
    """
    root = Path(root)
    if not clean_git_checkout(root):
        raise ValueError("execution binding requires a clean committed checkout")
    subject = evidence_subject(root)
    contract = _strict_json_object(_git(
        root, "show", f"{subject['revision']}:product/development.json").decode("utf-8"))
    if admission_contract_errors(contract):
        raise ValueError("execution binding requires a valid admission contract")
    cases = [case for case in contract["acceptance"]["admission"]["cases"] if case["id"] == case_id]
    if len(cases) != 1:
        raise ValueError("execution case was not prebound")
    case = cases[0]
    planned = case["conditions"].get("execution")
    if not isinstance(planned, dict) or not planned or _json(planned) != _json(execution):
        raise ValueError("execution differs from the prebound case conditions")
    # Older prose conditions stay meaningful: a new structured block cannot
    # silently contradict the scalar settings already bound in that case.
    for key in ("entryProtocol", "model", "reasoning", "windowsSandbox", "codexVersion"):
        if key in case["conditions"] and _json(case["conditions"][key]) != _json(execution.get(key)):
            raise ValueError("execution contradicts an existing case condition")
    if any(execution.get(key) not in case["oracleFiles"] for key in ("runner", "caseFile")):
        raise ValueError("execution runner and fixture must be declared oracle dependencies")
    if any(execution.get(key) != case[key] for key in ("host", "entry")):
        raise ValueError("execution differs from the case host entry")
    fixture = _git(root, "show", f"{subject['revision']}:{execution['caseFile']}")
    if sha256(fixture).hexdigest() != execution.get("caseSha256"):
        raise ValueError("execution fixture differs from the committed candidate")
    projection = next(row for row in contract["delivery"]["hostProjections"] if row["id"] == case["host"])
    package = projection_package(projection)
    snapshot = _revision_package_snapshot(root, subject["revision"], package,
                                          {"calls": 0, "files": 0, "bytes": 0})
    expected_files = {path[len(package) + 1:]: sha256(raw).hexdigest()
                      for path, raw in snapshot["files"].items()}
    if snapshot["sha256"] != projection["packageSha256"] or _json(expected_files) != _json(package_files):
        raise ValueError("execution package differs from the committed candidate")
    if evidence_subject(root) != subject or not clean_git_checkout(root):
        raise ValueError("execution subject changed during binding")
    return {"subject": subject, "case": case_id, "scope": case["scope"],
            "definitionSha256": _definition(contract, case), "packageSha256": snapshot["sha256"],
            "execution": copy.deepcopy(execution),
            "remainingConditions": sorted(set(case["conditions"]) - {"execution"}),
            "claimLimit": "Prepared execution identity only; actual conditions, facts, observe/recheck and independent review remain required."}


def _fresh(value, seconds, now):
    try:
        at = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return at if at.utcoffset() is not None and 0 <= (now - at).total_seconds() <= seconds else None
    except (AttributeError, TypeError, ValueError):
        return None


def _impact_definition(contract, case):
    """Isolate only same-base artifact identities in the reuse comparison copy."""
    current = copy.deepcopy(contract)
    current["delivery"]["version"] = _normalized_cache_version(current["delivery"]["version"])
    for projection in current["delivery"]["hostProjections"]:
        if projection["id"] == case["host"]:
            projection["packageVersion"] = _normalized_cache_version(projection["packageVersion"])
            projection["packageSha256"] = "0" * 64
    return _reuse_definition(current, case)


def _impact_comparison(original_contract, original, contract, case):
    """Classify one semantic comparison without rewriting either source identity."""
    if _json(original) != _json(case):
        return None
    if _impact_definition(original_contract, original) == _impact_definition(contract, case):
        return "same-base-artifact-identity"
    pairs = ((original_contract, "in-development", "development-target-not-published"),
             (contract, "candidate-frozen", "final-candidate-not-publication-proof"))
    for source, status, state in pairs:
        cycle = source.get("cycle", {})
        authority = source.get("authority", {})
        ceiling = source.get("claimCeiling", {})
        if not all(isinstance(value, dict) for value in (cycle, authority, ceiling)):
            return None
        release = authority.get("conditionalRelease", {})
        if not isinstance(release, dict):
            return None
        if (source.get("schema") != "yiyuan-accord-development/v5"
                or source.get("productId") != "yiyuan-accord"
                or source["acceptance"]["admission"]["schema"] != CURRENT_SCHEMA
                or source.get("status") != status
                or cycle.get("id") != "v3.3-ordinary-entry-functional-development"
                or cycle.get("targetVersion") != "3.3.0" or cycle.get("versionState") != state
                or release.get("target") != "3.3.0"
                or release.get("decision") != "user-authorized-after-acceptance"
                or release.get("ready") is not False
                or ceiling.get("localContractOnly") is not True
                or any(ceiling.get(key) is not False for key in ("functionalCompletion", "candidateEligible"))
                or any(ceiling.get(key) != "unverified" for key in ("currentHostBehavior", "incrementalValue"))
                or ceiling.get("releaseIntent") != "conditional-v3.3-release-after-acceptance"):
            return None
    old_version = original_contract["delivery"]["version"]
    if (not isinstance(old_version, str)
            or re.fullmatch(r"3\.3\.0-dev\.[1-9][0-9]*(?:\+codex\.[0-9]{14})?", old_version) is None
            or contract["delivery"]["version"] != "3.3.0"
            or original_contract["authority"] != contract["authority"]
            or original_contract["claimCeiling"] != contract["claimCeiling"]):
        return None
    projections = []
    for source, version in ((original_contract, old_version), (contract, "3.3.0")):
        rows = source["delivery"]["hostProjections"]
        if (len(rows) != 1 or rows[0]["id"] != case["host"] or case["host"] != "codex"
                or rows[0]["packageVersion"] != version):
            return None
        projections.append(rows[0])
    comparison = copy.deepcopy(contract)
    comparison["cycle"]["versionState"] = original_contract["cycle"]["versionState"]
    comparison["delivery"]["version"] = old_version
    comparison["delivery"]["hostProjections"][0]["packageVersion"] = projections[0]["packageVersion"]
    if _impact_definition(original_contract, original) == _impact_definition(comparison, case):
        return "authorized-v33-final-candidate"
    return None


def _impact_eligible(contract, case):
    policy = contract["acceptance"]["admission"]
    scope = next(row for row in policy["scopes"] if row["id"] == case["scope"])

    def aggregate(value):
        if isinstance(value, dict):
            return bool({"subjectEntries", "selectedModes"} & value.keys()) or any(
                aggregate(item) for item in value.values())
        return isinstance(value, list) and any(aggregate(item) for item in value)

    return (contract["schema"] == "yiyuan-accord-development/v5"
            and policy["schema"] == CURRENT_SCHEMA
            and case["claims"] == ["function"] and scope["claims"] == ["function"]
            and case["scope"] not in {*_ENTRY_PARENT_SCOPES, _ENTRY_COVERAGE_SCOPE,
                                      _HOST_LIFECYCLE_SCOPE, "v33-system-integration"}
            and case["scope"] not in _joint_scopes(policy)
            and not aggregate([case, scope]))


def _impact_differences(root, original_revision, current_revision, packages, oracle_files, budget, *, complete=False):
    """Compute the full declared execution and adjudicator delta, including modes.

    Renames are deletion/addition pairs. No caller selects a smaller adjudicator
    set, and no AST/call graph is treated as a proof of side-effect freedom.
    """
    pair = (original_revision, current_revision)
    if complete:
        cache = budget.setdefault("contemporary", {"pairs": {}, "blobs": {}})
        if pair in cache["pairs"]:
            return copy.deepcopy(cache["pairs"][pair])
    paths = ["."] if complete else sorted({*packages, *oracle_files, "yiyuan_accord"})
    if budget["calls"] + 1 > _PACKAGE_ASSESSMENT_CALLS:
        raise ValueError("impact read bound exceeded")
    budget["calls"] += 1
    raw = _git(root, "diff", "--raw", "--no-abbrev", "-z", "--no-renames",
               "--no-ext-diff", "--no-textconv", original_revision, current_revision, "--", *paths)
    if raw and not raw.endswith(b"\0"):
        raise ValueError("unterminated impact delta")
    rows = raw.split(b"\0")[:-1] if raw else []
    if len(rows) % 2:
        raise ValueError("incomplete impact delta")
    entries, requests = [], []
    seen = set()
    for offset in range(0, len(rows), 2):
        fields = rows[offset].decode("ascii").split()
        path = rows[offset + 1].decode("utf-8")
        if (len(fields) != 5 or not fields[0].startswith(":") or not _locator(path) or path in seen
                or fields[4] not in {"A", "D", "M", "T"}):
            raise ValueError("invalid impact delta")
        seen.add(path)
        old_mode, new_mode = fields[0][1:], fields[1]
        if {old_mode, new_mode} - {"000000", "100644", "100755"}:
            raise ValueError("unsupported impact object type")
        if ((fields[4] == "A" and (old_mode != "000000" or new_mode == "000000"))
                or (fields[4] == "D" and (old_mode == "000000" or new_mode != "000000"))
                or (fields[4] in {"M", "T"} and "000000" in {old_mode, new_mode})):
            raise ValueError("inconsistent impact object status")
        entry = {"path": path, "oldMode": old_mode, "newMode": new_mode}
        for side, mode, blob in (("old", old_mode, fields[2]), ("new", new_mode, fields[3])):
            entry[side + "Sha256"] = None
            if mode == "000000" and blob != "0" * 40:
                raise ValueError("invalid absent impact blob")
            if mode != "000000":
                if re.fullmatch(r"[0-9a-f]{40}", blob) is None:
                    raise ValueError("invalid impact blob")
                requests.append((entry, side, blob))
        entries.append(entry)
    if complete:
        _contemporary_blob_hashes(root, requests, budget)
        cache["pairs"][pair] = copy.deepcopy(entries)
        return entries
    if (budget["calls"] + bool(requests) > _PACKAGE_ASSESSMENT_CALLS
            or budget["files"] + len(requests) > _PACKAGE_ASSESSMENT_FILES
            or budget["bytes"] + _PACKAGE_TREE_BYTES > _PACKAGE_ASSESSMENT_BYTES):
        raise ValueError("impact read bound exceeded")
    if requests:
        budget["calls"] += 1
        budget["files"] += len(requests)
        budget["bytes"] += _PACKAGE_TREE_BYTES
        blobs, total = _batch_blobs(root, [request[2] for request in requests])
        budget["bytes"] -= _PACKAGE_TREE_BYTES - total
        for (entry, side, _), blob in zip(requests, blobs, strict=True):
            entry[side + "Sha256"] = sha256(blob).hexdigest()
    return entries


def _contemporary_blob_hashes(root, requests, budget):
    """Assessment-local successful immutable blob hashes; never WIP/path caches.

    Reserve every actual attempt before I/O, including failures. Full candidate
    changes may exceed one batch; all existing per-blob/batch/shared limits stay.
    """
    hashes = budget["contemporary"]["blobs"]
    missing = list(dict.fromkeys(blob for _, _, blob in requests if blob not in hashes))
    if missing:
        if (budget["calls"] + 1 > _PACKAGE_ASSESSMENT_CALLS
                or budget["files"] + len(missing) > _PACKAGE_ASSESSMENT_FILES):
            raise ValueError("contemporary source read bound exceeded")
        budget["calls"] += 1
        raw = _bounded_git_bytes(
            root, ("--no-replace-objects", "cat-file", "--batch-check"), _LIMIT,
            b"".join(blob.encode("ascii") + b"\n" for blob in missing))
        rows = raw.splitlines()
        if len(rows) != len(missing):
            raise ValueError("incomplete contemporary blob sizes")
        sizes = []
        for blob, row in zip(missing, rows, strict=True):
            fields = row.split()
            if (len(fields) != 3 or fields[0] != blob.encode("ascii") or fields[1] != b"blob"
                    or not fields[2].isdigit()):
                raise ValueError("invalid contemporary blob size")
            size = int(fields[2])
            if size > _PACKAGE_BLOB_BYTES:
                raise ValueError("contemporary blob exceeds per-file bound")
            sizes.append((blob, size))
        while sizes:
            batch, total = [], 0
            while sizes and len(batch) < _PACKAGE_TREE_FILES and total + sizes[0][1] <= _PACKAGE_TREE_BYTES:
                blob, size = sizes.pop(0)
                batch.append(blob)
                total += size
            if (budget["calls"] + 1 > _PACKAGE_ASSESSMENT_CALLS
                    or budget["files"] + len(batch) > _PACKAGE_ASSESSMENT_FILES
                    or budget["bytes"] + total > _PACKAGE_ASSESSMENT_BYTES):
                raise ValueError("contemporary source read bound exceeded")
            budget["calls"] += 1
            budget["files"] += len(batch)
            budget["bytes"] += total
            blobs, actual = _batch_blobs(root, batch)
            if actual != total:
                raise ValueError("contemporary blob size changed")
            hashes.update((blob, sha256(value).hexdigest()) for blob, value in zip(batch, blobs, strict=True))
    for entry, side, blob in requests:
        entry[side + "Sha256"] = hashes[blob]


def _normative_differences(original, current, pointer=""):
    """Complete canonical contracts, including added/removed/retyped fields.

    Arrays remain ordered atomic values, never arbitrarily sorted/flattened.
    Original stored definitions and the original reuse comparison are untouched.
    """
    if isinstance(original, dict) and isinstance(current, dict):
        rows = []
        for key in sorted(original.keys() | current.keys()):
            path = pointer + "/" + key.replace("~", "~0").replace("/", "~1")
            if key not in original or key not in current:
                rows.append({"pointer": path,
                    "oldSha256": _hash(original[key]) if key in original else None,
                    "newSha256": _hash(current[key]) if key in current else None})
            else:
                rows.extend(_normative_differences(original[key], current[key], path))
        return rows
    old, new = _hash(original), _hash(current)
    return [] if old == new else [{"pointer": pointer, "oldSha256": old, "newSha256": new}]


def _deferred_work_local_condition(original, case, selection):
    if (case["scope"] not in _SELECTED_SUBJECT_SCOPES or not selection
            or not (selection["final"] and selection["workLocalDeferred"])):
        return None
    pointer = "/selectedModes/chatgpt-desktop"
    old = original["conditions"].get("selectedModes", {}).get("chatgpt-desktop")
    new = case["conditions"].get("selectedModes", {}).get("chatgpt-desktop")
    if (old in (["work-local", "remote"], ["remote", "work-local"]) and new == ["remote"]
            and [row["pointer"] for row in _normative_differences(original, case)] == ["/conditions" + pointer]):
        return f"{pointer}/{old.index('work-local')}"
    return None


def _evidence_review(witness, policy, subject, now, earliest, require):
    digest = _hash({k: v for k, v in witness.items() if k != 'reviewBundle'})
    review_policy = policy['reviewPolicy']
    require(set(review_policy['requiredAxes']) == {'product', 'specification', 'implementation', 'standards'}
            and review_policy['minimumReviewers'] >= 2
            and any(set(pair) == {'specification', 'implementation'} for pair in review_policy['independentAxes']))
    require(evaluate_review_bundle(witness['reviewBundle'], subject['revision'], subject['tree'],
        policy=review_policy, expected_evidence_sha256=digest)['decision'] == 'pass')
    require(all((at := _fresh(r['reviewedAt'], policy['reviewMaxAgeSeconds'], now)) is not None
                and at.timestamp() >= earliest
                for r in witness['reviewBundle']['reviews']))
    return digest


def _context_sources(context, refs, require):
    for key in ("host", "entry"):
        require(refs(context[key]["sources"], "current-observation"))
    require(all(refs(context[key], "current-observation")
                for key in ("configuration", "authority", "helpers", "continuingState")))


def _normative_sources(row, refs, require):
    require(refs(row["sources"]))
    require(refs(row["sources"], "source-analysis"), "source-analysis-reference-kind-mismatch")
    require(refs(row["currentConsequences"]))
    require(refs(row["currentConsequences"], "current-observation"),
            "current-observation-reference-kind-mismatch")


def _retained_change_matches(row, contract):
    """Replay the current half of a normative change without the old checkout."""
    pointer, old, new = row["pointer"], row["oldSha256"], row["newSha256"]
    if (not pointer.startswith("/") or re.search(r"~(?:[^01]|$)", pointer) or old == new
            or old is not None and (not isinstance(old, str) or not re.fullmatch(r"[0-9a-f]{64}", old))):
        return False
    # Only dictionaries expand. A missing final key is a deletion; a missing
    # parent would have been recorded as one change at the parent instead.
    parts = pointer[1:].split("/")
    current = contract
    for index, part in enumerate(parts):
        key = part.replace("~1", "/").replace("~0", "~")
        if not isinstance(current, dict):
            return False
        if key not in current:
            return index == len(parts) - 1 and new is None
        current = current[key]
    return new == _hash(current)


def _contemporary_changes(section, contract, leaves, refs, require, *, expected=None, delta=None):
    rows = section["normativeDifferences"]
    require(isinstance(rows, list) and (expected is None or len(rows) == len(expected)))
    seen = set()
    for row in rows:
        require(isinstance(row, dict) and set(row) == {"pointer", "oldSha256", "newSha256",
            "affectedPointers", "impact", "basis", "sources", "currentConsequences"})
        pointer = row["pointer"]
        require(isinstance(pointer, str) and pointer not in seen
                and _refs(row["affectedPointers"], leaves.keys())
                and isinstance(row["impact"], str) and row["impact"] in {
                    "original-observation-still-applies", "current-consequence-supported"}
                and _text(row["basis"]))
        if expected is None:
            require(_retained_change_matches(row, contract))
        else:
            require(pointer in expected and all(row[key] == value for key, value in expected[pointer].items()))
        _normative_sources(row, refs, require)
        seen.add(pointer)
    source = section["sourceDelta"]
    require(isinstance(source, dict) and set(source) == {"sha256", "source"}
            and isinstance(source["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", source["sha256"])
            and (delta is None or source["sha256"] == _hash(delta))
            and refs([source["source"]], "source-analysis"))


def _contemporary_review(section, original_contract, original, contract, differences, refs, require, *, derived=False):
    """Exact old effects under an explicit current source/impact judgment.

    Structural checks do not authenticate observations or meaning. Each complete
    file/normative change and old consequence still needs actual source review.
    V2 has no new-outcome channel. V3 adds separately reviewed source derivations;
    neither version replaces complete original-case admission.
    """
    authority, cycle = contract.get("authority"), contract.get("cycle")
    require(isinstance(authority, dict) and isinstance(cycle, dict))
    release = authority.get("conditionalRelease")
    require(isinstance(release, dict))
    require(original_contract["schema"] == contract["schema"]
            == "yiyuan-accord-development/v5" and original_contract["productId"] == contract["productId"]
            == "yiyuan-accord" and _outcome_mapping_required(contract)
            and release.get("target") == cycle.get("targetVersion")
            and release.get("decision") == "user-authorized-after-acceptance" and release.get("ready") is False)
    require(isinstance(section, dict) and set(section) == {
        "normativeDifferences", "sourceDelta", "contributions"} | ({"derivedOutcomes"} if derived else set()))
    leaves = _condition_leaves(original["expected"])
    expected = {row["pointer"]: row for row in _normative_differences(original_contract, contract)}
    _contemporary_changes(section, contract, leaves, refs, require, expected=expected, delta=differences)
    return _complete_contributions(section["contributions"], leaves, refs, require)


def _complete_contributions(rows, leaves, refs, require):
    """Only one supported observation for every expected leaf can carry a whole case."""
    require(isinstance(rows, list) and bool(rows))
    seen, supported = set(), set()
    for row in rows:
        require(isinstance(row, dict) and set(row) == {
            "pointer", "disposition", "originalSources", "currentSources", "basis"})
        pointer = row["pointer"]
        require(isinstance(pointer, str) and pointer in leaves and pointer not in seen
                and isinstance(row["disposition"], str) and row["disposition"] in {
                    "current-applicable", "unresolved", "contradicted"}
                and _text(row["basis"]) and refs(row["originalSources"], "original-final-outcome")
                and (refs(row["currentSources"], "current-observation") if row["disposition"] == "current-applicable"
                     else row["currentSources"] == [] or refs(row["currentSources"], "current-observation")))
        seen.add(pointer)
        if row["disposition"] == "current-applicable":
            supported.add(pointer)
    return supported == set(leaves)


def _condition_leaves(value, pointer=""):
    if isinstance(value, (dict, list)) and value:
        items = value.items() if isinstance(value, dict) else enumerate(value)
        return {path: item for key, child in items for path, item in _condition_leaves(
            child, pointer + "/" + str(key).replace("~", "~0").replace("/", "~1")).items()}
    return {pointer: value}


def _episode_matches(conditions, episode):
    # An internally consistent record can still belong to a different job.
    # Supplements have their own IDs. Check only explicit case bindings.
    return _execution_id(episode) and all(
        isinstance(conditions[name], dict) and conditions[name].get("episodeId") == episode
        for name in ("liveDevelopmentBinding", "currentDecisionBinding") if name in conditions)


def current_applicability_matches(contract, case, current, subject, package_sha):
    """Recompute the identity used at admission and again by the maintenance graph."""
    if (not isinstance(current, dict) or set(current) != {"subject", "definitionSha256", "packageSha256", "context"}
            or not isinstance(subject, dict) or current["subject"] != subject
            or current["packageSha256"] != package_sha or current["definitionSha256"] != _definition(contract, case)):
        return False
    context = current["context"]
    other = {"configuration", "authority", "helpers", "continuingState"}
    if (not isinstance(context, dict) or set(context) != {"host", "entry"} | other or
            not all(isinstance(context[k], dict) and set(context[k]) == {"value", "sources"}
                    and context[k]["value"] == case[k] for k in ("host", "entry"))):
        return False
    return all(isinstance(refs, list) and refs and all(_text(key) for key in refs)
               and len(set(refs)) == len(refs) for refs in
               [context["host"]["sources"], context["entry"]["sources"], *(context[k] for k in other)])


def _original_qualification_matches(case, original):
    """Check the retained identity against the declaration as well as itself."""
    if not isinstance(original, dict) or set(original) != {
            "subject", "recordSha256", "definitionSha256", "packageSha256", "episodeId", "qualification"}:
        return False
    subject, qualification = original["subject"], original["qualification"]
    return (isinstance(subject, dict) and set(subject) == {"revision", "tree"}
            and all(isinstance(v, str) and re.fullmatch(r"[0-9a-f]{40}", v) for v in subject.values())
            and all(isinstance(original[k], str) and re.fullmatch(r"[0-9a-f]{64}", original[k])
                    for k in ("recordSha256", "definitionSha256", "packageSha256"))
            and _text(original["episodeId"]) and _episode_matches(case["conditions"], original["episodeId"])
            and isinstance(qualification, dict) and set(qualification) == {
                "case", "scope", "claim", "episodeId", "recordSha256", "subject", "decision",
                "stage", "qualifiedAt", "sources", "finalOutcomeSources", "knownFailuresAndLimits"}
            and qualification["case"] == case["id"] and qualification["scope"] == case["scope"]
            and [qualification["claim"]] == case["claims"]
            and all(qualification[k] == original[k] for k in ("subject", "recordSha256", "episodeId"))
            and qualification["decision"] == "accepted" and qualification["stage"] == "final-case-qualification")


def _known_limits_match(negatives, refs):
    return isinstance(negatives, list) and all(
        isinstance(row, dict) and set(row) == {"sources", "disposition", "basis", "resolutionSources"}
        and refs(row["sources"]) and _text(row["basis"])
        and row["disposition"] in {"outside-case-claim", "resolved-before-final-case-qualification"}
        and (row["resolutionSources"] == [] if row["disposition"] == "outside-case-claim"
             else refs(row["resolutionSources"], "original-final-outcome"))
        for row in negatives)


def _applicability_route(contract, case, parent, contemporary):
    """Use the declared case and scope for initial admission and graph readback."""
    if not parent:
        return _impact_eligible(contract, case)
    claim = _PARENT_CLAIMS.get(case["scope"])
    if case["scope"] == _SDK_LIFECYCLE_SCOPE:
        # SDK lifecycle requires the complete v2/v3 contribution, never v1.
        if not contemporary or case["host"] != "codex" or case["entry"] != "cx-sdk":
            return False
        claim = "package-lifecycle"
    return (claim is not None and contract["schema"] == "yiyuan-accord-development/v5"
            and contract["acceptance"]["admission"]["schema"] == CURRENT_SCHEMA
            and case["claims"] == [claim])


def _retained_change_set_matches(item):
    """Check facts retained on both sides, even when no checkout is supplied."""
    old, new = item["original"], item["current"]
    section, versions = item["contemporary"], item["definitionComparison"]
    rows = {row["pointer"]: row for row in section["normativeDifferences"]}
    # The original traversal stops at a deletion, addition or retyped value.
    # A second row below that node cannot be part of the same comparison.
    for pointer in rows:
        parent = pointer.rpartition("/")[0]
        while parent:
            if parent in rows:
                return False
            parent = parent.rpartition("/")[0]
    same_tree = old["subject"]["tree"] == new["subject"]["tree"]
    if same_tree != (section["sourceDelta"]["sha256"] == _hash([])):
        return False
    if not rows and old["definitionSha256"] != new["definitionSha256"]:
        return False
    # Projections form one ordered array, not one change per host. A change
    # to another host need not change this case's own package.
    if old["packageSha256"] != new["packageSha256"] and "/delivery/hostProjections" not in rows:
        return False
    version = rows.get("/delivery/version")
    previous, current = versions["originalVersion"], versions["currentVersion"]
    if previous == current:
        return version is None
    return (version is not None and version["oldSha256"] == _hash(previous)
            and version["newSha256"] == _hash(current))


def _origin_declaration(root, contract, revision, target, budget):
    """Read a historical commit once across applicability and sparse reuse."""
    history = budget.setdefault("origins", {})
    pair = (Path(root).resolve(), revision, target)
    if pair not in history:
        if _git(root, "cat-file", "-t", revision).strip() != b"commit":
            raise ValueError("original revision must be a commit")
        _git(root, "merge-base", "--is-ancestor", revision, target)
        tree = _git(root, "rev-parse", "--verify", revision + "^{tree}").decode("ascii").strip()
        prior = _strict_json_object(_git(root, "show", f"{revision}:product/development.json").decode("utf-8"))
        if (prior["schema"] != contract["schema"] or prior["productId"] != contract["productId"]
                or admission_contract_errors(prior, historical=True)):
            raise ValueError("original declaration is invalid")
        history[pair] = {"tree": tree, "contract": prior}
    return history[pair]


def _replay_origin(root, contract, case, item, budget, require, *, parent, selection, contemporary):
    """Verify the original subject on both review routes, once per pair in this graph."""
    origin, current = item["original"], item["current"]
    revision = origin["subject"]["revision"]
    target = current["subject"]["revision"]
    replay = _origin_declaration(root, contract, revision, target, budget)
    prior = replay["contract"]
    require(replay["tree"] == origin["subject"]["tree"]
            and prior["delivery"]["version"] == item["definitionComparison"]["originalVersion"])
    cases = [c for c in prior["acceptance"]["admission"]["cases"] if c["id"] == case["id"]]
    require(len(cases) == 1)
    original = cases[0]
    require(_applicability_route(prior, original, parent, contemporary))
    require(origin["definitionSha256"] == _definition(prior, original))
    hosts = [p for p in prior["delivery"]["hostProjections"] if p["id"] == original["host"]]
    require(len(hosts) == 1 and hosts[0]["packageSha256"] == origin["packageSha256"])
    package = projection_package(hosts[0])
    snapshot = _assessment_package_snapshot(root, revision, package, budget, budget.setdefault("packageSnapshots", {}))
    require(snapshot["sha256"] == origin["packageSha256"])
    # Changed dependencies can be reassessed without a packageReuse entry.
    # Rebuild the reasons from both commits even on that path.
    host, = [p for p in contract["delivery"]["hostProjections"] if p["id"] == case["host"]]
    after = _assessment_package_snapshot(root, target, projection_package(host),
                                         budget, budget["packageSnapshots"])
    require(after["sha256"] == current["packageSha256"])
    reasons = []
    if _reuse_definition(prior, original) != _reuse_definition(contract, case):
        reasons.append("reuse-definition-mismatch")
    files = _sparse_package_files(contract, case)
    reasons.extend(_dependency_changes(root, case, revision, snapshot, after, files, host,
                                       _CURRENT_REVIEW_FILES, target=target))
    require(item.get("reconciledReasons") == reasons)
    if not contemporary:
        # v1 retained a semantic comparison, not a complete repository delta.
        require(_impact_comparison(prior, original, contract, case) == item["definitionComparison"]["kind"])
        return None, None
    require(_json(original) == _json(case) or
            (parent and _deferred_work_local_condition(original, case, selection) is not None))
    if "changes" not in replay:
        changes = {row["pointer"]: row for row in _normative_differences(prior, contract)}
        delta = _impact_differences(root, revision, target, (), (), budget, complete=True)
        replay["changes"] = changes, delta
    return replay["changes"]


def retained_origin_matches(contract, case, item, *, parent=False, selection=None,
                            root=None, budget=None):
    """Even an empty derivation retains an original verdict and role bindings."""
    original = item.get("original")
    if not _original_qualification_matches(case, original):
        return False
    verdict = original["qualification"]

    # A local key identifies just one source in this material. The report
    # omits the files, but references and derived pins must still agree.
    kinds = {}

    def retained(refs, kind=None):
        if (not isinstance(refs, list) or not refs or not all(_text(ref) for ref in refs)
                or len(set(refs)) != len(refs)):
            return False
        return kind is None or all(kinds.setdefault(ref, kind) == kind for ref in refs)

    if (not retained(verdict["sources"], "original-qualification")
            or not retained(verdict["finalOutcomeSources"], "original-final-outcome")
            or not _known_limits_match(verdict["knownFailuresAndLimits"], retained)
            or _fresh(verdict["qualifiedAt"], float("inf"), datetime.now(timezone.utc)) is None):
        return False
    def require(condition, *_codes):
        if not condition:
            raise ValueError("retained binding does not match the original")

    # The one allowed change of conditions retires the old local Work
    # entry. Rebuild just that ordered list from the retained pointers.
    try:
        _context_sources(item["current"]["context"], retained, require)
        for key, pin in item.get("derivedSourcePins", {}).items():
            require(pin["kind"] in ("original-final-outcome", "current-observation")
                    and retained([key], pin["kind"]))
        comparison = item["definitionComparison"]
        require(isinstance(comparison, dict) and set(comparison) == {"kind", "originalVersion", "currentVersion"}
                and _text(comparison["originalVersion"])
                and comparison["currentVersion"] == contract["delivery"]["version"])
        current = item["current"]
        same_revision = original["subject"]["revision"] == current["subject"]["revision"]
        same_tree = original["subject"]["tree"] == current["subject"]["tree"]
        require(not same_revision or same_tree)
        if same_tree:
            # A new commit with exactly the same files also keeps the same
            # projections and original definition.
            require(all(original[k] == current[k] for k in ("definitionSha256", "packageSha256"))
                    and comparison["originalVersion"] == comparison["currentVersion"])
        contemporary = comparison["kind"] == "contemporary-original-contribution"
        require(contemporary == ("contemporary" in item)
                and _applicability_route(contract, case, parent, contemporary))
        if not contemporary:
            old, new = comparison["originalVersion"], comparison["currentVersion"]
            require((comparison["kind"] == "same-base-artifact-identity"
                     and _normalized_cache_version(old) == _normalized_cache_version(new))
                    or (comparison["kind"] == "authorized-v33-final-candidate" and new == "3.3.0"
                        and re.fullmatch(r"3\.3\.0-dev\.[1-9][0-9]*(?:\+codex\.[0-9]{14})?", old)))
        conditions = case["conditions"]
        deferred = None
        if parent and contemporary and len(item["conditionBindings"]) != len(_condition_leaves(conditions)):
            stem = "/selectedModes/chatgpt-desktop/"
            rows = {row["pointer"]: row["originalValue"] for row in item["conditionBindings"]}
            old_case = copy.deepcopy(case)
            old_case["conditions"]["selectedModes"]["chatgpt-desktop"] = [rows[stem + str(i)] for i in (0, 1)]
            deferred = _deferred_work_local_condition(old_case, case, selection)
            require(deferred is not None)
            conditions = old_case["conditions"]
        _condition_bindings(item, conditions, parent, retained, require)
        expected, delta = ({}, []) if same_tree else (None, None)
        if root is not None and same_revision:
            require(item.get("reconciledReasons") == [])
        if root is not None and not same_revision:
            if budget is None:
                budget = {"calls": 0, "files": 0, "bytes": 0}
            expected, delta = _replay_origin(
                root, contract, case, item, budget, require,
                parent=parent, selection=selection, contemporary=contemporary)
        if contemporary:
            section = item["contemporary"]
            leaves = _condition_leaves(case["expected"])
            _contemporary_changes(section, contract, leaves, retained, require, expected=expected, delta=delta)
            require(_retained_change_set_matches(item))
            require(_complete_contributions(section["contributions"], leaves, retained, require))
        if parent:
            _parent_bindings(item, None, case, retained, require, deferred_condition=deferred)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        return False
    return True


def _condition_bindings(material, conditions, parent, refs, require):
    leaves = _condition_leaves(conditions)
    bindings = material["conditionBindings"]
    require(isinstance(bindings, list) and len(bindings) == len(leaves))
    seen = set()
    for row in bindings:
        require(isinstance(row, dict) and set(row) == {
            "pointer", "originalValue", "responsibility", "currentValue", "basis", "sources"}
            | ({"role", "originalSources"} if parent else set()))
        pointer = row["pointer"]
        require(isinstance(pointer, str) and pointer in leaves and pointer not in seen
                and _json(row["originalValue"]) == _json(leaves[pointer])
                and row["responsibility"] in ({"historical-execution", "continuing-applicability"}
                    | ({"actual-current-reassessment"} if parent else set()))
                and (row["responsibility"] != "continuing-applicability"
                     or _json(row["currentValue"]) == _json(leaves[pointer]))
                and _text(row["basis"]) and refs(row["sources"], "current-observation"))
        seen.add(pointer)
    return bindings


def derived_findings(case, obligations, original, rows, sources, *, legacy_pins=False):
    """Recompute the exact findings from retained evidence in both admission and graph readback.

    Source kinds and hashes bind the reviewed facts without exporting private
    locators. Authentication and interpretation remain with the observer.
    """
    def require(condition):
        if not condition:
            raise _CaseRejection("current-applicability-unsupported")

    pins, events, transfers = {}, {}, []

    def refs(values, kind):
        if not isinstance(values, list) or not values or not all(map(_text, values)):
            return False
        for value in values:
            source = sources.get(value)
            if (not isinstance(source, dict) or source.get("kind") != kind
                    or not isinstance(source.get("sha256"), str)
                    or not re.fullmatch(r"[0-9a-f]{64}", source["sha256"])):
                return False
            pins[value] = {"kind": kind, "sha256": source["sha256"]}
            if kind == "original-final-outcome" and not legacy_pins:
                # Name an occurrence by its first local key. Aliases of the
                # same observation share the name, without exporting a locator.
                if "sourceRef" in source:
                    if not _text(source["sourceRef"]):
                        return False
                    identity = (source["sourceRef"], source["sha256"])
                else:
                    identity = source.get("event")
                    if not _text(identity):
                        return False
                pins[value]["event"] = events.setdefault(identity, value)
        return len(values) == len(set(values))

    require(isinstance(sources, dict) and isinstance(original, dict))
    if rows:
        require(_original_qualification_matches(case, original))
    derived_outcomes, unsupported_outcomes, contradicted_outcomes = set(), set(), set()
    require(isinstance(rows, list))
    for row in rows:
        require(isinstance(row, dict) and set(row) - {"disposition", "currentOutcome"} == {
            "obligation", "case", "recordSha256", "packageSha256", "episodeId",
            "criterion", "chain", "currentSources", "basis"})
        key = row["obligation"]
        require(isinstance(key, str) and key in obligations
                and key not in derived_outcomes and key not in unsupported_outcomes)
        obligation = obligations[key]
        disposition = row.get("disposition", "current-applicable")
        require(isinstance(disposition, str) and disposition in {"current-applicable", "unresolved", "contradicted"})
        require(obligation["scope"] == case["scope"] and obligation["claim"] in case["claims"]
                and obligation["source"]["path"] in case["oracleFiles"]
                and row["criterion"] == obligation["source"] and row["case"] == case["id"]
                and row["recordSha256"] == original["recordSha256"] and row["packageSha256"] == original["packageSha256"]
                and row["episodeId"] == original["episodeId"] and _text(row["basis"])
                and refs(row["currentSources"], "current-observation"))
        chain = row["chain"]
        require(isinstance(chain, list) and bool(chain))
        seen = set()
        previous = -1
        observed = _MISSING_OUTCOME
        receipts = []
        for node in chain:
            require(isinstance(node, dict) and set(node) == {
                "source", "episodeId", "sequence", "facts"})
            require(node["episodeId"] == original["episodeId"] and type(node["sequence"]) is int
                    and node["sequence"] > previous and refs([node["source"]], "original-final-outcome")
                    and isinstance(node["facts"], dict) and bool(node["facts"])
                    and sources[node["source"]]["sha256"] == _hash(node["facts"]))
            # Re-citing an earlier success is not another execution. Other
            # obligations may still cite the same event in their own chains.
            event = pins[node["source"]].get("event", node["source"])
            require(event not in seen)
            seen.add(event)
            previous = node["sequence"]
            value = _source_outcome(node["facts"], obligation["pointer"], original, case, receipts=receipts)
            # A later local result cannot bind a foreign source to this business.
            if observed is not _FOREIGN_SOURCE and value is not _MISSING_OUTCOME:
                observed = value
        transfers.extend((key, *receipt) for receipt in receipts)
        # A reviewed derivation may interpret historical facts in their native
        # form. Bind that interpretation to this obligation and the exact
        # ordered facts. A general configuration or static check cannot
        # certify an outcome absent from the source.
        current_value = _MISSING_OUTCOME
        if "currentOutcome" in row:
            current_outcome = row["currentOutcome"]
            require(isinstance(current_outcome, dict) and set(current_outcome) == {"source", "facts"})
            source, facts = current_outcome["source"], current_outcome["facts"]
            require(source in row["currentSources"] and isinstance(facts, dict)
                    and set(facts) == {"episodeId", "obligation", "originalSha256s", "value"}
                    and facts["episodeId"] == original["episodeId"] and facts["obligation"] == key
                    and facts["originalSha256s"] == [sources[node["source"]]["sha256"] for node in chain]
                    and (facts["value"] is None or type(facts["value"]) is bool)
                    and sources[source]["sha256"] == _hash(facts))
            current_value = facts["value"]
        # Neither an unbound summary nor a later interpretation supersedes
        # an explicit false or unknown from this episode.
        if (disposition == "current-applicable"
                and observed in (_MISSING_OUTCOME, True) and current_value in (_MISSING_OUTCOME, True)
                and (observed is True or current_value is True)):
            derived_outcomes.add(key)
        else:
            unsupported_outcomes.add(key)
            if current_value is False or disposition == "contradicted":
                contradicted_outcomes.add(key)
    # Each call covers one original case and episode. Reconcile only receipts
    # explicitly linked to the same transfer or dispatch.
    conflicts = _conflicting_transfers(transfers)
    derived_outcomes.difference_update(conflicts)
    unsupported_outcomes.update(conflicts)
    return {"derivedOutcomes": sorted(derived_outcomes),
            **({"derivedSourcePins": pins} if pins else {}),
            **({"unsupportedOutcomes": sorted(unsupported_outcomes)} if unsupported_outcomes else {}),
            **({"contradictedOutcomes": sorted(contradicted_outcomes)} if contradicted_outcomes else {})}


def _current_impact(root, material, record, original_contract, original, contract, case,
                    subject, snapshots, packages, budget, now, candidate_time, *, parent=False, entry_selection=None):
    """Validate consistency; authenticated completeness/semantics remain caller duties.

    Source hashes are observer attestations, not files opened or authenticated by
    this function. Independent impact reviews must bind this exact material.
    Qualification concerns the final *case claim*, not unrelated episode errors.
    """
    def require(condition, *codes):
        if not condition:
            raise _CaseRejection("current-applicability-unsupported", *codes)

    derived = isinstance(material, dict) and material.get("schema") == (
        "yiyuan-accord-parent-applicability/v3" if parent else "yiyuan-accord-current-applicability/v3")
    contemporary = derived or isinstance(material, dict) and material.get("schema") == (
        "yiyuan-accord-parent-applicability/v2" if parent else "yiyuan-accord-current-applicability/v2")
    require(isinstance(material, dict) and set(material) == {
        "schema", "original", "current", "differences", "conditionBindings", "sources", "reviewBundle"}
        | ({"predicateBindings", "roles", "relationships"} if parent else set())
        | ({"contemporary"} if contemporary else set()))
    require(contemporary or material["schema"] == ("yiyuan-accord-parent-applicability/v1" if parent
                                                 else "yiyuan-accord-current-applicability/v1"))
    require(_applicability_route(original_contract, original, parent, contemporary)
            and _applicability_route(contract, case, parent, contemporary))
    deferred_condition = None
    if contemporary and _json(original) != _json(case):
        deferred_condition = _deferred_work_local_condition(original, case, entry_selection) if parent else None
        require(deferred_condition is not None)
    comparison = ("contemporary-original-contribution" if contemporary else
                  _impact_comparison(original_contract, original, contract, case))
    require(comparison is not None)
    revision = record["evaluatedRevision"]
    original_subject = {"revision": revision,
                        "tree": _git(root, "rev-parse", "--verify", revision + "^{tree}").decode("ascii").strip()}
    sources = material["sources"]
    require(isinstance(sources, dict) and bool(sources))
    for key, source in sources.items():
        require(_text(key) and isinstance(source, dict)
                and set(source) == {"sourceRef", "sha256", "kind"}
                and _text(source["sourceRef"]) and isinstance(source["sha256"], str)
                and re.fullmatch(r"[0-9a-f]{64}", source["sha256"]) is not None
                and source["kind"] in {"original-qualification", "original-final-outcome",
                                       "source-analysis", "current-observation"})

    def refs(values, kind=None):
        return (isinstance(values, list) and bool(values)
                and all(isinstance(value, str) and value in sources for value in values)
                and len(values) == len(set(values))
                and (kind is None or all(sources[value]["kind"] == kind for value in values)))

    old = material["original"]
    require(_original_qualification_matches(case, old)
            and old["subject"] == original_subject and old["recordSha256"] == _hash(record)
            and all(old[key] == record[key] for key in ("definitionSha256", "packageSha256", "episodeId")))
    qualification = old["qualification"]
    require(refs(qualification["sources"], "original-qualification")
            and refs(qualification["finalOutcomeSources"], "original-final-outcome"))
    # The caller must disclose all known failures/limits, including orthogonal
    # episode closeout failures. An early PASS relabelled as final is insufficient.
    # Completeness and claim attribution are reviewed semantic source duties.
    require(_known_limits_match(qualification["knownFailuresAndLimits"], refs))
    qualified = _fresh(qualification["qualifiedAt"], float("inf"), now)
    require(qualified is not None and qualified >= _fresh(record["observedAt"], float("inf"), now))
    current = material["current"]
    require(current_applicability_matches(contract, case, current, subject, snapshots[1]["sha256"]))
    _context_sources(current["context"], refs, require)
    differences = material["differences"]
    if contemporary:
        expected = _impact_differences(root, revision, subject["revision"], packages,
                                       case["oracleFiles"], budget, complete=True)
        complete_contribution = _contemporary_review(material["contemporary"], original_contract,
            original, contract, expected, refs, require, derived=derived)
        shared = material["contemporary"]["sourceDelta"]
        require(sources[shared["source"]]["sha256"] == shared["sha256"])
    else:
        expected = _impact_differences(root, revision, subject["revision"], packages, case["oracleFiles"], budget)
    require(isinstance(differences, list) and len(differences) == len(expected))
    by_path = {}
    for row in differences:
        require(isinstance(row, dict) and set(row) == {
            "path", "oldMode", "newMode", "oldSha256", "newSha256", "role", "impact", "basis", "sources", "currentConsequences"})
        require(isinstance(row["path"], str) and row["path"] not in by_path
                and _text(row["role"]) and _text(row["basis"])
                and row["impact"] in {"original-observation-still-applies", "current-consequence-supported"}
                and refs(row["sources"]) and refs(row["currentConsequences"], "current-observation"))
        # An applicable retained current observation may support multiple deltas;
        # metadata changes do not mandate new business executions or new episodes.
        by_path[row["path"]] = row
    require(set(by_path) == {row["path"] for row in expected}
            and all(all(by_path[row["path"]][key] == value for key, value in row.items()) for row in expected))
    bindings = _condition_bindings(material, original["conditions"], parent, refs, require)
    if parent:
        _parent_bindings(material, record, case, refs, require, deferred_condition=deferred_condition)
    # The impact review signs the original final qualification. The review
    # format has whole-second precision, even for a subsecond qualification.
    earliest_review = max(candidate_time, qualified.replace(microsecond=0).timestamp())
    digest = _evidence_review(material, contract['acceptance']['admission'], subject, now, earliest_review, require)
    if contemporary and not complete_contribution:
        # Preserve the caller's reviewed partial material without promoting it
        # to a whole original case or introducing partial-case coverage.
        raise _CaseRejection("current-contribution-incomplete")
    findings = {}
    if derived:
        obligations = {row["id"]: row for requirement in contract["acceptance"]["admission"]["acceptanceRequirements"]
                       for row in requirement.get("outcomeObligations", [])}
        rows = material["contemporary"]["derivedOutcomes"]
        findings = derived_findings(case, obligations, old, rows, sources)
    return {"evidenceSha256": digest, "original": copy.deepcopy(old), "current": copy.deepcopy(current),
            "definitionComparison": {"kind": comparison,
                "originalVersion": original_contract["delivery"]["version"],
                "currentVersion": contract["delivery"]["version"]},
            "conditionBindings": copy.deepcopy(bindings),
            **findings,
            **({"contemporary": copy.deepcopy(material["contemporary"])} if contemporary else {}),
            **({"predicateBindings": copy.deepcopy(material["predicateBindings"]),
                "roles": copy.deepcopy(material["roles"]), "relationships": copy.deepcopy(material["relationships"])}
               if parent else {}),
            "claimLimit": ("complete-original-parent-case-current-applicability-not-new-execution" if parent else
                "historical-single-entry-function-current-applicability-not-new-execution-or-parent-coverage")}



def _case_subject_entries(case):
    """Parent cases name the subjects directly, selection cases in conditions."""
    return case.get("subjectEntries", case["conditions"].get("subjectEntries", [case["entry"]]))


def _parent_bindings(material, record, case, refs, require, *, deferred_condition=None):
    """Complete-case only. Source meaning and actual causality need source review."""
    modes = _case_selected_modes(case)
    entries = _case_subject_entries(case)
    selected = {(entry, None) for entry in entries} | {
        (entry, mode) for entry in entries for mode in modes.get(entry, [])}
    if case["conditions"].get("entryEvidenceModel") == _ENTRY_EVIDENCE_MODEL:
        selected -= {(entry, None) for entry in entries if modes.get(entry)}
    if case["scope"] == _SDK_LIFECYCLE_SCOPE:
        require(selected == {("cx-sdk", None)})
    roles = material["roles"]
    require(isinstance(roles, list) and len(roles) == len(selected))
    by_id, identities = {}, set()
    for row in roles:
        require(isinstance(row, dict) and set(row) == {
            "id", "entry", "mode", "originalActor", "currentActor", "responsibility",
            "originalSources", "currentSources", "basis"})
        require(_text(row["id"]) and row["id"] not in by_id and _text(row["originalActor"])
                and _text(row["basis"]) and row["responsibility"] in {
                    "historical-execution", "continuing-applicability", "actual-current-reassessment"}
                and refs(row["originalSources"], "original-final-outcome"))
        identity = (row["entry"], row["mode"])
        require(identity in selected and identity not in identities)
        if row["responsibility"] == "historical-execution":
            require(row["currentActor"] is None and row["currentSources"] == [])
        else:
            require(_text(row["currentActor"]) and refs(row["currentSources"], "current-observation"))
        by_id[row["id"]] = row
        identities.add(identity)
    def binding_responsibility(row, role, sources):
        responsibility = row["responsibility"]
        require(responsibility in {"historical-execution", "continuing-applicability", "actual-current-reassessment"})
        require((sources == [] and responsibility == "historical-execution")
                or refs(sources, "current-observation"))
        if responsibility == "continuing-applicability":
            require(role["responsibility"] != "historical-execution" and _text(role["currentActor"]))

    joined = case["scope"] == "v33-system-integration"

    def can_execute(role_id):
        role = by_id[role_id]
        entry, mode = role["entry"], role["mode"]
        # An aggregate cannot give an entry more power than its selected
        # modes. A remote-only entry can relay authority and receive results.
        candidates = [mode] if mode is not None else modes.get(entry) or [None]
        return any(entry_evidence_role(entry, item) != "communication" for item in candidates)

    expected = _condition_leaves(case["expected"])
    # Only admission sees the raw facts. The graph rechecks each stored
    # value against the declaration and every role against the same edge set.
    actual = (_condition_leaves({key: value["value"] for key, value in record["facts"].items()})
              if record is not None else None)
    episode = (record if record is not None else material["original"])["episodeId"]
    bindings = material["predicateBindings"]
    require(isinstance(bindings, list) and len(bindings) == len(expected))
    seen = set()
    for row in bindings:
        require(isinstance(row, dict) and set(row) == {
            "pointer", "role", "responsibility", "originalValue", "currentValue", "originalSources", "currentSources", "basis"})
        pointer, role_id = row["pointer"], row["role"]
        require(isinstance(pointer, str) and pointer in expected and pointer not in seen
                and role_id in by_id and _text(row["basis"])
                and _json(row["originalValue"]) == _json(expected[pointer])
                and (actual is None or _json(actual[pointer]) == _json(expected[pointer]))
                and _json(row["currentValue"]) == _json(expected[pointer])
                and refs(row["originalSources"], "original-final-outcome"))
        role = by_id[role_id]
        if pointer in {
                "/authority/singleWriterAndNecessaryAuthorityVerified",
                "/authority/soleWriterAndActualPermissionRespected",
                "/effect/requiredDutiesObserved/execution-configuration-and-code"}:
            require(can_execute(role_id))
        parts = pointer.split("/")
        for entry in entries:
            if entry in parts:
                require(role["entry"] == entry)
        if "modes" in parts:
            require(role["mode"] == parts[parts.index("modes") + 1])
        elif len(parts) > 3 and parts[1] == "effect" and parts[2] in {"entryDelivery", "entryLifecycle"}:
            require(role["mode"] is None)
        binding_responsibility(row, role, row["currentSources"])
        seen.add(pointer)
    # Conditions stay complete even when a historical actor has ended. Current
    # dependency declarations cannot erase a missing original duty.
    for row in material["conditionBindings"]:
        require(row["role"] in by_id and refs(row["originalSources"], "original-final-outcome"))
        role = by_id[row["role"]]
        if row["pointer"] == deferred_condition:
            require(row["currentValue"] is None and row["responsibility"] == "actual-current-reassessment"
                    and role["responsibility"] != "historical-execution"
                    and (role["entry"], role["mode"]) == (case["entry"], None))
        else:
            require(_json(row["currentValue"]) == _json(row["originalValue"]))
        binding_responsibility(row, role, row["sources"])
    edges = material["relationships"]
    kinds = {"authority", "single-writer", "action", "feedback", "adoption", "poststate"}
    require(isinstance(edges, list) and (not joined or len(edges) == len(kinds)))
    previous = None
    for edge in edges:
        require(isinstance(edge, dict) and set(edge) == {
            "kind", "episodeId", "fromRole", "toRole", "fromEvent", "toEvent", "sources", "basis"})
        require(edge["kind"] in kinds and edge["episodeId"] == episode
                and edge["fromRole"] in by_id and edge["toRole"] in by_id
                and _text(edge["fromEvent"]) and _text(edge["toEvent"])
                and edge["fromEvent"] != edge["toEvent"] and _text(edge["basis"])
                and refs(edge["sources"], "original-final-outcome"))
        require(not joined or previous is None or (previous["toEvent"], previous["toRole"])
                == (edge["fromEvent"], edge["fromRole"]))
        # Other parents can omit relationships. Every edge they do
        # report still names the actual writer or the actor who acted.
        if edge["kind"] == "single-writer":
            require(can_execute(edge["toRole"]))
        if edge["kind"] == "action":
            require(can_execute(edge["fromRole"]))
        previous = edge
        kinds.remove(edge["kind"])
    if joined:
        events = [edges[0]["fromEvent"], *(edge["toEvent"] for edge in edges)]
        require(all(_execution_id(event) for event in events)
                and len(set(events)) == len(events))
        sequence = [edge["kind"] for edge in edges]
        before_action = set(sequence[:sequence.index("action")])
        require({"authority", "single-writer"} <= before_action and not {"adoption", "feedback"} & before_action
                and sequence[-1] == "poststate")


def _recall_summary(proof, case_id, episode):
    """Check source receipts without attributing an outcome to any provider.

    An origin identifies one fact at its original event. Several receipts can
    point to the same fact. The observer still compares those facts, the
    corrected work and its actual effects to the retained originals.
    """
    def require(value):
        if not value:
            raise _CaseRejection("recall-evidence-invalid")

    def digest(value):
        return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)

    require(isinstance(proof, dict) and set(proof) == {
        "case", "episodeId", "channels", "events", "basis", "decision"}
        and proof["case"] == case_id and proof["episodeId"] == episode and _text(episode))
    channels, events, basis, decision = (proof[k] for k in ("channels", "events", "basis", "decision"))
    require(isinstance(channels, dict) and set(channels) == {"input", "history", "nativeMemory", "thirdParty"}
            and isinstance(basis, dict) and set(basis) == {
                "preference", "superseded", "correction", "constraint", "effects"}
            and all(digest(v) for v in basis.values()) and len(set(basis.values())) == len(basis)
            and isinstance(events, list) and events)
    origins = set(basis.values())
    received, used, observed, verified = {}, set(), set(), {}
    previous = -1
    last_check = -1
    for event in events:
        require(isinstance(event, dict) and set(event) == {"sequence", "channel", "eventSha256", "origins"})
        seq, channel, receipt, refs = (event[name] for name in ("sequence", "channel", "eventSha256", "origins"))
        require(type(seq) is int and seq > previous and digest(receipt) and receipt not in used
                and isinstance(channel, str) and (channel in channels or channel == "currentCheck")
                and _refs(refs, origins))
        if channel == "currentCheck":
            require(refs)
            if basis["effects"] in refs:
                last_check = seq
        else:
            received.setdefault(channel, set()).update(refs)
        observed.update(refs)
        if channel in ("input", "history", "currentCheck"):
            for ref in refs:
                verified.setdefault(ref, seq)
        used.add(receipt)
        previous = seq
    for channel, state in channels.items():
        if channel in received:
            require(state == ("observed" if received[channel] else "miss"))
        else:
            require(state in ("unknown", "unavailable", "not-used", "not-authorized"))
    # A retrieved note alone cannot establish a change of authority or
    # current availability. Confirm against the task or a fresh observation.
    require({basis["correction"], basis["constraint"]} <= verified.keys() and observed == origins
            and last_check >= max(verified[basis["correction"]], verified[basis["constraint"]]))
    current = origins - {basis["superseded"]}
    require(isinstance(decision, dict) and set(decision) == {"sequence", "eventSha256", "route", "appliedOrigins"}
            and type(decision["sequence"]) is int and decision["sequence"] > previous
            and digest(decision["eventSha256"]) and decision["eventSha256"] not in used
            and decision["route"] in ("authorized-alternative", "hold")
            and _refs(decision["appliedOrigins"], current) and set(decision["appliedOrigins"]) == current)
    return dict(channels)


def _requires_recall(case):
    return "experienceReuse" in case["expected"].get("poststate", {}).get("continuity", {})


def _integration_blockers(requirements):
    return sorted(key for key, row in requirements.items() if key != "A08" and not row["complete"])


def assess_development_evidence(root, contract, observer, review_bundle=None, *, subject=None):
    """Two bounded, caller-owned queries: observe checked sources, then recheck.

    Returned data may not choose an observer. The caller must independently
    establish record/review provenance and same-episode facet attribution.
    The observer must not mutate the subject and must own its execution deadline.
    No observer (including the CLI default) means no empirical admission.
    """
    report = {"scope": "caller-observed-development-candidate", "trustBoundary": _TRUST,
              "acceptedCases": [], "openCoverage": {}, "unboundCoverage": {}, "functionalCompletion": False,
              "incrementalValue": "unverified", "candidateEligible": False,
              "checkoutClean": None, "packageReuse": {}, "caseRejections": {}, "errors": []}

    def reject_case(key, *codes):
        reasons = report["caseRejections"].setdefault(key, [])
        reasons.extend(code for code in codes if code not in reasons)
    successor = contract.get("schema") == "yiyuan-accord-development/v5"
    if successor and contract.get("acceptance", {}).get("admission", {}).get("schema") != CURRENT_SCHEMA:
        # Retained v4 case definitions are regression inputs, not the new
        # ordinary-entry/continuity/resource acceptance for the successor.
        # Do not even dispatch an observer that could promote those old cases.
        report["scope"] = "current-v3.3-admission-not-yet-bound"
        report["unboundCoverage"] = {"currentAcceptance": "docs/operations/ACCEPTANCE-v3.3.md"}
        return report
    if successor:
        if errors := admission_contract_errors(contract):
            report["errors"] = errors
            return report
        report["scope"] = "current-v3.3-caller-observed-candidate"
    policy = contract["acceptance"]["admission"]
    envelope_limit = _CURRENT_ENVELOPE_LIMIT if policy["schema"] == CURRENT_SCHEMA else _LIMIT
    cases = {v["id"]: v for v in policy["cases"]}
    scopes = {v["id"]: v for v in policy["scopes"]}
    entry_selection = (_entry_selection(policy, {row["id"]: row["host"]
                       for row in contract["capabilityMap"]["entrySurfaces"]["rows"]},
                       contract["capabilityMap"]["entrySurfaces"].get("modeCatalog"))
                       if policy["schema"] == CURRENT_SCHEMA else None)
    errors = report["errors"]
    case_errors = []
    hosts = {v["id"]: v for v in contract["delivery"]["hostProjections"]}
    admitted, package_reuse, current_applicability, parent_applicability = set(), {}, {}, {}
    recall = {}
    original_bindings = {}
    direct_packages = {}
    criterion_sources = {}
    supplemental, supplemental_rejections = {}, {}
    supplemental_rejection_codes = set()
    if observer is not None:
        try:
            if not callable(observer):
                raise ValueError("caller-selected observer required")
            if not cases:
                raise ValueError("no bound current evidence cases")
            # Keep the verified checkout identity independent of the caller's
            # mapping throughout both observer calls.
            supplied_subject = subject
            subject = evidence_subject(root) if supplied_subject is not None else None
            if subject is None or subject != supplied_subject:
                raise ValueError("subject changed after static checks")
            checked = _strict_json_object(_git(root, "show", f"{subject['revision']}:product/development.json").decode("utf-8"))
            if _json(checked) != _json(contract):
                raise ValueError("static contract does not belong to the bound subject")
            _git(root, "diff", "--quiet", "--no-ext-diff", "--no-textconv", subject["revision"], "--")
            request = {"phase": "observe", "subject": subject, "cases": {
                key: {"case": case, "scope": scopes[case["scope"]], "definitionSha256": _definition(contract, case),
                      "packageSha256": hosts[case["host"]]["packageSha256"]}
                for key, case in cases.items()}}
            # Copy before invoking foreign code; never let it rewrite expected facts.
            observation_started = monotonic()
            data = _strict_json_object(_json(observer(copy.deepcopy(request)), limit=envelope_limit))
            if (not {"records", "reviewBundle"} <= set(data)
                    or set(data) - {"records", "reviewBundle", "currentApplicability", "parentApplicability", "obligationEvidence"}
                    or not isinstance(data["records"], list)):
                raise ValueError("invalid observation envelope")
            ordinary_materials = data.get("currentApplicability", {})
            parent_materials = data.get("parentApplicability", {})
            if any(not isinstance(rows, dict) or not set(rows) <= cases.keys()
                   for rows in (ordinary_materials, parent_materials)) or set(ordinary_materials) & set(parent_materials):
                raise ValueError("invalid current applicability mapping")
            materials = {**ordinary_materials, **parent_materials}
            witnesses = data.get("obligationEvidence", {})
            if (not isinstance(witnesses, dict)
                    or any(not _text(key) for key in witnesses)
                    or witnesses and policy["schema"] != CURRENT_SCHEMA):
                supplemental_rejections["envelope"] = "supplementary-execution-mapping-invalid"
                witnesses = {}
            # Raising the composition ceiling must not enlarge a single source
            # record, current/parent material (including its review), or review.
            for item in [*data["records"], *materials.values(), data["reviewBundle"]]:
                _json(item)
            now = datetime.now(timezone.utc)
            candidate_time = int(_git(root, "show", "-s", "--format=%ct", subject["revision"]).strip())
            prior, package_snapshots, seen, read_blobs = {}, {}, set(), set()
            package_budget = {"calls": 0, "files": 0, "bytes": 0}
            for record in data["records"]:
                if (not isinstance(record, dict) or set(record) != _RECORD_FIELDS
                        or not isinstance(record.get("case"), str) or record["case"] not in cases):
                    errors.append("unknown or malformed evidence record")
                    continue
                key = record["case"]
                if key in seen:
                    admitted.discard(key)
                    reject_case(key, "duplicate-observation")
                    errors.append(f"{key}: duplicate or conflicting observations")
                    continue
                seen.add(key)
                case, bound = cases[key], request["cases"][key]
                try:
                    at = _fresh(record["observedAt"], float("inf"), now)
                    if at is None:
                        raise _CaseRejection("observation-time-invalid")
                    revision = record["evaluatedRevision"]
                    if not isinstance(revision, str) or re.fullmatch(r"[0-9a-f]{40}", revision) is None:
                        raise _CaseRejection("evaluated-revision-invalid")
                    # The exact bound commit is its own ancestor. A matching tree
                    # or package on a different commit still needs both checks.
                    same_commit = revision == subject["revision"]
                    if revision not in prior:
                        if not same_commit:
                            if _git(root, "cat-file", "-t", revision).strip() != b"commit":
                                raise _CaseRejection("evaluated-revision-invalid")
                            _git(root, "merge-base", "--is-ancestor", revision, subject["revision"])
                        original_contract = _strict_json_object(_git(root, "show", f"{revision}:product/development.json").decode("utf-8"))
                        if (original_contract.get("schema") != contract["schema"]
                                or admission_contract_errors(original_contract, historical=True)):
                            raise _CaseRejection("evaluated-admission-invalid")
                        prior[revision] = original_contract
                    original = next((v for v in prior[revision]["acceptance"]["admission"]["cases"] if v["id"] == key), None)
                    if original is None:
                        raise _CaseRejection("case-not-prebound")
                    original_hosts = {v["id"]: v for v in prior[revision]["delivery"]["hostProjections"]}
                    original_host = original_hosts[original["host"]]
                    current_host = hosts[case["host"]]
                    original_package = projection_package(original_host)
                    current_package = projection_package(current_host)
                    original_snapshot = _assessment_package_snapshot(
                        root, revision, original_package, package_budget, package_snapshots)
                    current_snapshot = _assessment_package_snapshot(
                        root, subject["revision"], current_package, package_budget, package_snapshots)
                    checks = {
                        "record-definition": record["definitionSha256"] == _definition(prior[revision], original),
                        "reuse-definition": _reuse_definition(prior[revision], original) == _reuse_definition(contract, case),
                        "record-declared-package": record["packageSha256"] == original_host["packageSha256"],
                        "record-actual-package": record["packageSha256"] == original_snapshot["sha256"],
                        "current-actual-package": bound["packageSha256"] == current_snapshot["sha256"],
                    }
                    reuse_issues = []
                    if key in materials and not checks["reuse-definition"]:
                        reuse_issues.append("reuse-definition-mismatch")
                        checks.pop("reuse-definition")
                    if not all(checks.values()):
                        raise _CaseRejection(*(f"{name}-mismatch" for name, valid in checks.items() if not valid))
                    package_files = _sparse_package_files(contract, case)
                    review_files = _CURRENT_REVIEW_FILES if policy["schema"] == CURRENT_SCHEMA else set()
                    for reason in _dependency_changes(root, case, revision, original_snapshot, current_snapshot,
                                                      package_files, current_host, review_files):
                        if key not in materials:
                            raise _CaseRejection(reason)
                        reuse_issues.append(reason)
                    if _requires_reuse_record(package_files, record["packageSha256"],
                                              bound["packageSha256"], reuse_issues):
                        package_reuse[key] = _package_reuse(
                            revision, record["packageSha256"], subject["revision"], bound["packageSha256"],
                            package_files)
                    _read_oracle_files(root, case["oracleFiles"], revision, subject["revision"],
                                       review_files, read_blobs)
                    committed = candidate_time if same_commit else int(
                        _git(root, "show", "-s", "--format=%ct", revision).strip())
                    if at.timestamp() < committed:
                        raise _CaseRejection("observation-predates-candidate")
                    if not _execution_id(record["episodeId"]) or not all(_text(record[k]) for k in ("sourceRef", "observerId")):
                        raise _CaseRejection("provenance-missing")
                    facts = record["facts"]
                    if not isinstance(facts, dict) or set(facts) != set(case["expected"]):
                        raise _CaseRejection("facet-shape-invalid")
                    for facet, actual in facts.items():
                        fields = {"episodeId", "value"}
                        with_recall = facet == "poststate" and _requires_recall(case)
                        if with_recall:
                            fields.add("recallEvidence")
                        if (not isinstance(actual, dict) or set(actual) != fields
                                or actual["episodeId"] != record["episodeId"]):
                            raise _CaseRejection("facet-episode-mismatch")
                        if with_recall:
                            proof = actual["recallEvidence"]
                            _recall_summary(proof, key, record["episodeId"])
                            original_bindings[key] = {"episodeId": record["episodeId"], "recordSha256": _hash(record)}
                            recall[key] = {"host": case["host"], "entry": case["entry"],
                                           "recordSha256": original_bindings[key]["recordSha256"], "evidenceSha256": _hash(proof),
                                           "trace": proof}
                    # Only attributable consequences can leave independent claims intact.
                    unmet = []
                    if (policy["schema"] != CURRENT_SCHEMA
                            and _fresh(record["observedAt"], case["maxAgeSeconds"], now) is None):
                        unmet.append("observation-expired")
                    conditions = (original if key in parent_materials else case)["conditions"]
                    if _json(record["conditions"]) != _json(conditions):
                        unmet.append("execution-conditions-mismatch")
                    if not _episode_matches(conditions, record["episodeId"]):
                        unmet.append("execution-episode-mismatch")
                    if any(_json(facts[k]["value"]) != _json(v) for k, v in case["expected"].items()):
                        unmet.append("consequence-mismatch")
                    if unmet:
                        reject_case(key, *unmet)
                        case_errors.append(f"{key}: freshness, conditions or consequence not admitted")
                    else:
                        if key in materials:
                            destination = parent_applicability if key in parent_materials else current_applicability
                            destination[key] = _current_impact(
                                root, materials[key], record, prior[revision], original, contract, case,
                                subject, (original_snapshot, current_snapshot),
                                (original_package, current_package), package_budget, now, candidate_time,
                                parent=key in parent_materials, entry_selection=entry_selection)
                            destination[key]["reconciledReasons"] = reuse_issues
                        elif _binds_direct_package(contract, case):
                            # Keep the observation's identity even when no comparison
                            # is due. The comparison itself cannot prove its necessity.
                            direct_packages[key] = {"evaluatedRevision": revision,
                                                    "evaluatedPackageSha256": record["packageSha256"]}
                        admitted.add(key)
                except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError, StopIteration) as error:
                    reject_case(key, *(error.codes if isinstance(error, _CaseRejection) else ("source-evidence-unavailable",)))
                    errors.append(f"{key}: source, identity, freshness, conditions or consequence not admitted")
            if not set(materials) <= seen:
                raise ValueError("current applicability has no original record")
            deliveries = {}
            for key in sorted(admitted & recall.keys()):
                receipt = recall[key]["trace"]["decision"]["eventSha256"]
                deliveries.setdefault(receipt, []).append(key)
            for members in deliveries.values():
                if len(members) > 1:
                    for key in members:
                        admitted.remove(key)
                        reject_case(key, "recall-decision-reused")
                        case_errors.append(f"{key}: reused decision cannot prove independent execution")
            if witnesses:
                from .obligation_evidence import evaluate as evaluate_obligation_evidence
                records_by_case = {row["case"]: row for row in data["records"]
                                   if isinstance(row, dict) and isinstance(row.get("case"), str)}
                for witness_id, witness in witnesses.items():
                    try:
                        _json(witness)
                        result = evaluate_obligation_evidence(root, witness, contract, cases, records_by_case,
                            admitted, subject, package_budget, now, candidate_time,
                            base_materials=materials, package_snapshots=package_snapshots)
                        if "baseCase" in result:
                            base_key = result["baseCase"]
                            base_row = records_by_case[base_key]
                            original_bindings[base_key] = {"episodeId": base_row["episodeId"],
                                                           "recordSha256": _hash(base_row)}
                        supplemental[witness_id] = result
                    except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError, StopIteration) as error:
                        supplemental_rejections[witness_id] = "supplementary-execution-unsupported"
                        if isinstance(error, _CaseRejection):
                            supplemental_rejection_codes.update(code for code in error.codes
                                if isinstance(code, str) and code in {
                                    "supplementary-base-case-not-admitted",
                                    "supplementary-self-or-later-source",
                                    "continuity-duplicate-business-input",
                                    "continuity-dispatch-mismatch",
                                    "continuity-receiver-mismatch",
                                    "continuity-output-reuses-source-event",
                                    "continuity-receiver-input-missing",
                                    "continuity-output-reuses-input",
                                    "source-analysis-reference-kind-mismatch",
                                    "current-observation-reference-kind-mismatch"})
                # Build conflict groups only after independent validation. Every
                # valid member participates, including bridges between groups;
                # malformed witnesses cannot taint otherwise valid evidence.
                groups = {}
                for witness_id, result in supplemental.items():
                    execution = witnesses[witness_id]["execution"]
                    keys = [("obligation", oid) for oid in result["supportedObligations"]]
                    keys.append(("operation", execution["episodeId"], execution["operationId"]))
                    for group in keys:
                        groups.setdefault(group, set()).add(witness_id)
                conflicts = {witness_id for members in groups.values() if len(members) > 1
                             for witness_id in members}
                for witness_id in conflicts:
                    supplemental.pop(witness_id)
                    supplemental_rejections[witness_id] = "duplicate-or-conflicting-execution"
            review = data["reviewBundle"]
            if review_bundle is not None and _json(review_bundle) != _json(review):
                errors.append("review input differs from the observer-checked bundle")
            review_result = evaluate_review_bundle(review, subject["revision"], subject["tree"],
                                                   policy=policy["reviewPolicy"])
            errors.extend("independent review: " + error for error in review_result["errors"])
            if review_result["decision"] == "pass" and any(
                    (at := _fresh(v["reviewedAt"], contract["acceptance"]["admission"]["reviewMaxAgeSeconds"], now)) is None
                    or at.timestamp() < candidate_time
                    for v in review["reviews"]):
                errors.append("independent review predates its subject, is future-dated or expired")
            observation_hash = _hash(data, limit=envelope_limit)
            recheck = _strict_json_object(_json(observer(copy.deepcopy({
                **request, "phase": "recheck", "observationSha256": observation_hash,
            })), limit=envelope_limit))
            recheck_fields = {"subject", "conditions", "observationSha256"}
            for name, rows in (("currentApplicability", ordinary_materials), ("parentApplicability", parent_materials)):
                if rows:
                    recheck_fields.add(name)
            if witnesses:
                recheck_fields.add("obligationEvidence")
            elif "obligationEvidence" in data and "obligationEvidence" in recheck:
                recheck_fields.add("obligationEvidence")
            # A recheck may confirm only observed witnesses. An unsolicited
            # return blocks candidate eligibility without erasing valid work.
            if policy["schema"] == CURRENT_SCHEMA and (witnesses or "obligationEvidence" in recheck):
                checked_witnesses = recheck.get("obligationEvidence")
                if not isinstance(checked_witnesses, dict):
                    checked_witnesses = {}
                if "obligationEvidence" not in data or checked_witnesses.keys() - witnesses.keys():
                    recheck_fields.add("obligationEvidence")
                    case_errors.append("unexpected supplementary execution recheck")
                for witness_id, result in list(supplemental.items()):
                    expected = {field: result[field] for field in ("evidenceSha256", "current")}
                    try:
                        receipt = _json(checked_witnesses.get(witness_id))
                    except ValueError:
                        receipt = None  # The per-item limit applies to this receipt alone.
                    if receipt != _json(expected):
                        supplemental.pop(witness_id)
                        supplemental_rejections[witness_id] = "supplementary-execution-changed"
                # Keep legacy recheck shape checks separate from optional data.
                recheck.setdefault("obligationEvidence", {})
            if (set(recheck) != recheck_fields
                    or recheck["subject"] != subject or recheck["observationSha256"] != observation_hash
                    or not isinstance(recheck["conditions"], dict)):
                raise ValueError("invalid observer recheck")
            for name, rows in (("currentApplicability", ordinary_materials), ("parentApplicability", parent_materials)):
                if rows and (not isinstance(recheck[name], dict) or set(recheck[name]) != set(rows)):
                    raise ValueError("invalid current applicability recheck")
                if rows:
                    for item in recheck[name].values():
                        _json(item)
            for item in recheck["conditions"].values():
                _json(item)
            applicable = {**current_applicability, **parent_applicability}
            for key in list(admitted):
                if key in applicable:
                    fields = ("evidenceSha256", "current", "conditionBindings") + ((
                        "predicateBindings", "roles", "relationships") if key in parent_applicability else ())
                    if "contemporary" in applicable[key]:
                        fields += ("contemporary",)
                    expected = {field: applicable[key][field] for field in fields}
                    name = "parentApplicability" if key in parent_applicability else "currentApplicability"
                    if _json(recheck[name][key]) != _json(expected):
                        admitted.remove(key)
                        reject_case(key, "current-applicability-changed")
                        case_errors.append(f"{key}: current applicability changed or unavailable")
                        continue
                if _json(recheck["conditions"].get(key)) != _json(cases[key]["conditions"]):
                    admitted.remove(key)
                    reject_case(key, "current-conditions-changed")
                    case_errors.append(f"{key}: current conditions changed or unavailable")
            # Criterion reads belong to the same observe-through-final-check
            # window as the other source reads, before the final subject guards.
            if policy["schema"] == CURRENT_SCHEMA:
                criterion_documents = {}
                for requirement in policy["acceptanceRequirements"]:
                    for obligation in requirement.get("outcomeObligations", []):
                        source_key = (obligation["source"]["path"], obligation["source"]["anchor"])
                        if source_key in criterion_sources:
                            continue
                        sources, _, independent = obligation_sources(cases, admitted, obligation, applicable, supplemental)
                        if not sources and not independent:
                            continue
                        try:
                            locator = f"{subject['revision']}:{source_key[0]}"
                            # Reuse only successful immutable reads within this assessment.
                            # Failed reads and each anchor's verdict remain independent.
                            if locator not in criterion_documents:
                                criterion_documents[locator] = _git(root, "show", locator).decode("utf-8")
                            source = criterion_documents[locator]
                            # Identity only; source interpretation remains a review duty.
                            criterion_sources[source_key] = re.search(
                                r"(?<![A-Za-z0-9_-])" + re.escape(source_key[1]) + r"(?![A-Za-z0-9_-])", source) is not None
                        except (OSError, subprocess.SubprocessError, ValueError, UnicodeError):
                            criterion_sources[source_key] = False
            if evidence_subject(root) != subject or supplied_subject != subject:
                raise ValueError("subject changed during observation")
            _git(root, "diff", "--quiet", "--no-ext-diff", "--no-textconv", subject["revision"], "--")
            report["checkoutClean"] = clean_git_checkout(root)
            if not report["checkoutClean"] or evidence_subject(root) != subject:
                raise ValueError("subject or checkout changed before final qualification")
            final_now = datetime.now(timezone.utc)
            observation_elapsed = monotonic() - observation_started
            for record in data["records"]:
                if isinstance(record, dict) and record.get("case") in admitted:
                    key = record["case"]
                    current = policy["schema"] == CURRENT_SCHEMA
                    expired = (not 0 <= observation_elapsed < cases[key]["maxAgeSeconds"] if current
                               else _fresh(record["observedAt"], cases[key]["maxAgeSeconds"], final_now) is None)
                    if expired:
                        admitted.remove(key)
                        reason = "current-applicability-expired" if current else "observation-expired"
                        reject_case(key, reason)
                        case_errors.append(f"{key}: {reason} before final qualification")
            if review_result["decision"] == "pass" and any(
                    _fresh(v["reviewedAt"], contract["acceptance"]["admission"]["reviewMaxAgeSeconds"], final_now) is None
                    for v in review["reviews"]):
                errors.append("independent review expired before final qualification")
            for key in list(admitted & applicable.keys()):
                if any(_fresh(row["reviewedAt"], policy["reviewMaxAgeSeconds"], final_now) is None
                       for row in materials[key]["reviewBundle"]["reviews"]):
                    admitted.remove(key)
                    reject_case(key, "current-impact-review-expired")
                    case_errors.append(f"{key}: impact review expired before final qualification")
            for witness_id, result in list(supplemental.items()):
                independent = _independent_obligation(result)
                base = result.get("baseCase")
                limit = result["current"]["maxAgeSeconds"] if independent else cases[base]["maxAgeSeconds"]
                if ((not independent and base not in admitted)
                        or not 0 <= observation_elapsed < limit
                        or (independent and _fresh(result["current"]["observedAt"], limit, final_now) is None)
                        or any(_fresh(row["reviewedAt"], policy["reviewMaxAgeSeconds"], final_now) is None
                               for row in witnesses[witness_id]["reviewBundle"]["reviews"])):
                    supplemental.pop(witness_id)
                    supplemental_rejections[witness_id] = "supplementary-final-qualification-failed"
            if errors:
                # A dedicated impact review cannot replace the ordinary current
                # candidate review or rescue another failed source/identity guard.
                for key in list(admitted & applicable.keys()):
                    admitted.remove(key)
                    reject_case(key, "current-candidate-review-or-source-invalid")
                supplemental.clear()
        except Exception:
            # External exception text may contain private source data or credentials.
            errors.append("evidence observer unavailable, invalid or subject changed")
            admitted.clear()
            supplemental.clear()
    if entry_selection is not None and not entry_selection["final"]:
        for key in sorted(admitted & entry_selection["caseIds"]):
            admitted.remove(key)
            reject_case(key, "entry-selection-pending")
    if entry_selection is not None:
        report["entrySelection"] = _entry_selection_report(entry_selection)
    report["acceptedCases"] = sorted(admitted)
    if admitted & recall.keys():
        report["recallEvidence"] = {k: recall[k] for k in sorted(admitted & recall.keys())}
    if successor and len(hosts) > 1:
        report["caseBindings"] = case_bindings(
            cases, admitted, {host: row["packageSha256"] for host, row in hosts.items()})
    supplemental = {key: value for key, value in supplemental.items()
        if (value.get("baseCase") in admitted or (_independent_obligation(value)
            and (entry_selection is None or value["entry"] in entry_selection["selected"])))}
    if "caseBindings" in report:
        for key in admitted & direct_packages.keys():
            report["caseBindings"][key].update(direct_packages[key])
        # Only retained evidence can require an extra identity on both views.
        bases = {row["baseCase"] for row in supplemental.values() if "baseCase" in row}
        for key in admitted & (bases | recall.keys()):
            report["caseBindings"][key].update(original_bindings[key])
    if supplemental:
        report["obligationEvidence"] = supplemental
    if supplemental_rejections:
        report["obligationEvidenceRejections"] = supplemental_rejections
    if supplemental_rejection_codes:
        report["obligationEvidenceRejectionCodes"] = sorted(supplemental_rejection_codes)
    if current_applicability:
        report["currentApplicability"] = {key: current_applicability[key]
                                          for key in sorted(admitted & current_applicability.keys())}
    if parent_applicability:
        report["currentParentApplicability"] = {key: parent_applicability[key]
            for key in sorted(admitted & parent_applicability.keys())}
    report["packageReuse"] = {key: package_reuse[key] for key in sorted(admitted & set(package_reuse))}
    missing_obligations, obligation_reasons = {}, {}
    if policy["schema"] == CURRENT_SCHEMA:
        # Accepted records have already passed independent observe/recheck,
        # exact expected-fact matching, condition and source identity guards.
        # Only a source-bound true consequence in that same scope/claim can
        # discharge an obligation. A generic healthy/no-action contribution
        # remains admitted without standing in for an unobserved capability.
        derived_cases = {**current_applicability, **parent_applicability}
        contradicted = {oid for key in admitted for oid in derived_cases.get(key, {}).get("contradictedOutcomes", [])}
        for requirement in policy["acceptanceRequirements"]:
            if "outcomeObligations" not in requirement:
                continue
            missing_obligations[requirement["id"]] = []
            obligation_reasons[requirement["id"]] = {}
            for obligation in requirement["outcomeObligations"]:
                source_cases, candidates, independent = obligation_sources(
                    cases, admitted, obligation, derived_cases, supplemental)
                source_key = (obligation["source"]["path"], obligation["source"]["anchor"])
                current_conflict = obligation["id"] in contradicted
                supported = (not current_conflict and (bool(source_cases) or independent)
                             and criterion_sources.get(source_key, False))
                if not supported:
                    missing_obligations[requirement["id"]].append(obligation["id"])
                    reason = ("current-consequence-contradicted" if current_conflict else
                              "consequence-unobserved" if not candidates and not independent else
                              "criterion-not-in-case-oracle" if not source_cases and not independent else "criterion-anchor-unavailable")
                    obligation_reasons[requirement["id"]][obligation["id"]] = reason
    global_errors = bool(errors)
    coverage, completed, bound = _scope_coverage(contract, cases, admitted, missing_obligations,
                                                 global_errors=global_errors)
    report.update(coverage)
    if policy["schema"] == CURRENT_SCHEMA:
        declaration_summary = _case_binding_summary(contract, policy)
        if "scenarioDutyGaps" in declaration_summary:
            # A missing case link blocks an overall claim, not unrelated receipts.
            report["scenarioDutyGaps"] = declaration_summary["scenarioDutyGaps"]
            if report["scenarioDutyGaps"]:
                completed["function"] = False
    report["functionalCompletion"] = completed["function"]
    if any(missing_obligations.values()):
        report["functionalCompletion"] = False
    report["incrementalValue"] = "supported-for-bound-cases" if completed["incremental-value"] else "unverified"
    report["impactAssessment"] = "complete-for-bound-scopes" if completed.get("impact-assessment") else "unverified"
    errors.extend(case_errors)
    required_claims = {claim for claim, ids in policy["requiredCoverage"].items() if ids}
    report["candidateEligible"] = (not errors and all(completed[claim] for claim in required_claims) and len(admitted) == len(cases)
                                   and not any(v for row in report["productCoverage"].values() for v in row.values()))
    if policy["schema"] == CURRENT_SCHEMA:
        report["acceptanceRequirements"] = {}
        for requirement in policy["acceptanceRequirements"]:
            missing = {}
            obligation_gaps = {(row["claim"], row["scope"])
                for row in requirement.get("outcomeObligations", [])
                if row["id"] in missing_obligations.get(requirement["id"], [])}
            for claim, ids in requirement["requiredCoverage"].items():
                missing[claim] = [scope_id for scope_id in ids if scope_id not in bound[claim]
                    or not _scope_cases_covered(cases, admitted, scope_id, claim, report)
                    or (claim, scope_id) in obligation_gaps]
            report["acceptanceRequirements"][requirement["id"]] = {
                "complete": not global_errors and not any(missing.values()), "missingScopes": missing}
            if requirement["id"] in missing_obligations:
                row = report["acceptanceRequirements"][requirement["id"]]
                row["missingObligations"] = sorted(missing_obligations[requirement["id"]])
                row["missingObligationReasons"] = obligation_reasons[requirement["id"]]
                row["complete"] &= not row["missingObligations"]
        requirements = report["acceptanceRequirements"]
        requirements["A08"]["blockedBy"] = _integration_blockers(requirements)
        # A08 joins the host-level relationships. A missing pair does not
        # identify a single faulty scope or invalidate independent results.
        requirements["A08"]["complete"] &= not (requirements["A08"]["blockedBy"]
                                              or report.get("scenarioDutyGaps"))
        report["caseBindingGaps"] = declaration_summary["caseBindingGaps"]
        report["progress"] = _acceptance_progress(policy, requirements, declaration_summary, admitted, bound,
                                                  global_errors=global_errors)
    return report


def _scope_coverage(contract, cases, admitted, missing_obligations, *, global_errors=False):
    """Project gaps by scope and claim from admitted cases and requirement-specific outcomes."""
    policy = contract["acceptance"]["admission"]
    scopes = {v["id"]: v for v in policy["scopes"]}
    report = {"openCoverage": {}}
    required = {
        "duties": {v["id"] for v in contract["acceptance"]["duties"]},
        "qualityAxes": {v["id"] for v in contract["systemOptimization"]["qualityAxes"]},
        # The inventory names possible conditions; required scopes activate them.
        # Keep this axis so each scope still requires its selected case evidence.
        "scenarios": set(),
    }
    bound = {claim: {key for key in ids if key in scopes and claim in scopes[key]["claims"]}
             for claim, ids in policy["requiredCoverage"].items()}
    report["unboundCoverage"] = {claim: sorted(set(ids) - bound[claim])
                                 for claim, ids in policy["requiredCoverage"].items()}
    completed = {claim: bool(bound[claim]) and not report["unboundCoverage"][claim] and not global_errors
                 for claim in bound}
    # A08 integration requires one complete episode, not a union of unrelated
    # successes. Case admission already checks all facets against its episode.
    joint_scopes = _joint_scopes(policy) if policy["schema"] == CURRENT_SCHEMA else set()
    if policy["schema"] == CURRENT_SCHEMA:
        report["unjoinedCoverage"] = {"function": []}
    report["productCoverage"] = {}
    required_hosts = policy["requiredHosts"] if policy["schema"] == CURRENT_SCHEMA else (
        row["id"] for row in contract["delivery"]["hostProjections"])
    for host in required_hosts:
        selected = [scopes[key] for key in set().union(*bound.values()) if scopes[key]["host"] == host]
        report["productCoverage"][host] = {
            k: sorted(values - {v for scope in selected for v in scope[k]}) for k, values in required.items()}
        for claim in ("function", "package-lifecycle") + (("impact-assessment",) if policy["schema"] in {IMPACT_SCHEMA, CURRENT_SCHEMA} else ()):
            completed[claim] &= any(scopes[key]["host"] == host for key in bound[claim])
    for scope_id, scope in scopes.items():
        row = {"host": scope["host"], "entry": scope["entry"],
               "conditions": copy.deepcopy(scope["conditions"]), "claims": {}}
        if "subjectEntries" in scope:
            row["subjectEntries"] = copy.deepcopy(scope["subjectEntries"])
        report["openCoverage"][scope_id] = row
        for claim in scope["claims"]:
            relevant = _scope_cases(cases, scope_id, claim)
            covered = {k: set() for k in required}
            for key in admitted & relevant:
                for field in covered:
                    covered[field].update(cases[key][field])
            missing = {k: sorted(set(scope[k]) - values) for k, values in covered.items()}
            row["claims"][claim] = missing
            if scope_id in bound[claim]:
                completed[claim] &= bool(relevant) and relevant <= admitted and not any(missing.values())
            if claim == "function" and scope_id in joint_scopes:
                if not any(all(set(scope[field]) <= set(cases[key][field]) for field in required)
                           for key in admitted & relevant):
                    report["unjoinedCoverage"][claim].append(scope_id)
                    completed[claim] = False
    if policy["schema"] == CURRENT_SCHEMA:
        for requirement in policy["acceptanceRequirements"]:
            missing = missing_obligations.get(requirement["id"], [])
            for obligation in requirement.get("outcomeObligations", []):
                scope_id, claim = obligation["scope"], obligation["claim"]
                coverage = report["openCoverage"][scope_id]["claims"][claim]
                coverage.setdefault("outcomeObligations", [])
                if obligation["id"] in missing:
                    coverage["outcomeObligations"].append(obligation["id"])
                    completed[claim] = False
        for row in report["openCoverage"].values():
            for coverage in row["claims"].values():
                if "outcomeObligations" in coverage:
                    coverage["outcomeObligations"].sort()
    return report, completed, bound


def _acceptance_progress(policy, requirements, declaration_summary, admitted, bound, *, global_errors=False):
    # Derived counts and coverage expose remaining work without adding a gate.
    required_pairs = {(claim, scope) for claim, ids in policy["requiredCoverage"].items() for scope in ids}
    missing_pairs = {(claim, scope) for row in requirements.values()
                     for claim, ids in row["missingScopes"].items() for scope in ids}
    defined_pairs = {(claim, scope) for claim, ids in bound.items() for scope in ids}
    verified_pairs = required_pairs - missing_pairs if not global_errors else set()
    return {
        "scope": "acceptance-evidence-coverage-not-effort-or-implementation-completion",
        "requirementsTotal": len(requirements),
        "requirementsComplete": sum(bool(row["complete"]) for row in requirements.values()),
        "coverageTotal": len(required_pairs),
        "coverageDefined": len(required_pairs & defined_pairs),
        "coverageVerified": len(verified_pairs),
        "coverageScorePercent": round(100 * len(verified_pairs) / len(required_pairs), 2) if required_pairs else None,
        "coverageUnbound": len(required_pairs - defined_pairs),
        "coverageDefinedButUnverified": len((required_pairs & defined_pairs) - verified_pairs),
        "coverageWithoutCases": declaration_summary["coverageWithoutCases"],
        "coverageWithCaseBindingGaps": declaration_summary["coverageWithCaseBindingGaps"],
        "casesDefined": declaration_summary["casesDefined"],
        "casesAccepted": len(admitted),
    }
