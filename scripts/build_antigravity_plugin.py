"""Build a self-contained Google Antigravity plugin from shared Accord sources."""

import argparse
from hashlib import sha256
import json
from pathlib import Path


if __package__:
    from .accord_skill_sources import ENTRY, ENTRY_SOURCE, compose_entry, preview_version, write_new_package_directory
else:
    from accord_skill_sources import ENTRY, ENTRY_SOURCE, compose_entry, preview_version, write_new_package_directory


ROOT = Path(__file__).resolve().parents[1]
METADATA_SOURCE = "product/plugin-metadata.json"
PACKAGE = "yiyuan-accord-antigravity"
ENTRY_RULE = "rules/AGENTS.md"
LIFECYCLE_SKILL = "skills/manage-plugin-lifecycle/SKILL.md"
CONTINUITY_SKILL = "skills/maintain-task-continuity/SKILL.md"
LIFECYCLE_SOURCE = "product/skill-sources/manage-plugin-lifecycle.md"
SKILLS = (
    "coordinate-capabilities",
    "maintain-task-continuity",
    "verify-and-close-outcome",
)
FOUNDATION = (
    f"skills/{ENTRY}/references/meta-guidance.md",
    f"skills/{ENTRY}/references/meta-guidance.zh-CN.md",
)
SHARED_MEMBERS = {
    **{f"skills/{name}/SKILL.md": f"product/skill-sources/{name}.md" for name in SKILLS},
    **{name: f"product/skill-sources/{Path(name).name}" for name in FOUNDATION},
}

ANTIGRAVITY_ENTRY = """Antigravity discovers workspace and user plugins from `.agents/plugins/` and `~/.gemini/config/plugins/`.
Reuse the [canonical English guidance](references/meta-guidance.md) if
already present in your rules. Otherwise read it before applying these duties.
Use the [Chinese translation](references/meta-guidance.zh-CN.md) on request.
Apply the guidance within Antigravity's instruction hierarchy and the user's effective permission preset.
Use native tools (`read_file`, `grep_search`, `invoke_subagent`, `run_workflow`, Orchestrator)
directly when authorized; respect user-only (`disable-model-invocation: true`) Skills and personal settings."""

NATIVE_CAPABILITIES = """# Google Antigravity capabilities

Use Antigravity's native tools, workspace `.agents/plugins/`, `.agents/skills/`,
built-in subagents (`research`, `browser`), `invoke_subagent`, `run_workflow`,
`search_marketplace`, and Orchestrator/Executor controls when authorized.

Respect `disable-model-invocation: true` Skills and keep personal permissions
(`Default`, `Auto`, `Request Review`, `Turbo`), trusted folders, and `~/.gemini/config/config.json`
user-owned. When a capability is missing, check workspace `.agents/skills/`, `.agents/plugins/`,
active tools/MCP, or `search_marketplace` without silently installing or editing user settings;
fall back to available host tools or report the gap explicitly.

For delegated or one-shot turns, match what the active entry (CLI, Desktop App, or IDE ACP) exposes: only skip optional extra reads on low-risk tasks when available material already supports the result, and never skip required evidence review, release readiness, completion checks, or recovery just because no file is edited. For ordinary local edits or evidence checks where named files already confirm the effect or a blocker, prefer native read/edit tools without bypassing host permissions or running unapproved shell directory scans (state any unchecked scope explicitly); reading text cannot replace required byte digests. Deliver supported results in the same turn rather than status-only replies, and never report empty replies, permission-blocked aborts with no result, or an unverified outcome as complete (if asked only to launch a background job, verifying the launch satisfies that request while keeping execution results separate).

## Transfer responsibility

Before transferring write responsibility to a successor subagent or workflow, inspect
active conversation, subagent (`manage_subagents`), and background task (`manage_task`)
handles when exposed by the active entry to confirm the current owner and verify prior
writes have stopped. Dispatch the bounded handoff (`invoke_subagent`, `send_message`, or
`run_workflow`) with explicit scope and frozen inputs, verify the successor's concrete
workspace/output effects before releasing responsibility, and check cross-exit resumption
separately.
"""

