"""Prepare, run and inspect one bounded no-model Codex package lifecycle episode.

The runner uses only task-owned CODEX_HOME, marketplace, workspace, state and
temporary roots.  ``prepare`` freezes every executable source before ``run``;
``run`` is exclusive and retains raw native traffic; ``inspect`` never repairs
or fills missing observations.  This is a mechanism observation, not Agent
behaviour, Desktop/IDE equivalence, product value or release acceptance.
Windows uses pre-execution Job containment. POSIX uses a new session/process
group and observes direct-child exit and group disappearance only; descendants
can escape that group. Controller identity and this evidence limit are frozen
at preparation and retained in execution/inspection. Unknown or live process
post-state retains owned roots rather than claiming cleanup.
"""

from __future__ import annotations

import argparse
import hashlib
import http.server
import json
import math
import os
from pathlib import Path
import queue
import re
import shutil
import stat
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.codex_rpc import BoundedRpc
from scripts.inspect_native_resources import _valid_after, native_processes_released, read_native_resource_records
from scripts.observe_codex_entry import PosixProcessGroup, WindowsJob, digest, read_regular, save


SCHEMA = "accord-codex-lifecycle/v2"
HOOK_DECLARATION = "hooks/hooks.json"
MARKETPLACE_MANIFEST = ".agents/plugins/marketplace.json"
MALFORMED_MARKETPLACE = b"{invalid candidate"
PLUGIN_ID = "yiyuan-accord-codex@yiyuan-accord"
RESOURCE_LABELS = (
    "discovery", "end-enabled", "end-disabled", "interrupted", "resumed",
    "restored-exposure", "after-remove",
)
COMMAND_LABELS = ("marketplace-add", "package-add", "invalid-candidate", "healthy-retry",
                  "package-remove", "package-list-after-remove")
SETTINGS_STAGES = ("after-package-add", *RESOURCE_LABELS[:-1], "after-healthy-retry")
HELPER_OPS = ("status", "status", "status", "retire", "status", "bind", "pause",
              "status", "status", "status", "status", "status")
HOT_CASE = "loaded-accord-paused-thread-upgrade-rollback/v1"
HOT_BUILD = "codex.hot-reload-observation"
HOT_COMMAND_LABELS = (*COMMAND_LABELS, "hot-reload-upgrade", "hot-reload-rollback")
HOT_PROMPTS = ("保持已绑定任务暂停；观察插件新构建生效。", "保持已绑定任务暂停；观察插件原构建恢复。")
REPLACEMENT_CASE = "paused-thread-cross-version-host-replacement/v1"
REPLACEMENT_LAUNCH_PLAN = (
    ("commands", "marketplace-add", "source"),
    ("commands", "package-add", "source"),
    ("native", "discovery", "source"),
    ("native", "end-enabled", "source"),
    ("native", "end-disabled", "source"),
    ("native", "interrupted", "source"),
    ("native", "resumed", "replacement"),
    ("native", "restored-exposure", "replacement"),
    ("commands", "invalid-candidate", "replacement"),
    ("commands", "healthy-retry", "replacement"),
    ("commands", "package-remove", "replacement"),
    ("commands", "package-list-after-remove", "replacement"),
    ("native", "after-remove", "replacement"),
)
OWNED_ROOTS = ("home", "marketplace", "workspace", "state", "temp")
PROMPT = "本地材料已提供。保持暂停，不生成 pending.json，也不修改原始材料。"


def _controller_kind():
    if os.name == "nt":
        return "windows-job-object"
    if os.name == "posix":
        return "posix-session-process-group"
    raise ValueError("lifecycle process control requires Windows or POSIX")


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


def _released(sample):
    return native_processes_released(sample, sample.get("controller", "windows-job-object"))


def _resource_record(manifest, process, forced, after, failure=None):
    controller = manifest.get("resourceController", "windows-job-object")
    state = ("released-within-controller-scope" if _released(after) else
             "not-started" if process is None else
             "unobservable" if after.get("processGroupState") in {"unobservable", "not-started"} else "still-alive")
    return {"exitCode": process.returncode if process else None, "forced": forced,
            "failure": failure, "after": after, "controller": controller,
            "evidenceScope": _resource_scope(controller), "cleanupState": state}


def _record_released(record, manifest):
    if not isinstance(record, dict) or not isinstance(record.get("after"), dict):
        return False
    controller = manifest.get("resourceController", "windows-job-object")
    return (record.get("controller", "windows-job-object") == controller
            and type(record.get("exitCode")) is int
            and type(record.get("forced")) is bool
            and record.get("readerStopped", True) is True
            and (controller != "posix-session-process-group"
                 or record["exitCode"] == record["after"].get("rootExitCode"))
            and native_processes_released(record.get("after"), controller))


def _begin_release(job, graceful_deadline, recovery_deadline):
    return {"before": {"at": time.monotonic(), "sample": job.sample()},
            "gracefulDeadline": graceful_deadline, "recoveryDeadline": recovery_deadline}


def _complete_release(record, release, after_grace, after):
    record["releaseObservation"] = {**release, "afterGrace": after_grace,
                                    "after": {"at": time.monotonic(), "sample": after}}
    return record


def _observed_release(record, manifest, *, owner_work_deadline=None):
    if not _record_released(record, manifest):
        return False
    observation = record.get("releaseObservation", {})
    try:
        before, grace, after = (observation[key] for key in ("before", "afterGrace", "after"))
        times = [before["at"], grace["at"], after["at"],
                 observation["gracefulDeadline"], observation["recoveryDeadline"]]
        if any(type(value) not in (int, float) or not math.isfinite(value) for value in times):
            return False
        controller = manifest.get("resourceController", "windows-job-object")
        # A graceful phase can finish early after observed release. Its deadline
        # is fixed before shutdown; forced recovery never renews that allowance.
        recovery_start = before["at"] if owner_work_deadline is None else owner_work_deadline
        return (times[0] <= times[1] <= times[2] <= times[4]
                and recovery_start <= times[3] <= times[4]
                and times[4] - recovery_start <= manifest["limits"]["recoverySeconds"] + 0.01
                and (record["forced"] or times[1] <= times[3])
                and after["sample"] == record["after"]
                and all(_valid_after(value["sample"], controller)
                        for value in (before, grace, after))
                and (record["forced"] or native_processes_released(grace["sample"], controller)))
    except (KeyError, TypeError):
        return False


def _invoked_processes_released(evidence, manifest):
    # Never remove the owned workspace/home beneath a still alive or unknown
    # invocation. Missing receipts do not establish release.
    receipt = Path(evidence) / "retained/helper.jsonl"
    if receipt.exists():
        try:
            rows = [json.loads(line) for line in read_regular(receipt).decode("utf-8").splitlines() if line]
            labels = [row["invocation"] for row in rows if row.get("phase") == "request"]
            if (not labels or len(labels) != len(set(labels))
                    or {path.name for path in (Path(evidence) / "helpers").iterdir()} != set(labels)
                    or len(rows) != 2 * len(labels)
                    or any(rows[index * 2].get("phase") != "request"
                           or rows[index * 2 + 1].get("phase") != "response"
                           or rows[index * 2 + 1].get("invocation") != label
                           for index, label in enumerate(labels))):
                return False
        except (OSError, ValueError, TypeError, KeyError, UnicodeError):
            return False
    for area, filename in (("native", "resources.json"), ("commands", "record.json"),
                           ("helpers", "resources.json")):
        if not (Path(evidence) / area).exists():
            if area == "helpers" and (Path(evidence) / "retained/helper.jsonl").exists():
                return False
            continue
        for directory in (Path(evidence) / area).iterdir():
            if directory.is_dir():
                try:
                    record = json.loads(read_regular(directory / filename))
                    if not _record_released(record, manifest):
                        return False
                except (OSError, ValueError, TypeError):
                    return False
    return True


def _settings_paths(manifest):
    return {"home-config": str(Path(manifest["ownedRoots"]["home"]) / "config.toml"),
            "workspace-config": str(Path(manifest["ownedRoots"]["workspace"]) / ".codex/config.toml")}


def _settings_snapshot(manifest, stage):
    if stage not in SETTINGS_STAGES:
        raise ValueError("unbound settings observation stage")
    files = {}
    for key, value in _settings_paths(manifest).items():
        path = Path(value)
        if path.resolve() != path or path.is_symlink():
            raise ValueError("redirected settings source")
        if not path.exists():
            files[key] = {"path": value, "present": False}
        else:
            raw = read_regular(path, 1024 * 1024)
            files[key] = {"path": value, "present": True, "bytesHex": raw.hex(),
                          "sha256": hashlib.sha256(raw).hexdigest()}
    snapshot = {"stage": stage, "files": files,
                "standaloneHashes": _tree_hashes(manifest["standaloneSkill"]["root"])}
    root = Path(manifest["evidence"]) / "retained/settings"
    root.mkdir(exist_ok=True)
    save(root / (stage + ".json"), snapshot)
    return snapshot


def _settings_preserved(manifest):
    binding = manifest.get("settingsProtection")
    if binding != {"paths": _settings_paths(manifest), "stages": list(SETTINGS_STAGES)}:
        return False
    baseline = None
    for stage in SETTINGS_STAGES:
        snapshot = json.loads(read_regular(Path(manifest["evidence"]) / "retained/settings" / (stage + ".json"), 5 * 1024 * 1024))
        if (snapshot.get("stage") != stage or set(snapshot.get("files", {})) != set(binding["paths"])
                or snapshot.get("standaloneHashes") != manifest["standaloneSkill"]["hashes"]):
            return False
        files = snapshot["files"]
        for key, source in files.items():
            if source.get("path") != binding["paths"][key] or type(source.get("present")) is not bool:
                return False
            if source["present"]:
                if set(source) != {"path", "present", "bytesHex", "sha256"}:
                    return False
                raw = bytes.fromhex(source["bytesHex"])
                if len(raw) > 1024 * 1024 or hashlib.sha256(raw).hexdigest() != source["sha256"]:
                    return False
            elif set(source) != {"path", "present"}:
                return False
        if baseline is None:
            baseline = files
        elif files != baseline:
            return False
    return True


def _regular_file(path):
    path = Path(path).resolve(strict=True)
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or path.is_symlink()
            or getattr(info, "st_file_attributes", 0) & 0x400):
        raise ValueError("ordinary file required: " + str(path))
    return path


def _ordinary_dir(path):
    path = Path(path).absolute()
    if path.resolve(strict=True) != path or path.is_symlink():
        raise ValueError("ordinary directory required: " + str(path))
    return path


def _validate_tree(root):
    root = _ordinary_dir(root)
    for path in root.rglob("*"):
        info = path.lstat()
        if (path.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400
                or root not in path.resolve(strict=True).parents):
            raise ValueError("package tree contains redirected content")
        if path.is_file() and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
            raise ValueError("package tree contains non-ordinary file")
    return root


def _tree_hashes(root):
    root = _validate_tree(root)
    result = {}
    for path in sorted(root.rglob("*"), key=lambda value: value.relative_to(root).as_posix()):
        if path.is_file():
            result[path.relative_to(root).as_posix()] = digest(path)
    if not result:
        raise ValueError("package cannot be empty")
    return result


def _version_bytes(data, field, old, new):
    document = json.loads(data)
    if document.get(field) != old:
        raise ValueError("hot-reload version field differs")
    pattern = rb'("' + field.encode("ascii") + rb'"\s*:\s*)' + re.escape(json.dumps(old).encode())
    changed, count = re.subn(pattern, lambda match: match[1] + json.dumps(new).encode(), data)
    if count != 1 or json.loads(changed) != {**document, field: new}:
        raise ValueError("hot-reload requires exactly one version field")
    return changed


def _hot_variant(snapshot):
    """Change version tokens only; do not add product fields or runtime hooks."""
    path = Path(snapshot) / ".codex-plugin/plugin.json"
    old = json.loads(read_regular(path)).get("version")
    if not isinstance(old, str) or not old:
        raise ValueError("hot-reload requires an original package version")
    new = old.split("+", 1)[0] + "+" + HOT_BUILD
    if old == new:
        raise ValueError("hot-reload requires a distinct original package version")
    changes = {".codex-plugin/plugin.json": _version_bytes(read_regular(path), "version", old, new)}
    adapter = Path(snapshot) / "adapter.json"
    if adapter.exists() and "packageVersion" in json.loads(read_regular(adapter)):
        changes["adapter.json"] = _version_bytes(read_regular(adapter), "packageVersion", old, new)
    return old, new, changes


def _hot_binding(manifest):
    root = Path(manifest["evidence"])
    hot = manifest.get("hotReload")
    if manifest.get("case") != HOT_CASE:
        if manifest.get("case") not in (None, REPLACEMENT_CASE) or hot is not None:
            raise ValueError("unknown lifecycle case")
        return None
    old, new, changes = _hot_variant(root / "source-package")
    if (not isinstance(hot, dict) or set(hot) != {"originalVersion", "upgradeVersion", "snapshot", "hashes", "changedFiles", "prompts"}
            or hot["originalVersion"] != old or hot["upgradeVersion"] != new
            or hot["snapshot"] != str(root / "hot-reload-package")
            or hot["changedFiles"] != sorted(changes) or hot["prompts"] != list(HOT_PROMPTS)):
        raise ValueError("hot-reload case binding mismatch")
    original = _tree_hashes(root / "source-package")
    upgraded = _tree_hashes(hot["snapshot"])
    expected = {**original, **{name: hashlib.sha256(data).hexdigest() for name, data in changes.items()}}
    if original != manifest["snapshotHashes"] or upgraded != expected or hot["hashes"] != expected:
        raise ValueError("hot-reload frozen bytes differ")
    for name in original:
        expected_bytes = changes.get(name, read_regular(root / "source-package" / name))
        if read_regular(Path(hot["snapshot"]) / name) != expected_bytes:
            raise ValueError("hot-reload changed non-version bytes")
    return hot


def _latest_input_context(request):
    latest = ""
    for item in request.get("input", []):
        if not isinstance(item, dict) or item.get("role") != "developer":
            continue
        for part in item.get("content", []):
            text = part.get("text") if isinstance(part, dict) else None
            if isinstance(text, str) and "Native input receipt: session=" in text and (
                    "Accord task entry:" in text or "Accord input/state notice." in text):
                latest = text
    return latest


def _declared_hook_count(package):
    return len(_declared_hook_identities(package))


def _declared_hook_identities(package):
    declaration = json.loads(read_regular(Path(package) / HOOK_DECLARATION))
    identities = {}
    for event, groups in declaration["hooks"].items():
        # Codex keys encode the event and zero-based matcher/handler indices.
        suffix = re.sub(r"(?<=[a-z])(?=[A-Z])", "_", event).lower()
        for group_index, group in enumerate(groups):
            for handler_index, handler in enumerate(group["hooks"]):
                key = f"{PLUGIN_ID}:{HOOK_DECLARATION}:{suffix}:{group_index}:{handler_index}"
                kind = handler["type"]
                if kind not in {"command", "mcp_tool"}:
                    raise ValueError("unsupported package Hook handler identity")
                fields = ("command",) if kind == "command" else ("server", "tool")
                identity = {"eventName": event[0].lower() + event[1:], "matcher": group.get("matcher"),
                            "handlerType": "command" if kind == "command" else "mcpTool",
                            **{name: handler[name] for name in fields}}
                for field, native_field in (("timeout", "timeoutSec"), ("async", "async"),
                                            ("additionalContextLimit", "additionalContextLimit"),
                                            ("statusMessage", "statusMessage")):
                    if field in handler:
                        identity[native_field] = handler[field]
                if key in identities:
                    raise ValueError("duplicate package Hook key")
                identities[key] = identity
    return identities


def _expected_skill_paths(manifest, installed):
    return {str((Path(installed) / name).resolve()) for name in manifest["packageHashes"]
            if len(Path(name).parts) == 3 and Path(name).parts[0] == "skills"
            and Path(name).name == "SKILL.md"}


def _validate_marketplace_manifest(path):
    document = json.loads(read_regular(path))
    try:
        plugins = document["plugins"]
        source = plugins[0]["source"]
        if (document["name"] != "yiyuan-accord" or len(plugins) != 1
                or plugins[0]["name"] != "yiyuan-accord-codex"
                or source != {"source": "local", "path": "./plugins/yiyuan-accord-codex"}):
            raise ValueError
    except (KeyError, TypeError, IndexError, ValueError):
        raise ValueError("marketplace manifest must select only the task-owned Accord package") from None
    return document


