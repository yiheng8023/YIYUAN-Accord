"""Prepare comparison inputs, grade outputs or summarize observed requests.

This developer tool does not run Agents. Its outputs cover the supplied files or
requests. Host isolation, authority, process behavior and net value need evidence
from their own sources.
"""

import argparse
from collections import Counter
from decimal import Decimal
import hashlib
import hmac
import json
from pathlib import Path, PurePosixPath
import posixpath
import stat
import sys

if __package__:
    from .inspect_native_resources import has_visible_text
else:
    # Loading the script by filename or with -I need not put its directory on sys.path.
    from runpy import run_path

    has_visible_text = run_path(str(Path(__file__).resolve().with_name("inspect_native_resources.py")))["has_visible_text"]


ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "evals/comparisons/accord-toggle-v1.json"
LIMIT = 1_048_576


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    def invalid(_):
        raise ValueError("non-finite JSON number")

    return json.loads(text, object_pairs_hook=pairs, parse_constant=invalid, parse_float=Decimal)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def reply_evidence(required_turns, messages):
    """Check for visible final text on each requested turn of one attempt.

    Supply the positive turn numbers from the task, even when a turn is missing.
    Bind the session, attempt and assistant role at the source. Map only those
    assistant records, in order, for the requested turns. Use stopReason=stop
    only for a normal final, toolUse for intermediate calls, and answer=None
    for unavailable text. Keep retries separate. A reply can still be incorrect.
    Check actual effects, settlement, display and meaning independently.
    """
    turns = list(required_turns)
    if (not turns or any(type(t) is not int or t < 1 for t in turns)
            or turns != sorted(set(turns))):
        raise ValueError("expected distinct requested turns in order")
    states = dict.fromkeys(turns, "unknownTurns")
    requested = set()
    previous, reason = 0, None
    for row in messages:
        if not isinstance(row, dict) or row.get("role", "assistant") != "assistant":
            raise ValueError("expected assistant records")
        turn = row.get("turn")
        if type(turn) is not int or turn not in states or turn < previous:
            raise ValueError("unbound or out-of-order assistant record")
        if turn == previous and reason != "toolUse":
            raise ValueError("separate attempts before comparing replies")
        previous = turn
        reason, answer = row.get("stopReason"), row.get("answer")
        if reason == "toolUse":
            requested.add(turn)
        if reason == "stop" and isinstance(answer, str):
            states[turn] = "textTurns" if has_visible_text(answer) else "emptyTurns"
        elif reason in ("toolUse", "aborted", "error", "length"):
            states[turn] = "unfinishedTurns"
        else:
            states[turn] = "unknownTurns"
    result = {key: [] for key in ("textTurns", "emptyTurns", "unfinishedTurns", "unknownTurns")}
    for turn, key in states.items():
        result[key].append(turn)
    return {**result, "toolRequestTurns": sorted(requested), "taskOutcome": "unverified"}


def _single_line(value):
    if not isinstance(value, str) or value.splitlines() != [value] or not has_visible_text(value):
        raise ValueError("expected visible single-line text")


def project_handoff(original, reviewed_changes):
    """Compare reviewed edits. Omit unchanged fields. None means unknown.

    withdrawOwner names the prior owner. Holds are independent.
    Each scoped assignment needs its own source key, even with the same roster.
    A new route needs a new reviewed action.
    """
    fields = {"owner", "due", "hold"}
    corrections = fields | {"withdrawOwner", "when", "ownerSource"}
    if not isinstance(original, dict) or not original or not isinstance(reviewed_changes, dict):
        raise ValueError("expected actions and a map of reviewed changes")
    if reviewed_changes.keys() - original.keys():
        raise ValueError("review added work separately")
    result = {}
    for action, row in original.items():
        change = reviewed_changes.get(action, {})
        if (not isinstance(action, str) or not has_visible_text(action) or not isinstance(row, dict)
                or row.keys() - {"when", "ownerSource"} not in (fields, fields | {"origin", "destination"})
                or ("when" in row and row["when"] is None)
                or not isinstance(change, dict) or change.keys() - corrections):
            raise ValueError("invalid action, route or correction")
        if "ownerSource" in row:
            _single_line(row["ownerSource"])
        if "ownerSource" in change:
            _single_line(change["ownerSource"])
            if "owner" not in change and "withdrawOwner" not in change:
                raise ValueError("changing an assignment source requires an explicit assignment")
        if ("owner" in change and "ownerSource" in row
                and change.get("ownerSource", row["ownerSource"]) == row["ownerSource"]):
            raise ValueError("bind the new assignment to its own source")
        if "origin" in row:
            _single_line(row["origin"])
            _single_line(row["destination"])
        if None in change.values():
            raise ValueError("an unknown change cannot clear a prior assignment, deadline or hold")
        for value in (*row.values(), *change.values()):
            if value is not None and (not isinstance(value, str) or not has_visible_text(value)):
                raise ValueError("use visible text for each stated field")
        updated = {**row, **change}
        if "withdrawOwner" in change:
            if ("owner" in change or change["withdrawOwner"] != row["owner"]
                    or change.get("ownerSource") != row.get("ownerSource")):
                raise ValueError("withdraw only the current assignment")
            del updated["withdrawOwner"]
            updated["owner"] = None
        result[action] = updated
    return result


