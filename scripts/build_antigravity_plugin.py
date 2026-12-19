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

ANTIGRAVITY_DELIVERY_RULE = (
    "Skip optional reads only on low-risk evidenced tasks; keep release/completion/evidence/recovery "
    "checks without edits. Use native file tools on named files; skip optional `run_command` when "
    "files suffice or commands are blocked, never pair it with edits, keeping needed authorized "
    "command checks. Report missing required sources without guessing or editing targets (creating "
    "a requested new file is fine). In print mode, never run commands or delegate to list unapproved; "
    "without a listing tool, state missing evidence. Never bypass permissions; verify digests from "
    "bytes. Match requested brevity without boilerplate. Deliver supported results now "
    "(empty/blocked/unverified fails); report execution separately; verified launch suffices for "
    "launch-only asks."
)

NATIVE_CAPABILITIES = f"""# Google Antigravity capabilities

Use Antigravity's native tools, workspace `.agents/plugins/`, `.agents/skills/`,
built-in subagents (`research`, `browser`), `invoke_subagent`, `run_workflow`,
`search_marketplace`, and Orchestrator/Executor controls when authorized.

Keep supported explicit Skill invocation (such as host-expanded `/<name>`) distinct from
sending literal `/<name>` text to a subagent (`invoke_subagent` does not establish expansion);
never auto-invoke or read hidden `disable-model-invocation: true` bodies, leave unlisted skills
unknown without widening search, and honor disabled items, author bans, and user exclusions. Keep personal permissions (Desktop presets: `Request Review`, `Auto`, `Turbo` — with `Default`
merged into `Request Review` in v2.39.0; CLI `--mode`: `auto`, `accept-edits`, `plan`, and
`toolPermission`: `request-review`, `proceed-in-sandbox`, `always-proceed`, `strict`), trusted
folders, and `~/.gemini/config/config.json` user-owned. When a capability is missing, check workspace `.agents/skills/`, `.agents/plugins/`,
CLI overrides (`~/.gemini/skills/`, `~/.gemini/antigravity-cli/skills/`), active tools/MCP, or
`search_marketplace` without silently installing, claiming `/<name>` works unless verified, or
editing user settings; fall back to available host tools or report the gap explicitly.

Treat the official VS Code extension's per-window managed `agy` service separately from
editors running `agy acp`, and verify permissions, adoption, recovery, and resource ownership
on the active entry (`agy` CLI, Desktop App, official VS Code extension, or `agy acp` editor).
For delegated or one-shot turns, match what the active entry exposes. {ANTIGRAVITY_DELIVERY_RULE}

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

Separate the official VS Code extension's per-window managed `agy` service from editors using
`agy acp`. Across `agy` CLI, Desktop App, official VS Code extension, and `agy acp` editors,
reuse core evidence only when execution backend and permissions match, and verify permissions,
adoption, approval, sandbox, recovery, and owned process/resource boundaries on the active entry
(do not treat a window-hosted extension service as task-owned residue).

"""

ANTIGRAVITY_LIFECYCLE = """
## Antigravity entry conditions

Project `.agents/plugins/` alone does not guarantee isolation; check active source when a same-name
install exists. Use `~/.gemini/config/plugins/` or Marketplace within user authority.

Validate with `agy plugin validate <path> --strict --json`. Toggle Desktop plugins in UI
Customizations instead of editing `~/.gemini/config/config.json`. On Windows in-use replace locks,
stop overwriting; exit Desktop and Language Server normally before checks, install, or rollback.

Verify loading, Skill discovery, preset fit, and post-state; keep user MCP, hooks, and rules.
"""

