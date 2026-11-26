"""Build a self-contained, session-scoped Pi extension for ordinary tasks."""

import argparse
import json
from pathlib import Path

if __package__:
    from .accord_skill_sources import ENTRY_SOURCE, FOUNDATION_SOURCE, compose_entry, write_new_projection
else:
    from accord_skill_sources import ENTRY_SOURCE, FOUNDATION_SOURCE, compose_entry, write_new_projection


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = "plugins/yiyuan-accord-pi/extension.mjs"


def build(output):
    _, sections = compose_entry((ROOT / ENTRY_SOURCE).read_bytes(), host_intro="")
    foundation = (ROOT / FOUNDATION_SOURCE).read_text(encoding="utf-8").strip()
    if not foundation:
        raise ValueError("The bundled meta-guidance is empty")
    parts = [foundation, *(sections[name] for name in ("scope", "action", "verification"))]
    template = (ROOT / TEMPLATE).read_text(encoding="utf-8")
    slot = "/* compiled guidance */ null"
    if template.count(slot) != 1:
        raise ValueError("Expected one guidance slot in the Pi extension")
    if output.suffix != ".mjs":
        raise ValueError("Use a new .mjs file for the native Pi extension")
    write_new_projection(output, template.replace(slot, json.dumps(parts)).encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="A new .mjs file for pi -e")
    args = parser.parse_args()
    try:
        build(args.output)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
