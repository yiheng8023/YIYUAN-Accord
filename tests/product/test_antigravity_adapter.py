"""Check the workspace-portable Antigravity candidate's sources, links, and isolation."""

from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import accord_skill_sources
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

    def test_complete_package_is_staged_before_single_exclusive_publication(self):
        rename = accord_skill_sources._rename_new_directory
        for mode in ("plugin-dir", "build"):
            with self.subTest(mode=mode):
                target_root = self.root / f"exclusive-{mode}"
                observed = {}

                def inspect_staged_before_rename(staged, destination):
                    pkg = staged if mode == "plugin-dir" else staged / "plugins" / builder.PACKAGE
                    observed["dest_exists_before_rename"] = destination.exists()
                    observed["manifest_staged"] = (pkg / "plugin.json").is_file()
                    observed["rule_staged"] = (pkg / builder.ENTRY_RULE).is_file()
                    observed["skills_staged"] = sum(
                        1
                        for skill in EXPECTED_SKILLS
                        if (pkg / "skills" / skill / "SKILL.md").is_file()
                    )
                    if mode == "build":
                        observed["build_record_staged"] = (staged / "build.json").is_file()
                    return rename(staged, destination)

                with patch.object(
                    accord_skill_sources, "_rename_new_directory", inspect_staged_before_rename
                ):
                    if mode == "plugin-dir":
                        builder.build_plugin_dir(target_root)
                    else:
                        builder.build(target_root)

                expected = {
                    "dest_exists_before_rename": False,
                    "manifest_staged": True,
                    "rule_staged": True,
                    "skills_staged": len(EXPECTED_SKILLS),
                }
                if mode == "build":
                    expected["build_record_staged"] = True
                self.assertEqual(observed, expected)

    def test_failed_member_write_publishes_no_manifest_and_allows_retry(self):
        standalone = self.root / "failed-member-write"
        write_bytes = Path.write_bytes

        def fail_member(path, data):
            if path.name == "NOTICE":
                self.assertFalse(standalone.exists())
                raise OSError("simulated member write failure")
            return write_bytes(path, data)

        with patch.object(Path, "write_bytes", fail_member):
            with self.assertRaisesRegex(OSError, "simulated member write failure"):
                builder.build_plugin_dir(standalone)
        self.assertFalse(standalone.exists())

        rebuilt = builder.build_plugin_dir(standalone)
        self.assertTrue((rebuilt / "plugin.json").is_file())
        self.assertTrue((rebuilt / builder.ENTRY_RULE).is_file())

    def test_failed_publication_leaves_destination_absent_and_allows_retry(self):
        for mode in ("plugin-dir", "build"):
            with self.subTest(mode=mode):
                target_root = self.root / f"interrupted-{mode}"

                def fail_publish(staged, destination):
                    self.assertFalse(destination.exists())
                    raise OSError("simulated publication failure")

                with patch.object(accord_skill_sources, "_rename_new_directory", fail_publish):
                    with self.assertRaisesRegex(OSError, "simulated publication failure"):
                        if mode == "plugin-dir":
                            builder.build_plugin_dir(target_root)
                        else:
                            builder.build(target_root)
                self.assertFalse(target_root.exists())

                if mode == "plugin-dir":
                    rebuilt = builder.build_plugin_dir(target_root)
                else:
                    rebuilt = builder.build(target_root)
                self.assertTrue((rebuilt / "plugin.json").is_file())

    def test_publication_preserves_concurrent_destination_file_and_directory(self):
        rename = accord_skill_sources._rename_new_directory
        for mode in ("plugin-dir", "build"):
            for directory in (False, True):
                with self.subTest(mode=mode, directory=directory):
                    target_root = self.root / f"concurrent-{mode}-{directory}"

                    def publish(staged, destination):
                        if directory:
                            destination.mkdir()
                            (destination / "other-process.txt").write_bytes(b"other dir work")
                        else:
                            destination.write_bytes(b"independent contents")
                        return rename(staged, destination)

                    with patch.object(accord_skill_sources, "_rename_new_directory", publish):
                        with self.assertRaises(FileExistsError):
                            if mode == "plugin-dir":
                                builder.build_plugin_dir(target_root)
                            else:
                                builder.build(target_root)

                    if directory:
                        self.assertEqual(
                            (target_root / "other-process.txt").read_bytes(),
                            b"other dir work",
                        )
                        self.assertFalse((target_root / "plugin.json").exists())
                        self.assertFalse((target_root / "build.json").exists())
                    else:
                        self.assertEqual(target_root.read_bytes(), b"independent contents")

    def test_cleanup_error_reports_published_package(self):
        for mode in ("plugin-dir", "build"):
            with self.subTest(mode=mode):
                target_root = self.root / f"completed-{mode}"

                @contextmanager
                def fail_cleanup(parent, prefix):
                    staging = Path(parent) / f"{prefix}test"
                    staging.mkdir()
                    yield str(staging)
                    shutil.rmtree(staging)
                    raise OSError("cleanup failure")

                with patch.object(accord_skill_sources, "_staging_directory", fail_cleanup):
                    with self.assertRaisesRegex(OSError, "Package published"):
                        if mode == "plugin-dir":
                            builder.build_plugin_dir(target_root)
                        else:
                            builder.build(target_root)

                pkg = target_root if mode == "plugin-dir" else target_root / "plugins" / builder.PACKAGE
                self.assertTrue((pkg / "plugin.json").is_file())
                self.assertTrue((pkg / builder.ENTRY_RULE).is_file())

    def test_published_package_matches_direct_parent_permissions(self):
        parent = self.root / "acl-parent"
        parent.mkdir()
        if sys.platform == "win32":
            subprocess.run(
                ["icacls", str(parent), "/grant", "*S-1-5-32-545:(OI)(CI)(RX)"],
                check=True,
                capture_output=True,
                text=True,
            )
        sibling = parent / "direct-sibling"
        sibling.mkdir()
        sibling_file = sibling / "sample.txt"
        sibling_file.write_bytes(b"sample")

        def icacls_lines(path, prefix):
            output = subprocess.check_output(["icacls", str(path)], text=True)
            lines = []
            for line in output.splitlines():
                stripped = line.strip()
                if not stripped or ":" not in stripped:
                    continue
                if stripped.startswith(str(prefix)):
                    stripped = "<TARGET>" + stripped[len(str(prefix)) :]
                lines.append(" ".join(stripped.split()))
            return lines

        for mode in ("plugin-dir", "build"):
            with self.subTest(mode=mode):
                target_root = parent / f"published-{mode}"
                if mode == "plugin-dir":
                    pkg = builder.build_plugin_dir(target_root)
                else:
                    pkg = builder.build(target_root)

                if sys.platform == "win32":
                    self.assertEqual(icacls_lines(pkg, pkg), icacls_lines(sibling, sibling))
                    self.assertEqual(
                        icacls_lines(pkg / "plugin.json", pkg / "plugin.json"),
                        icacls_lines(sibling_file, sibling_file),
                    )
                    self.assertTrue(any("(I)" in line for line in icacls_lines(pkg, pkg)))
                else:
                    self.assertEqual(
                        stat.S_IMODE(pkg.stat().st_mode),
                        stat.S_IMODE(sibling.stat().st_mode),
                    )
                    self.assertEqual(
                        stat.S_IMODE((pkg / "plugin.json").stat().st_mode),
                        stat.S_IMODE(sibling_file.stat().st_mode),
                    )

        projection = parent / "projection.md"
        accord_skill_sources.write_new_projection(projection, b"# skill\n")
        if sys.platform == "win32":
            self.assertEqual(
                icacls_lines(projection, projection),
                icacls_lines(sibling_file, sibling_file),
            )
        else:
            self.assertEqual(
                stat.S_IMODE(projection.stat().st_mode),
                stat.S_IMODE(sibling_file.stat().st_mode),
            )


if __name__ == "__main__":
    unittest.main()
