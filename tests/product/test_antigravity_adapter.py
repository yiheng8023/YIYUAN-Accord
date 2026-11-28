"""Check the workspace-portable Antigravity candidate's sources, links, and isolation."""

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
from hashlib import sha256
import json
import os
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
        for mode, run in (("plugin-dir", builder.build_plugin_dir), ("build", builder.build)):
            with self.subTest(mode=mode):
                target_root, observed = self.root / f"exclusive-{mode}", {}

                def inspect(staged, dest):
                    pkg = staged if mode == "plugin-dir" else staged / "plugins" / builder.PACKAGE
                    observed.update(
                        dest_exists_before_rename=dest.exists(),
                        manifest_staged=(pkg / "plugin.json").is_file(),
                        rule_staged=(pkg / builder.ENTRY_RULE).is_file(),
                        skills_staged=sum((pkg / "skills" / s / "SKILL.md").is_file() for s in EXPECTED_SKILLS),
                    )
                    if mode == "build":
                        observed["build_record_staged"] = (staged / "build.json").is_file()
                    return rename(staged, dest)

                with patch.object(accord_skill_sources, "_rename_new_directory", inspect):
                    run(target_root)
                expected = {"dest_exists_before_rename": False, "manifest_staged": True,
                            "rule_staged": True, "skills_staged": len(EXPECTED_SKILLS)}
                if mode == "build":
                    expected["build_record_staged"] = True
                self.assertEqual(observed, expected)

    def test_failed_member_write_publishes_no_manifest_and_allows_retry(self):
        standalone, write_bytes = self.root / "failed-member-write", Path.write_bytes

        def fail_member(path, data):
            if path.name == "NOTICE":
                self.assertFalse(standalone.exists())
                raise OSError("simulated member write failure")
            return write_bytes(path, data)

        with patch.object(Path, "write_bytes", fail_member), \
             self.assertRaisesRegex(OSError, "simulated member write failure"):
            builder.build_plugin_dir(standalone)
        self.assertFalse(standalone.exists())
        rebuilt = builder.build_plugin_dir(standalone)
        self.assertTrue((rebuilt / "plugin.json").is_file() and (rebuilt / builder.ENTRY_RULE).is_file())

    def test_failed_publication_leaves_destination_absent_and_allows_retry(self):
        for mode, run in (("plugin-dir", builder.build_plugin_dir), ("build", builder.build)):
            with self.subTest(mode=mode):
                target_root = self.root / f"interrupted-{mode}"

                def fail_publish(staged, dest):
                    self.assertFalse(dest.exists())
                    raise OSError("simulated publication failure")

                with patch.object(accord_skill_sources, "_rename_new_directory", fail_publish), \
                     self.assertRaisesRegex(OSError, "simulated publication failure"):
                    run(target_root)
                self.assertFalse(target_root.exists())
                self.assertTrue((run(target_root) / "plugin.json").is_file())

    def test_publication_preserves_concurrent_destination_file_and_directory(self):
        rename = accord_skill_sources._rename_new_directory
        for mode, run in (("plugin-dir", builder.build_plugin_dir), ("build", builder.build)):
            for directory in (False, True):
                with self.subTest(mode=mode, directory=directory):
                    target_root = self.root / f"concurrent-{mode}-{directory}"

                    def publish(staged, dest):
                        if directory:
                            dest.mkdir()
                            (dest / "other-process.txt").write_bytes(b"other dir work")
                        else:
                            dest.write_bytes(b"independent contents")
                        return rename(staged, dest)

                    with patch.object(accord_skill_sources, "_rename_new_directory", publish), \
                         self.assertRaises(FileExistsError):
                        run(target_root)
                    if directory:
                        self.assertEqual((target_root / "other-process.txt").read_bytes(), b"other dir work")
                        self.assertFalse((target_root / "plugin.json").exists() or (target_root / "build.json").exists())
                    else:
                        self.assertEqual(target_root.read_bytes(), b"independent contents")

    @staticmethod
    @contextmanager
    def _fail_cleanup(parent, prefix):
        staging = Path(parent) / f"{prefix}test"
        staging.mkdir()
        try:
            yield str(staging)
        finally:
            shutil.rmtree(staging)
            raise OSError("cleanup failure")

    def test_cleanup_error_reports_published_package(self):
        for mode in ("plugin-dir", "build"):
            with self.subTest(mode=mode):
                target_root = self.root / f"completed-{mode}"
                with patch.object(accord_skill_sources, "_staging_directory", self._fail_cleanup):
                    with self.assertRaisesRegex(OSError, "Package published"):
                        builder.build_plugin_dir(target_root) if mode == "plugin-dir" else builder.build(target_root)
                pkg = target_root if mode == "plugin-dir" else target_root / "plugins" / builder.PACKAGE
                self.assertTrue((pkg / "plugin.json").is_file() and (pkg / builder.ENTRY_RULE).is_file())

    def test_post_publication_failures_report_published_path_and_incomplete_steps(self):
        ops = (("plugin-dir", "Package", builder.build_plugin_dir, lambda p: (p / "plugin.json").is_file()),
               ("build", "Package", lambda p: builder.build(p).parents[1], lambda p: (p / "build.json").is_file()),
               ("projection", "Projection", lambda p: accord_skill_sources.write_new_projection(p, b"# ok\n") or p,
                lambda p: p.read_bytes() == b"# ok\n"))
        for name, kind, run_op, check_ok in ops:
            with self.subTest(case="access-fail", op=name):
                dest = self.root / f"acc-{name}"
                with patch.object(accord_skill_sources, "_finalize_windows_access", side_effect=OSError("acc")):
                    with self.assertRaises(OSError) as err:
                        run_op(dest)
                msg = str(err.exception)
                for tok in (f"{kind} published at", "destination permissions unknown", "Verify the same published object"):
                    self.assertIn(tok, msg)
                self.assertNotIn("staging cleanup", msg)
                self.assertTrue(check_ok(dest) and not list(self.root.glob(".accord-*")))

        dest = self.root / "both-fail"
        with patch.object(accord_skill_sources, "_finalize_windows_access", side_effect=OSError("acc")), \
             patch.object(accord_skill_sources, "_staging_directory", self._fail_cleanup), \
             self.assertRaises(OSError) as err:
            builder.build_plugin_dir(dest)
        self.assertIn("destination permissions unknown", str(err.exception))
        self.assertIn("staging cleanup", str(err.exception))
        self.assertTrue((dest / "plugin.json").is_file())

        with patch.object(shutil, "rmtree", side_effect=PermissionError("locked")), \
             self.assertRaises(PermissionError), accord_skill_sources._staging_directory(self.root, ".accord-perm-"):
            pass

        if sys.platform == "win32":
            rep, ren, seen = self.root / "id-swap", accord_skill_sources._rename_new_directory, {}

            def swap(staged, out):
                ren(staged, out)
                alt = self.root / "stranger"
                alt.mkdir()
                seen["sddl"] = self._dacl(alt)
                out.rename(self.root / "aside")
                alt.rename(out)

            with patch.object(accord_skill_sources, "_rename_new_directory", swap), \
                 self.assertRaisesRegex(OSError, "destination permissions unknown"):
                builder.build_plugin_dir(rep)
            self.assertEqual(self._dacl(rep), seen["sddl"])

    @staticmethod
    def _dacl(path):
        k32, adv, _ = accord_skill_sources._win32_apis()
        h = accord_skill_sources._open_win32_handle(path, 0x00020080)
        try:
            sd = ctypes.c_void_p()
            st = adv.GetSecurityInfo(h, 1, 4, None, None, None, None, ctypes.byref(sd))
            if st:
                raise OSError(None, f"GetSecurityInfo ({st})", str(path), st)
            try:
                return accord_skill_sources._sd_to_dacl_sddl(sd)
            finally:
                k32.LocalFree(sd)
        finally:
            k32.CloseHandle(h)

    @staticmethod
    def _set_dacl(path, sddl_text):
        k32, adv, _ = accord_skill_sources._win32_apis()
        pv, vp, bl = ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, wintypes.BOOL
        adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, pv, vp]
        adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = bl
        adv.GetSecurityDescriptorDacl.argtypes = [vp, ctypes.POINTER(bl), pv, ctypes.POINTER(bl)]
        adv.GetSecurityDescriptorDacl.restype = bl
        sd = vp()
        if not adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl_text, 1, ctypes.byref(sd), None):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            p, d, dacl = bl(), bl(), vp()
            adv.GetSecurityDescriptorDacl(sd, ctypes.byref(p), ctypes.byref(dacl), ctypes.byref(d))
            st = adv.SetNamedSecurityInfoW(str(path), 1, 4 | 0x80000000, None, None, dacl, None)
            if st:
                raise OSError(None, f"SetNamedSecurityInfoW ({st})", str(path), st)
        finally:
            k32.LocalFree(sd)

    def test_published_package_matches_direct_parent_permissions(self):
        parent = self.root / "acl-parent"
        parent.mkdir()
        if sys.platform == "win32":
            rule = ("D:PAI(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICINP;0x1200a9;;;BG)"
                    "(A;OICI;0x1301bf;;;LS)(A;OI;0x1200a9;;;NS)(A;OICIIO;GR;;;CO)")
            self._set_dacl(parent, rule)
            ps = self._dacl(parent)
            if ";LS)" not in ps or "NP;" not in ps:
                self.fail("Environment does not persist NTFS DACLs (e.g., AppContainer sandbox); run outside sandbox.")

            checks, o_ren, o_pren = [], accord_skill_sources._rename_new_directory, Path.rename

            def rec(s, dst, is_file=False):
                f = s if is_file else next(p for p in sorted(s.rglob("*")) if p.is_file())
                if not is_file or (s.name == "SKILL.md" and s.parent.name.startswith(".accord-skill-")):
                    checks.append((self._dacl(s.parent), self._dacl(s), self._dacl(f)))
                return (o_pren if is_file else o_ren)(s, dst)

            with patch.object(accord_skill_sources, "_rename_new_directory", rec), \
                 patch.object(Path, "rename", lambda s, dst: rec(s, dst, True)):
                pdir = builder.build_plugin_dir(parent / "pub-dir")
                bdir = builder.build(parent / "pub-bld").parents[1]
                proj = parent / "proj.md"
                accord_skill_sources.write_new_projection(proj, b"# s\n")

            self.assertEqual(len(checks), 3)
            for w_sddl, o_sddl, m_sddl in checks:
                self.assertTrue(w_sddl.startswith("D:P"), w_sddl)
                for s in (w_sddl, o_sddl, m_sddl):
                    self.assertNotIn(";LS)", s)
                    self.assertNotIn(";BG)", s)

            for name, pub in (("dir", pdir), ("bld", bdir)):
                ref = parent / f"ref-{name}"
                ref.mkdir()
                self.assertEqual(self._dacl(pub), self._dacl(ref), name)
                for item in sorted(pub.rglob("*")):
                    rel, t = item.relative_to(pub).as_posix(), ref / item.relative_to(pub)
                    t.mkdir() if item.is_dir() else t.write_bytes(item.read_bytes())
                    self.assertEqual(self._dacl(item), self._dacl(t), rel)
                self.assertIn(";BG)", self._dacl(pub))
                self.assertNotIn(";BG)", self._dacl(pub / ("rules" if name == "dir" else "plugins")))

            rf = parent / "ref-f.md"
            rf.write_bytes(b"# s\n")
            self.assertEqual(self._dacl(proj), self._dacl(rf))
            self.assertIn(";BG)", self._dacl(proj))
        else:
            os.chmod(parent, 0o2755)
            sib = parent / "sib"
            sib.mkdir()
            sib_f = sib / "f.txt"
            sib_f.write_bytes(b"s")
            modes, o_ren, o_lnk = [], accord_skill_sources._rename_new_directory, os.link

            def chk(s, d, lnk=False):
                modes.append(stat.S_IMODE(Path(s).parent.stat().st_mode) & 0o777)
                return (o_lnk if lnk else o_ren)(s, d)

            with patch.object(accord_skill_sources, "_rename_new_directory", chk), \
                 patch.object(os, "link", lambda s, d: chk(s, d, True)):
                pdir = builder.build_plugin_dir(parent / "pub-dir")
                bdir = builder.build(parent / "pub-bld").parents[1]
                proj = parent / "proj.md"
                accord_skill_sources.write_new_projection(proj, b"# s\n")

            self.assertEqual(modes, [0o700, 0o700, 0o700])
            for pub in (pdir, bdir):
                self.assertEqual(stat.S_IMODE(pub.stat().st_mode), stat.S_IMODE(sib.stat().st_mode))
                self.assertEqual(pub.stat().st_gid, sib.stat().st_gid)
                sub = next(p for p in pub.iterdir() if p.is_file())
                self.assertEqual(stat.S_IMODE(sub.stat().st_mode), stat.S_IMODE(sib_f.stat().st_mode))
            self.assertEqual(stat.S_IMODE(proj.stat().st_mode), stat.S_IMODE(sib_f.stat().st_mode))
            self.assertEqual(proj.stat().st_gid, sib_f.stat().st_gid)


if __name__ == "__main__":
    unittest.main()
