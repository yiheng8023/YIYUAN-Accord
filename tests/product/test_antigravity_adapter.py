"""Check the workspace-portable Antigravity candidate's sources, links, and isolation."""

from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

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
        self.assertNotIn("proof of execution cessation", continuity)
        self.assertIn("in-flight", continuity)
        self.assertIn("may still be active", continuity)
        self.assertIn("writer termination", continuity)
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

    def test_manifest_is_published_only_after_rule_and_all_skills_are_in_place(self):
        standalone = self.root / "ordered-plugin"
        rename = Path.rename
        observed_before_manifest = {}

        def observe_plugin_dir_rename(source, target):
            target_path = Path(target)
            if target_path == standalone / "plugin.json":
                observed_before_manifest["manifest_exists"] = target_path.exists()
                observed_before_manifest["rule_exists"] = (standalone / builder.ENTRY_RULE).is_file()
                observed_before_manifest["skills_count"] = sum(
                    1
                    for skill in EXPECTED_SKILLS
                    if (standalone / "skills" / skill / "SKILL.md").is_file()
                )
            return rename(source, target)

        with patch.object(Path, "rename", observe_plugin_dir_rename):
            builder.build_plugin_dir(standalone)

        self.assertEqual(
            observed_before_manifest,
            {"manifest_exists": False, "rule_exists": True, "skills_count": len(EXPECTED_SKILLS)},
        )

        atomic_build = self.root / "ordered-build"
        observed_build = {}

        def observe_build_rename(source, target):
            target_path = Path(target)
            if target_path == atomic_build / "plugins":
                staged_pkg = Path(source) / builder.PACKAGE
                observed_build["rule_staged"] = (staged_pkg / builder.ENTRY_RULE).is_file()
                observed_build["skills_staged"] = sum(
                    1
                    for skill in EXPECTED_SKILLS
                    if (staged_pkg / "skills" / skill / "SKILL.md").is_file()
                )
                observed_build["dest_manifest_exists"] = (
                    atomic_build / "plugins" / builder.PACKAGE / "plugin.json"
                ).exists()
            return rename(source, target)

        with patch.object(Path, "rename", observe_build_rename):
            builder.build(atomic_build)

        self.assertEqual(
            observed_build,
            {"rule_staged": True, "skills_staged": len(EXPECTED_SKILLS), "dest_manifest_exists": False},
        )

    def test_failed_member_write_publishes_no_manifest_and_allows_retry(self):
        standalone = self.root / "failed-member-write"
        write_bytes = Path.write_bytes

        def fail_member(path, data):
            if path.name == "NOTICE":
                self.assertFalse((standalone / "plugin.json").exists())
                raise OSError("simulated member write failure")
            return write_bytes(path, data)

        with patch.object(Path, "write_bytes", fail_member):
            with self.assertRaisesRegex(OSError, "simulated member write failure"):
                builder.build_plugin_dir(standalone)
        self.assertFalse(standalone.exists())

        rebuilt = builder.build_plugin_dir(standalone)
        self.assertTrue((rebuilt / "plugin.json").is_file())
        self.assertTrue((rebuilt / builder.ENTRY_RULE).is_file())

    def test_failed_publication_rolls_back_cleanly_and_allows_retry(self):
        rename = Path.rename
        for target_name in ("rules", "skills", "plugin.json"):
            with self.subTest(mode="plugin-dir", target_name=target_name):
                standalone = self.root / f"interrupted-plugin-{target_name}"

                def fail_move(source, target):
                    if Path(target) == standalone / target_name:
                        raise OSError("simulated publication failure")
                    return rename(source, target)

                with patch.object(Path, "rename", fail_move):
                    with self.assertRaisesRegex(OSError, "simulated publication failure"):
                        builder.build_plugin_dir(standalone)
                self.assertFalse(standalone.exists())
                rebuilt = builder.build_plugin_dir(standalone)
                self.assertTrue((rebuilt / "plugin.json").is_file())

        for target_name in ("build.json", "plugins"):
            with self.subTest(mode="build", target_name=target_name):
                out_dir = self.root / f"interrupted-build-{target_name}"

                def fail_build_move(source, target):
                    if Path(target) == out_dir / target_name:
                        raise OSError("simulated build publication failure")
                    return rename(source, target)

                with patch.object(Path, "rename", fail_build_move):
                    with self.assertRaisesRegex(OSError, "simulated build publication failure"):
                        builder.build(out_dir)
                self.assertFalse(out_dir.exists())
                rebuilt_pkg = builder.build(out_dir)
                self.assertTrue((rebuilt_pkg / "plugin.json").is_file())

    def test_failed_publication_preserves_external_files_written_concurrently(self):
        rename = Path.rename

        standalone = self.root / "concurrent-plugin-dir"
        external_in_skills = standalone / "skills" / "external-concurrent.txt"

        def inject_in_skills_and_fail(source, target):
            if Path(target) == standalone / "plugin.json":
                external_in_skills.write_bytes(b"other writer")
                raise OSError("simulated concurrent interruption")
            return rename(source, target)

        with patch.object(Path, "rename", inject_in_skills_and_fail):
            with self.assertRaisesRegex(OSError, "output remaining"):
                builder.build_plugin_dir(standalone)
        self.assertEqual(external_in_skills.read_bytes(), b"other writer")
        self.assertFalse((standalone / "plugin.json").exists())

        out_dir = self.root / "concurrent-build"
        external_root = out_dir / "external-root.txt"

        def inject_at_root_and_fail(source, target):
            if Path(target) == out_dir / "plugins":
                external_root.write_bytes(b"root sibling")
                raise OSError("simulated root concurrent interruption")
            return rename(source, target)

        with patch.object(Path, "rename", inject_at_root_and_fail):
            with self.assertRaisesRegex(OSError, "output remaining"):
                builder.build(out_dir)
        self.assertEqual(external_root.read_bytes(), b"root sibling")
        self.assertFalse((out_dir / "plugins").exists())


if __name__ == "__main__":
    unittest.main()