ANTIGRAVITY_CONTINUITY = """## Restore the current task

Use Antigravity's native conversation, `CHECKPOINT` compaction boundaries, and workspace
state for the same task. Match the active workspace, rules, and permission boundaries before
reusing earlier findings. Preserve the current goal, user instructions, pauses, verified
results, and unresolved effects.

Treat `CHECKPOINT` compaction boundaries, background items remaining `RUNNING` in
transcripts, or missing completion receipts as ambiguous rather than proof that the original
writer has stopped: the underlying process or operation may still be active in flight. Even a
host `server restart` termination notice does not by itself prove that external downstream
processes have exited or that downstream side effects never occurred. Keep execution and
effect status as in-flight or unknown until both writer termination / sole-writer status and
actual target state (such as filesystem content/hashes or Git refs and objects) are verified
via idempotent read-only checks; do not replay, mutate, or clean up conflicting targets while
an earlier writer may still be active.

Class A read-only calls may proceed without blocking on unknown-effect entries; reconcile
Class B observable local or remote targets only after confirming the prior writer is no longer
active and reading back actual target state; hold Class C non-idempotent external writes with
narrow target-scoped locks while independent safe work continues.

For cross-entry reuse across `agy` CLI, Desktop App, and VS Code ACP (`agy acp`), reuse core
evidence only when execution backend and permissions match, and verify entry-specific adoption,
approval, sandbox, or recovery behavior separately.

"""

ANTIGRAVITY_LIFECYCLE = """
## Antigravity entry conditions

Use project-local `.agents/plugins/` for isolated workspace verification, or `~/.gemini/config/plugins/`
and the Agent Marketplace for persistent user-level setups within user authority.

Validate plugin directories with `agy plugin validate <path> --strict --json` before relying
on them. Manage Desktop plugin toggles through the UI Customizations view rather than hand-editing
`~/.gemini/config/config.json` while the Desktop Language Server holds the file lock.

Verify actual plugin loading, Skill discovery, permission preset compatibility, and post-state
after installation, reload, or removal. Do not overwrite user-owned MCP servers, hooks, or rules.
"""

ANTIGRAVITY_ENTRY_RULE = """# YIYUAN Accord — Antigravity Entry Guidance

Accord uses Antigravity native capabilities while preserving user settings and permissions.

- **Lightweight & one-shot delivery:** Skip optional reads only on low-risk tasks when available text suffices; never skip checks for release readiness, completion, evidence review, or recovery because no file is edited. Use native read/edit tools when named files confirm the effect or block, without bypassing permissions or running unapproved shell scans (note unchecked scope instead); reading text cannot replace required byte digests. Deliver supported results in-turn, never reporting empty replies, blocked aborts, or unverified outcomes as complete (launch-only requests complete on verifying launch, keeping execution results separate).
- **Read shared Skill via `read_file`** (exact `yiyuan-accord-antigravity` path under `<skills>`) before deciding on:
  - Release readiness, completion claims, evidence review, or cleanup: `skills/verify-and-close-outcome/SKILL.md`
  - Plugin install, upgrade, reload, rollback, or toggles: `skills/manage-plugin-lifecycle/SKILL.md`
  - Interruption recovery, `CHECKPOINT`, server restart, or unknown effects: `skills/maintain-task-continuity/SKILL.md`
  - Multi-step coordination or capability/subagent choice: `skills/deliver-demand-driven-outcome/SKILL.md`, `skills/coordinate-capabilities/SKILL.md`
- **Host boundaries:** Respect `disable-model-invocation: true`; never edit `~/.gemini/config/config.json` under Desktop lock; verify post-state rather than exit codes.

When the conversation supplies everything needed for a draft or a to-do list, give it in the reply. Use storage only when requested or needed, and say where the result actually exists.

When passing work on, keep each action and deadline with its stated owner unless the user reassigns it. Treat permission to act as a separate question. Leave unanswered questions open without turning them into new duties or prerequisites.
"""


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def split_guidance(data, heading):
    text = data.decode("utf-8").replace("\r\n", "\n")
    if text.count("\n" + heading) != 1:
        raise ValueError(f"Current Skill structure changed around {heading}")
    return text.split("\n" + heading, 1)


def compose_lifecycle(common, setup_mechanism, host_guidance):
    placeholder = b"{{setup_mechanism}}"
    if common.count(placeholder) != 1:
        raise ValueError("Expected one setup mechanism in the shared lifecycle Skill source")
    shared = common.replace(b"\r\n", b"\n").replace(placeholder, setup_mechanism)
    appendix = host_guidance.replace(b"\r\n", b"\n")
    return shared.rstrip() + b"\n\n" + appendix.lstrip()


