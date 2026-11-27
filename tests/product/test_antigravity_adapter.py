"""Check the workspace-portable Antigravity candidate's sources, links, and isolation."""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

from scripts import build_antigravity_plugin as builder


EXPECTED_SKILLS = (
    "deliver-demand-driven-outcome",
    "coordinate-capabilities",
    "maintain-task-continuity",
    "verify-and-close-outcome",
    "manage-plugin-lifecycle",
)


def parse_frontmatter(text):
    normalized = text.lstrip("\ufeff").replace("\r\n", "\n")
    match = re.match(r"\A---\n(.+?)\n---\n", normalized, re.DOTALL)
    if not match:
        return None
    fields = {}
    for line in match.group(1).splitlines():
        if ": " in line:
            key, val = line.split(": ", 1)
            fields[key.strip()] = val.strip()
    return fields


class AntigravityAdapterTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="accord-antigravity-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.build_root = self.root / "build"
        self.package = builder.build(self.build_root)

    def test_build_records_shared_sources_without_codex_package_contamination(self):
        source_metadata = json.loads((builder.ROOT / builder.METADATA_SOURCE).read_bytes())
        manifest = json.loads((self.package / "plugin.json").read_bytes())
        record = json.loads((self.build_root / "build.json").read_bytes())

        self.assertEqual(manifest["name"], builder.PACKAGE)
        self.assertEqual(manifest["displayName"], "YIYUAN Accord")
        self.assertEqual(manifest["version"], record["candidateVersion"])
        self.assertTrue(manifest["version"].startswith(source_metadata["version"] + "-"))
        for field in ("description", "author", "homepage", "repository", "license"):
            self.assertEqual(manifest[field], source_metadata[field])
        self.assertIn("antigravity", manifest["keywords"])
        self.assertTrue(manifest["suggestedPrompts"])

        self.assertEqual(record["hostAdapter"], "antigravity")
        self.assertFalse(any(path.startswith("plugins/yiyuan-accord-codex/") for path in record["sources"]))
        actual_files = {
            path.relative_to(self.package).as_posix(): sha256(path.read_bytes()).hexdigest()
            for path in self.package.rglob("*")
            if path.is_file()
        }
        self.assertEqual(len(actual_files), 13)
        self.assertEqual(record["packageFiles"], actual_files)

        for skill in ("coordinate-capabilities", "verify-and-close-outcome"):
            rel = f"skills/{skill}/SKILL.md"
            self.assertEqual(
                (self.package / rel).read_bytes(),
                (builder.ROOT / f"product/skill-sources/{skill}.md").read_bytes(),
            )
        for name in builder.FOUNDATION:
            self.assertEqual(
                (self.package / name).read_bytes(),
                (builder.ROOT / builder.SHARED_MEMBERS[name]).read_bytes(),
            )

    def test_all_packaged_skills_have_valid_frontmatter_closed_links_and_host_isolation(self):
        for skill in EXPECTED_SKILLS:
            skill_path = self.package / "skills" / skill / "SKILL.md"
            self.assertTrue(skill_path.is_file(), f"missing {skill_path}")
            text = skill_path.read_text(encoding="utf-8")
            fm = parse_frontmatter(text)
            self.assertIsNotNone(fm, f"missing frontmatter in {skill}")
            self.assertEqual(fm.get("name"), skill)
            self.assertTrue(fm.get("description"))
            self.assertNotIn("<!-- accord:", text)
            self.assertNotIn("<!-- /accord", text)
            self.assertNotIn("{{setup_mechanism}}", text)
            for forbidden in ("Settings → Hooks", "claude --plugin-dir", "read_task_input"):
                self.assertNotIn(forbidden, text)
            for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)\s]*)?\)", text):
                if target.startswith(("http://", "https://")):
                    continue
                resolved = (skill_path.parent / target).resolve()
                self.assertTrue(resolved.is_file(), f"broken relative link {target} in {skill}")
                self.assertTrue(resolved.is_relative_to(self.package.resolve()))

        continuity = (self.package / builder.CONTINUITY_SKILL).read_text(encoding="utf-8")
        self.assertIn("server restart", continuity)
        self.assertIn("Class B", continuity)
        self.assertIn("A lost connection does not establish whether an operation stopped or succeeded.", continuity)

    def test_standalone_plugin_dir_matches_build_and_refuses_overwrite(self):
        standalone = self.root / ".agents/plugins/yiyuan-accord-antigravity"
        done = subprocess.run(
            [sys.executable, "-B", str(Path(builder.__file__)), "--plugin-dir", str(standalone)],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(0, done.returncode, done.stderr)
        expected = {
            p.relative_to(self.package).as_posix(): p.read_bytes()
            for p in self.package.rglob("*")
            if p.is_file()
        }
        actual = {
            p.relative_to(standalone).as_posix(): p.read_bytes()
            for p in standalone.rglob("*")
            if p.is_file()
        }
        self.assertEqual(expected, actual)
        with self.assertRaises(FileExistsError):
            builder.build_plugin_dir(standalone)
        with self.assertRaises(FileExistsError):
            builder.build(self.build_root)

    def test_native_entry_rule_is_lightweight_plain_markdown_and_references_packaged_skills(self):
        rule_path = self.package / builder.ENTRY_RULE
        self.assertTrue(rule_path.is_file(), f"missing {rule_path}")
        raw = rule_path.read_bytes()
        self.assertLessEqual(len(raw), 1800)
        text = raw.decode("utf-8")
        self.assertFalse(text.lstrip("\ufeff").startswith("---\n"))
        for skill in EXPECTED_SKILLS:
            rel = f"skills/{skill}/SKILL.md"
            self.assertIn(rel, text)
            self.assertTrue((self.package / rel).is_file(), f"missing referenced skill {rel}")
        for forbidden in ("Settings → Hooks", "claude --plugin-dir", "read_task_input"):
            self.assertNotIn(forbidden, text)


if __name__ == "__main__":
    unittest.main()