ANTIGRAVITY_ENTRY_RULE = f"""# YIYUAN Accord — Antigravity

- **Lightweight & one-shot delivery:** {ANTIGRAVITY_DELIVERY_RULE}
- **Skills (`read_file`):**
  - Release/completion/evidence/cleanup: `skills/verify-and-close-outcome/SKILL.md`
  - Plugin lifecycle, cache/catalog changes, or host upgrades: `skills/manage-plugin-lifecycle/SKILL.md`
  - Interruption, `CHECKPOINT`, server restart, or unknown effects: `skills/maintain-task-continuity/SKILL.md`
  - Coordination/capability/subagent: `skills/deliver-demand-driven-outcome/SKILL.md`, `skills/coordinate-capabilities/SKILL.md`
- **Host boundaries:** Allow host-expanded `/<name>`; never auto-invoke or bypass-read hidden `disable-model-invocation: true` skills; leave unlisted unknown (no extra search); honor bans/exclusions; keep `config.json` user-owned; verify state, not exit codes.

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


RENDERERS = ("scripts/build_antigravity_plugin.py", "scripts/accord_skill_sources.py")
SOURCE_PATHS = (*RENDERERS, METADATA_SOURCE, ENTRY_SOURCE, LIFECYCLE_SOURCE,
                "LICENSE", "NOTICE", *SHARED_MEMBERS.values())


def build_package_files(sources=None, *, delivery=False):
    """Render from one source set. Never run a renderer supplied by a Git revision."""
    if sources is None:
        sources = {name: (ROOT / name).read_bytes() for name in SOURCE_PATHS}
    elif (sources.keys() != set(SOURCE_PATHS)
          or any(sources[name] != (ROOT / name).read_bytes() for name in RENDERERS)):
        raise ValueError("Antigravity package inputs or renderer differ from the reviewed build")
    metadata = json.loads(sources[METADATA_SOURCE])
    version = metadata["version"]
    preview = preview_version(version, "antigravity-dev.1")
    manifest = {
        "name": PACKAGE,
        "displayName": "YIYUAN Accord",
        "version": version if delivery else preview,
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
            f"This workspace-portable Antigravity {'plugin' if delivery else 'candidate'} packages Accord {version} guidance "
            "(5 shared Skills plus a lightweight `rules/AGENTS.md` entry rule, zero blocking hooks "
            "or Node.js subprocesses) from shared `product/skill-sources/`.\n\n"
            "Use `.agents/plugins/yiyuan-accord-antigravity/` for project discovery (alone it does "
            "not guarantee isolation; verify active source with same-name installs), run "
            "`agy plugin validate <dir> --strict --json`, and preserve user rules and permissions.\n"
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


def delivery_projection(version, digest):
    """Describe the rule and Skills consumed by the native loader."""
    prefix = f"plugins/{PACKAGE}/"
    return {
        "id": "antigravity", "packageId": PACKAGE, "packageVersion": version,
        "packageSha256": digest, "manifest": prefix + "plugin.json",
        "contract": prefix + ENTRY_RULE, "skill": f"{prefix}skills/{ENTRY}/SKILL.md",
        "legalFiles": [prefix + name for name in ("LICENSE", "NOTICE")],
        "metadataFiles": [prefix + "README.md"], "mechanismFiles": [],
        "referenceFiles": [prefix + name for name in (
            *FOUNDATION, "skills/coordinate-capabilities/references/native-capabilities.md")],
        "supportingSkills": [f"{prefix}skills/{name}/SKILL.md" for name in (*SKILLS, "manage-plugin-lifecycle")],
        "maxSkillBytes": 10500,
    }


def build(output, *, delivery=False):
    """Write a new build output directory containing build.json and the Antigravity plugin."""
    output = Path(output).absolute()
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    if delivery:
        if not __package__:
            raise ValueError("For delivery, run python -m scripts.build_antigravity_plugin from the repository")
        from yiyuan_accord.development import read_delivery_package
        subject, package = read_delivery_package(ROOT, "antigravity")
        files = {name.removeprefix(f"plugins/{PACKAGE}/"): data for name, data in package["files"].items()}
        manifest = json.loads(files["plugin.json"])
        provenance = {"subject": subject, "packageSha256": package["sha256"],
                      "sources": package["sources"], "accordSourceVersion": manifest["version"]}
    else:
        metadata, manifest, sources, files = build_package_files()
        provenance = {"accordSourceVersion": metadata["version"],
                      "sources": {name: sha256(data).hexdigest() for name, data in sources.items()}}
    written = {
        **{f"plugins/{PACKAGE}/{name}": data for name, data in files.items()},
        "build.json": json_bytes({
            **provenance,
            "candidateVersion": manifest["version"],
            "hostAdapter": "antigravity",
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
    parser.add_argument("--delivery", action="store_true", help="Build the declared HEAD package with --output")
    args = parser.parse_args()
    if args.delivery and args.plugin_dir is not None:
        parser.error("--delivery requires --output to retain build.json")
    try:
        target = (build_plugin_dir(args.plugin_dir) if args.plugin_dir is not None
                  else build(args.output, delivery=args.delivery))
        print(target)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
