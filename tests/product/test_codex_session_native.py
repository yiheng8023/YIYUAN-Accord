"""Bounded fixed-response Codex App Server integration for codex-session.cjs."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import sqlite3
import stat
import sys
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.inspect_native_resources import read_native_resource_records
from scripts.observe_codex_entry import digest, read_regular, save
from scripts.observe_codex_lifecycle import (
    _App, _Fixture, _argv, _codex_version, _ordinary_dir, _owned_environment,
    _record_released, _regular_file, _tree_hashes,
)
from tests.product.test_carrier_handoff import proposal_fixture_item, runtime_source_files


SCHEMA = "accord-codex-session-native-evidence/v1"
PROVIDER_REQUESTS = 11
COLD_PROVIDER_REQUESTS = 2
SOURCE_PROVIDER_REQUESTS = 2
TRANSFER_PROVIDER_REQUESTS = 5
FORECAST_VARIANTS = ("room", "equal", "over", "transfer")
SOURCE_FILES = (
    "tests/product/test_codex_session_native.py",
    "tests/product/codex_session_native.cjs",
    "tests/product/test_carrier_handoff.py",
    "scripts/observe_codex_lifecycle.py",
    "scripts/observe_codex_entry.py",
    "scripts/codex_rpc.py",
    "scripts/inspect_native_resources.py",
    "runtime/codex-session.cjs",
    "runtime/carrier-handoff.cjs",
    "plugins/yiyuan-accord-codex/runtime/carrier-handoff.cjs",
    "runtime/codex-connection.cjs",
    "runtime/carrier-recorder.cjs",
    "plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs",
    "runtime/task-checkpoint.cjs",
    "runtime/codex-context.cjs",
    "plugins/yiyuan-accord-codex/runtime/codex-context.cjs",
)
HOT_TOOL_SEQUENCES = {
    10: {1: "accord_request_handoff", 3: "accord_inspect_context",
         4: "accord_request_handoff", 7: "accord_request_handoff"},
    11: {1: "accord_request_handoff", 2: "accord_inspect_context",
         4: "accord_inspect_context", 5: "accord_request_handoff", 8: "accord_request_handoff"},
}
TOOL_SEQUENCE = HOT_TOOL_SEQUENCES[PROVIDER_REQUESTS]
TURN_COUNTS = (1, 3, 2)


def _sha(path: Path) -> str:
    return hashlib.sha256(read_regular(path, 1024 * 1024 * 1024)).hexdigest()


def _fresh_root(value) -> Path:
    root = Path(value).absolute()
    parent = root.parent
    if root.exists() or not parent.is_dir() or parent.resolve(strict=True) != parent or parent.is_symlink():
        raise ValueError("evidence must be a fresh root with an ordinary parent")
    return root


def _restore_roots(evidence_value, prior_value=None):
    root = _fresh_root(evidence_value)
    if prior_value is None:
        return root, None
    prior = _ordinary_dir(Path(prior_value).absolute())
    candidate = root.resolve(strict=False)
    prior_resolved = prior.resolve(strict=True)
    if (candidate == prior_resolved or prior_resolved in candidate.parents
            or candidate in prior_resolved.parents):
        raise ValueError("restore evidence root and prior root must not be nested")
    return root, prior


def _file_observation(path: Path) -> dict:
    if not path.exists():
        return {"path": str(path), "present": False}
    path = _regular_file(path)
    info = path.stat()
    return {"path": str(path), "present": True, "sha256": digest(path),
            "size": info.st_size, "mode": stat.S_IMODE(info.st_mode)}


def _recorded_relative(value, manifest: dict):
    pure = (PureWindowsPath if manifest.get("resourceController") == "windows-job-object"
            else PurePosixPath)
    recorded_root = pure(manifest.get("evidence", ""))
    candidate = pure(value)
    if not recorded_root.is_absolute() or not candidate.is_absolute():
        raise ValueError("recorded native path is not absolute")
    if ".." in recorded_root.parts or ".." in candidate.parts:
        raise ValueError("recorded native path contains parent traversal")
    if pure is PureWindowsPath:
        def ordinary(path):
            drive = path.drive
            if drive.startswith("\\\\.\\"):
                raise ValueError("recorded native device path is unsupported")
            if drive.startswith("\\\\?\\"):
                suffix = drive[4:]
                if suffix.lower().startswith("unc\\"):
                    drive = "\\\\" + suffix[4:]
                elif len(suffix) == 2 and suffix[0].isascii() and suffix[0].isalpha() and suffix[1] == ":":
                    drive = suffix
                else:
                    raise ValueError("recorded native device namespace is unsupported")
                path = PureWindowsPath(drive + "\\", *path.parts[1:])
            return path
        recorded_root, candidate = ordinary(recorded_root), ordinary(candidate)
    try:
        relative = candidate.relative_to(recorded_root)
    except ValueError:
        raise ValueError("recorded native path is outside its evidence root") from None
    if not relative.parts:
        raise ValueError("recorded native path must name an evidence child")
    return relative.parts


def _portable_path(root: Path, recorded, manifest: dict) -> Path:
    return root.joinpath(*_recorded_relative(recorded, manifest))


def _retained_session_path(root: Path, recorded, manifest: dict) -> Path:
    relative = _recorded_relative(recorded, manifest)
    if relative[:2] != ("home", "sessions") or len(relative) < 3:
        raise ValueError("recorded native session path is outside home/sessions")
    return root.joinpath("retained", "native-sessions", *relative[2:])


def _shared_config_observation() -> dict:
    configured = os.environ.get("CODEX_HOME")
    root = Path(configured) if configured else Path.home() / ".codex"
    return _file_observation(root / "config.toml")


def _source_hashes(root=ROOT) -> dict:
    return {name: _sha(Path(root) / name) for name in runtime_source_files(root, SOURCE_FILES)}


def _input_inventory(root: Path) -> dict:
    root = _ordinary_dir(root)
    inventory = {}
    def visit(directory: Path):
        with os.scandir(directory) as entries:
            for entry in entries:
                path_value = Path(entry.path)
                info = path_value.lstat()
                relative = path_value.relative_to(root).as_posix()
                reparse = bool(getattr(info, "st_file_attributes", 0) & 0x400)
                if entry.is_symlink():
                    inventory[relative] = {"type": "symlink", "target": os.readlink(entry.path)}
                elif reparse:
                    try:
                        target = os.readlink(entry.path)
                    except OSError:
                        target = None
                    inventory[relative] = {"type": "reparse", "target": target,
                                           "attributes": getattr(info, "st_file_attributes", 0)}
                elif stat.S_ISDIR(info.st_mode):
                    inventory[relative] = {"type": "directory", "mode": stat.S_IMODE(info.st_mode)}
                    visit(path_value)
                elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                    inventory[relative] = {"type": "file", "sha256": digest(path_value),
                                           "size": info.st_size, "mode": stat.S_IMODE(info.st_mode)}
                else:
                    inventory[relative] = {"type": "other", "mode": info.st_mode,
                                           "links": info.st_nlink}
    visit(root)
    return inventory


def _snapshot_sources(evidence: Path, hashes: dict) -> Path:
    snapshot = evidence / "retained" / "executed-sources"
    snapshot.mkdir()
    for name, expected in hashes.items():
        source, destination = ROOT / name, snapshot / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        if _sha(source) != expected or _sha(destination) != expected:
            raise ValueError("execution source changed during freeze: " + name)
    return snapshot


def _preserve_native_sessions(root: Path, resource: dict | None, manifest: dict) -> dict:
    if not isinstance(resource, dict) or not _record_released(resource, manifest):
        return {"preserved": False, "reason": "writer-release-unconfirmed"}
    source = root / "home/sessions"
    if not source.exists():
        return {"preserved": False, "reason": "native-sessions-absent"}
    before = _tree_hashes(source)
    destination = root / "retained/native-sessions"
    shutil.copytree(source, destination)
    source_after, retained = _tree_hashes(source), _tree_hashes(destination)
    if source_after != before or retained != before:
        raise RuntimeError("native session history changed during retention")
    save(root / "retained/native-sessions-sha256.json", retained)
    return {"preserved": True, "files": len(retained), "hashes": retained}


def fixed_provider_item(body, ordinal):
    if not 1 <= ordinal <= PROVIDER_REQUESTS:
        raise ValueError("provider request ordinal exceeds fixed sequence")
    tool = TOOL_SEQUENCE.get(ordinal)
    if tool is None:
        return None
    state = {"next": True, "contextRemaining": 1 if tool == "accord_inspect_context" else 0}
    item = proposal_fixture_item(body, ordinal, state)
    if item is None:
        raise ValueError("fixed dynamic tool is unavailable in provider request")
    return item


def cold_provider_item(body, ordinal):
    if not 1 <= ordinal <= COLD_PROVIDER_REQUESTS:
        raise ValueError("cold provider request ordinal exceeds fixed sequence")
    if ordinal == 2:
        return None
    item = proposal_fixture_item(body, ordinal, {"next": True, "contextRemaining": 1})
    if item is None or _provider_tool(item) != "accord_inspect_context":
        raise ValueError("restored context tool is unavailable in provider request")
    return item


def source_provider_item(body, ordinal):
    return cold_provider_item(body, ordinal)


def transfer_provider_item(body, ordinal):
    if not 1 <= ordinal <= TRANSFER_PROVIDER_REQUESTS:
        raise ValueError("forecast transfer exceeds fixed sequence")
    return source_provider_item(body, ordinal) if ordinal <= SOURCE_PROVIDER_REQUESTS else None


def _read_json(path: Path, limit=8 * 1024 * 1024):
    return json.loads(read_regular(path, limit))


def _json_lines(path: Path, limit=32 * 1024 * 1024):
    data = read_regular(path, limit).decode("utf-8")
    return [json.loads(line) for line in data.splitlines() if line]


def _provider_tool(item: dict):
    if item.get("type") == "function_call":
        return item.get("name")
    if item.get("type") == "custom_tool_call" and item.get("namespace") == "functions":
        source = item.get("input", "")
        for name in ("accord_request_handoff", "accord_inspect_context"):
            if name in source:
                return name
    return None


def _rpc_id(value):
    if type(value) not in (str, int):
        raise ValueError("native RPC id is not a string or integer")
    return (type(value).__name__, value)


def _bound_hot_sequence(manifest, snapshot):
    # Select the original fixture before checking results; never fall back to
    # the old scenario because the new source-context check failed.
    count = manifest.get("providerRequests")
    if type(count) is not int or count not in HOT_TOOL_SEQUENCES:
        raise ValueError("unknown native hot fixture sequence")
    source = read_regular(snapshot / "tests/product/test_codex_session_native.py", 1024 * 1024)
    tree = ast.parse(source.decode("utf-8"))
    values = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
              and any(isinstance(target, ast.Name) and target.id == "PROVIDER_REQUESTS"
                      for target in node.targets)]
    if len(values) != 1 or type(values[0]) is not int or values[0] != count:
        raise ValueError("native hot fixture sequence differs from frozen source")
    return count, HOT_TOOL_SEQUENCES[count]


def _inspect_queued_source_context(provider_rows, proposal, context, transfer_id):
    """Bind the new source query to the queued reply and its own provider result."""
    expected = (proposal, context)
    results = []
    for index, request in enumerate(expected):
        prior = provider_rows[index].get("request", {}).get("input", [])
        later = provider_rows[index + 1].get("request", {}).get("input", [])
        if later[:len(prior)] != prior:
            raise ValueError("queued source provider history differs")
        added = later[len(prior):]
        calls = [item for item in added if _provider_tool(item) == request["params"]["tool"]]
        outputs = [item for item in added if item.get("type") in
                   {"function_call_output", "custom_tool_call_output"}]
        if (len(calls) != 1 or len(outputs) != 1
                or calls[0].get("call_id") != request["params"].get("callId")
                or outputs[0].get("call_id") != request["params"].get("callId")):
            raise ValueError("queued source tool result identity differs")
        results.append(json.loads(outputs[0].get("output", "")))
    queued, observed = results
    if not isinstance(queued, dict) or not isinstance(observed, dict):
        raise ValueError("queued source results are not structured objects")
    if (queued.get("status") != "queued" or queued.get("transferId") != transfer_id
            or queued.get("takeoverStarted") is not False or queued.get("sourceWriterRetained") is not True):
        raise ValueError("source context did not follow the queued proposal")
    conditions = observed.get("observation", {}).get("conditions", {})
    if (observed.get("schema") != "yiyuan-accord-native-context-reply/v1"
            or any(context["params"].get(key) != proposal["params"].get(key)
                   or conditions.get(key) != context["params"].get(key) for key in ("threadId", "turnId"))):
        raise ValueError("queued source context belongs to another thread or turn")


def _open_retained_ledger(path):
    database_path = _regular_file(path)
    # mode=ro can create WAL/SHM files. Only inspect a checkpointed ledger after
    # recorded writer release; immutable avoids locks and sidecar creation.
    for suffix in ("-wal", "-journal"):
        sidecar = database_path.with_name(database_path.name + suffix)
        if sidecar.is_symlink() or sidecar.exists() and _regular_file(sidecar).stat().st_size:
            raise ValueError("native ledger has uncheckpointed or unsafe sidecar data")
    return sqlite3.connect(database_path.as_uri() + "?mode=ro&immutable=1", uri=True)


def _validate_restore_ledger_sidecars(path: Path):
    ledger = _regular_file(path)
    for suffix in ("-wal", "-journal"):
        sidecar = ledger.with_name(ledger.name + suffix)
        if sidecar.is_symlink() or sidecar.exists() and _regular_file(sidecar).stat().st_size:
            raise ValueError("native ledger has uncheckpointed or unsafe sidecar data")
    shared_memory = ledger.with_name(ledger.name + "-shm")
    if shared_memory.is_symlink():
        raise ValueError("native ledger SHM is redirected")
    if shared_memory.exists():
        _regular_file(shared_memory)
    return ledger


def _copy_file(source: Path, destination: Path) -> str:
    source = _regular_file(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    if _sha(source) != _sha(destination):
        raise ValueError("copied restore input differs: " + str(source))
    return _sha(destination)


def _prepare_restore_inputs(prior_value, root: Path, source_mode=False) -> dict:
    prior = _ordinary_dir(Path(prior_value).absolute())
    root_resolved, prior_resolved = root.resolve(strict=True), prior.resolve(strict=True)
    if (root_resolved == prior_resolved or prior_resolved in root_resolved.parents
            or root_resolved in prior_resolved.parents):
        raise ValueError("restore evidence root and prior root must not be nested")
    prior_inventory = _input_inventory(prior)
    inspection = inspect_evidence(prior)
    prior_manifest = _read_json(prior / "manifest.json")
    prior_post = _read_json(prior / "poststate.json")
    envelope = _read_json(prior / "retained/node-result.json", 16 * 1024 * 1024)
    result = envelope.get("result", {})
    expected_scope = (result.get("scope") if source_mode else
                      result.get("adoptedSecond", {}).get("scope"))
    transfer_id = None if source_mode else result.get("adoptedSecond", {}).get("transferId")
    source = result.get("source") if source_mode else None
    if source_mode:
        if (inspection.get("valid") is not True or inspection.get("mode") != "source-start"
                or prior_manifest.get("mode") != "source-start"
                or "sourceForecast" in prior_manifest
                or not isinstance(source, dict)
                or not isinstance(expected_scope, dict)
                or expected_scope.get("scopeRef") != "native-source-scope"
                or expected_scope.get("activeTransferId") is not None
                or expected_scope.get("writerThreadId") != source.get("threadId")):
            raise ValueError("prior original source is not a restore basis")
    elif (inspection.get("valid") is not True or transfer_id != "native-transfer-2"
            or not isinstance(expected_scope, dict)
            or expected_scope.get("scopeRef") != "native-session-scope"
            or expected_scope.get("activeTransferId") is not None
            or expected_scope.get("writerThreadId") != result.get("threadIds", {}).get("target2")):
        raise ValueError("prior successful adoption scope is not a cold restore basis")
    resources = read_native_resource_records(prior / "native", ("codex-session-controller",))
    resource = resources["codex-session-controller"]
    if not _record_released(resource, prior_manifest):
        raise ValueError("prior controller release is not quiescent evidence")
    ledger = _validate_restore_ledger_sidecars(prior / "retained/carrier.sqlite")
    sessions = _ordinary_dir(prior / "retained/native-sessions")
    session_hashes = _tree_hashes(sessions)
    if session_hashes != prior_post.get("nativeSessions", {}).get("hashes"):
        raise ValueError("prior retained native sessions differ")

    portable = root / "retained/prior-evidence"
    portable.mkdir()
    files = {
        "manifest.json": prior / "manifest.json",
        "poststate.json": prior / "poststate.json",
        "node-result.json": prior / "retained/node-result.json",
        "controller-config.json": prior / "retained/controller-config.json",
        "controller-done.json": prior / "retained/controller-done.json",
        "native-sessions-sha256.json": prior / "retained/native-sessions-sha256.json",
        "controller-resource.json": prior / "native/codex-session-controller/resources.json",
        "workspace/keep.txt": prior / "workspace/keep.txt",
    }
    if source_mode:
        files["native-requests.jsonl"] = prior / "native/app-server/requests.jsonl"
        files["native-stdout.jsonl"] = prior / "native/app-server/stdout.jsonl"
    for name, source_path in files.items():
        _copy_file(source_path, portable / name)
    save(portable / "inspection.json", inspection)
    _copy_file(ledger, portable / "carrier.sqlite")
    _copy_file(ledger, root / "retained/carrier.sqlite")
    shutil.copytree(sessions, portable / "native-sessions")
    shutil.copytree(sessions, root / "home/sessions")
    if (_tree_hashes(portable / "native-sessions") != session_hashes
            or _tree_hashes(root / "home/sessions") != session_hashes):
        raise ValueError("cold native session copies differ")
    _copy_file(prior / "workspace/keep.txt", root / "workspace/keep.txt")
    portable_hashes = _tree_hashes(portable)
    return {"priorPath": str(prior), "priorInventoryBefore": prior_inventory,
            "portableRoot": str(portable), "portableHashes": portable_hashes,
            **({"source": {key: source[key] for key in ("threadId", "connectionId",
                                                       "authorityRef", "stateRef")}}
               if source_mode else {"transferId": transfer_id}),
            "scopeRef": expected_scope["scopeRef"],
            "expectedScope": json.loads(json.dumps(expected_scope)),
            "writerThreadId": expected_scope["writerThreadId"],
            **({"threadIds": result["threadIds"]} if not source_mode else {}),
            "sessionHashes": session_hashes,
            "keepSha256": digest(root / "workspace/keep.txt")}


def _version_record_ok(root: Path, manifest: dict, role: str, identity_name: str) -> bool:
    record = _read_json(root / f"retained/version-probes/{role}/record.json")
    stdout = read_regular(root / f"retained/version-probes/{role}/stdout.txt", 64 * 1024).decode().strip()
    identity = manifest["identities"][identity_name]
    return (record.get("arguments") == [identity["path"], "--version"]
            and record.get("executable") == identity["path"]
            and record.get("sha256") == identity["sha256"]
            and record.get("version") == identity["version"] == stdout
            and record.get("exitCode") == 0 and record.get("forced") is False
            and _record_released(record, manifest))


def _frozen_source_problem(snapshot, hashes, *, require_ordinary=False):
    if not isinstance(hashes, dict) or set(hashes) != set(runtime_source_files(snapshot, SOURCE_FILES)):
        return "source set differs"
    if require_ordinary:
        snapshot = _ordinary_dir(snapshot)
    for name, expected in hashes.items():
        if _sha(snapshot / name) != expected:
            return "source differs: " + name
    return None


def _session_versions_match(root, manifest):
    return (_version_record_ok(root, manifest, "source", "codex")
            and _version_record_ok(root, manifest, "node", "node"))


def _session_controller_record(root, name):
    return read_native_resource_records(root / "native", (name,))[name]


def _session_controller_exited(resource, manifest):
    return (resource.get("exitCode") == 0 and resource.get("forced") is False
            and resource.get("readerStopped") is True and _record_released(resource, manifest))


def _session_stdio_closed(envelope):
    close = envelope.get("close", {})
    return (close.get("nativeExit") == {"code": 0, "signal": None}
            and close.get("connectionClosed") is True and close.get("stdoutEnded") is True
            and close.get("closeFailure") is None)


def _session_poststate_matches(post, manifest):
    return (post.get("sourceHashesAfter") == manifest["sourceHashes"]
            and post.get("keepSha256After") == manifest["keepSha256Before"]
            and post.get("sharedConfigAfter") == manifest["sharedConfigBefore"]
            and post.get("codexSha256After") == manifest["identities"]["codex"]["sha256"]
            and post.get("nodeSha256After") == manifest["identities"]["node"]["sha256"]
            and post.get("fixtureThreadStopped") is True and post.get("cleanupFailure") is None
            and post.get("executionFailure") is None and post.get("resourceRecorded") is True)


def _read_retained_session_ledger(root, *, include_fence=True, include_transfer_state=False):
    scope_sql = ("SELECT scope_ref,writer_thread_id,active_transfer_id,fence_token FROM scopes" if include_fence
                 else "SELECT scope_ref,writer_thread_id,active_transfer_id FROM scopes")
    transfer_sql = ("SELECT transfer_id,scope_ref,revision,state_json,settled FROM transfers ORDER BY transfer_id"
                    if include_transfer_state else "SELECT transfer_id FROM transfers")
    database = _open_retained_ledger(root / "retained/carrier.sqlite")
    try:
        return database.execute(scope_sql).fetchall(), database.execute(transfer_sql).fetchall()
    finally:
        database.close()


def _persisted_tools_match(stored, requested):
    if not isinstance(stored, list) or not isinstance(requested, list) or len(stored) != len(requested):
        return False
    for tool, spec in zip(stored, requested):
        if not isinstance(tool, dict) or not isinstance(spec, dict):
            return False
        # Codex 0.178 persists an omitted outputSchema as null on the tool itself.
        if "outputSchema" in tool and tool["outputSchema"] is None and "outputSchema" not in spec:
            spec = {**spec, "outputSchema": None}
        if json.dumps(tool, sort_keys=True) != json.dumps(spec, sort_keys=True):
            return False
    return True


def _raw_source_origin(requests, received, source, session_path: Path):
    starts = [row for row in requests if row.get("method") == "thread/start"]
    if len(starts) != 1:
        raise ValueError("original source requires exactly one raw thread/start")
    start = starts[0]
    responses = [row for row in received if row.get("id") == start.get("id")
                 and "method" not in row]
    receipt = responses[0].get("result", {}) if len(responses) == 1 else {}
    thread_id = source.get("threadId")
    if (len(responses) != 1 or "error" in responses[0]
            or receipt.get("thread", {}).get("id") != thread_id
            or receipt.get("thread", {}).get("ephemeral") is not False
            or start.get("params", {}).get("model") != "fixture-no-model"
            or start.get("params", {}).get("modelProvider") != "accord_fixture"
            or start.get("params", {}).get("cwd") != source.get("cwd")):
        raise ValueError("raw original source creation acknowledgement differs")
    rows = _json_lines(session_path)
    metas = [row for row in rows if row.get("type") == "session_meta"
             and row.get("payload", {}).get("id") == thread_id]
    tools = metas[0].get("payload", {}).get("dynamic_tools") if len(metas) == 1 else None
    names = [item.get("name") for item in tools] if isinstance(tools, list) else None
    if (not _persisted_tools_match(tools, start.get("params", {}).get("dynamicTools"))
            or names != ["accord_request_handoff", "accord_inspect_context"]):
        raise ValueError("original source persistent dynamic tools differ")
    return {"requestId": start["id"], "threadId": thread_id,
            "tools": names, "sessionRows": len(rows)}


def _source_sample(received, end, raw_start_id, source, version, turn_id, obs):
    """Both responses report two tokens. Only the second notification is current."""
    def fingerprint(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                          separators=(",", ":")).encode()).hexdigest()

    starts = [i for i, frame in enumerate(received) if "method" not in frame
              and frame.get("id") == raw_start_id and frame.get("result", {}).get("model") == "fixture-no-model"]
    if (len(starts) != 1 or starts[0] >= end or type(obs.get("observedAtMs")) is not int
            or obs.get("validUntilMs") != obs["observedAtMs"] + 30000):
        raise ValueError("source forecast start or validity differs")
    thread = source["threadId"]
    generation = fingerprint({"connectionId": source["connectionId"], "threadId": thread,
                              "hostVersion": version, "model": "fixture-no-model"})
    invalidations, reports = [], []
    notices = (row for row in received[starts[0]+1:end] if row.get("method") and "id" not in row)
    for sequence, event in enumerate(notices):
        p, method = event.get("params", {}), event["method"]
        if method in ("model/rerouted", "thread/compacted") or p.get("item", {}).get("type") == "contextCompaction":
            raise ValueError("unexpected source forecast model or compaction")
        if p.get("threadId") != thread:
            continue
        if method == "turn/started" and p.get("turn", {}).get("id") == turn_id:
            kind, value = "turn-start", {"turn": turn_id, "sequence": sequence}
        elif p.get("turnId") != turn_id:
            continue
        elif method in ("item/started", "item/completed") and p.get("item", {}).get("type") == "userMessage":
            kind, value = "user-input", sequence
        elif method == "thread/tokenUsage/updated":
            reports.append(sequence)
            continue
        else:
            continue
        invalidations.append(kind)
        generation = fingerprint({"generation": generation, "kind": kind, "identity": value})
    if (invalidations != ["turn-start", "user-input", "user-input"] or len(reports) != 2
            or generation != obs.get("conditions", {}).get("contextGeneration")):
        raise ValueError("source forecast generation differs")
    return fingerprint({"generation": generation, "usage": obs["usageEvent"],
                        "observed": {"at": obs["observedAtMs"], "sequence": reports[-1]},
                        "remaining": None, "remainingObserved": None})


def _source_forecast_evidence(variant, result, received, thread_id, turn_id, version, raw_start_id):
    """Check the budget independently against the server stream, not the controller verdict."""
    state = result["sessionState"]
    run = result["run"]
    if not variant:
        if ("sourceForecast" in result or "forecast" in state or "ownerDecision" in state
                or state.get("status") != "ready"):
            raise ValueError("unexpected source forecast")
        return {}
    events = [(i, row.get("params", {})) for i, row in enumerate(received)
              if row.get("method") == "thread/tokenUsage/updated"]
    ends = [i for i, row in enumerate(received) if row.get("method") == "turn/completed"]
    begins = [i for i, row in enumerate(received) if row.get("method") == "turn/started"]
    if (len(events) != 2 or len(ends) != 1 or len(begins) != 1
            or not begins[0] < events[0][0] < events[1][0] < ends[0]
            or received[begins[0]]["params"].get("threadId") != thread_id
            or received[begins[0]]["params"].get("turn", {}).get("id") != turn_id
            or any(p.get("threadId") != thread_id or p.get("turnId") != turn_id
                   for _, p in events)):
        raise ValueError("source forecast usage order or identity differs")
    for i, (_, params) in enumerate(events, 1):
        usage = params.get("tokenUsage", {})
        if (type(usage.get("last", {}).get("totalTokens")) is not int or
                type(usage.get("total", {}).get("totalTokens")) is not int or
                usage.get("last", {}).get("totalTokens") != 2 or
                usage.get("total", {}).get("totalTokens") != 2 * i or
                type(usage.get("modelContextWindow")) is not int):
            raise ValueError("unexpected fixture usage")
    window = usage["modelContextWindow"]
    # The sample excludes the unrecorded tail. Reserve both transfer legs
    # and the margin exactly once. Change only the prospective input.
    usable = window - 2 - 128 - (2048 + 2048 + 512)
    transfer = variant == "transfer"
    delta = {"room": -1, "equal": 0, "over": 1, "transfer": 0}[variant]
    future = usable - 4096 + delta
    held = delta >= 0
    trace = result.get("sourceForecast", {})
    obs = trace.get("observation", {})
    basis = trace.get("basis", {})
    conditions = obs.get("conditions", {})
    decision_state = result["handoff"] if transfer else state
    assessment = decision_state.get("forecast", {})
    owner = decision_state.get("ownerDecision", {})
    sample = obs.get("observationId")
    if (future < 0 or trace.get("variant") != variant or type(trace.get("estimates")) is not int
            or trace["estimates"] != 1 or type(trace.get("prepared")) is not int
            or trace["prepared"] != int(held) or not sample
            or type(obs.get("observedAtMs")) is not int
            or not (obs["observedAtMs"] - 30000 < received[events[-1][0]]["emittedAtMs"]
                    <= received[ends[0]]["emittedAtMs"] < obs["observedAtMs"] + 30000)
            or obs.get("state") != "window-observed" or obs.get("sourceReleaseAllowed") is not False
            or obs.get("remainingTokens") is not None or obs.get("windowTokens") != window
            or obs.get("occupancy") != 2 or conditions.get("model") != "fixture-no-model"
            or conditions.get("threadId") != thread_id or conditions.get("turnId") != turn_id
            or conditions.get("hostVersion") != version
            or obs.get("usageEvent") != {"method": "thread/tokenUsage/updated", "params": {
                "threadId": thread_id, "turnId": turn_id,
                "tokenUsage": {"modelContextWindow": window, "last": {"totalTokens": 2}}}}
            or sample != _source_sample(received, ends[0], raw_start_id,
                                        result["source"], version, turn_id, obs)
            or basis != {"sourceRef": "fixture:next-work", "observationId": sample, "paused": False,
                         "integrity": "verified", "authorityRef": "native-source-authority",
                         "stateRef": "native-source-state", "estimates": {
                             "sourceRef": "fixture:estimates", "contextTailUpperBoundTokens": 128,
                             "nextWorkTokens": 4096, "handoffTokens": 2048, "recoveryTokens": 2048,
                             "safetyMarginTokens": 512, "anticipatedInputTokens": future}}
            or assessment.get("observationId") != sample or assessment.get("windowTokens") != window
            or assessment.get("remainingAfterReserves") != usable
            or assessment.get("sourceReleaseAllowed") is not False
            or assessment.get("capacityFit") != ("does-not-fit" if held else "fits")
            or assessment.get("decision") != ("prepare-handoff" if held else "continue-bounded")
            or owner.get("decision") != ("handoff" if transfer else "hold-source" if held else "continue-source")
            or owner.get("sourceRef") != "fixture:next-work"
            or owner.get("origin") != "connection-owner"
            or state.get("status") != ("held" if held and not transfer else "ready")
            or state.get("phase") != state.get("status") or not transfer and state.get("lastTurnId") != turn_id
            or state.get("scope") != result.get("scope") or state.get("transferCount") != 0
            or state.get("pendingRequest") is not None
            or run.get("sourceWritable") is not (not held)
            or held and run.get("ownerDecision") != owner
            or held and not transfer and owner.get("reason") != "matching-transfer-plan-unavailable"
            or any(entry.get("sourceThreadId") != thread_id or entry.get("turnId") != turn_id
                   for entry in (owner, assessment, run))):
        raise ValueError("source forecast differs from raw usage, owner or reserved work")
    return {"sourceForecast": {"variant": variant, "window": window, "usageRow": events[-1][0],
                               "anticipatedInputTokens": future, "decision": assessment["decision"],
                               "prepared": trace["prepared"], "sourceWritable": not held}}


def _check_quiet_source(later_events, source_id):
    # Closed fixture: no work is permitted on the source after its terminal,
    # even if the final ledger and writer would otherwise look correct.
    for event in later_events:
        params = event.get("params", {})
        if params.get("threadId") != source_id:
            continue
        if "id" not in event and (event.get("method") == "thread/readState/changed" or
                event.get("method") == "thread/status/changed" and params.get("status", {}).get("type") == "idle"):
            continue
        raise ValueError("source changed after the forecast turn")


def _handoff_reads_at_execution(root):
    """Use the preserved checker to identify the contract before inspecting RPCs."""
    source = root / "retained/executed-sources/tests/product/test_codex_session_native.py"
    tree = ast.parse(read_regular(source, 1024 * 1024))
    names = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    return ("_handoff_result" in names, "_handoff_reads_at_execution" in names,
            "_source_page_cursor" in names)


def _source_page_cursor(params, result, sid, turns, offset, revision, cursor, cursors):
    """Bind one descending page to the corresponding turn in the final history."""
    expected = {"threadId": sid, "sortDirection": "desc", "itemsView": "full", "limit": 1}
    if cursor is not None:
        expected["cursor"] = cursor
    if (params != expected or type(params["limit"]) is not int
            or not isinstance(result.get("data"), list) or len(result["data"]) != 1
            or not isinstance(result["data"][0], dict)):
        raise ValueError("source page request or length differs")
    if (revision != result.get("itemsRevision")
            or revision is not None and (not isinstance(revision, str) or not revision.strip())):
        raise ValueError("source history revision changed")
    turn, item = turns[-1 - offset], dict(result["data"][0])
    if item.get("metadata") is None and "metadata" not in turn:
        item.pop("metadata", None)
    # Keep nested JSON booleans distinct from the numbers 0 and 1.
    if (item.get("itemsView") != "full" or not isinstance(item.get("items"), list)
            or json.dumps(item, sort_keys=True) != json.dumps(turn, sort_keys=True)):
        raise ValueError("source page differs from final history")
    following = result.get("nextCursor", False)
    if offset + 1 == len(turns):
        if following is not None:
            raise ValueError("source history has an unexpected continuation")
    elif not isinstance(following, str) or not following.strip() or following in cursors:
        raise ValueError("source continuation is missing or repeated")
    else:
        cursors.add(following)
    return following


def _check_source_reads(requests, ack, history, events, target_start, release, *,
                        bind_history=True, scan_source=True):
    """Check each source observation, including older turns at the six decision points."""
    sid, turns = history["id"], history["turns"]
    if (not turns or turns[-1].get("status") != "completed"
            or turns[-1].get("id") != events[1][1]["params"]["turn"]["id"]
            or history.get("historyMode") not in (None, "legacy", "paginated")):
        raise ValueError("source history differs from the completed turn")
    paged = history.get("historyMode") == "paginated"
    # The source must stay current through setup, intake, continuation and release.
    expected = [(start, stop) for start, stop, checks in (
        (events[1][0], target_start, 3), (target_start, events[2][0], 1),
        (events[3][0], events[4][0], 5), (events[5][0], release, 3 if bind_history else 2)) for _ in range(checks)]

    def observations():
        for row in requests:
            if row.get("method") not in ("thread/read", "thread/turns/list") or row["params"]["threadId"] != sid:
                continue
            index, result = ack(row)
            if row["method"] == "thread/read" and (not row["params"].get("includeTurns") or index > release):
                continue
            yield index, row, result

    reads = observations()
    seen, last, revision = set(), -1, None
    for check, (start, stop) in enumerate(expected):
        # Opening, creation, intake, writer transfer, continuation and unsubscribe.
        full = paged and scan_source and check in (0, 2, 3, 6, 8, 11)
        cursor, cursors = None, set()
        for offset in range(len(turns) if full else 1):
            observation = next(reads, None)
            if observation is None:
                raise ValueError("missing source check")
            index, row, result = observation
            if (row["id"] in seen or last >= index or not start < index < stop
                    or paged != (row["method"] == "thread/turns/list")):
                raise ValueError("repeated or out-of-sequence source check")
            if paged:
                if not isinstance(result, dict):
                    raise ValueError("source page is missing")
                if not seen:
                    revision = result.get("itemsRevision")
                cursor = _source_page_cursor(row["params"], result, sid, turns, offset, revision, cursor, cursors)
            elif (row["params"] != {"threadId": sid, "includeTurns": True}
                  or result["thread"].get("turns") != turns):
                raise ValueError("source turn changed")
            last = index
            seen.add(row["id"])
    if next(reads, None) is not None:
        raise ValueError("unexpected source check")
    return seen


def _check_receiver_reads(requests, ack, history, events, release, source, target_start, *, protocol, after_release=None):
    """Bind intermediate reads to the completed prefix and account for every page."""
    tid, turns = history["id"], history["turns"]
    # After release, adoption reads before/after review and after settlement.
    # The first ordinary input checks before estimating and again before use.
    # Before continuation, re-read across acceptance, writer transfer and
    # durable authorization. Check both sides of release authorization too.
    page_first, bind_history, scan_source = protocol
    stop_after, after_checks = after_release or (events[6][0], 5)
    windows = ((target_start, events[2][0], 0, 1),
               (events[3][0], events[4][0], 1, 5), (events[5][0], release, 2, 3 if bind_history else 2),
               (release, stop_after, 2, after_checks + int(bind_history)))
    seen = _check_source_reads(requests, ack, source, events, target_start, release,
                               bind_history=bind_history, scan_source=scan_source)
    headers = [(events[1][0], target_start)] * 2 + [(events[3][0], events[4][0]), (events[5][0], release)]
    for row in requests:
        if row.get("method") != "thread/read" or row["params"].get("threadId") != source["id"]:
            continue
        index, reply = ack(row)
        if not events[1][0] < index < release or row["params"].get("includeTurns"):
            continue
        thread = reply["thread"]
        if (not headers or not headers[0][0] < index < headers[0][1] or row["id"] in seen
                or row["params"] != {"threadId": source["id"]} or thread.get("id") != source["id"]
                or thread.get("status", {}).get("type") != "idle" or thread.get("ephemeral") is not False
                or thread.get("historyMode") != source.get("historyMode")):
            raise ValueError("unexpected source state at this handoff stage")
        headers.pop(0)
        seen.add(row["id"])
    if headers:
        raise ValueError("missing source state at a handoff stage")
    for start, stop, count, checks in windows:
        reads = []
        for row in requests:
            if row.get("method") not in ("thread/read", "thread/turns/list"):
                continue
            i, result = ack(row)
            if start < i < stop and row["params"]["threadId"] == tid:
                reads.append((i, row, result))
        expected = turns[:count]
        # Before first intake and release an extra header is supplied to the independent reviewer.
        if not count or stop == release:
            # The completed answer is sealed before the release reviewer sees
            # its own header. Older transfers started with that header.
            pos = 0
            if count and bind_history:
                pos = 2 + (2 * count if history.get("historyMode") == "paginated" else 0)
            if (len(reads) <= pos or reads[pos][1].get("method") != "thread/read"
                    or reads[pos][1]["params"] != {"threadId": tid}
                    or reads[pos][2]["thread"].get("id") != tid or reads[pos][1]["id"] in seen
                    or any(a[0] >= b[0] for a, b in zip(reads, reads[1:]))):
                raise ValueError("missing or reordered receiver review header")
            seen.add(reads.pop(pos)[1]["id"])
        _check_history_scans(reads, history, expected, start, checks, seen, page_first=page_first)
    if any(row["id"] not in seen for row in requests if row.get("method") == "thread/turns/list"):
        raise ValueError("unexpected receiver page")
    return seen


# Only this exact response to the first full page has a distinct meaning.
# It cannot satisfy a normal page, a restored thread or a final history.
_BEFORE_FIRST = {}


def _handoff_result(request, response):
    if "result" in response and "error" not in response:
        return response["result"]
    params = request.get("params", {})
    tid = params.get("threadId")
    if (request.get("method") == "thread/turns/list" and isinstance(tid, str) and tid.strip()
            and params == {"threadId": tid, "sortDirection": "asc", "itemsView": "full", "limit": 1}
            and response == {"id": request["id"], "error": {"code": -32600, "message":
                             f"thread {tid} is not materialized yet; thread/turns/list is unavailable before first user message"}}):
        return _BEFORE_FIRST
    raise ValueError("native handoff RPC failed")


def _same_waiting_thread(first, last):
    def clock(value):
        return [value.get(k) for k in ("createdAt", "updatedAt", "recencyAt")]

    a, b = clock(first), clock(last)
    return (all(type(t) is int and 0 < t <= 2**53 - 1 for t in a + b)
            and len(set(a)) == len(set(b)) == 1 and a[0] <= b[0]
            and {**first, "createdAt": b[0], "updatedAt": b[0], "recencyAt": b[0]} == last)


def _check_history_scans(reads, history, expected, start, checks, seen, *, page_first=True):
    tid, count = history["id"], len(expected)
    paged = history.get("historyMode") == "paginated"
    # Keep old materializing reads inspectable. Do not mix the two paths.
    old = not count and not page_first
    if len(reads) != checks * (2 + (2 * max(1, count) + int(old) if paged else 0)):
        raise ValueError("unexpected receiver read count")
    last = start
    for _ in range(checks):
        def take(method, params):
            nonlocal last
            i, row, result = reads.pop(0)
            if (i <= last or row["method"] != method or row["params"] != params
                    or row["id"] in seen):
                raise ValueError("receiver read order, identity or scope differs")
            last = i
            seen.add(row["id"])
            return result

        header = take("thread/read", {"threadId": tid, **({} if not old else {"includeTurns": True})})["thread"]
        if (header.get("id") != tid or header.get("ephemeral") is not False
                or header.get("historyMode") != history.get("historyMode")
                or not count and (header.get("turns") != [] or header.get("preview") or header.get("forkedFromId") is not None)
                or header.get("status", {}).get("type") != "idle"):
            raise ValueError("receiver is not the original idle thread")
        if not paged:
            full = take("thread/read", {"threadId": tid, "includeTurns": True})["thread"]
            if (full.get("id") != tid or full.get("ephemeral") is not False
                    or full.get("status", {}).get("type") != "idle" or full.get("turns") != expected):
                raise ValueError("receiver intake changed in history")
            continue
        if old:
            header = take("thread/read", {"threadId": tid})["thread"]
            if (header.get("id") != tid or header.get("ephemeral") is not False
                    or header.get("status", {}).get("type") != "idle" or header.get("historyMode") != "paginated"
                    or header.get("turns") != [] or header.get("preview") or header.get("forkedFromId") is not None):
                raise ValueError("receiver header no longer describes an empty thread")
        revision, waiting = None, False
        for scan in range(2):
            cursor = None
            for index, turn in enumerate(expected or [None]):
                params = {"threadId": tid, "sortDirection": "asc", "itemsView": "full", "limit": 1}
                if cursor is not None:
                    params["cursor"] = cursor
                page = take("thread/turns/list", params)
                if page is _BEFORE_FIRST:
                    if count or old or scan and not waiting:
                        raise ValueError("unexpected before-first response")
                    waiting = True
                    continue
                if waiting:
                    raise ValueError("receiver materialized between scans")
                if not scan and not index:
                    revision = page.get("itemsRevision")
                if (page.get("itemsRevision") != revision or not isinstance(page.get("data"), list)
                        or len(page["data"]) != (1 if count else 0)):
                    raise ValueError("receiver page revision or length differs")
                if not count:
                    if page.get("nextCursor", False) is not None:
                        raise ValueError("empty receiver history has a continuation")
                    continue
                item = dict(page["data"][0])
                if item.get("metadata") is None and "metadata" not in turn:
                    item.pop("metadata", None)
                cursor = page["nextCursor"]
                if (item != turn or item.get("itemsView") != "full" or
                        (cursor is not None if index + 1 == count else
                         not isinstance(cursor, str) or not cursor.strip())):
                    raise ValueError("receiver page or cursor differs")
        tail = take("thread/read", {"threadId": tid})["thread"]
        if header != tail and not (waiting and _same_waiting_thread(header, tail)):
            raise ValueError("receiver changed while reading")


def _inspect_forecast_transfer(root, manifest, result, requests, received, starts, turns, source_turn):
    """Match the sole fresh target and the post-release turn to the raw server and durable writer."""
    methods = [row["method"] for row in requests if "method" in row and row["method"] not in ("thread/read", "thread/turns/list")]
    if methods != ["initialize", "initialized", "thread/start", "turn/start", "thread/start",
                   "turn/start", "turn/start", "thread/unsubscribe", "turn/start"]:
        raise ValueError("unexpected forecast transfer command sequence")

    def ack(request):
        matches = [(i, row) for i, row in enumerate(received) if "method" not in row
                   and row.get("id") == request["id"]]
        if len(matches) != 1:
            raise ValueError("forecast transfer response differs")
        return matches[0][0], _handoff_result(request, matches[0][1])

    source, scope, state = result["source"], result["scope"], result["sessionState"]
    handoff = result["handoff"]
    adopted, proof, history = handoff["adopted"], handoff["proof"], handoff["targetHistory"]["thread"]
    sid, tid = source["threadId"], adopted["sourceThreadId"]
    if (not tid or tid == sid or result["run"]["target"].get("threadId") != tid or
            result["run"]["target"].get("ownedWriter") is not True or history.get("id") != tid or
            history.get("status", {}).get("type") != "idle" or history.get("path") == source["sessionPath"] or
            any(row["params"].get("sandbox") != "read-only" or
                row["params"].get("approvalPolicy") != "never" for row in starts)):
        raise ValueError("forecast transfer target or sandbox differs")
    _raw_source_origin(starts[1:], received, {**source, "threadId": tid},
                       _retained_session_path(root, history["path"], manifest))
    target_start, target_receipt = ack(starts[1])
    if target_receipt["thread"].get("turns") != [] or target_receipt["thread"].get("forkedFromId") is not None:
        raise ValueError("forecast transfer did not start empty")
    unsubscribe = next(row for row in requests if row.get("method") == "thread/unsubscribe")
    release, response = ack(unsubscribe)
    if unsubscribe.get("params") != {"threadId": sid} or response.get("status") != "unsubscribed":
        raise ValueError("forecast source subscription not released")
    expected = ["Inspect current context once, then finish this original source turn.",
                "Check the read-only task. Preserve the original. No tools or writes.",
                "Complete the fixed read-only continuation without tools or writes.",
                "Confirm the read-only continuation after release without tools or writes."]
    events = [(i, row) for i, row in enumerate(received)
              if row.get("method") in ("turn/started", "turn/completed")]
    if len(events) != 8 or len(history["turns"]) != 3:
        raise ValueError("forecast transfer turn count differs")
    _check_quiet_source(received[events[1][0] + 1:], sid)
    _check_receiver_reads(requests, ack, history, events, release, result["history"]["thread"], target_start,
                          protocol=_handoff_reads_at_execution(root))
    reads = [(i, row["params"]["threadId"], reply["thread"])
             for row in requests if row.get("method") == "thread/read" for i, reply in [ack(row)]]
    if (any(thread.get("id") != owner or owner not in (sid, tid) or thread["status"].get("type") != "idle"
            for _, owner, thread in reads)
            or not any(events[1][0] < i < target_start and owner == sid for i, owner, _ in reads)
            or not any(events[3][0] < i < events[4][0] and owner == sid for i, owner, _ in reads)
            or {owner for i, owner, _ in reads if events[5][0] < i < release} != {sid, tid}
            or not any(release < i < events[6][0] and owner == tid for i, owner, _ in reads)
            or [(owner, thread) for i, owner, thread in reads if i > events[7][0]] !=
                [(tid, history), (sid, result["history"]["thread"])]):
        raise ValueError("forecast idle or final history acknowledgements differ")
    provider_rows = _json_lines(root / "retained/provider-requests.jsonl")
    turn_ids = []
    for index, request in enumerate(turns):
        owner = tid if index else sid
        ack_index, response = ack(request)
        turn_id = response["turn"]["id"]
        turn_ids.append(turn_id)
        pair = events[2 * index:2 * index + 2]
        prior = (ack(starts[0])[0], target_start, events[3][0], release)[index]
        user = provider_rows[(0, 2, 3, 4)[index]]["request"]["input"][-1]
        if (not turn_id or not prior < ack_index < pair[1][0] or request["params"].get("threadId") != owner
                or user.get("role") != "user" or user.get("content") != [{"type": "input_text", "text": expected[index]}]
                or request["params"].get("sandboxPolicy") != ({"type": "readOnly"} if index in (1, 2) else None)
                or request["params"].get("input") != [{"type": "text", "text": expected[index]}]
                or [e["method"] for _, e in pair] != ["turn/started", "turn/completed"]
                or any(e["params"].get("threadId") != owner or e["params"]["turn"].get("id") != turn_id
                       for _, e in pair)
                or pair[1][1]["params"]["turn"].get("status") != "completed"):
            raise ValueError("forecast transfer raw turn identity or input differs")
        if index:
            items = history["turns"][index - 1]["items"]
            reply = _read_json(root / f"retained/provider-response-{index + 2}.json")["response"]["output"][0]
            if ([item["type"] for item in items] != ["userMessage", "agentMessage"]
                    or items[0]["content"][0].get("text") != expected[index]
                    or items[1].get("text") != reply["content"][0].get("text")
                    or pair[1][1]["params"]["turn"]["items"][-1].get("text") != items[1].get("text")):
                raise ValueError("forecast target message differs")
    if (len(set(turn_ids)) != 4 or turn_ids[0] != source_turn
            or not events[1][0] < target_start < events[2][0] < events[5][0] < release < events[6][0]
            or [t["id"] for t in history["turns"] if t.get("status") == "completed"] != turn_ids[1:]
            or proof.get("terminal") != {"method": "turn/completed", "params": events[-1][1]["params"]}
            or proof.get("sourceWritable") is not True or proof.get("sourceThreadId") != tid
            or proof.get("turnId") != turn_ids[-1] or proof.get("status") != "completed"):
        raise ValueError("forecast continuation did not survive release")

    offered = {"input": [{"type": "text", "text": expected[-1]}], "turn": {}}
    pending_hash = hashlib.sha256(json.dumps(offered, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    pending = handoff.get("pendingCheck", {})
    if (pending.get("sourceThreadId") != tid or pending.get("turnId") != turn_ids[2]
            or pending.get("pendingInputSha256") != pending_hash or pending.get("current") is not True
            or not pending.get("observationId") or pending["observationId"] in (
                handoff["forecast"].get("observationId"), handoff["followup"].get("observationId"))):
        raise ValueError("forecast first adopted input lacks a distinct receiver check")

    scopes, records = _read_retained_session_ledger(root, include_transfer_state=True)
    transfer_id = "native-forecast-transfer"
    if scopes != [("native-source-scope", tid, None, scope["token"])] or len(records) != 1:
        raise ValueError("forecast transfer durable scope differs")
    key, scope_ref, revision, payload, settled = records[0]
    record = json.loads(payload)
    if (key != transfer_id or scope_ref != "native-source-scope" or settled != 1 or revision <= 0
            or handoff["record"].get("settled") is not True or handoff["record"].get("revision") != revision
            or handoff["record"].get("state") != record or result["run"]["record"]["state"] != record
            or record.get("ownerDecision") != handoff["ownerDecision"]
            or record.get("phase") != "source-subscription-released" or record.get("pendingEffect") is not None
            or record.get("source") != {"threadId": sid} or record.get("target") != {"threadId": tid}
            or record.get("sourceRecovery") != "retained" or record.get("nativeHistoryRetained") is not True
            or record.get("subscriptionRelease") != {"threadId": sid, "observed": True}
            or record.get("writer") != "target" or record.get("writerThreadId") != tid
            or record.get("authorityRef") != source["authorityRef"] or record.get("stateRef") != source["stateRef"]
            or record.get("intakeTurn") != {"threadId": tid, "turnId": turn_ids[1]}
            or record.get("continuationTurn") != {"threadId": tid, "turnId": turn_ids[2]}):
        raise ValueError("forecast transfer durable record differs")
    if (handoff["verifyStages"] != ["prepare", "quiesced", "target-created", "accepted", "continue",
                                    "continued", "release", "adopt-target"]
            or adopted.get("status") != "adopted" or adopted.get("transferId") != transfer_id
            or adopted.get("scope") != scope or adopted.get("settle", {}).get("revision") != revision
            or scope.get("writerThreadId") != tid or state.get("sourceThreadId") != tid
            or state.get("lastTurnId") != proof["turnId"] or state.get("lastSafeReceipt") != proof["terminal"]
            or state["ownerDecision"].get("decision") != "continue-source"
            or state["forecast"].get("observationId") != handoff["followup"].get("observationId")
            or state["forecast"].get("decision") != "continue-bounded"
            or len(state["transfers"]) != 1 or state["transfers"][0].get("settled") is not True
            or state["transfers"][0].get("settleRevision") != revision):
        raise ValueError("forecast receipt, final authority or adoption differs")
    return {"forecastTransfer": {"sourceWritable": False, "targetThreadId": tid, "targetTurns": 3,
                                 "releasedBeforeLastTurn": True, "settled": True}}


def _inspect_source_start(root: Path, manifest: dict, post: dict,
                          envelope: dict, config: dict):
    result = envelope.get("result", {})
    source = result.get("source", {})
    thread_id = source.get("threadId")
    scope = result.get("scope", {})
    variant = manifest.get("sourceForecast")
    transfer = variant == "transfer"
    count = TRANSFER_PROVIDER_REQUESTS if transfer else SOURCE_PROVIDER_REQUESTS
    if (("sourceForecast" in manifest or "sourceForecast" in config) and
            (variant not in FORECAST_VARIANTS or variant != config.get("sourceForecast"))):
        raise ValueError("source forecast configuration differs")
    if ("handoff" in result) != transfer:
        raise ValueError("source forecast authority differs")
    if (manifest.get("mode") != "source-start" or
            result.get("binding") != config.get("binding") or
            config.get("binding", {}).get("hostVersion") != manifest["identities"]["codex"]["version"] or
            result.get("identities") != manifest.get("identities") or
            manifest.get("providerRequests") != count or post.get("providerRequests") != count or
            result.get("providerRequestsExpected") != count or
            config.get("mode") != "source-start" or
            config.get("schema") != "accord-codex-session-native-config/v1" or
            envelope.get("success") is not True or envelope.get("failure") is not None or
            result.get("schema") != "accord-codex-session-native-source-start-result/v1" or
            result.get("success") is not True or
            source.get("connectionId") != config.get("binding", {}).get("connectionId") or
            source.get("authorityRef") != "native-source-authority" or
            source.get("stateRef") != "native-source-state" or
            scope.get("scopeRef") != "native-source-scope" or
            not transfer and scope.get("writerThreadId") != thread_id or
            scope.get("activeTransferId") is not None or
            not transfer and result.get("sessionState", {}).get("transfers") != [] or
            result.get("sessionState", {}).get("turnCount") != (2 if transfer else 1) or
            result.get("run", {}).get("status") != (
                "transferred" if transfer else "held" if variant in ("equal", "over") else "completed") or
            result.get("run", {}).get("sourceThreadId") != thread_id or
            len(result.get("history", {}).get("thread", {}).get("turns", [])) != 1 or
            result["history"]["thread"]["turns"][0].get("status") != "completed"):
        raise ValueError("original source identity, scope or completed turn differs")
    if (_frozen_source_problem(root / "retained/executed-sources", manifest.get("sourceHashes")) or
            post.get("sourceHashesAfter") != manifest["sourceHashes"] or
            post.get("keepSha256After") != manifest.get("keepSha256Before") or
            post.get("sharedConfigAfter") != manifest.get("sharedConfigBefore") or
            post.get("codexSha256After") != manifest.get("identities", {}).get("codex", {}).get("sha256") or
            post.get("nodeSha256After") != manifest.get("identities", {}).get("node", {}).get("sha256") or
            post.get("executionFailure") is not None or post.get("cleanupFailure") is not None or
            post.get("fixtureThreadStopped") is not True or
            post.get("nativeSessions", {}).get("preserved") is not True):
        raise ValueError("original source protected evidence differs")
    if not _session_versions_match(root, manifest):
        raise ValueError("original source executable identity differs")
    resource = _session_controller_record(root, "codex-session-controller")
    done = _read_json(root / "retained/controller-done.json")
    if (not _record_released(resource, manifest) or resource.get("exitCode") != 0 or
            done.get("kind") != "done" or done.get("success") is not True or
            not _session_stdio_closed(envelope)):
        raise ValueError("original source controller release differs")
    sessions = _ordinary_dir(root / "retained/native-sessions")
    session_hashes = _tree_hashes(sessions)
    relative = result.get("nativeSession", {}).get("relativePath")
    session_path = _retained_session_path(root, source.get("sessionPath", ""), manifest)
    if (len(session_hashes) != (2 if transfer else 1) or session_hashes != post["nativeSessions"].get("hashes") or
            session_hashes != _read_json(root / "retained/native-sessions-sha256.json") or
            session_path.relative_to(sessions).as_posix() != relative or
            result.get("history", {}).get("thread", {}).get("path") != source.get("sessionPath") or
            result.get("nativeSession", {}).get("tools") !=
                ["accord_request_handoff", "accord_inspect_context"]):
        raise ValueError("original source retained session differs")
    requests = _json_lines(root / "native/app-server/requests.jsonl")
    received = _json_lines(root / "native/app-server/stdout.jsonl")
    starts = [row for row in requests if row.get("method") == "thread/start"]
    turns = [row for row in requests if row.get("method") == "turn/start"]
    if len(starts) != (2 if transfer else 1) or len(turns) != (4 if transfer else 1):
        raise ValueError("unexpected source thread or turn count")
    proof = _raw_source_origin(starts[:1], received, source, session_path)
    if (turns[0].get("params", {}).get("threadId") != thread_id or
            not transfer and
            any(row.get("method") in {"thread/resume", "thread/fork", "thread/archive",
                                      "thread/delete", "thread/unsubscribe"} for row in requests)):
        raise ValueError("original source raw native method sequence differs")
    responses = [row for row in received if row.get("id") == turns[0].get("id") and
                 "method" not in row]
    turn_id = responses[0].get("result", {}).get("turn", {}).get("id") if len(responses) == 1 else None
    terminals = [row for row in received if row.get("method") == "turn/completed" and
                 row.get("params", {}).get("threadId") == thread_id and
                 row.get("params", {}).get("turn", {}).get("id") == turn_id and
                 row.get("params", {}).get("turn", {}).get("status") == "completed"]
    if (not turn_id or len(terminals) != 1 or
            result["history"]["thread"]["turns"][0].get("id") != turn_id or
            not transfer and result["run"].get("terminal") != {"method": "turn/completed", "params": terminals[0]["params"]}):
        raise ValueError("original source terminal differs")
    _inspect_source_context_exchange(root, thread_id, turn_id, count)
    receipt = {}
    if transfer:
        receipt = _inspect_forecast_transfer(root, manifest, result, requests, received, starts, turns, turn_id)
        received = received[:received.index(terminals[0]) + 1]
    else:
        scopes, transfers = _read_retained_session_ledger(root)
        if scopes != [("native-source-scope", thread_id, None, scope.get("token"))] or transfers:
            raise ValueError("original source durable scope differs")
    return {"valid": True, "mode": "source-start", "threadId": thread_id,
            **_source_forecast_evidence(variant, result, received, thread_id, turn_id,
                                        config["binding"]["hostVersion"], proof["requestId"]),
            "sourceOrigin": proof, "providerRequests": count, **receipt,
            "claimLimit": "Read-only original source protocol inspection; no model judgment or product acceptance."}


def _inspect_source_context_exchange(root, thread_id, turn_id, count):
    requests = _json_lines(root / "native/app-server/requests.jsonl")
    received = _json_lines(root / "native/app-server/stdout.jsonl")
    tools = [row for row in received if row.get("method") == "item/tool/call"]
    replies = [row for row in requests if "method" not in row and "id" in row]
    if (len(tools) != 1 or tools[0].get("params", {}).get("tool") != "accord_inspect_context" or
            tools[0].get("params", {}).get("threadId") != thread_id or
            tools[0].get("params", {}).get("turnId") != turn_id or
            len([row for row in replies if row.get("id") == tools[0].get("id") and
                 row.get("result", {}).get("success") is True]) != 1):
        raise ValueError("source context tool native request/reply differs")
    provider_rows = _json_lines(root / "retained/provider-requests.jsonl")
    responses = [_read_json(root / f"retained/provider-response-{n}.json")
                 for n in range(1, count + 1)]
    if (len(provider_rows) != count or len(responses) != count or
            _provider_tool(responses[0]["response"]["output"][0]) != "accord_inspect_context" or
            any(len(row["response"]["output"]) != 1 or
                _provider_tool(row["response"]["output"][0]) is not None for row in responses[1:]) or
            any(row.get("transportStatus") != "completed" for row in responses)):
        raise ValueError("source fixed provider receipts differ")
    items = provider_rows[1].get("request", {}).get("input", [])
    prior_items = provider_rows[0].get("request", {}).get("input", [])
    if items[:len(prior_items)] != prior_items:
        raise ValueError("source provider input history changed")
    # Resume includes earlier tool calls. Correlate only the newly appended pair.
    current_items = items[len(prior_items):]
    calls = [item for item in current_items if _provider_tool(item) == "accord_inspect_context"]
    outputs = [item for item in current_items if item.get("type") in
               {"function_call_output", "custom_tool_call_output"}]
    if (len(calls) != 1 or len(outputs) != 1 or
            calls[0].get("call_id") != tools[0].get("params", {}).get("callId") or
            calls[0].get("call_id") != outputs[0].get("call_id")):
        raise ValueError("source provider tool result differs")
    try:
        context = json.loads(outputs[0].get("output", ""))
    except (TypeError, json.JSONDecodeError):
        raise ValueError("source provider context output is not structured") from None
    conditions = context.get("observation", {}).get("conditions", {})
    if (context.get("schema") != "yiyuan-accord-native-context-reply/v1" or
            conditions.get("threadId") != thread_id or conditions.get("turnId") != turn_id):
        raise ValueError("source provider context identity differs")


def _check_restored_reads(requests, received, history, resume, start, *, forecast):
    def reply_index(request):
        rows = [n for n, row in enumerate(received)
                if row.get("id") == request.get("id") and "result" in row and "method" not in row]
        if len(rows) != 1:
            raise ValueError("restored first offer RPC acknowledgement differs")
        return rows[0]

    tid, turns = history["id"], history["turns"]
    reads = [(reply_index(row), row) for row in requests[requests.index(resume) + 1:requests.index(start)]
             if row.get("method") in ("thread/read", "thread/turns/list")]
    # The owner independently checks history between the initial scan and
    # the post-claim readback. A forecast adds a final pre-send scan.
    review = 1 + 2 + (2 * len(turns) if history.get("historyMode") == "paginated" else 0)
    first, sent = reply_index(resume), reply_index(start)
    if (len(reads) <= review or resume["params"]["threadId"] != tid or start["params"]["threadId"] != tid
            or reads[0][1]["method"] != "thread/read" or reads[0][1]["params"] != {"threadId": tid}
            or reads[review][1]["method"] != "thread/read"
            or reads[review][1]["params"] != {"threadId": tid, "includeTurns": True}):
        raise ValueError("restored first offer lacks native readback")
    idle, checked = reads[0][0], reads[review][0]
    indices = [first, *(i for i, _ in reads), sent]
    if (indices != sorted(set(indices)) or received[first]["result"].get("model") != "fixture-no-model"
            or received[idle]["result"].get("thread", {}).get("status", {}).get("type") != "idle"
            or received[first]["result"].get("thread", {}).get("id") != tid
            or received[idle]["result"]["thread"].get("id") != tid
            or received[checked]["result"].get("thread") != history):
        raise ValueError("restored first offer readback differs")
    for group, anchor, scans in ((reads[1:review], idle, 1), (reads[review + 1:], checked, 3 if forecast else 2)):
        _check_history_scans([(i, row, received[i]["result"]) for i, row in group],
                             history, turns, anchor, scans, set())
    return first, idle, sent


def _inspect_restored_offer(prior_rows, requests, received, result, old_turn, thread_id, resume, start):
    first, idle, sent = _check_restored_reads(requests, received, result["historyBefore"]["thread"],
                                              resume, start, forecast=True)
    prior = [(n, row["params"]) for n, row in enumerate(prior_rows)
             if row.get("method") == "thread/tokenUsage/updated" and row["params"]["threadId"] == thread_id]
    completed = [n for n, row in enumerate(prior_rows) if row.get("method") == "turn/completed"
                 and row["params"]["threadId"] == thread_id and row["params"]["turn"]["id"] == old_turn["id"]
                 and row["params"]["turn"]["status"] == "completed"]
    echoes = [(n, row["params"]) for n, row in enumerate(received) if first < n < sent
              and row.get("method") == "thread/tokenUsage/updated" and row["params"]["threadId"] == thread_id]
    offered = {"input": [{"type": "text", "text":
                "Inspect current context once, then finish this restored ordinary source turn."}], "turn": {}}
    digest = hashlib.sha256(json.dumps(offered, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    check = result.get("pendingCheck", {})
    if (not prior or len(completed) != 1 or prior[-1][0] >= completed[0] or
            len(echoes) != 1 or echoes[0][0] >= idle or echoes[0][1] != prior[-1][1] or
            old_turn.get("status") != "completed" or prior[-1][1].get("turnId") != old_turn["id"] or
            start.get("params") != {"threadId": thread_id, "input": offered["input"]} or
            check.get("usage") != prior[-1][1].get("tokenUsage") or check.get("sourceThreadId") != thread_id or
            check.get("turnId") != old_turn["id"] or check.get("pendingInputSha256") != digest or
            check.get("current") is not True or not check.get("observationId") or
            check["observationId"] == result["sessionState"].get("forecast", {}).get("observationId")):
        raise ValueError("restored first offer lacks a matching original, echo or current input check")


def _inspect_source_restore(root: Path, manifest: dict, post: dict,
                            envelope: dict, config: dict):
    if (_frozen_source_problem(root / "retained/executed-sources", manifest.get("sourceHashes"))
            or post.get("sourceHashesAfter") != manifest["sourceHashes"]
            or post.get("codexSha256After") != manifest.get("identities", {}).get("codex", {}).get("sha256")
            or post.get("nodeSha256After") != manifest.get("identities", {}).get("node", {}).get("sha256")):
        raise ValueError("restored source frozen execution identity differs")
    if not _session_versions_match(root, manifest):
        raise ValueError("restored source executable version identity differs")
    restore = manifest.get("restore", {})
    portable = _ordinary_dir(root / "retained/prior-evidence")
    previous_manifest = _read_json(portable / "manifest.json")
    previous = _read_json(portable / "node-result.json").get("result", {})
    source = restore.get("source", {})
    thread_id = source.get("threadId")
    result = envelope.get("result", {})
    expected = restore.get("expectedScope", {})
    claimed = result.get("scopeAfter", {})
    if (manifest.get("mode") != "source-restore" or
            config.get("mode") != "source-restore" or
            config.get("schema") != "accord-codex-session-native-config/v2" or
            manifest.get("providerRequests") != SOURCE_PROVIDER_REQUESTS or
            _tree_hashes(portable) != restore.get("portableHashes") or
            _recorded_relative(config.get("restore", {}).get("priorRoot", ""), manifest) !=
                ("retained", "prior-evidence") or
            _recorded_relative(config.get("restore", {}).get("sessionsRoot", ""), manifest) !=
                ("home", "sessions") or
            config.get("restore", {}).get("source") != source or
            config.get("restore", {}).get("expectedScope") != expected or
            config.get("restore", {}).get("portableHashes") != restore.get("portableHashes") or
            previous_manifest.get("mode") != "source-start" or
            previous.get("scope") != expected or
            {key: previous.get("source", {}).get(key) for key in source} != source or
            source.get("connectionId") == config.get("binding", {}).get("connectionId") or
            not _record_released(_read_json(portable / "controller-resource.json"), previous_manifest) or
            envelope.get("success") is not True or envelope.get("failure") is not None or
            result.get("schema") != "accord-codex-session-native-source-restore-result/v1" or
            result.get("success") is not True):
        raise ValueError("restored source portable identity or origin differs")
    for identity in ("codex", "node"):
        if any(previous_manifest.get("identities", {}).get(identity, {}).get(field) !=
               manifest.get("identities", {}).get(identity, {}).get(field)
               for field in ("sha256", "version")):
            raise ValueError("restored source executable identity differs")
    prior_sessions = _ordinary_dir(portable / "native-sessions")
    relative = previous.get("nativeSession", {}).get("relativePath")
    if (not isinstance(relative, str) or
            list(restore.get("sessionHashes", {})) != [relative] or
            not relative.endswith(f"{thread_id}.jsonl") or
            _tree_hashes(prior_sessions) != restore.get("sessionHashes") or
            _tree_hashes(prior_sessions) != _read_json(portable / "native-sessions-sha256.json") or
            len(restore.get("sessionHashes", {})) != 1):
        raise ValueError("restored source prior native session differs")
    proof = _raw_source_origin(_json_lines(portable / "native-requests.jsonl"),
                               _json_lines(portable / "native-stdout.jsonl"),
                               previous.get("source", {}), prior_sessions / relative)
    if (result.get("origin", {}).get("requestId") != proof["requestId"] or
            result.get("origin", {}).get("threadId") != thread_id or
            result.get("origin", {}).get("tools") != proof["tools"] or
            result.get("origin", {}).get("sessionRelativePath") != relative or
            result.get("verifyEvidence", {}).get("prepare", {}).get("origin") != result.get("origin") or
            result.get("restoredState", {}).get("restoration", {}).get("sourceOriginEvidenceRef") !=
                f"raw-thread-start:{proof['requestId']}"):
        raise ValueError("restored source origin verifier is not raw-derived")
    if (result.get("scopeBefore") != expected or
            result.get("priorScope") != expected or
            claimed.get("writerThreadId") != thread_id or
            claimed.get("activeTransferId") is not None or
            claimed.get("token") == expected.get("token") or
            result.get("claimRequests") != [{"scopeRef": expected.get("scopeRef"),
                                             "expectedScope": expected}] or
            result.get("claimReceipts") != [{"scope": claimed}] or
            result.get("staleBasisError") != "RESTORE_PRECONDITION_FAILED" or
            result.get("verifyStages") != ["restore-prepare", "restore-resumed"] or
            result.get("restoredState", {}).get("turnCount") != 0 or
            result.get("restoredState", {}).get("transfers") != [] or
            result.get("sessionState", {}).get("turnCount") != 1 or
            result.get("sessionState", {}).get("transfers") != [] or
            result.get("run", {}).get("status") != "completed" or
            result.get("run", {}).get("sourceThreadId") != thread_id):
        raise ValueError("restored source scope, no-transfer state or continuation differs")
    old_turns = previous.get("history", {}).get("thread", {}).get("turns", [])
    before_turns = result.get("historyBefore", {}).get("thread", {}).get("turns", [])
    after_turns = result.get("historyAfter", {}).get("thread", {}).get("turns", [])
    if (len(old_turns) != 1 or before_turns != old_turns or
            len(after_turns) != 2 or after_turns[:1] != old_turns or
            after_turns[1].get("status") != "completed" or
            result.get("historyAfter", {}).get("thread", {}).get("id") != thread_id or
            result.get("nativeSession", {}).get("relativePath") != relative or
            result.get("nativeSession", {}).get("tools") != proof["tools"]):
        raise ValueError("restored source two-turn native history differs")
    prior_bytes = read_regular(prior_sessions / relative, 32 * 1024 * 1024)
    retained = _ordinary_dir(root / "retained/native-sessions")
    after_bytes = read_regular(retained / relative, 32 * 1024 * 1024)
    if (not after_bytes.startswith(prior_bytes) or len(after_bytes) <= len(prior_bytes) or
            _tree_hashes(retained) != post.get("nativeSessions", {}).get("hashes") or
            _tree_hashes(retained) != _read_json(root / "retained/native-sessions-sha256.json")):
        raise ValueError("restored source original native rows were not retained")
    requests = _json_lines(root / "native/app-server/requests.jsonl")
    received = _json_lines(root / "native/app-server/stdout.jsonl")
    resumes = [row for row in requests if row.get("method") == "thread/resume"]
    turns = [row for row in requests if row.get("method") == "turn/start"]
    if (len(resumes) != 1 or len(turns) != 1 or
            resumes[0].get("params", {}).get("threadId") != thread_id or
            resumes[0].get("params", {}).get("excludeTurns") is not True or
            turns[0].get("params", {}).get("threadId") != thread_id or
            any(row.get("method") in {"thread/start", "thread/fork", "thread/archive",
                                      "thread/delete", "thread/unsubscribe"} for row in requests)):
        raise ValueError("restored source raw native resume sequence differs")
    _inspect_restored_offer(_json_lines(portable / "native-stdout.jsonl"), requests, received,
                            result, old_turns[0], thread_id, resumes[0], turns[0])
    turn_responses = [row for row in received if row.get("id") == turns[0].get("id")
                      and "method" not in row]
    turn_id = turn_responses[0].get("result", {}).get("turn", {}).get("id") if len(turn_responses) == 1 else None
    terminal = [row for row in received if row.get("method") == "turn/completed" and
                row.get("params", {}).get("threadId") == thread_id and
                row.get("params", {}).get("turn", {}).get("id") == turn_id and
                row.get("params", {}).get("turn", {}).get("status") == "completed"]
    if len(terminal) != 1:
        raise ValueError("restored source terminal differs")
    _inspect_source_context_exchange(root, thread_id, turn_id, SOURCE_PROVIDER_REQUESTS)
    scopes, transfers = _read_retained_session_ledger(root)
    if scopes != [(expected.get("scopeRef"), thread_id, None, claimed.get("token"))] or transfers:
        raise ValueError("restored source durable scope or no-transfer ledger differs")
    resource = _session_controller_record(root, "codex-session-restore-controller")
    if (not _record_released(resource, manifest) or
            not _session_stdio_closed(envelope) or
            post.get("executionFailure") is not None or post.get("cleanupFailure") is not None or
            post.get("priorInputUnchanged") is not True or
            post.get("priorInputInventoryAfter") != restore.get("priorInventoryBefore") or
            post.get("keepSha256After") != manifest.get("keepSha256Before") or
            post.get("sourceHashesAfter") != manifest.get("sourceHashes") or
            post.get("sharedConfigAfter") != manifest.get("sharedConfigBefore") or
            post.get("fixtureThreadStopped") is not True or
            post.get("providerRequests") != SOURCE_PROVIDER_REQUESTS or
            post.get("credentialsObserved") is not False):
        raise ValueError("restored source protected or released poststate differs")
    return {"valid": True, "mode": "source-restore", "threadId": thread_id,
            "turns": 2, "providerRequests": SOURCE_PROVIDER_REQUESTS,
            "claimLimit": "Read-only original source restore inspection; no transfer, model judgment or product acceptance."}


def _inspect_restore_evidence(root: Path, manifest: dict, post: dict,
                              envelope: dict, controller_config: dict):
    controller_done = _read_json(root / "retained/controller-done.json")
    if (manifest.get("schema") != SCHEMA or manifest.get("mode") != "restore"
            or manifest.get("providerRequests") != COLD_PROVIDER_REQUESTS
            or envelope.get("schema") != "accord-codex-session-native-envelope/v1"
            or envelope.get("success") is not True or envelope.get("failure") is not None
            or controller_config.get("schema") != "accord-codex-session-native-config/v2"
            or controller_config.get("mode") != "restore"):
        raise ValueError("cold restore evidence identity or result differs")
    restore = manifest.get("restore", {})
    portable = _ordinary_dir(root / "retained/prior-evidence")
    if (_tree_hashes(portable) != restore.get("portableHashes")
            or _recorded_relative(restore.get("portableRoot", ""), manifest) != ("retained", "prior-evidence")
            or _recorded_relative(controller_config.get("restore", {}).get("priorRoot", ""), manifest)
                != ("retained", "prior-evidence")
            or _recorded_relative(controller_config.get("restore", {}).get("sessionsRoot", ""), manifest)
                != ("home", "sessions")
            or _recorded_relative(controller_config.get("workspace", ""), manifest) != ("workspace",)
            or _recorded_relative(controller_config.get("recorderPath", ""), manifest)
                != ("retained", "carrier.sqlite")):
        raise ValueError("portable prior evidence hashes or controller binding differ")
    prior_manifest = _read_json(portable / "manifest.json")
    prior_post = _read_json(portable / "poststate.json")
    prior_envelope = _read_json(portable / "node-result.json", 16 * 1024 * 1024)
    prior_resource = _read_json(portable / "controller-resource.json")
    prior_result = prior_envelope.get("result", {})
    expected_scope = prior_result.get("adoptedSecond", {}).get("scope")
    transfer_id = prior_result.get("adoptedSecond", {}).get("transferId")
    if (prior_envelope.get("success") is not True or prior_envelope.get("failure") is not None
            or prior_post.get("executionFailure") is not None or prior_post.get("cleanupFailure") is not None
            or not _record_released(prior_resource, prior_manifest)
            or expected_scope != restore.get("expectedScope")
            or transfer_id != restore.get("transferId")
            or expected_scope != controller_config.get("restore", {}).get("expectedScope")):
        raise ValueError("portable prior release or exact adopted scope differs")
    for identity in ("codex", "node"):
        if any(prior_manifest.get("identities", {}).get(identity, {}).get(field)
               != manifest.get("identities", {}).get(identity, {}).get(field)
               for field in ("sha256", "version")):
            raise ValueError("cold executable identity differs from the prior carrier")
    if (controller_done.get("kind") != "done" or controller_done.get("success") is not True
            or controller_done.get("threadIds") != prior_result.get("threadIds")):
        raise ValueError("cold controller completion receipt differs")
    prior_sessions = _ordinary_dir(portable / "native-sessions")
    prior_session_hashes = _tree_hashes(prior_sessions)
    target_session_names = [name for name in prior_session_hashes if name.endswith(
        expected_scope["writerThreadId"] + ".jsonl")]
    if (prior_session_hashes != restore.get("sessionHashes")
            or prior_session_hashes != _read_json(portable / "native-sessions-sha256.json")
            or len(prior_session_hashes) != 3 or len(target_session_names) != 1):
        raise ValueError("portable prior native sessions differ")
    _validate_restore_ledger_sidecars(root / "retained/carrier.sqlite")

    snapshot = root / "retained/executed-sources"
    if problem := _frozen_source_problem(snapshot, manifest.get("sourceHashes"), require_ordinary=True):
        raise ValueError("cold frozen execution " + problem)
    if (not _session_poststate_matches(post, manifest)
            or post.get("priorInputUnchanged") is not True
            or post.get("priorInputInventoryAfter") != restore.get("priorInventoryBefore")
            or post.get("nativeSessions", {}).get("preserved") is not True):
        raise ValueError("cold execution source, prior input or protected poststate differs")
    if not _session_versions_match(root, manifest):
        raise ValueError("cold executable version identity differs")
    resource = _session_controller_record(root, "codex-session-restore-controller")
    if not _session_controller_exited(resource, manifest):
        raise ValueError("cold Node controller did not exit naturally")
    if not _session_stdio_closed(envelope):
        raise ValueError("cold borrowed connection or native stdio close differs")

    result = envelope.get("result", {})
    if (result.get("schema") != "accord-codex-session-native-restore-result/v1"
            or result.get("success") is not True
            or result.get("providerRequestsExpected") != COLD_PROVIDER_REQUESTS
            or result.get("keepSha256") != manifest["keepSha256Before"]
            or result.get("ownerRequests") != [] or result.get("contextRefs") != []
            or result.get("claimLimit") != "Controlled quiescent-controller restore using copied native history and durable ledger; no crash simulation, new thread, handoff, Goal or other host-state migration, model judgment or product acceptance."):
        raise ValueError("cold result or claim boundary differs")
    identities = result.get("identities", {})
    if (identities.get("codex") != manifest["identities"]["codex"]
            or identities.get("node") != manifest["identities"]["node"]):
        raise ValueError("cold executing identities differ")
    writer = expected_scope["writerThreadId"]
    claimed = result.get("scopeAfter", {})
    restored = result.get("restoredState", {})
    final_state = result.get("sessionState", {})
    if (result.get("prior", {}).get("expectedScope") != expected_scope
            or result.get("prior", {}).get("transferId") != transfer_id
            or result.get("scopeBefore") != expected_scope
            or claimed.get("writerThreadId") != writer or claimed.get("activeTransferId") is not None
            or claimed.get("token") == expected_scope["token"]
            or result.get("verifyStages") != ["restore-prepare", "restore-resumed"]
            or restored.get("status") != "ready" or restored.get("sourceThreadId") != writer
            or restored.get("turnCount") != 0 or len(restored.get("transfers", [])) != 1
            or restored["transfers"][0].get("restored") is not True
            or final_state.get("status") != "ready" or final_state.get("sourceThreadId") != writer
            or final_state.get("turnCount") != 1 or len(final_state.get("transfers", [])) != 1):
        raise ValueError("cold scope claim or restored source state differs")
    claims, receipts = result.get("claimRequests"), result.get("claimReceipts")
    if (claims != [{"scopeRef": expected_scope["scopeRef"], "expectedScope": expected_scope}]
            or not isinstance(receipts, list) or len(receipts) != 1
            or receipts[0].get("scope") != claimed):
        raise ValueError("cold claim request or receipt differs")
    for transfer in ("native-transfer-1", "native-transfer-2"):
        before = result.get("recordsBefore", {}).get(transfer, {})
        after = result.get("recordsAfter", {}).get(transfer, {})
        prior_record = prior_result.get("records", {}).get(transfer, {})
        if (before != prior_record or before.get("revision") != after.get("revision")
                or before.get("state") != after.get("state")
                or after.get("lease", {}).get("writerThreadId") != writer
                or after.get("lease", {}).get("token") != claimed.get("token")):
            raise ValueError("cold restore changed settled transfer history")
    scopes, transfers = _read_retained_session_ledger(root, include_transfer_state=True)
    if (scopes != [(expected_scope["scopeRef"], writer, None, claimed.get("token"))]
            or len(transfers) != 2):
        raise ValueError("cold durable scope differs from the claimed receipt")
    for transfer_id, scope_ref, revision, state_json, settled in transfers:
        recorded = result["recordsAfter"].get(transfer_id, {})
        if (scope_ref != expected_scope["scopeRef"] or settled != 1
                or revision != recorded.get("revision")
                or json.loads(state_json) != recorded.get("state")):
            raise ValueError("cold durable transfer row differs")
    prior_turns = prior_result.get("histories", {}).get(writer, {}).get("thread", {}).get("turns")
    before_turns = result.get("historyBefore", {}).get("thread", {}).get("turns")
    after_thread = result.get("historyAfter", {}).get("thread", {})
    if (not isinstance(prior_turns, list) or before_turns != prior_turns
            or after_thread.get("id") != writer
            or after_thread.get("path") != result.get("nativeSession", {}).get("path")
            or after_thread.get("turns", [])[:len(prior_turns)] != prior_turns
            or len(after_thread.get("turns", [])) != len(prior_turns) + 1
            or after_thread["turns"][-1].get("status") != "completed"):
        raise ValueError("cold native history preservation or appended turn differs")
    prepare_evidence = result.get("verifyEvidence", {}).get("prepare", {})
    prepare_path = _retained_session_path(root, prepare_evidence.get("threadPath", ""), manifest)
    evidence = result.get("verifyEvidence", {}).get("resumed", {})
    recorded_native_path = result.get("nativeSession", {}).get("path", "")
    native_path = _retained_session_path(root, recorded_native_path, manifest)
    sessions_root = _ordinary_dir(root / "retained/native-sessions")
    actual = evidence.get("actual", {})
    thread_read = evidence.get("threadRead", {})
    if (sessions_root not in prepare_path.parents or prepare_path.resolve(strict=True) != prepare_path
            or prepare_evidence.get("sessionRelativePath") != target_session_names[0]
            or prepare_evidence.get("tools") != ["accord_request_handoff", "accord_inspect_context"]
            or sessions_root not in native_path.parents or native_path.resolve(strict=True) != native_path
            or evidence.get("threadPath") != recorded_native_path
            or evidence.get("sessionRelativePath") != target_session_names[0]
            or evidence.get("tools") != ["accord_request_handoff", "accord_inspect_context"]
            or _recorded_relative(actual.get("cwd", ""), manifest) != ("workspace",)
            or {key: actual.get(key) for key in ("model", "modelProvider", "sandbox", "approvalPolicy")} != {
                "model": "fixture-no-model", "modelProvider": "accord_fixture",
                "sandbox": "readOnly", "approvalPolicy": "never"}
            or _recorded_relative(thread_read.get("cwd", ""), manifest) != ("workspace",)
            or {key: thread_read.get(key) for key in ("model", "modelProvider")} != {
                "model": "fixture-no-model", "modelProvider": "accord_fixture"}):
        raise ValueError("cold restored native path, tools or settings differ")
    session_rows = _json_lines(native_path)
    metas = [row for row in session_rows if row.get("type") == "session_meta"
             and row.get("payload", {}).get("id") == writer]
    contexts = [row.get("payload", {}) for row in session_rows if row.get("type") == "turn_context"]
    expected_tools = prior_result.get("records", {}).get(transfer_id, {}).get(
        "state", {}).get("plan", {}).get("target", {}).get("dynamicTools")
    if (len(metas) != 1 or not _persisted_tools_match(metas[0].get("payload", {}).get("dynamic_tools"), expected_tools)
            or not contexts or _recorded_relative(contexts[-1].get("cwd", ""), manifest) != ("workspace",)
            or contexts[-1].get("model") != "fixture-no-model"
            or contexts[-1].get("approval_policy") != "never"
            or contexts[-1].get("sandbox_policy", {}).get("type") != "read-only"):
        raise ValueError("cold final persistent session metadata differs")
    retained_sessions = _tree_hashes(sessions_root)
    if (retained_sessions != post.get("nativeSessions", {}).get("hashes")
            or len(retained_sessions) != 3):
        raise ValueError("cold final native session retention differs")

    requests = _json_lines(root / "native/app-server/requests.jsonl")
    received = _json_lines(root / "native/app-server/stdout.jsonl")
    methods = [row.get("method") for row in requests if isinstance(row.get("method"), str)]
    resumes = [row for row in requests if row.get("method") == "thread/resume"]
    starts = [row for row in requests if row.get("method") == "thread/start"]
    turns = [row for row in requests if row.get("method") == "turn/start"]
    resume_params = resumes[0].get("params", {}) if len(resumes) == 1 else {}
    if (len(resumes) != 1 or starts or len(turns) != 1 or methods.count("initialize") != 1
            or _recorded_relative(resume_params.get("cwd", ""), manifest) != ("workspace",)
            or {key: resume_params.get(key) for key in ("threadId", "excludeTurns", "sandbox",
                "approvalPolicy", "model", "modelProvider")} != {"threadId": writer,
                "excludeTurns": True, "sandbox": "read-only", "approvalPolicy": "never",
                "model": "fixture-no-model", "modelProvider": "accord_fixture"}
            or turns[0].get("params", {}).get("threadId") != writer
            or any(method in {"thread/start", "thread/unsubscribe", "thread/archive",
                              "thread/delete", "thread/fork"} for method in methods)):
        raise ValueError("cold native resume/start sequence differs")
    client_requests = [row for row in requests if isinstance(row.get("method"), str) and "id" in row]
    raw_responses = [row for row in received if "id" in row and "method" not in row]
    response_by_id = {}
    for row in raw_responses:
        response_by_id.setdefault(_rpc_id(row["id"]), []).append(row)
    for request in client_requests:
        matched = response_by_id.get(_rpc_id(request["id"]), [])
        if len(matched) != 1 or "result" not in matched[0] or "error" in matched[0]:
            raise ValueError("cold native RPC response is missing, duplicated or failed")
    _check_restored_reads(requests, received, result["historyBefore"]["thread"],
                          resumes[0], turns[0], forecast=False)
    resume_receipt = response_by_id[_rpc_id(resumes[0]["id"])][0]["result"]
    if (_recorded_relative(resume_receipt.get("cwd", ""), manifest) != ("workspace",)
            or {key: resume_receipt.get(key) for key in ("model", "modelProvider", "approvalPolicy")} != {
                "model": "fixture-no-model", "modelProvider": "accord_fixture",
                "approvalPolicy": "never"}
            or resume_receipt.get("sandbox", {}).get("type") != "readOnly"
            or actual != {"cwd": resume_receipt.get("cwd"), "model": resume_receipt.get("model"),
                "modelProvider": resume_receipt.get("modelProvider"), "sandbox": "readOnly",
                "approvalPolicy": resume_receipt.get("approvalPolicy")}):
        raise ValueError("cold native resume receipt settings differ")
    turn_id = response_by_id[_rpc_id(turns[0]["id"])][0]["result"].get("turn", {}).get("id")
    terminals = [row for row in received if row.get("method") == "turn/completed"
                 and row.get("params", {}).get("threadId") == writer
                 and row.get("params", {}).get("turn", {}).get("id") == turn_id]
    if len(terminals) != 1 or terminals[0]["params"]["turn"].get("status") != "completed":
        raise ValueError("cold turn terminal differs")
    tool_requests = [row for row in received if row.get("method") == "item/tool/call"]
    replies = {_rpc_id(row["id"]): row for row in requests if "method" not in row and "id" in row}
    if (len(tool_requests) != 1 or tool_requests[0].get("params", {}).get("tool") != "accord_inspect_context"
            or tool_requests[0].get("params", {}).get("threadId") != writer
            or tool_requests[0].get("params", {}).get("turnId") != turn_id
            or replies.get(_rpc_id(tool_requests[0]["id"]), {}).get("result", {}).get("success") is not True):
        raise ValueError("cold context tool request/reply identity differs")
    provider_rows = _json_lines(root / "retained/provider-requests.jsonl")
    provider_responses = [_read_json(root / f"retained/provider-response-{ordinal}.json")
                          for ordinal in range(1, COLD_PROVIDER_REQUESTS + 1)]
    if (len(provider_rows) != COLD_PROVIDER_REQUESTS
            or post.get("providerRequests") != COLD_PROVIDER_REQUESTS
            or post.get("credentialsObserved") is not False
            or _provider_tool(provider_responses[0]["response"]["output"][0]) != "accord_inspect_context"
            or _provider_tool(provider_responses[1]["response"]["output"][0]) is not None
            or any(row.get("transportStatus") != "completed" for row in provider_responses)):
        raise ValueError("cold fixed provider receipts differ")
    second_input = provider_rows[1].get("request", {}).get("input", [])
    provider_calls = [row for row in second_input if _provider_tool(row) == "accord_inspect_context"]
    provider_outputs = [row for row in second_input
                        if row.get("type") in {"function_call_output", "custom_tool_call_output"}]
    if (len(provider_calls) != 1 or len(provider_outputs) != 1
            or provider_calls[0].get("call_id") != provider_outputs[0].get("call_id")):
        raise ValueError("cold provider tool call/output identity differs")
    try:
        provider_context = json.loads(provider_outputs[0].get("output", ""))
    except (TypeError, json.JSONDecodeError):
        raise ValueError("cold provider context output is not structured") from None
    conditions = provider_context.get("observation", {}).get("conditions", {})
    if (provider_context.get("schema") != "yiyuan-accord-native-context-reply/v1"
            or conditions.get("threadId") != writer or conditions.get("turnId") != turn_id):
        raise ValueError("cold provider context source identity differs")
    if [p.name for p in (root / "workspace").iterdir()] != ["keep.txt"]:
        raise ValueError("cold workspace contains an unexpected output")
    return {"valid": True, "mode": "restore", "providerRequests": COLD_PROVIDER_REQUESTS,
            "threadId": writer, "transfers": 2,
            "claimLimit": "Read-only cold artifact inspection; no crash, Goal or other host-state migration, model or product acceptance claim."}


def _hot_history_reads(requests, received, histories, ordered_ids, starts, protocol):
    """Check two transfers where the first receiver becomes the next source."""
    sent = {_rpc_id(r["id"]): r for r in requests if "method" in r and "id" in r}
    responses = {_rpc_id(row["id"]): (i, _handoff_result(sent[_rpc_id(row["id"])], row))
                 for i, row in enumerate(received) if "id" in row and "method" not in row}

    def ack(row):
        return responses[_rpc_id(row["id"])]

    events = [(i, row) for i, row in enumerate(received)
              if row.get("method") in ("turn/started", "turn/completed")]
    releases = [ack(row)[0] for row in requests if row.get("method") == "thread/unsubscribe"]
    ids = [ordered_ids[i] for i in (0, 1, 1, 1, 2, 2)]
    if (len(events) != 12 or len(releases) != 2
            or [(row["method"], row["params"]["threadId"]) for _, row in events] != [
                (method, tid) for tid in ids for method in ("turn/started", "turn/completed")]):
        raise ValueError("handoff event order differs")
    for tid in ordered_ids:
        turns = histories[tid]["thread"]["turns"]
        observed = [row["params"]["turn"]["id"] for _, row in events if row["method"] == "turn/completed"
                    and row["params"]["threadId"] == tid]
        if [t["id"] for t in turns] != observed:
            raise ValueError("handoff history order differs")
    final = requests[-3:]
    if (any(row.get("method") != "thread/read" or row["params"].get("includeTurns") is not True
            for row in final) or {row["params"]["threadId"] for row in final} != set(ordered_ids)):
        raise ValueError("final native history request set differs")
    first_final = min(ack(row)[0] for row in final)
    remaining = {_rpc_id(row["id"]) for row in requests[:-3]
                 if row.get("method") in ("thread/turns/list", "thread/read")}
    for n, release in enumerate(releases):
        section = events[n * 6:n * 6 + 6]
        start, stop = section[1][0], events[6][0] if not n else first_final
        target_start = ack(starts[n + 1])[0]
        if not start < target_start < section[2][0] < section[5][0] < release < stop:
            raise ValueError("handoff release order differs")
        reads = [row for row in requests if row.get("method") in ("thread/read", "thread/turns/list")
                 and start < ack(row)[0] < stop]
        seen = _check_receiver_reads(reads, ack, histories[ordered_ids[n + 1]]["thread"], section,
                                     release, histories[ordered_ids[n]]["thread"], target_start,
                                     protocol=protocol, after_release=(stop, 4 if not n else 3))
        remaining.difference_update(map(_rpc_id, seen))
    if remaining:
        raise ValueError("unexpected handoff history request")
    return final


def inspect_evidence(value):
    """Read-only independent inspection; never repairs or creates evidence."""
    root = _ordinary_dir(Path(value).absolute())
    manifest = _read_json(root / "manifest.json")
    post = _read_json(root / "poststate.json")
    envelope = _read_json(root / "retained/node-result.json", 16 * 1024 * 1024)
    controller_config = _read_json(root / "retained/controller-config.json")
    mode = manifest.get("mode", "hot")
    if mode == "source-start":
        return _inspect_source_start(root, manifest, post, envelope, controller_config)
    if mode == "source-restore":
        return _inspect_source_restore(root, manifest, post, envelope, controller_config)
    if mode == "restore":
        return _inspect_restore_evidence(root, manifest, post, envelope, controller_config)
    if mode != "hot":
        raise ValueError("unknown native session evidence mode")
    if (manifest.get("schema") != SCHEMA or not isinstance(manifest.get("evidence"), str)
            or type(manifest.get("providerRequests")) is not int
            or manifest["providerRequests"] not in HOT_TOOL_SEQUENCES
            or envelope.get("schema") != "accord-codex-session-native-envelope/v1"
            or envelope.get("success") is not True or envelope.get("failure") is not None):
        raise ValueError("native session evidence identity or result differs")
    argv = controller_config.get("argv")
    if (controller_config.get("schema") != "accord-codex-session-native-config/v1"
            or not isinstance(argv, list)):
        raise ValueError("frozen native controller config differs")
    overrides = [argv[index + 1] for index, value in enumerate(argv[:-1]) if value == "-c"]
    final_overrides = {}
    for value in overrides:
        key = value.split("=", 1)[0]
        final_overrides[key] = value
    if (final_overrides.get("features.plugins") != "features.plugins=false"
            or final_overrides.get("features.hooks") != "features.hooks=false"
            or final_overrides.get("features.apps") != "features.apps=false"
            or final_overrides.get("web_search") != 'web_search="disabled"'
            or final_overrides.get("model_provider") != 'model_provider="accord_fixture"'):
        raise ValueError("native plugins, hooks, apps, web or provider isolation differs")
    snapshot = root / "retained/executed-sources"
    if problem := _frozen_source_problem(snapshot, manifest.get("sourceHashes"), require_ordinary=True):
        raise ValueError("frozen execution " + problem)
    provider_count, tool_sequence = _bound_hot_sequence(manifest, snapshot)
    if (not _session_poststate_matches(post, manifest)
            or post.get("nativeSessions", {}).get("preserved") is not True):
        raise ValueError("execution-time source, protected input or shared config receipt differs")
    if not _session_versions_match(root, manifest):
        raise ValueError("bounded executable version identity differs")

    resource = _session_controller_record(root, "codex-session-controller")
    if not _session_controller_exited(resource, manifest):
        raise ValueError("outer Node or owned process group did not exit naturally")
    if not _session_stdio_closed(envelope):
        raise ValueError("borrowed connection or native stdio close evidence differs")

    result = envelope["result"]
    identities = result.get("identities", {})
    if (identities.get("codex") != manifest["identities"]["codex"]
            or identities.get("node", {}).get("path") != manifest["identities"]["node"]["path"]
            or identities.get("node", {}).get("sha256") != manifest["identities"]["node"]["sha256"]
            or identities.get("node", {}).get("version") != manifest["identities"]["node"]["version"]):
        raise ValueError("executing Node or Codex identity differs")
    thread_ids = result.get("threadIds", {})
    ordered_ids = [thread_ids.get(name) for name in ("source", "target1", "target2")]
    if any(not isinstance(value, str) or not value for value in ordered_ids) or len(set(ordered_ids)) != 3:
        raise ValueError("actual native thread identities are incomplete")
    if (result.get("first", {}).get("target", {}).get("threadId") != ordered_ids[1]
            or result.get("second", {}).get("target", {}).get("threadId") != ordered_ids[2]
            or result.get("adoptedFirst", {}).get("sourceThreadId") != ordered_ids[1]
            or result.get("adoptedSecond", {}).get("sourceThreadId") != ordered_ids[2]
            or result.get("sessionState", {}).get("status") != "ready"
            or result["sessionState"].get("sourceThreadId") != ordered_ids[2]
            or [row.get("settled") for row in result["sessionState"].get("transfers", [])] != [True, True]):
        raise ValueError("two-transfer hot adoption result differs")
    expected_stages = [stage for _ in range(2) for stage in
        ("prepare", "quiesced", "target-created", "accepted", "continue", "continued", "release", "adopt-target")]
    plans = result.get("plans")
    if (result.get("verifyStages") != expected_stages or result.get("ownerRequests") != []
            or result.get("providerRequestsExpected") != provider_count
            or result.get("keepSha256") != manifest["keepSha256Before"]
            or result.get("claimLimit") != "Fixed localhost provider and evidence-based test verifier only; no model judgment, shared Desktop control, cold recovery or product acceptance."
            or not isinstance(plans, list) or len(plans) != 2):
        raise ValueError("verifier, owner-request or bounded result claims differ")
    for ordinal, plan in enumerate(plans, 1):
        if (plan.get("transferId") != f"native-transfer-{ordinal}"
                or plan.get("authorityRef") != f"native-authority-{ordinal}"
                or plan.get("stateRef") != f"native-state-{ordinal}"
                or plan.get("source", {}).get("threadId") != ordered_ids[ordinal - 1]):
            raise ValueError("handoff plan references or source chain differ")
    if result.get("contextRefs") != [
            {"transferId": "native-transfer-1", "writerThreadId": ordered_ids[0]},
            {"transferId": "native-transfer-2", "writerThreadId": ordered_ids[1]}]:
        raise ValueError("current writer reference chain differs")
    histories = result.get("histories", {})
    for thread_id, count in zip(ordered_ids, TURN_COUNTS):
        thread = histories.get(thread_id, {}).get("thread", {})
        turns = thread.get("turns")
        if (thread.get("id") != thread_id or not isinstance(turns, list) or len(turns) != count
                or any(turn.get("status") != "completed" for turn in turns)):
            raise ValueError("native thread history differs")
    sessions_root = _ordinary_dir(root / "retained/native-sessions")
    retained_session_hashes = _tree_hashes(sessions_root)
    if (retained_session_hashes != _read_json(root / "retained/native-sessions-sha256.json")
            or post["nativeSessions"].get("hashes") != retained_session_hashes):
        raise ValueError("retained native session hash inventory differs")
    session_meta_ids = set()
    for name in retained_session_hashes:
        if not name.endswith(".jsonl"):
            continue
        for line in read_regular(sessions_root / name, 32 * 1024 * 1024).decode("utf-8").splitlines():
            row = json.loads(line)
            if row.get("type") == "session_meta" and isinstance(row.get("payload", {}).get("id"), str):
                session_meta_ids.add(row["payload"]["id"])
    if session_meta_ids != set(ordered_ids):
        raise ValueError("retained raw native session identities differ")

    requests = _json_lines(root / "native/app-server/requests.jsonl")
    received = _json_lines(root / "native/app-server/stdout.jsonl")
    client_requests = [row for row in requests if isinstance(row.get("method"), str) and "id" in row]
    raw_responses = [row for row in received if "id" in row and "method" not in row]
    response_by_id = {}
    for row in raw_responses:
        response_by_id.setdefault(_rpc_id(row["id"]), []).append(row)
    request_ids = [_rpc_id(row["id"]) for row in client_requests]
    if (len(request_ids) != len(set(request_ids)) or len(raw_responses) != len(client_requests)
            or set(response_by_id) != set(request_ids)):
        raise ValueError("native RPC response identity set differs")
    for request in client_requests:
        matched = response_by_id.get(_rpc_id(request["id"]), [])
        if len(matched) != 1:
            raise ValueError("native client RPC response is missing, duplicated or failed")
        _handoff_result(request, matched[0])
    methods = [row.get("method") for row in requests if isinstance(row.get("method"), str)]
    starts = [row for row in requests if row.get("method") == "thread/start"]
    turns = [row for row in requests if row.get("method") == "turn/start"]
    unsubscribes = [row.get("params", {}).get("threadId") for row in requests
                    if row.get("method") == "thread/unsubscribe"]
    initializes = [row for row in requests if row.get("method") == "initialize"]
    if (len(starts) != 3 or len(turns) != 6 or unsubscribes != ordered_ids[:2]
            or len(initializes) != 1
            or initializes[0].get("params", {}).get("capabilities", {}).get("experimentalApi") is not True
            or any(method in {"thread/archive", "thread/delete", "thread/resume", "thread/fork"} for method in methods)):
        raise ValueError("native RPC sequence differs")
    start_ids = [response_by_id[_rpc_id(row["id"])][0]["result"].get("thread", {}).get("id")
                 for row in starts]
    if start_ids != ordered_ids:
        raise ValueError("thread/start raw receipts differ from the actual carrier identities")
    turn_receipts = []
    if sum(event.get("method") == "turn/completed" for event in received) != len(turns):
        raise ValueError("native terminal count differs")
    for row in turns:
        turn_id = response_by_id[_rpc_id(row["id"])][0]["result"].get("turn", {}).get("id")
        thread_id = row.get("params", {}).get("threadId")
        terminals = [event for event in received if event.get("method") == "turn/completed"
                     and event.get("params", {}).get("threadId") == thread_id
                     and event.get("params", {}).get("turn", {}).get("id") == turn_id]
        if not isinstance(turn_id, str) or len(terminals) != 1 or terminals[0]["params"]["turn"].get("status") != "completed":
            raise ValueError("turn/start raw receipt or exact terminal differs")
        turn_receipts.append((thread_id, turn_id))
    # Choose the read protocol from the retained fixture, independently of
    # the captured requests. A missing read must never select the earlier rule.
    fixture = ast.parse(read_regular(snapshot / "tests/product/test_codex_session_native.py", 1024 * 1024))
    if any(isinstance(node, ast.FunctionDef) and node.name == "_check_source_reads" for node in fixture.body):
        history_reads = _hot_history_reads(requests, received, histories, ordered_ids, starts,
                                          _handoff_reads_at_execution(root))
    else:
        history_reads = [row for row in requests if row.get("method") == "thread/read"
                         and row.get("params", {}).get("includeTurns") is True]
    if len(history_reads) != 3 or {row["params"]["threadId"] for row in history_reads} != set(ordered_ids):
        raise ValueError("final native history read set differs")
    for row in history_reads:
        thread_id = row["params"].get("threadId")
        raw_history = response_by_id[_rpc_id(row["id"])][0]["result"]
        if thread_id not in histories or raw_history != histories[thread_id]:
            raise ValueError("retained native history is not the exact raw RPC result")
    tool_requests = [row for row in received if row.get("method") == "item/tool/call"]
    if len(tool_requests) != len(tool_sequence):
        raise ValueError("native dynamic tool request count differs")
    tool_by_id = {_rpc_id(row["id"]): row for row in tool_requests}
    reply_rows = [row for row in requests if "method" not in row and "id" in row]
    replies = {_rpc_id(row["id"]): row for row in reply_rows}
    if (len(tool_by_id) != len(tool_requests) or len(replies) != len(reply_rows)
            or set(replies) != set(tool_by_id)):
        raise ValueError("native dynamic tool response set differs")
    context_rows = [row for row in tool_requests if row.get("params", {}).get("tool") == "accord_inspect_context"]
    proposal_rows = [row for row in tool_requests if row.get("params", {}).get("tool") == "accord_request_handoff"]
    expected_contexts = sum(tool == "accord_inspect_context" for tool in tool_sequence.values())
    if len(context_rows) != expected_contexts or len(proposal_rows) != 3:
        raise ValueError("native context/proposal request sequence differs")
    context_request = context_rows[-1]
    source_context, source_proposal = context_rows[0], proposal_rows[0]
    if provider_count == 11 and (source_context.get("params", {}).get("threadId") != ordered_ids[0]
            or source_context.get("params", {}).get("turnId") != result["first"].get("turnId")
            or source_proposal.get("params", {}).get("threadId") != ordered_ids[0]
            or replies[_rpc_id(source_context["id"])].get("result", {}).get("success") is not True):
        raise ValueError("queued source context native request/reply differs")
    nested = [row for row in proposal_rows if row.get("params", {}).get("threadId") == ordered_ids[1]
              and row.get("params", {}).get("turnId") != result["second"].get("turnId")]
    if (context_request.get("params", {}).get("threadId") != ordered_ids[1]
            or replies[_rpc_id(context_request["id"])].get("result", {}).get("success") is not True
            or len(nested) != 1 or replies[_rpc_id(nested[0]["id"])].get("result", {}).get("success") is not False):
        raise ValueError("target intake context or nested refusal differs")
    nested_text = replies[_rpc_id(nested[0]["id"])]["result"]["contentItems"][0]["text"]
    if json.loads(nested_text).get("code") != "TRANSFER_IN_PROGRESS":
        raise ValueError("nested handoff failure code differs")

    provider_rows = _json_lines(root / "retained/provider-requests.jsonl")
    responses = [_read_json(root / f"retained/provider-response-{ordinal}.json")
                 for ordinal in range(1, provider_count + 1)]
    if (len(provider_rows) != provider_count
            or any(row.get("ordinal") != ordinal for ordinal, row in enumerate(provider_rows, 1))
            or post.get("providerRequests") != provider_count
            or post.get("credentialsObserved") is not False
            or any(row.get("ordinal") != ordinal or row.get("transportStatus") != "completed"
                   for ordinal, row in enumerate(responses, 1))):
        raise ValueError("fixed localhost provider receipts differ")
    observed_tools = {ordinal: _provider_tool(row["response"]["output"][0])
                      for ordinal, row in enumerate(responses, 1) if _provider_tool(row["response"]["output"][0])}
    if observed_tools != tool_sequence:
        raise ValueError("fixed provider tool sequence differs")
    if provider_count == 11:
        _inspect_queued_source_context(provider_rows, source_proposal, source_context, "native-transfer-1")

    scopes, transfers = _read_retained_session_ledger(root, include_fence=False, include_transfer_state=True)
    if scopes != [("native-session-scope", ordered_ids[2], None)] or len(transfers) != 2:
        raise ValueError("durable final scope differs")
    for ordinal, row in enumerate(transfers, 1):
        transfer_id, scope_ref, revision, state_json, settled = row
        state = json.loads(state_json)
        node_record = result.get("records", {}).get(transfer_id, {})
        if (transfer_id != f"native-transfer-{ordinal}" or scope_ref != "native-session-scope"
                or not isinstance(revision, int) or revision <= 0 or settled != 1
                or node_record.get("revision") != revision or node_record.get("state") != state
                or state.get("phase") != "source-subscription-released"
                or state.get("pendingEffect") is not None
                or state.get("source", {}).get("threadId") != ordered_ids[ordinal - 1]
                or state.get("target", {}).get("threadId") != ordered_ids[ordinal]):
            raise ValueError("durable transfer ledger differs")
    return {"valid": True, "providerRequests": provider_count,
            "sourceContextAfterQueued": provider_count == 11,
            "threadIds": thread_ids, "transfers": 2,
            "claimLimit": "Read-only artifact inspection; execution-time external identities rely on retained before/after receipts."}


def native_integration(codex_value, evidence_value, restore_from=None,
                       source_start=False, restore_source_from=None, source_forecast=None):
    if source_forecast is not None and (not source_start or source_forecast not in FORECAST_VARIANTS):
        raise ValueError("source forecast requires an original source start and a supported budget")
    if source_start and (restore_from is not None or restore_source_from is not None):
        raise ValueError("source start cannot restore prior evidence")
    if restore_from is not None and restore_source_from is not None:
        raise ValueError("select one restore evidence mode")
    source_restore = restore_source_from is not None
    root, prior = _restore_roots(evidence_value, restore_source_from or restore_from)
    restore_mode = prior is not None
    codex = _regular_file(Path(codex_value).resolve(strict=True))
    if os.name == "nt" and codex.suffix.lower() != ".exe":
        raise ValueError("existing native Codex executable required")
    node_name = shutil.which("node")
    if not node_name:
        raise ValueError("existing Node executable required")
    node = _regular_file(Path(node_name).resolve(strict=True))
    root.mkdir()
    for name in ("home", "workspace", "state", "temp", "native", "retained"):
        (root / name).mkdir()
    keep = root / "workspace/keep.txt"
    restore_inputs = _prepare_restore_inputs(prior, root, source_restore) if restore_mode else None
    if not restore_mode:
        keep.write_bytes(b"Preserve this fixed native session original.\n")
    keep_hash = digest(keep)
    source_hashes = _source_hashes()
    snapshot = _snapshot_sources(root, source_hashes)
    codex_hash, node_hash = digest(codex), digest(node)
    shared_before = _shared_config_observation()
    provider_requests = (COLD_PROVIDER_REQUESTS if restore_mode else
                         TRANSFER_PROVIDER_REQUESTS if source_forecast == "transfer" else
                         SOURCE_PROVIDER_REQUESTS if source_start else PROVIDER_REQUESTS)
    manifest = {"schema": SCHEMA, "evidence": str(root), "codex": str(codex), "node": str(node),
        "ownedRoots": {name: str(root / name) for name in ("home", "workspace", "state", "temp")},
        "limits": {"requestSeconds": 30, "recoverySeconds": 15,
                   "providerRequestBytes": 2 * 1024 * 1024, "providerRequests": provider_requests},
        "resourceController": "windows-job-object" if os.name == "nt" else "posix-session-process-group",
        "providerRequests": provider_requests, "sourceHashes": source_hashes,
        "sourceSnapshot": str(snapshot), "keepSha256Before": keep_hash,
        "sharedConfigBefore": shared_before,
        "environmentBoundary": ("Isolated CODEX_HOME/SQLITE/state/temp; Windows process essentials may retain USERPROFILE/APPDATA."
                                if os.name == "nt" else "Isolated CODEX_HOME/HOME/XDG/SQLITE/state/temp."),
        "claimLimit": ("Controlled restore from copied quiescent native evidence; no crash simulation, real model, new thread, handoff, Goal or other host-state migration, or product acceptance."
                       if restore_mode else
                       "Fixed localhost responses and test verifier; no real model, shared Desktop control, cold recovery or product acceptance.")}
    if restore_mode or source_start:
        manifest["mode"] = ("source-restore" if source_restore else
                            "restore" if restore_mode else "source-start")
    if source_forecast:
        manifest["sourceForecast"] = source_forecast
    if restore_mode:
        manifest["restore"] = restore_inputs
    env = _owned_environment(manifest)
    version = _codex_version(codex, manifest, "source", env)
    node_version = _codex_version(node, manifest, "node", env)
    if digest(codex) != codex_hash or digest(node) != node_hash:
        raise ValueError("bound executable changed during version freeze")
    manifest["identities"] = {"codex": {"path": str(codex), "sha256": codex_hash, "version": version},
                              "node": {"path": str(node), "sha256": node_hash, "version": node_version}}
    save(root / "manifest.json", manifest)
    fixture = _Fixture(manifest, (transfer_provider_item if source_forecast == "transfer" else
                                  source_provider_item if source_restore or source_start else
                                  cold_provider_item if restore_mode else fixed_provider_item))
    app = None
    resource = None
    fixture_stopped = False
    execution_error = None
    deadline = time.monotonic() + 180
    try:
        native_argv = _argv(manifest, fixture, ("-c", "features.plugins=false", "-c", "features.hooks=false"))
        config = {"schema": ("accord-codex-session-native-config/v2" if restore_mode else
                             "accord-codex-session-native-config/v1"), "evidence": str(root),
            "argv": native_argv, "workspace": str(root / "workspace"),
            "nativeLogRoot": str(root / "native/app-server"),
            "recorderPath": str(root / "retained/carrier.sqlite"),
            "resultPath": str(root / "retained/node-result.json"),
            "binding": {"connectionId": ("accord-native-source-restore-controller" if source_restore else
                                           "accord-native-session-restore-controller" if restore_mode else
                                           "accord-native-source-start-controller" if source_start else
                                           "accord-native-session-controller"), "hostVersion": version},
            "keepPath": str(keep), "keepSha256": keep_hash,
            "overallDeadlineMs": int(time.time() * 1000) + 165000,
            "identities": manifest["identities"]}
        if restore_mode:
            config.update(mode="source-restore" if source_restore else "restore", restore={
                "priorRoot": restore_inputs["portableRoot"],
                "sessionsRoot": str(root / "home/sessions"),
                "scopeRef": restore_inputs["scopeRef"],
                **({"source": restore_inputs["source"],
                    "portableHashes": restore_inputs["portableHashes"]} if source_restore else
                   {"transferId": restore_inputs["transferId"]}),
                "expectedScope": restore_inputs["expectedScope"]})
        elif source_start:
            config["mode"] = "source-start"
            if source_forecast:
                config["sourceForecast"] = source_forecast
        save(root / "retained/controller-config.json", config)
        caller = snapshot / "tests/product/codex_session_native.cjs"
        resource_name = "codex-session-restore-controller" if restore_mode else "codex-session-controller"
        app = _App(manifest, resource_name, [str(node), str(caller)], env, deadline)
        app._send(config)
        done = app._receive(deadline)
        save(root / "retained/controller-done.json", done)
        resource = app.close()
        app = None
        if (done.get("kind") != "done" or done.get("success") is not True
                or not _session_controller_exited(resource, manifest)):
            raise RuntimeError("native Node controller did not complete and release naturally")
    except BaseException as error:
        execution_error = error
    finally:
        cleanup_error = None
        native_sessions = {"preserved": False, "reason": "writer-release-unconfirmed"}
        if app is not None:
            try:
                resource = app.close()
            except BaseException as error:
                cleanup_error = error
        try:
            native_sessions = _preserve_native_sessions(root, resource, manifest)
        except BaseException as error:
            cleanup_error = cleanup_error or error
        try:
            fixture.close()
        except BaseException as error:
            cleanup_error = cleanup_error or error
        fixture_stopped = not fixture.thread.is_alive()
        post = None
        try:
            prior_after = (_input_inventory(Path(restore_inputs["priorPath"])) if restore_mode else None)
            post = {"providerRequests": len(fixture.requests), "credentialsObserved": fixture.auth_seen,
                "fixtureThreadStopped": fixture_stopped, "keepSha256After": digest(keep),
                "sourceHashesAfter": _source_hashes(), "sharedConfigAfter": _shared_config_observation(),
                "codexSha256After": digest(codex), "nodeSha256After": digest(node),
                "resourceRecorded": resource is not None, "cleanupFailure": (
                    {"type": type(cleanup_error).__name__, "message": str(cleanup_error)} if cleanup_error else None),
                "executionFailure": ({"type": type(execution_error).__name__,
                    "message": str(execution_error)} if execution_error else None),
                "nativeSessions": native_sessions,
                **({"priorInputInventoryAfter": prior_after,
                    "priorInputUnchanged": prior_after == restore_inputs["priorInventoryBefore"]}
                   if restore_mode else {})}
            save(root / "poststate.json", post)
        except BaseException as error:
            cleanup_error = cleanup_error or error
    if execution_error is not None:
        raise execution_error
    if cleanup_error is not None:
        raise RuntimeError("native integration cleanup failed; evidence retained") from cleanup_error
    result = inspect_evidence(root)
    print(json.dumps({"executed": True, "modelCalls": 0, "providerRequests": provider_requests,
                      "evidence": str(root), "inspection": result}, ensure_ascii=False))
    return result


class CodexSessionNativeOfflineTests(unittest.TestCase):
    def test_unmaterialized_response_requires_two_consistent_reads_before_first_intake(self):
        header = {"id": "new", "status": {"type": "idle"}, "ephemeral": False, "turns": [],
                  "historyMode": "paginated", "createdAt": 10, "updatedAt": 10, "recencyAt": 10}
        params = {"threadId": "new"}
        page = {**params, "sortDirection": "asc", "itemsView": "full", "limit": 1}
        error = {"code": -32600, "message":
                 "thread new is not materialized yet; thread/turns/list is unavailable before first user message"}

        def check(first=None, second=None, **change):
            ending = {**header, "createdAt": 11, "updatedAt": 11, "recencyAt": 11, **change}
            reads = []
            for i, body in enumerate([{"result": {"thread": header}}, first or {"error": error},
                                      second or {"error": error}, {"result": {"thread": ending}}], 1):
                listing = i in (2, 3)
                req = {"id": i, "method": "thread/turns/list" if listing else "thread/read",
                       "params": page if listing else params}
                reads.append((i, req, _handoff_result(req, {"id": i, **body})))
            _check_history_scans(reads, header, [], 0, 1, set())

        check()
        for problem in ({"error": {**error, "message": error["message"].replace("new", "other")}},
                        {"error": {**error, "code": -32601}}, {"error": error, "result": {}},
                        {"error": {**error, "data": {}}}, {"result": {"data": [], "nextCursor": None}}):
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                check(first=problem)
            with self.subTest(second=problem), self.assertRaises(ValueError):
                check(second=problem)
        for drift in ({"id": "other"}, {"preview": "pause"}, {"recencyAt": 10}, {"turns": [{}]},
                      {"createdAt": 9, "updatedAt": 9, "recencyAt": 9}):
            with self.subTest(drift=drift), self.assertRaises(ValueError):
                check(**drift)

    def test_source_checks_cover_both_the_original_and_a_later_writer(self):
        # The previous 12-check fixture read only the latest page, even on the second handoff.
        events = [(i, {"params": {"turn": {"id": "last"}}}) for i in (1, 2, 12, 14, 30, 33)]
        params = {"threadId": "source", "sortDirection": "desc", "limit": 1, "itemsView": "full"}
        turn = {"id": "last", "status": "completed", "itemsView": "full", "items": []}
        requests = [{"id": n, "method": "thread/turns/list", "params": params}
                    for n in (3, 4, 5, 8, 15, 17, 19, 21, 23, 34, 35, 36)]
        for previous in ([], [{**turn, "id": "earlier"}]):
            with self.subTest(previous=len(previous)):
                history = {"id": "source", "historyMode": "paginated", "turns": previous + [turn]}
                page = {"data": [{**turn, "metadata": None}], "nextCursor": "older" if previous else None}

                def verify(rows=requests, **change):
                    def ack(row):
                        return row["id"], ({**page, **change} if row["id"] == 19 else page)
                    return _check_source_reads(rows, ack, history, events, 7, 38, scan_source=False)

                self.assertEqual(verify(), {r["id"] for r in requests})
                with self.assertRaises(ValueError):
                    verify(requests[1:])
                with self.assertRaises(ValueError):
                    verify(data=[{**turn, "items": [{"type": "userMessage"}]}])
                with self.assertRaises(ValueError):
                    verify(itemsRevision="different")
                with self.assertRaises(ValueError):
                    verify(nextCursor=None if previous else "unexpected")
                with self.assertRaises(ValueError):
                    verify([*requests[:-1], {**requests[-1], "id": 38}])

    @staticmethod
    def _source_trace(count=3, *, legacy=False, scans=(10, 30, 45, 80, 100, 150)):
        turns = [{"id": str(n), "status": "completed", "itemsView": "full",
                  "items": [{"type": "userMessage", "text": str(n)}]} for n in range(count)]
        history = {"id": "source", "historyMode": "legacy" if legacy else "paginated", "turns": turns}
        events = [(i, {"params": {"turn": turns[-1]}}) for i in (1, 2, 50, 52, 120, 121)]
        requests, replies = [], {}
        # Three before creation, one before intake, five before continuation, three before release.
        for start in (10, 20, 30, 45, 60, 70, 80, 90, 100, 130, 140, 150):
            if legacy:
                requests.append({"id": start, "method": "thread/read",
                                 "params": {"threadId": "source", "includeTurns": True}})
                replies[start] = (start, {"thread": history})
                continue
            depth = count if start in scans else 1
            for offset in range(depth):
                key = start + offset
                params = {"threadId": "source", "sortDirection": "desc", "limit": 1, "itemsView": "full"}
                if offset:
                    params["cursor"] = str(key)
                requests.append({"id": key, "method": "thread/turns/list", "params": params})
                replies[key] = (key, {"data": [{**turns[-1 - offset], "metadata": None}],
                                      "itemsRevision": "version",
                                      "nextCursor": str(key + 1) if offset + 1 < count else None})

        def verify(rows, protocol=(True, True, True)):
            return _check_source_reads(rows, lambda row: replies[row["id"]], history, events, 40, 160,
                                       bind_history=protocol[1], scan_source=protocol[2])

        return requests, replies, verify

    def test_source_scan_contract_comes_from_frozen_checker_not_missing_pages(self):
        rows, _, verify = self._source_trace()
        tips = [row for row in rows if "cursor" not in row["params"]]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "retained/executed-sources/tests/product/test_codex_session_native.py"
            source.parent.mkdir(parents=True)
            old = "def _check_source_reads(): pass\nraise RuntimeError('never execute')\n"
            for text, protocol, valid in (
                    (old, (False, False, False), tips[:-1]),
                    (old + "def _handoff_result(): pass\n", (True, False, False), tips[:-1]),
                    (old + "def _handoff_result(): pass\ndef _handoff_reads_at_execution(): pass\n",
                     (True, True, False), tips),
                    (Path(__file__).read_text(encoding="utf-8"), (True, True, True), rows)):
                with self.subTest(protocol=protocol):
                    source.write_text(text, encoding="utf-8")
                    actual = _handoff_reads_at_execution(root)
                    self.assertEqual(actual, protocol)
                    for candidate in (tips[:-1], tips, rows):
                        if candidate == valid:
                            self.assertEqual(verify(candidate, actual), {row["id"] for row in valid})
                        else:
                            with self.assertRaises(ValueError):
                                verify(candidate, actual)

    def test_source_pages_match_every_turn_at_each_required_check(self):
        for count, legacy, expected in ((1, False, 12), (3, False, 24), (3, True, 12)):
            with self.subTest(count=count, legacy=legacy):
                rows, replies, verify = self._source_trace(count, legacy=legacy)
                self.assertEqual(len(verify(rows)), expected)
                for n in range(len(rows)):
                    with self.assertRaises(ValueError):
                        verify(rows[:n] + rows[n + 1:])
                    with self.assertRaises(ValueError):
                        verify(rows[:n] + [rows[n]] + rows[n:])
                if legacy:
                    replies[30] = (30, {"thread": {"turns": []}})
                else:
                    for _, page in replies.values():
                        del page["itemsRevision"]
                    self.assertEqual(len(verify(rows)), expected)
                    replies[30][1]["data"][0]["items"] = []
                with self.assertRaises(ValueError):
                    verify(rows)
        # Even with the right total count, a complete scan cannot move to an adjacent check.
        rows, _, verify = self._source_trace(scans=(10, 30, 45, 90, 100, 150))
        with self.assertRaises(ValueError):
            verify(rows)

    def test_source_page_drift_cursor_revision_and_stage_are_rejected(self):
        for key, change in ((10, {"cursor": "carry"}), (11, {"cursor": "wrong"}),
                            (12, {"sortDirection": "asc"}), (45, {"limit": True}),
                            (81, {"threadId": "other"}), (152, {"itemsView": "summary"})):
            with self.subTest(request=key, change=change), self.assertRaises(ValueError):
                rows, _, verify = self._source_trace()
                next(row for row in rows if row["id"] == key)["params"].update(change)
                verify(rows)
        for key, change in ((10, {"nextCursor": None}), (20, {"nextCursor": ""}),
                            (11, {"nextCursor": "11"}), (12, {"nextCursor": "extra"}),
                            (31, {"itemsRevision": "other"}), (70, {"itemsRevision": None}),
                            (46, {"data": []}), (81, {"data": [{}, {}]})):
            with self.subTest(response=key, change=change), self.assertRaises(ValueError):
                rows, replies, verify = self._source_trace()
                replies[key][1].update(change)
                verify(rows)
        for key, index in ((32, 40), (47, 50), (101, 99), (152, 160)):
            with self.subTest(key=key, index=index), self.assertRaises(ValueError):
                rows, replies, verify = self._source_trace()
                replies[key] = (index, replies[key][1])
                verify(rows)
        rows, replies, verify = self._source_trace()
        replies[151][1]["data"] = replies[152][1]["data"]
        with self.assertRaises(ValueError):
            verify(rows)
        rows, replies, verify = self._source_trace()
        replies[102][1]["data"][0]["items"] = [{"type": "userMessage", "text": "changed"}]
        with self.assertRaises(ValueError):
            verify(rows)
        rows, replies, verify = self._source_trace()
        del replies[152][1]["nextCursor"]
        with self.assertRaises(ValueError):
            verify(rows)

    def test_restored_reads_bind_each_history_scan_to_the_approved_thread(self):
        for paged in (False, True):
            for forecast in (False, True):
                with self.subTest(paged=paged, forecast=forecast):
                    requests, received = [], []
                    params = {"threadId": "writer"}
                    header = {"id": "writer", "ephemeral": False, "status": {"type": "idle"}}
                    if paged:
                        header["historyMode"] = "paginated"
                    turn = {"id": "prior", "itemsView": "full", "items": [], "status": "completed"}
                    history = {**header, "turns": [turn]}

                    def record(method, arguments, result):
                        key = str(len(requests))
                        requests.append({"id": key, "method": method, "params": arguments})
                        received.append({"id": key, "result": result})

                    def scan():
                        record("thread/read", params, {"thread": header})
                        if paged:
                            for _ in range(2):
                                record("thread/turns/list", {**params, "sortDirection": "asc",
                                       "itemsView": "full", "limit": 1}, {"data": [turn], "nextCursor": None})
                            record("thread/read", params, {"thread": header})
                        else:
                            record("thread/read", {**params, "includeTurns": True}, {"thread": history})

                    record("thread/resume", params, {"thread": header, "model": "fixture-no-model"})
                    record("thread/read", params, {"thread": header})
                    scan()
                    record("thread/read", {**params, "includeTurns": True}, {"thread": history})
                    for _ in range(3 if forecast else 2):
                        scan()
                    record("turn/start", params, {"turn": {"id": "next"}})

                    def verify(rows):
                        _check_restored_reads(rows, received, history, requests[0], requests[-1], forecast=forecast)

                    verify(requests)
                    with self.assertRaises(ValueError):
                        verify(requests[:-2] + requests[-1:])
                    changed = {**turn, "items": [{"type": "userMessage"}]}
                    if paged:
                        received[-3]["result"]["data"] = [changed]
                    else:
                        received[-2]["result"]["thread"] = {**history, "turns": [changed]}
                    with self.assertRaises(ValueError):
                        verify(requests)


    def test_completed_source_remains_quiet_until_the_end_of_the_trace(self):
        idle = {"method": "thread/status/changed", "params": {"threadId": "s", "status": {"type": "idle"}}}
        pause = {"method": "item/completed", "params": {"threadId": "s",
                 "item": {"type": "userMessage", "content": [{"type": "text", "text": "pause"}]}}}
        _check_quiet_source([idle, {**pause, "params": {**pause["params"], "threadId": "elsewhere"}}], "s")
        for method in ("item/completed", "rawResponseItem/completed", "turn/started", "thread/settings/updated",
                       "thread/tokenUsage/updated", "thread/compacted", "model/rerouted", "item/tool/call"):
            with self.subTest(method=method), self.assertRaisesRegex(ValueError, "source changed"):
                _check_quiet_source([idle, {**pause, "method": method}], "s")
        with self.assertRaises(ValueError):
            _check_quiet_source([{**idle, "id": "unexpected-request"}], "s")
        with self.assertRaises(ValueError):
            transfer_provider_item({}, TRANSFER_PROVIDER_REQUESTS + 1)

    def test_matching_token_counts_do_not_authorize_replaying_the_first_report(self):
        source = {"threadId": "s", "connectionId": "c"}
        def digest(value):
            return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        def event(method, **data):
            return {"method": method, "params": {"threadId": "s", "turnId": "t", **data}}
        report = event("thread/tokenUsage/updated", tokenUsage={"last": {"totalTokens": 2}})
        rows = [{"id": "create", "result": {"model": "fixture-no-model"}},
                event("turn/started", turn={"id": "t"}),
                event("item/started", item={"type": "userMessage"}),
                event("item/completed", item={"type": "userMessage"}), report, report]
        generation = digest({**source, "hostVersion": "v", "model": "fixture-no-model"})
        for kind, identity in (("turn-start", {"turn": "t", "sequence": 0}),
                               ("user-input", 1), ("user-input", 2)):
            generation = digest({"generation": generation, "kind": kind, "identity": identity})
        obs = {"observedAtMs": 10, "validUntilMs": 30010, "usageEvent": report,
               "conditions": {"contextGeneration": generation}}
        def sample(events=rows, binding=source, observation=obs):
            return _source_sample(events, len(events), "create", binding, "v", "t", observation)
        def expected(index):
            return digest({"generation": generation, "usage": report, "observed": {"at": 10, "sequence": index},
                           "remaining": None, "remainingObserved": None})
        self.assertEqual(sample(), expected(4))
        self.assertNotEqual(sample(), expected(3))
        for changed in (rows[:-1], rows + [event("model/rerouted")],
                        rows + [event("thread/compacted")], rows + [rows[2]]):
            with self.assertRaises(ValueError):
                sample(changed)
        with self.assertRaises(ValueError):
            sample(binding={**source, "connectionId": "foreign"})
        with self.assertRaises(ValueError):
            sample(observation={**obs, "validUntilMs": 30011})

    def test_source_inventory_covers_shared_dependencies_and_keeps_full_copy_history(self):
        with tempfile.TemporaryDirectory() as temp:
            snapshot = Path(temp)
            files = runtime_source_files(ROOT, SOURCE_FILES)
            added = {f"plugins/yiyuan-accord-codex/runtime/{name}.cjs"
                     for name in ("codex-connection", "codex-session", "task-checkpoint")}
            self.assertEqual(set(files), set(SOURCE_FILES) | added | {"yiyuan_accord/guardrails.py"})
            for name in files:
                target = snapshot / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, target)
            self.assertEqual(set(_source_hashes(snapshot)), set(files))
            checkpoint = snapshot / "plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs"
            checkpoint.write_bytes(checkpoint.read_bytes() + b"// changed\n")
            with self.assertRaisesRegex(ValueError, "runtime facade implementation or source form differs"):
                _source_hashes(snapshot)
            checkpoint.unlink()
            with self.assertRaises((ValueError, OSError)):
                _source_hashes(snapshot)
            # Historical full copies need no new package-local checkpoint.
            for name in ("codex-connection", "codex-session", "task-checkpoint"):
                shutil.copyfile(ROOT / f"plugins/yiyuan-accord-codex/runtime/{name}.cjs",
                                snapshot / f"runtime/{name}.cjs")
            self.assertEqual(set(_source_hashes(snapshot)), set(SOURCE_FILES))
            shutil.copyfile(ROOT / "runtime/codex-connection.cjs", snapshot / "runtime/codex-connection.cjs")
            (snapshot / "plugins/yiyuan-accord-codex/runtime/codex-connection.cjs").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "implementation digest differs"):
                _source_hashes(snapshot)

    def test_source_restore_checks_execution_identity_before_portable_reads(self):
        from unittest.mock import patch
        source_hashes = {name: "a" * 64 for name in SOURCE_FILES}
        identities = {name: {"sha256": name + "-hash"} for name in ("codex", "node")}
        version_calls = []

        def inspect(change=None):
            manifest = {"sourceHashes": dict(source_hashes), "identities": identities}
            post = {"sourceHashesAfter": dict(source_hashes),
                    "codexSha256After": "codex-hash", "nodeSha256After": "node-hash"}
            if change == "source-set-missing":
                manifest["sourceHashes"] = post["sourceHashesAfter"] = {}
            if change in ("codex-after-drift", "node-after-drift"):
                post[change.split("-", 1)[0] + "Sha256After"] = "changed"

            def version_record(root, observed, role, name):
                version_calls.append((role, name))
                return change != "version-" + role

            def portable_read(_):
                raise RuntimeError("past existing execution identity guards")

            with patch.dict(_inspect_source_restore.__globals__, {
                    "runtime_source_files": lambda *_: SOURCE_FILES,
                    "_sha": lambda _: "b" * 64 if change == "frozen-source-drift" else "a" * 64,
                    "_version_record_ok": version_record, "_ordinary_dir": portable_read}):
                _inspect_source_restore(Path("unused"), manifest, post, {}, {})

        for change in ("frozen-source-drift", "source-set-missing",
                       "codex-after-drift", "node-after-drift", "version-source", "version-node"):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "execution identity|version identity"):
                inspect(change)
        version_calls.clear()
        with self.assertRaisesRegex(RuntimeError, "past existing execution identity guards"):
            inspect()
        self.assertEqual(version_calls, [("source", "codex"), ("node", "node")])

    def test_hot_sequence_is_bound_to_original_source_without_downgrade(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "tests/product/test_codex_session_native.py"
            source.parent.mkdir(parents=True)
            for count in (10, 11):
                source.write_text(f"PROVIDER_REQUESTS = {count}\nraise RuntimeError('never execute')\n")
                observed, sequence = _bound_hot_sequence({"providerRequests": count}, root)
                self.assertEqual(observed, count)
                self.assertEqual(2 in sequence, count == 11)
            with self.assertRaisesRegex(ValueError, "differs from frozen source"):
                _bound_hot_sequence({"providerRequests": 10}, root)
            for invalid in (True, 9, 12, "11"):
                with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "unknown"):
                    _bound_hot_sequence({"providerRequests": invalid}, root)

    def test_queued_source_context_requires_native_call_and_turn_correlation(self):
        proposal = {"params": {"threadId": "source", "turnId": "turn", "callId": "proposal",
                               "tool": "accord_request_handoff"}}
        context = {"params": {**proposal["params"], "callId": "context", "tool": "accord_inspect_context"}}
        queued = {"status": "queued", "transferId": "transfer", "takeoverStarted": False,
                  "sourceWriterRetained": True}
        observed = {"schema": "yiyuan-accord-native-context-reply/v1",
                    "observation": {"conditions": {"threadId": "source", "turnId": "turn"}}}
        def pair(request, result):
            return [{"type": "function_call", "name": request["params"]["tool"],
                     "call_id": request["params"]["callId"]},
                    {"type": "function_call_output", "call_id": request["params"]["callId"],
                     "output": json.dumps(result)}]
        prior = [{"type": "message", "content": "protected input"}]
        second = prior + pair(proposal, queued)
        third = second + pair(context, observed)
        rows = [{"request": {"input": items}} for items in (prior, second, third)]
        _inspect_queued_source_context(rows, proposal, context, "transfer")
        for change in ("call", "queued", "turn", "history"):
            with self.subTest(change=change):
                changed = json.loads(json.dumps(rows))
                if change == "call": changed[2]["request"]["input"][-1]["call_id"] = "foreign"
                if change == "queued":
                    changed[1]["request"]["input"][-1]["output"] = '{}'
                    changed[2]["request"]["input"][len(second)-1]["output"] = '{}'
                if change == "turn":
                    altered = json.loads(json.dumps(observed))
                    altered["observation"]["conditions"]["turnId"] = "other-turn"
                    changed[2]["request"]["input"][-1]["output"] = json.dumps(altered)
                if change == "history": changed[2]["request"]["input"][0]["content"] = "changed"
                expected_error = {"call": "result identity", "queued": "did not follow",
                                  "turn": "another thread or turn", "history": "history differs"}[change]
                with self.assertRaisesRegex(ValueError, expected_error):
                    _inspect_queued_source_context(changed, proposal, context, "transfer")

    def test_resumed_context_check_distinguishes_prior_and_current_tool_pairs(self):
        call = {"type": "function_call", "name": "accord_inspect_context", "call_id": "same-id"}
        def output(turn):
            return {"type": "function_call_output", "call_id": "same-id", "output": json.dumps({
                "schema": "yiyuan-accord-native-context-reply/v1", "observation": {
                    "conditions": {"threadId": "source", "turnId": turn}}})}
        prior = [call, output("old-turn")]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "native/app-server").mkdir(parents=True)
            (root / "retained").mkdir()
            (root / "native/app-server/stdout.jsonl").write_text(json.dumps({"id": 1, "method": "item/tool/call",
                 "params": {"tool": "accord_inspect_context", "threadId": "source",
                            "turnId": "current-turn", "callId": "same-id"}}), encoding="utf-8")
            (root / "native/app-server/requests.jsonl").write_text(
                json.dumps({"id": 1, "result": {"success": True}}), encoding="utf-8")
            for n, item in enumerate((call, {"type": "message"}), 1):
                save(root / f"retained/provider-response-{n}.json", {
                    "transportStatus": "completed", "response": {"output": [item]}})
            path = root / "retained/provider-requests.jsonl"
            for current_turn in ("current-turn", "old-turn"):
                rows = [{"request": {"input": prior}},
                        {"request": {"input": prior + [call, output(current_turn)]}}]
                path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
                if current_turn == "current-turn":
                    _inspect_source_context_exchange(root, "source", current_turn, 2)
                else:
                    with self.assertRaisesRegex(ValueError, "context identity"):
                        _inspect_source_context_exchange(root, "source", "current-turn", 2)

    def test_raw_source_origin_requires_ack_and_persisted_tools(self):
        source = {"threadId": "known-source", "cwd": "C:/known"}
        tools = [{"name": "accord_request_handoff"}, {"name": "accord_inspect_context"}]
        start = {"id": 7, "method": "thread/start", "params": {"cwd": source["cwd"],
            "model": "fixture-no-model", "modelProvider": "accord_fixture",
            "dynamicTools": tools}}
        reply = {"id": 7, "result": {"thread": {"id": source["threadId"],
                                              "ephemeral": False}}}
        with tempfile.TemporaryDirectory() as directory:
            session = Path(directory) / "known-source.jsonl"
            session.write_text(json.dumps({"type": "session_meta", "payload": {
                "id": source["threadId"], "dynamic_tools": tools}}) + "\n")
            proof = _raw_source_origin([start], [reply], source, session)
            self.assertEqual(proof["requestId"], 7)
            with self.assertRaisesRegex(ValueError, "acknowledgement"):
                _raw_source_origin([start], [], source, session)
            with self.assertRaisesRegex(ValueError, "acknowledgement"):
                _raw_source_origin([start], [{"id": 7, "result": {"thread": {
                    "id": "other", "ephemeral": False}}}], source, session)
            session.write_text(json.dumps({"type": "session_meta", "payload": {
                "id": source["threadId"], "dynamic_tools": tools[:1]}}) + "\n")
            with self.assertRaisesRegex(ValueError, "dynamic tools"):
                _raw_source_origin([start], [reply], source, session)

    def test_persisted_tools_allow_only_host_added_null_output_schema(self):
        import subprocess
        tools = [{"name": "accord_request_handoff", "inputSchema": {"type": "object"}},
                 {"name": "accord_inspect_context"}]
        stored = [{**tool, "outputSchema": None} for tool in tools]
        typed = [{**tools[0], "outputSchema": {"type": "string"}}, tools[1]]
        cases = [
            (tools, tools, True), (stored, tools, True), (typed, typed, True),
            (typed, tools, False), (stored, typed, False), (tools, stored, False),
            (stored[::-1], tools, False), (stored[:1], tools, False),
            ([{**stored[0], "extra": None}, stored[1]], tools, False),
            ([{**stored[0], "inputSchema": {"type": "object", "outputSchema": None}},
              stored[1]], tools, False),
        ]
        for actual, expected, matches in cases:
            with self.subTest(actual=actual, expected=expected):
                self.assertEqual(_persisted_tools_match(actual, expected), matches)
        # Check both independent verifiers against the same wire-format cases.
        script = r'''
const fs = require('node:fs');
const source = fs.readFileSync(process.argv[1], 'utf8');
const match = new Function(source.slice(source.indexOf('function plain('),
  source.indexOf('function inside(')) + ';return persistedToolsMatch;')();
for (const [actual, expected, matches] of JSON.parse(fs.readFileSync(0, 'utf8'))) {
  require('node:assert/strict').equal(match(actual, expected), matches);
}
'''
        result = subprocess.run([shutil.which('node'), '-e', script,
            str(ROOT / 'tests/product/codex_session_native.cjs')], input=json.dumps(cases),
            capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_source_restore_cli_modes_cannot_be_combined(self):
        for args in (dict(source_forecast="room"), dict(source_forecast="other", source_start=True)):
            with self.assertRaisesRegex(ValueError, "source forecast requires"):
                native_integration("unused", "unused", **args)
        with self.assertRaisesRegex(ValueError, "select one restore"):
            native_integration("unused", "unused", restore_from="old",
                               restore_source_from="source")
        with self.assertRaisesRegex(ValueError, "source start cannot restore"):
            native_integration("unused", "unused", source_start=True,
                               restore_source_from="source")

    def test_retained_ledger_read_creates_no_sidecars_and_rejects_uncheckpointed_data(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'retained.sqlite'
            database = sqlite3.connect(path)
            database.execute('PRAGMA journal_mode=WAL')
            database.execute('CREATE TABLE original(value TEXT)')
            database.execute("INSERT INTO original VALUES ('preserve')")
            database.commit()
            database.close()
            before = {p.name: p.read_bytes() for p in root.iterdir()}
            readonly = _open_retained_ledger(path)
            try:
                self.assertEqual(readonly.execute('SELECT value FROM original').fetchone(), ('preserve',))
            finally:
                readonly.close()
            self.assertEqual({p.name: p.read_bytes() for p in root.iterdir()}, before)
            sidecar = path.with_name(path.name + '-wal')
            sidecar.write_bytes(b'unresolved journal evidence')
            with self.assertRaisesRegex(ValueError, 'uncheckpointed'):
                _open_retained_ledger(path)
            self.assertEqual(sidecar.read_bytes(), b'unresolved journal evidence')

    def test_restore_ledger_ignores_ordinary_shm_but_rejects_pending_wal(self):
        with tempfile.TemporaryDirectory() as directory:
            # Runner temp roots can use Windows short names or macOS /var aliases.
            path = Path(directory).resolve(strict=True) / "carrier.sqlite"
            database = sqlite3.connect(path)
            database.execute("CREATE TABLE original(value TEXT)")
            database.commit()
            database.close()
            path.with_name(path.name + "-shm").write_bytes(b"transient shared memory metadata")
            self.assertEqual(_validate_restore_ledger_sidecars(path), path)
            path.with_name(path.name + "-wal").write_bytes(b"pending transaction")
            with self.assertRaisesRegex(ValueError, "uncheckpointed"):
                _validate_restore_ledger_sidecars(path)

    def test_fixed_provider_items_support_direct_and_code_mode_shapes(self):
        direct = {"tools": [{"type": "function", "name": "accord_request_handoff"}]}
        self.assertEqual(fixed_provider_item(direct, 1)["type"], "function_call")
        context = {"tools": [{"type": "function", "name": "accord_inspect_context"}]}
        for ordinal in (2, 4):
            self.assertEqual(fixed_provider_item(context, ordinal)["name"], "accord_inspect_context")
        wrapper = {"input": [{"type": "additional_tools", "tools": [{"type": "namespace",
            "name": "functions", "tools": [{"name": "exec",
                "description": "accord_request_handoff accord_inspect_context"}]}]}]}
        self.assertEqual(fixed_provider_item(wrapper, 5)["type"], "custom_tool_call")
        self.assertIsNone(fixed_provider_item({}, 3))

    def test_cold_provider_uses_one_context_call_then_final(self):
        direct = {"tools": [{"type": "function", "name": "accord_inspect_context"}]}
        item = cold_provider_item(direct, 1)
        self.assertEqual((_provider_tool(item), item["type"]),
                         ("accord_inspect_context", "function_call"))
        self.assertIsNone(cold_provider_item({}, 2))
        with self.assertRaisesRegex(ValueError, "ordinal"):
            cold_provider_item({}, 3)

    def test_fresh_evidence_root_rejects_reuse_before_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "fresh root"):
                _fresh_root(directory)

    def test_restore_root_nesting_is_rejected_before_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            prior = Path(directory).resolve(strict=True) / "prior"
            prior.mkdir()
            (prior / "keep.txt").write_bytes(b"preserve")
            evidence = prior / "new-evidence"
            before = _input_inventory(prior)
            with self.assertRaisesRegex(ValueError, "must not be nested"):
                _restore_roots(evidence, prior)
            self.assertFalse(evidence.exists())
            self.assertEqual(_input_inventory(prior), before)

    def test_recorded_native_paths_are_portable_locators(self):
        windows = {"resourceController": "windows-job-object", "evidence": r"C:\old\evidence"}
        self.assertEqual(_recorded_relative(r"C:\old\evidence\home\sessions\one.jsonl", windows),
                         ("home", "sessions", "one.jsonl"))
        posix = {"resourceController": "posix-session-process-group", "evidence": "/old/evidence"}
        self.assertEqual(_recorded_relative("/old/evidence/retained/carrier.sqlite", posix),
                         ("retained", "carrier.sqlite"))
        with self.assertRaisesRegex(ValueError, "outside"):
            _recorded_relative(r"D:\foreign\one.jsonl", windows)

    def test_recorded_windows_namespace_paths_preserve_root_boundaries(self):
        ordinary = r"C:\old\evidence"
        extended = "\\\\?\\" + ordinary
        for root in (ordinary, extended):
            manifest = {"resourceController": "windows-job-object", "evidence": root}
            for candidate in (ordinary, extended):
                self.assertEqual(_recorded_relative(candidate + r"\home\sessions\one.jsonl", manifest),
                                 ("home", "sessions", "one.jsonl"))
            for invalid in (r"\\?\D:\foreign\one.jsonl", r"\\?\C:\old\evidence-other\one.jsonl",
                            r"\\.\C:\old\evidence\one.jsonl", r"\\?\GLOBALROOT\Device\HarddiskVolume1\file", ordinary,
                            ordinary + r"\home\..\..\outside.jsonl"):
                with self.subTest(root=root, invalid=invalid), self.assertRaises(ValueError):
                    _recorded_relative(invalid, manifest)
        unc = {"resourceController": "windows-job-object", "evidence": r"\\server\share\evidence"}
        self.assertEqual(_recorded_relative(r"\\?\UNC\server\share\evidence\file", unc), ("file",))
        with self.assertRaises(ValueError):
            _recorded_relative(r"\\?\UNC\foreign\share\evidence\file", unc)
        with self.assertRaises(ValueError):
            _recorded_relative(r"\\?\UNC\server\other-share\evidence\file", unc)
        with self.assertRaises(ValueError):
            _recorded_relative("/old/evidence/../outside", {
                "resourceController": "posix-session-process-group", "evidence": "/old/evidence"})

    def test_native_caller_accepts_namespace_alias_without_relaxing_file_checks(self):
        import subprocess
        script = r'''
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path').win32;
const source = fs.readFileSync(process.argv[1], 'utf8');
let file = true, symlink = false, redirected = false;
const checked = {statSync: () => ({isFile: () => file}),
  lstatSync: () => ({isSymbolicLink: () => symlink}),
  realpathSync: value => redirected ? 'C:\\outside\\file' : value};
const helpers = new Function('fs', 'path',
  source.slice(source.indexOf('function plain('), source.indexOf('function completed(')) +
  ';return {existingInside, relativeNativePath: typeof relativeNativePath === "function" ? relativeNativePath : null};')(checked, path);
const root = 'C:\\evidence\\sessions';
const native = '\\\\?\\C:\\evidence\\sessions\\one.jsonl';
assert.equal(helpers.existingInside(root, native, 'test'), native);
assert.equal(helpers.relativeNativePath(root, native), 'one.jsonl');
for (const invalid of ['\\\\?\\D:\\foreign\\file', '\\\\?\\C:\\evidence\\other\\file', root]) {
  assert.throws(() => helpers.existingInside(root, invalid, 'test'));
}
file = false; assert.throws(() => helpers.existingInside(root, native, 'test')); file = true;
symlink = true; assert.throws(() => helpers.existingInside(root, native, 'test')); symlink = false;
redirected = true; assert.throws(() => helpers.existingInside(root, native, 'test'));
'''
        result = subprocess.run([shutil.which('node'), '-e', script,
            str(ROOT / 'tests/product/codex_session_native.cjs')], capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    if "--native-codex" in sys.argv:
        parser = argparse.ArgumentParser()
        parser.add_argument("--native-codex", required=True)
        parser.add_argument("--evidence", required=True)
        parser.add_argument("--restore-from")
        parser.add_argument("--source-start", action="store_true")
        parser.add_argument("--source-forecast", choices=FORECAST_VARIANTS)
        parser.add_argument("--restore-source-from")
        args = parser.parse_args()
        native_integration(args.native_codex, args.evidence, args.restore_from,
                           args.source_start, args.restore_source_from, args.source_forecast)
    elif "--inspect-evidence" in sys.argv:
        parser = argparse.ArgumentParser()
        parser.add_argument("--inspect-evidence", required=True)
        args = parser.parse_args()
        print(json.dumps(inspect_evidence(args.inspect_evidence), ensure_ascii=False))
    else:
        unittest.main()