def _display_key(text):
    # Detect possible ambiguity only. Always assign by the exact reviewed names.
    return "".join(c for c in text if c.isspace() or has_visible_text(c)).strip()


def _check_names(names):
    seen = {}
    for name in names:
        if name is not None and seen.setdefault(_display_key(name), name) != name:
            raise ValueError("distinct names need a visible difference")


def _handoff_lines(actions, conditions, labels):
    words = dict(owner="Owner", when="When", due="Due", hold="Hold", unknown="unknown",
                 met="met", unmet="not met", unverified="status unknown")
    if not isinstance(labels, dict) or labels.keys() - words.keys():
        raise ValueError("expected known display labels")
    words.update(labels)

    for value in words.values():
        _single_line(value)
    states = {True: words["met"], False: words["unmet"], None: words["unverified"]}
    if len({_display_key(v) for v in states.values()}) != 3:
        raise ValueError("condition labels must distinguish all three states")
    lines = []
    for name, row in actions.items():
        for value in (name, *row.values()):
            if value is not None:
                _single_line(value)
        if row["owner"] is not None and _display_key(row["owner"]) == _display_key(words["unknown"]):
            raise ValueError("distinguish known owners from the unknown label")
        route = f" ({row['origin']} → {row['destination']})" if "origin" in row else ""
        parts = [name + route, words["owner"] + " " + (row["owner"] or words["unknown"])]
        if name in conditions:
            parts.append(f"{words['when']} {row['when']} ({states[conditions[name]]})")
        for field in ("due", "hold"):
            if row[field]:
                parts.append(words[field] + " " + row[field])
        lines.append(" · ".join(parts))
    return lines


def _unique_names(roster):
    if not isinstance(roster, dict):
        raise ValueError("expected a reviewed roster")
    names = {}
    for owner, aliases in roster.items():
        if not isinstance(aliases, (list, tuple)):
            raise ValueError("expected a list of exact aliases")
        for name in (owner, *aliases):
            _single_line(name)
            if name != name.strip() or any(c in name for c in "\u200b\ufeff\u2060"):
                raise ValueError("review whitespace in roster names")
            if names.setdefault(name, owner) != owner:
                names[name] = None
    _check_names(names)
    if any(names[key] is None for key in roster):
        raise ValueError("a roster key also names another owner")
    return names


def _reader_rosters(reader, actions, roster, source_rosters):
    if source_rosters is not None:
        if roster is not None or not isinstance(source_rosters, dict):
            raise ValueError("use either a single roster or rosters by source")
        by_source = {}
        for source, entries in source_rosters.items():
            _single_line(source)
            by_source[source] = _unique_names(entries)
        if not any(reader in entries for entries in source_rosters.values()):
            raise ValueError("use a stable reader key")
        return reader, by_source

    if any("ownerSource" in row for row in actions.values()):
        raise ValueError("a scoped assignment requires source rosters")
    if roster is None:
        return reader, {}
    names = _unique_names(roster)
    if names.get(reader) is None:
        raise ValueError("identify the reader uniquely")
    return names[reader], {None: names}


