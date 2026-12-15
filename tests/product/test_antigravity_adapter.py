"""Check the workspace-portable Antigravity candidate's sources, links, and isolation."""

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import errno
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


BAD = ("Settings → Hooks", "claude --plugin-dir", "read_task_input")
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
        source = source_metadata["version"]
        self.assertEqual(manifest["version"], accord_skill_sources.preview_version(source, "antigravity-dev.1"))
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

    def test_preview_skills_keep_host_fallback_and_handoff(self):
        from scripts.build_claude_plugin import build
        guide = builder.ROOT / "research/reviews/2026-11-19-multi-host-adapter-boundaries.md"
        sample = guide.read_text(encoding="utf-8").split("$accordSkillAssembly = @'\n")[1].split("\n'@")[0]
        # macOS can locate the temporary root under the /var alias.
        dsh = self.root.resolve(strict=True) / ".dsh/skills"
        subprocess.run([sys.executable, "-B", "-", str(dsh)], input=sample, encoding="utf-8",
                       cwd=builder.ROOT, check=True, timeout=20)
        source = (builder.ROOT / builder.ENTRY_SOURCE).read_text(encoding="utf-8")
        action = source.split("<!-- accord:action -->\n", 1)[1].split("\n<!-- /accord -->", 1)[0]
        self.assertNotIn(action, (self.package / builder.ENTRY_RULE).read_text(encoding="utf-8"))
        for root in (self.package / "skills", build(self.root / "market") / "skills", dsh):
            with self.subTest(root=root):
                entry = root / builder.ENTRY
                text = (entry / "SKILL.md").read_text(encoding="utf-8")
                self.assertEqual(1, text.count(action))
                self.assertIn("Reuse the [canonical English guidance](references/meta-guidance.md)", text)
                self.assertIn("Otherwise read it before applying these duties.", text)
                self.assertIn("Use the [Chinese translation](references/meta-guidance.zh-CN.md) on request.", text)
                for name in ("meta-guidance.md", "meta-guidance.zh-CN.md"):
                    self.assertEqual(1, text.count(f"](references/{name})"))
                    reference = (entry / "references" / name).read_bytes()
                    self.assertEqual((builder.ROOT / "product/skill-sources" / name).read_bytes(), reference)
                    self.assertNotIn(reference.decode("utf-8").replace("\r\n", "\n").strip(), text)
                self.assertNotRegex(text, r"search_skill_catalog|inventoryRead|reviewedSkillRead|skillRequest|"
                                          r"spawn_agent|send_input|coordinate_task_execution|accord_request_handoff|"
                                          r"(?:inspect|manage)_task_state|read_task_input|\$name")
                native = root / "coordinate-capabilities/references/native-capabilities.md"
                content = " ".join(native.read_text(encoding="utf-8").split())
                self.assertIn("## Transfer responsibility", content)
                self.assertIn("fall back to", content)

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
            for f in BAD:
                self.assertNotIn(f, text)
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
        reference = (self.package / "skills/coordinate-capabilities/references/native-capabilities.md").read_text(encoding="utf-8")
        self.assertIn("before releasing responsibility", reference)
        self.assertIn("never skip required evidence review, release readiness, completion checks, or recovery just because no file is edited", reference)
        self.assertIn("prefer native read/edit tools without bypassing host permissions or running unapproved shell directory scans (state any unchecked scope explicitly)", reference)
        self.assertIn("reading text cannot replace required byte digests", reference)
        self.assertIn("never report empty replies, permission-blocked aborts with no result, or an unverified outcome as complete", reference)
        self.assertIn("if asked only to launch a background job, verifying the launch satisfies that request while keeping execution results separate", reference)

    def test_standalone_plugin_dir_matches_build_and_refuses_overwrite(self):
        standalone = self.root / ".agents/plugins/yiyuan-accord-antigravity"
        done = subprocess.run(
            [
                sys.executable,
                "-B",
                *(["-" + "O" * sys.flags.optimize] if sys.flags.optimize else []),
                str(Path(builder.__file__)),
                "--plugin-dir",
                str(standalone),
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(0, done.returncode, done.stderr)
        def package_contents(directory):
            return {p.relative_to(directory).as_posix(): p.read_bytes()
                    for p in directory.rglob("*") if p.is_file()}

        self.assertEqual(package_contents(self.package), package_contents(standalone))
        with self.assertRaises(FileExistsError):
            builder.build_plugin_dir(standalone)
        with self.assertRaises(FileExistsError):
            builder.build(self.build_root)

    def test_native_entry_rule_is_lightweight_plain_markdown_and_references_packaged_skills(self):
        rule_path = self.package / builder.ENTRY_RULE
        self.assertTrue(rule_path.is_file(), f"missing {rule_path}")
        raw = rule_path.read_bytes()
        self.assertLessEqual(len(raw), 2000)
        # PR #35 verified these two paragraphs together. Recheck changes before repinning.
        self.assertEqual(sha256(b"\n\n".join(raw.rsplit(b"\n\n", 2)[-2:])).hexdigest(),
                         "005b82c4d24070f5bae9490f4f7615d542891ebfc24bdc71b441a5de3288cd3d")
        text = raw.decode("utf-8")
        self.assertFalse(text.lstrip("\ufeff").startswith("---\n"))
        for skill in EXPECTED_SKILLS:
            rel = f"skills/{skill}/SKILL.md"
            self.assertIn(rel, text)
            self.assertTrue((self.package / rel).is_file(), f"missing referenced skill {rel}")
        self.assertIn("only on low-risk tasks when available text suffices; never skip checks for release readiness, completion, evidence review, or recovery because no file is edited", text)
        self.assertIn("without bypassing permissions or running unapproved shell scans (note unchecked scope instead)", text)
        self.assertIn("reading text cannot replace required byte digests", text)
        self.assertIn("never reporting empty replies, blocked aborts, or unverified outcomes as complete", text)
        self.assertIn("launch-only requests complete on verifying launch, keeping execution results separate", text)
        for f in BAD:
            self.assertNotIn(f, text)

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
                        if mode == "plugin-dir":
                            builder.build_plugin_dir(target_root)
                        else:
                            builder.build(target_root)
                pkg = target_root if mode == "plugin-dir" else target_root / "plugins" / builder.PACKAGE
                self.assertTrue((pkg / "plugin.json").is_file())
                self.assertTrue((pkg / builder.ENTRY_RULE).is_file())

    def test_post_publication_failures_report_published_path_and_incomplete_steps(self):
        ops = (
            ("plugin-dir", "Package", builder.build_plugin_dir, lambda p: (p / "plugin.json").is_file()),
            ("build", "Package", lambda p: builder.build(p).parents[1], lambda p: (p / "build.json").is_file()),
            (
                "projection",
                "Projection",
                lambda p: accord_skill_sources.write_new_projection(p, b"# ok\n") or p,
                lambda p: p.read_bytes() == b"# ok\n",
            ),
        )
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
                self.assertTrue(check_ok(dest))
                self.assertFalse(list(self.root.glob(".accord-*")))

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
    def _dacl_info(path):
        k32, _, _ = accord_skill_sources._win32_apis()
        handle = accord_skill_sources._open_win32_handle(path, 0x00020080)
        try:
            return accord_skill_sources._handle_dacl_info(handle, path)
        finally:
            k32.CloseHandle(handle)

    @classmethod
    def _dacl(cls, path):
        return cls._dacl_info(path)[0]

    @staticmethod
    def _set_dacl(path, sddl_text):
        k32, adv, _ = accord_skill_sources._win32_apis()
        pv, vp, bl = ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, wintypes.BOOL
        adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, pv, vp]
        adv.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = bl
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

    def _assert_tree_matches_direct(self, parent, pub, proj=None, tag="tree"):
        ref = parent / f"ref-{tag}"
        ref.mkdir()
        self.assertEqual(self._dacl(pub), self._dacl(ref), tag)
        for item in sorted(pub.rglob("*")):
            rel, target = item.relative_to(pub).as_posix(), ref / item.relative_to(pub)
            target.mkdir() if item.is_dir() else target.write_bytes(item.read_bytes())
            self.assertEqual(self._dacl(item), self._dacl(target), f"{tag}:{rel}")
        if proj is not None:
            rf = parent / f"ref-{tag}.md"
            rf.write_bytes(b"# s\n")
            self.assertEqual(self._dacl(proj), self._dacl(rf), f"{tag}:proj")

    def test_published_package_matches_direct_parent_permissions(self):
        parent = self.root / "acl-parent"
        parent.mkdir()
        if sys.platform == "win32":
            rule_5 = ("D:PAI(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICINP;0x1200a9;;;BG)"
                      "(A;OICI;0x1301bf;;;LS)(A;OI;0x1200a9;;;NS)(A;OICIIO;GR;;;CO)")
            c5 = parent / "5rule"
            c5.mkdir()
            self._set_dacl(c5, rule_5)
            ps = self._dacl(c5)
            if ";LS)" not in ps or "NP;" not in ps:
                self.fail("Environment does not persist NTFS DACLs (e.g., AppContainer sandbox); run outside sandbox.")

            o_ren, o_pren = accord_skill_sources._rename_new_directory, Path.rename

            def run_with_staging_checks(dir_fn, bld_fn, proj_path):
                checks = []

                def rec(s, dst, is_file=False):
                    f = s if is_file else next(p for p in sorted(s.rglob("*")) if p.is_file())
                    if not is_file or (s.name == "SKILL.md" and s.parent.name.startswith(".accord-skill-")):
                        checks.append((self._dacl(s.parent), self._dacl(s), self._dacl(f)))
                    return (o_pren if is_file else o_ren)(s, dst)

                with patch.object(accord_skill_sources, "_rename_new_directory", rec), \
                     patch.object(Path, "rename", lambda s, dst: rec(s, dst, True)):
                    pdir = dir_fn()
                    bdir = bld_fn() if bld_fn else None
                    accord_skill_sources.write_new_projection(proj_path, b"# s\n")
                return checks, pdir, bdir

            _, adv, _ = accord_skill_sources._win32_apis()
            orig_set = adv.SetNamedSecurityInfoW
            lock_checked = []

            def check_locked_rename(name, *args):
                nm = Path(name).name
                if nm == "pub-dir" and "pub-dir" not in lock_checked:
                    for t in (c5 / "pub-dir", c5 / "pub-dir" / "rules", c5 / "pub-dir" / "rules" / "AGENTS.md"):
                        with self.assertRaises(PermissionError) as err:
                            os.rename(t, t.with_name(f"{t.name}-moved"))
                        self.assertEqual(err.exception.winerror, 32)
                        lock_checked.append(t.relative_to(c5).as_posix())
                elif nm == "proj.md" and "proj.md" not in lock_checked:
                    t = c5 / "proj.md"
                    with self.assertRaises(PermissionError) as err:
                        os.rename(t, t.with_name(f"{t.name}-moved"))
                    self.assertEqual(err.exception.winerror, 32)
                    lock_checked.append(t.relative_to(c5).as_posix())
                return orig_set(name, *args)

            with patch.object(adv, "SetNamedSecurityInfoW", check_locked_rename):
                checks, pdir, bdir = run_with_staging_checks(
                    lambda: builder.build_plugin_dir(c5 / "pub-dir"),
                    lambda: builder.build(c5 / "pub-bld").parents[1],
                    c5 / "proj.md",
                )
            self.assertEqual(lock_checked, ["pub-dir", "pub-dir/rules", "pub-dir/rules/AGENTS.md", "proj.md"])
            self.assertEqual(len(checks), 3)
            for w_sddl, o_sddl, m_sddl in checks:
                self.assertTrue(w_sddl.startswith("D:P"), w_sddl)
                for s in (w_sddl, o_sddl, m_sddl):
                    self.assertNotIn(";LS)", s)
                    self.assertNotIn(";BG)", s)
            self._assert_tree_matches_direct(c5, pdir, c5 / "proj.md", "5rule-dir")
            self._assert_tree_matches_direct(c5, bdir, tag="5rule-bld")
            self.assertIn(";BG)", self._dacl(pdir))
            self.assertNotIn(";BG)", self._dacl(pdir / "rules"))
            self.assertIn(";BG)", self._dacl(bdir))
            self.assertNotIn(";BG)", self._dacl(bdir / "plugins"))
            self.assertIn(";BG)", self._dacl(c5 / "proj.md"))
            os.rename(pdir / "rules" / "AGENTS.md", pdir / "rules" / "AGENTS-ok.md")
            os.rename(pdir / "rules", pdir / "rules-ok")
            os.rename(pdir, c5 / "pub-dir-ok")
            os.rename(c5 / "proj.md", c5 / "proj-ok.md")
            self.assertTrue((c5 / "pub-dir-ok" / "rules-ok" / "AGENTS-ok.md").is_file())
            self.assertTrue((c5 / "proj-ok.md").is_file())

            for tag, rule in (
                ("noinh", "D:P(A;;FA;;;OW)(A;;FA;;;SY)(A;;FA;;;BA)"),
                ("cionly", "D:P(A;CI;FA;;;OW)(A;CI;FA;;;SY)(A;CI;FA;;;BA)(A;;FA;;;SY)(A;;FA;;;BA)"),
            ):
                with self.subTest(case=tag):
                    cd = parent / tag
                    cd.mkdir()
                    self._set_dacl(cd, rule)
                    pkg = cd / "pkg"
                    proj = cd / "proj.md"
                    chks, _, _ = run_with_staging_checks(
                        lambda: accord_skill_sources.write_new_package_directory(pkg, {"sub/f.txt": b"x"}) or pkg,
                        None,
                        proj,
                    )
                    self.assertEqual(len(chks), 2)
                    for w_sddl, _, _ in chks:
                        self.assertTrue(w_sddl.startswith("D:P"), w_sddl)
                    self._assert_tree_matches_direct(cd, pkg, proj, tag)
                    if tag == "noinh":
                        self.assertIn("(A;;", self._dacl(pkg))
                        self.assertIn("(A;;", self._dacl(proj))
                    else:
                        self.assertIn("CIID;", self._dacl(pkg))
                        self.assertNotIn("CIID;", self._dacl(proj))
                        self.assertIn("(A;;", self._dacl(proj))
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
            self.assertEqual(proj.stat().st_gid, sib.stat().st_gid)

    def test_null_default_dacl_rejected_before_publication(self):
        if sys.platform != "win32":
            return
        _, adv, _ = accord_skill_sources._win32_apis()
        vp, dw, bl = ctypes.c_void_p, wintypes.DWORD, wintypes.BOOL
        adv.InitializeSecurityDescriptor.argtypes = [vp, dw]
        adv.InitializeSecurityDescriptor.restype = bl
        adv.SetSecurityDescriptorDacl.argtypes = [vp, bl, vp, bl]
        adv.SetSecurityDescriptorDacl.restype = bl
        null_sd = ctypes.create_string_buffer(64)
        self.assertTrue(adv.InitializeSecurityDescriptor(null_sd, 1))
        self.assertTrue(adv.SetSecurityDescriptorDacl(null_sd, True, None, False))
        self.assertEqual(accord_skill_sources._dacl_apply_spec(null_sd), ("null", None))

        parent = self.root / "null-dacl-parent"
        parent.mkdir()
        self._set_dacl(parent, "D:P(A;;FA;;;OW)(A;;FA;;;SY)(A;;FA;;;BA)")
        child = "\n".join((
            "import ctypes, errno, os, sys",
            "from ctypes import wintypes",
            "from pathlib import Path",
            "from unittest.mock import patch",
            "from scripts import accord_skill_sources as s",
            "def req(ok, msg):",
            "    if not ok:",
            "        raise RuntimeError(msg)",
            "k32, adv, _ = s._win32_apis()",
            "vp, dw, bl, h = ctypes.c_void_p, wintypes.DWORD, wintypes.BOOL, wintypes.HANDLE",
            "class TDD(ctypes.Structure): _fields_ = [('DefaultDacl', vp)]",
            "adv.DuplicateTokenEx.argtypes = [h, dw, vp, ctypes.c_int, ctypes.c_int, ctypes.POINTER(h)]",
            "adv.DuplicateTokenEx.restype = bl",
            "adv.SetTokenInformation.argtypes = [h, ctypes.c_int, vp, dw]",
            "adv.SetTokenInformation.restype = bl",
            "adv.GetTokenInformation.argtypes = [h, ctypes.c_int, vp, dw, ctypes.POINTER(dw)]",
            "adv.GetTokenInformation.restype = bl",
            "adv.ImpersonateLoggedOnUser.argtypes = [h]",
            "adv.ImpersonateLoggedOnUser.restype = bl",
            "adv.RevertToSelf.argtypes = []",
            "adv.RevertToSelf.restype = bl",
            "pt, dt, tt = h(), h(), h()",
            "req(adv.OpenProcessToken(k32.GetCurrentProcess(), 0x008E, ctypes.byref(pt)), 'OpenProcessToken')",
            "req(adv.DuplicateTokenEx(pt, 0x008E, None, 2, 2, ctypes.byref(dt)), 'DuplicateTokenEx')",
            "tdd = TDD(None)",
            "req(adv.SetTokenInformation(dt, 6, ctypes.byref(tdd), ctypes.sizeof(tdd)), 'SetTokenInformation')",
            "req(adv.ImpersonateLoggedOnUser(dt), 'ImpersonateLoggedOnUser')",
            "p = Path(sys.argv[1])",
            "req(int(__debug__) == int(sys.argv[2]), f'optimize mismatch: {__debug__} vs {sys.argv[2]}')",
            "msg = 'Cannot preserve native creation DACL without inheritable parent ACEs or a token default DACL'",
            "try:",
            "    req(adv.OpenThreadToken(k32.GetCurrentThread(), 8, True, ctypes.byref(tt)), 'OpenThreadToken')",
            "    need = dw()",
            "    adv.GetTokenInformation(tt, 6, None, 0, ctypes.byref(need))",
            "    req(need.value >= ctypes.sizeof(TDD), 'GetTokenInformation size')",
            "    buf = ctypes.create_string_buffer(need.value)",
            "    req(adv.GetTokenInformation(tt, 6, buf, need.value, ctypes.byref(need)), 'GetTokenInformation')",
            "    req(TDD.from_buffer(buf).DefaultDacl is None, 'DefaultDacl not NULL')",
            "    with patch.object(s, '_prepare_windows_publish_plan', wraps=s._prepare_windows_publish_plan) as plan_spy, \\",
            "         patch.object(s, '_rename_new_directory') as rn, \\",
            "         patch.object(Path, 'rename') as prn, \\",
            "         patch.object(s, '_finalize_windows_access') as fin, \\",
            "         patch.object(adv, 'SetNamedSecurityInfoW') as set_acl:",
            "        for fn in (lambda: s.write_new_package_directory(p / 'pkg', {'sub/f.txt': b'x'}), lambda: s.write_new_projection(p / 'proj.md', b'# null\\n')):",
            "            try:",
            "                fn()",
            "            except PermissionError as exc:",
            "                req(exc.errno == errno.EACCES and msg in str(exc) and exc.filename == str(p), repr(exc))",
            "            else:",
            "                raise RuntimeError('expected PermissionError')",
            "        req(plan_spy.call_count == 2 and rn.call_count == 0 and prn.call_count == 0 and fin.call_count == 0 and set_acl.call_count == 0, 'unexpected call counts')",
            "finally:",
            "    if tt.value:",
            "        k32.CloseHandle(tt)",
            "    if not adv.RevertToSelf():",
            "        os._exit(2)",
            "    k32.CloseHandle(dt); k32.CloseHandle(pt)",
        ))
        opt_flags = ["-" + "O" * sys.flags.optimize] if sys.flags.optimize else []
        done = subprocess.run([sys.executable, "-B", *opt_flags, "-c", child, str(parent), str(int(__debug__))],
                              cwd=builder.ROOT, capture_output=True, text=True, timeout=15, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertFalse((parent / "pkg").exists())
        self.assertFalse((parent / "proj.md").exists())
        self.assertFalse(list(parent.glob(".accord-*")))

    def test_relative_path_publication_and_volume_acl_detection(self):
        rel_dir = self.root / "rel-cwd"
        rel_dir.mkdir()
        old_cwd = os.getcwd()
        os.chdir(rel_dir)
        try:
            accord_skill_sources.write_new_projection(Path("rel-proj.md"), b"# rel\n")
            accord_skill_sources.write_new_package_directory(Path("rel-pkg"), {"a.txt": b"x"})
            self.assertEqual((rel_dir / "rel-proj.md").read_bytes(), b"# rel\n")
            self.assertEqual((rel_dir / "rel-pkg" / "a.txt").read_bytes(), b"x")
            if sys.platform == "win32":
                ref = rel_dir / "ref-rel.md"
                ref.write_bytes(b"# rel\n")
                norm = lambda s: s.replace("D:AI(", "D:(")
                self.assertEqual(norm(self._dacl(rel_dir / "rel-proj.md")), norm(self._dacl(ref)))
                orig_open = accord_skill_sources._open_win32_handle
                with patch.object(accord_skill_sources, "_open_win32_handle", wraps=orig_open) as spy:
                    self.assertTrue(accord_skill_sources._volume_has_persistent_acls(Path(".")))
                self.assertEqual(spy.call_count, 1)
                called_path = spy.call_args.args[0]
                self.assertTrue(called_path.is_absolute())
                self.assertTrue(os.path.samefile(called_path, rel_dir))
                self.assertEqual(spy.call_args.args[1:], (accord_skill_sources._FILE_READ_ATTRIBUTES,))
                self.assertEqual(spy.call_args.kwargs, {"no_reparse": False})

                k32, adv, _ = accord_skill_sources._win32_apis()
                with patch.object(k32, "GetVolumeInformationByHandleW", return_value=1), \
                     patch.object(accord_skill_sources, "_staging_directory", wraps=accord_skill_sources._staging_directory) as stg, \
                     patch.object(adv, "SetNamedSecurityInfoW") as set_acl:
                    self.assertFalse(accord_skill_sources._volume_has_persistent_acls(Path(".")))
                    for fn in (lambda: accord_skill_sources.write_new_projection(Path("no-acl.md"), b"# fat\n"),
                               lambda: accord_skill_sources.write_new_package_directory(Path("no-acl-pkg"), {"a.txt": b"x"})):
                        with self.assertRaises(OSError) as err:
                            fn()
                        self.assertEqual(err.exception.errno, errno.ENOTSUP)
                    stg.assert_not_called()
                    set_acl.assert_not_called()
                self.assertFalse((rel_dir / "no-acl.md").exists())
                self.assertFalse((rel_dir / "no-acl-pkg").exists())
                self.assertFalse(list(rel_dir.glob(".accord-*")))
        finally:
            os.chdir(old_cwd)


if __name__ == "__main__":
    unittest.main()
