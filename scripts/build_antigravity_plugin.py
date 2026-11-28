"""Build a self-contained Google Antigravity plugin from shared Accord sources."""

import argparse
from hashlib import sha256
import json
from os.path import samestat
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory


if __package__:
    from .accord_skill_sources import ENTRY, ENTRY_SOURCE, compose_entry
else:
    from accord_skill_sources import ENTRY, ENTRY_SOURCE, compose_entry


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
Reuse the meta-guidance already present in your rules or load the bundled
[English translation](references/meta-guidance.md) and [Chinese source](references/meta-guidance.zh-CN.md)
within Antigravity's instruction hierarchy and the user's effective permission preset.
Use native tools (`read_file`, `grep_search`, `invoke_subagent`, `run_workflow`, Orchestrator)
directly when authorized; respect user-only (`disable-model-invocation: true`) Skills and personal settings."""

NATIVE_CAPABILITIES = """# Google Antigravity capabilities

Use Antigravity's native tools, workspace `.agents/plugins/` and `.agents/skills/`,
built-in subagents (`research`, `browser`), `invoke_subagent`, `run_workflow`,
`search_marketplace`, and the Orchestrator/Executor model controls when authorized.

Respect `disable-model-invocation: true` boundaries on third-party Skills and keep
personal permissions (`Default`, `Auto`, `Request Review`, or `Turbo`), trusted folders,
and `~/.gemini/config/config.json` user-owned.

For delegation or subagent selection, align model and context choices with what the active
entry (CLI, Desktop App, or IDE ACP) actually exposes, and verify concrete file/command
consequences rather than inferring success from subagent completion alone.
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

Accord coordinates authorized outcomes through Antigravity's native capabilities while preserving user-owned permissions, settings, and global rules.

- **Low-risk simple tasks:** Stay lightweight; do not read extra files when no consequential risk applies.
- **Load shared Skill text on demand** via `read_file` (using the exact `yiyuan-accord-antigravity` path listed under `<skills>`, i.e. `.agents/plugins/yiyuan-accord-antigravity/skills/<name>/SKILL.md` for workspace installs or `~/.gemini/config/plugins/yiyuan-accord-antigravity/skills/<name>/SKILL.md` for user installs) before finalizing decisions when a task involves:
  - Release readiness, completion claims, evidence review, or cleanup: `skills/verify-and-close-outcome/SKILL.md`
  - Plugin installation, upgrade, cache/catalog changes, reload, rollback, or config toggles: `skills/manage-plugin-lifecycle/SKILL.md`
  - Interruption recovery, `CHECKPOINT` boundaries, server restart, or unknown side effects: `skills/maintain-task-continuity/SKILL.md`
  - Multi-step task coordination or capability/subagent selection: `skills/deliver-demand-driven-outcome/SKILL.md` and `skills/coordinate-capabilities/SKILL.md`
- **Host boundaries:** Respect `disable-model-invocation: true` Skills; never hand-edit `~/.gemini/config/config.json` while Desktop Language Server holds the lock; verify actual post-state rather than inferring readiness from exit codes or metadata alone.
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
    if not isinstance(version, str) or not re.fullmatch(
        r"[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9.-]+)?", version
    ):
        raise ValueError("Expected a current Accord version")

    manifest = {
        "name": PACKAGE,
        "displayName": "YIYUAN Accord",
        "version": f"{version}-antigravity-dev.1",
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


def restore_staged_entry(output, staging, entry, written):
    """Restore an untouched published entry back to staging, preserving concurrent external writes."""
    files = {
        Path(name): data
        for name, data in written.items()
        if name == entry or name.startswith(entry + "/")
    }
    members = set(files)
    members.update(parent for name in files for parent in name.parents if parent.parts)
    for relative in sorted(members, key=lambda name: len(name.parts)):
        path = output / relative
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise OSError(f"Build output changed at {path}")
        if relative in files:
            data = files[relative]
            unchanged = (
                stat.S_ISREG(info.st_mode)
                and info.st_size == len(data)
                and path.read_bytes() == data
            )
        else:
            children = {output / name for name in members if name.parent == relative}
            unchanged = stat.S_ISDIR(info.st_mode) and set(path.iterdir()) == children
        if not unchanged:
            raise OSError(f"Build output changed at {path}")
    (output / entry).rename(staging / entry)


def _stage_and_publish(destination_root, entries, publish_order):
    top_names = list(publish_order)
    if set(top_names) != {Path(name).parts[0] for name in entries} or len(top_names) != len(
        set(top_names)
    ):
        raise ValueError("Publish order must cover every top-level entry once")
    if destination_root.exists() or destination_root.is_symlink():
        raise FileExistsError(destination_root)
    destination_root.parent.mkdir(parents=True, exist_ok=True)
    destination_root.mkdir()
    owned_output = destination_root.lstat()
    try:
        with TemporaryDirectory(prefix=".build-", dir=destination_root) as temporary:
            staging = Path(temporary)
            for name, data in entries.items():
                target = staging / name
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.write_bytes(data) != len(data):
                    raise OSError(f"Short write at {target}")
            published = []
            try:
                for name in top_names:
                    dest = destination_root / name
                    if dest.exists() or dest.is_symlink():
                        raise FileExistsError(dest)
                    (staging / name).rename(dest)
                    published.append(name)
            except OSError:
                if not samestat(owned_output, destination_root.lstat()):
                    raise OSError("Build output directory was replaced")
                for name in reversed(published):
                    restore_staged_entry(destination_root, staging, name, entries)
                raise
    except OSError as error:
        try:
            if samestat(owned_output, destination_root.lstat()):
                destination_root.rmdir()
            else:
                raise OSError("Build output directory was replaced")
        except OSError:
            raise OSError(f"Build failed with output remaining at {destination_root}: {error}") from error
        raise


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
    _stage_and_publish(output, written, ("build.json", "plugins"))
    return output / "plugins" / PACKAGE


def build_plugin_dir(plugin_dir):
    """Write a standalone self-contained Antigravity plugin directory."""
    plugin_dir = Path(plugin_dir).absolute()
    if plugin_dir.exists() or plugin_dir.is_symlink():
        raise FileExistsError(plugin_dir)
    _, _, _, files = build_package_files()
    # Publish plugin.json last so workspace discovery never observes a half-populated package.
    _stage_and_publish(
        plugin_dir,
        files,
        ("LICENSE", "NOTICE", "README.md", "rules", "skills", "plugin.json"),
    )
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