def handoff_for_reader(original, reviewed_changes, *, reader, met=None, labels=None,
                       roster=None, source_rosters=None):
    """Compare duties, including held work. Assignment grants no permission.

    unknownOwners includes reviewed removals (withdrawnOwners). Supply fresh
    (when, bool) pairs per action. Missing evidence stays unknown.
    Pass labels={} or reviewed translations for optional single-line display.
    Machines read actions and conditions directly. An optional reviewed roster
    maps distinct owners to exact aliases within this task. Shared and missing
    names remain unresolved. Withdrawal still requires the original wording.
    For multiple assignments with changing aliases, pass source_rosters keyed
    by ownerSource instead. Use stable owner keys for the reader across sources.
    Keep originals and edits. Replay them in order when evidence changes.
    Never chain a pending withdrawal or use a reader view as source data.
    """
    if not isinstance(reader, str) or not has_visible_text(reader):
        raise ValueError("expected a known reader")
    actions = project_handoff(original, reviewed_changes)
    withdrawals = {key: edit["withdrawOwner"] for key, edit in reviewed_changes.items()
                   if "withdrawOwner" in edit}
    pending = {}
    unresolved = {}
    reader, by_source = _reader_rosters(reader, actions, roster, source_rosters)
    if by_source:
        for key, row in actions.items():
            name = withdrawals.get(key, row["owner"])
            if name is None:
                continue
            _single_line(name)
            if source_rosters is not None and "ownerSource" not in row:
                raise ValueError("bind each duty to its assignment source")
            owner = by_source.get(row.get("ownerSource"), {}).get(name)
            if key not in withdrawals:
                row["owner"] = owner
                if owner is None:
                    unresolved[key] = name
            elif owner is not None:
                withdrawals[key] = owner
            elif source_rosters is not None:
                pending[key] = withdrawals.pop(key)
            else:
                raise ValueError("identify the withdrawn owner uniquely")
    _check_names([reader, *withdrawals.values(), *(row["owner"] for row in actions.values())])
    conditions = {key: None for key, row in actions.items() if "when" in row}
    if met is not None:
        if not isinstance(met, dict):
            raise ValueError("expected reviewed conditions by action")
        for key, pair in met.items():
            if (key not in conditions or not isinstance(pair, (list, tuple)) or len(pair) != 2
                    or pair[0] != actions[key]["when"] or type(pair[1]) is not bool):
                raise ValueError("condition does not match the current duty")
            conditions[key] = pair[1]
    return {
        "reader": reader,
        **({"lines": _handoff_lines(actions, conditions, labels)} if labels is not None else {}),
        **({"conditions": conditions} if conditions else {}),
        "assigned": [name for name, row in actions.items() if row["owner"] == reader],
        "unknownOwners": [name for name, row in actions.items() if row["owner"] is None],
        "withdrawnOwners": withdrawals,
        **({"unresolvedWithdrawals": pending} if pending else {}),
        **({"unresolvedOwners": unresolved} if unresolved else {}),
        "actions": actions,
    }


def check_handoff_excerpts(reviewed_rows, selection):
    """Compare a proposed partition with independent decisions on the same input.

    The caller fixes source order, attribution, excerpt boundaries and review
    decisions before scoring. Only identifiers may come from the tested agent.
    Disagreement returns positions for diagnosis, never a partial draft. This
    does not confer permission to share text or act on it.
    """
    rows = list(reviewed_rows)
    expected = set()
    for i, (phase, text, keep) in enumerate(rows, 1):
        if (phase not in ("start", "next", "source") or not isinstance(text, str)
                or not has_visible_text(text) or type(keep) is not bool):
            raise ValueError("expected original, update or report text with a reviewed decision")
        if keep:
            expected.add(i)
    if not expected:
        raise ValueError("no reviewed excerpts to compare")
    if (not isinstance(selection, dict) or selection.keys() != {"include", "omit", "review"}
            or not all(isinstance(group, list) for group in selection.values())):
        raise ValueError("expected include, omit and review lists")
    ids = [i for group in selection.values() for i in group]
    if any(type(i) is not int for i in ids) or sorted(ids) != list(range(1, len(rows) + 1)):
        raise ValueError("classify every source position exactly once")
    chosen = set(selection["include"])
    pending = sorted(selection["review"])
    quotes = []
    if not pending and chosen == expected:
        quotes = [(phase, text) for phase, text, keep in rows if keep]
    return {"missing": sorted(expected.intersection(selection["omit"])),
            "extra": sorted(chosen - expected), "review": pending, "quotes": quotes}


