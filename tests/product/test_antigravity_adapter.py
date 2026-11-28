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

from scripts import accord_skill_sources as src
from scripts import build_antigravity_plugin as builder

SKILLS = ("deliver-demand-driven-outcome", "coordinate-capabilities",
          "maintain-task-continuity", "verify-and-close-outcome", "manage-plugin-lifecycle")


def parse_frontmatter(text):
    m = re.match(r"\A---\n(.+?)\n---\n", text.lstrip("\ufeff").replace("\r\n", "\n"), re.DOTALL)
    if not m:
        return None
    return {k.strip(): v.strip() for ln in m.group(1).splitlines() if ": " in ln for k, v in [ln.split(": ", 1)]}


class AntigravityAdapterTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="accord-antigravity-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.build_root = self.root / "build"
        self.package = builder.build(self.build_root)

    def test_build_records_shared_sources_without_codex_package_contamination(self):
        src_meta = json.loads((builder.ROOT / builder.METADATA_SOURCE).read_bytes())
        man = json.loads((self.package / "plugin.json").read_bytes())
        rec = json.loads((self.build_root / "build.json").read_bytes())
        self.assertEqual(man["name"], builder.PACKAGE)
        self.assertEqual(man["displayName"], "YIYUAN Accord")
        self.assertEqual(man["version"], rec["candidateVersion"])
        self.assertTrue(man["version"].startswith(src_meta["version"] + "-"))
        for f in ("description", "author", "homepage", "repository", "license"):
            self.assertEqual(man[f], src_meta[f])
        self.assertIn("antigravity", man["keywords"])
        self.assertTrue(man["suggestedPrompts"])
        self.assertEqual(rec["hostAdapter"], "antigravity")
        self.assertFalse(any(p.startswith("plugins/yiyuan-accord-codex/") for p in rec["sources"]))
        actual = {p.relative_to(self.package).as_posix(): sha256(p.read_bytes()).hexdigest()
                  for p in self.package.rglob("*") if p.is_file()}
        self.assertEqual(len(actual), 13)
        self.assertEqual(rec["packageFiles"], actual)
        for s in ("coordinate-capabilities", "verify-and-close-outcome"):
            self.assertEqual((self.package / f"skills/{s}/SKILL.md").read_bytes(),
                             (builder.ROOT / f"product/skill-sources/{s}.md").read_bytes())
        for n in builder.FOUNDATION:
            self.assertEqual((self.package / n).read_bytes(), (builder.ROOT / builder.SHARED_MEMBERS[n]).read_bytes())

    def test_all_packaged_skills_have_valid_frontmatter_closed_links_and_host_isolation(self):
        for s in SKILLS:
            sp = self.package / "skills" / s / "SKILL.md"
            self.assertTrue(sp.is_file(), f"missing {sp}")
            txt = sp.read_text(encoding="utf-8")
            fm = parse_frontmatter(txt)
            self.assertIsNotNone(fm, f"missing frontmatter in {s}")
            self.assertEqual(fm.get("name"), s)
            self.assertTrue(fm.get("description"))
            for bad in ("<!-- accord:", "<!-- /accord", "{{setup_mechanism}}",
                        "Settings → Hooks", "claude --plugin-dir", "read_task_input"):
                self.assertNotIn(bad, txt)
            for tgt in re.findall(r"\]\(([^)#\s]+)(?:#[^)\s]*)?\)", txt):
                if not tgt.startswith(("http://", "https://")):
                    res = (sp.parent / tgt).resolve()
                    self.assertTrue(res.is_file(), f"broken relative link {tgt} in {s}")
                    self.assertTrue(res.is_relative_to(self.package.resolve()))
        cont = (self.package / builder.CONTINUITY_SKILL).read_text(encoding="utf-8")
        for tok in ("server restart", "Class B", "in-flight", "may still be active", "writer termination",
                    "A lost connection does not establish whether an operation stopped or succeeded."):
            self.assertIn(tok, cont)
        self.assertNotIn("proof of execution cessation", cont)

    def test_standalone_plugin_dir_matches_build_and_refuses_overwrite(self):
        standalone = self.root / ".agents/plugins/yiyuan-accord-antigravity"
        done = subprocess.run([sys.executable, "-B", str(Path(builder.__file__)), "--plugin-dir", str(standalone)],
                              capture_output=True, text=True, timeout=15, check=False)
        self.assertEqual(0, done.returncode, done.stderr)
        files = lambda b: {p.relative_to(b).as_posix(): p.read_bytes() for p in b.rglob("*") if p.is_file()}
        self.assertEqual(files(self.package), files(standalone))
        with self.assertRaises(FileExistsError):
            builder.build_plugin_dir(standalone)
        with self.assertRaises(FileExistsError):
            builder.build(self.build_root)

    def test_native_entry_rule_is_lightweight_plain_markdown_and_references_packaged_skills(self):
        rp = self.package / builder.ENTRY_RULE
        self.assertTrue(rp.is_file(), f"missing {rp}")
        raw = rp.read_bytes()
        self.assertLessEqual(len(raw), 1800)
        txt = raw.decode("utf-8")
        self.assertFalse(txt.lstrip("\ufeff").startswith("---\n"))
        for s in SKILLS:
            rel = f"skills/{s}/SKILL.md"
            self.assertIn(rel, txt)
            self.assertTrue((self.package / rel).is_file(), f"missing referenced skill {rel}")
        for bad in ("Settings → Hooks", "claude --plugin-dir", "read_task_input"):
            self.assertNotIn(bad, txt)

    def test_complete_package_is_staged_before_single_exclusive_publication(self):
        ren = src._rename_new_directory
        for m, run in (("plugin-dir", builder.build_plugin_dir), ("build", builder.build)):
            with self.subTest(mode=m):
                dst, obs = self.root / f"exclusive-{m}", {}

                def insp(s, d):
                    pkg = s if m == "plugin-dir" else s / "plugins" / builder.PACKAGE
                    obs.update(dest_exists_before_rename=d.exists(), manifest_staged=(pkg / "plugin.json").is_file(),
                               rule_staged=(pkg / builder.ENTRY_RULE).is_file(),
                               skills_staged=sum((pkg / "skills" / k / "SKILL.md").is_file() for k in SKILLS))
                    if m == "build":
                        obs["build_record_staged"] = (s / "build.json").is_file()
                    return ren(s, d)

                with patch.object(src, "_rename_new_directory", insp):
                    run(dst)
                exp = {"dest_exists_before_rename": False, "manifest_staged": True,
                       "rule_staged": True, "skills_staged": len(SKILLS)}
                if m == "build":
                    exp["build_record_staged"] = True
                self.assertEqual(obs, exp)

    def test_failed_member_write_publishes_no_manifest_and_allows_retry(self):
        sa, wb = self.root / "failed-member-write", Path.write_bytes

        def fail(p, d):
            if p.name == "NOTICE":
                self.assertFalse(sa.exists())
                raise OSError("mem fail")
            return wb(p, d)

        with patch.object(Path, "write_bytes", fail), self.assertRaisesRegex(OSError, "mem fail"):
            builder.build_plugin_dir(sa)
        self.assertFalse(sa.exists())
        reb = builder.build_plugin_dir(sa)
        self.assertTrue((reb / "plugin.json").is_file() and (reb / builder.ENTRY_RULE).is_file())

    def test_failed_publication_leaves_destination_absent_and_allows_retry(self):
        for m, run in (("plugin-dir", builder.build_plugin_dir), ("build", builder.build)):
            with self.subTest(mode=m):
                dst = self.root / f"interrupted-{m}"

                def fail(s, d):
                    self.assertFalse(d.exists())
                    raise OSError("pub fail")

                with patch.object(src, "_rename_new_directory", fail), self.assertRaisesRegex(OSError, "pub fail"):
                    run(dst)
                self.assertFalse(dst.exists())
                self.assertTrue((run(dst) / "plugin.json").is_file())

    def test_publication_preserves_concurrent_destination_file_and_directory(self):
        ren = src._rename_new_directory
        for m, run in (("plugin-dir", builder.build_plugin_dir), ("build", builder.build)):
            for is_dir in (False, True):
                with self.subTest(mode=m, directory=is_dir):
                    dst = self.root / f"concurrent-{m}-{is_dir}"

                    def pub(s, d):
                        (d.mkdir() or (d / "other.txt").write_bytes(b"other dir")) if is_dir else d.write_bytes(b"indep")
                        return ren(s, d)

                    with patch.object(src, "_rename_new_directory", pub), self.assertRaises(FileExistsError):
                        run(dst)
                    if is_dir:
                        self.assertEqual((dst / "other.txt").read_bytes(), b"other dir")
                        self.assertFalse((dst / "plugin.json").exists() or (dst / "build.json").exists())
                    else:
                        self.assertEqual(dst.read_bytes(), b"indep")

    @staticmethod
    @contextmanager
    def _fail_cleanup(parent, prefix):
        st = Path(parent) / f"{prefix}test"
        st.mkdir()
        try:
            yield str(st)
        finally:
            shutil.rmtree(st)
            raise OSError("cleanup fail")

    def test_cleanup_error_reports_published_package(self):
        for m in ("plugin-dir", "build"):
            with self.subTest(mode=m):
                dst = self.root / f"completed-{m}"
                with patch.object(src, "_staging_directory", self._fail_cleanup), \
                     self.assertRaisesRegex(OSError, "Package published"):
                    builder.build_plugin_dir(dst) if m == "plugin-dir" else builder.build(dst)
                pkg = dst if m == "plugin-dir" else dst / "plugins" / builder.PACKAGE
                self.assertTrue((pkg / "plugin.json").is_file() and (pkg / builder.ENTRY_RULE).is_file())

    def test_post_publication_failures_report_published_path_and_incomplete_steps(self):
        ops = (("plugin-dir", "Package", builder.build_plugin_dir, lambda p: (p / "plugin.json").is_file()),
               ("build", "Package", lambda p: builder.build(p).parents[1], lambda p: (p / "build.json").is_file()),
               ("projection", "Projection", lambda p: src.write_new_projection(p, b"# ok\n") or p,
                lambda p: p.read_bytes() == b"# ok\n"))
        for name, kind, run_op, check_ok in ops:
            with self.subTest(case="access-fail", op=name):
                dst = self.root / f"acc-{name}"
                with patch.object(src, "_finalize_windows_access", side_effect=OSError("acc")), \
                     self.assertRaises(OSError) as err:
                    run_op(dst)
                msg = str(err.exception)
                for tok in (f"{kind} published at", "destination permissions unknown", "Verify the same published object"):
                    self.assertIn(tok, msg)
                self.assertNotIn("staging cleanup", msg)
                self.assertTrue(check_ok(dst) and not list(self.root.glob(".accord-*")))

        dst = self.root / "both-fail"
        with patch.object(src, "_finalize_windows_access", side_effect=OSError("acc")), \
             patch.object(src, "_staging_directory", self._fail_cleanup), self.assertRaises(OSError) as err:
            builder.build_plugin_dir(dst)
        self.assertIn("destination permissions unknown", str(err.exception))
        self.assertIn("staging cleanup", str(err.exception))
        self.assertTrue((dst / "plugin.json").is_file())

        with patch.object(shutil, "rmtree", side_effect=PermissionError("locked")), \
             self.assertRaises(PermissionError), src._staging_directory(self.root, ".accord-perm-"):
            pass

        if sys.platform == "win32":
            rep, ren, seen = self.root / "id-swap", src._rename_new_directory, {}

            def swap(s, out):
                ren(s, out)
                alt = self.root / "stranger"
                alt.mkdir()
                seen["sddl"] = self._dacl(alt)
                out.rename(self.root / "aside")
                alt.rename(out)

            with patch.object(src, "_rename_new_directory", swap), \
                 self.assertRaisesRegex(OSError, "destination permissions unknown"):
                builder.build_plugin_dir(rep)
            self.assertEqual(self._dacl(rep), seen["sddl"])

    @staticmethod
    def _dacl(path):
        k32, adv, _ = src._win32_apis()
        h = src._open_win32_handle(path, 0x00020080)
        try:
            sd = ctypes.c_void_p()
            st = adv.GetSecurityInfo(h, 1, 4, None, None, None, None, ctypes.byref(sd))
            if st:
                raise OSError(None, f"GetSecurityInfo ({st})", str(path), st)
            try:
                return src._sd_to_dacl_sddl(sd)
            finally:
                k32.LocalFree(sd)
        finally:
            k32.CloseHandle(h)

    @staticmethod
    def _set_dacl(path, sddl):
        k32, adv, _ = src._win32_apis()
        pv, vp, bl = ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, wintypes.BOOL
        adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, pv, vp]
        adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = bl
        sd = vp()
        if not adv.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(sd), None):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            p, d, dacl = bl(), bl(), vp()
            adv.GetSecurityDescriptorDacl(sd, ctypes.byref(p), ctypes.byref(dacl), ctypes.byref(d))
            st = adv.SetNamedSecurityInfoW(str(path), 1, 4 | 0x80000000, None, None, dacl, None)
            if st:
                raise OSError(None, f"SetNamedSecurityInfoW ({st})", str(path), st)
        finally:
            k32.LocalFree(sd)

    def _assert_dacl_tree(self, parent, pub_dir, pub_bld, proj, tag):
        for n, pub in (("dir", pub_dir), ("bld", pub_bld)):
            ref = parent / f"ref-{tag}-{n}"
            ref.mkdir()
            self.assertEqual(self._dacl(pub), self._dacl(ref), f"{tag}:{n}")
            for it in sorted(pub.rglob("*")):
                rel, t = it.relative_to(pub).as_posix(), ref / it.relative_to(pub)
                t.mkdir() if it.is_dir() else t.write_bytes(it.read_bytes())
                self.assertEqual(self._dacl(it), self._dacl(t), f"{tag}:{rel}")
        rf = parent / f"ref-{tag}.md"
        rf.write_bytes(b"# s\n")
        self.assertEqual(self._dacl(proj), self._dacl(rf), f"{tag}:proj")

    def test_published_package_matches_direct_parent_permissions(self):
        parent = self.root / "acl-parent"
        parent.mkdir()
        if sys.platform == "win32":
            cases = (
                ("5rule", "D:PAI(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICINP;0x1200a9;;;BG)"
                          "(A;OICI;0x1301bf;;;LS)(A;OI;0x1200a9;;;NS)(A;OICIIO;GR;;;CO)", True),
                ("noinh", "D:P(A;;FA;;;OW)(A;;FA;;;SY)(A;;FA;;;BA)", True),
                ("cionly", "D:P(A;CI;FA;;;OW)(A;CI;FA;;;SY)(A;CI;FA;;;BA)(A;;FA;;;SY)(A;;FA;;;BA)", False),
            )
            o_ren, o_pren = src._rename_new_directory, Path.rename
            for tag, rule, chk_s in cases:
                with self.subTest(case=tag):
                    cd = parent / tag
                    cd.mkdir()
                    self._set_dacl(cd, rule)
                    ps = self._dacl(cd)
                    if tag == "5rule" and (";LS)" not in ps or "NP;" not in ps):
                        self.fail("NTFS DACLs not persisted; run outside sandbox.")
                    chks = []

                    def rec(s, dst, is_f=False):
                        f = s if is_f else next(p for p in sorted(s.rglob("*")) if p.is_file())
                        if not is_f or (s.name == "SKILL.md" and s.parent.name.startswith(".accord-skill-")):
                            chks.append((self._dacl(s.parent), self._dacl(s), self._dacl(f)))
                        return (o_pren if is_f else o_ren)(s, dst)

                    with patch.object(src, "_rename_new_directory", rec), \
                         patch.object(Path, "rename", lambda s, dst: rec(s, dst, True)):
                        pdir = builder.build_plugin_dir(cd / "pub-dir")
                        bdir = builder.build(cd / "pub-bld").parents[1]
                        proj = cd / "proj.md"
                        src.write_new_projection(proj, b"# s\n")

                    self.assertEqual(len(chks), 3)
                    for w, o, m in chks:
                        self.assertTrue(w.startswith("D:P"), w)
                        if chk_s:
                            for s in (w, o, m):
                                self.assertNotIn(";LS)", s)
                                self.assertNotIn(";BG)", s)
                    self._assert_dacl_tree(cd, pdir, bdir, proj, tag)
                    if tag == "5rule":
                        self.assertIn(";BG)", self._dacl(pdir))
                        self.assertNotIn(";BG)", self._dacl(pdir / "rules"))
                        self.assertIn(";BG)", self._dacl(bdir))
                        self.assertNotIn(";BG)", self._dacl(bdir / "plugins"))
                        self.assertIn(";BG)", self._dacl(proj))
                    elif tag == "noinh":
                        for p in (pdir, bdir, proj):
                            self.assertIn("(A;;", self._dacl(p))
                    else:
                        self.assertIn("CIID;", self._dacl(pdir))
                        self.assertNotIn("CIID;", self._dacl(proj))
                        self.assertIn("(A;;", self._dacl(proj))
        else:
            os.chmod(parent, 0o2755)
            sib = parent / "sib"
            sib.mkdir()
            sf = sib / "f.txt"
            sf.write_bytes(b"s")
            modes, o_ren, o_lnk = [], src._rename_new_directory, os.link

            def chk(s, d, lnk=False):
                modes.append(stat.S_IMODE(Path(s).parent.stat().st_mode) & 0o777)
                return (o_lnk if lnk else o_ren)(s, d)

            with patch.object(src, "_rename_new_directory", chk), \
                 patch.object(os, "link", lambda s, d: chk(s, d, True)):
                pdir = builder.build_plugin_dir(parent / "pub-dir")
                bdir = builder.build(parent / "pub-bld").parents[1]
                proj = parent / "proj.md"
                src.write_new_projection(proj, b"# s\n")

            self.assertEqual(modes, [0o700, 0o700, 0o700])
            for pub in (pdir, bdir):
                self.assertEqual(stat.S_IMODE(pub.stat().st_mode), stat.S_IMODE(sib.stat().st_mode))
                self.assertEqual(pub.stat().st_gid, sib.stat().st_gid)
                sub = next(p for p in pub.iterdir() if p.is_file())
                self.assertEqual(stat.S_IMODE(sub.stat().st_mode), stat.S_IMODE(sf.stat().st_mode))
            self.assertEqual(stat.S_IMODE(proj.stat().st_mode), stat.S_IMODE(sf.stat().st_mode))
            self.assertEqual(proj.stat().st_gid, sib.stat().st_gid)

    def test_relative_path_publication_and_volume_acl_detection(self):
        rd, old = self.root / "rel-cwd", os.getcwd()
        rd.mkdir()
        os.chdir(rd)
        try:
            src.write_new_projection(Path("rel-proj.md"), b"# rel\n")
            builder.build_plugin_dir(Path("rel-pkg"))
            self.assertTrue((rd / "rel-proj.md").read_bytes() == b"# rel\n" and (rd / "rel-pkg/plugin.json").is_file())
            if sys.platform == "win32":
                ref = rd / "ref-rel.md"
                ref.write_bytes(b"# rel\n")
                norm = lambda s: s.replace("D:AI(", "D:(")
                self.assertEqual(norm(self._dacl(rd / "rel-proj.md")), norm(self._dacl(ref)))
                orig = src._open_win32_handle
                with patch.object(src, "_open_win32_handle", wraps=orig) as spy:
                    self.assertTrue(src._volume_has_persistent_acls(Path(".")))
                    spy.assert_called_once_with(rd.resolve(), src._FILE_READ_ATTRIBUTES, no_reparse=False)
                k32, adv, _ = src._win32_apis()
                with patch.object(k32, "GetVolumeInformationByHandleW", return_value=1), \
                     patch.object(adv, "SetNamedSecurityInfoW") as set_acl:
                    self.assertFalse(src._volume_has_persistent_acls(Path(".")))
                    src.write_new_projection(Path("no-acl.md"), b"# fat\n")
                    set_acl.assert_not_called()
                self.assertEqual((rd / "no-acl.md").read_bytes(), b"# fat\n")
        finally:
            os.chdir(old)


if __name__ == "__main__":
    unittest.main()