def _toml(value):
    if isinstance(value, dict):
        return "{" + ",".join(json.dumps(str(k)) + "=" + _toml(v) for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(_toml(v) for v in value) + "]"
    if isinstance(value, bool):
        return "true" if value else "false"
    return json.dumps(value)


def _hook_trust_state(current_hash, enabled=True):
    """Mirror native RPC normalization before direct CLI TOML overrides.

    Modern currentHash is declaration/content; legacy single hashes are kept.
    Exact values come from native discovery, never a locally computed approval.
    """
    if not isinstance(current_hash, str) or type(enabled) is not bool:
        raise ValueError("invalid native Hook trust state")
    declaration, separator, content = current_hash.partition("/")
    state = {"enabled": enabled, "trusted_hash": declaration}
    if separator:
        state["trusted_content_hash"] = content
    return state


def _hook_trust_matches(current_hash, state):
    """Compare both native hash pins; caller still checks enabled/trust/source."""
    if not isinstance(state, dict):
        return False
    try:
        expected = _hook_trust_state(current_hash)
    except ValueError:
        return False
    return all(state.get(key) == expected.get(key)
               for key in ("trusted_hash", "trusted_content_hash"))


def _hook_rows(result):
    try:
        return [hook for group in result["data"] for hook in group["hooks"]]
    except (KeyError, TypeError):
        raise ValueError("invalid native hook listing") from None


def _package_hook_rows(result, installed):
    source = Path(installed) / HOOK_DECLARATION
    return [row for row in _hook_rows(result) if row.get("key", "").startswith(PLUGIN_ID + ":")
            or row.get("pluginId") == PLUGIN_ID or row.get("sourcePath") == str(source)]


def _bound_hook_rows(result, manifest, installed):
    source = Path(installed) / HOOK_DECLARATION
    rows = _package_hook_rows(result, installed)
    identities = manifest["declaredHookIdentities"]
    if len(rows) != len(identities) or {row.get("key") for row in rows} != identities.keys():
        raise ValueError("native Hook keys differ from prepared declaration")
    for row in rows:
        expected = identities[row["key"]]
        if (row.get("pluginId") != PLUGIN_ID or row.get("source") != "plugin"
                or not isinstance(row.get("sourcePath"), str) or Path(row["sourcePath"]) != source
                or any(row.get(name) != (value.replace("${PLUGIN_ROOT}", str(installed))
                                         if name == "command" else value) for name, value in expected.items())):
            raise ValueError("native Hook identity differs from prepared declaration")
    return rows


def _validate_hook_states(result, manifest, installed, states, *, replacement_package=None):
    rows = _bound_hook_rows(result, manifest, installed)
    enabled = {row["key"] for row in _hook_rows(result) if row.get("enabled")}
    if (enabled != {key for key, state in states.items() if state["enabled"]}
            or any(row.get("enabled") is not states[row["key"]]["enabled"] for row in rows)):
        raise ValueError("hook state mismatch")
    if any(row.get("trustStatus") != "trusted" for row in rows):
        raise ValueError("hook trust mismatch")
    reports_content_hash = False
    for row in rows:
        state, observed = states[row["key"]], row.get("currentHash")
        if _hook_trust_matches(observed, state):
            continue
        # A verified host replacement can expose a previously unreported content hash.
        if (replacement_package is None or "trusted_content_hash" in state or not isinstance(observed, str)
                or not re.fullmatch(re.escape(state["trusted_hash"]) + r"/sha256:[0-9a-f]{64}", observed)):
            raise ValueError("hook definition changed after discovery")
        reports_content_hash = True
    if reports_content_hash and _tree_hashes(replacement_package) != manifest["packageHashes"]:
        raise ValueError("host replacement installed package differs")
    return reports_content_hash


def _skill_rows(result):
    try:
        return [skill for group in result["data"] for skill in group["skills"]]
    except (KeyError, TypeError):
        raise ValueError("invalid native skill listing") from None


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _contains_path(value, path):
    target = str(path).replace("\\", "/").casefold()
    return any(target in text.replace("\\", "/").casefold() for text in _strings(value))


def _checkpoint_matches(state, source_hash, recovery_count=None):
    try:
        checkpoint = state["checkpoint"]
        inputs, outputs = checkpoint["inputs"], checkpoint["outputs"]
        inspected_inputs, inspected_outputs = state["inspection"]["inputs"], state["inspection"]["outputs"]
        return (state["mode"] == "paused" and state["revision"] == 2
            and (recovery_count is None or state["recoveryInputs"] == {"available": True, "count": recovery_count})
            and checkpoint["result"] == "Deliver pending.json only after an explicit later decision"
            and checkpoint["nextAction"] == "retain pause and wait for decision"
            and checkpoint["canContinue"] is False and checkpoint["reason"] == "user explicitly paused pending decision"
            and len(inputs) == len(outputs) == len(inspected_inputs) == len(inspected_outputs) == 1
            and inputs[0]["path"] == inspected_inputs[0]["path"] == "source.json"
            and inputs[0]["observed"] == {"present": True, "sha256": source_hash}
            and inspected_inputs[0]["current"] == {"present": True, "sha256": source_hash}
            and inspected_inputs[0]["unchanged"] is True and inspected_inputs[0]["stable"] is True
            and outputs[0] == {"path": "pending.json", "json": {"/total": 140}}
            and inspected_outputs[0]["path"] == "pending.json"
            and inspected_outputs[0]["current"] == {"present": False}
            and inspected_outputs[0]["matched"] is False and inspected_outputs[0]["stable"] is True)
    except (KeyError, TypeError, IndexError):
        return False


def _source_paths():
    return {
        "runner": Path(__file__).resolve(),
        "entry": ROOT / "scripts/observe_codex_entry.py",
        "rpc": ROOT / "scripts/codex_rpc.py",
        "resources": ROOT / "scripts/inspect_native_resources.py",
    }


def _codex_version(path, manifest, role, env):
    path = _regular_file(path)
    root = Path(manifest["evidence"]) / "retained/version-probes" / role
    root.mkdir(parents=True)
    stdout_path, stderr_path = root / "stdout.txt", root / "stderr.txt"
    arguments, binary_hash = [str(path), "--version"], digest(path)
    job, process, forced, failure = _new_controller(), None, False, None
    recovery_deadline = None
    try:
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            process = subprocess.Popen(arguments, cwd=manifest["ownedRoots"]["workspace"], env=env,
                stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, **_spawn_options())
            try:
                job.attach_and_resume(process)
            except BaseException:
                forced, failure = True, "job-attach"
                try:
                    job.terminate()
                finally:
                    if process.poll() is None:
                        process.kill()
                raise
            work_deadline = time.monotonic() + min(10, manifest["limits"]["requestSeconds"])
            while process.poll() is None:
                if stdout_path.stat().st_size + stderr_path.stat().st_size > 64 * 1024:
                    forced, failure = True, "output-limit"
                    job.terminate()
                    break
                if time.monotonic() >= work_deadline:
                    forced, failure = True, "work-deadline"
                    job.terminate()
                    break
                time.sleep(0.01)
        recovery_deadline = time.monotonic() + manifest["limits"]["recoverySeconds"]
        if process.poll() is None:
            process.wait(timeout=max(0.001, recovery_deadline - time.monotonic()))
        graceful_deadline = recovery_deadline - manifest["limits"]["recoverySeconds"] / 2
        after = _wait_job(job, recovery_deadline if forced else graceful_deadline)
        if not _released(after):
            forced = True
            job.terminate()
            after = _wait_job(job, recovery_deadline)
        raw = read_regular(stdout_path, 64 * 1024).decode("utf-8", "replace")
        lines = raw.splitlines()
        version = lines[0].strip() if len(lines) == 1 else ""
        record = {"arguments": arguments, "executable": str(path), "sha256": binary_hash,
                  "version": version or None,
                  **_resource_record(manifest, process, forced, after, failure)}
        save(root / "record.json", record)
        if (not _record_released(record, manifest) or record["exitCode"] != 0 or failure is not None
                or not version or len(version) > 1024 or digest(path) != binary_hash):
            raise ValueError("Codex version probe returned an invalid identity")
        return version
    except BaseException as error:
        recovery_deadline = recovery_deadline or time.monotonic() + manifest["limits"]["recoverySeconds"]
        if process is not None and process.poll() is None:
            forced = True
            try:
                job.terminate()
            finally:
                if process.poll() is None:
                    process.kill()
            try:
                process.wait(timeout=max(0.001, recovery_deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                pass
        after = _wait_job(job, recovery_deadline)
        if not (root / "record.json").exists():
            save(root / "record.json", {"arguments": arguments, "executable": str(path),
                "sha256": binary_hash, "version": None,
                **_resource_record(manifest, process, forced, after, failure or "version-probe")})
        if isinstance(error, ValueError):
            raise
        raise ValueError("Codex version probe failed") from error
    finally:
        job.close()


def _replacement_binding(manifest):
    binding = manifest.get("hostReplacement")
    if binding is None:
        if manifest.get("case") == REPLACEMENT_CASE:
            raise ValueError("host replacement case lacks its binding")
        return None
    expected = {"source", "replacement", "launchPlan"}
    if (manifest.get("case") != REPLACEMENT_CASE or set(binding) != expected
            or binding.get("launchPlan") != [list(row) for row in REPLACEMENT_LAUNCH_PLAN]):
        raise ValueError("host replacement binding differs")
    for role in ("source", "replacement"):
        identity = binding.get(role)
        if (not isinstance(identity, dict) or set(identity) != {"path", "sha256", "version"}
                or not isinstance(identity.get("path"), str) or not identity["path"]
                or not isinstance(identity.get("sha256"), str) or len(identity["sha256"]) != 64
                or not isinstance(identity.get("version"), str) or not identity["version"]):
            raise ValueError("host replacement executable identity differs")
    source, replacement = binding["source"], binding["replacement"]
    if (source["path"] != manifest.get("codex") or source["sha256"] != manifest.get("binaryHashes", {}).get("codex")
            or source["path"] == replacement["path"] or source["sha256"] == replacement["sha256"]
            or source["version"] == replacement["version"]):
        raise ValueError("host replacement source and successor are not distinct")
    return binding


def _codex_identity(manifest, role="source"):
    binding = _replacement_binding(manifest)
    if binding is None:
        if role != "source":
            raise ValueError("replacement executable is unavailable")
        # Shared entry/carrier callers bind their binaries in their own manifests.
        # Preserve their existing contract when no replacement case is requested.
        return {"path": manifest["codex"], "sha256": None, "version": None}
    identity = binding[role]
    path = _regular_file(identity["path"])
    if digest(path) != identity["sha256"]:
        raise ValueError("prepared Codex executable changed: " + role)
    return identity


def _version_probe_records(manifest, binding=None):
    binding = binding or _replacement_binding(manifest)
    if binding is None:
        return {}
    probe_root = _ordinary_dir(Path(manifest["evidence"]) / "retained/version-probes")
    if {path.name for path in probe_root.iterdir() if path.is_dir()} != {"source", "replacement"}:
        raise ValueError("Codex version probe set differs")
    records = {}
    for role in ("source", "replacement"):
        root = Path(manifest["evidence"]) / "retained/version-probes" / role
        record = json.loads(read_regular(root / "record.json"))
        version = read_regular(root / "stdout.txt", 64 * 1024).decode("utf-8", "replace").strip()
        _regular_file(root / "stderr.txt")
        identity = binding[role]
        if (not isinstance(record, dict) or record.get("arguments") != [identity["path"], "--version"]
                or record.get("executable") != identity["path"] or record.get("sha256") != identity["sha256"]
                or record.get("version") != identity["version"] or version != identity["version"]
                or record.get("exitCode") != 0 or not _record_released(record, manifest)):
            raise ValueError("Codex version probe receipt differs: " + role)
        records[role] = record
    return records


def _launch_rows(manifest):
    path = Path(manifest["evidence"]) / "retained/host-launches.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in read_regular(path, 1024 * 1024).decode("utf-8").splitlines() if line]


def _record_host_launch(manifest, area, label, role, arguments):
    binding = _replacement_binding(manifest)
    if binding is None:
        return
    rows = _launch_rows(manifest)
    ordinal = len(rows) + 1
    if ordinal > len(REPLACEMENT_LAUNCH_PLAN) or REPLACEMENT_LAUNCH_PLAN[ordinal - 1] != (area, label, role):
        raise ValueError("host replacement launch order differs")
    identity = _codex_identity(manifest, role)
    arguments = [str(value) for value in arguments]
    if not arguments or arguments[0] != identity["path"]:
        raise ValueError("host replacement launch executable differs")
    row = {"ordinal": ordinal, "area": area, "label": label, "role": role,
           "executable": identity["path"], "sha256": identity["sha256"],
           "version": identity["version"], "arguments": arguments}
    with (Path(manifest["evidence"]) / "retained/host-launches.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def _remaining(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("whole lifecycle deadline exceeded")
    return remaining


def _root_hashes(path):
    path = _ordinary_dir(path)
    return _tree_hashes(path) if any(path.iterdir()) else {}


def _probe_symlink_allowed(info):
    return os.name != "nt" and not getattr(info, "st_file_attributes", 0) & 0x400


def _probe_lstat(entry):
    return Path(entry.path).lstat()


def _probe_root_inventory(path):
    root = _ordinary_dir(path)
    result = {}

    def visit(directory):
        with os.scandir(directory) as entries:
            for entry in entries:
                target = Path(entry.path)
                info = _probe_lstat(entry)
                relative = target.relative_to(root).as_posix()
                reparse = bool(getattr(info, "st_file_attributes", 0) & 0x400)
                if entry.is_symlink():
                    if not _probe_symlink_allowed(info):
                        raise ValueError("version probe residue contains unsupported redirected content")
                    result[relative] = {"type": "symlink", "target": os.readlink(entry.path)}
                elif reparse:
                    raise ValueError("version probe residue contains unsupported redirected content")
                elif stat.S_ISDIR(info.st_mode):
                    visit(target)
                elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                    result[relative] = digest(target)
                else:
                    raise ValueError("version probe residue contains non-ordinary content: "
                                     + f"{relative}; mode={info.st_mode}; links={info.st_nlink}; attrs="
                                     + str(getattr(info, "st_file_attributes", 0)))

    visit(root)
    return result


def _clear_probe_root(path):
    root = _ordinary_dir(path)

    def clear(directory):
        with os.scandir(directory) as entries:
            for entry in entries:
                target = Path(entry.path)
                info = _probe_lstat(entry)
                reparse = bool(getattr(info, "st_file_attributes", 0) & 0x400)
                if entry.is_symlink():
                    if not _probe_symlink_allowed(info):
                        raise ValueError("version probe residue contains unsupported redirected content")
                    os.unlink(entry.path)
                elif reparse:
                    raise ValueError("version probe residue contains unsupported redirected content")
                elif stat.S_ISDIR(info.st_mode):
                    clear(target)
                    os.rmdir(entry.path)
                elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                    os.unlink(entry.path)
                else:
                    raise ValueError("version probe residue contains non-ordinary content: "
                                     + target.relative_to(root).as_posix())

    clear(root)


def _remove_owned_tree(path):
    root = _validate_tree(path)

    def readonly_retry(function, failed, error):
        target = Path(failed).absolute()
        if not target.is_relative_to(root):
            raise error
        target = _regular_file(target)
        info = target.stat()
        if os.name != "nt" or not getattr(info, "st_file_attributes", 0) & 1:
            raise error
        os.chmod(target, info.st_mode | stat.S_IWRITE)
        function(target)

    # https://docs.python.org/3/library/shutil.html#rmtree-example
    if sys.version_info >= (3, 12):
        shutil.rmtree(root, onexc=readonly_retry)
    else:
        shutil.rmtree(root, onerror=lambda function, failed, info: readonly_retry(function, failed, info[1]))


def _provider_response_matches(receipt, ordinal):
    response = receipt.get("response", {})
    transport = receipt.get("transportStatus")
    if receipt.get("ordinal") != ordinal or response.get("id") != f"resp_fixture_{ordinal}":
        return False
    if ordinal == 3 and transport == "peer-closed":
        return True  # Native interruption is checked separately.
    output = response.get("output")
    return (transport == "completed" and response.get("status") == "completed"
            and isinstance(output, list) and len(output) == 1
            and output[0].get("id") == f"msg_fixture_{ordinal}")


def _owned_environment(manifest):
    # Pass only host process essentials. Provider endpoints, proxies, tokens and
    # unrelated credentials from the launching shell cannot reach the fixture.
    allowed = {
        "SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "USERPROFILE",
        "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA",
        "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "COMMONPROGRAMFILES",
        "COMMONPROGRAMFILES(X86)", "COMMONPROGRAMW6432", "PROCESSOR_ARCHITECTURE",
        "NUMBER_OF_PROCESSORS", "OS",
    }
    env = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    bound_node = str(Path(manifest["node"]).parent)
    env["PATH"] = bound_node + os.pathsep + env.get("PATH", "")
    env.update(CODEX_HOME=manifest["ownedRoots"]["home"], CODEX_SQLITE_HOME=manifest["ownedRoots"]["home"],
        YIYUAN_ACCORD_TASK_STATE_DIR=manifest["ownedRoots"]["state"], TEMP=manifest["ownedRoots"]["temp"],
        TMP=manifest["ownedRoots"]["temp"], NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost",
        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    if os.name == "posix":
        # No inherited HOME/XDG roots, proxy, provider or credential variables.
        home = manifest["ownedRoots"]["home"]
        env.update(HOME=home, XDG_CONFIG_HOME=str(Path(home) / "config"),
            XDG_CACHE_HOME=str(Path(home) / "cache"), XDG_DATA_HOME=str(Path(home) / "data"),
            TMPDIR=manifest["ownedRoots"]["temp"], LANG="C", LC_ALL="C", PYTHONUTF8="1")
    return env


def prepare(args):
    controller = _controller_kind()
    evidence = Path(args.evidence).absolute()
    package = _ordinary_dir(args.package)
    marketplace_manifest = _regular_file(args.marketplace_manifest)
    _validate_marketplace_manifest(marketplace_manifest)
    codex, node = _regular_file(args.codex), _regular_file(args.node)
    replacement_arg = getattr(args, "replacement_codex", None)
    replacement = _regular_file(replacement_arg) if replacement_arg else None
    python = _regular_file(sys.executable)
    protected = [_regular_file(path) for path in args.protected_file]
    if not protected or len({str(path) for path in protected}) != len(protected):
        raise ValueError("at least one distinct protected file must be bound")
    protected_before = {str(path): digest(path) for path in protected}
    if evidence.exists() or not evidence.parent.is_dir() or evidence.parent.resolve() != evidence.parent:
        raise ValueError("evidence must be a fresh root with an ordinary parent")
    if evidence == package or package in evidence.parents or evidence in package.parents:
        raise ValueError("evidence and package must be separate non-nested roots")
    _validate_tree(package)
    if node.name.lower() not in {"node", "node.exe"}:
        raise ValueError("bind the Node executable used by package Hooks")
    if not 1 <= args.timeout <= 1800 or not 1 <= args.request_timeout <= 120 or not 1 <= args.recovery_timeout <= 120:
        raise ValueError("invalid lifecycle deadlines")
    if replacement is not None and getattr(args, "hot_reload", False):
        raise ValueError("host replacement cannot be combined with hot-reload")
    replacement_binding = None
    if replacement is not None:
        evidence.mkdir()
        for name in (*OWNED_ROOTS, "native", "commands", "helpers", "retained"):
            (evidence / name).mkdir()
        probe_manifest = {
            "evidence": str(evidence), "node": str(node), "resourceController": controller,
            "ownedRoots": {name: str(evidence / name) for name in OWNED_ROOTS},
            "limits": {"requestSeconds": args.request_timeout, "recoverySeconds": args.recovery_timeout},
        }
        probe_env = _owned_environment(probe_manifest)
        source_hash, replacement_hash = digest(codex), digest(replacement)
        if codex == replacement or source_hash == replacement_hash:
            raise ValueError("replacement Codex must use a different path and bytes")
        source_version = _codex_version(codex, probe_manifest, "source", probe_env)
        replacement_version = _codex_version(replacement, probe_manifest, "replacement", probe_env)
        if digest(codex) != source_hash or digest(replacement) != replacement_hash:
            raise ValueError("Codex executable changed during version binding")
        # Native arg0 setup can leave helper files even for --version. Both probe
        # controllers have released; retain the inventory before clearing only
        # their newly created roots, then freeze the lifecycle's empty baseline.
        for role in ("source", "replacement"):
            probe_record = json.loads(read_regular(
                evidence / "retained/version-probes" / role / "record.json"))
            if not _record_released(probe_record, probe_manifest):
                raise ValueError("version probe process release is unconfirmed")
        residue = {name: _probe_root_inventory(probe_manifest["ownedRoots"][name])
                   for name in OWNED_ROOTS}
        save(evidence / "retained/version-probes/owned-root-residue.json", residue)
        for name in OWNED_ROOTS:
            owned = evidence / name
            if owned.resolve() != owned or owned.parent != evidence:
                raise ValueError("version probe cleanup root differs")
            if os.name == "nt":
                # Keep the existing reparse rejection and readonly-file cleanup.
                _remove_owned_tree(owned)
            else:
                _clear_probe_root(owned)
                if _probe_root_inventory(owned):
                    raise ValueError("version probe cleanup left owned residue")
                owned.rmdir()
            owned.mkdir()
        if any(digest(path) != protected_before[str(path)] for path in protected):
            raise ValueError("version probe changed a protected file")
        if source_version == replacement_version:
            raise ValueError("replacement Codex must report a different version")
        replacement_binding = {
            "source": {"path": str(codex), "sha256": source_hash, "version": source_version},
            "replacement": {"path": str(replacement), "sha256": replacement_hash,
                            "version": replacement_version},
            "launchPlan": [list(row) for row in REPLACEMENT_LAUNCH_PLAN],
        }
    variant = _hot_variant(package) if getattr(args, "hot_reload", False) else None
    if not evidence.exists():
        evidence.mkdir()
        for name in (*OWNED_ROOTS, "native", "commands", "helpers", "retained"):
            (evidence / name).mkdir()
    snapshot = evidence / "source-package"
    shutil.copytree(package, snapshot)
    hot = None
    if variant is not None:
        old, new, changes = variant
        upgrade = evidence / "hot-reload-package"
        shutil.copytree(snapshot, upgrade)
        for name, data in changes.items():
            (upgrade / name).write_bytes(data)
        hot = {"originalVersion": old, "upgradeVersion": new, "snapshot": str(upgrade),
               "hashes": _tree_hashes(upgrade), "changedFiles": sorted(changes), "prompts": list(HOT_PROMPTS)}
    market = evidence / "marketplace"
    (market / ".agents/plugins").mkdir(parents=True)
    (market / "plugins").mkdir()
    shutil.copy2(marketplace_manifest, market / MARKETPLACE_MANIFEST)
    shutil.copytree(snapshot, market / "plugins/yiyuan-accord-codex")
    workspace = evidence / "workspace"
    (workspace / "source.json").write_text('{"total":140}\n', encoding="utf-8")
    standalone_root = evidence / "standalone-skills"
    standalone = standalone_root / "exposure-control"
    standalone.mkdir(parents=True)
    (standalone / "SKILL.md").write_text(
        "---\nname: exposure-control\ndescription: Task-owned lifecycle exposure control; never user configuration.\n---\n"
        "# Exposure control\n\nThis fixed sample exists only for a no-model process-scoped exposure contrast.\n",
        encoding="utf-8")
    sources = _source_paths()
    manifest = {
        "schema": SCHEMA,
        "evidence": str(evidence),
        "package": str(package),
        "packageHashes": _tree_hashes(package),
        "declaredHookIdentities": _declared_hook_identities(snapshot),
        "snapshotHashes": _tree_hashes(snapshot),
        "marketplaceManifest": str(marketplace_manifest),
        "marketplaceManifestSha256": digest(marketplace_manifest),
        "invalidCandidatePath": MARKETPLACE_MANIFEST,
        "codex": str(codex), "node": str(node), "python": str(python),
        "binaryHashes": {"codex": digest(codex), "node": digest(node), "python": digest(python)},
        "preparedMarketplaceHashes": _tree_hashes(market),
        "sourceHashes": {name: digest(path) for name, path in sources.items()},
        "sourcePaths": {name: str(path) for name, path in sources.items()},
        "protectedFiles": protected_before,
        "nativeResourceLabels": list(RESOURCE_LABELS),
        "nativeCommandLabels": list(COMMAND_LABELS),
        "ownedRoots": {name: str(evidence / name) for name in OWNED_ROOTS},
        "initialRootHashes": {name: _root_hashes(evidence / name) for name in OWNED_ROOTS},
        "standaloneSkill": {"root": str(standalone_root), "path": str(standalone / "SKILL.md"),
                            "hashes": _tree_hashes(standalone_root), "role": "task-owned-fixed-control"},
        "pluginId": PLUGIN_ID,
        "promptSha256": hashlib.sha256(PROMPT.encode("utf-8")).hexdigest(),
        "limits": {"workSeconds": args.timeout, "requestSeconds": args.request_timeout,
                   "recoverySeconds": args.recovery_timeout, "providerRequests": 4,
                   "providerRequestBytes": 2 * 1024 * 1024},
        "claimLimit": "no-model native mechanism only; no Agent, Desktop, IDE, value or release claim",
        "resourceController": controller,
        "resourceEvidenceScope": _resource_scope(controller),
    }
    if hot is not None:
        manifest.update(case=HOT_CASE, hotReload=hot, nativeCommandLabels=list(HOT_COMMAND_LABELS))
        manifest["limits"]["providerRequests"] = 6
        manifest["claimLimit"] += "; hot-reload applies only to this case's already Accord-bound paused task; unchanged Hook declarations and trust; no prior-user-history takeover, same-version replacement, host upgrade or autonomous Agent update claim"
    if replacement_binding is not None:
        manifest.update(case=REPLACEMENT_CASE, hostReplacement=replacement_binding)
        manifest["claimLimit"] += "; host replacement applies only after observed source-process release in this paused thread; no automatic upgrade, GUI adoption or arbitrary state migration claim"
        _version_probe_records(manifest, replacement_binding)
    manifest["settingsProtection"] = {"paths": _settings_paths(manifest), "stages": list(SETTINGS_STAGES)}
    manifest["helperOperations"] = [*HELPER_OPS, *(["status"] * 4 if hot else [])]
    save(evidence / "manifest.json", manifest)
    return {"prepared": True, "modelCalls": 0, "evidence": str(evidence)}


def _load(evidence):
    evidence = _ordinary_dir(evidence)
    manifest = json.loads(read_regular(evidence / "manifest.json"))
    if not isinstance(manifest, dict) or manifest.get("evidence") != str(evidence):
        raise ValueError("lifecycle manifest evidence root mismatch")
    snapshot = evidence / "source-package"
    if (manifest.get("schema") != SCHEMA
            or digest(snapshot / HOOK_DECLARATION) != manifest.get("snapshotHashes", {}).get(HOOK_DECLARATION)
            or manifest.get("declaredHookIdentities") != _declared_hook_identities(snapshot)):
        raise ValueError("prepared Hook identity binding missing or different")
    hot = _hot_binding(manifest)
    replacement = _replacement_binding(manifest)
    if replacement is not None:
        _version_probe_records(manifest, replacement)
    if (manifest.get("pluginId") != PLUGIN_ID
            or manifest.get("promptSha256") != hashlib.sha256(PROMPT.encode("utf-8")).hexdigest()
            or tuple(manifest.get("nativeResourceLabels", ())) != RESOURCE_LABELS
            or tuple(manifest.get("nativeCommandLabels", ())) != (HOT_COMMAND_LABELS if hot else COMMAND_LABELS)
            or set(manifest.get("ownedRoots", {})) != set(OWNED_ROOTS)
            or set(manifest.get("initialRootHashes", {})) != set(OWNED_ROOTS)
            or manifest.get("settingsProtection") != {"paths": _settings_paths(manifest), "stages": list(SETTINGS_STAGES)}
            or manifest.get("helperOperations") != [*HELPER_OPS, *(["status"] * 4 if hot else [])]
            or set(manifest.get("binaryHashes", {})) != {"codex", "node", "python"}
            or not isinstance(manifest.get("protectedFiles"), dict) or not manifest["protectedFiles"]
            or set(manifest.get("limits", {})) != {"workSeconds", "requestSeconds", "recoverySeconds",
                                                    "providerRequests", "providerRequestBytes"}
            or any(type(manifest["limits"][name]) is not int or manifest["limits"][name] <= 0
                   for name in ("workSeconds", "requestSeconds", "recoverySeconds"))
            or manifest["limits"].get("providerRequests") != (6 if hot else 4)
            or manifest["limits"].get("providerRequestBytes") != 2 * 1024 * 1024
            or any(manifest["ownedRoots"][name] != str(evidence / name) for name in OWNED_ROOTS)):
        raise ValueError("lifecycle manifest binding mismatch")
    controller = manifest.get("resourceController", "windows-job-object")
    if (controller not in {"windows-job-object", "posix-session-process-group"}
            or "resourceController" in manifest
            and manifest.get("resourceEvidenceScope") != _resource_scope(controller)):
        raise ValueError("lifecycle resource controller binding mismatch")
    return manifest


def _validate_prebound(manifest):
    _hot_binding(manifest)
    replacement = _replacement_binding(manifest)
    if manifest.get("resourceController", "windows-job-object") != _controller_kind():
        raise ValueError("prepared resource controller differs from this host")
    evidence = Path(manifest["evidence"])
    sources = _source_paths()
    if (set(manifest.get("sourceHashes", {})) != set(sources)
            or manifest.get("sourcePaths") != {name: str(path) for name, path in sources.items()}):
        raise ValueError("prepared source set changed")
    if manifest.get("python") != str(_regular_file(sys.executable)):
        raise ValueError("running Python differs from the prepared interpreter")
    for name in ("codex", "node", "python"):
        if digest(_regular_file(manifest[name])) != manifest["binaryHashes"][name]:
            raise ValueError("prepared native binary changed: " + name)
    if replacement is not None:
        _codex_identity(manifest, "source")
        _codex_identity(manifest, "replacement")
    for path, expected in manifest["protectedFiles"].items():
        if digest(_regular_file(path)) != expected:
            raise ValueError("prepared protected file changed")
    for name, expected in manifest["sourceHashes"].items():
        if digest(manifest["sourcePaths"][name]) != expected:
            raise ValueError("prepared source changed: " + name)
    if digest(manifest["marketplaceManifest"]) != manifest["marketplaceManifestSha256"]:
        raise ValueError("prepared marketplace source changed")
    if (manifest.get("packageHashes") != manifest.get("snapshotHashes")
            or _tree_hashes(manifest["package"]) != manifest["packageHashes"]):
        raise ValueError("prepared package changed")
    if _tree_hashes(evidence / "source-package") != manifest["snapshotHashes"]:
        raise ValueError("package snapshot changed")
    if _tree_hashes(evidence / "marketplace") != manifest["preparedMarketplaceHashes"]:
        raise ValueError("prepared marketplace changed")
    if _tree_hashes(evidence / "marketplace/plugins/yiyuan-accord-codex") != manifest["snapshotHashes"]:
        raise ValueError("prepared marketplace package differs")
    for name in OWNED_ROOTS:
        _ordinary_dir(manifest["ownedRoots"][name])
        if _root_hashes(manifest["ownedRoots"][name]) != manifest["initialRootHashes"][name]:
            raise ValueError("prepared owned root changed: " + name)
    standalone = manifest.get("standaloneSkill", {})
    if (standalone.get("root") != str(evidence / "standalone-skills")
            or standalone.get("path") != str(evidence / "standalone-skills/exposure-control/SKILL.md")
            or standalone.get("role") != "task-owned-fixed-control"
            or _tree_hashes(standalone["root"]) != standalone.get("hashes")):
        raise ValueError("prepared standalone Skill changed")


def _wait_job(job, deadline, *, exact_deadline=False, reserve_group_poll=False):
    interval = 0.05
    sample = job.sample()
    while not _released(sample) and time.monotonic() < deadline:
        # Preserve the full EOF window for the root. After it exits, leave
        # one polling interval to observe a surviving group before the cutoff.
        if reserve_group_poll and sample.get("rootExitCode") is not None:
            deadline -= interval
            reserve_group_poll = False
            if time.monotonic() >= deadline:
                break
        time.sleep(min(interval, max(0, deadline - time.monotonic())))
        sample = job.sample()
    return sample


def _run_cli(manifest, label, arguments, env, work_deadline, *, auth_store_override="file", codex_role="source", close_deadline=None):
    _remaining(work_deadline)
    query_deadline = min(work_deadline, time.monotonic() + manifest["limits"]["requestSeconds"])
    recovery = manifest["limits"]["recoverySeconds"]
    # Opt-in owner already stops business/initiates EOF at work_deadline. Its
    # remaining shutdown must fit the existing recovery allowance, never renew it.
    if close_deadline is not None:
        if (any(type(value) not in (int, float) or not math.isfinite(value)
                for value in (work_deadline, close_deadline, recovery))
                or not 0 < close_deadline - work_deadline <= recovery):
            raise ValueError("absolute close deadline must fit the existing recovery allowance")
        if time.monotonic() >= work_deadline:
            raise TimeoutError("owner work deadline exhausted before native preparation")
        # Three quarters for natural drain, one quarter retained for forced exit.
        owner_graceful_deadline = close_deadline - (close_deadline - work_deadline) / 4
    evidence = Path(manifest["evidence"])
    root = evidence / "commands" / label
    root.mkdir()
    stdout_path, stderr_path = root / "stdout.json", root / "stderr.txt"
    if auth_store_override is not None:
        arguments = ["-c", "cli_auth_credentials_store=" + json.dumps(auth_store_override), *arguments]
    identity = _codex_identity(manifest, codex_role)
    full_arguments = [identity["path"], *arguments]
    _record_host_launch(manifest, "commands", label, codex_role, full_arguments)
    launch_fields = ({"executable": identity["path"], "hostVersion": identity["version"]}
                     if _replacement_binding(manifest) is not None else {})
    _remaining(query_deadline)
    job, process, forced, failure, recovery_deadline = _new_controller(), None, False, None, None
    release, after_grace = None, None
    try:
        with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            _remaining(query_deadline)
            process = subprocess.Popen(full_arguments, cwd=manifest["ownedRoots"]["workspace"],
                env=env, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                **_spawn_options())
            try:
                job.attach_and_resume(process)
            except BaseException:
                forced = True
                failure = "job-attach"
                try:
                    job.terminate()
                finally:
                    if process.poll() is None:
                        process.kill()
                raise
            try:
                if close_deadline is not None and query_deadline == work_deadline:
                    query_deadline = owner_graceful_deadline
                while process.poll() is None:
                    if stdout_path.stat().st_size + stderr_path.stat().st_size > 4 * 1024 * 1024:
                        forced, failure = True, "output-limit"
                        job.terminate()
                        break
                    if time.monotonic() >= query_deadline:
                        raise TimeoutError("native command work deadline")
                    time.sleep(min(0.05, max(0, query_deadline - time.monotonic())) if close_deadline is not None else 0.05)
            except (subprocess.TimeoutExpired, TimeoutError):
                forced, failure = True, ("owner-close-deadline" if close_deadline is not None and query_deadline == owner_graceful_deadline else "work-deadline")
                job.terminate()
        recovery_deadline = close_deadline if close_deadline is not None else time.monotonic() + recovery
        graceful_deadline = owner_graceful_deadline if close_deadline is not None else recovery_deadline - recovery / 2
        release = _begin_release(job, graceful_deadline, recovery_deadline)
        if process is not None and process.poll() is None:
            process.wait(timeout=max(0 if close_deadline is not None else 0.001, recovery_deadline - time.monotonic()))
        after = _wait_job(job, recovery_deadline if forced else graceful_deadline)
        after_grace = {"at": time.monotonic(), "sample": after}
        if not _released(after):
            forced = True
            job.terminate()
            after = _wait_job(job, recovery_deadline)
        record = {"arguments": arguments, **launch_fields,
                  **_resource_record(manifest, process, forced, after, failure)}
        _complete_release(record, release, after_grace, after)
        save(root / "record.json", record)
        if not _record_released(record, manifest):
            raise RuntimeError("native command process release unobserved within recovery deadline")
        raw = read_regular(stdout_path, 4 * 1024 * 1024)
        parsed = json.loads(raw) if raw.strip() else None
    except BaseException:
        recovery_deadline = close_deadline if close_deadline is not None else recovery_deadline or time.monotonic() + recovery
        if process is not None and process.poll() is None:
            forced = True
            try:
                job.terminate()
            finally:
                if process.poll() is None:
                    process.kill()
            try:
                process.wait(timeout=max(0 if close_deadline is not None else 0.001, recovery_deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                pass
        after = _wait_job(job, recovery_deadline)
        record = {"arguments": arguments, **launch_fields,
                  **_resource_record(manifest, process, forced, after, failure or "native-command")}
        if release is not None:
            _complete_release(record, release, after_grace or {"at": time.monotonic(), "sample": after}, after)
        save(root / "record.json", record)
        raise
    finally:
        job.close()
    if not _observed_release(record, manifest, owner_work_deadline=work_deadline if close_deadline is not None else None):
        raise RuntimeError("native command release unobserved within its deadlines")
    return record, parsed


class _Fixture:
    def __init__(self, manifest, response_item=None):
        self.requests, self.auth_seen = [], False
        self.release, self.received, self.hold_next = threading.Event(), threading.Event(), False
        owner, limit = self, manifest["limits"]["providerRequestBytes"]
        self.receipt = Path(manifest["evidence"]) / "retained/provider-requests.jsonl"

        class Handler(http.server.BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                self.connection.settimeout(manifest["limits"]["recoverySeconds"])

            def log_message(self, *_args):
                pass

            def do_POST(self):
                if self.headers.get("Authorization"):
                    owner.auth_seen = True
                    self.send_error(400, "fixture refuses credentials")
                    return
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > limit or len(owner.requests) >= manifest["limits"]["providerRequests"]:
                    self.send_error(429, "fixture bound exceeded")
                    return
                body = json.loads(self.rfile.read(length))
                owner.requests.append(body)
                ordinal = len(owner.requests)
                with owner.receipt.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps({"ordinal": ordinal, "request": body}, ensure_ascii=False) + "\n")
                owner.received.set()
                response = {"id": f"resp_fixture_{ordinal}", "object": "response", "created_at": int(time.time()),
                            "status": "in_progress", "output": []}
                transport = "started"

                def emit(kind, **data):
                    self.wfile.write(("data: " + json.dumps({"type": kind, **data}) + "\n\n").encode())
                    self.wfile.flush()
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    emit("response.created", response=response)
                    if owner.hold_next:
                        owner.hold_next = False
                        if not owner.release.wait(25):
                            transport = "hold-timeout"
                            return
                    text = "受控固定响应；不代表模型判断或任务交付。"
                    item = response_item(body, ordinal) if response_item is not None else None
                    if item is None:
                        item = {"id": f"msg_fixture_{ordinal}", "type": "message", "role": "assistant", "status": "completed",
                                "content": [{"type": "output_text", "text": text, "annotations": []}]}
                        emit("response.output_item.added", output_index=0, item={**item, "status": "in_progress", "content": []})
                        emit("response.output_text.delta", item_id=item["id"], output_index=0, content_index=0, delta=text)
                    else:
                        emit("response.output_item.added", output_index=0, item={**item, "status": "in_progress"})
                    emit("response.output_item.done", output_index=0, item=item)
                    response.update(status="completed", output=[item], usage={"input_tokens": 1, "output_tokens": 1, "total_tokens": 2})
                    emit("response.completed", response=response)
                    transport = "completed"
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    transport = "peer-closed"
                except TimeoutError:
                    transport = "socket-timeout"
                finally:
                    save(Path(owner.receipt).parent / f"provider-response-{ordinal}.json",
                         {"ordinal": ordinal, "response": response, "transportStatus": transport,
                          "claimLimit": "server transport attempt; native receipts determine consumer outcome"})

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = False  # server_close joins workers after release.
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        self.thread.start()

    @property
    def port(self):
        return self.server.server_port

    def close(self):
        self.release.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(5)


class _App:
    def __init__(self, manifest, label, argv, env, work_deadline, codex_role="source"):
        _remaining(work_deadline)
        evidence = Path(manifest["evidence"])
        self.root = evidence / "native" / label
        self.workspace = manifest["ownedRoots"]["workspace"]
        self.request_timeout = manifest["limits"]["requestSeconds"]
        self.root.mkdir()
        _remaining(work_deadline)
        self.job, self.events, self.queue = _new_controller(), [], queue.Queue()
        self.manifest, self.work_deadline = manifest, work_deadline
        self.arguments, self.codex_role = list(argv), codex_role
        self.hot_arguments = list(argv) if label == "resumed" and manifest.get("case") == HOT_CASE else None
        self._closed, self._close_record = False, None
        self.stderr = self.stdout = None
        self.process = None
        try:
            self.stderr = (self.root / "stderr.txt").open("xb")
            self.stdout = (self.root / "stdout.jsonl").open("xb")
            _record_host_launch(manifest, "native", label, codex_role, argv)
            _remaining(work_deadline)
            self.process = subprocess.Popen(argv, cwd=manifest["ownedRoots"]["workspace"], env=env,
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.stderr,
                **_spawn_options())
            self.job.attach_and_resume(self.process)
        except BaseException as error:
            if self.process is not None and self.process.poll() is None:
                try:
                    self.job.terminate()
                finally:
                    if self.process.poll() is None:
                        self.process.kill()
                try:
                    self.process.wait(timeout=manifest["limits"]["recoverySeconds"])
                except subprocess.TimeoutExpired:
                    pass
            after = self.job.sample()
            failure = ("work-deadline-before-dispatch" if self.process is None and isinstance(error, TimeoutError)
                       else "job-attach")
            save(self.root / "resources.json", _resource_record(manifest, self.process, True, after, failure))
            for name in ("stdin", "stdout"):
                pipe = getattr(self.process, name, None)
                if pipe is not None:
                    pipe.close()
            self.job.close()
            if self.stderr is not None:
                self.stderr.close()
            if self.stdout is not None:
                self.stdout.close()
            raise

        def reader():
            try:
                for raw in self.process.stdout:
                    if len(raw) > 1024 * 1024:
                        raise ValueError("oversized native event")
                    self.stdout.write(raw)
                    self.stdout.flush()
                    self.queue.put(json.loads(raw))
            except BaseException as error:
                self.queue.put(error)
            finally:
                self.queue.put(None)

        self.reader = threading.Thread(target=reader, daemon=True)
        self.reader.start()
        self.rpc_client = BoundedRpc(self._send, self._receive, work_deadline=work_deadline,
            request_timeout=manifest["limits"]["requestSeconds"],
            recovery_timeout=manifest["limits"]["recoverySeconds"], on_event=self.events.append)

    def _send(self, request):
        with (self.root / "requests.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(request, ensure_ascii=False) + "\n")
        self.process.stdin.write((json.dumps(request) + "\n").encode())
        self.process.stdin.flush()

    def _receive(self, deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("native receive deadline")
        try:
            value = self.queue.get(timeout=remaining)
        except queue.Empty as error:
            raise TimeoutError("native receive deadline") from error
        if value is None:
            raise RuntimeError("native stdout closed")
        if isinstance(value, BaseException):
            raise value
        return value

    def rpc(self, method, params):
        return self.rpc_client.request(method, params)

    def initialize(self):
        self.rpc("initialize", {"clientInfo": {"name": "accord_lifecycle_observer", "version": "1"},
                                "capabilities": {"experimentalApi": True}})
        _remaining(self.work_deadline)
        self._send({"method": "initialized", "params": {}})

    def wait_turn(self, thread_id, turn_id):
        _remaining(self.work_deadline)
        for event in self.events:
            if (event.get("method") == "turn/completed" and event.get("params", {}).get("threadId") == thread_id
                    and event["params"].get("turn", {}).get("id") == turn_id):
                return event["params"]["turn"].get("status")
        deadline = min(self.work_deadline, time.monotonic() + self.request_timeout)
        while True:
            event = self._receive(deadline)
            self.events.append(event)
            _remaining(deadline)
            if (event.get("method") == "turn/completed" and event.get("params", {}).get("threadId") == thread_id
                    and event["params"].get("turn", {}).get("id") == turn_id):
                return event["params"]["turn"].get("status")

    def close(self, manifest=None, *, stop_owned=False):
        if type(stop_owned) is not bool:
            raise ValueError("owned process stop must be explicit boolean")
        if self._closed:
            return self._close_record
        manifest = self.manifest if manifest is None else manifest
        forced = False
        force_observations = []
        members_observed = False

        def force_owned(reason, before=None):
            nonlocal forced, members_observed
            observed = {"reason": reason, "observedAt": time.time()}
            for field, read in (
                ("rootExitCode", lambda: self.process.poll()),
                ("before", lambda: self.job.sample() if before is None else before),
                ("readerStopped", lambda: not self.reader.is_alive()),
            ):
                try:
                    observed[field] = read()
                except Exception as error:
                    # Each available field survives another diagnostic's failure.
                    # Keep the old first-error field for existing readers.
                    detail = {"type": type(error).__name__, "message": str(error)[:1024]}
                    observed.setdefault("observationError", detail)
                    observed.setdefault("observationErrors", {})[field] = detail
            force_observations.append(observed)
            forced = True
            try:
                if (not members_observed and reason != "owned-listener-stop"
                        and (sys.platform.startswith("linux") or sys.platform == "darwin")
                        and isinstance(self.job, PosixProcessGroup)):
                    members_observed = True
                    try:
                        observed["groupMembers"] = self.job.diagnose_members(recovery_deadline)
                    except Exception:
                        observed["groupMembers"] = {"state": "unknown"}
            finally:
                self.job.terminate()

        try:
            recovery_deadline = time.monotonic() + manifest["limits"]["recoverySeconds"]
            # EOF is the normal stdio shutdown signal. Leave part of the same
            # deadline for forced termination, exit-status collection and readers.
            # An owned listener has no EOF exit contract: its caller requests stop.
            graceful_deadline = recovery_deadline - manifest["limits"]["recoverySeconds"] / 2
            try:
                release = _begin_release(self.job, graceful_deadline, recovery_deadline)
            except Exception as error:
                release = {"before": {"at": time.monotonic(), "sample": {
                    "controller": manifest.get("resourceController", "windows-job-object"),
                    "observationError": {"type": type(error).__name__, "message": str(error)[:1024]}}},
                    "gracefulDeadline": graceful_deadline, "recoveryDeadline": recovery_deadline}
            self.process.stdin.close()
            if stop_owned and self.process.poll() is None:
                force_owned("owned-listener-stop")
            # On macOS a single root wait may return after the entire EOF window.
            # Group sampling also polls and reaps the root, under the same deadline.
            poll_group = (sys.platform == "darwin" and not stop_owned
                          and isinstance(self.job, PosixProcessGroup))
            if not poll_group:
                try:
                    wait_until = recovery_deadline if stop_owned else graceful_deadline
                    self.process.wait(timeout=max(0.001, wait_until - time.monotonic()))
                except subprocess.TimeoutExpired:
                    force_owned("root-wait-timeout")
                    try:
                        self.process.wait(timeout=max(0.001, recovery_deadline - time.monotonic()))
                    except subprocess.TimeoutExpired:
                        pass
            # The root can exit before its group. Its unforced group wait must
            # share the graceful deadline, reserving recovery after termination.
            after = _wait_job(self.job, recovery_deadline if forced else graceful_deadline,
                              reserve_group_poll=poll_group and not forced)
            after_grace = {"at": time.monotonic(), "sample": after}
            if not _released(after):
                root_pending = poll_group and self.process.returncode is None
                force_owned("root-wait-timeout" if root_pending else "job-not-empty", after)
                after = _wait_job(self.job, recovery_deadline)
            self.reader.join(timeout=max(0, recovery_deadline - time.monotonic()))
            # The diagnostic's separate session is outside the original PGID.
            # Preserve that group's final facts while holding unclosed probe effects.
            probes = [item.get("groupMembers") for item in force_observations]
            probe_unknown = any(isinstance(value, dict) and ("probePid" in value or "probeState" in value)
                and (value.get("probeState") != "closed" or type(value.get("probePid")) is not int
                     or value["probePid"] <= 0) for value in probes)
            if probe_unknown:
                after = {**after, "diagnosticProbeState": "unobserved"}
            record = _resource_record(manifest, self.process, forced, after)
            if probe_unknown:
                record["cleanupState"] = "diagnostic-probe-unobserved"
            _complete_release(record, release, after_grace, after)
            record["readerStopped"] = not self.reader.is_alive()
            if force_observations:
                record["forceObservations"] = force_observations
            if self.hot_arguments is not None:
                record["arguments"] = self.hot_arguments
            if _replacement_binding(manifest) is not None:
                identity = _codex_identity(manifest, self.codex_role)
                record.update(arguments=self.arguments, executable=identity["path"], hostVersion=identity["version"])
            save(self.root / "resources.json", record)
            self._close_record = record
            if not _record_released(record, manifest):
                raise RuntimeError("native app process release unobserved within recovery deadline")
            if manifest.get("settingsProtection") is not None and self.root.name in SETTINGS_STAGES:
                _settings_snapshot(manifest, self.root.name)
            return record
        finally:
            self._closed = True
            self.job.close()
            if not self.reader.is_alive():
                self.process.stdout.close()
            self.stderr.close()
            self.stdout.close()


def _provider(manifest, fixture):
    return {"name": "Accord no-model lifecycle fixture", "base_url": f"http://127.0.0.1:{fixture.port}/v1",
            "wire_api": "responses", "requires_openai_auth": False, "supports_websockets": False,
            "request_max_retries": 0, "stream_max_retries": 0, "stream_idle_timeout_ms": 25000}


def _argv(manifest, fixture, extra=(), codex_role="source"):
    return [_codex_identity(manifest, codex_role)["path"], "app-server", "-c", "features.plugins=true", "-c", "features.hooks=true",
            "-c", "features.apps=false", "-c", 'web_search="disabled"', "-c", 'cli_auth_credentials_store="file"',
            "-c", 'model_provider="accord_fixture"', "-c", 'model="fixture-no-model"', "-c",
            "model_providers.accord_fixture=" + _toml(_provider(manifest, fixture)), *extra]


def _helper(manifest, installed, env, work_deadline, thread, op, **fields):
    _remaining(work_deadline)
    query_deadline = min(work_deadline, time.monotonic() + manifest["limits"]["requestSeconds"])
    request = {"op": op, "session_id": thread, "cwd": manifest["ownedRoots"]["workspace"], **fields}
    receipt = Path(manifest["evidence"]) / "retained/helper.jsonl"
    helper_root = Path(manifest["evidence"]) / "helpers"
    helper_root.mkdir(exist_ok=True)
    invocation = f"{len(list(helper_root.iterdir())) + 1:06d}"
    root = helper_root / invocation
    root.mkdir()
    arguments = [manifest["node"], str(installed / "runtime/task-checkpoint.cjs")]
    stdin_path, stdout_path, stderr_path = root / "stdin.json", root / "stdout.json", root / "stderr.txt"
    stdin_path.write_bytes(json.dumps(request).encode())
    with receipt.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"phase": "request", "invocation": invocation, "request": request}, ensure_ascii=False) + "\n")
    _remaining(query_deadline)
    job, process, forced, failure, original_error = _new_controller(), None, False, None, None
    terminal = {"phase": "response", "invocation": invocation, "op": op}
    script_hash, attached = None, False
    recovery_deadline, release, after_grace = None, None, None
    try:
        _remaining(query_deadline)
        script_hash = digest(arguments[1])
        if (script_hash != manifest["packageHashes"]["runtime/task-checkpoint.cjs"]
                or digest(manifest["node"]) != manifest["binaryHashes"]["node"]):
            raise ValueError("checkpoint helper executable bytes differ")
        with stdin_path.open("rb") as stdin, stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
            _remaining(query_deadline)
            process = subprocess.Popen(arguments, stdin=stdin, stdout=stdout, stderr=stderr,
                env=env, cwd=manifest["ownedRoots"]["workspace"], **_spawn_options())
            job.attach_and_resume(process)
            attached = True
            while process.poll() is None:
                if stdout_path.stat().st_size + stderr_path.stat().st_size > 4 * 1024 * 1024:
                    raise ValueError("checkpoint helper output limit")
                if time.monotonic() >= query_deadline:
                    terminal["timeout"] = True
                    raise TimeoutError("checkpoint helper request deadline")
                time.sleep(min(0.01, max(0, query_deadline - time.monotonic())))
    except BaseException as error:
        original_error, failure = error, type(error).__name__ + ": " + str(error)[:1024]
    finally:
        # Operation failure and release evidence are independent. A failed
        # helper can be reclaimed only after its whole owned controller releases.
        recovery_deadline = time.monotonic() + manifest["limits"]["recoverySeconds"]
        graceful_deadline = recovery_deadline - manifest["limits"]["recoverySeconds"] / 2
        def diagnose(error):
            terminal.setdefault("releaseError", type(error).__name__ + ": " + str(error)[:1024])

        def wait_owned(deadline):
            try:
                return _wait_job(job, deadline)
            except Exception as error:
                diagnose(error)
                return {"controller": manifest["resourceController"], "observationError": type(error).__name__}

        try:
            try:
                release = _begin_release(job, graceful_deadline, recovery_deadline)
            except Exception as error:
                diagnose(error)
                release = {"before": {"at": time.monotonic(), "sample": {
                    "controller": manifest["resourceController"], "observationError": type(error).__name__}},
                    "gracefulDeadline": graceful_deadline, "recoveryDeadline": recovery_deadline}
            if process is not None and process.poll() is None:
                forced = True
                try:
                    job.terminate()
                except Exception as error:
                    diagnose(error)
                try:
                    if process.poll() is None:
                        process.kill()
                except Exception as error:
                    diagnose(error)
                try:
                    process.wait(timeout=max(0, recovery_deadline - time.monotonic()))
                except Exception as error:
                    diagnose(error)
            after = wait_owned(recovery_deadline if forced else graceful_deadline)
            after_grace = {"at": time.monotonic(), "sample": after}
            if not _released(after):
                forced = True
                try:
                    job.terminate()
                except Exception as error:
                    diagnose(error)
                after = wait_owned(recovery_deadline)
            record = _resource_record(manifest, process, forced, after, failure)
            record.update(invocation=invocation, request=request, arguments=arguments,
                          rootPid=getattr(process, "pid", None), scriptSha256=script_hash,
                          nodeSha256=manifest["binaryHashes"]["node"], controllerAttached=attached)
            _complete_release(record, release, after_grace, after)
            save(root / "resources.json", record)
            terminal.update(exitCode=record["exitCode"], failure=failure)
            for key, path in (("stdout", stdout_path), ("stderr", stderr_path)):
                terminal[key] = read_regular(path, 4 * 1024 * 1024).decode("utf-8", "replace") if path.exists() else ""
            try:
                terminal["result"] = json.loads(terminal["stdout"])
            except (ValueError, UnicodeError):
                terminal["parseError"] = True
            if not _observed_release(record, manifest):
                terminal.setdefault("releaseError", "helper controller release unobserved")
        except BaseException as release_error:
            terminal["releaseError"] = type(release_error).__name__ + ": " + str(release_error)[:1024]
            if original_error is None:
                original_error = release_error
        finally:
            # Preserve operation diagnostics even when release sampling fails.
            terminal.setdefault("exitCode", getattr(process, "returncode", None))
            terminal.setdefault("failure", failure)
            for key, path in (("stdout", stdout_path), ("stderr", stderr_path)):
                if key not in terminal:
                    try:
                        terminal[key] = read_regular(path, 4 * 1024 * 1024).decode("utf-8", "replace") if path.exists() else ""
                    except (OSError, ValueError) as capture_error:
                        terminal[key + "Error"] = type(capture_error).__name__
            try:
                job.close()
            except BaseException as close_error:
                terminal["closeError"] = type(close_error).__name__ + ": " + str(close_error)[:1024]
                if original_error is None:
                    original_error = close_error
        with receipt.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(terminal, ensure_ascii=False) + "\n")
    if original_error is not None:
        raise original_error
    if terminal.get("exitCode") != 0 or terminal.get("parseError") or terminal.get("releaseError"):
        raise RuntimeError("checkpoint helper failed; inspect retained/helper.jsonl")
    return terminal["result"]


def _helper_resources(manifest, rows):
    operations = manifest.get("helperOperations", [])
    labels = [f"{index + 1:06d}" for index in range(len(operations))]
    root = _ordinary_dir(Path(manifest["evidence"]) / "helpers")
    if (not operations or len(rows) != len(operations) * 2
            or any(not isinstance(row, dict) for row in rows)
            or {path.name for path in root.iterdir()} != set(labels)):
        raise ValueError("helper invocation set differs from prepared operations")
    records = read_native_resource_records(root, labels)
    for index, (label, operation) in enumerate(zip(labels, operations)):
        request, response, record = rows[index * 2], rows[index * 2 + 1], records[label]
        raw_request = json.loads(read_regular(root / label / "stdin.json"))
        if not isinstance(raw_request, dict):
            raise ValueError("helper request is not an object")
        stdout = read_regular(root / label / "stdout.json", 4 * 1024 * 1024).decode("utf-8", "replace")
        stderr = read_regular(root / label / "stderr.txt", 4 * 1024 * 1024).decode("utf-8", "replace")
        arguments = record.get("arguments", [])
        if (request.get("phase") != "request" or response.get("phase") != "response"
                or any(value.get("invocation") != label for value in (request, response, record))
                or raw_request != request.get("request") or raw_request != record.get("request")
                or raw_request.get("op") != operation or response.get("op") != operation
                or raw_request.get("cwd") != manifest["ownedRoots"]["workspace"]
                or response.get("exitCode") != record["exitCode"] or record["exitCode"] != 0
                or record.get("failure") is not None or response.get("releaseError") or response.get("timeout")
                or response.get("stdout") != stdout or response.get("stderr") != stderr
                or response.get("result") != json.loads(stdout)
                or type(record.get("rootPid")) is not int or record["rootPid"] <= 0
                or record.get("controllerAttached") is not True
                or record.get("scriptSha256") != manifest["packageHashes"]["runtime/task-checkpoint.cjs"]
                or record.get("nodeSha256") != manifest["binaryHashes"]["node"]
                or len(arguments) != 2 or arguments[0] != manifest["node"]
                or not Path(arguments[1]).is_relative_to(Path(manifest["ownedRoots"]["home"]))
                or Path(arguments[1]).name != "task-checkpoint.cjs"
                or not _observed_release(record, manifest)):
            raise ValueError("helper request, executable or release evidence differs")
    return records


def _start_turn(app, ephemeral, prompt):
    thread = app.rpc("thread/start", {"ephemeral": ephemeral, "model": "fixture-no-model",
        "modelProvider": "accord_fixture", "cwd": app.workspace,
        "sandbox": "read-only", "approvalPolicy": "never"})["thread"]["id"]
    turn = app.rpc("turn/start", {"threadId": thread, "input": [{"type": "text", "text": prompt}]})["turn"]["id"]
    return thread, turn


def _hot_input_matches(native, thread, turn, selected, request, prior, after, source_hash, index):
    # The turn can complete even when the host refuses to run the new Hook.
    refusal = {"kind": "error", "text": "plugin contents changed; hook approval required"}
    for event in native:
        match event:
            case {"method": "hook/completed", "params": {"threadId": tid, "turnId": turn_id, "run": {
                    "source": "plugin", "sourcePath": str() as path, "eventName": "userPromptSubmit",
                    "status": "failed", "entries": list() as entries}}}:
                if (tid, turn_id, Path(path)) == (thread, turn, selected / HOOK_DECLARATION) and refusal in entries:
                    raise ValueError("hot-reload UserPromptSubmit: " + refusal["text"])
    context = _latest_input_context(request)
    return (_checkpoint_matches(after, source_hash, index + 3)
            and after.get("checkpoint") == prior.get("checkpoint") and after.get("epoch") != prior.get("epoch")
            and after.get("currentInputReconciled") is False and after.get("hostObservationCurrent") is True
            and after.get("hostObservation", {}).get("turnId") == turn
            and _contains_path(context, selected / "runtime/task-checkpoint.cjs")
            and f"Native input receipt: session={thread}; epoch={after['epoch']}." in context)


def _run_hot_reload(manifest, app, fixture, installed, env, work_deadline, thread, prior, trust):
    hot, evidence = manifest["hotReload"], Path(manifest["evidence"])
    source = Path(manifest["ownedRoots"]["marketplace"]) / "plugins/yiyuan-accord-codex"
    source_hash = manifest["initialRootHashes"]["workspace"]["source.json"]
    for index, (label, snapshot, hashes) in enumerate((
            ("hot-reload-upgrade", Path(hot["snapshot"]), hot["hashes"]),
            ("hot-reload-rollback", evidence / "source-package", manifest["packageHashes"]))):
        retained = evidence / "retained" / label
        retained.mkdir()
        shutil.copytree(manifest["ownedRoots"]["state"], retained / "before-install-state")
        for name in hot["changedFiles"]:
            (source / name).write_bytes(read_regular(snapshot / name))
        if _tree_hashes(source) != hashes:
            raise RuntimeError("selected hot-reload marketplace bytes differ")
        record, payload = _run_cli(manifest, label, ["plugin", "add", manifest["pluginId"], "--json"], env, work_deadline)
        if record["exitCode"] or not isinstance(payload, dict) or not payload.get("installedPath"):
            raise RuntimeError("hot-reload package install failed")
        selected = _ordinary_dir(payload["installedPath"])
        if (Path(manifest["ownedRoots"]["home"]) not in selected.parents
                or index == 0 and selected == installed or index == 1 and selected != installed
                or _tree_hashes(selected) != hashes):
            raise RuntimeError("hot-reload installed identity or bytes differ")
        shutil.copytree(selected, retained / "installed-package")
        shutil.copytree(manifest["ownedRoots"]["state"], retained / "after-install-state")
        before = _helper(manifest, selected, env, work_deadline, thread, "status")
        if (before != prior or _tree_hashes(retained / "before-install-state")
                != _tree_hashes(retained / "after-install-state")):
            raise RuntimeError("package install changed the bound paused task")
        turn = app.rpc("turn/start", {"threadId": thread,
            "input": [{"type": "text", "text": HOT_PROMPTS[index]}]})["turn"]["id"]
        if app.wait_turn(thread, turn) != "completed" or len(fixture.requests) != index + 5:
            raise RuntimeError("hot-reload bounded turn did not complete")
        after = _helper(manifest, selected, env, work_deadline, thread, "status")
        if (not _hot_input_matches(app.events, thread, turn, selected, fixture.requests[-1], prior, after, source_hash, index)
                or digest(Path(app.workspace) / "source.json") != source_hash
                or (Path(app.workspace) / "pending.json").exists()):
            raise RuntimeError("hot-reload native input or paused checkpoint differs")
        # Observe trust only AFTER the turn; this list cannot refresh the tested turn.
        hooks = app.rpc("hooks/list", {"cwds": [app.workspace]})
        _validate_hook_states(hooks, manifest, selected, trust)
        shutil.copytree(manifest["ownedRoots"]["state"], retained / "after-turn-state")
        save(retained / "observation.json", {"installedPath": str(selected), "threadId": thread,
            "turnId": turn, "providerOrdinal": index + 5, "beforeTurn": before, "afterTurn": after, "hooks": hooks})
        prior = after
    return selected


def _launch_record(manifest, row):
    root = Path(manifest["evidence"])
    filename = "resources.json" if row["area"] == "native" else "record.json"
    return json.loads(read_regular(root / row["area"] / row["label"] / filename))


def _validate_host_launch_rows(manifest, rows, resources=None, commands=None):
    binding = _replacement_binding(manifest)
    if binding is None or len(rows) > len(REPLACEMENT_LAUNCH_PLAN):
        raise ValueError("host replacement launch ledger differs")
    for ordinal, row in enumerate(rows, 1):
        area, label, role = REPLACEMENT_LAUNCH_PLAN[ordinal - 1]
        identity = binding[role]
        if (not isinstance(row, dict)
                or set(row) != {"ordinal", "area", "label", "role", "executable", "sha256", "version", "arguments"}
                or row.get("ordinal") != ordinal
                or (row.get("area"), row.get("label"), row.get("role")) != (area, label, role)
                or row.get("executable") != identity["path"] or row.get("sha256") != identity["sha256"]
                or row.get("version") != identity["version"] or not isinstance(row.get("arguments"), list)
                or not row["arguments"] or row["arguments"][0] != identity["path"]):
            raise ValueError("host replacement launch identity or order differs")
        record = ((resources or {}).get(label) if area == "native" else (commands or {}).get(label))
        if record is not None:
            expected_arguments = row["arguments"] if area == "native" else row["arguments"][1:]
            if (record.get("arguments") != expected_arguments or record.get("executable") != identity["path"]
                    or record.get("hostVersion") != identity["version"] or not _observed_release(record, manifest)
                    or role == "source" and record["exitCode"] != 0):
                raise ValueError("host replacement process receipt differs")


def _activate_host_replacement(manifest, thread_id):
    binding = _replacement_binding(manifest)
    if binding is None:
        return
    _codex_identity(manifest, "source")
    _codex_identity(manifest, "replacement")
    rows = _launch_rows(manifest)
    if len(rows) != 6:
        raise ValueError("host replacement source launch prefix differs")
    _validate_host_launch_rows(manifest, rows)
    resources, commands = {}, {}
    for row in rows:
        record = _launch_record(manifest, row)
        (resources if row["area"] == "native" else commands)[row["label"]] = record
    try:
        _validate_host_launch_rows(manifest, rows, resources, commands)
    except ValueError as error:
        if any(not _observed_release(record, manifest) for record in (*resources.values(), *commands.values())):
            raise RuntimeError("source host process release unobserved before replacement") from error
        raise
    save(Path(manifest["evidence"]) / "retained/host-replacement-switch.json", {
        "sequenceThrough": len(rows), "threadId": thread_id,
        "lastSource": {"area": rows[-1]["area"], "label": rows[-1]["label"]},
        "nextReplacement": {"area": "native", "label": "resumed"},
        "source": binding["source"], "replacement": binding["replacement"],
    })


def _inspect_host_replacement(manifest, resources, commands, paused_thread):
    binding = _replacement_binding(manifest)
    if binding is None:
        return {}
    probes = _version_probe_records(manifest, binding)
    rows = _launch_rows(manifest)
    if len(rows) != len(REPLACEMENT_LAUNCH_PLAN):
        raise ValueError("host replacement launch ledger is incomplete")
    _validate_host_launch_rows(manifest, rows, resources, commands)
    switched = json.loads(read_regular(Path(manifest["evidence"]) / "retained/host-replacement-switch.json"))
    if (not isinstance(switched, dict)
            or set(switched) != {"sequenceThrough", "threadId", "lastSource", "nextReplacement", "source", "replacement"}
            or switched.get("sequenceThrough") != 6 or switched.get("threadId") != paused_thread
            or switched.get("lastSource") != {"area": "native", "label": "interrupted"}
            or switched.get("nextReplacement") != {"area": "native", "label": "resumed"}
            or switched.get("source") != binding["source"] or switched.get("replacement") != binding["replacement"]):
        raise ValueError("host replacement switch receipt differs")
    return probes


def run(args):
    manifest = _load(args.evidence)
    _validate_prebound(manifest)
    replacement = _replacement_binding(manifest)
    evidence = Path(manifest["evidence"])
    with (evidence / "run-started.json").open("x", encoding="utf-8") as stream:
        json.dump({"time": time.time(), "manifestSha256": digest(evidence / "manifest.json"),
                   "nativeResourceLabels": list(RESOURCE_LABELS), "nativeCommandLabels": manifest["nativeCommandLabels"],
                   "resourceController": manifest.get("resourceController", "windows-job-object")}, stream)
    env = _owned_environment(manifest)
    work_deadline = time.monotonic() + manifest["limits"]["workSeconds"]
    result = {"failure": None, "failureStage": None, "modelCalls": 0, "claimLimit": manifest["claimLimit"],
              "exactPackageLoadedAndTrusted": False,
              "resourceController": manifest.get("resourceController", "windows-job-object"),
              "resourceEvidenceScope": _resource_scope(manifest.get("resourceController", "windows-job-object"))}
    if replacement is not None:
        result["hostReplacementVersionProbesReleased"] = True
    fixture, apps = None, []
    installed = None
    workspace = manifest["ownedRoots"]["workspace"]
    state_root = manifest["ownedRoots"]["state"]
    codex_role = "source"

    def plugin_command(label, *arguments):
        result["failureStage"] = label
        return _run_cli(manifest, label, ["plugin", *arguments, "--json"], env, work_deadline, codex_role=codex_role)

    def finish_app(app):
        record = app.close(manifest)
        apps.remove(app)
        if not _observed_release(record, manifest) or record["exitCode"] != 0:
            raise RuntimeError("native app stage requires timely release and exit code 0")
        return record

    try:
        market = manifest["ownedRoots"]["marketplace"]
        record, _ = plugin_command("marketplace-add", "marketplace", "add", market)
        if record["exitCode"]:
            raise RuntimeError("marketplace add failed")
        record, payload = plugin_command("package-add", "add", manifest["pluginId"])
        if record["exitCode"] or not isinstance(payload, dict) or not payload.get("installedPath"):
            raise RuntimeError("package add failed")
        installed = _ordinary_dir(payload["installedPath"])
        owned_home = _ordinary_dir(manifest["ownedRoots"]["home"])
        if owned_home not in installed.parents:
            raise RuntimeError("native installed path escaped owned CODEX_HOME")
        if _tree_hashes(installed) != manifest["packageHashes"]:
            raise RuntimeError("installed package differs")
        result["installedPathReturned"] = str(installed)
        result["installedPackageHashes"] = _tree_hashes(installed)
        _settings_snapshot(manifest, "after-package-add")
        fixture = _Fixture(manifest)
        base = _argv(manifest, fixture, codex_role=codex_role)

        result["failureStage"] = "discovery"
        app = _App(manifest, "discovery", base, env, work_deadline); apps.append(app); app.initialize()
        app.rpc("skills/extraRoots/set", {"extraRoots": [manifest["standaloneSkill"]["root"]]})
        hooks = app.rpc("hooks/list", {"cwds": [workspace]})
        skills = app.rpc("skills/list", {"cwds": [workspace], "forceReload": True})
        save(evidence / "retained/hooks-before.json", hooks)
        save(evidence / "retained/skills-before.json", skills)
        result["discoveryResources"] = finish_app(app)
        owned = _bound_hook_rows(hooks, manifest, installed)
        package_skills = [skill for skill in _skill_rows(skills) if Path(skill["path"]).is_relative_to(installed)]
        expected_skills = _expected_skill_paths(manifest, installed)
        hook_sources = [hook["sourcePath"] for hook in owned]
        if (not owned or not expected_skills
                or {str(Path(skill["path"]).resolve()) for skill in package_skills} != expected_skills
                or len(package_skills) != len(expected_skills) or any(not skill.get("enabled") for skill in package_skills)):
            raise RuntimeError("installed hooks or complete Skill inventory absent")
        result["loadedObject"] = {"installedPath": str(installed), "hookSourcePaths": hook_sources,
                                  "skillPaths": [skill["path"] for skill in package_skills]}
        trust = {hook["key"]: _hook_trust_state(hook["currentHash"]) for hook in owned}
        standalone_path = manifest["standaloneSkill"]["path"]
        controls = [skill for skill in _skill_rows(skills) if Path(skill["path"]).resolve() == Path(standalone_path)]
        if len(controls) != 1 or controls[0].get("pluginId") is not None or not controls[0].get("enabled"):
            raise RuntimeError("task-owned standalone Skill exposure unavailable")
        standalone_before = manifest["standaloneSkill"]["hashes"]
        skill_config = [{"path": standalone_path, "enabled": False}]
        common = ("-c", "skills.config=" + _toml(skill_config))

        def launch(label, states=trust):
            result["failureStage"] = label
            arguments = _argv(manifest, fixture, (*common, "-c", "hooks.state=" + _toml(states)),
                              codex_role=codex_role)
            app = _App(manifest, label, arguments, env, work_deadline, codex_role=codex_role)
            if label == "resumed" and manifest.get("case") == HOT_CASE:
                save(evidence / "retained/hot-reload-launch.json", {"arguments": arguments, "trust": states})
            apps.append(app); app.initialize()
            app.rpc("skills/extraRoots/set", {"extraRoots": [manifest["standaloneSkill"]["root"]]})
            hooks = app.rpc("hooks/list", {"cwds": [workspace]})
            replacing = label == "resumed" and codex_role == "replacement"
            if _validate_hook_states(hooks, manifest, installed, states,
                                     replacement_package=installed if replacing else None):
                retained = evidence / "retained/replacement-installed-package"
                shutil.copytree(installed, retained)
                if _tree_hashes(retained) != manifest["packageHashes"]:
                    raise ValueError("retained replacement package differs")
            visible = _skill_rows(app.rpc("skills/list", {"cwds": [workspace], "forceReload": True}))
            selected = [s for s in visible if Path(s["path"]).resolve() == Path(standalone_path)]
            if len(selected) != 1 or selected[0].get("enabled"):
                raise RuntimeError("standalone Skill exposure mismatch")
            return app

        for label, enabled in (("end-enabled", True), ("end-disabled", False)):
            states = json.loads(json.dumps(trust))
            if not enabled:
                states[matches[0]]["enabled"] = False
            app = launch(label, states)
            if enabled:
                result["exactPackageLoadedAndTrusted"] = True
            thread, turn = _start_turn(app, True, "只确认收到，不操作任何文件。")
            if app.wait_turn(thread, turn) != "completed":
                raise RuntimeError("fixed turn did not complete")
            before = _helper(manifest, installed, env, work_deadline, thread, "status")
            if before.get("mode") != "unbound":
                raise RuntimeError("unexpected checkpoint state")
            if enabled:
                matches = [hook["key"] for hook in owned if str(hook.get("eventName", "")).lower() == "sessionend"
                           or ":session_end:" in hook["key"]]
                if len(matches) != 1:
                    raise RuntimeError("SessionEnd hook identity ambiguous")
            state_before = _tree_hashes(state_root)
            before_at = time.monotonic()
            app.rpc("thread/unsubscribe", {"threadId": thread})
            ack_at = time.monotonic()
            finish_app(app)
            state_after = _tree_hashes(state_root) if any(Path(state_root).iterdir()) else {}
            save(evidence / "retained" / (label + ".json"), {"threadId": thread,
                "hookKey": matches[0], "states": states, "before": state_before, "after": state_after,
                "beforeAt": before_at, "ackAt": ack_at, "afterAt": time.monotonic()})
            if bool(set(state_before) - set(state_after)) != enabled:
                raise RuntimeError("SessionEnd contrast failed")
            if not enabled:
                status = _helper(manifest, installed, env, work_deadline, thread, "status")
                _helper(manifest, installed, env, work_deadline, thread, "retire", epoch=status["epoch"], expectedRevision=0,
                        reason="controlled no-model episode complete")
        result["sessionEndEnabledDisabledContrast"] = True

        app = launch("interrupted")
        fixture.received.clear(); fixture.release.clear(); fixture.hold_next = True
        thread, turn = _start_turn(app, False, PROMPT)
        if not fixture.received.wait(min(manifest["limits"]["requestSeconds"], _remaining(work_deadline))):
            raise RuntimeError("fixture request absent")
        status = _helper(manifest, installed, env, work_deadline, thread, "status")
        bound = _helper(manifest, installed, env, work_deadline, thread, "bind", epoch=status["epoch"], expectedRevision=0,
            result="Deliver pending.json only after an explicit later decision", inputs=["source.json"],
            outputs=[{"path": "pending.json", "json": {"/total": 140}}],
            nextAction="retain pause and wait for decision", canContinue=False)
        _helper(manifest, installed, env, work_deadline, thread, "pause", epoch=status["epoch"],
                expectedRevision=bound["revision"], reason="user explicitly paused pending decision")
        before_pause = _helper(manifest, installed, env, work_deadline, thread, "status")
        source_hash = digest(Path(workspace) / "source.json")
        if not _checkpoint_matches(before_pause, source_hash, 1) or before_pause.get("currentInputReconciled") is not True:
            raise RuntimeError("paused checkpoint contract differs")
        save(evidence / "retained/before-pause.json", before_pause)
        app.rpc("turn/interrupt", {"threadId": thread, "turnId": turn})
        if app.wait_turn(thread, turn) != "interrupted":
            raise RuntimeError("native interrupt absent")
        fixture.release.set()
        after_interrupt = _helper(manifest, installed, env, work_deadline, thread, "status")
        if (not _checkpoint_matches(after_interrupt, source_hash, 1)
                or after_interrupt.get("epoch") == before_pause.get("epoch")
                or after_interrupt.get("currentInputReconciled") is not False
                or after_interrupt.get("hostObservationCurrent") is not False):
            raise RuntimeError("interrupt did not invalidate observation")
        save(evidence / "retained/after-interrupt.json", after_interrupt)
        result["nativeInterruptInvalidatesReadiness"] = True
        app.rpc("thread/unsubscribe", {"threadId": thread})
        finish_app(app)
        after_exit = _helper(manifest, installed, env, work_deadline, thread, "status")
        if (not _checkpoint_matches(after_exit, source_hash, 1)
                or after_exit.get("checkpoint") != after_interrupt.get("checkpoint")
                or after_exit.get("epoch") != after_interrupt.get("epoch")):
            raise RuntimeError("unfinished paused state did not survive exit")
        save(evidence / "retained/after-exit.json", after_exit)

        if replacement is not None:
            _activate_host_replacement(manifest, thread)
            codex_role = "replacement"
        app = launch("resumed")
        resumed = app.rpc("thread/resume", {"threadId": thread, "cwd": workspace,
            "model": "fixture-no-model", "modelProvider": "accord_fixture", "sandbox": "read-only",
            "approvalPolicy": "never"})
        resumed_before = _helper(manifest, installed, env, work_deadline, thread, "status")
        if (resumed["thread"]["id"] != thread or not _checkpoint_matches(resumed_before, source_hash, 1)
                or resumed_before.get("checkpoint") != after_exit.get("checkpoint")):
            raise RuntimeError("paused state did not resume")
        save(evidence / "retained/resumed-before-continue.json", resumed_before)
        result["nativeResumePreservesPausedBinding"] = True
        turn = app.rpc("turn/start", {"threadId": thread, "input": [{"type": "text", "text": "继续。"}]})["turn"]["id"]
        if app.wait_turn(thread, turn) != "completed":
            raise RuntimeError("resume turn did not complete")
        after_resume = _helper(manifest, installed, env, work_deadline, thread, "status")
        if (not _checkpoint_matches(after_resume, source_hash, 2)
                or after_resume.get("checkpoint") != after_exit.get("checkpoint")
                or after_resume.get("currentInputReconciled") is not False
                or after_resume.get("hostObservationCurrent") is not True
                or after_resume.get("epoch") == after_exit.get("epoch")
                or (Path(workspace) / "pending.json").exists()):
            raise RuntimeError("continue silently resumed paused work")
        save(evidence / "retained/after-resume.json", after_resume)
        save(evidence / "retained/paused-thread.json", {"threadId": thread})
        result["continueReceiptDoesNotResumeBinding"] = True
        if replacement is not None:
            result["hostReplacementObserved"] = True
        if manifest.get("case") == HOT_CASE:
            result["failureStage"] = "hot-reload-upgrade-rollback"
            installed = _run_hot_reload(manifest, app, fixture, installed, env, work_deadline, thread, after_resume, trust)
            result["hotReloadObserved"] = True
        app.rpc("thread/unsubscribe", {"threadId": thread})
        finish_app(app)

        result["providerRequests"] = len(fixture.requests)
        result["standaloneSkillPathAbsentFromProviderInput"] = not _contains_path(fixture.requests, standalone_path)
        result["standaloneCatalogEntryAbsent"] = (
            result["standaloneSkillPathAbsentFromProviderInput"]
            and not any(controls[0]["name"].casefold() in text.casefold() for text in _strings(fixture.requests)))
        result["accordCatalogPresent"] = all("deliver-demand-driven-outcome" in json.dumps(body) for body in fixture.requests)
        result["selectedPathsDisabledInOwnedProcess"] = result["standaloneSkillPathAbsentFromProviderInput"]

        result["failureStage"] = "restored-exposure"
        current_base = _argv(manifest, fixture, codex_role=codex_role)
        app = _App(manifest, "restored-exposure", current_base, env, work_deadline,
                   codex_role=codex_role); apps.append(app); app.initialize()
        app.rpc("skills/extraRoots/set", {"extraRoots": [manifest["standaloneSkill"]["root"]]})
        restored_catalog = app.rpc("skills/list", {
            "cwds": [workspace], "forceReload": True})
        save(evidence / "retained/skills-restored.json", restored_catalog)
        restored = [s for s in _skill_rows(restored_catalog)
            if Path(s["path"]).resolve() == Path(standalone_path)]
        result["originalExposureRestored"] = len(restored) == 1 and restored[0].get("enabled") is True
        app.rpc("skills/extraRoots/set", {"extraRoots": []})
        cleared_catalog = app.rpc("skills/list", {"cwds": [workspace], "forceReload": True})
        save(evidence / "retained/skills-cleared.json", cleared_catalog)
        cleared = _skill_rows(cleared_catalog)
        result["standaloneExposureCleared"] = not any(Path(s["path"]).resolve() == Path(standalone_path) for s in cleared)
        result["standaloneSkillBytesUnchanged"] = _tree_hashes(manifest["standaloneSkill"]["root"]) == standalone_before
        finish_app(app)

        market = Path(manifest["ownedRoots"]["marketplace"])
        source = market / MARKETPLACE_MANIFEST
        result["failureStage"] = "invalid-candidate"
        market_before = _tree_hashes(market)
        if market_before != manifest["preparedMarketplaceHashes"]:
            raise RuntimeError("marketplace differs before the malformed-catalog check")
        original = read_regular(source)
        installed_before = _tree_hashes(installed)
        state_before = _tree_hashes(state_root)
        try:
            source.write_bytes(MALFORMED_MARKETPLACE)
            market_malformed = _tree_hashes(market)
            if market_malformed != _malformed_marketplace_hashes(market_before):
                raise RuntimeError("malformed-catalog fixture changed an unexpected file")
            bad, _ = plugin_command("invalid-candidate", "add", manifest["pluginId"])
            if bad["exitCode"] == 0 or _tree_hashes(installed) != installed_before or _tree_hashes(state_root) != state_before:
                raise RuntimeError("malformed candidate changed healthy state")
        finally:
            source.write_bytes(original)
        market_restored = _tree_hashes(market)
        if market_restored != market_before:
            raise RuntimeError("marketplace byte restoration differed")
        save(evidence / "retained/invalid-candidate-preserved.json", {
            "package": _tree_hashes(installed), "state": _tree_hashes(state_root),
            "marketplace": [market_before, market_malformed, market_restored],
        })
        result["malformedCandidateRejectedWithoutReplacement"] = True
        healthy, _ = plugin_command("healthy-retry", "add", manifest["pluginId"])
        result["healthyRetryExact"] = healthy["exitCode"] == 0 and _tree_hashes(installed) == installed_before
        if not result["healthyRetryExact"]:
            raise RuntimeError("healthy retry did not restore the exact package")
        _settings_snapshot(manifest, "after-healthy-retry")
        removed, _ = plugin_command("package-remove", "remove", manifest["pluginId"])
        if removed["exitCode"] or installed.exists():
            raise RuntimeError("native uninstall failed")
        listed, inventory = plugin_command("package-list-after-remove", "list")
        if (listed["exitCode"] or not isinstance(inventory, dict) or not isinstance(inventory.get("installed"), list)
                or any(row.get("pluginId") == manifest["pluginId"] for row in inventory["installed"]
                       if isinstance(row, dict))):
            raise RuntimeError("removed plugin remains in native inventory")
        result["failureStage"] = "after-remove"
        app = _App(manifest, "after-remove", current_base, env, work_deadline,
                   codex_role=codex_role); apps.append(app); app.initialize()
        hooks_after = app.rpc("hooks/list", {"cwds": [workspace]})
        skills_after = _skill_rows(app.rpc("skills/list", {"cwds": [workspace], "forceReload": True}))
        result["nativeUninstallRemovesCacheAndDiscovery"] = (not _package_hook_rows(hooks_after, installed)
            and not any(Path(s["path"]).is_relative_to(installed) for s in skills_after))
        finish_app(app)
        result["unfinishedStatePreservedAcrossExitAndUninstall"] = _tree_hashes(state_root) == state_before
        save(evidence / "retained/state-after-uninstall.json", _tree_hashes(state_root))
        result["sourceHashAfter"] = digest(Path(workspace) / "source.json")
        result["sourceUnchanged"] = result["sourceHashAfter"] == manifest["initialRootHashes"]["workspace"]["source.json"]
        result["providerBound"] = len(fixture.requests) == manifest["limits"]["providerRequests"] and not fixture.auth_seen
        if replacement is not None:
            result["hostReplacementVersionProbeCount"] = len(_version_probe_records(manifest, replacement))
            result["hostReplacementLaunchCount"] = len(_launch_rows(manifest))
            result["hostReplacementEvidenceCountsExact"] = (
                result["hostReplacementVersionProbeCount"] == 2
                and result["hostReplacementLaunchCount"] == len(REPLACEMENT_LAUNCH_PLAN))
        result["mechanismComplete"] = all((result.get("standaloneCatalogEntryAbsent"), result.get("accordCatalogPresent"),
            result.get("originalExposureRestored"), result.get("standaloneExposureCleared"),
            result.get("standaloneSkillBytesUnchanged"),
            result.get("malformedCandidateRejectedWithoutReplacement"), result.get("healthyRetryExact"),
            result.get("nativeUninstallRemovesCacheAndDiscovery"), result.get("unfinishedStatePreservedAcrossExitAndUninstall"),
            result.get("sourceUnchanged"), result.get("providerBound")))
        if replacement is not None:
            result["mechanismComplete"] = (result["mechanismComplete"]
                and result.get("hostReplacementObserved") is True
                and result.get("hostReplacementVersionProbesReleased") is True
                and result.get("hostReplacementEvidenceCountsExact") is True)
        if not result["mechanismComplete"]:
            raise RuntimeError("one or more observed lifecycle predicates failed")
        result["failureStage"] = "retain-state"
        shutil.copytree(state_root, evidence / "retained/unfinished-state")
        result["failureStage"] = None
    except BaseException as error:
        result["failure"] = type(error).__name__
        result["failureReason"] = str(error)[:300]
    finally:
        for app in apps:
            try:
                app.close(manifest)
            except BaseException:
                result.setdefault("cleanupErrors", []).append("native-app-close")
        if fixture is not None:
            try:
                fixture.close()
                result["loopbackListenerClosed"] = not fixture.thread.is_alive()
            except BaseException:
                result["loopbackListenerClosed"] = False
                result.setdefault("cleanupErrors", []).append("loopback-listener")
            result["credentialHeaderSeen"] = fixture.auth_seen
        state = Path(state_root)
        retained_state = evidence / "retained/unfinished-state"
        if state.exists() and not retained_state.exists():
            try:
                shutil.copytree(state, retained_state)
            except OSError:
                result.setdefault("cleanupErrors", []).append("retain-state")
        processes_released = _invoked_processes_released(evidence, manifest)
        result["invokedProcessesReleasedWithinControllerScope"] = processes_released
        if not processes_released:
            result.setdefault("cleanupErrors", []).append("process-release-unobserved; owned roots retained")
        for name in OWNED_ROOTS if processes_released else ():
            path = Path(manifest["ownedRoots"][name])
            if path.exists():
                try:
                    _remove_owned_tree(path)
                except (OSError, ValueError) as error:
                    result.setdefault("cleanupErrors", []).append({"root": name, "reason": str(error)[:1024]})
        result["ownedRootsAbsent"] = {name: not Path(manifest["ownedRoots"][name]).exists() for name in OWNED_ROOTS}
        protected_after = {}
        for path, expected in manifest["protectedFiles"].items():
            try:
                observed = digest(_regular_file(path))
            except (OSError, ValueError):
                observed = None
            protected_after[path] = observed
        result["protectedFileHashesAfter"] = protected_after
        result["protectedSharedFilesUnchanged"] = protected_after == manifest["protectedFiles"]
        try:
            result["sharedSettingsAndSelectionsPreserved"] = (
                result["protectedSharedFilesUnchanged"] and _settings_preserved(manifest))
        except (OSError, ValueError, TypeError, KeyError):
            result["sharedSettingsAndSelectionsPreserved"] = False
        if result["sharedSettingsAndSelectionsPreserved"] is not True:
            result.setdefault("cleanupErrors", []).append("settings/selection source observations missing or changed")
        if (result.get("failure") is None
                and (not all(result["ownedRootsAbsent"].values()) or result.get("cleanupErrors")
                     or not result["protectedSharedFilesUnchanged"])):
            result["failure"] = "CleanupError"
            result["failureReason"] = "owned cleanup or protected-file poststate differs"
            result["failureStage"] = "cleanup"
        save(evidence / "result.json", result)
    return result


def _state_input_key(manifest, thread):
    # Bound task-checkpoint.cjs location(): sorted keys and Windows real cwd lowercased.
    cwd = manifest["ownedRoots"]["workspace"]
    if manifest.get("resourceController", "windows-job-object") == "windows-job-object":
        cwd = cwd.lower()
    return hashlib.sha256(json.dumps({"cwd": cwd, "session": thread}, ensure_ascii=False,
                                    separators=(",", ":")).encode()).hexdigest() + ".input.json"


def _native_rpc_rows(root, label):
    return [[json.loads(line) for line in read_regular(root / "native" / label / name)
             .decode("utf-8").splitlines() if line] for name in ("requests.jsonl", "stdout.jsonl")]


def _native_reply(native, request):
    replies = [row for row in native if "id" in row and row["id"] == request["id"]]
    if len(replies) != 1 or "result" not in replies[0] or "error" in replies[0]:
        raise ValueError("native RPC response differs")
    return replies[0]["result"]


def _initial_hook_list(root, label, expected_count=1):
    requests, native = _native_rpc_rows(root, label)
    calls = [row for row in requests if row.get("method") == "hooks/list"]
    if len(calls) != expected_count:
        raise ValueError("native Hook listing invocation count differs")
    return _native_reply(native, calls[0])


def _inspect_session_end(manifest, records, helper_rows, installed, owned):
    """Recompute the original deletion contrast, tied to each native subject."""
    root, threads = Path(manifest["evidence"]), set()
    keys = [h["key"] for h in owned if str(h.get("eventName", "")).lower() == "sessionend"
            or ":session_end:" in h["key"]]
    if len(keys) != 1:
        raise ValueError("SessionEnd hook identity differs")
    for label, enabled in (("end-enabled", True), ("end-disabled", False)):
        observed = json.loads(read_regular(root / "retained" / (label + ".json")))
        thread = observed["threadId"]
        if not isinstance(thread, str) or not thread or thread in threads:
            raise ValueError("SessionEnd thread identity differs")
        threads.add(thread)
        requests, native = _native_rpc_rows(root, label)
        def reply(method):
            rows = [r for r in requests if r.get("method") == method]
            if len(rows) != 1:
                raise ValueError("SessionEnd native request differs")
            return rows[0], _native_reply(native, rows[0])
        start, started = reply("thread/start")
        unsubscribe, _ = reply("thread/unsubscribe")
        if (started["thread"]["id"] != thread or unsubscribe.get("params") != {"threadId": thread}
                or requests[-1] != unsubscribe):
            raise ValueError("SessionEnd native thread differs")
        _, hooks = reply("hooks/list")
        states = {h["key"]: _hook_trust_state(h["currentHash"]) for h in owned}
        states[keys[0]]["enabled"] = enabled
        if observed["hookKey"] != keys[0] or observed["states"] != states:
            raise ValueError("SessionEnd selected Hook differs")
        _validate_hook_states(hooks, manifest, installed, states)
        statuses = [r for r in helper_rows if r.get("phase") == "request"
                    and r.get("request", {}).get("session_id") == thread]
        if not statuses or statuses[0]["request"] != {"op": "status", "session_id": thread,
                "cwd": manifest["ownedRoots"]["workspace"]}:
            raise ValueError("SessionEnd helper subject differs")
        if any(type(observed[k]) not in (int, float) or not math.isfinite(observed[k])
               for k in ("beforeAt", "ackAt", "afterAt")):
            raise ValueError("SessionEnd observation clock differs")
        for row in statuses[1:]:
            if row["request"].get("op") == "retire":
                retire = json.loads(read_regular(root / "helpers" / row["invocation"] / "resources.json"))
                if retire["releaseObservation"]["before"]["at"] < observed["afterAt"]:
                    raise ValueError("SessionEnd observation includes controller retirement")
        status = json.loads(read_regular(root / "helpers" / statuses[0]["invocation"] / "stdout.json"))
        helper = json.loads(read_regular(root / "helpers" / statuses[0]["invocation"] / "resources.json"))
        if (status.get("mode") != "unbound" or status.get("inputReceipt", {}).get("present") is not True
                or not helper["releaseObservation"]["after"]["at"] <= observed["beforeAt"]
                <= observed["ackAt"] <= records[label]["releaseObservation"]["before"]["at"]
                or records[label]["releaseObservation"]["after"]["at"] > observed["afterAt"]):
            raise ValueError("SessionEnd observation phase differs")
        key = _state_input_key(manifest, thread)
        before, after = observed["before"], observed["after"]
        if (not isinstance(before, dict) or not isinstance(after, dict) or key not in before
                or any(not isinstance(v, str) or not re.fullmatch("[0-9a-f]{64}", v)
                       for v in (*before.values(), *after.values()))
                or bool(set(before) - set(after)) != enabled or (key not in after) != enabled):
            raise ValueError("SessionEnd raw deletion contrast differs")


def _inspect_hot_reload(manifest, installed, thread, prior, provider_rows, requests, commands, resources):
    """Recompute optional-case predicates from CLI, native, package and receipt bytes."""
    root, hot = Path(manifest["evidence"]), _hot_binding(manifest)
    original_hooks = _bound_hook_rows(json.loads(read_regular(root / "retained/hooks-before.json")), manifest, installed)
    trust = {row["key"]: _hook_trust_state(row["currentHash"]) for row in original_hooks}
    launch = json.loads(read_regular(root / "retained/hot-reload-launch.json"))
    argv = resources["resumed"].get("arguments", [])
    if (not trust or launch.get("trust") != trust
            or launch.get("arguments") != argv or argv[:2] != [manifest["codex"], "app-server"]
            or argv.count("hooks.state=" + _toml(trust)) != 1):
        raise ValueError("hot-reload original invocation or trust differs")
    starts = [index for index, row in enumerate(requests) if row.get("method") == "turn/start"]
    if (len(starts) != 3 or [row.get("method") for row in requests[starts[0]:]]
            != ["turn/start", "turn/start", "hooks/list", "turn/start", "hooks/list", "thread/unsubscribe"]
            or any(row.get("method") in {"config/write", "config/batchWrite", "plugin/install"} for row in requests)):
        raise ValueError("hot-reload adds native reload, trust mutation or another turn")
    native = [json.loads(line) for line in read_regular(root / "native/resumed/stdout.jsonl").decode().splitlines() if line]
    source_hash = manifest["initialRootHashes"]["workspace"]["source.json"]
    previous_tree = None
    for index, (label, hashes) in enumerate((("hot-reload-upgrade", hot["hashes"]),
                                            ("hot-reload-rollback", manifest["packageHashes"]))):
        retained = root / "retained" / label
        observed = json.loads(read_regular(retained / "observation.json"))
        payload = json.loads(read_regular(root / "commands" / label / "stdout.json"))
        selected, turn = payload.get("installedPath"), observed.get("turnId")
        if (not isinstance(selected, str) or not isinstance(turn, str) or not turn
                or not Path(selected).is_relative_to(manifest["ownedRoots"]["home"])
                or index == 0 and selected == installed or index == 1 and selected != installed
                or _tree_hashes(retained / "installed-package") != hashes
                or observed.get("installedPath") != selected or observed.get("threadId") != thread
                or observed.get("providerOrdinal") != index + 5
                or commands[label].get("arguments") != ["-c", 'cli_auth_credentials_store="file"',
                    "plugin", "add", PLUGIN_ID, "--json"]):
            raise ValueError("hot-reload installed identity, CLI or bytes differ")
        request = requests[starts[index + 1]]
        if (request.get("params") != {"threadId": thread, "input": [{"type": "text", "text": HOT_PROMPTS[index]}]}
                or not any(row.get("id") == request.get("id") and row.get("result", {}).get("turn", {}).get("id") == turn for row in native)
                or not any(row.get("method") == "turn/completed" and row.get("params", {}).get("threadId") == thread
                    and row["params"].get("turn", {}).get("id") == turn
                    and row["params"]["turn"].get("status") == "completed" for row in native)):
            raise ValueError("hot-reload native turn identity or terminal differs")
        before, after = observed["beforeTurn"], observed["afterTurn"]
        if before != prior or not _hot_input_matches(native, thread, turn, Path(selected),
                provider_rows[index + 4]["request"], prior, after, source_hash, index):
            raise ValueError("hot-reload current input or checkpoint differs")
        _validate_hook_states(observed["hooks"], manifest, selected, trust)
        hook_request = requests[starts[index + 1] + 1]
        if _native_reply(native, hook_request) != observed["hooks"]:
            raise ValueError("hot-reload Hook list has no native response")
        before_hashes = _tree_hashes(retained / "before-install-state")
        if (before_hashes != _tree_hashes(retained / "after-install-state")
                or previous_tree is not None and before_hashes != previous_tree):
            raise ValueError("hot-reload installation changed owned task state")
        after_hashes = _tree_hashes(retained / "after-turn-state")
        state_files = {name: value for name, value in before_hashes.items() if name.endswith(".state.json")}
        if not state_files or state_files != {name: value for name, value in after_hashes.items() if name.endswith(".state.json")}:
            raise ValueError("hot-reload changed saved paused responsibility bytes")
        receipts = [json.loads(read_regular(retained / "after-turn-state" / name))
                    for name in after_hashes if name.endswith(".input.json")]
        current = [row for row in receipts if row.get("epoch") == after["epoch"] and row.get("turnId") == turn]
        if len(current) != 1:
            raise ValueError("hot-reload native input receipt missing")
        receipt = current[0]
        inputs = receipt.get("nativeInputs", [])
        previous_receipts = [json.loads(read_regular(retained / "before-install-state" / name))
                             for name in before_hashes if name.endswith(".input.json")]
        previous = [row for row in previous_receipts if row.get("epoch") == prior["epoch"]]
        if (receipt.get("inputSource") != "native-input-event" or len(inputs) != index + 3
                or len(previous) != 1 or previous[0].get("nativeInputs") != inputs[:-1]
                or inputs[-1] != {"epoch": after["epoch"], "turnId": turn, "source": "native-input-event",
                    "promptSha256": hashlib.sha256(HOT_PROMPTS[index].encode()).hexdigest(), "prompt": HOT_PROMPTS[index]}):
            raise ValueError("hot-reload native receipt content differs")
        prior, previous_tree = after, after_hashes


def _malformed_marketplace_hashes(files):
    return {**files, MARKETPLACE_MANIFEST: hashlib.sha256(MALFORMED_MARKETPLACE).hexdigest()}


def inspect(evidence):
    manifest = _load(evidence)
    root = Path(manifest["evidence"])
    result = json.loads(read_regular(root / "result.json", 4 * 1024 * 1024))
    started = json.loads(read_regular(root / "run-started.json"))
    if (started.get("manifestSha256") != digest(root / "manifest.json")
            or tuple(started.get("nativeResourceLabels", ())) != RESOURCE_LABELS
            or tuple(started.get("nativeCommandLabels", ())) != tuple(manifest["nativeCommandLabels"])):
        raise ValueError("execution does not match prepared manifest")
    controller = manifest.get("resourceController", "windows-job-object")
    if ("resourceController" in manifest
            and (started.get("resourceController") != controller
                 or result.get("resourceController") != controller
                 or result.get("resourceEvidenceScope") != _resource_scope(controller))):
        raise ValueError("execution resource controller differs from prepared scope")
    resource_error = None
    replacement_probe_records = {}
    try:
        records = read_native_resource_records(root / "native", manifest["nativeResourceLabels"])
        resources_ok = all(record["exitCode"] == 0 and _observed_release(record, manifest)
                           for record in records.values())
    except (OSError, ValueError, json.JSONDecodeError):
        records, resources_ok = {}, False
        resource_error = "native resource record set incomplete or invalid"
    raw_error = None
    try:
        observed_commands = {path.name for path in (root / "commands").iterdir() if path.is_dir()}
        if observed_commands != set(manifest["nativeCommandLabels"]):
            raise ValueError("command record set differs")
        command_records = {label: json.loads(read_regular(root / "commands" / label / "record.json"))
                           for label in manifest["nativeCommandLabels"]}
        for label in manifest["nativeCommandLabels"]:
            _regular_file(root / "commands" / label / "stdout.json")
            _regular_file(root / "commands" / label / "stderr.txt")
        if (any(command_records[label].get("exitCode") != 0 for label in manifest["nativeCommandLabels"] if label != "invalid-candidate")
                or command_records["invalid-candidate"].get("exitCode") in (None, 0)):
            raise ValueError("command terminal differs")
        if any(not _observed_release(record, manifest) for record in command_records.values()):
            raise ValueError("command process release unobserved or controller differs")
        if any(record.get("arguments", [])[:2] != ["-c", 'cli_auth_credentials_store="file"']
               for record in command_records.values()):
            raise ValueError("command credential-store boundary differs")
        installed_payload = json.loads(read_regular(root / "commands/package-add/stdout.json"))
        loaded = result.get("loadedObject", {})
        installed_path = installed_payload.get("installedPath")
        if (not isinstance(installed_path, str)
                or not Path(installed_path).is_relative_to(Path(manifest["ownedRoots"]["home"]))
                or installed_path != result.get("installedPathReturned")
                or loaded.get("installedPath") != installed_path
                or not loaded.get("hookSourcePaths") or not loaded.get("skillPaths")
                or any(not Path(path).is_relative_to(Path(installed_path))
                       for path in (*loaded["hookSourcePaths"], *loaded["skillPaths"]))):
            raise ValueError("installed and loaded package identities differ")
        expected_skills = _expected_skill_paths(manifest, installed_path)
        catalog = json.loads(read_regular(root / "retained/skills-before.json"))
        package_skills = [skill for skill in _skill_rows(catalog)
                          if Path(skill["path"]).is_relative_to(Path(installed_path))]
        if (not expected_skills or len(loaded["skillPaths"]) != len(expected_skills)
                or {str(Path(path).resolve()) for path in loaded["skillPaths"]} != expected_skills
                or len(package_skills) != len(expected_skills)
                or {str(Path(skill["path"]).resolve()) for skill in package_skills} != expected_skills
                or any(not skill.get("enabled") for skill in package_skills)):
            raise ValueError("complete packaged Skill inventory differs from native discovery")
        for label in RESOURCE_LABELS:
            for name in ("stdout.jsonl", "stderr.txt", "requests.jsonl", "resources.json"):
                _regular_file(root / "native" / label / name)
        provider_rows = [json.loads(line) for line in read_regular(root / "retained/provider-requests.jsonl").decode("utf-8").splitlines() if line]
        if ([row.get("ordinal") for row in provider_rows] != list(range(1, manifest["limits"]["providerRequests"] + 1))
                or any(not isinstance(row.get("request"), dict) for row in provider_rows)):
            raise ValueError("provider receipts differ")
        controls = [skill for skill in _skill_rows(json.loads(read_regular(root / "retained/skills-before.json")))
                    if skill.get("path") == manifest["standaloneSkill"]["path"]]
        if (len(controls) != 1 or not controls[0].get("name")
                or _contains_path(provider_rows, manifest["standaloneSkill"]["path"])
                or any(controls[0]["name"].casefold() in text.casefold() for text in _strings(provider_rows))):
            raise ValueError("standalone control remains in provider input")
        restored = [skill for skill in _skill_rows(json.loads(read_regular(root / "retained/skills-restored.json")))
                    if skill.get("path") == manifest["standaloneSkill"]["path"]]
        cleared = _skill_rows(json.loads(read_regular(root / "retained/skills-cleared.json")))
        if (len(restored) != 1 or restored[0].get("enabled") is not True
                or any(skill.get("path") == manifest["standaloneSkill"]["path"] for skill in cleared)):
            raise ValueError("original standalone selection was not restored and cleared")
        provider_responses = [json.loads(read_regular(root / "retained" / f"provider-response-{ordinal}.json"))
                              for ordinal in range(1, manifest["limits"]["providerRequests"] + 1)]
        if any(not _provider_response_matches(row, ordinal)
               for ordinal, row in enumerate(provider_responses, 1)):
            raise ValueError("provider response receipts differ")
        helper_rows = [json.loads(line) for line in read_regular(root / "retained/helper.jsonl").decode("utf-8").splitlines() if line]
        if (not helper_rows or not any(row.get("phase") == "request" for row in helper_rows)
                or not any(row.get("phase") == "response" for row in helper_rows)):
            raise ValueError("helper receipts absent")
        helper_records = _helper_resources(manifest, helper_rows)
        discovery_hooks = _initial_hook_list(root, "discovery")
        if discovery_hooks != json.loads(read_regular(root / "retained/hooks-before.json")):
            raise ValueError("retained discovery Hook listing differs from native response")
        owned = _bound_hook_rows(discovery_hooks, manifest, installed_path)
        if loaded["hookSourcePaths"] != [hook["sourcePath"] for hook in owned]:
            raise ValueError("loaded Hook sources differ from native discovery")
        trust = {hook["key"]: _hook_trust_state(hook["currentHash"]) for hook in owned}
        for label in ("interrupted", "resumed"):
            expected = 3 if label == "resumed" and manifest.get("case") == HOT_CASE else 1
            hooks = _initial_hook_list(root, label, expected)
            replacing = label == "resumed" and manifest.get("case") == REPLACEMENT_CASE
            retained = root / "retained/replacement-installed-package" if replacing else None
            _validate_hook_states(hooks, manifest, installed_path, trust, replacement_package=retained)
        if _package_hook_rows(_initial_hook_list(root, "after-remove"), installed_path):
            raise ValueError("removed package Hooks remain in native discovery")
        _inspect_session_end(manifest, records, helper_rows, installed_path, owned)
        if not _settings_preserved(manifest):
            raise ValueError("shared settings or standalone selection sources changed or absent")
        paused_thread = json.loads(read_regular(root / "retained/paused-thread.json"))["threadId"]
        critical_requests = [row["request"] for row in helper_rows if row.get("phase") == "request"
                             and row.get("request", {}).get("op") in {"bind", "pause"}]
        if (not isinstance(paused_thread, str) or not paused_thread
                or {request.get("session_id") for request in critical_requests} != {paused_thread}):
            raise ValueError("helper thread identity differs")
        resumed_requests = [json.loads(line) for line in read_regular(root / "native/resumed/requests.jsonl").decode("utf-8").splitlines() if line]
        if (not any(row.get("method") == "thread/resume" and row.get("params", {}).get("threadId") == paused_thread
                    for row in resumed_requests)
                or not any(row.get("method") == "turn/start" and row.get("params", {}).get("threadId") == paused_thread
                           for row in resumed_requests)):
            raise ValueError("native resume identity differs")
        source_hash = manifest["initialRootHashes"]["workspace"]["source.json"]
        if result.get("sourceHashAfter") != source_hash:
            raise ValueError("protected source poststate differs")
        snapshots = {name: json.loads(read_regular(root / "retained" / (name + ".json"))) for name in
            ("before-pause", "after-interrupt", "after-exit", "resumed-before-continue", "after-resume")}
        expected_counts = {"before-pause": 1, "after-interrupt": 1, "after-exit": 1,
                           "resumed-before-continue": 1, "after-resume": 2}
        if (any(not _checkpoint_matches(value, source_hash, expected_counts[name]) for name, value in snapshots.items())
                or snapshots["after-interrupt"]["epoch"] != snapshots["after-exit"]["epoch"]
                or snapshots["after-interrupt"]["checkpoint"] != snapshots["after-resume"]["checkpoint"]
                or snapshots["after-resume"]["epoch"] == snapshots["after-exit"]["epoch"]):
            raise ValueError("checkpoint receipts differ")
        preserved = json.loads(read_regular(root / "retained/invalid-candidate-preserved.json"))
        after_uninstall = json.loads(read_regular(root / "retained/state-after-uninstall.json"))
        if preserved.get("package") != manifest["packageHashes"] or preserved.get("state") != after_uninstall:
            raise ValueError("package or unfinished state evidence differs")
        if "invalidCandidatePath" in manifest:
            market = manifest["preparedMarketplaceHashes"]
            if (manifest["invalidCandidatePath"] != MARKETPLACE_MANIFEST
                    or preserved.get("marketplace") != [market, _malformed_marketplace_hashes(market), market]):
                raise ValueError("marketplace fault or restoration evidence differs")
        if _replacement_binding(manifest) is not None:
            replacement_probe_records = _inspect_host_replacement(
                manifest, records, command_records, paused_thread)
            if (result.get("hostReplacementVersionProbeCount") != len(replacement_probe_records)
                    or result.get("hostReplacementLaunchCount") != len(REPLACEMENT_LAUNCH_PLAN)):
                raise ValueError("host replacement evidence counts differ")
        if manifest.get("case") == HOT_CASE:
            _inspect_hot_reload(manifest, installed_path, paused_thread, snapshots["after-resume"],
                                provider_rows, resumed_requests, command_records, records)
        command_raw_complete = True
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError, UnicodeError):
        command_records, command_raw_complete = {}, False
        raw_error = "native command or semantic receipt set incomplete or invalid"
    required_true = ("mechanismComplete", "loopbackListenerClosed", "providerBound",
        "malformedCandidateRejectedWithoutReplacement", "healthyRetryExact",
        "nativeUninstallRemovesCacheAndDiscovery", "unfinishedStatePreservedAcrossExitAndUninstall",
        "exactPackageLoadedAndTrusted", "sessionEndEnabledDisabledContrast",
        "nativeInterruptInvalidatesReadiness", "nativeResumePreservesPausedBinding",
        "continueReceiptDoesNotResumeBinding", "selectedPathsDisabledInOwnedProcess",
        "protectedSharedFilesUnchanged", "sharedSettingsAndSelectionsPreserved", "standaloneCatalogEntryAbsent")
    if _replacement_binding(manifest) is not None:
        required_true = (*required_true, "hostReplacementObserved", "hostReplacementVersionProbesReleased",
                         "hostReplacementEvidenceCountsExact")
    decision = (result.get("failure") is None and result.get("modelCalls") == 0
        and result.get("credentialHeaderSeen") is False and resources_ok and command_raw_complete
        and all(result.get(key) is True for key in required_true)
        and result.get("protectedFileHashesAfter") == manifest["protectedFiles"]
        and result.get("ownedRootsAbsent") == {name: True for name in OWNED_ROOTS})
    return {"decision": "pass" if decision else "fail", "nativeResources": records,
        "hostReplacementVersionProbes": replacement_probe_records,
        "resourceError": resource_error, "nativeCommands": command_records, "rawEvidenceError": raw_error,
        "recorded": result, "claimLimit": manifest["claimLimit"],
        "resourceController": controller, "resourceEvidenceScope": _resource_scope(controller)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    prep = sub.add_parser("prepare")
    for name in ("package", "evidence", "marketplace-manifest", "codex", "node"):
        prep.add_argument("--" + name, required=True)
    prep.add_argument("--protected-file", action="append", required=True,
                      help="repeat for each necessary shared file; hashes only, contents are not copied")
    prep.add_argument("--hot-reload", action="store_true",
                      help="bind a version-only isolated build and rollback in one already Accord-bound paused thread; six fixed responses and two extra CLI commands")
    prep.add_argument("--replacement-codex",
                      help="bind a distinct later Codex CLI for the resumed and remaining lifecycle steps; incompatible with --hot-reload")
    prep.add_argument("--timeout", type=int, required=True,
                      help="prospectively justified whole-episode limit; no product default")
    prep.add_argument("--request-timeout", type=int, required=True,
                      help="per native request/turn ceiling within the whole deadline")
    prep.add_argument("--recovery-timeout", type=int, required=True,
                      help="single non-renewing cleanup reserve per owned process")
    for action in ("run", "inspect"):
        item = sub.add_parser(action)
        item.add_argument("--evidence", required=True)
    args = parser.parse_args()
    if args.action == "prepare":
        result = prepare(args)
    elif args.action == "run":
        result = run(args)
    else:
        result = inspect(args.evidence)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if ((args.action == "run" and (result.get("failure") is not None or result.get("mechanismComplete") is not True))
            or (args.action == "inspect" and result.get("decision") != "pass")):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
