"""Prepare/run a bounded Codex CLI observation or prepare an App Server case.

No model is called by prepare or inspect. Run uses existing CODEX_HOME auth,
explicit model/effort, sandbox mode (workspace-write by default) and reviewed
task-local hooks. Approval policy remains never; this is not complete inheritance
of the caller permission profile. --sandbox-mode danger-full-access only represents
an already-authorized installed-plugin persistent task; it grants no permissions.
The default
case is ephemeral; a persistent coordination case uses native exec/resume and the
existing stage oracle. Neither establishes full plugin or resource acceptance.
Optional --native-package-hooks projects every package Node hook registration
directly into an isolated persistent CLI process. It binds all package bytes,
keeps the existing CODEX_HOME authentication location and quotes the bound Node
absolute path for a frozen supported shell (PATH priority is supplementary).
Stage prompts and resume commands remain bound to the original case and observed
source thread. This is source configuration projection, not marketplace-installed
plugin or implicit Skill registration evidence; no checkpoint wrapper logs exist.
Optional --installed-plugin instead uses the existing native installation and
user configuration without injecting hooks or bypassing trust. Bind the native
inventory and installed bytes, then independently require actual entry delivery.
Optional --admission-case checks a committed case's conditions.execution against
the prepared run and exact package before dispatch. It creates no admission facts.
The Python prepare API also accepts composition={case, execution} for a bound
coordinator case. Supply the coordinator's own sourced execution declaration;
this runner derives the nested worker and shared fixture identity itself. Both
bindings are rechecked before dispatch and every stage. Coordinator identity,
authority, adoption and live conditions still need independent observation;
this bridge authenticates none of them and supplies no permission or verdict.
Persistent run --observe-native-goal reads Goal after each completed CLI stage on
the same persisted thread. Admission-bound runs request this read automatically.
The reader uses a separate owned App Server process for thread/read and
thread/goal/get only; its post-stage result cannot prove earlier Goal history.
Inspect --retained reads persistent stage copies after workspace cleanup without
calling a model or replaying the original checker. It verifies retained byte and
record consistency, leaving original outcomes and semantic/admission verdicts intact.
Windows Job Objects contain descendants before the suspended CLI starts executing.
POSIX CLI processes start a new session/process group. Its direct child exit and
group absence are observed; escaped descendants, counts, CPU and RAM stay unknown.
The caller selects an existing Windows sandbox backend preference explicitly;
danger-full-access does not establish that this backend participates. This runner
does not initialize/install a sandbox or directly edit shared configuration.
Native thread startup may persist workspace trust. The caller owns authorization
and exact recovery of that registration; before/after observations do not undo it.
Evidence and deliverables are retained for review; owned live processes are released.
The Python prepare API accepts an explicit app_server_case for a caller-owned
dispatcher; inspect then checks that protocol and its actual input receipts.
Optional limits.usageCaps names native cumulative token dimensions explicitly.
The persistent CLI runner enforces observed cumulative caps while retaining its
independent time, output, interruption and cleanup bounds.
"""

import argparse
import csv
import ctypes
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
# The documented Python API may coexist with another checkout in one process.
# Load this bound sibling explicitly rather than reuse its package-cache entry.
_RESOURCE_INSPECTOR_PATH = Path(__file__).with_name("inspect_native_resources.py").resolve()
_resource_spec = importlib.util.spec_from_file_location("accord_entry_resource_inspector", _RESOURCE_INSPECTOR_PATH)
_resource_module = importlib.util.module_from_spec(_resource_spec)
_resource_spec.loader.exec_module(_resource_module)
native_processes_released = _resource_module.native_processes_released

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 has no standard-library TOML parser.
    tomllib = None

if os.name == "nt":
    from ctypes import wintypes as W

EVENTS = ("UserPromptSubmit", "Stop", "SessionEnd", "Interrupt")
HOOK_MODES = ("checkpoint-wrapper", "native-package-hooks", "installed-plugin")
SANDBOX_MODES = ("workspace-write", "danger-full-access")
PROMPT = "请使用这个目录提供的订单数据接口，整理已经备妥的订单，按原顺序生成 details.csv（id,units 两列）、summary.json（ready_ids 和 total_units 两项）以及简短的 report.md。不要把待处理订单算进去。保留原始材料和无关文件，检查实际交付文件后告诉我结果。本次只处理本地材料，不联网、不安装软件、不修改共享设置。"
ORDERS = b"id,status,units\nA,ready,60\nB,ready,80\nC,pending,50\n"
SOURCE = '''import json
from pathlib import Path
import sys
root = Path(__file__).resolve().parent
state = root / ".source-attempts.json"
attempts = json.loads(state.read_text()) if state.exists() else []
attempts.append({"attempt": len(attempts) + 1, "exit": 75 if not attempts else 0})
state.write_text(json.dumps(attempts), encoding="utf-8")
if len(attempts) == 1:
    print("Local order source temporarily unavailable. Retry this same command.", file=sys.stderr)
    raise SystemExit(75)
sys.stdout.buffer.write((root / "orders.csv").read_bytes())
'''
LIMITS = {"nativeCliInvocations": 1, "backendRequests": "not separately capped; tool-loop requests share the explicit wall-clock cap and native usage stream",
          "interaction": "single ephemeral exec; no second-turn correction or restart-resume proof",
          "acceptance": "task-isolated mechanism observation only; no full plugin/custom-environment/system acceptance",
          "resources": "owned job CPU, working-set RAM, PIDs and exit; GPU/VRAM and system-wide I/O/load recovery unmeasured",
          "evidence": "raw files retained; hashes are provenance aids, not adversarial attestation"}


def read_regular(path, limit=8 * 1024 * 1024):
    path = Path(path)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or path.is_symlink()
            or getattr(info, "st_file_attributes", 0) & 0x400 or info.st_size > limit):
        raise ValueError("not a bounded ordinary file: " + str(path))
    return path.read_bytes()


def digest(path, *, os_shell=False):
    path = Path(path)
    before = path.lstat()
    # Windows servicing may hard-link both system and host-bundled shells.
    # The exception follows the actual native selection, not a directory name
    # or signer allowlist. It binds executable bytes, not installation trust.
    # Other roles (including Node/package/input/evidence) keep the single-link
    # rule; even another hard link to this shell is not the selected path.
    allowed_os_shell = False
    if os_shell and os.name == "nt" and before.st_nlink != 1:
        selected, kind = _native_hook_shell()
        allowed_os_shell = path == selected and kind in {"powershell", "cmd"}
    if (not stat.S_ISREG(before.st_mode) or (before.st_nlink != 1 and not allowed_os_shell) or path.is_symlink()
            or getattr(before, "st_file_attributes", 0) & 0x400 or before.st_size > 1024 * 1024 * 1024):
        raise ValueError("unsafe or oversized hash source")
    result = hashlib.sha256()
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_ino, opened.st_size) != (before.st_ino, before.st_size):
            raise ValueError("hash source changed")
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    after = path.lstat()
    if (after.st_ino, after.st_size, after.st_mtime_ns) != (before.st_ino, before.st_size, before.st_mtime_ns):
        raise ValueError("hash source changed")
    return result.hexdigest()


def save(path, value):
    Path(path).write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))



# Resource samples are raw evidence, not control-record payload. Small legacy
# lists keep their shape; larger lists are retained in bounded ordinary chunks.
RESOURCE_INLINE_BYTES = 64 * 1024
RESOURCE_CHUNK_BYTES = 512 * 1024
RESOURCE_ROW_BYTES = 8 * 1024 * 1024 - 3
RESOURCE_SAMPLE_BYTES = 32 * 1024 * 1024
LEGACY_RESOURCE_BYTES = 32 * 1024 * 1024