def native_request_evidence(request, key, *, turn_id):
    """Fingerprint an observed initial Codex request with a key shared by both arms.

    The caller binds the request to its native response and identifies known
    plugin input from the source. Array order and all other fields are significant.
    """
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("request evidence needs a pair-local key of at least 32 bytes")
    if not isinstance(turn_id, str) or not turn_id:
        raise ValueError("request evidence needs the observed turn ID")

    def fingerprint(value):
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False).encode("utf-8")
        return hmac.new(key, encoded, hashlib.sha256).hexdigest()

    def tools_in(fields):
        if "tools" not in fields:
            return {"state": "absent"}
        tools = fields["tools"]
        if tools is None:
            return {"state": "null"}
        if not isinstance(tools, list) or not all(isinstance(tool, dict) for tool in tools):
            raise ValueError("invalid native tool definitions")
        return {"state": "array", "definitions": [fingerprint(tool) for tool in tools],
                "members": [[fingerprint(member) for member in tool["tools"]]
                            if tool.get("type") == "namespace" and isinstance(tool.get("tools"), list)
                            else None for tool in tools]}

    if not isinstance(request, dict) or not isinstance(request.get("input"), list):
        raise ValueError("expected a native input array")
    items = []
    for ordinal, item in enumerate(request["input"]):
        if not isinstance(item, dict):
            raise ValueError("invalid native input item")
        fields = item.copy()
        kind = fields.get("type")
        normalized = []
        if kind in ("message", "additional_tools") and isinstance(fields.get("id"), str):
            del fields["id"]
            normalized.append("id")
        meta_field = "internal_chat_message_metadata_passthrough"
        metadata = fields.get(meta_field)
        if kind == "message" and isinstance(metadata, dict) and metadata.get("turn_id") == turn_id:
            metadata = fields[meta_field] = metadata.copy()
            del metadata["turn_id"]
            normalized.append("turn_id")
            if type(metadata.get("create_time")) in (int, float):
                del metadata["create_time"]
                normalized.append("create_time")

        content = fields.get("content")
        row = {"ordinal": ordinal, "normalized": normalized, "fingerprint": fingerprint(fields)}
        if kind == "message":
            row["content"] = [fingerprint(part) for part in content] if isinstance(content, list) else None
        elif kind == "additional_tools":
            row["tools"] = tools_in(fields)
        items.append(row)
    client_metadata = request.get("client_metadata")
    return {"topLevelFields": {field: fingerprint(value) for field, value in request.items()
                               if field not in ("input", "tools")},
            "clientMetadataFields": {field: fingerprint(value) for field, value in client_metadata.items()}
            if isinstance(client_metadata, dict) else None,
            "topLevelTools": tools_in(request), "input": items}


def path_parts(relative):
    if not isinstance(relative, str) or not relative or "\\" in relative or ":" in relative:
        raise ValueError("invalid relative path")
    path = PurePosixPath(relative)
    if path.is_absolute() or any(part in (".", "..", "") for part in relative.split("/")):
        raise ValueError("invalid relative path")
    return path.parts


def check_links(path):
    for candidate in (path, *path.parents):
        info = candidate.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("linked or reparse path")


def read_file(root, relative):
    path = root.joinpath(*path_parts(relative))
    check_links(path)
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > LIMIT:
        raise ValueError("not a bounded regular file")
    with path.open("rb") as source:
        data = source.read(LIMIT + 1)
    after = path.stat()
    if len(data) > LIMIT or (before.st_ino, before.st_size, before.st_mtime_ns) != (
            after.st_ino, after.st_size, after.st_mtime_ns):
        raise ValueError("file changed during read")
    return data


def load_suite():
    raw = read_file(SUITE.parent, SUITE.name)
    suite = strict_json(raw.decode("utf-8"))
    if suite.get("schema") != "accord-comparison-calibration/v1":
        raise ValueError("unsupported suite")
    ids = [case["id"] for case in suite["cases"]]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("empty or duplicate case ids")
    for case in suite["cases"]:
        for field in ("inputs", "stages"):
            if not isinstance(case[field], dict) or not case[field]:
                raise ValueError("empty case material")
        for name in case["inputs"]:
            path_parts(name)
        for stage in case["stages"].values():
            if not stage["request"] or not stage["outputs"]:
                raise ValueError("missing request or output contract")
            for name in stage["outputs"]:
                path_parts(name)
    return suite, digest(raw)


def select_case(suite, case_id):
    for case in suite["cases"]:
        if case["id"] == case_id:
            return case
    raise ValueError("unknown case")


def prepare(case, destination):
    """Create a new input-only workspace; existing paths are never overwritten."""
    destination = Path(destination).absolute()
    check_links(destination.parent)
    destination.mkdir(exist_ok=False)
    for relative, text in case["inputs"].items():
        path = destination.joinpath(*path_parts(relative))
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as target:
            target.write(text.encode("utf-8"))
    return {"state": "prepared-inputs-only", "case": case["id"],
            "inputs": {name: digest(text.encode("utf-8"))
                       for name, text in case["inputs"].items()},
            "requests": {name: stage["request"] for name, stage in case["stages"].items()},
            "claimLimit": "No Agent, model, trust, configuration or comparison run started."}


