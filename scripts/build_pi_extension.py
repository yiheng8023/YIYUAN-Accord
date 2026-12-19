"""Build a self-contained, session-scoped Pi extension for ordinary tasks."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path

if __package__:
    from .accord_skill_sources import ENTRY_SOURCE, FOUNDATION_SOURCE, compose_entry, write_new_projection
else:
    from accord_skill_sources import ENTRY_SOURCE, FOUNDATION_SOURCE, compose_entry, write_new_projection


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = "plugins/yiyuan-accord-pi/extension.mjs"

NATIVE_CAPABILITIES = """## Coordinate in the active Pi session

Use active tools and enabled Skills. Check `.pi/skills/` and `.agents/skills/`
in trusted projects. RPC `get_commands` can lag edits. After a relevant change
or resume, check the chosen Skill's current policy, text and needed files at
its source. Leave user-only Skills to the user. For other explicit Skills,
use `/skill:name` only with user delegation and permission from both Pi and the author.
Try enabled alternatives and report gaps.

Use `/resume` or `--session <path|id>` to resume saved work. For an independent
successor, preserve the task scope, pauses, and unsettled effects. Verify the
current writer and the successor's first useful result before releasing
responsibility.
"""


def build(output):
    _, sections = compose_entry((ROOT / ENTRY_SOURCE).read_bytes(), host_intro="")
    foundation = (ROOT / FOUNDATION_SOURCE).read_text(encoding="utf-8").strip()
    if not foundation:
        raise ValueError("The bundled meta-guidance is empty")
    parts = [foundation, *(sections[name] for name in ("scope", "action", "verification")),
             NATIVE_CAPABILITIES.strip()]
    template = (ROOT / TEMPLATE).read_text(encoding="utf-8")
    slot = "/* compiled guidance */ null"
    if template.count(slot) != 1:
        raise ValueError("Expected one guidance slot in the Pi extension")
    if output.suffix != ".mjs":
        raise ValueError("Use a new .mjs file for the native Pi extension")
    data = template.replace(slot, json.dumps(parts)).encode("utf-8")
    write_new_projection(output, data)
    try:
        with output.open("rb") as file:
            if file.read(len(data) + 1) != data:
                raise ValueError(f"Created {output} but its contents changed. Do not share it.")
    except OSError as error:
        raise OSError(f"Created {output} but could not verify it: {error}") from error
    return sha256(data).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", required=True, type=Path,
        help="Create a new .mjs file for pi -e in an existing folder you may write to",
    )
    args = parser.parse_args()
    try:
        digest = build(args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    receipt = json.dumps({
        "file": args.output.name,
        "sha256": digest,
        "recipient": ("Ask your local agent to check for an existing copy of Accord in Pi "
                      "and help you try this attachment once without changing your settings."),
    }).encode("ascii") + b"\n"
    # Report a lost receipt here, before buffered stdout can fail at shutdown.
    try:
        if os.write(1, receipt) != len(receipt):
            raise OSError("Incomplete receipt")
    except OSError as error:
        parser.exit(1, f"Created and verified {args.output} (SHA-256 {digest}). "
                       f"Check the file before retrying. Receipt failed: {error}\n")