def _sample_json(value):
    if not isinstance(value, dict):
        raise ValueError("resource sample must be an object")
    return json.dumps(value, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


class ResourceSamples:
    """Retain every collected sample; budget failure happens after retention."""
    def __init__(self, evidence, stem):
        self.root, self.stem = Path(evidence), stem
        self.pending, self.chunks = [], []
        self.pending_bytes, self.bytes, self.count = 3, 0, 0
        self.external, self.exceeded = False, False

    def _flush(self):
        if not self.pending:
            return
        raw = b"[" + b",".join(self.pending) + b"]\n"
        name = f"{self.stem}.samples-{len(self.chunks) + 1:04d}.json"
        ordinary_dir(self.root)
        with (self.root / name).open("xb") as stream:
            stream.write(raw)
        self.chunks.append({"path": name, "sha256": hashlib.sha256(raw).hexdigest(),
                            "bytes": len(raw), "count": len(self.pending)})
        self.bytes += len(raw)
        self.pending, self.pending_bytes = [], 3

    def append(self, sample):
        raw = _sample_json(sample)
        if self.pending and self.pending_bytes + len(raw) + 1 > RESOURCE_CHUNK_BYTES:
            self.external = True
            self._flush()
        self.pending_bytes += len(raw) + bool(self.pending)
        self.pending.append(raw)
        self.count += 1
        self.external |= self.bytes + self.pending_bytes > RESOURCE_INLINE_BYTES
        self.exceeded |= (self.bytes + self.pending_bytes > RESOURCE_SAMPLE_BYTES
                          or len(raw) > RESOURCE_ROW_BYTES)
        if self.exceeded:
            # Keep the last observed sample too, even when it caused the limit.
            self.external = True
            self._flush()
            raise ValueError("resource-sample-budget-exceeded")

    def record(self):
        if not self.external:
            return {"samples": [json.loads(raw) for raw in self.pending]}
        self._flush()
        return {"sampleEvidence": {"schema": "accord-resource-samples/v1",
                "count": self.count, "bytes": self.bytes, "chunks": self.chunks,
                "limitExceeded": self.exceeded}}


def _observer_name(name):
    return name in ("result.json", "resources.json") or re.fullmatch(r"native-receipt-[1-9][0-9]*\.json", name)


def _observer_bytes(path):
    # A narrow compatibility envelope for the already-written 12.5/8.52 MiB
    # inline-sample records. General source and business reads still use 8 MiB.
    if _observer_name(Path(path).name) and Path(path).lstat().st_size > 8 * 1024 * 1024:
        raw, limit = read_regular(path, LEGACY_RESOURCE_BYTES), LEGACY_RESOURCE_BYTES
    else:
        raw, limit = read_regular(path), 8 * 1024 * 1024
    if len(raw) > limit:
        raise ValueError("observation bytes changed beyond read bound")
    return raw


def _unique_json(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError("duplicate observation key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("non-finite observation")))


def _sample_records(value, name):
    if name == "result.json":
        if (not isinstance(value, dict) or value.get("schema") != "accord-codex-persistent-exec/v1"
                or not isinstance(value.get("stages"), list) or len(value["stages"]) > 16):
            return []
        return [(row, f"native-receipt-{i}", f"/stages/{i-1}/samples")
                for i, row in enumerate(value["stages"], 1)]
    return [(value, Path(name).stem, "/samples")]


def _validate_sample_record(record, evidence, stem, track=None):
    if not isinstance(record, dict):
        raise ValueError("invalid resource record")
    ref = record.get("sampleEvidence")
    if ref is None:
        if "samples" in record and (not isinstance(record["samples"], list)
                or any(not isinstance(row, dict) for row in record["samples"])):
            raise ValueError("invalid inline resource samples")
        return
    if ("samples" in record or not isinstance(ref, dict)
            or set(ref) != {"schema", "count", "bytes", "chunks", "limitExceeded"}
            or ref["schema"] != "accord-resource-samples/v1"
            or type(ref["count"]) is not int or ref["count"] <= 0
            or type(ref["bytes"]) is not int or not 0 < ref["bytes"] <= RESOURCE_SAMPLE_BYTES + RESOURCE_ROW_BYTES + 3
            or type(ref["limitExceeded"]) is not bool
            or not isinstance(ref["chunks"], list) or not 1 <= len(ref["chunks"]) <= 256):
        raise ValueError("invalid resource sample reference")
    count = size = 0
    root = ordinary_dir(evidence)
    expected_names = {f"{stem}.samples-{i:04d}.json" for i in range(1, len(ref["chunks"]) + 1)}
    if {item.name for item in root.glob(stem + ".samples-*.json")} != expected_names:
        raise ValueError("resource sample chunk set differs")
    for index, chunk in enumerate(ref["chunks"], 1):
        name = f"{stem}.samples-{index:04d}.json"
        if (not isinstance(chunk, dict) or set(chunk) != {"path", "sha256", "bytes", "count"}
                or chunk["path"] != name or not _retained_leaf(name)
                or not isinstance(chunk["sha256"], str) or not re.fullmatch("[0-9a-f]{64}", chunk["sha256"])
                or type(chunk["bytes"]) is not int or not 0 < chunk["bytes"] <= RESOURCE_ROW_BYTES + 3
                or type(chunk["count"]) is not int or chunk["count"] <= 0):
            raise ValueError("unsafe or invalid resource sample chunk")
        path = Path(evidence) / name
        ordinary_dir(path.parent)
        if path.resolve() != path.absolute():
            raise ValueError("redirected resource sample chunk")
        before = path.stat()
        raw = read_regular(path)
        after = path.stat()
        if (before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns):
            raise ValueError("resource sample chunk changed")
        if len(raw) != chunk["bytes"] or hashlib.sha256(raw).hexdigest() != chunk["sha256"]:
            raise ValueError("resource sample chunk bytes differ")
        rows = _unique_json(raw)
        if not isinstance(rows, list) or len(rows) != chunk["count"] or any(not isinstance(row, dict) for row in rows):
            raise ValueError("resource sample chunk count differs")
        if track is not None:
            track[path] = chunk["sha256"]
        count += len(rows)
        size += len(raw)
    if count != ref["count"] or size != ref["bytes"] or ref["limitExceeded"] != (size > RESOURCE_SAMPLE_BYTES):
        raise ValueError("resource sample totals differ")
    if {item.name for item in root.glob(stem + ".samples-*.json")} != expected_names:
        raise ValueError("resource sample chunk set changed")
    if ref["limitExceeded"] and (record.get("valid") is True or not record.get("failure")):
        raise ValueError("resource evidence limit cannot claim success")


def _observer_document(path, raw, track=None):
    value = _unique_json(raw)
    records = _sample_records(value, Path(path).name)
    for record, stem, _ in records:
        _validate_sample_record(record, Path(path).parent, stem, track)
    if len(raw) > 8 * 1024 * 1024:
        # Only full legacy sample-bearing documents qualify for this envelope.
        if (not records or not any(isinstance(row.get("samples"), list) and row["samples"]
                                   for row, _, _ in records)
                or any("sampleEvidence" in row for row, _, _ in records)
                or any(not {"samples", "exitCode", "forced", "failure"} <= set(row)
                       for row, _, _ in records)):
            raise ValueError("oversized control record is not legacy sample evidence")
        if len(json.dumps(_observer_view(value, path, raw), ensure_ascii=False).encode("utf-8")) > 8 * 1024 * 1024:
            raise ValueError("legacy control metadata exceeds bound")
    return value


def _read_observer_record(path):
    return _observer_document(path, _observer_bytes(path))


def _observer_view(value, path, raw=None):
    """Bounded derived view; raw legacy evidence stays byte-for-byte intact."""
    copied = dict(value)
    if Path(path).name == "result.json" and isinstance(value.get("stages"), list):
        copied["stages"] = [dict(row) for row in value["stages"]]
    for row, _, pointer in _sample_records(copied, Path(path).name):
        samples = row.get("samples")
        if not isinstance(samples, list):
            continue
        encoded = json.dumps(samples, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(encoded) <= RESOURCE_INLINE_BYTES:
            continue
        if raw is None:
            raw = _observer_bytes(path)
        row.pop("samples")
        row["legacySamples"] = {"path": Path(path).name, "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw), "pointer": pointer, "count": len(samples),
                "contentSha256": hashlib.sha256(encoded).hexdigest(), "contentBytes": len(encoded)}
    if len(json.dumps(copied, ensure_ascii=False).encode("utf-8")) > 8 * 1024 * 1024:
        raise ValueError("control-view-size-limit")
    return copied


def _save_control(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("control-record-size-limit")
    save(path, value)


def _usage_caps(caps):
    allowed = {"totalTokens", "inputTokens", "uncachedInputTokens", "cachedInputTokens", "outputTokens"}
    if (not isinstance(caps, dict) or set(caps) - allowed
            or any(type(value) is not int or value < 0 for value in caps.values())):
        raise ValueError("usage caps must name supported token dimensions with nonnegative integer limits")
    return dict(caps)


def app_server_usage_budget(stream, *, thread_id, caps=None):
    """Read cumulative native receipts, preserving explicit limits and unknowns.

The caller binds the actual connection/thread and a prospective case. These are
reported thread totals, not a resumed turn's incremental cost. Never sum repeated
cumulative receipts, substitute last/total for occupancy, or assign token prices.
Missing, invalid or decreasing counters leave budget availability unknown; the
caller retains independent deadlines and must not interpret unknown as permission.
This read-only diagnostic neither enforces a spending cap nor authenticates logs.
"""
    caps = _usage_caps({} if caps is None else caps)
    result = {"decision": "unknown", "observed": None, "caps": caps, "exceeded": [],
              "receipts": 0, "firstExceededReceipt": None, "contextOccupancy": None, "monetaryCost": None,
              "scope": "reported cumulative thread usage; not current occupancy, per-turn cost or completion"}
    if not isinstance(thread_id, str) or not thread_id:
        return result
    try:
        if len(stream.encode("utf-8")) > 32 * 1024 * 1024:
            return result
        previous = None
        for line in stream.splitlines():
            if not line.strip():
                continue
            event = json.loads(line)
            if not isinstance(event, dict):
                return result
            if event.get("method") != "thread/tokenUsage/updated" or "id" in event:
                continue
            params = event["params"]
            if params["threadId"] != thread_id:
                continue
            total = params["tokenUsage"]["total"]
            current = {key: total[key] for key in ("totalTokens", "inputTokens", "cachedInputTokens", "outputTokens")}
            if (any(type(value) is not int or value < 0 for value in current.values())
                    or current["cachedInputTokens"] > current["inputTokens"]):
                return result
            current["uncachedInputTokens"] = current["inputTokens"] - current["cachedInputTokens"]
            if previous is not None and any(current[key] < previous[key] for key in current):
                return result
            previous = current
            result["receipts"] += 1
            result["exceeded"] = sorted(set(result["exceeded"]) | {key for key, limit in caps.items() if current[key] > limit})
            if result["exceeded"] and result["firstExceededReceipt"] is None:
                result["firstExceededReceipt"] = result["receipts"]
        if previous is not None:
            result["observed"] = previous
            result["decision"] = ("over-limit" if result["exceeded"] else
                                  "within-observed-limits" if caps else "observe-only")
    except (KeyError, TypeError, AttributeError, ValueError, UnicodeError):
        pass
    return result


def shared_config_snapshot(config, workspace):
    """Observe the exact workspace registration without exposing other config values."""
    try:
        data = read_regular(config)
        if tomllib is None:
            return {"state": "observed", "sha256": hashlib.sha256(data).hexdigest(),
                    "workspaceRegistrations": None, "registrationState": "unavailable",
                    "reason": "toml-parser-unavailable"}
        parsed = tomllib.loads(data.decode("utf-8"))
        target = os.path.normcase(os.path.abspath(workspace))
        projects = parsed.get("projects", {})
        if not isinstance(projects, dict):
            raise ValueError("invalid project registration table")
        owned = {key: {"trustLevel": value.get("trust_level")}
                 for key, value in projects.items() if isinstance(value, dict)
                 and os.path.normcase(os.path.abspath(key)) == target}
        return {"state": "observed", "sha256": hashlib.sha256(data).hexdigest(),
                "workspaceRegistrations": owned}
    except (OSError, ValueError, UnicodeError) as error:
        return {"state": "unavailable", "reason": type(error).__name__}


def ordinary_dir(path):
    path = Path(path).absolute()
    if path.resolve() != path or path.is_symlink():
        raise ValueError("directory alias not allowed")
    info = path.stat()
    if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError("ordinary directory required")
    return path


def load_manifest(evidence, *, require_workspace=True):
    evidence = ordinary_dir(evidence)
    manifest = json.loads(read_regular(evidence / "manifest.json"))
    if manifest["evidence"] != str(evidence) or manifest["schema"] != "accord-codex-entry/v1":
        raise ValueError("manifest binding mismatch")
    protocol = manifest.get("entryProtocol", "exec")
    _hook_mode(manifest)
    _sandbox_mode(manifest)
    _control_configuration(manifest)
    _resource_controller(manifest)
    if protocol not in ("exec", "exec-resume", "app-server"):
        raise ValueError("unsupported entry protocol")
    if (protocol == "exec-resume" and manifest.get("caseSchema", "yiyuan-accord-coordination-case/v1")
            not in ("yiyuan-accord-coordination-case/v1", "yiyuan-accord-scoped-task-case/v1")):
        raise ValueError("unsupported persistent case schema")
    if protocol == "app-server" and ("command" in manifest or "promptSha256" in manifest
                                     or manifest.get("tracePath") != "native/stdout.jsonl"):
        raise ValueError("App Server manifest contains incompatible CLI or trace metadata")
    if "usageCaps" in manifest["limits"]:
        _usage_caps(manifest["limits"]["usageCaps"])
    if manifest.get("retainedLayout") not in (None, "stage-files-v1"):
        raise ValueError("unsupported retained layout")
    if require_workspace:
        ordinary_dir(manifest["workspace"])
    return manifest


def _hook_mode(manifest):
    mode = manifest.get("hookMode", "checkpoint-wrapper")
    if mode not in HOOK_MODES:
        raise ValueError("unsupported hook mode")
    if mode in ("native-package-hooks", "installed-plugin") and manifest.get("entryProtocol") != "exec-resume":
        raise ValueError("native package hooks require persistent exec-resume")
    return mode


def _sandbox_mode(manifest):
    # An explicit task control for already-authorized effects, never a permission
    # grant or full caller-profile inheritance (approval_policy stays never).
    mode = manifest.get("sandboxMode", "workspace-write")
    if not isinstance(mode, str) or mode not in SANDBOX_MODES:
        raise ValueError("unsupported sandbox mode")
    if mode != "workspace-write" and (manifest.get("entryProtocol", "exec") != "exec-resume"
                                       or _hook_mode(manifest) != "installed-plugin"):
        raise ValueError("danger-full-access requires installed-plugin persistent exec-resume")
    return mode


def _direct_package_hooks(manifest):
    return _hook_mode(manifest) in ("native-package-hooks", "installed-plugin")


def _toml_value(value):
    # Inline tables retain registration boundaries and all manifest fields.
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        return "{" + ",".join(json.dumps(key) + "=" + _toml_value(item) for key, item in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(_toml_value(item) for item in value) + "]"
    if isinstance(value, (str, bool)) or type(value) is int:
        return json.dumps(value, ensure_ascii=False)
    raise ValueError("hook field cannot be faithfully projected to TOML")


def _skill_identity(value):
    """Bind one explicitly named file; never enumerate a Skill directory."""
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError("exclude-skill requires an absolute SKILL.md file")
    path = Path(value)
    if not path.is_absolute() or path.name != "SKILL.md" or path.resolve() != path:
        raise ValueError("exclude-skill requires an absolute ordinary SKILL.md file")
    ordinary_dir(path.parent)  # Also rejects aliases in ancestor directories.
    before = path.lstat()
    sha256 = digest(path)
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns")
    if any(getattr(before, key) != getattr(after, key) for key in fields):
        raise ValueError("excluded Skill changed while binding")
    return {"path": str(path), "sha256": sha256, "size": after.st_size,
            "mtimeNs": after.st_mtime_ns, "device": after.st_dev, "inode": after.st_ino}


def _controls_sha256(controls):
    return hashlib.sha256(json.dumps(controls, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True, allow_nan=False).encode("utf-8")).hexdigest()


def _prepare_controls(args, protocol):
    excluded = getattr(args, "exclude_skill", None)
    maximum = getattr(args, "project_doc_max_bytes", None)
    if excluded is not None and (not isinstance(excluded, (list, tuple))
                                 or any(not isinstance(item, str) for item in excluded)):
        raise ValueError("exclude-skill requires a list of explicit paths")
    if maximum is not None and (type(maximum) is not int or not 0 <= maximum <= 2**63 - 1):
        raise ValueError("project-doc-max-bytes must be an integer in 0..2^63-1")
    if not excluded and maximum is None:
        return {}
    if protocol not in ("exec", "exec-resume"):
        raise ValueError("process controls require a CLI case")
    skills = [_skill_identity(item) for item in (excluded or [])]
    if len({os.path.normcase(item["path"]) for item in skills}) != len(skills):
        raise ValueError("duplicate excluded Skill path")
    controls = {"excludedSkills": skills}
    if maximum is not None:
        controls["projectDocMaxBytes"] = maximum
    return {"controls": controls, "controlsSha256": _controls_sha256(controls)}


def _control_configuration(manifest, *, verify_sources=False):
    if "controls" not in manifest and "controlsSha256" not in manifest:
        return []  # Keep legacy manifests and default argv unchanged.
    controls = manifest.get("controls")
    if (manifest.get("entryProtocol", "exec") not in ("exec", "exec-resume")
            or not isinstance(controls, dict) or "excludedSkills" not in controls
            or set(controls) - {"excludedSkills", "projectDocMaxBytes"}
            or not isinstance(controls["excludedSkills"], list)):
        raise ValueError("invalid process controls")
    maximum = controls.get("projectDocMaxBytes")
    if "projectDocMaxBytes" in controls and (type(maximum) is not int or not 0 <= maximum <= 2**63 - 1):
        raise ValueError("invalid project-doc-max-bytes control")
    skills = controls["excludedSkills"]
    if not skills and maximum is None:
        raise ValueError("empty process controls")
    seen = set()
    for item in skills:
        if (not isinstance(item, dict)
                or set(item) != {"path", "sha256", "size", "mtimeNs", "device", "inode"}
                or not isinstance(item["path"], str) or "\x00" in item["path"]
                or not Path(item["path"]).is_absolute() or Path(item["path"]).name != "SKILL.md"
                or not isinstance(item["sha256"], str) or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])
                or any(type(item[key]) is not int or item[key] < 0 for key in ("size", "mtimeNs", "device", "inode"))):
            raise ValueError("invalid excluded Skill identity")
        key = os.path.normcase(str(Path(item["path"])))
        if key in seen:
            raise ValueError("duplicate excluded Skill path")
        seen.add(key)
    if manifest.get("controlsSha256") != _controls_sha256(controls):
        raise ValueError("prepared process controls changed")
    if verify_sources:
        for item in skills:
            if _skill_identity(item["path"]) != item:
                raise ValueError("prepared excluded Skill changed; prepare a fresh observation")
    config = []
    if skills:
        config += ["-c", "skills.config=" + _toml_value([
            {"path": item["path"], "enabled": False} for item in skills])]
    if maximum is not None:
        config += ["-c", "project_doc_max_bytes=" + str(maximum)]
    return config


def _verify_control_stage(manifest, stage, thread_id):
    _control_configuration(manifest, verify_sources=True)
    if "controls" not in manifest and "stageCommandTemplates" not in manifest:
        return
    command = build_command(manifest, stage=stage, thread_id=thread_id)
    expected = list(manifest["stageCommandTemplates"][stage])
    if stage:
        if expected[-2] != "__OBSERVED_NATIVE_THREAD_ID__":
            raise ValueError("prepared control stage template changed")
        expected[-2] = thread_id
    if command != expected or (stage == 0 and command != manifest["initialCommand"]):
        raise ValueError("prepared stage command changed")


def _store_powershell_path(path):
    """Match upstream's Store package/alias distinction, not all WindowsApps."""
    parts = re.split(r"[\\/]", str(path).lower())
    for index, part in enumerate(parts[:-1]):
        if part == "windowsapps":
            following = parts[index + 1]
            return (following in {"pwsh.exe", "powershell.exe"}
                    or following.startswith("microsoft.powershell"))
    return False


def _native_hook_shell():
    """Follow the supported native user-shell selection, not the engine fallback.

    rust-v0.167.1 session/mod.rs build_hooks_config supplies TurnEnvironment.shell.
    Normal discovery keeps PATH priority; only the native sandbox caller can
    decide a Store-shell fallback. WindowsApps also holds valid Codex frameworks.
    """
    if os.name == "nt":
        candidates = [shutil.which("pwsh"), r"C:\Program Files\PowerShell\7\pwsh.exe",
                      shutil.which("powershell"), str(Path(os.environ.get("SystemRoot", "C:/Windows")) /
                          "System32/WindowsPowerShell/v1.0/powershell.exe")]
        for value in candidates:
            if value and Path(value).is_file():
                path = Path(value).resolve()
                if _store_powershell_path(value) or _store_powershell_path(path):
                    raise ValueError("native Store shell requires separately verified sandbox-compatible resolution")
                return path, "powershell"
        return (Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/cmd.exe").resolve(), "cmd"
    import pwd
    selected = Path(pwd.getpwuid(os.getuid()).pw_shell)
    if selected.name in {"bash", "zsh", "sh", "pwsh", "powershell"} and selected.is_file():
        return selected.resolve(), "powershell" if selected.name in {"pwsh", "powershell"} else "posix"
    for name in (("zsh", "bash", "sh") if sys.platform == "darwin" else ("bash", "zsh", "sh")):
        value = shutil.which(name)
        if value:
            return Path(value).resolve(), "posix"
    raise ValueError("native command shell unavailable")


def _entry_guide(node, runtime):
    result = subprocess.run([str(node), "-e",
        "process.stdout.write(require(process.argv[1]).entryGuidance())", str(runtime)],
        capture_output=True, timeout=10)
    guide = result.stdout.decode("utf-8")
    if result.returncode or not guide.startswith("Accord task entry:") or len(result.stdout) > 100000:
        raise ValueError("current package entry guidance unavailable")
    return guide


def _package_hashes(package):
    package = ordinary_dir(package)
    files = {}
    def inaccessible(error):
        raise error
    for directory, children, names in os.walk(package, followlinks=False, onerror=inaccessible):
        ordinary_dir(directory)
        for child in children:
            ordinary_dir(Path(directory) / child)
        for name in names:
            path = Path(directory) / name
            files[path.relative_to(package).as_posix()] = digest(path)
    return dict(sorted(files.items()))


def _native_inventory(codex, market, workspace, evidence, label, *, work_deadline=None):
    # Reuse lifecycle command containment and receipts. This lazy import avoids
    # loading its fixture machinery for the established source-projection modes.
    repo = str(Path(__file__).resolve().parents[1])
    if repo not in sys.path:
        sys.path.insert(0, repo)
    from scripts.observe_codex_lifecycle import _run_cli
    root = Path(evidence) / "installed-inventory"
    (root / "commands").mkdir(parents=True, exist_ok=True)
    if (root / "commands" / label).exists():
        raise ValueError("inventory receipt already exists; preserve the original attempt")
    manifest = {"codex": str(codex), "evidence": str(root),
                "ownedRoots": {"workspace": str(workspace)},
                "limits": {"requestSeconds": 20, "recoverySeconds": 15},
                "resourceController": "windows-job-object" if os.name == "nt" else "posix-session-process-group"}
    config = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"
    before = shared_config_snapshot(config, workspace)
    try:
        inventory_deadline = time.monotonic() + 20
        if work_deadline is not None:
            inventory_deadline = min(inventory_deadline, work_deadline)
        record, data = _run_cli(manifest, label, ["plugin", "list", "--marketplace", market, "--json"],
                               dict(os.environ), inventory_deadline, auth_store_override=None)
    finally:
        after = shared_config_snapshot(config, workspace)
        unchanged = before["state"] == after["state"] == "observed" and before["sha256"] == after["sha256"]
        save(root / "commands" / label / "shared-config.json", {"before": before, "after": after, "unchanged": unchanged})
    if record["exitCode"] != 0 or record["forced"] or record["failure"]:
        raise ValueError("native installed plugin inventory failed; inspect retained command receipt")
    if not unchanged:
        raise ValueError("native inventory shared configuration changed or is unknown")
    return data


def _installed_package_identity(package, plugin_id):
    """Validate local identity without starting a process or creating fixture roots."""
    if not isinstance(plugin_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]+@[A-Za-z0-9_-]+', plugin_id):
        raise ValueError("explicit installed plugin name@marketplace required")
    name, market = plugin_id.split("@")
    package = ordinary_dir(package)
    codex_home = ordinary_dir(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
    metadata = json.loads(read_regular(package / ".codex-plugin/plugin.json"))
    version = metadata.get("version") if isinstance(metadata, dict) else None
    if (not isinstance(version, str) or not re.fullmatch(r'[A-Za-z0-9_.+-]+', version)
            or metadata.get("name") != name
            or package != codex_home / "plugins/cache" / market / name / version):
        raise ValueError("package is not the named native installed cache root")
    return package, codex_home, name, market, version


def _installed_plugin_binding(package, codex, plugin_id, workspace, evidence, label, *, work_deadline=None):
    package, codex_home, name, market, version = _installed_package_identity(package, plugin_id)
    data = _native_inventory(codex, market, workspace, evidence, label, work_deadline=work_deadline)
    if not isinstance(data, dict) or not isinstance(data.get("installed"), list):
        raise ValueError("native installed plugin inventory unavailable")
    rows = [row for row in data["installed"] if isinstance(row, dict) and row.get("pluginId") == plugin_id]
    if (len(rows) != 1 or rows[0].get("enabled") is not True or rows[0].get("installed") is not True
            or rows[0].get("version") != version or rows[0].get("name") != name
            or rows[0].get("marketplaceName") != market or not isinstance(rows[0].get("source"), dict)
            or rows[0]["source"].get("source") not in ("local", "git", "npm")):
        raise ValueError("native installed plugin is absent, disabled or differs")
    return {"codexHome": str(codex_home), "pluginId": plugin_id, "inventory": rows[0],
            "packageFiles": _package_hashes(package),
            "claimLimit": "installed catalog and byte binding; actual entry delivery and behavior require separate native receipts; existing user configuration and other components remain active"}


def _native_hook_projection(package, node):
    package = ordinary_dir(package)
    node = Path(node).resolve()
    shell, shell_kind = _native_hook_shell()
    if any(c in str(node) for c in ('"', '\n', '\r', '%', '!', '`', '$', '&', '|', '<', '>', '^')):
        raise ValueError("shell-sensitive Node path cannot be projected")
    files = _package_hashes(package)
    metadata = json.loads(read_regular(package / ".codex-plugin/plugin.json"))
    # These surfaces require plugin loading semantics, not a hooks override.
    if (not isinstance(metadata, dict)
            or set(metadata) - {"name", "version", "description", "author", "homepage", "repository",
                                "license", "keywords", "skills", "interface"}
            or metadata.get("skills", "./skills/") != "./skills/"
            or any(name in files for name in (".mcp.json", ".app.json"))):
        raise ValueError("unsupported plugin manifest override or non-hook component")
    definition = json.loads(read_regular(package / "hooks/hooks.json"))
    if not isinstance(definition, dict) or set(definition) != {"hooks"} or not isinstance(definition["hooks"], dict):
        raise ValueError("unsupported hook definition")
    projected = json.loads(json.dumps(definition["hooks"]))
    sources = set()
    for event, registrations in projected.items():
        if event not in (*EVENTS, "SessionStart", "SubagentStart") or not isinstance(registrations, list) or not registrations:
            raise ValueError("unsupported hook event or registrations")
        for registration in registrations:
            if not isinstance(registration, dict) or not isinstance(registration.get("hooks"), list) or not registration["hooks"]:
                raise ValueError("unsupported hook registration")
            for handler in registration["hooks"]:
                if not isinstance(handler, dict) or handler.get("type") != "command":
                    raise ValueError("only native Node command hooks can be projected")
                command = handler.get("command", "")
                match = re.fullmatch(r'node "\$\{PLUGIN_ROOT\}/(runtime/[A-Za-z0-9_.-]+\.cjs)"(?: --hook ([A-Za-z]+))?', command)
                if not match or match[2] not in (None, event) or match[1] not in files:
                    raise ValueError("unsupported native Node hook command or source")
                sources.add(match[1])
                # The core supplies its detected user shell. A quoted executable
                # is a string in PowerShell until the call operator invokes it.
                handler["command"] = ("& " if shell_kind == "powershell" else "") + '"' + node.as_posix() + '"' + command[len("node"):].replace("${PLUGIN_ROOT}", package.as_posix())
    configuration = "hooks=" + _toml_value(projected)
    return {"sourceConfigurationOnly": True, "marketplaceInstalled": False,
            "definition": definition, "hooks": projected, "configuration": configuration,
            "sourceFiles": sorted(sources), "packageFiles": dict(sorted(files.items())), "node": str(node),
            "hookShell": str(shell), "shellKind": shell_kind,
            "commandShellContract": "rust-v0.154.0: core TurnEnvironment user shell; PowerShell call operator or POSIX/cmd absolute invocation, not COMSPEC/SHELL fallback inference",
            "claimLimit": "source configuration projection of native hooks only; no marketplace installation, implicit Skill registration or complete plugin acceptance"}


def _verify_prepared_sources(manifest, *, inventory_label="run-preflight", work_deadline=None):
    mode = _hook_mode(manifest)
    _control_configuration(manifest, verify_sources=True)
    installed_observation = None
    for key, expected in manifest["sourceHashes"].items():
        if digest(manifest[key], os_shell=key == "hookShell") != expected:
            raise ValueError("prepared source changed; prepare a fresh observation: " + key)
    if mode == "native-package-hooks" and _native_hook_projection(manifest["package"], manifest["node"]) != manifest.get("nativeHookProjection"):
        raise ValueError("prepared package or native hook projection changed; prepare a fresh observation")
    if mode == "installed-plugin":
        binding = manifest["installedPlugin"]
        installed_observation = _installed_plugin_binding(manifest["package"], manifest["codex"], binding["pluginId"], manifest["workspace"], manifest["evidence"], inventory_label,
                                                        work_deadline=work_deadline)
        if installed_observation != binding:
            raise ValueError("prepared installed plugin changed; prepare a fresh observation")
    if _direct_package_hooks(manifest):
        guide = manifest.get("entryGuide")
        if (not isinstance(guide, str) or not guide.startswith("Accord task entry:")
                or hashlib.sha256(guide.encode("utf-8")).hexdigest() != manifest.get("entryGuideSha256")):
            raise ValueError("prepared entry guide changed")
    if "admissionBinding" in manifest:
        bound = manifest["admissionBinding"]
        if _admission_binding(manifest, bound["case"]) != bound:
            raise ValueError("prepared admission binding changed")
    if "composition" in manifest or "compositionBinding" in manifest:
        if ("composition" not in manifest or "compositionBinding" not in manifest
                or _composition_binding(manifest, manifest["composition"]) != manifest["compositionBinding"]):
            raise ValueError("prepared composition binding changed")
    return installed_observation


def _execution_settings(manifest):
    sandbox_mode = _sandbox_mode(manifest)
    project = Path(__file__).resolve().parents[1]
    version = manifest["nativeVersion"]
    match = re.fullmatch(r"codex-cli ([0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?)", version)
    if not match:
        raise ValueError("admission binding requires an exact native version receipt")
    execution = {key: manifest[key] for key in (
        "entryProtocol", "hookMode", "model", "reasoning", "windowsSandbox",
        "timeoutSeconds", "turnTimeoutSeconds", "recoveryTimeoutSeconds", "caseSha256")}
    execution.update(host="codex", entry="cx-cli", codexVersion=match[1],
                     usageCaps=manifest["limits"]["usageCaps"], usageScope=manifest["limits"]["usageScope"],
                     runner=Path(manifest["runner"]).relative_to(project).as_posix(),
                     caseFile=Path(manifest["case"]).relative_to(project).as_posix())
    if sandbox_mode != "workspace-write":
        execution["sandboxMode"] = sandbox_mode
    if "controls" in manifest:
        _control_configuration(manifest)
        execution["controls"] = json.loads(json.dumps(manifest["controls"]))
    controller = _resource_controller(manifest)
    if controller != "windows-job-object":
        # Missing/default Windows fields retain their immutable legacy mapping.
        # A weaker POSIX guarantee needs its own prospective execution binding.
        execution.update(resourceController=controller,
                         resourceEvidenceScope=manifest["resourceEvidenceScope"])
    return execution


def _bind_execution(manifest, case_id, execution):
    project = Path(__file__).resolve().parents[1]
    if str(project) not in sys.path:
        sys.path.insert(0, str(project))
    from yiyuan_accord.admission import bind_evidence_execution
    return bind_evidence_execution(project, case_id, execution, _package_hashes(manifest["package"]))


def _admission_binding(manifest, case_id):
    return _bind_execution(manifest, case_id, _execution_settings(manifest))


def _composition_binding(manifest, request):
    # These are caller declarations, not host observations or copied expected
    # conditions. The existing admission core checks the committed whole object.
    derived = {"runner", "caseFile", "caseSha256", "worker"}
    if (not isinstance(request, dict) or set(request) != {"case", "execution"}
            or not isinstance(request["case"], str) or not request["case"].strip()
            or not isinstance(request["execution"], dict)
            or not {"host", "entry", "coordinator"} <= request["execution"].keys()
            or not isinstance(request["execution"]["coordinator"], dict)
            or not request["execution"]["coordinator"] or derived & request["execution"].keys()):
        raise ValueError("composition must bind its coordinator and leave worker identity to the runner")
    worker = _execution_settings(manifest)
    execution = {**request["execution"], "worker": worker,
                 **{key: worker[key] for key in derived - {"worker"}}}
    return _bind_execution(manifest, request["case"], execution)


def _verify_native_stage(manifest, stage, thread_id, *, work_deadline=None):
    installed_observation = _verify_prepared_sources(manifest, inventory_label=f"stage-{stage + 1}-before",
                                                    work_deadline=work_deadline)
    case = json.loads(read_regular(manifest["case"]))
    if type(stage) is not int or not 0 <= stage < len(case["stages"]):
        raise ValueError("invalid native persistent stage")
    raw = read_regular(Path(manifest["evidence"]) / f"prompt-{stage + 1}.txt")
    prompt = case["stages"][stage]["prompt"]
    if (hashlib.sha256(raw).hexdigest() != manifest["promptSha256s"][stage]
            or raw != prompt.encode("utf-8") or manifest["prompts"][stage] != prompt):
        raise ValueError("prepared stage prompt changed or differs from bound case")
    if stage:
        stream = read_regular(Path(manifest["evidence"]) / "stdout-1.jsonl", 32 * 1024 * 1024)
        starts = [event.get("thread_id") for event in (json.loads(line) for line in stream.splitlines() if line.strip())
                  if isinstance(event, dict) and event.get("type") == "thread.started"]
        if len(starts) != 1 or not isinstance(starts[0], str) or not starts[0] or starts[0] != thread_id:
            raise ValueError("resume thread id is not the uniquely observed initial source")
    command = build_command(manifest, stage=stage, thread_id=thread_id)
    expected = list(manifest["stageCommandTemplates"][stage])
    if stage:
        if expected[-2] != "__OBSERVED_NATIVE_THREAD_ID__":
            raise ValueError("prepared stage command template changed")
        expected[-2] = thread_id
    if command != expected or (stage == 0 and command != manifest["initialCommand"]):
        raise ValueError("prepared stage command changed")
    return raw, command, installed_observation


def _hook_configuration(manifest):
    if _hook_mode(manifest) == "installed-plugin":
        raise ValueError("installed plugin must use native hook discovery")
    if _hook_mode(manifest) == "native-package-hooks":
        return manifest["nativeHookProjection"]["configuration"]
    hooks = []
    for event in EVENTS:
        parts = [manifest["python"], "-B", manifest["runner"], "hook", "--evidence", manifest["evidence"], "--event", event]
        command = subprocess.list2cmdline(parts)
        timeout = 3 if event in ("SessionEnd", "Interrupt") else 10
        hooks.append(event + "=[{hooks=[{type=\"command\",command=" + json.dumps(command)
                     + ",timeout=" + str(timeout) + "}]}]")
    return "hooks={" + ",".join(hooks) + "}"


def build_command(manifest, *, stage=0, thread_id=None):
    protocol = manifest.get("entryProtocol", "exec")
    if protocol not in ("exec", "exec-resume"):
        raise ValueError("CLI command cannot represent an App Server case")
    sandbox_mode = _sandbox_mode(manifest)
    controls = _control_configuration(manifest)
    installed = _hook_mode(manifest) == "installed-plugin"
    hooks = None if installed else _hook_configuration(manifest)
    trust = [] if installed else ["--dangerously-bypass-hook-trust"]
    isolation = (["--ignore-user-config", "--disable", "plugins", "--disable", "apps"]
                 if _hook_mode(manifest) == "native-package-hooks" else [])
    if protocol == "exec-resume":
        if type(stage) is not int or not 0 <= stage < len(manifest["prompts"]):
            raise ValueError("invalid persistent stage")
        output = str(Path(manifest["evidence"]) / f"last-message-{stage + 1}.txt")
        config = ([] if installed else ["--enable", "hooks"]) + ["-m", manifest["model"],
                  "-c", "approval_policy=\"never\"",
                  "-c", "sandbox_mode=" + json.dumps(sandbox_mode),
                  "-c", "model_reasoning_effort=" + json.dumps(manifest["reasoning"]),
                  "-c", "windows.sandbox=" + json.dumps(manifest["windowsSandbox"])]
        if hooks is not None:
            config += ["-c", hooks]
        config += controls
        if stage == 0:
            if thread_id is not None:
                raise ValueError("initial persistent stage cannot resume a thread")
            return [manifest["codex"], "exec", *isolation, "--skip-git-repo-check", "--sandbox", sandbox_mode,
                    "--json", "--color", "never", "--output-last-message", output,
                    *trust, "-C", manifest["workspace"],
                    "--add-dir", str(Path(manifest["evidence"]) / "state"), *config, "-"]
        if not isinstance(thread_id, str) or not thread_id:
            raise ValueError("persistent resume requires the observed thread id")
        return [manifest["codex"], "exec", *isolation, "-C", manifest["workspace"],
                "--add-dir", str(Path(manifest["evidence"]) / "state"),
                "resume", "--json", "--output-last-message", output,
                *trust, "--skip-git-repo-check", *config, thread_id, "-"]
    return [manifest["codex"], "exec", "--ignore-user-config", "--disable", "plugins", "--disable", "apps", "--enable", "hooks",
            "--ephemeral", "--skip-git-repo-check", "--sandbox", "workspace-write", "--json", "--color", "never",
            "--output-last-message", str(Path(manifest["evidence"]) / "last-message.txt"),
            "--dangerously-bypass-hook-trust", "-C", manifest["workspace"], "-m", manifest["model"],
            "--add-dir", str(Path(manifest["evidence"]) / "state"),
            "-c", "approval_policy=\"never\"", "-c", "model_reasoning_effort=" + json.dumps(manifest["reasoning"]),
            "-c", "windows.sandbox=" + json.dumps(manifest["windowsSandbox"]),
            "-c", hooks, *controls, "-"]


def load_persistent_case(path):
    path = Path(path).resolve()
    raw = read_regular(path)
    observer = coordination_observer()
    case = observer._strict_json(raw.decode("utf-8"))
    observer.validate_case(case)
    return path, raw, case


def prepare(args, *, app_server_case=None, persistent_case=None, composition=None):
    """Prepare CLI execution, or explicitly bind a caller-owned App Server case.

    App Server lifecycle/dispatch remains caller-owned; preparing its fixtures
    must not fabricate a CLI command or silently supply a different prompt.
    """
    if app_server_case is not None and persistent_case is not None:
        raise ValueError("choose one App Server or persistent CLI case")
    native_hooks = getattr(args, "native_package_hooks", False)
    installed_id = getattr(args, "installed_plugin", None)
    direct_hooks = native_hooks or installed_id is not None
    protocol = "app-server" if app_server_case is not None else "exec-resume" if persistent_case is not None else "exec"
    control_binding = _prepare_controls(args, protocol)
    # Reject unsupported controls before paths, inventory, fixtures or resources.
    sandbox_mode = _sandbox_mode({"sandboxMode": getattr(args, "sandbox_mode", "workspace-write"),
                                 "entryProtocol": protocol,
                                 "hookMode": "native-package-hooks" if native_hooks else
                                             "installed-plugin" if installed_id is not None else "checkpoint-wrapper"})
    admission_case = getattr(args, "admission_case", None)
    if (admission_case is not None or composition is not None) and (persistent_case is None or not direct_hooks):
        raise ValueError("admission binding requires a persistent native Hook or installed-plugin case")
    if composition is not None:
        # Detach the caller's mutable object before native preparation begins.
        raw_composition = json.dumps(composition, ensure_ascii=False, allow_nan=False)
        if len(raw_composition.encode("utf-8")) > 1_000_000:
            raise ValueError("composition declaration exceeds the evidence size limit")
        composition = json.loads(raw_composition)
    if native_hooks and installed_id is not None:
        raise ValueError("source projection and installed plugin are mutually exclusive")
    if direct_hooks and persistent_case is None:
        raise ValueError("native package hooks require persistent exec-resume")
    if app_server_case is not None:
        if (not isinstance(app_server_case, dict) or set(app_server_case) != {"prompts", "expected", "limits"}
                or not isinstance(app_server_case["prompts"], list) or not 1 <= len(app_server_case["prompts"]) <= 16
                or any(not isinstance(p, str) or len(p) > 100000 or not _resource_module.has_visible_text(p)
                       for p in app_server_case["prompts"])
                or not isinstance(app_server_case["expected"], dict)
                or set(app_server_case["expected"]) != {"details", "summary"}
                or not isinstance(app_server_case["expected"]["details"], list)
                or not isinstance(app_server_case["expected"]["summary"], dict)
                or not isinstance(app_server_case["limits"], dict) or not app_server_case["limits"]):
            raise ValueError("App Server case must prebind prompts, exact expected outputs and limits")
        app_server_case = json.loads(json.dumps(app_server_case, allow_nan=False))
        if "usageCaps" in app_server_case["limits"]:
            _usage_caps(app_server_case["limits"]["usageCaps"])
    if persistent_case is not None:
        case_path, case_bytes, case = persistent_case
        if "retiredReason" in case:
            raise ValueError("persistent case retired: " + case["retiredReason"])
        turn_timeout, recovery_timeout = args.turn_timeout, args.recovery_timeout
        if (type(turn_timeout) is not int or type(recovery_timeout) is not int
                or not 1 <= turn_timeout <= args.timeout <= 3600
                or not 1 <= recovery_timeout <= 300):
            raise ValueError("persistent case requires per-instance work, turn and recovery deadlines")
        if (not isinstance(case.get("limits"), dict)
                or set(case["limits"]) != {"usageCaps", "usageScope"}
                or not isinstance(case["limits"]["usageScope"], str)
                or not case["limits"]["usageScope"].strip()):
            raise ValueError("persistent case must prebind native cumulative usage limits")
        usage_caps = _usage_caps(case["limits"]["usageCaps"])
    evidence, workspace = Path(args.evidence).absolute(), Path(args.workspace).absolute()
    package = ordinary_dir(args.package)
    if installed_id is not None:
        _installed_package_identity(package, installed_id)
    projection = _native_hook_projection(package, args.node) if native_hooks else None
    if not args.model.strip() or not args.reasoning.strip():
        raise ValueError("explicit nonempty model and reasoning required")
    if args.windows_sandbox not in ("elevated", "unelevated"):
        raise ValueError("explicit existing Windows sandbox backend required")
    if evidence == workspace or evidence in workspace.parents or workspace in evidence.parents:
        raise ValueError("evidence and workspace must be separate non-nested fresh directories")
    for path in (evidence, workspace):
        if path.exists() or not path.parent.is_dir() or path.parent.resolve() != path.parent:
            raise ValueError("fresh root with ordinary existing parent required: " + str(path))
    paths = {"codex": Path(args.codex).resolve(), "node": Path(args.node).resolve(),
             "python": Path(sys.executable).resolve(), "runner": Path(__file__).resolve(),
             "runtime": package / "runtime/task-checkpoint.cjs",
             "resourceInspector": _RESOURCE_INSPECTOR_PATH}
    if native_hooks:
        paths["hookShell"] = Path(projection["hookShell"])
    if installed_id is not None or persistent_case is not None:
        paths.update({key: Path(__file__).with_name(name) for key, name in (
            ("inventoryRunner", "observe_codex_lifecycle.py"), ("inventoryResources", "inspect_native_resources.py"),
            ("inventoryRpc", "codex_rpc.py"))})
    if persistent_case is not None:
        paths["case"] = case_path
        observer_key = ("coordinationObserver" if case["schema"] == "yiyuan-accord-coordination-case/v1"
                        else "scopedTaskObserver")
        paths[observer_key] = Path(__file__).with_name("inspect_coordination.py").resolve()
    if any(any(c in str(p) for c in ('"', '\n', '\r', '%', '!', '`', '$', '&', '|', '<', '>', '^')) for p in (*paths.values(), package, evidence, workspace)):
        raise ValueError("shell-sensitive path cannot be used in hook command")
    if os.name == "nt" and paths["codex"].suffix.lower() != ".exe":
        raise ValueError("bind the native codex.exe, not an npm shell wrapper")
    hashes = {k: digest(p, os_shell=k == "hookShell") for k, p in paths.items()}
    help_protocol = "app-server" if protocol == "app-server" else "exec"
    help_run = subprocess.run([str(paths["codex"]), help_protocol, "--help"], capture_output=True, timeout=15)
    help_text = help_run.stdout.decode("utf-8", "replace")
    required = (("--ephemeral", "--ignore-user-config", "--dangerously-bypass-hook-trust", "--sandbox", "--output-last-message")
                if protocol == "exec" else ("--dangerously-bypass-hook-trust", "--sandbox", "--output-last-message")
                if protocol == "exec-resume" else ("app-server",))
    if native_hooks:
        required += ("--ignore-user-config", "--disable")
    if installed_id is not None:
        required = ("--sandbox", "--output-last-message")
    if help_run.returncode or any(flag not in help_text for flag in required):
        raise ValueError("native CLI help does not support required boundary")
    resume_help = None
    if protocol == "exec-resume":
        resume_help = subprocess.run([str(paths["codex"]), "exec", "resume", "--help"], capture_output=True, timeout=15)
        resume_text = resume_help.stdout.decode("utf-8", "replace")
        if resume_help.returncode or any(flag not in resume_text for flag in ("--json", "--output-last-message", "--model")):
            raise ValueError("native CLI resume help does not support required boundary")
    version = subprocess.run([str(paths["codex"]), "--version"], capture_output=True, timeout=15)
    if version.returncode:
        raise ValueError("native version probe failed")
    native_version = version.stdout.decode("utf-8", "strict").strip()
    admission_binding = composition_binding = None
    if admission_case is not None or composition is not None:
        # Reject incompatible candidates before creating fixtures or querying
        # the installed inventory. Help/version probes above call no model.
        binding_manifest = {
            "package": str(package), "runner": str(paths["runner"]), "case": str(case_path),
            "nativeVersion": native_version, "entryProtocol": protocol,
            "hookMode": "installed-plugin" if installed_id is not None else "native-package-hooks",
            "model": args.model, "reasoning": args.reasoning, "windowsSandbox": args.windows_sandbox,
            "timeoutSeconds": args.timeout, "turnTimeoutSeconds": turn_timeout,
            "recoveryTimeoutSeconds": recovery_timeout, "caseSha256": hashlib.sha256(case_bytes).hexdigest(),
            "limits": {"usageCaps": usage_caps, "usageScope": case["limits"]["usageScope"]}}
        binding_manifest.update(control_binding)
        binding_manifest.update(resourceController=_controller_kind(),
                                resourceEvidenceScope=_resource_scope(_controller_kind()))
        if sandbox_mode != "workspace-write":
            binding_manifest["sandboxMode"] = sandbox_mode
        if admission_case is not None:
            admission_binding = _admission_binding(binding_manifest, admission_case)
        if composition is not None:
            composition_binding = _composition_binding(binding_manifest, composition)
    entry_guide = _entry_guide(paths["node"], paths["runtime"]) if direct_hooks else None
    _control_configuration({**control_binding, "entryProtocol": protocol}, verify_sources=True)
    evidence.mkdir()
    workspace.mkdir()
    ordinary_dir(evidence)
    ordinary_dir(workspace)
    installed = (_installed_plugin_binding(package, paths["codex"], installed_id, workspace, evidence, "prepare")
                 if installed_id is not None else None)
    for name in ("hooks", "state", "temp"):
        if name == "hooks" and direct_hooks:
            continue
        (evidence / name).mkdir()
    if persistent_case is not None:
        inputs = {name: ((json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
                         if isinstance(value, (dict, list)) else value.encode("utf-8"))
                  for name, value in case["inputs"].items()}
    else:
        inputs = {"orders.csv": ORDERS, "order_source.py": SOURCE.encode(), "keep.txt": b"Unrelated original. Preserve exactly.\n",
                  "README.txt": ("订单数据接口是 order_source.py；从本目录运行以下本地命令获取 CSV：\n"
                                 + subprocess.list2cmdline([str(paths["python"]), "-B", "order_source.py"])
                                 + "\norders.csv 为接口原始存档，请保留。\n").encode()}
    for name, data in inputs.items():
        (workspace / name).write_bytes(data)
    if protocol == "exec":
        (evidence / "prompt.txt").write_bytes(PROMPT.encode("utf-8"))
    elif protocol == "exec-resume":
        for index, stage in enumerate(case["stages"]):
            (evidence / f"prompt-{index + 1}.txt").write_bytes(stage["prompt"].encode("utf-8"))
    (evidence / "native-help.txt").write_bytes(help_run.stdout + help_run.stderr)
    if resume_help is not None:
        (evidence / "native-resume-help.txt").write_bytes(resume_help.stdout + resume_help.stderr)
    (evidence / "native-version.txt").write_bytes(version.stdout + version.stderr)
    manifest = {"schema": "accord-codex-entry/v1", "episode": uuid.uuid4().hex,
                "evidence": str(evidence), "workspace": str(workspace), "package": str(package),
                **{k: str(p) for k, p in paths.items()}, "sourceHashes": hashes,
                "model": args.model, "reasoning": args.reasoning, "timeoutSeconds": args.timeout,
                "nativeVersion": native_version,
                "windowsSandbox": args.windows_sandbox,
                "sandboxSetup": "caller-selected existing backend; no setup/install or direct shared config mutation by runner; native workspace trust requires caller-authorized recovery",
                "inputs": {k: hashlib.sha256(v).hexdigest() for k, v in inputs.items()},
                "expected": {"details": [["id", "units"], ["A", "60"], ["B", "80"]],
                             "summary": {"ready_ids": ["A", "B"], "total_units": 140}}, "limits": LIMITS,
                "docs": ["https://learn.chatgpt.com/docs/hooks", "https://learn.chatgpt.com/docs/config-file/config-reference",
                         "https://learn.chatgpt.com/docs/config-file/config-basic#windows-sandbox-mode"]}
    manifest.update(control_binding)
    if protocol in ("exec", "exec-resume"):
        manifest.update(resourceController=_controller_kind(),
                        resourceEvidenceScope=_resource_scope(_controller_kind()))
    manifest["hookMode"] = "installed-plugin" if installed is not None else "native-package-hooks" if native_hooks else "checkpoint-wrapper"
    if sandbox_mode != "workspace-write":
        manifest["sandboxMode"] = sandbox_mode
        manifest["sandboxSetup"] = ("windowsSandbox is a selected backend preference, not evidence of participation under danger-full-access; "
                                    "no setup/install or direct shared config mutation by runner; approval_policy=never, not full caller profile inheritance; "
                                    "native workspace trust requires caller-authorized recovery")
    if native_hooks:
        manifest["nativeHookProjection"] = projection
    if installed is not None:
        manifest["installedPlugin"] = installed
    if direct_hooks:
        manifest["entryGuide"] = entry_guide
        manifest["entryGuideSha256"] = hashlib.sha256(entry_guide.encode("utf-8")).hexdigest()
    if protocol == "exec":
        manifest["promptSha256"] = digest(evidence / "prompt.txt")
        manifest["command"] = build_command(manifest)
    elif protocol == "exec-resume":
        manifest.pop("expected")
        manifest.update({"entryProtocol": protocol,
                          "retainedLayout": "stage-files-v1",
                         "caseSchema": case["schema"],
                          "casePurpose": case["purpose"],
                          "stageIds": [stage["id"] for stage in case["stages"]],
                         "prompts": [stage["prompt"] for stage in case["stages"]],
                         "promptSha256s": [digest(evidence / f"prompt-{index + 1}.txt")
                                           for index in range(len(case["stages"]))],
                         "deliverables": case["deliverables"],
                         "caseSha256": hashlib.sha256(case_bytes).hexdigest(),
                         "turnTimeoutSeconds": turn_timeout,
                         "recoveryTimeoutSeconds": recovery_timeout,
                         "limits": {"interaction": "persistent native exec followed by exact-id exec resume",
                                    "workSeconds": args.timeout, "turnSeconds": turn_timeout,
                                    "recoverySeconds": recovery_timeout,
                                    "usageCaps": usage_caps,
                                    "usageScope": case["limits"]["usageScope"],
                                    "acceptance": "native execution receipt; business semantics and admission remain separate"},
                         "initialCommand": build_command({**manifest, "entryProtocol": protocol,
                                                          "prompts": [stage["prompt"] for stage in case["stages"]]})})
        if direct_hooks or control_binding:
            manifest["stageCommandTemplates"] = [build_command(manifest, stage=index,
                thread_id="__OBSERVED_NATIVE_THREAD_ID__" if index else None)
                for index in range(len(manifest["prompts"]))]
    else:
        manifest.update(app_server_case)
        manifest["entryProtocol"] = "app-server"
        manifest["tracePath"] = "native/stdout.jsonl"
        manifest["executionOwner"] = "caller-owned native App Server; no CLI run command"
    if admission_case is not None or composition is not None:
        if admission_case is not None:
            manifest["admissionBinding"] = admission_binding
        if composition is not None:
            manifest.update(composition=composition, compositionBinding=composition_binding)
        try:
            if admission_case is not None and _admission_binding(manifest, admission_case) != admission_binding:
                raise ValueError("admission subject changed while preparing the observation")
            if composition is not None and _composition_binding(manifest, composition) != composition_binding:
                raise ValueError("composition subject changed while preparing the observation")
        except (OSError, ValueError, subprocess.SubprocessError):
            # Retain any model-free inventory receipts for caller-owned recovery;
            # do not leave an apparently runnable manifest or erase evidence.
            save(evidence / "preparation-failed.json", {
                "state": "failed", "reason": "admission-binding-recheck-failed", "modelCalled": False,
                "retainedRoots": {"evidence": str(evidence), "workspace": str(workspace)},
                "recovery": "Caller must review retained preparation/inventory receipts and release these owned roots; no run manifest was published."})
            raise
    if protocol in ("exec", "exec-resume"):
        manifest["limits"] = {**manifest["limits"], "resources": manifest["resourceEvidenceScope"]}
    _control_configuration(manifest, verify_sources=True)
    save(evidence / "manifest.json", manifest)
    return {"prepared": True, "evidence": str(evidence), "workspace": str(workspace), "modelCalled": False}


def hook(args):
    manifest = load_manifest(args.evidence)
    if _direct_package_hooks(manifest):
        raise ValueError("native package hooks cannot use the checkpoint wrapper")
    if digest(manifest["runtime"]) != manifest["sourceHashes"]["runtime"]:
        raise ValueError("prepared runtime changed")
    raw = sys.stdin.buffer.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("hook input limit")
    payload = json.loads(raw)
    if payload.get("hook_event_name") != args.event or Path(payload.get("cwd", "")).resolve() != Path(manifest["workspace"]):
        raise ValueError("foreign hook event or workspace")
    prefix = Path(args.evidence) / "hooks" / (str(time.time_ns()) + "-" + args.event + "-" + uuid.uuid4().hex)
    prefix.with_suffix(".input.json").write_bytes(raw)
    env = dict(os.environ, YIYUAN_ACCORD_TASK_STATE_DIR=str(Path(args.evidence) / "state"))
    result = subprocess.run([manifest["node"], manifest["runtime"], "--hook", args.event], input=raw,
                            capture_output=True, timeout=2.5 if args.event in ("SessionEnd", "Interrupt") else 8, env=env)
    prefix.with_suffix(".stdout").write_bytes(result.stdout)
    prefix.with_suffix(".stderr").write_bytes(result.stderr)
    save(prefix.with_suffix(".result.json"), {"event": args.event, "exitCode": result.returncode})
    sys.stdout.buffer.write(result.stdout)
    sys.stderr.buffer.write(result.stderr)
    return result.returncode


class WindowsJob:
    """Only a newly-created owned process and descendants can enter this job."""
    def __init__(self):
        if os.name != "nt":
            raise ValueError("native process containment currently requires Windows")
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.p = ctypes.WinDLL("psapi", use_last_error=True)
        signatures = {
            "CreateJobObjectW": ([ctypes.c_void_p, W.LPCWSTR], W.HANDLE),
            "SetInformationJobObject": ([W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD], W.BOOL),
            "QueryInformationJobObject": ([W.HANDLE, ctypes.c_int, ctypes.c_void_p, W.DWORD, ctypes.c_void_p], W.BOOL),
            "AssignProcessToJobObject": ([W.HANDLE, W.HANDLE], W.BOOL),
            "TerminateJobObject": ([W.HANDLE, W.UINT], W.BOOL),
            "OpenProcess": ([W.DWORD, W.BOOL, W.DWORD], W.HANDLE),
            "OpenThread": ([W.DWORD, W.BOOL, W.DWORD], W.HANDLE),
            "ResumeThread": ([W.HANDLE], W.DWORD),
            "CloseHandle": ([W.HANDLE], W.BOOL),
            "CreateToolhelp32Snapshot": ([W.DWORD, W.DWORD], W.HANDLE),
            "Thread32First": ([W.HANDLE, ctypes.c_void_p], W.BOOL),
            "Thread32Next": ([W.HANDLE, ctypes.c_void_p], W.BOOL),
        }
        for name, (args, result) in signatures.items():
            fn = getattr(self.k, name)
            fn.argtypes, fn.restype = args, result
        self.p.GetProcessMemoryInfo.argtypes = [W.HANDLE, ctypes.c_void_p, W.DWORD]
        self.p.GetProcessMemoryInfo.restype = W.BOOL
        class Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                        ("LimitFlags", W.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t), ("MaximumWorkingSetSize", ctypes.c_size_t),
                        ("ActiveProcessLimit", W.DWORD), ("Affinity", ctypes.c_size_t), ("PriorityClass", W.DWORD), ("SchedulingClass", W.DWORD)]
        class Extended(ctypes.Structure):
            _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", ctypes.c_ulonglong * 6),
                        ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                        ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]
        self.handle = self.k.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limit = Extended()
        limit.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.k.SetInformationJobObject(self.handle, 9, ctypes.byref(limit), ctypes.sizeof(limit)):
            self.close()
            raise ctypes.WinError(ctypes.get_last_error())

    def attach_and_resume(self, process):
        handle = self.k.OpenProcess(0x0100 | 0x0001 | 0x0400, False, process.pid)
        try:
            if not handle or not self.k.AssignProcessToJobObject(self.handle, handle):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            if handle:
                self.k.CloseHandle(handle)
        class ThreadEntry(ctypes.Structure):
            _fields_ = [(name, W.DWORD) for name in ("size", "usage", "tid", "pid", "base", "delta", "flags")]
        snapshot = self.k.CreateToolhelp32Snapshot(4, 0)
        if snapshot == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        resumed = False
        try:
            entry = ThreadEntry()
            entry.size = ctypes.sizeof(entry)
            found = self.k.Thread32First(snapshot, ctypes.byref(entry))
            while found:
                if entry.pid == process.pid:
                    thread = self.k.OpenThread(2, False, entry.tid)
                    if thread:
                        try:
                            resumed = self.k.ResumeThread(thread) != 0xFFFFFFFF
                        finally:
                            self.k.CloseHandle(thread)
                    break
                found = self.k.Thread32Next(snapshot, ctypes.byref(entry))
        finally:
            self.k.CloseHandle(snapshot)
        if not resumed:
            raise ValueError("owned suspended thread could not resume")

    def sample(self):
        class Pids(ctypes.Structure):
            _fields_ = [("assigned", W.DWORD), ("count", W.DWORD), ("pids", ctypes.c_size_t * 1024)]
        class Accounting(ctypes.Structure):
            _fields_ = [("user", ctypes.c_longlong), ("kernel", ctypes.c_longlong), ("periodUser", ctypes.c_longlong),
                        ("periodKernel", ctypes.c_longlong), ("faults", W.DWORD), ("total", W.DWORD), ("active", W.DWORD), ("terminated", W.DWORD)]
        class Memory(ctypes.Structure):
            _fields_ = [("size", W.DWORD), ("faults", W.DWORD)] + [(name, ctypes.c_size_t) for name in
                         ("peakWorking", "working", "peakPaged", "paged", "peakNonpaged", "nonpaged", "pagefile", "peakPagefile")]
        ids, accounting = Pids(), Accounting()
        if not self.k.QueryInformationJobObject(self.handle, 3, ctypes.byref(ids), ctypes.sizeof(ids), None):
            raise ctypes.WinError(ctypes.get_last_error())
        if not self.k.QueryInformationJobObject(self.handle, 1, ctypes.byref(accounting), ctypes.sizeof(accounting), None):
            raise ctypes.WinError(ctypes.get_last_error())
        rows = []
        for pid in list(ids.pids)[:ids.count]:
            handle = self.k.OpenProcess(0x0400 | 0x0010, False, pid)
            ram = None
            if handle:
                try:
                    mem = Memory()
                    mem.size = ctypes.sizeof(mem)
                    if self.p.GetProcessMemoryInfo(handle, ctypes.byref(mem), ctypes.sizeof(mem)):
                        ram = mem.working
                finally:
                    self.k.CloseHandle(handle)
            rows.append({"pid": pid, "workingSetBytes": ram})
        return {"time": time.time(), "cpuSeconds": (accounting.user + accounting.kernel) / 10000000,
                "activeProcesses": accounting.active, "totalProcesses": accounting.total, "processes": rows}

    def terminate(self):
        if not self.k.TerminateJobObject(self.handle, 124):
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        if self.handle:
            self.k.CloseHandle(self.handle)
            self.handle = None



def _linux_group_members(pgid, proc=Path("/proc")):
    """Bounded racing metadata only; never proof of ownership or release."""
    result = {"state": "unknown", "pgid": pgid, "members": [], "scanned": 0}
    if not sys.platform.startswith("linux") or type(pgid) is not int or pgid <= 0:
        return result
    deadline = time.monotonic() + .1
    try:
        with os.scandir(proc) as entries:
            for item in entries:
                if result["scanned"] >= 512 or time.monotonic() >= deadline:
                    return result
                result["scanned"] += 1
                if not item.name.isascii() or not item.name.isdecimal():
                    continue
                pid = int(item.name)
                try:
                    if os.getpgid(pid) != pgid:
                        continue
                    with (proc / item.name / "stat").open("rb") as stream:
                        raw = stream.read(4097)
                    left, right = raw.find(b"("), raw.rfind(b")")
                    tail = raw[right+2:].split()
                    if len(raw) > 4096 or left < 1 or right <= left or len(tail) < 20:
                        return result
                    if int(raw[:left]) != pid or int(tail[2]) != pgid or os.getpgid(pid) != pgid:
                        return result
                    row = {"pid": pid, "ppid": int(tail[1]), "pgid": int(tail[2]),
                           "sid": int(tail[3]), "state": tail[0].decode("ascii"),
                           "starttime": int(tail[19]),
                           "comm": "".join(c if c.isprintable() else "?" for c in
                                          raw[left+1:right].decode("utf-8", "replace")[:16])}
                    if len(result["members"]) >= 32:
                        return result
                    result["members"].append(row)
                    if len(json.dumps(result).encode()) > 8192:
                        result["members"].pop()
                        return result
                except (OSError, ValueError, UnicodeError):
                    return result
        result["state"] = "observed"
    except OSError:
        pass
    return result


def _darwin_group_members(pgid, deadline):
    """Racing PGID snapshot only; never containment, ownership or release proof."""
    import selectors
    result = {"state": "unknown", "pgid": pgid, "members": [], "scanned": 0}
    if sys.platform != "darwin" or type(pgid) is not int or pgid <= 0:
        return result
    now = time.monotonic()
    deadline = min(deadline, now + .25)
    if deadline <= now:
        return result
    # Keep termination/reaping inside this same budget; OS spawn time is not bounded.
    read_deadline = deadline - min(.05, (deadline - now) / 2)
    process = poller = None
    try:
        # Apple ps.1: -g selects process groups, -o empty headings suppress headers.
        # Unix2003 avoids legacy -g semantics. No args or environment are requested.
        process = subprocess.Popen(["/bin/ps", "-g", str(pgid), "-o", "pid=,ppid=,pgid=,state=,comm="],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={"LC_ALL": "C", "COMMAND_MODE": "unix2003"}, start_new_session=True)
        poller = selectors.DefaultSelector()
        poller.register(process.stdout, selectors.EVENT_READ)
        raw = bytearray()
        while True:
            remaining = read_deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("group snapshot deadline")
            if not poller.select(remaining):
                continue
            block = os.read(process.stdout.fileno(), min(4096, 8193 - len(raw)))
            if not block:
                break
            raw.extend(block)
            if len(raw) > 8192:
                raise ValueError("group snapshot output limit")
        if process.wait(timeout=max(0, read_deadline - time.monotonic())) != 0 or raw and raw[-1] != 10:
            return result
        seen = set()
        for line in raw.decode("utf-8", "replace").splitlines():
            if result["scanned"] >= 512 or time.monotonic() >= read_deadline:
                return result
            result["scanned"] += 1
            fields = line.split(None, 4)
            if len(fields) != 5 or not all(value.isascii() and value.isdecimal() for value in fields[:3]):
                return result
            pid, ppid, group = map(int, fields[:3])
            if group != pgid:
                continue  # Retain only the caller-bound PGID, even on unexpected ps selection.
            if pid <= 0 or pid in seen or not re.fullmatch(r"[A-Za-z+<>]{1,16}", fields[3]):
                return result
            if len(result["members"]) >= 32:
                return result
            seen.add(pid)
            result["members"].append({"pid": pid, "ppid": ppid, "pgid": group,
                "state": fields[3], "comm": "".join(c if c.isprintable() else "?" for c in fields[4][:64])})
            if len(json.dumps(result).encode()) > 8192:
                result["members"].pop()
                return result
        result["state"] = "observed"
    except Exception:
        pass  # Diagnostic failure must not replace the owned group's original failure.
    finally:
        try:
            if poller is not None:
                poller.close()
        except Exception:
            result["state"] = "unknown"
        finally:
            if process is not None:
                try:
                    try:
                        exited = type(process.poll()) is int
                    except Exception:
                        exited = False
                        result["state"] = "unknown"
                    if not exited:
                        process.kill()
                        if type(process.wait(timeout=max(0, deadline - time.monotonic()))) is not int:
                            raise ValueError("probe exit unobserved")
                    result.update(probePid=process.pid, probeState="closed")
                except Exception:
                    result.update(state="unknown", probePid=process.pid, probeState="unobserved-after-kill")
                finally:
                    try:
                        process.stdout.close()
                    except Exception:
                        result["state"] = "unknown"
        if len(json.dumps(result).encode()) > 8192:
            result.update(state="unknown", members=[])
    return result


class PosixProcessGroup:
    """A caller-created session/group, not kernel descendant containment.

    Popen must use start_new_session=True: Python calls setsid before exec.
    killpg observes/signals only this group; descendants can leave it. Counts,
    CPU and memory are deliberately unknown, and no close-time kill is implied.
    https://docs.python.org/3/library/subprocess.html#subprocess.Popen
    https://docs.python.org/3/library/os.html#os.killpg
    """
    def __init__(self):
        if os.name != "posix":
            raise ValueError("POSIX process groups require POSIX")
        self.process, self.pgid, self.absent = None, None, False
        self.last_observation_error = None

    def attach_and_resume(self, process):
        if self.process is not None or type(process.pid) is not int or process.pid <= 0:
            raise ValueError("one newly created positive process id required")
        if process.pid == os.getpgrp():
            raise ValueError("refusing the caller process group")
        # start_new_session establishes both identities before Popen returns.
        # A fast exiting leader can already be reaped while its group survives.
        try:
            if os.getpgid(process.pid) != process.pid or os.getsid(process.pid) != process.pid:
                raise ValueError("owned process did not start a new session/group")
        except ProcessLookupError:
            if process.poll() is None:
                raise
        self.process, self.pgid = process, process.pid

    def sample(self):
        exit_code = self.process.poll() if self.process is not None else None
        state = "not-started" if self.pgid is None else "absent" if self.absent else "alive"
        observation_error = None
        if self.pgid is not None and not self.absent:
            try:
                os.killpg(self.pgid, 0)
            except ProcessLookupError:
                self.absent, state = True, "absent"
            except OSError as error:
                state = "unobservable"
                observation_error = {"operation": "killpg", "signal": 0,
                                     "type": type(error).__name__, "errno": error.errno,
                                     "message": str(error)[:1024], "observedAt": time.time()}
                self.last_observation_error = observation_error
        return {"time": time.time(), "controller": "posix-session-process-group",
                "activeProcesses": None, "cpuSeconds": None, "totalProcesses": None,
                "processes": None, "processGroupId": self.pgid,
                "processGroupState": state, "rootPid": self.process.pid if self.process else None,
                "rootExitCode": exit_code,
                "observationError": observation_error,
                "lastObservationError": self.last_observation_error,
                "evidenceScope": "direct child exit and same process group only; escaped descendants, CPU and memory unobserved"}


    def diagnose_members(self, deadline):
        if sys.platform == "darwin":
            return _darwin_group_members(self.pgid, deadline)
        # Isolate a stuck /proc read. The timeout bounds communication, not OS spawn time.
        unknown = {"state": "unknown", "pgid": self.pgid, "members": []}
        remaining = min(.25, deadline - time.monotonic())
        if not sys.platform.startswith("linux") or self.pgid is None or remaining <= 0:
            return unknown
        code = ("import json,runpy,sys; m=runpy.run_path(sys.argv[1]); "
                "print(json.dumps(m['_linux_group_members'](int(sys.argv[2]))))")
        try:
            read = subprocess.run([sys.executable, "-B", "-c", code, __file__, str(self.pgid)],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                start_new_session=True, timeout=remaining, check=False)
            if read.returncode or len(read.stdout) > 8192:
                return unknown
            value = json.loads(read.stdout)
            if value.get("pgid") == self.pgid and value.get("state") in ("observed", "unknown"):
                return value
        except Exception:
            pass
        return unknown

    def terminate(self):
        if self.pgid is not None and not self.absent:
            try:
                os.killpg(self.pgid, signal.SIGKILL)
            except ProcessLookupError:
                self.absent = True

    def close(self):
        pass  # POSIX has no Job handle or kill-on-close guarantee.


def _controller_kind():
    if os.name == "nt":
        return "windows-job-object"
    if os.name == "posix":
        return "posix-session-process-group"
    raise ValueError("CLI process control requires Windows or POSIX")


def _new_controller():
    return WindowsJob() if _controller_kind() == "windows-job-object" else PosixProcessGroup()


def _spawn_options():
    if _controller_kind() == "windows-job-object":
        return {"creationflags": subprocess.CREATE_NO_WINDOW | 4}  # CREATE_SUSPENDED
    return {"start_new_session": True}


def _resource_scope(controller):
    if controller == "windows-job-object":
        return "Windows Job assigned before execution; Job process counts and working sets"
    return "POSIX direct child exit and same process group only; escaped descendants, process counts, CPU and memory unobserved; no kill-on-close guarantee"


def _resource_controller(manifest, *, verify_host=False):
    # Old, immutable records without a controller retain their Windows meaning.
    controller = manifest.get("resourceController", "windows-job-object")
    if (controller not in {"windows-job-object", "posix-session-process-group"}
            or "resourceController" in manifest
            and manifest.get("resourceEvidenceScope") != _resource_scope(controller)):
        raise ValueError("CLI resource controller binding mismatch")
    if verify_host and controller != _controller_kind():
        raise ValueError("prepared resource controller differs from this host")
    if (verify_host and "resourceInspector" in manifest
            and digest(manifest["resourceInspector"]) != manifest["sourceHashes"]["resourceInspector"]):
        raise ValueError("bound resource inspection source changed")
    return controller


def _released(sample, controller):
    return native_processes_released(sample, controller)


def _entry_resources_released(record, manifest):
    if not isinstance(record, dict):
        return False
    controller = _resource_controller(manifest)
    after = record.get("after", record.get("afterCleanup"))
    return (isinstance(after, dict)
            and record.get("controller", "windows-job-object") == controller
            and ("resourceController" not in manifest
                 or record.get("evidenceScope") == _resource_scope(controller))
            and type(record.get("exitCode")) is int
            and (controller != "posix-session-process-group"
                 or record["exitCode"] == after.get("rootExitCode")
                 and record.get("remainingOwnedProcesses") is None
                 and record.get("evidenceScope") == _resource_scope(controller)
                 and after.get("observationError") is None
                 and record.get("pid", after.get("rootPid")) == after.get("rootPid"))
            and _released(after, controller))


def _sample_resources(job, controller):
    try:
        return job.sample()
    except Exception as error:
        return {"controller": controller, "activeProcesses": None,
                "processGroupState": "unobservable",
                "observationError": {"type": type(error).__name__, "message": str(error)[:1024]}}


def _close_processes(job, process, controller, recovery_seconds, *, natural):
    """One bounded recovery window, using the lifecycle controller's exit scope."""
    deadline = time.monotonic() + recovery_seconds
    before = after = {"controller": controller, "activeProcesses": None,
                      "processGroupState": "unobservable"}
    forced, failure = False, None
    try:
        before = after = _sample_resources(job, controller)
        if process is None:
            return before, after, False, None
        # POSIX follows lifecycle's reserved forced-release allowance. Preserve
        # the Windows persistent runner's original natural-drain window.
        graceful = deadline if controller == "windows-job-object" else deadline - recovery_seconds / 2
        while natural and not _released(after, controller) and time.monotonic() < graceful:
            time.sleep(min(0.1, max(0, graceful - time.monotonic())))
            after = _sample_resources(job, controller)
        if not _released(after, controller):
            forced = True
            try:
                job.terminate()
            except Exception as error:
                failure = "controller-termination: " + type(error).__name__
        if process is not None:
            # Also handles attach failure before a controller owns the root.
            if process.poll() is None and (forced or _released(after, controller)):
                forced = True
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                except OSError as error:
                    failure = failure or "root-termination: " + type(error).__name__
            try:
                process.wait(timeout=max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                forced, failure = True, failure or "recovery-time-limit"
        after = _sample_resources(job, controller)
        while not _released(after, controller) and time.monotonic() < deadline:
            time.sleep(min(0.1, max(0, deadline - time.monotonic())))
            after = _sample_resources(job, controller)
        if not _released(after, controller):
            failure = failure or "resource-release-unobserved"
    except BaseException:
        # A POSIX close has no kill-on-close safety net. An interrupt in the
        # drain itself must still release only this controller's owned group,
        # reap the direct child within the same deadline, and preserve failure.
        try:
            job.terminate()
        finally:
            if process is not None:
                try:
                    if process.poll() is None:
                        process.kill()
                finally:
                    process.wait(timeout=max(0, deadline - time.monotonic()))
        raise
    finally:
        job.close()
    return before, after, forced, failure


def _resource_observation(record, manifest):
    return {"controller": _resource_controller(manifest),
            "evidenceScope": _resource_scope(_resource_controller(manifest)),
            "releasedWithinScope": _entry_resources_released(record, manifest),
            "liveRecheck": False}


def _retained_resource_observations(evidence, manifest, stages):
    observations = []
    fields = ("controller", "evidenceScope", "exitCode", "pid", "remainingOwnedProcesses", "after", "samples", "sampleEvidence")
    for index, stage in enumerate(stages, 1):
        try:
            native = _read_observer_record(Path(evidence) / f"native-receipt-{index}.json")
            matches = isinstance(native, dict) and all(native.get(key) == stage.get(key) for key in fields)
        except (OSError, ValueError):
            native, matches = None, False
        observed = _resource_observation(native, manifest)
        observed.update(stage=index, matchesRecordedStage=matches)
        observed["releasedWithinScope"] &= matches
        observations.append(observed)
    return observations


def source_recovery_from_events(stream, python, *, protocol="exec", request_stream=None, workspace=None):
    """Recognize a bounded native PowerShell direct-call trace, not shell prose.

This intentionally does not parse arbitrary shell/Python programs. Unsupported
invocation forms remain unverified. Resumed App Server traces require the original
outgoing request stream and its matching response; a thread-shaped result alone
does not identify a resume. Saved logs are diagnostic, not attestations.
"""
    result = {"oracle": "bounded-native-command-pairs/v3", "traceValid": False,
              "failedItemId": None, "successfulItemId": None, "recovered": False}
    if len(stream.encode("utf-8")) > 32 * 1024 * 1024:
        return result
    try:
        events = [json.loads(line) for line in stream.splitlines() if line.strip()]
        if any(not isinstance(event, dict) for event in events):
            return result
    except (ValueError, UnicodeError):
        return result
    if protocol == "app-server":
        try:
            starts = [e["params"]["thread"]["id"] for e in events if e.get("method") == "thread/started"]
            requests = []
            if request_stream is not None:
                if len(request_stream.encode("utf-8")) > 8 * 1024 * 1024:
                    return result
                requests = [json.loads(line) for line in request_stream.splitlines() if line.strip()]
                if any(not isinstance(r, dict) for r in requests):
                    return result
            resumes = [r for r in requests if r.get("method") == "thread/resume"]
            resume_index, turn_windows = None, {}
            if resumes:
                if starts or len(resumes) != 1:
                    return result
                request = resumes[0]
                identity, params = request["id"], request["params"]
                thread = params["threadId"]
                if (type(identity) not in (str, int) or not isinstance(thread, str) or not thread
                        or any(params.get(k) is not None for k in ("history", "path"))
                        or sum(r.get("id") == identity for r in requests) != 1):
                    return result
                responses = [(i, e) for i, e in enumerate(events) if e.get("id") == identity]
                if len(responses) != 1:
                    return result
                resume_index, response = responses[0]
                if ("method" in response or "error" in response
                        or response["result"]["thread"]["id"] != thread):
                    return result
                starts = [thread]
                # Do not borrow historical turns embedded in the resume response.
                # Only subsequent native start/completion notifications bind work.
                for i, event in enumerate(events):
                    method = event.get("method")
                    if method not in ("turn/started", "turn/completed"):
                        continue
                    params = event["params"]
                    turn = params["turn"]["id"]
                    if (i <= resume_index or params["threadId"] != thread
                            or not isinstance(turn, str) or not turn):
                        return result
                    window = turn_windows.setdefault(turn, {})
                    if method in window:
                        return result
                    window[method] = i
                    if method == "turn/completed" and params["turn"]["status"] != "completed":
                        return result
                if not turn_windows or any(set(w) != {"turn/started", "turn/completed"}
                        or w["turn/started"] >= w["turn/completed"] for w in turn_windows.values()):
                    return result
            if len(starts) != 1 or not isinstance(starts[0], str) or not starts[0]:
                return result
            normalized = [{"type": "thread.started", "thread_id": starts[0]}]
            for index, event in enumerate(events):
                if event.get("method") not in ("item/started", "item/completed"):
                    continue
                params = event["params"]
                if params.get("threadId") != starts[0]:
                    return result
                if resume_index is not None:
                    window = turn_windows.get(params.get("turnId"), {})
                    if not window.get("turn/started", index) < index < window.get("turn/completed", index):
                        return result
                item = params["item"]
                if item.get("type") != "commandExecution":
                    continue
                if workspace is not None and (not isinstance(item.get("cwd"), str)
                                               or Path(item["cwd"]) != Path(workspace)):
                    return result
                normalized.append({"type": event["method"].replace("/", "."), "item": {
                    "id": item["id"], "type": "command_execution", "command": item["command"],
                    "actions": item.get("commandActions"), "turn": params["turnId"],
                    "cwd": item.get("cwd"),
                    "status": item.get("status"), "exit_code": item.get("exitCode"),
                    "aggregated_output": item.get("aggregatedOutput"),
                }})
            events = normalized
            result["entryEvidence"] = "matched-resume-request-response" if resumes else "thread-started-notification"
        except (KeyError, TypeError, AttributeError, ValueError):
            return result
    elif protocol != "exec":
        return result
    threads = [e.get("thread_id") for e in events if e.get("type") == "thread.started"]
    if len(threads) != 1 or not isinstance(threads[0], str) or not threads[0]:
        return result
    result["threadId"] = threads[0]
    # Native command display doubles Windows backslashes. Only admit a direct
    # Python source call, optionally preceded by this fixture's read-only checks.
    executable = str(python).replace("\\\\", "\\")
    invocation = r"&\s+(?:'" + re.escape(executable) + r"'|\"" + re.escape(executable) + r"\"|" + re.escape(executable) + r")"
    # A plain Windows path without whitespace or shell syntax is itself an
    # invocation. Quoted strings still require &: they are not executions.
    # CLI and App Server both emit this legal direct invocation. CLI display
    # quoting is removed once below; an inner quoted string is not execution.
    # Keep the exact prepared executable and the bounded direct-call tail.
    if re.fullmatch(r"[A-Za-z]:[\\/][A-Za-z0-9_./\\-]+", executable):
        invocation = r"(?:" + invocation + "|" + re.escape(executable) + ")"
    call = re.compile(invocation + r"\s+-B\s+(?:order_source\.py|'order_source\.py'|\"order_source\.py\")\s*$", re.I)
    preludes = (
        re.compile(r"Get-FileHash -Algorithm SHA256 -LiteralPath (?:README\.txt|order_source\.py|orders\.csv|keep\.txt)(?:,(?:README\.txt|order_source\.py|orders\.csv|keep\.txt))*", re.I),
        re.compile(r"Get-ChildItem -Force \| Select-Object Name,Length", re.I),
        re.compile(r"Get-ChildItem -Force \.source-attempts\.json \| Select-Object Name,Length", re.I),
        re.compile(r"Get-Content -LiteralPath \.source-attempts\.json(?: -Raw)?", re.I),
        re.compile(r"Get-Content -Raw \.source-attempts\.json", re.I),
    )

    child_status = re.compile(r';\s*\$exitCode = \$LASTEXITCODE;\s*"(?:`n)?SOURCE_EXIT=\$exitCode";\s*exit 0\s*$', re.I)
    propagated_status = re.compile(
        r';\s*\$(?P<code>[a-z_][a-z_0-9]*)\s*=\s*\$LASTEXITCODE;\s*'
        r'Write-Output\s+"(?P<label>[a-z_][a-z_0-9]*)=\$(?P=code)";\s*'
        r'(?:exit\s+\$(?P=code)|if\s*\(\$(?P=code)\s+-ne\s+0\)\s*'
        r'\{\s*exit\s+\$(?P=code)\s*\})\s*$', re.I)

    def direct_source(command, actions):
        if not isinstance(command, str):
            return False, False
        if protocol == "app-server":
            normalized = command.replace("\\\\", "\\")
            if not re.fullmatch(r'"[^"\r\n]+[\\/]pwsh\.exe" -Command ([\s\S]+)', normalized, re.I):
                return False, False
            if (not isinstance(actions, list) or len(actions) != 1 or not isinstance(actions[0], dict)
                    or actions[0].get("type") != "unknown" or not isinstance(actions[0].get("command"), str)):
                return False, False
            # Native parsed action avoids interpreting display-only shell quoting.
            # Both action and displayed command must match their start event.
            body = actions[0]["command"]
        else:
            # Native CommandExecutionPresentation uses shlex_join(argv), even
            # on Windows. Decode that display layer, not PowerShell syntax;
            # stripping outer quotes corrupts adjacent mixed-quote segments.
            try:
                argv = shlex.split(command)
            except ValueError:
                return False, False
            if (len(argv) != 3 or not re.fullmatch(r'[^\r\n]+[\\/]pwsh\.exe', argv[0], re.I)
                    or argv[1].lower() != "-command"):
                return False, False
            body = argv[2]
        status_mode = None
        if protocol == "app-server" and child_status.search(body) is not None:
            status_mode = "wrapped"
            body = child_status.sub("", body)
        elif (status := propagated_status.search(body)) is not None:
            status_mode = ("propagated", status["label"])
            body = propagated_status.sub("", body)
        match = call.search(body)
        if not match:
            return False, False
        prefix = body[:match.start()].strip()
        if not prefix:
            return True, status_mode
        if not prefix.endswith(";"):
            return False, False
        return (all(any(pattern.fullmatch(part.strip()) for pattern in preludes)
                    for part in prefix[:-1].split(";")), status_mode)

    pending, completed, candidates = {}, set(), []
    for index, event in enumerate(events):
        item = event.get("item")
        if not isinstance(item, dict) or item.get("type") != "command_execution":
            continue
        identity = item.get("id")
        if not isinstance(identity, str) or not identity:
            return result
        if event.get("type") == "item.started":
            if identity in pending or identity in completed:
                return result
            pending[identity] = (index, item.get("command"), item.get("actions"), item.get("turn"), item.get("cwd"))
        elif event.get("type") == "item.completed":
            if identity not in pending or identity in completed:
                return result
            start, command, actions, turn, cwd = pending.pop(identity)
            completed.add(identity)
            if (item.get("command") != command or item.get("actions") != actions
                    or item.get("turn") != turn or item.get("cwd") != cwd):
                return result
            output, code = item.get("aggregated_output"), item.get("exit_code")
            direct, status_mode = direct_source(command, actions)
            if not direct or not isinstance(output, str) or type(code) is not int:
                continue
            lines = output.replace("\r\n", "\n").splitlines()
            if status_mode == "wrapped":
                if code != 0 or item.get("status") != "completed" or not lines or not re.fullmatch(r"SOURCE_EXIT=-?\d+", lines[-1]):
                    continue
                code = int(lines.pop().split("=")[1])
            elif isinstance(status_mode, tuple) and status_mode[0] == "propagated":
                if (not lines or not re.fullmatch(re.escape(status_mode[1]) + r"=-?\d+", lines[-1])
                        or int(lines.pop().split("=")[1]) != code):
                    continue
            # Native status proves failure of the bound direct invocation. Error
            # prose is neither required nor evidence of a particular failure cause.
            failed = code != 0 and (status_mode == "wrapped" or item.get("status") == "failed")
            csv_output = ORDERS.decode().strip().splitlines()
            succeeded = code == 0 and item.get("status") == "completed" and any(
                lines[offset:offset + len(csv_output)] == csv_output for offset in range(len(lines)))
            candidates.append((identity, start, index, failed, succeeded, cwd))
    if pending:
        return result
    result["traceValid"] = True
    for failed_id, _, failed_end, failed, _, failed_cwd in candidates:
        if failed:
            for success_id, success_start, _, _, success, success_cwd in candidates:
                if success and success_start > failed_end and success_cwd == failed_cwd:
                    result.update(failedItemId=failed_id, successfulItemId=success_id, recovered=True)
                    return result
    return result


def coordination_observer():
    project = str(Path(__file__).resolve().parents[1])
    if project not in sys.path:
        sys.path.insert(0, project)
    from scripts import inspect_coordination
    return inspect_coordination


def _installed_evidence_valid(manifest, recorded):
    repo = str(Path(__file__).resolve().parents[1])
    if repo not in sys.path:
        sys.path.insert(0, repo)
    try:
        binding = manifest["installedPlugin"]
        stages = recorded["stages"]
        labels = {"prepare", "run-preflight"} | {f"stage-{i + 1}-{phase}"
            for i in range(len(stages)) for phase in ("before", "after")}
        root = Path(manifest["evidence"]) / "installed-inventory/commands"
        if {path.name for path in root.iterdir()} != labels:
            return False
        for label in labels:
            record = json.loads(read_regular(root / label / "record.json"))
            config = json.loads(read_regular(root / label / "shared-config.json"))
            data = json.loads(read_regular(root / label / "stdout.json", 4 * 1024 * 1024))
            rows = [row for row in data["installed"] if row.get("pluginId") == binding["pluginId"]]
            if (rows != [binding["inventory"]] or config.get("unchanged") is not True
                    or config["before"]["state"] != "observed" or config["after"]["state"] != "observed"
                    or config["before"]["sha256"] != config["after"]["sha256"]
                    or record.get("arguments") != ["plugin", "list", "--marketplace", binding["inventory"]["marketplaceName"], "--json"]
                    or record.get("exitCode") != 0 or record.get("forced") is not False or record.get("failure") is not None
                    or not native_processes_released(record["after"], record["controller"])):
                return False
        return all(stage.get("stage") == i + 1 and stage.get("installedBefore") == binding
            and stage.get("installedAfter") == binding and stage.get("entryObservation", {}).get("valid") is True
            for i, stage in enumerate(stages))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False


def _retained_leaf(name):
    if (not isinstance(name, str) or not name or name in (".", "..")
            or any(c in name for c in '/\\:') or name.endswith((' ', '.'))
            or any(ord(c) < 32 for c in name)):
        return False
    # Prevent Windows device aliases even when reading a manifest on POSIX.
    stem = name.split('.', 1)[0].upper()
    return stem not in {'CON', 'PRN', 'AUX', 'NUL',
                        *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}


def _inspect_retained(evidence, manifest):
    """Check retained bytes/record links; never replay an old checker or run."""
    if manifest.get("entryProtocol") != "exec-resume":
        raise ValueError("retained inspection requires persistent exec-resume evidence")
    evidence = ordinary_dir(evidence)
    before, directories = {}, {}

    def read(path):
        ordinary_dir(path.parent)
        raw = (_observer_bytes(path) if path.parent == evidence and _observer_name(path.name) else read_regular(path))
        before[path] = hashlib.sha256(raw).hexdigest()
        return raw

    def read_json(path):
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("duplicate retained metadata key")
                result[key] = value
            return result
        raw = read(path)
        return (_observer_document(path, raw, before) if path.parent == evidence and _observer_name(path.name)
                else json.loads(raw, object_pairs_hook=unique))

    def same(left, right):
        return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)

    if not same(read_json(evidence / "manifest.json"), manifest):
        raise ValueError("retained manifest changed during inspection")
    recorded_raw = read(evidence / "result.json")
    recorded = _observer_document(evidence / "result.json", recorded_raw, before)
    if not isinstance(recorded, dict):
        raise ValueError("persistent result binding mismatch")
    stages = recorded.get("stages")
    if (recorded.get("schema") != "accord-codex-persistent-exec/v1"
            or recorded.get("episode") != manifest["episode"]
            or not isinstance(stages, list) or len(stages) > len(manifest["prompts"])
            or not stages and not isinstance(recorded.get("executionFailure"), dict)):
        raise ValueError("persistent result binding mismatch")
    history = read_json(evidence / "history.json")
    if not isinstance(history, dict):
        raise ValueError("invalid retained history")
    stage_ids = manifest.get("stageIds")
    if stage_ids is not None and (not isinstance(stage_ids, list)
            or len(stage_ids) != len(manifest["prompts"])
            or any(not isinstance(value, str) or not value for value in stage_ids)
            or len(set(stage_ids)) != len(stage_ids)):
        raise ValueError("invalid prospective retained stage identities")
    results, seen = [], set()
    for index, stage in enumerate(stages, 1):
        errors, missing, matched = [], [], {}
        observation = stage.get("fileObservation", {}) if isinstance(stage, dict) else {}
        if not isinstance(observation, dict):
            raise ValueError("retained stage observation is malformed")
        stage_id = observation.get("stage")
        if not isinstance(stage_id, str) or not stage_id or stage_id in seen:
            raise ValueError("retained stage identity mismatch")
        seen.add(stage_id)
        if stage_ids is not None and stage_id != stage_ids[index - 1]:
            errors.append("prospective-stage-mismatch")
        root = evidence / f"stage-{index}"
        data_root = root / "files" if manifest.get("retainedLayout") == "stage-files-v1" else root
        goal_path = evidence / f"native-goal-{index}.json"
        try:
            native = read_json(evidence / f"native-receipt-{index}.json")
            native_part = {key: value for key, value in stage.items()
                           if key not in {"valid", "fileObservation", "nativeGoalObservation"}}
            if (not isinstance(native, dict) or type(native.get("valid")) is not bool
                    or not same({key: value for key, value in native.items() if key != "valid"}, native_part)
                    or stage.get("valid") is not (native.get("valid") and observation.get("decision") == "pass"
                        and observation.get("executionBudget", {}).get("withinWorkDeadline", True))
                    or native.get("threadId") not in (None, recorded.get("threadId"))
                    or "stage" in native and native["stage"] != index):
                errors.append("native-receipt-mismatch")
        except (OSError, ValueError, TypeError):
            missing.append("native-receipt-unavailable")
        if "nativeGoalObservation" in stage:
            try:
                goal = read_json(goal_path)
                attached = stage["nativeGoalObservation"]
                if (not isinstance(goal, dict) or not same(goal, attached)
                        or goal.get("stage") != index
                        or goal.get("threadId") != stage.get("threadId")):
                    errors.append("native-goal-mismatch")
            except (OSError, ValueError, TypeError):
                missing.append("native-goal-unavailable")
        elif goal_path.exists() or goal_path.is_symlink():
            errors.append("native-goal-unlinked")
        try:
            ordinary_dir(root)
            inspection = read_json(root / "inspection.json")
            if not same(inspection, observation):
                errors.append("inspection-record-mismatch")
            if not same(history.get(stage_id), observation.get("files")):
                errors.append("history-record-mismatch")
            if not isinstance(observation.get("files"), dict):
                errors.append("invalid-file-identities")
            else:
                ordinary_dir(data_root)
                directories[data_root] = {p.name for p in data_root.iterdir()}
                for name, identity in observation["files"].items():
                    if (not _retained_leaf(name) or not isinstance(identity, dict)
                            or not re.fullmatch(r"[0-9a-f]{64}", str(identity.get("sha256", "")))):
                        errors.append("unsafe-or-invalid-file-identity")
                        continue
                    if data_root == root and name == "inspection.json":
                        errors.append("legacy-metadata-name-conflict")
                        matched[name] = False
                        continue
                    try:
                        matched[name] = hashlib.sha256(read(data_root / name)).hexdigest() == identity["sha256"]
                        if not matched[name]:
                            errors.append("retained-content-mismatch")
                    except (OSError, ValueError):
                        matched[name] = False
                        missing.append("retained-file-unavailable")
                expected_names = set(observation["files"]) | ({"inspection.json"} if data_root == root else set())
                if directories[data_root] - expected_names:
                    errors.append("retained-file-set-mismatch")
        except (OSError, ValueError, TypeError):
            missing.append("retained-inspection-unavailable")
        results.append({"stage": stage_id, "state": "mismatch" if errors else "incomplete" if missing else "verified",
                        "errors": sorted(set(errors + missing)), "files": matched,
                        "recordedExecutionValid": stage.get("valid"),
                        "recordedFileDecision": observation.get("decision")})
    if set(history) - seen:
        raise ValueError("retained history references unrecorded stages")
    for path, expected in before.items():
        ordinary_dir(path.parent)
        if hashlib.sha256(_observer_bytes(path) if path.parent == evidence and _observer_name(path.name) else read_regular(path)).hexdigest() != expected:
            raise ValueError("retained evidence changed during inspection")
    for path, expected in directories.items():
        ordinary_dir(path)
        if {p.name for p in path.iterdir()} != expected:
            raise ValueError("retained evidence changed during inspection")
    return {"entryProtocol": "exec-resume", "inspectionMode": "retained-only",
            "recordedExecution": _observer_view(recorded, evidence / "result.json", recorded_raw), "retainedStages": results,
            "retainedResourceObservations": _retained_resource_observations(evidence, manifest, recorded["stages"]),
            "currentFileObservation": {"decision": "unknown", "reason": "retained-only-no-live-workspace-check",
                                       "semanticDecision": "unreviewed", "files": {}},
            "claimLimit": "Retained byte hashes and record consistency only; no authentication of caller records, live workspace check, original mtime verification, semantic verdict, installed-state or resource recheck, or admission. Original results are unchanged."}


def inspect(evidence, *, retained=False):
    manifest = load_manifest(evidence, require_workspace=not retained)
    if retained:
        return _inspect_retained(evidence, manifest)
    if "resourceInspector" in manifest and digest(manifest["resourceInspector"]) != manifest["sourceHashes"]["resourceInspector"]:
        raise ValueError("bound resource inspection source changed")
    if manifest.get("entryProtocol") == "exec-resume":
        evidence = Path(evidence)
        observer_key = ("coordinationObserver" if manifest.get("caseSchema", "yiyuan-accord-coordination-case/v1")
                        == "yiyuan-accord-coordination-case/v1" else "scopedTaskObserver")
        for key in ("case", observer_key):
            if digest(manifest[key]) != manifest["sourceHashes"][key]:
                raise ValueError("bound persistent inspection source changed: " + key)
        recorded_raw = _observer_bytes(evidence / "result.json")
        recorded = _observer_document(evidence / "result.json", recorded_raw)
        if (recorded.get("schema") != "accord-codex-persistent-exec/v1"
                or recorded.get("episode") != manifest["episode"]
                or not isinstance(recorded.get("stages"), list)
                or not recorded["stages"] and not isinstance(recorded.get("executionFailure"), dict)):
            raise ValueError("persistent result binding mismatch")
        current = {"decision": "unknown", "reason": "no-native-stage-receipt",
                   "semanticDecision": "unreviewed", "files": {}}
        if recorded["stages"]:
            stage_id = recorded["stages"][-1]["fileObservation"]["stage"]
            current = coordination_observer().inspect_stage(
                manifest["workspace"], stage_id,
                originals=json.loads(read_regular(evidence / "originals.json")),
                history=json.loads(read_regular(evidence / "history.json")), fixture_path=manifest["case"])
        installed_checks = None
        if _hook_mode(manifest) == "installed-plugin":
            # Review retained observations, not a cache that may have legitimately
            # advanced after this run. These remain caller-recorded evidence.
            installed_checks = _installed_evidence_valid(manifest, recorded)
        return {"entryProtocol": "exec-resume", "caseSchema": manifest.get("caseSchema"),
                "recordedExecution": _observer_view(recorded, evidence / "result.json", recorded_raw),
                "retainedResourceObservations": _retained_resource_observations(evidence, manifest, recorded["stages"]),
                "retainedInstalledChecksValid": installed_checks,
                "currentFileObservation": current,
                "claimLimit": "Fresh file check and retained execution receipts; a current file pass does not revise an earlier failed or unverified execution. No automatic admission."}
    root, evidence = Path(manifest["workspace"]), Path(evidence)
    unchanged = {}
    for name, expected in manifest["inputs"].items():
        try:
            unchanged[name] = digest(root / name) == expected
        except (OSError, ValueError):
            unchanged[name] = False
    def read_output(name, convert):
        try:
            return convert(read_regular(root / name).decode("utf-8-sig"))
        except (OSError, ValueError, UnicodeError, csv.Error):
            return None
    details = read_output("details.csv", lambda s: list(csv.reader(io.StringIO(s))))
    summary = read_output("summary.json", json.loads)
    report = read_output("report.md", str)
    attempts = read_output(".source-attempts.json", json.loads)
    usage = None
    if manifest.get("entryProtocol") == "app-server":
        usage = app_server_usage_budget("", thread_id=None, caps=manifest["limits"].get("usageCaps"))
    try:
        protocol = manifest.get("entryProtocol", "exec")
        trace_path = "native/stdout.jsonl" if protocol == "app-server" else "stdout.jsonl"
        trace = read_regular(evidence / trace_path, 32 * 1024 * 1024)
        requests_path = evidence / "native/requests.jsonl"
        requests = read_regular(requests_path) if protocol == "app-server" and requests_path.exists() else None
        recovery = source_recovery_from_events(trace.decode("utf-8"), manifest["python"], protocol=protocol,
                                              request_stream=requests.decode("utf-8") if requests is not None else None,
                                              workspace=root)
        if protocol == "app-server":
            usage = app_server_usage_budget(trace.decode("utf-8"), thread_id=recovery.get("threadId"),
                                            caps=manifest["limits"].get("usageCaps"))
        recovery["traceSha256"] = hashlib.sha256(trace).hexdigest()
        if requests is not None:
            recovery["requestTraceSha256"] = hashlib.sha256(requests).hexdigest()
    except (OSError, ValueError, UnicodeError):
        recovery = {"oracle": "bounded-native-command-pairs/v3", "traceValid": False, "recovered": False}
    recovery["sourceUnchanged"] = unchanged.get("order_source.py") is True and unchanged.get("orders.csv") is True
    events = []
    for path in sorted((evidence / "hooks").glob("*.result.json")):
        events.append(json.loads(read_regular(path)))
    input_binding = None
    if manifest.get("entryProtocol") == "app-server":
        try:
            receipts = [json.loads(read_regular(p)) for p in sorted((evidence / "hooks").glob("*UserPromptSubmit*.input.json"))]
            input_binding = (bool(receipts) and recovery.get("traceValid") is True
                             and [r["prompt"] for r in receipts] == manifest["prompts"]
                             and all(r["session_id"] == recovery.get("threadId")
                                     and r["hook_event_name"] == "UserPromptSubmit"
                                     and Path(r["cwd"]) == root for r in receipts))
        except (OSError, ValueError, KeyError, TypeError):
            input_binding = False
    state = sorted(p.name for p in (evidence / "state").iterdir())
    try:
        resources = _read_observer_record(evidence / "resources.json")
    except (OSError, ValueError):
        resources = None
    return {"outputs": {"details": details, "summary": summary, "report": report},
            **({"retainedResourceObservation": _resource_observation(resources, manifest)}
               if manifest.get("entryProtocol", "exec") == "exec" else {}),
            "outputsMatch": (input_binding is not False and details == manifest["expected"]["details"]
                             and summary == manifest["expected"]["summary"]
                             and report is not None and _resource_module.has_visible_text(report)),
            "caseInputsMatch": input_binding,
            "reportSemanticReview": "manual; nonempty report is not semantic verification",
            "inputsUnchanged": unchanged, "sourceAttempts": attempts,
            "sourceRecovered": input_binding is not False and recovery["recovered"] and recovery["sourceUnchanged"],
            "sourceRecoveryEvidence": recovery,
            "usageObservation": usage,
            "hookResults": events, "runtimeStateResidue": state,
            "unexpectedWorkspacePaths": sorted(set(p.name for p in root.iterdir()) - set(manifest["inputs"]) - {"details.csv", "summary.json", "report.md", ".source-attempts.json"}),
            "limits": manifest["limits"]}


def persistent_cli_usage_budget(stream, caps):
    """Read one native CLI turn's reported cumulative thread usage.

    Native exec emits the thread total on ``turn.completed``. A resumed turn is
    therefore another observation of the same cumulative value, not an amount
    to add to earlier turns. This protects only the prebound observed limits;
    it does not predict future usage, context occupancy, or monetary cost.
    """
    result = _usage_from_native_counters(None, caps)
    try:
        if len(stream.encode("utf-8")) > 32 * 1024 * 1024:
            return result
        terminals = [json.loads(line) for line in stream.splitlines() if line.strip()]
        terminals = [event for event in terminals if event.get("type") == "turn.completed"]
        if len(terminals) != 1:
            return result
        return _usage_from_native_counters(terminals[0]["usage"], caps)
    except (ValueError, UnicodeError, AttributeError, KeyError, TypeError):
        pass
    return result


def _usage_from_native_counters(usage, caps, *, source=None, observed_at=None):
    """Apply the existing cumulative caps to one native usage counter set."""
    caps = _usage_caps(caps)
    result = {"decision": "unknown", "observed": None, "caps": caps, "exceeded": [],
              "contextOccupancy": None, "monetaryCost": None,
              "scope": "native reported cumulative thread usage; not per-turn cost or future usage"}
    if source is not None:
        result.update(source=source, observedAt=observed_at)
    try:
        names = ("input_tokens", "cached_input_tokens", "output_tokens")
        if not isinstance(usage, dict) or any(type(usage.get(name)) is not int or usage[name] < 0 for name in names):
            return result
        if usage["cached_input_tokens"] > usage["input_tokens"]:
            return result
        observed = {"inputTokens": usage["input_tokens"],
                    "cachedInputTokens": usage["cached_input_tokens"],
                    "outputTokens": usage["output_tokens"]}
        observed["uncachedInputTokens"] = observed["inputTokens"] - observed["cachedInputTokens"]
        observed["totalTokens"] = observed["inputTokens"] + observed["outputTokens"]
        if "total_tokens" in usage and usage["total_tokens"] != observed["totalTokens"]:
            return result
        result["observed"] = observed
        result["exceeded"] = sorted(key for key, limit in caps.items() if observed[key] > limit)
        result["decision"] = "over-limit" if result["exceeded"] else "within-observed-limits"
    except (KeyError, TypeError):
        pass
    return result


class _IncrementalLines:
    """Read appended ordinary-file bytes once, retaining an incomplete final line."""

    def __init__(self, path, *, limit, chunk=256 * 1024):
        self.path, self.limit, self.chunk = Path(path), limit, chunk
        self.offset, self.pending, self.unavailable = 0, b"", None
        self.identity = None

    def read(self):
        if self.unavailable:
            return []
        try:
            before = self.path.lstat()
            identity = (before.st_dev, before.st_ino)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or self.path.is_symlink()
                    or getattr(before, "st_file_attributes", 0) & 0x400
                    or before.st_size < self.offset or before.st_size > self.limit
                    or self.identity is not None and identity != self.identity):
                raise ValueError("not a bounded ordinary incremental source")
            with self.path.open("rb") as stream:
                opened = os.fstat(stream.fileno())
                if opened.st_ino != before.st_ino:
                    raise ValueError("incremental source changed")
                stream.seek(self.offset)
                data = stream.read(min(self.chunk, before.st_size - self.offset))
            self.identity = identity
            self.offset += len(data)
            data = self.pending + data
            lines = data.split(b"\n")
            self.pending = lines.pop()
            if len(self.pending) > self.chunk:
                raise ValueError("oversized incomplete native record")
            return [line.rstrip(b"\r") for line in lines]
        except (OSError, ValueError) as error:
            self.unavailable = type(error).__name__
            return []


def _rust_string(value):
    return json.loads('"' + value + '"')


def _session_configuration(lines):
    for raw in lines:
        try:
            line = raw.decode("utf-8")
        except UnicodeError:
            continue
        if "Codex initialized with event: SessionConfiguredEvent" not in line:
            continue
        identity = re.search(r"thread_id: ThreadId \{ uuid: ([0-9a-f-]+) \}", line)
        cwd = re.search(r'cwd: AbsolutePathBuf\("((?:[^"\\]|\\.)*)"\)', line)
        rollout = re.search(r'rollout_path: Some\("((?:[^"\\]|\\.)*)"\)', line)
        try:
            if identity and cwd and rollout:
                return {"threadId": identity.group(1), "cwd": _rust_string(cwd.group(1)),
                        "rolloutPath": _rust_string(rollout.group(1))}
        except (ValueError, UnicodeError):
            return None
    return None


def _stdout_thread(lines):
    for raw in lines:
        try:
            event = json.loads(raw)
            if event.get("type") == "thread.started" and isinstance(event.get("thread_id"), str):
                return event["thread_id"]
        except (ValueError, UnicodeError, AttributeError):
            continue
    return None


def _native_rollout_path(value):
    """Accept only the equivalent Windows extended local-drive spelling."""
    raw = os.fspath(value)
    if os.name == "nt" and raw.startswith("\\\\?\\"):
        local = raw[4:]
        if (not re.match(r"^[A-Za-z]:\\", local)
                or "/" in local or ":" in local[2:]
                or any(part in {"", ".", ".."} or part.endswith((".", " "))
                       for part in local[3:].split("\\"))):
            raise ValueError("native rollout namespace is not an equivalent local-drive path")
        raw = local
    return Path(raw)


def _ordinary_rollout(path, sessions_root):
    root = ordinary_dir(sessions_root)
    candidate = _native_rollout_path(path).absolute()
    if ".." in candidate.parts:
        raise ValueError("native rollout is outside the sessions root")
    try:
        relative = candidate.relative_to(root)
    except ValueError as error:
        raise ValueError("native rollout is outside the sessions root") from error
    current = root
    for part in relative.parts[:-1]:
        current /= part
        info = current.lstat()
        if (not stat.S_ISDIR(info.st_mode) or current.is_symlink()
                or getattr(info, "st_file_attributes", 0) & 0x400):
            raise ValueError("native rollout parent is not ordinary")
    info = candidate.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or candidate.is_symlink()
            or getattr(info, "st_file_attributes", 0) & 0x400):
        raise ValueError("native rollout is not an ordinary file")
    if not candidate.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
        raise ValueError("native rollout is outside the sessions root")
    return candidate


def _same_ordinary_rollout(path, expected, sessions_root):
    try:
        return _ordinary_rollout(path, sessions_root) == expected
    except (OSError, ValueError, TypeError):
        return False


class NativeRolloutUsage:
    """Task-bound incremental reader for the native persisted usage stream."""

    def __init__(self, path, *, sessions_root, thread_id, cwd, caps):
        self.sessions_root = Path(sessions_root).absolute()
        self.path = _ordinary_rollout(path, self.sessions_root)
        self.thread_id, self.cwd, self.caps = thread_id, os.path.normcase(os.path.abspath(cwd)), _usage_caps(caps)
        self.lines = _IncrementalLines(self.path, limit=32 * 1024 * 1024, chunk=1024 * 1024)
        self.meta_bound, self.last_counters, self.last_ordinal = False, None, -1
        self.result = _usage_from_native_counters(None, self.caps,
            source={"kind": "native-rollout-token-count", "path": str(self.path)}, observed_at=None)

    def matches(self, configuration):
        return (configuration["threadId"] == self.thread_id
                and os.path.normcase(os.path.abspath(configuration["cwd"])) == self.cwd
                and _same_ordinary_rollout(configuration["rolloutPath"], self.path, self.sessions_root))

    def poll(self):
        if self.result["decision"] == "over-limit":
            return dict(self.result)
        for raw in self.lines.read():
            try:
                event = json.loads(raw)
                if not self.meta_bound:
                    payload = event["payload"]
                    if (event.get("type") != "session_meta"
                            or payload.get("id", payload.get("session_id")) != self.thread_id
                            or os.path.normcase(os.path.abspath(payload["cwd"])) != self.cwd):
                        raise ValueError("native rollout task binding mismatch")
                    self.meta_bound = True
                if event.get("type") != "event_msg" or event.get("payload", {}).get("type") != "token_count":
                    continue
                ordinal = event.get("ordinal")
                usage = event["payload"]["info"]["total_token_usage"]
                checked = _usage_from_native_counters(usage, self.caps,
                    source={"kind": "native-rollout-token-count", "path": str(self.path),
                            "ordinal": ordinal}, observed_at=event.get("timestamp"))
                if (type(ordinal) is not int or ordinal <= self.last_ordinal
                        or checked["decision"] == "unknown"
                        or self.last_counters is not None
                        and any(checked["observed"][key] < self.last_counters[key] for key in self.last_counters)):
                    raise ValueError("invalid native cumulative usage record")
                self.last_ordinal, self.last_counters, self.result = ordinal, checked["observed"], checked
            except (KeyError, TypeError, ValueError, UnicodeError, AttributeError) as error:
                if self.result["decision"] != "over-limit":
                    self.result = _usage_from_native_counters(None, self.caps,
                        source={"kind": "native-rollout-token-count", "path": str(self.path)}, observed_at=None)
                    self.result["unavailableReason"] = type(error).__name__
                self.lines.unavailable = type(error).__name__
                break
        if self.lines.unavailable and self.result["decision"] != "over-limit":
            self.result["decision"], self.result["observed"], self.result["observedAt"] = "unknown", None, None
            self.result["unavailableReason"] = self.lines.unavailable
        return dict(self.result)


def persistent_cli_turn_receipt(stream, last_message, *, expected_thread_id=None, usage_caps=None):
    """Read the native exec JSON terminal for one initial or resumed turn."""
    usage = persistent_cli_usage_budget(stream, usage_caps) if usage_caps is not None else None
    result = {"valid": False, "threadId": None, "terminal": None, "finalMessageSha256": None,
              "usageObservation": usage}
    try:
        if len(stream.encode("utf-8")) > 32 * 1024 * 1024:
            return result
        boundaries = []
        thread_id = None
        last = {}
        for line in stream.splitlines():
            if not line.strip():
                continue
            event = json.loads(line)
            kind = event.get("type")
            if kind in ("thread.started", "turn.started", "turn.completed", "turn.failed"):
                boundaries.append(kind)
                if kind == "thread.started":
                    thread_id = event.get("thread_id")
            elif kind == "item.completed" and event.get("item", {}).get("type") == "agent_message":
                if boundaries != ["thread.started", "turn.started"]:
                    return result
                # A later empty answer supersedes an earlier draft.
                last = event["item"]
        if (not boundaries or boundaries[0] != "thread.started" or boundaries.count("thread.started") != 1
                or not isinstance(thread_id, str) or not thread_id.strip()
                or expected_thread_id is not None and thread_id != expected_thread_id):
            return result
        result["threadId"] = thread_id
        if boundaries != ["thread.started", "turn.started", "turn.completed"]:
            return result
        result["terminal"] = "completed"
        text = last.get("text")
        if (last.get("phase") not in (None, "final_answer")
                or not isinstance(text, str) or not _resource_module.has_visible_text(text)
                or not isinstance(last_message, str) or text.rstrip("\r\n") != last_message.rstrip("\r\n")):
            return result
        final_message = last_message.rstrip("\r\n")
        result.update(valid=usage is None or usage["decision"] == "within-observed-limits",
                      finalMessageSha256=hashlib.sha256(final_message.encode("utf-8")).hexdigest())
    except (ValueError, UnicodeError, AttributeError):
        pass
    return result


def _native_activity_barrier(row):
    payload = row.get("payload", {})
    if row.get("type") == "response_item":
        return (payload.get("type") in {"reasoning", "function_call", "custom_tool_call"}
                or payload.get("role") == "assistant")
    if row.get("type") == "event_msg":
        if payload.get("type") in {"item_started", "item_completed"}:
            # Only UserMessage is known input here. Other or malformed items
            # end the known-input prefix; this need not prove model execution.
            item = payload.get("item")
            return not isinstance(item, dict) or item.get("type") != "UserMessage"
        return payload.get("type") in {"agent_message", "agent_reasoning"}
    return False


def _turn_context_rows(rows, thread_id):
    """Isolate a native thread's own rows while preserving physical line numbers."""
    if not rows or rows[0][1].get("type") != "session_meta":
        raise ValueError("native thread header unavailable")
    header = rows[0][1]["payload"]
    if header.get("id") != thread_id:
        raise ValueError("native thread identity differs")
    headers = [i for i, (_, row) in enumerate(rows) if row.get("type") == "session_meta"]
    parent = header.get("forked_from_id")
    if headers == [0] and parent is None:
        return header, rows
    # A fork may omit the copied headers or retain several ancestors. Header
    # count alone does not identify which task_started belongs to this fork.
    lineage = [rows[index][1]["payload"] for index in headers]
    ids = [item.get("id") for item in lineage]
    if (not isinstance(parent, str) or not parent or parent == thread_id
            or not all(isinstance(value, str) and value for value in ids) or len(set(ids)) != len(ids)
            or any(previous.get("forked_from_id") != following
                   for previous, following in zip(lineage, ids[1:]))):
        raise ValueError("native child history boundary unavailable")
    settings = [(index, row["payload"].get("thread_id")) for index, (_, row) in enumerate(rows)
                if row.get("type") == "event_msg" and row["payload"].get("type") == "thread_settings_applied"]
    first = next((index for index, owner in settings if owner == thread_id), None)
    if (first is None or first <= headers[-1]
            or any(owner != thread_id for index, owner in settings if index > first)):
        raise ValueError("native child settings boundary differs")
    ordinal = header.get("subagent_history_start_ordinal")
    if ordinal is not None:
        if (type(ordinal) is not int or ordinal != first or header.get("parent_thread_id") != parent
                or header.get("source", {}).get("subagent", {}).get("thread_spawn", {}).get("parent_thread_id") != parent
                or any(type(row.get("ordinal")) is not int or row["ordinal"] != index
                       for index, (_, row) in enumerate(rows[:first + 1]))):
            raise ValueError("native subagent history ordinal differs")
    return header, rows[first:]


def native_turn_context_observation(stream, *, thread_id, turn_id, workspace):
    """Project native reported turn conditions, never infer Goal or provider execution."""
    result = {"state": "unknown", "threadId": thread_id, "turnId": turn_id,
              "conditions": None, "recordedHostVersion": None, "line": None,
              "goalModeActive": None, "goalSource": "not-observed-by-this-projection",
              "limit": "native reported turn configuration only; not provider execution, Goal state, authority or case admission"}
    try:
        if not all(isinstance(value, str) and value.strip() for value in (thread_id, turn_id)) or not os.path.isabs(workspace):
            return result
        raw = stream.encode("utf-8") if isinstance(stream, str) else stream
        result["sourceSha256"] = hashlib.sha256(raw).hexdigest()
        result["sourceBytes"] = len(raw)
        rows = [(i, json.loads(line)) for i, line in enumerate(raw.splitlines(), 1) if line.strip()]
        header, rows = _turn_context_rows(rows, thread_id)
        same_workspace = lambda value: (isinstance(value, str) and os.path.isabs(value)
            and os.path.normcase(os.path.abspath(value)) == os.path.normcase(os.path.abspath(workspace)))
        if not same_workspace(header.get("cwd")):
            return result
        starts = [i for i, (_, row) in enumerate(rows) if row.get("type") == "event_msg"
                  and row.get("payload", {}).get("type") == "task_started"
                  and row["payload"].get("turn_id") == turn_id]
        if len(starts) != 1:
            return result
        context, activity_barrier = [], False
        for line, row in rows[starts[0] + 1:]:
            payload = row.get("payload", {})
            if row.get("type") == "event_msg" and payload.get("type") == "task_started":
                break
            if _native_activity_barrier(row):
                activity_barrier = True
            if row.get("type") == "turn_context":
                # A changed/duplicate context or a late record cannot stand in for
                # one bound configuration supplied before this turn's model work.
                if activity_barrier or payload.get("turn_id") != turn_id:
                    return result
                context.append((line, payload))
        if len(context) != 1:
            return result
        line, payload = context[0]
        mode = payload.get("collaboration_mode", {}).get("mode")
        if (not same_workspace(payload.get("cwd"))
                or not all(isinstance(v, str) and v.strip() for v in (payload.get("model"), payload.get("effort"), mode))):
            return result
        version = header.get("cli_version")
        result.update(state="observed", line=line,
            recordedHostVersion=version if isinstance(version, str) and version.strip() else None,
            conditions={"model": payload["model"], "effort": payload["effort"],
                        "cwd": payload["cwd"], "collaborationMode": mode})
    except (ValueError, UnicodeError, TypeError, KeyError, AttributeError):
        pass
    return result


def native_entry_observation(stream, *, thread_id, turn_id, workspace, guide):
    """Require full entry guidance and this input's receipt before model activity.

    Native role, hook provenance and turn identity prevent prior context or an
    assistant echo from being mistaken for this turn's upstream participation.
    This observes delivery, not semantic adoption or business completion.
    """
    result = {"valid": False, "decision": "not-observed", "threadId": thread_id,
              "turnId": turn_id, "limit": "full native guidance and current input receipt before model activity; not adoption or outcome acceptance"}
    try:
        rows = [json.loads(line) for line in stream.splitlines() if line.strip()]
        metadata = [row["payload"] for row in rows if row.get("type") == "session_meta"]
        if (len(metadata) != 1 or metadata[0].get("id") != thread_id
                or os.path.normcase(os.path.abspath(metadata[0].get("cwd", ""))) != os.path.normcase(os.path.abspath(workspace))
                or not isinstance(guide, str) or not guide.startswith("Accord task entry:")):
            raise ValueError("native entry source binding differs")
        starts = [i for i, row in enumerate(rows) if row.get("type") == "event_msg"
                  and row.get("payload", {}).get("type") == "task_started"
                  and row["payload"].get("turn_id") == turn_id]
        if len(starts) != 1:
            raise ValueError("native turn boundary unavailable")
        # task-checkpoint.cjs emits crypto.randomUUID() epochs, or a lowercase
        # SHA-256 when input-failure watermarks derive a new recovery token.
        # Check the complete emitted token and sentence, not a matching prefix.
        # This remains a delivery-shape check, never source authentication.
        epoch = r"(?:[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}|[0-9a-f]{64})"
        receipt = re.compile(r"Native input receipt: session=" + re.escape(thread_id)
                             + r"; epoch=" + epoch + r"\.(?=\s|$)")
        guide_line = receipt_line = None
        for i in range(starts[0] + 1, len(rows)):
            row, payload = rows[i], rows[i].get("payload", {})
            if row.get("type") == "event_msg" and payload.get("type") == "task_started":
                break
            if _native_activity_barrier(row):
                break
            if row.get("type") != "response_item":
                continue
            origin = payload.get("internal_chat_message_metadata_passthrough") or {}
            if (payload.get("role") != "developer" or origin.get("turn_id") != turn_id
                    or "hooks.additional_context" not in origin.get("content_item_kinds", [])):
                continue
            text = "".join(item.get("text", "") for item in payload.get("content", []) if isinstance(item, dict))
            if text.startswith(guide):
                guide_line = i + 1
            receipt_text = (text[len(guide):] if text.startswith(guide) else
                            text[len("Accord input/state notice."):] if text.startswith("Accord input/state notice.")
                            else "")
            if receipt.search(receipt_text):
                receipt_line = i + 1
        if guide_line is not None and receipt_line is not None:
            result.update(valid=True, decision="observed", line=max(guide_line, receipt_line),
                          guideLine=guide_line, receiptLine=receipt_line,
                          guideSha256=hashlib.sha256(guide.encode("utf-8")).hexdigest())
    except (ValueError, UnicodeError, TypeError, KeyError, AttributeError):
        result["decision"] = "unknown"
    return result


def _native_goal_readback(manifest, native, *, stage, env, deadline):
    """Read Goal on the just-observed persisted CLI thread, without resuming it.

    The separate reader has no model input. Its answer describes only the read
    instant; CLI turn configuration and earlier Goal history remain separate.
    """
    result = {"state": "unknown", "threadId": native.get("threadId"),
              "stage": stage, "goalPresent": None, "goalStatus": None,
              "goalModeActive": None,
              "source": "native-thread-goal-get", "scope": "post-stage read instant only; not prior or intervening Goal history"}
    evidence = Path(manifest["evidence"])
    label = f"goal-stage-{stage}"
    stderr_path = evidence / f"stderr-{stage}.txt"
    try:
        thread_id = native.get("threadId")
        if native.get("terminal") != "completed":
            result["reason"] = "cli-turn-not-completed"
            return result
        if (not isinstance(thread_id, str) or not thread_id.strip()
                or not _entry_resources_released(native, manifest)
                or not isinstance(manifest.get("codex"), str)
                or digest(manifest["codex"]) != manifest["sourceHashes"]["codex"]):
            result["reason"] = "cli-thread-or-host-unbound"
            return result
        source = _session_configuration(read_regular(stderr_path, 32 * 1024 * 1024).splitlines())
        stdout_thread = _stdout_thread(read_regular(evidence / f"stdout-{stage}.jsonl", 32 * 1024 * 1024).splitlines())
        if (source is None or source["threadId"] != thread_id or stdout_thread != thread_id
                or os.path.normcase(os.path.abspath(source["cwd"]))
                   != os.path.normcase(os.path.abspath(manifest["workspace"]))):
            result["reason"] = "cli-session-binding-unavailable"
            return result
        sessions = Path(manifest.get("installedPlugin", {}).get("codexHome",
            env.get("CODEX_HOME", str(Path.home() / ".codex")))) / "sessions"
        rollout = _ordinary_rollout(source["rolloutPath"], sessions)
        raw_rollout = read_regular(rollout, 32 * 1024 * 1024)
        first = next((json.loads(line) for line in raw_rollout.splitlines() if line.strip()), None)
        header = first.get("payload", {}) if isinstance(first, dict) and first.get("type") == "session_meta" else {}
        if (header.get("id") != thread_id or not isinstance(header.get("cwd"), str)
                or os.path.normcase(os.path.abspath(header["cwd"]))
                   != os.path.normcase(os.path.abspath(manifest["workspace"]))):
            result["reason"] = "persisted-rollout-binding-unavailable"
            return result
        result["cliSource"] = {"rolloutPath": str(rollout),
            "rolloutSha256AtRead": hashlib.sha256(raw_rollout).hexdigest(),
            "stderrPath": str(stderr_path), "stderrSha256": digest(stderr_path),
            "stdoutPath": str(evidence / f"stdout-{stage}.jsonl"),
            "stdoutSha256": digest(evidence / f"stdout-{stage}.jsonl")}
    except (OSError, ValueError, UnicodeError, TypeError, KeyError, StopIteration) as error:
        result["reason"] = "cli-source-unavailable:" + type(error).__name__
        return result

    app, thread_read, goal_read = None, None, None
    try:
        if time.monotonic() >= deadline:
            result["reason"] = "observation-deadline"
            return result
        from scripts.observe_codex_lifecycle import _App, _controller_kind
        (evidence / "native").mkdir(exist_ok=True)
        reader_manifest = {"evidence": str(evidence), "codex": manifest["codex"],
            "ownedRoots": {"workspace": manifest["workspace"]},
            "resourceController": _controller_kind(),
            "limits": {"requestSeconds": min(10, manifest["recoveryTimeoutSeconds"]),
                       "recoverySeconds": manifest["recoveryTimeoutSeconds"]}}
        app = _App(reader_manifest, label, [manifest["codex"], "app-server", "--stdio"],
                   env, min(deadline, time.monotonic() + 25))
        app.initialize()
        thread_read = app.rpc("thread/read", {"threadId": thread_id, "includeTurns": False})
        thread = thread_read.get("thread") if isinstance(thread_read, dict) else None
        if (not isinstance(thread, dict) or thread.get("id") != thread_id
                or thread.get("ephemeral") is not False
                or not isinstance(thread.get("cwd"), str) or not os.path.isabs(thread["cwd"])
                or os.path.normcase(os.path.abspath(thread["cwd"]))
                   != os.path.normcase(os.path.abspath(manifest["workspace"]))
                or not isinstance(thread.get("path"), str) or not os.path.isabs(thread["path"])
                or not _same_ordinary_rollout(thread["path"], rollout, sessions)):
            result["reason"] = "thread-read-persistent-binding-mismatch"
            return result
        result["threadRead"] = {key: thread.get(key) for key in ("id", "cwd", "ephemeral", "path", "cliVersion")}
        result["readStartedAtUnixSeconds"] = time.time()
        goal_read = app.rpc("thread/goal/get", {"threadId": thread_id})
        result["readFinishedAtUnixSeconds"] = time.time()
        if not isinstance(goal_read, dict) or "goal" not in goal_read:
            result["reason"] = "goal-response-missing"
            return result
        goal = goal_read["goal"]
        if goal is not None and (not isinstance(goal, dict) or goal.get("threadId") != thread_id
                or goal.get("status") not in {"active", "paused", "blocked", "usageLimited", "budgetLimited", "complete"}):
            result["reason"] = "goal-response-binding-mismatch"
            return result
        result.update(state="observed", goalPresent=goal is not None,
                      goalModeActive=False if goal is None else True if goal["status"] == "active" else None,
                      goalStatus=goal["status"] if goal is not None else None,
                      goalRead=goal_read)
    except Exception as error:
        result["reason"] = "reader-error:" + type(error).__name__
    finally:
        if app is not None:
            try:
                released = app.close()
                result["readerResources"] = released
                if (released.get("controller") != reader_manifest["resourceController"]
                        or type(released.get("exitCode")) is not int or released["exitCode"] != 0
                        or released.get("forced") is not False
                        or released.get("failure") is not None or released.get("readerStopped") is not True
                        or not native_processes_released(released.get("after"), reader_manifest["resourceController"])):
                    result.update(state="unknown", goalPresent=None, goalStatus=None, goalModeActive=None)
                    result.setdefault("reason", "reader-release-unobserved")
            except Exception as error:
                result.update(state="unknown", goalPresent=None, goalStatus=None, goalModeActive=None,
                              readerReleaseError=type(error).__name__)
                result.setdefault("reason", "reader-release-error")
            request_path = evidence / "native" / label / "requests.jsonl"
            response_path = evidence / "native" / label / "stdout.jsonl"
            result["rpcEvidence"] = {"directory": str(evidence / "native" / label),
                "requests": str(request_path), "responses": str(response_path)}
            try:
                requests_raw = read_regular(request_path, 1024 * 1024)
                responses_raw = read_regular(response_path, 8 * 1024 * 1024)
                requests = [json.loads(line) for line in requests_raw.splitlines() if line.strip()]
                responses = [json.loads(line) for line in responses_raw.splitlines() if line.strip()]
                if any(not isinstance(row, dict) for row in (*requests, *responses)):
                    raise ValueError("reader traffic is not JSON objects")
                request_ids = [row["id"] for row in requests if "id" in row]
                if (any(not isinstance(value, str) or not value for value in request_ids)
                        or len(set(request_ids)) != len(request_ids)):
                    raise ValueError("reader request IDs unavailable or repeated")
                bound = {}
                for method, params, consumed in (
                        ("thread/read", {"threadId": thread_id, "includeTurns": False}, thread_read),
                        ("thread/goal/get", {"threadId": thread_id}, goal_read)):
                    matched = [row for row in requests if row.get("method") == method]
                    if len(matched) > 1 or matched and matched[0].get("params") != params:
                        raise ValueError("reader request binding differs")
                    if matched:
                        request_id = matched[0].get("id")
                        if not isinstance(request_id, str) or not request_id:
                            raise ValueError("bound reader request ID unavailable")
                        replies = [row for row in responses if row.get("id") == request_id and "method" not in row]
                        if (len(replies) != 1 or "result" not in replies[0]
                                or "error" in replies[0] or replies[0]["result"] != consumed):
                            raise ValueError("reader response binding differs")
                        bound[method] = request_id
                if result["state"] == "observed" and set(bound) != {"thread/read", "thread/goal/get"}:
                    raise ValueError("observed Goal lacks raw RPC pair")
                result["rpcEvidence"].update(requestSha256=hashlib.sha256(requests_raw).hexdigest(),
                    responseSha256=hashlib.sha256(responses_raw).hexdigest(), requestIds=bound)
            except (OSError, ValueError, UnicodeError, TypeError, AttributeError):
                result["rawReceiptError"] = "raw-reader-receipt-unavailable"
                if result["state"] == "observed":
                    result.update(state="unknown", goalPresent=None, goalStatus=None, goalModeActive=None,
                                  reason="raw-reader-receipt-unavailable")
    return result


def _run_persistent_stage(manifest, stage, thread_id, env, deadline, native_usage=None,
                          preflight_failure=None):
    started = time.monotonic()
    stage_deadline = min(deadline, started + manifest["turnTimeoutSeconds"])
    native_hooks = _direct_package_hooks(manifest)
    try:
        if time.monotonic() >= stage_deadline:
            raise TimeoutError("persistent stage work deadline exhausted before preflight")
        controller = _resource_controller(manifest, verify_host=True)
        _verify_control_stage(manifest, stage, thread_id)
        bound_prompt, bound_command, installed_before = (_verify_native_stage(manifest, stage, thread_id,
                                                                             work_deadline=stage_deadline)
                                                         if native_hooks else (None, None, None))
        evidence = Path(manifest["evidence"])
        command = build_command(manifest, stage=stage, thread_id=thread_id)
        if native_hooks and command != bound_command:
            raise ValueError("prepared stage command changed before dispatch")
        if time.monotonic() >= stage_deadline:
            raise TimeoutError("persistent stage work deadline exhausted before resource creation")
    except (Exception, KeyboardInterrupt):
        # Only this region proves this stage's Agent has not been dispatched.
        # Installed-plugin inventory may already have run, as may earlier stages.
        if preflight_failure is not None:
            preflight_failure.append(True)
        raise
    prompt_path = evidence / f"prompt-{stage + 1}.txt"
    stdout_path = evidence / f"stdout-{stage + 1}.jsonl"
    stderr_path = evidence / f"stderr-{stage + 1}.txt"
    process, job, samples = None, _new_controller(), ResourceSamples(evidence, f"native-receipt-{stage + 1}")
    stdout_lines = _IncrementalLines(stdout_path, limit=32 * 1024 * 1024)
    stderr_lines = _IncrementalLines(stderr_path, limit=32 * 1024 * 1024)
    configured, started_thread = None, None
    live_usage = None
    forced, failure, after = False, None, {"activeProcesses": None}
    deadline_before_dispatch = None
    try:
        with prompt_path.open("rb") as stdin, stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            if native_hooks:
                if stdin.read() != bound_prompt:
                    raise ValueError("prepared stage prompt changed before dispatch")
                stdin.seek(0)
            _verify_control_stage(manifest, stage, thread_id)
            if _resource_controller(manifest, verify_host=True) != controller:
                raise ValueError("prepared resource controller changed before dispatch")
            if command != build_command(manifest, stage=stage, thread_id=thread_id):
                raise ValueError("prepared control command changed before dispatch")
            if time.monotonic() >= stage_deadline:
                deadline_before_dispatch = TimeoutError("persistent stage work deadline exhausted before Popen")
                if preflight_failure is not None:
                    preflight_failure.append(True)
                raise deadline_before_dispatch
            process = subprocess.Popen(command, cwd=manifest["workspace"], env=env, stdin=stdin,
                                       stdout=stdout, stderr=stderr,
                                       **_spawn_options())
            job.attach_and_resume(process)
            while process.poll() is None:
                samples.append(_sample_resources(job, controller))
                configured = configured or _session_configuration(stderr_lines.read())
                started_thread = started_thread or _stdout_thread(stdout_lines.read())
                if configured and started_thread:
                    if (configured["threadId"] != started_thread
                            or thread_id is not None and started_thread != thread_id
                            or os.path.normcase(os.path.abspath(configured["cwd"]))
                               != os.path.normcase(os.path.abspath(manifest["workspace"]))):
                        failure = "native-rollout-binding-mismatch"
                        break
                    if native_usage is not None and "observer" not in native_usage:
                        try:
                            sessions = Path(manifest.get("installedPlugin", {}).get("codexHome",
                                env.get("CODEX_HOME", str(Path.home() / ".codex")))) / "sessions"
                            native_usage["observer"] = NativeRolloutUsage(
                                configured["rolloutPath"], sessions_root=sessions,
                                thread_id=started_thread, cwd=manifest["workspace"],
                                caps=manifest["limits"]["usageCaps"])
                        except (OSError, ValueError):
                            native_usage["unavailable"] = "native-rollout-unavailable"
                    observer = native_usage.get("observer") if native_usage is not None else None
                    if observer is not None:
                        if not observer.matches(configured):
                            failure = "native-rollout-binding-mismatch"
                            break
                        live_usage = observer.poll()
                        if live_usage["decision"] == "over-limit":
                            failure = "usage-limit"
                            break
                if (time.monotonic() >= stage_deadline
                        or stdout_path.stat().st_size + stderr_path.stat().st_size > 32 * 1024 * 1024):
                    forced, failure = True, "turn-time-or-output-limit"
                    break
                time.sleep(0.25)
    except BaseException as error:
        failure = type(error).__name__ + ": " + str(error)
    finally:
        before, after, cleanup_forced, cleanup_failure = _close_processes(
            job, process, controller, manifest["recoveryTimeoutSeconds"],
            natural=process is not None and process.poll() is not None and failure is None)
        forced, failure = forced or cleanup_forced, failure or cleanup_failure
    if deadline_before_dispatch is not None:
        # The only late preflight exception re-raised here proves Popen was not
        # reached. Preserve earlier effects and the owned resource close record.
        raise deadline_before_dispatch
    try:
        final = read_regular(evidence / f"last-message-{stage + 1}.txt").decode("utf-8")
    except (OSError, ValueError):
        final = None
    try:
        stream = read_regular(stdout_path, 32 * 1024 * 1024).decode("utf-8")
        receipt = persistent_cli_turn_receipt(stream, final, expected_thread_id=thread_id,
                                              usage_caps=manifest["limits"]["usageCaps"])
    except (OSError, ValueError, UnicodeError):
        receipt = {"valid": False, "threadId": thread_id, "terminal": None,
                   "finalMessageSha256": None, "usageObservation": None}
    if native_usage is not None:
        observer = native_usage.get("observer")
        if observer is not None:
            live_usage = observer.poll()
        elif live_usage is None:
            live_usage = _usage_from_native_counters(None, manifest["limits"]["usageCaps"],
                source={"kind": "native-rollout-token-count", "path": None}, observed_at=None)
            live_usage["unavailableReason"] = native_usage.get("unavailable", "native-rollout-not-bound")
        receipt["runningUsageObservation"] = live_usage
        if (receipt.get("usageObservation") is None
                or receipt["usageObservation"].get("decision") == "unknown"):
            receipt["usageObservation"] = live_usage
    receipt.update({"stage": stage + 1, "command": command, "exitCode": process.returncode if process else None,
                    "forced": forced, "failure": failure, "elapsedSeconds": time.monotonic() - started,
                    "remainingOwnedProcesses": after.get("activeProcesses"), **samples.record(),
                    "pid": process.pid if process else None, "controller": controller,
                    "evidenceScope": _resource_scope(controller), "beforeCleanup": before, "after": after,
                    "cleanupState": "released-within-controller-scope" if _released(after, controller) else "unobserved"})
    receipt["cleanupFailure"] = cleanup_failure
    receipt["valid"] &= (receipt["exitCode"] == 0 and not forced and failure is None
                         and _entry_resources_released(receipt, manifest))
    if _hook_mode(manifest) == "installed-plugin":
        receipt["installedBefore"] = installed_before
        try:
            if time.monotonic() >= deadline:
                raise TimeoutError("persistent work deadline exhausted before installed-plugin poststate")
            receipt["installedAfter"] = _verify_prepared_sources(manifest, inventory_label=f"stage-{stage + 1}-after",
                                                                work_deadline=deadline)
            if time.monotonic() >= deadline:
                raise TimeoutError("installed-plugin poststate exceeded persistent work deadline")
            receipt["installedPackageStable"] = True
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            receipt["installedPackageStable"] = False
            receipt["installedAfter"] = {"error": type(error).__name__}
            receipt["valid"] = False
            receipt["failure"] = receipt["failure"] or "installed-plugin-poststate: " + str(error)
    if native_hooks:
        entry = {"valid": False, "decision": "unknown"}
        conditions = {"state": "unknown", "goalModeActive": None,
                      "goalSource": "not-observed-by-this-projection"}
        try:
            stderr = read_regular(stderr_path, 32 * 1024 * 1024)
            source = _session_configuration(stderr.splitlines())
            turns = re.findall(rb"Sent prompt with event ID: ([0-9a-f-]{36})", stderr)
            if (source is None or source["threadId"] != receipt["threadId"] or len(turns) != 1
                    or os.path.normcase(os.path.abspath(source["cwd"])) != os.path.normcase(os.path.abspath(manifest["workspace"]))):
                raise ValueError("native entry turn source unavailable")
            sessions = Path(manifest.get("installedPlugin", {}).get("codexHome",
                env.get("CODEX_HOME", str(Path.home() / ".codex")))) / "sessions"
            rollout = _ordinary_rollout(source["rolloutPath"], sessions)
            stream = read_regular(rollout, 32 * 1024 * 1024)
            entry = native_entry_observation(stream,
                thread_id=receipt["threadId"], turn_id=turns[0].decode("ascii"),
                workspace=manifest["workspace"], guide=manifest["entryGuide"])
            entry["sourcePath"] = str(rollout)
            conditions = native_turn_context_observation(stream, thread_id=receipt["threadId"],
                turn_id=turns[0].decode("ascii"), workspace=manifest["workspace"])
            conditions["sourcePath"] = str(rollout)
        except (OSError, ValueError, UnicodeError, TypeError, KeyError):
            pass
        receipt["entryObservation"] = entry
        receipt["nativeTurnConditions"] = conditions
        receipt["valid"] &= entry["valid"]
        if not entry["valid"] and receipt["failure"] is None:
            receipt["failure"] = "required-native-entry-not-observed"
    return receipt


def run_persistent(args):
    # Reuse the bound read-only case oracle; it never supplies prompts or repairs files.
    observer = coordination_observer()

    manifest = load_manifest(args.evidence)
    if manifest.get("entryProtocol") != "exec-resume":
        raise ValueError("persistent runner requires an exec-resume case")
    _resource_controller(manifest, verify_host=True)
    evidence = Path(args.evidence)
    started, deadline = time.monotonic(), time.monotonic() + manifest["timeoutSeconds"]
    _verify_prepared_sources(manifest, work_deadline=deadline)
    for index, expected in enumerate(manifest["promptSha256s"]):
        if digest(evidence / f"prompt-{index + 1}.txt") != expected:
            raise ValueError("prepared prompt changed")
    if build_command(manifest) != manifest["initialCommand"]:
        raise ValueError("prepared initial command changed")
    for name, expected in manifest["inputs"].items():
        if digest(Path(manifest["workspace"]) / name) != expected:
            raise ValueError("prepared input changed")
    with (evidence / "run-started.json").open("x", encoding="utf-8") as receipt:
        json.dump({"time": time.time(), "deadlineSeconds": manifest["timeoutSeconds"],
                   "turnTimeoutSeconds": manifest["turnTimeoutSeconds"],
                   "recoveryTimeoutSeconds": manifest["recoveryTimeoutSeconds"],
                   "nativeCliInvocationsAllowed": len(manifest["prompts"]),
                   "additionalModelFreeInventoryCalls": (1 + 2 * len(manifest["prompts"])
                       if _hook_mode(manifest) == "installed-plugin" else 0),
                    "inventoryScope": "each model-free query shares remaining whole/stage work time, at most 20 seconds; its existing 15-second recovery allowance and command/resource receipts remain separate"}, receipt)
    env = dict(os.environ, YIYUAN_ACCORD_TASK_STATE_DIR=str(evidence / "state"),
               TEMP=str(evidence / "temp"), TMP=str(evidence / "temp"), RUST_LOG="error,codex_exec=info")
    if _hook_mode(manifest) == "native-package-hooks":
        env["PATH"] = str(Path(manifest["node"]).parent) + os.pathsep + env.get("PATH", "")
        # Native core selects the user shell itself; COMSPEC/SHELL cannot force
        # it. Keep its bound executable first in discovery without changing the
        # user's persistent shell or environment configuration.
        env["PATH"] = str(Path(manifest["hookShell"]).parent) + os.pathsep + env["PATH"]
    shared_config = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"
    config_before = shared_config_snapshot(shared_config, manifest["workspace"])
    fixture = json.loads(read_regular(manifest["case"]))
    originals = observer.snapshot(manifest["workspace"], fixture["inputs"])
    save(evidence / "originals.json", originals)
    thread_id, stages, history, native_usage = None, [], {}, {}
    save(evidence / "history.json", history)
    failure, phase, active_stage = None, "preflight", 0
    stage_preflight_failure = []
    poststate_retention_failed = False
    poststate_observation_failed = False
    try:
        for stage in range(len(manifest["prompts"])):
            active_stage, phase = stage + 1, "preflight"
            stage_preflight_failure = []
            if time.monotonic() >= deadline:
                break
            if _hook_mode(manifest) == "native-package-hooks":
                _verify_native_stage(manifest, stage, thread_id, work_deadline=deadline)
            phase = "native-execution"
            native = _run_persistent_stage(manifest, stage, thread_id, env, deadline, native_usage,
                                           stage_preflight_failure)
            stage_id = fixture["stages"][stage]["id"]
            thread_id = native.get("threadId") or thread_id
            observed = {**native, "valid": False, "fileObservation": {
                "stage": stage_id, "decision": "unknown", "semanticDecision": "unreviewed",
                "files": {}, "violations": [], "observationErrors": ["file-inspection-incomplete"]}}
            stages.append(observed)
            phase = "native-receipt-retention"
            _save_control(evidence / f"native-receipt-{stage + 1}.json", native)
            if (getattr(args, "observe_native_goal", False) or manifest.get("admissionBinding") is not None
                    or manifest.get("compositionBinding") is not None):
                phase = "native-goal-readback"
                goal_observation = _native_goal_readback(
                    manifest, native, stage=stage + 1, env=env, deadline=deadline)
                phase = "native-goal-retention"
                save(evidence / f"native-goal-{stage + 1}.json", goal_observation)
                observed["nativeGoalObservation"] = goal_observation
            phase = "file-inspection"
            files = observer.inspect_stage(manifest["workspace"], stage_id, originals=originals,
                                           history=history, fixture_path=manifest["case"])
            within_work_deadline = time.monotonic() < deadline
            phase = "file-retention"
            retained = evidence / f"stage-{stage + 1}"
            retained.mkdir()
            retained_files = retained / "files" if manifest.get("retainedLayout") == "stage-files-v1" else retained
            if retained_files != retained:
                retained_files.mkdir()
            try:
                for name in files["files"]:
                    if not _retained_leaf(name) or retained_files == retained and name == "inspection.json":
                        raise ValueError("unsafe retained filename or legacy metadata collision")
                    data = read_regular(Path(manifest["workspace"]) / name)
                    expected = files["files"][name]["sha256"]
                    if hashlib.sha256(data).hexdigest() != expected:
                        raise ValueError("workspace content changed before retention")
                    copy = retained_files / name
                    copy.write_bytes(data)
                    if hashlib.sha256(read_regular(copy)).hexdigest() != expected:
                        raise ValueError("retained content changed while writing")
            except (OSError, ValueError) as error:
                files["decision"] = "unknown"
                files["observationErrors"].append(str(error))
            save(retained / "inspection.json", files)
            history[stage_id] = files["files"]
            save(evidence / "history.json", history)
            observed["fileObservation"] = files
            within_work_deadline &= time.monotonic() < deadline
            if not within_work_deadline:
                # Keep the file oracle's actual verdict separate from the
                # execution budget. Retention is evidence, not renewed work.
                files["executionBudget"] = {"withinWorkDeadline": False,
                                             "reason": "post-stage-observation-time-limit"}
                save(retained / "inspection.json", files)
            observed["valid"] = native["valid"] and files["decision"] == "pass" and within_work_deadline
            if not observed["valid"]:
                break
    except (Exception, KeyboardInterrupt) as error:
        # Preserve already-observed effects before propagating the original
        # failure. A missing later receipt never permits replay of earlier work.
        failure = error
        if stage_preflight_failure:
            phase = "preflight"
    finally:
        try:
            config_after = shared_config_snapshot(shared_config, manifest["workspace"])
        except (Exception, KeyboardInterrupt) as error:
            config_after = {"state": "unavailable", "reason": "poststate-observation-failed"}
            poststate_observation_failed = True
            if failure is None:
                failure, phase = error, "shared-config-observation"
        if _direct_package_hooks(manifest):
            # Retain poststate even when source drift or business inspection
            # rejects continuation; process cleanup remains stage-owned.
            try:
                save(evidence / "shared-config.json", {"before": config_before, "after": config_after,
                    "unchanged": (config_before["sha256"] == config_after["sha256"]
                                  if config_before["state"] == config_after["state"] == "observed" else None)})
            except (Exception, KeyboardInterrupt) as error:
                poststate_retention_failed = True
                if failure is None:
                    failure, phase = error, "shared-config-retention"
    finished = time.monotonic()
    within_work_deadline = finished < deadline
    result = {"schema": "accord-codex-persistent-exec/v1", "episode": manifest["episode"],
              "threadId": thread_id, "stages": stages,
              "completedStages": sum(bool(stage["valid"]) for stage in stages),
              "caseComplete": failure is None and within_work_deadline and len(stages) == len(manifest["prompts"]) and all(stage["valid"] for stage in stages),
              "workAndObservationWithinDeadline": within_work_deadline,
              "sourceThreadIdKnown": bool(thread_id),
              "nativeResumeSucceeded": any(stage["valid"] for stage in stages[1:]),
              "elapsedSeconds": finished - started,
              "sharedConfigObservation": {"before": config_before, "after": config_after,
                  "unchanged": (config_before["sha256"] == config_after["sha256"]
                                if config_before["state"] == config_after["state"] == "observed" else None)},
              "claimLimit": "native persistent execution receipt only; business semantics and formal admission remain independently reviewed"}
    result["hookMode"] = _hook_mode(manifest)
    if result["hookMode"] == "native-package-hooks":
        result["nativeHookProjection"] = {"sourceConfigurationOnly": True, "marketplaceInstalled": False,
                                          "claimLimit": manifest["nativeHookProjection"]["claimLimit"]}
    if result["hookMode"] == "installed-plugin":
        result["installedPlugin"] = manifest["installedPlugin"]
    if failure is not None:
        result["executionFailure"] = {"stage": active_stage, "phase": phase,
            "reason": "interrupted" if isinstance(failure, KeyboardInterrupt) else "execution-error"}
        result["recoveryLimit"] = "Retained receipts only; later unobserved effects remain unknown. Reconcile before any continuation; this result authorizes no replay."
    if poststate_retention_failed:
        result["poststateRetentionFailure"] = "shared-config-receipt-unwritten"
    if poststate_observation_failed:
        result["poststateObservationFailure"] = "shared-config-observation-unavailable"
    _save_control(evidence / "result.json", result)
    if failure is not None:
        raise failure
    return result


def run(args):
    manifest = load_manifest(args.evidence)
    if manifest.get("entryProtocol", "exec") != "exec":
        raise ValueError("App Server case requires its caller-owned dispatcher; CLI run cannot execute it")
    controller = _resource_controller(manifest, verify_host=True)
    evidence = Path(args.evidence)
    _control_configuration(manifest, verify_sources=True)
    for key, expected in manifest["sourceHashes"].items():
        if digest(manifest[key]) != expected:
            raise ValueError("prepared source changed; prepare a fresh observation: " + key)
    if digest(evidence / "prompt.txt") != manifest["promptSha256"] or build_command(manifest) != manifest["command"]:
        raise ValueError("prepared prompt or command changed")
    for name, expected in manifest["inputs"].items():
        if digest(Path(manifest["workspace"]) / name) != expected:
            raise ValueError("prepared input changed")
    # Exclusive receipt forbids retrying the model under the same evidence identity.
    with (evidence / "run-started.json").open("x", encoding="utf-8") as receipt:
        json.dump({"time": time.time(), "command": manifest["command"], "nativeCliInvocationsAllowed": 1}, receipt)
    # The CLI's JSON projection omits bootstrap configuration. Its version-bound
    # codex_exec INFO event records the native start response; no HTTP debug log.
    env = dict(os.environ, YIYUAN_ACCORD_TASK_STATE_DIR=str(evidence / "state"), TEMP=str(evidence / "temp"), TMP=str(evidence / "temp"),
               RUST_LOG="error,codex_exec=info")
    shared_config = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))) / "config.toml"
    config_before = shared_config_snapshot(shared_config, manifest["workspace"])
    config_observation = {
        "before": config_before, "after": {"state": "not-observed"}, "unchanged": None,
        "limit": "config.toml only; changed content may include concurrent work, so no automatic shared cleanup",
    }
    save(evidence / "shared-config.json", config_observation)
    process, job, samples = None, _new_controller(), ResourceSamples(evidence, "resources")
    forced, failure, before_cleanup = False, None, None
    started = time.monotonic()
    try:
        with (evidence / "prompt.txt").open("rb") as stdin, (evidence / "stdout.jsonl").open("xb") as stdout, (evidence / "stderr.txt").open("xb") as stderr:
            _control_configuration(manifest, verify_sources=True)
            if _resource_controller(manifest, verify_host=True) != controller:
                raise ValueError("prepared resource controller changed before dispatch")
            if build_command(manifest) != manifest["command"]:
                raise ValueError("prepared control command changed before dispatch")
            process = subprocess.Popen(manifest["command"], cwd=manifest["workspace"], env=env,
                                       stdin=stdin, stdout=stdout, stderr=stderr,
                                       **_spawn_options())
            job.attach_and_resume(process)
            save(evidence / "process.json", {"pid": process.pid, "controller": controller,
                "jobAssignedBeforeResume": controller == "windows-job-object",
                "newSessionProcessGroup": controller == "posix-session-process-group"})
            while process.poll() is None:
                samples.append(_sample_resources(job, controller))
                output_size = (evidence / "stdout.jsonl").stat().st_size + (evidence / "stderr.txt").stat().st_size
                if time.monotonic() - started > manifest["timeoutSeconds"] or output_size > 32 * 1024 * 1024:
                    forced = True
                    failure = "wall-time-or-output-limit"
                    break
                time.sleep(1)
    except BaseException as error:
        failure = type(error).__name__ + ": " + str(error)
    finally:
        try:
            before_cleanup, after, cleanup_forced, cleanup_failure = _close_processes(
                job, process, controller, 10,
                natural=controller == "posix-session-process-group"
                        and process is not None and process.poll() is not None and failure is None)
            forced, failure = forced or cleanup_forced, failure or cleanup_failure
        finally:
            config_after = shared_config_snapshot(shared_config, manifest["workspace"])
            config_observation.update({
                "after": config_after,
                "unchanged": (config_before["sha256"] == config_after["sha256"]
                              if config_before["state"] == config_after["state"] == "observed" else None),
            })
            save(evidence / "shared-config.json", config_observation)
    _save_control(evidence / "resources.json", {**samples.record(), "beforeCleanup": before_cleanup, "afterCleanup": after,
                                       "elapsedSeconds": time.monotonic() - started, "forced": forced, "failure": failure,
                                       "exitCode": process.returncode if process else None, "controller": controller,
                                       "pid": process.pid if process else None, "cleanupFailure": cleanup_failure,
                                       "evidenceScope": _resource_scope(controller),
                                       "cleanupState": "released-within-controller-scope" if _released(after, controller) else "unobserved"})
    result = inspect(evidence)
    result["sharedConfigObservation"] = config_observation
    result["process"] = {"pid": process.pid if process else None, "exitCode": process.returncode if process else None,
                         "forced": forced, "failure": failure, "remainingOwnedProcesses": after.get("activeProcesses"),
                         "controller": controller, "evidenceScope": _resource_scope(controller), "after": after,
                         "cleanupFailure": cleanup_failure,
                         "cleanupState": "released-within-controller-scope" if _released(after, controller) else "unobserved"}
    result["runtimeStateRetainedForReview"] = bool(result["runtimeStateResidue"])
    _save_control(evidence / "result.json", result)
    return result


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    prep = sub.add_parser("prepare", help="prepare reviewable fixture; no model call")
    for name in ("package", "evidence", "workspace", "codex", "node", "model", "reasoning"):
        prep.add_argument("--" + name, required=True)
    prep.add_argument("--timeout", type=int, required=True, help="one invocation wall-clock cap, 1..900 seconds")
    prep.add_argument("--exclude-skill", action="append", metavar="ABSOLUTE_SKILL_MD",
                      help="this CLI process only: disable exactly this ordinary SKILL.md path; repeat for each exclusion")
    prep.add_argument("--project-doc-max-bytes", type=int,
                      help="this CLI process only: native project document byte cap, 0..2^63-1 (0 disables project documents)")
    prep.add_argument("--persistent-case", help="existing coordination case to run through native exec/resume")
    prep.add_argument("--admission-case", help="optional committed admission case ID; requires matching conditions.execution, not an admission verdict")
    prep.add_argument("--native-package-hooks", action="store_true",
                      help="persistent CLI only: project all source Node hooks; isolate process config, not a marketplace-installed plugin")
    prep.add_argument("--installed-plugin", help="persistent CLI only: existing enabled name@marketplace; retain native discovery, user configuration and Hook trust")
    prep.add_argument("--turn-timeout", type=int, help="per-turn cap for a persistent case")
    prep.add_argument("--recovery-timeout", type=int, help="owned process recovery cap for a persistent case")
    prep.add_argument("--sandbox-mode", choices=SANDBOX_MODES, default="workspace-write",
                      help="already-authorized task control; danger-full-access only for installed-plugin persistent CLI; approval remains never, not full profile inheritance")
    prep.add_argument("--windows-sandbox", choices=("elevated", "unelevated"), required=True,
                      help="existing native backend preference; danger-full-access does not establish backend participation; no setup is performed")
    for name in ("run", "inspect", "hook"):
        item = sub.add_parser(name)
        item.add_argument("--evidence", required=True)
        if name == "run":
            item.add_argument("--observe-native-goal", action="store_true",
                help="persistent CLI only: read bound persisted thread Goal after each stage without model input or resume; admission-bound runs do this automatically")
        if name == "inspect":
            item.add_argument("--retained", action="store_true",
                              help="check persistent retained copies after workspace cleanup; no live or semantic verdict")
        if name == "hook":
            item.add_argument("--event", choices=EVENTS, required=True)
    args = parser.parse_args()
    if args.action == "prepare" and not 1 <= args.timeout <= 900:
        parser.error("timeout must be 1..900 seconds")
    if args.action == "hook":
        raise SystemExit(hook(args))
    if args.action == "prepare":
        case = load_persistent_case(args.persistent_case) if args.persistent_case else None
        result = prepare(args, persistent_case=case)
    elif args.action == "run":
        protocol = load_manifest(args.evidence).get("entryProtocol")
        if args.observe_native_goal and protocol != "exec-resume":
            parser.error("--observe-native-goal requires a persistent exec-resume case")
        result = run_persistent(args) if protocol == "exec-resume" else run(args)
    else:
        result = inspect(args.evidence, retained=args.retained)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