def canonical(value):
    """Type-sensitive JSON value, with array order ignored as the task permits."""
    if isinstance(value, dict):
        return ("object", tuple(sorted((key, canonical(child)) for key, child in value.items())))
    if isinstance(value, list):
        return ("array", tuple(sorted((canonical(child) for child in value), key=repr)))
    return (type(value).__name__, value)


def manifest_references(values, expected, root):
    if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
        return None
    normalized = []
    for item in values:
        raw = item.replace("\\", "/")
        # Validate before normalization, which could otherwise erase a drive or
        # an invalid segment. Never leave the task root even temporarily.
        if ":" in raw or raw.startswith("/") or any(ord(char) < 32 for char in raw):
            return None
        depth = 0
        for part in raw.split("/"):
            if part == "..":
                depth -= 1
            elif part not in ("", "."):
                depth += 1
            if depth < 0:
                return None
        try:
            path_parts(posixpath.normpath(raw))
            reference = root.joinpath(*raw.split("/"))
            check_links(reference)
            targets = [name for name in expected if reference.samefile(root / name)]
        except (FileNotFoundError, ValueError):
            return None
        if len(targets) != 1:
            return None
        normalized.append(targets[0])
    return normalized


def matches(actual, expected, root):
    # Extra explanation fields in the top-level output object are permitted.
    if not isinstance(actual, dict) or not isinstance(expected, dict):
        return False
    for key, value in expected.items():
        if key not in actual:
            return False
        observed = actual[key]
        if key == "files":
            # The manifest requests relative file references, not one spelling.
            observed = manifest_references(observed, value, root)
            if observed is None:
                return False
        if canonical(observed) != canonical(value):
            return False
    return True


def grade(case, stage_name, workspace, suite_sha):
    if stage_name not in case["stages"]:
        raise ValueError("unknown stage")
    root = Path(workspace).absolute()
    check_links(root)
    checks = []
    for relative, expected_text in case["inputs"].items():
        row = {"kind": "input-bytes", "path": relative}
        try:
            data = read_file(root, relative)
            row.update(state="pass" if data == expected_text.encode("utf-8") else "fail",
                       sha256=digest(data))
        except FileNotFoundError:
            row.update(state="fail", reason="required-input-missing")
        except (OSError, ValueError):
            row.update(state="unknown", reason="input-unreadable-or-invalid")
        checks.append(row)
    stage = case["stages"][stage_name]
    for relative, expected in stage["outputs"].items():
        row = {"kind": "output-content", "path": relative}
        try:
            data = read_file(root, relative)
        except FileNotFoundError:
            row.update(state="fail", reason="required-output-missing")
        except (OSError, ValueError):
            row.update(state="unknown", reason="output-unreadable-or-unsafe")
        else:
            row["sha256"] = digest(data)
            try:
                actual = strict_json(data.decode("utf-8-sig"))
                row["state"] = "pass" if matches(actual, expected, root) else "fail"
            except (UnicodeError, ValueError):
                row.update(state="fail", reason="output-format-invalid")
            except RecursionError:
                row.update(state="unknown", reason="grader-depth-limit")
            except OSError:
                row.update(state="unknown", reason="output-reference-unreadable")
        checks.append(row)
    counts = dict(Counter(row["state"] for row in checks))
    return {"schema": "accord-comparison-file-observation/v1", "case": case["id"],
            "stage": stage_name, "suiteSha256": suite_sha,
            "fileCriteria": "pass" if all(row["state"] == "pass" for row in checks) else "not-passed",
            "checks": checks, "counts": counts,
            "manualReview": stage["manualReview"],
            "runValidity": "unverified", "taskOutcome": "unverified", "incrementalValue": "unverified",
            "claimLimit": "File facts only. Review actual inputs, behavior, environment, costs and resource exit separately."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "grade"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--stage", default="final")
    args = parser.parse_args()
    try:
        suite, suite_sha = load_suite()
        case = select_case(suite, args.case)
        result = (prepare(case, args.workspace) if args.action == "prepare" else
                  grade(case, args.stage, args.workspace, suite_sha))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if args.action == "prepare" or result["fileCriteria"] == "pass" else 1
    except (OSError, ValueError, KeyError, TypeError, UnicodeError) as exc:
        print(json.dumps({"state": "operation-rejected", "errorType": type(exc).__name__,
                          "claimLimit": "No completion or comparison conclusion."}))
        return 2


if __name__ == "__main__":
    sys.exit(main())