def build_package_files():
    """Render the Antigravity plugin members and collect their source digests."""
    source_paths = [
        "scripts/build_antigravity_plugin.py",
        "scripts/accord_skill_sources.py",
        METADATA_SOURCE,
        ENTRY_SOURCE,
        LIFECYCLE_SOURCE,
        "LICENSE",
        "NOTICE",
        *SHARED_MEMBERS.values(),
    ]
    sources = {name: (ROOT / name).read_bytes() for name in source_paths}
    metadata = json.loads(sources[METADATA_SOURCE])
    version = metadata["version"]
    manifest = {
        "name": PACKAGE,
        "displayName": "YIYUAN Accord",
        "version": preview_version(version, "antigravity-dev.1"),
        "description": metadata["description"],
        "author": metadata["author"],
        "homepage": metadata["homepage"],
        "repository": metadata["repository"],
        "license": metadata["license"],
        "keywords": [*metadata["keywords"], "antigravity"],
        "suggestedPrompts": [
            "Review open workspace evidence and verify whether release readiness criteria are met",
            "Coordinate capabilities for a multi-step engineering review while preserving user permissions",
            "Reconcile unfinished work and unknown effects after an interruption or checkpoint boundary",
        ],
    }

    files = {
        "plugin.json": json_bytes(manifest),
        "LICENSE": sources["LICENSE"],
        "NOTICE": sources["NOTICE"],
        "README.md": (
            "# YIYUAN Accord for Google Antigravity\n\n"
            f"This workspace-portable Antigravity candidate packages Accord {version} guidance "
            "(5 shared Skills plus a lightweight plain-Markdown `rules/AGENTS.md` entry rule with "
            "zero blocking hooks or Node.js subprocesses) from the shared `product/skill-sources/` inputs.\n\n"
            "Place this directory under `.agents/plugins/yiyuan-accord-antigravity/` for isolated "
            "project-level discovery, validate it with `agy plugin validate <dir> --strict --json`, "
            "and preserve user-owned global rules, settings, and personal permissions.\n"
        ).encode("utf-8"),
        ENTRY_RULE: ANTIGRAVITY_ENTRY_RULE.encode("utf-8"),
    }
    for name, source in SHARED_MEMBERS.items():
        files[name] = sources[source]

    entry = f"skills/{ENTRY}/SKILL.md"
    files[entry], _ = compose_entry(sources[ENTRY_SOURCE], ANTIGRAVITY_ENTRY)
    files["skills/coordinate-capabilities/references/native-capabilities.md"] = (
        NATIVE_CAPABILITIES.encode("utf-8")
    )

    head, interruptions = split_guidance(
        files[CONTINUITY_SKILL], "## Interruptions and changed surroundings"
    )
    files[CONTINUITY_SKILL] = (
        head
        + "\n\n"
        + ANTIGRAVITY_CONTINUITY
        + "## Interruptions and changed surroundings"
        + interruptions.rstrip()
        + "\n"
    ).encode("utf-8")
    files[LIFECYCLE_SKILL] = compose_lifecycle(
        sources[LIFECYCLE_SOURCE],
        b"Antigravity's native plugin loader or agy plugin",
        ANTIGRAVITY_LIFECYCLE.encode("utf-8"),
    )
    return metadata, manifest, sources, files


def build(output):
    """Write a new build output directory containing build.json and the Antigravity plugin."""
    output = Path(output).absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    metadata, manifest, sources, files = build_package_files()
    written = {
        **{f"plugins/{PACKAGE}/{name}": data for name, data in files.items()},
        "build.json": json_bytes({
            "accordSourceVersion": metadata["version"],
            "candidateVersion": manifest["version"],
            "hostAdapter": "antigravity",
            "sources": {name: sha256(data).hexdigest() for name, data in sources.items()},
            "packageFiles": {name: sha256(data).hexdigest() for name, data in files.items()},
        }),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    write_new_package_directory(output, written)
    return output / "plugins" / PACKAGE


def build_plugin_dir(plugin_dir):
    """Write a standalone self-contained Antigravity plugin directory."""
    plugin_dir = Path(plugin_dir).absolute()
    if plugin_dir.exists() or plugin_dir.is_symlink():
        raise FileExistsError(plugin_dir)
    _, _, _, files = build_package_files()
    plugin_dir.parent.mkdir(parents=True, exist_ok=True)
    write_new_package_directory(plugin_dir, files)
    return plugin_dir


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    destination = parser.add_mutually_exclusive_group(required=True)
    destination.add_argument("--output", type=Path, help="A new output directory for build.json and plugins/")
    destination.add_argument("--plugin-dir", type=Path, help="A new standalone Antigravity plugin directory")
    args = parser.parse_args()
    try:
        target = build_plugin_dir(args.plugin_dir) if args.plugin_dir is not None else build(args.output)
        print(target)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
