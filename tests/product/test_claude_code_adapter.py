"""Check the standalone Claude candidate's sources and native event contract."""

from contextlib import contextmanager, redirect_stderr, redirect_stdout
import errno
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import accord_skill_sources
from scripts import build_claude_plugin as builder


class ClaudeCodeAdapterTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="accord-claude-")
        self.addCleanup(temporary.cleanup)
        self.market = Path(temporary.name) / "local market"
        self.package = builder.build(self.market)
        self.current = builder.ROOT / "plugins/yiyuan-accord-codex"

    def test_build_preserves_portable_guidance_and_records_versions_and_hashes(self):
        source_metadata = (builder.ROOT / builder.METADATA_SOURCE).read_bytes()
        source_manifest = json.loads(source_metadata)
        manifest = json.loads((self.package / ".claude-plugin/plugin.json").read_bytes())
        record = json.loads((self.market / "build.json").read_bytes())
        self.assertEqual(source_manifest["version"], record["accordSourceVersion"])
        self.assertEqual(sha256(source_metadata).hexdigest(), record["sources"][builder.METADATA_SOURCE])
        for field in ("description", "author", "homepage", "repository", "license", "keywords"):
            self.assertEqual(source_manifest[field], manifest[field])
        self.assertEqual(manifest["version"], record["candidateVersion"])
        self.assertTrue(manifest["version"].startswith(record["accordSourceVersion"] + "-"))
        self.assertEqual(record["sources"]["scripts/build_claude_plugin.py"],
                         sha256(Path(builder.__file__).read_bytes()).hexdigest())
        common = (builder.ROOT / builder.LIFECYCLE_SOURCE).read_bytes()
        self.assertEqual(record["sources"][builder.LIFECYCLE_SOURCE], sha256(common).hexdigest())
        self.assertNotIn(builder.CODEX_LIFECYCLE_SOURCE, record["sources"])
        self.assertFalse(any(path.startswith("plugins/yiyuan-accord-codex/") for path in record["sources"]))
        self.assertEqual(record["marketplaceSha256"],
                         sha256((self.market / ".claude-plugin/marketplace.json").read_bytes()).hexdigest())
        self.assertEqual(
            record["packageFiles"],
            {path.relative_to(self.package).as_posix(): sha256(path.read_bytes()).hexdigest()
             for path in self.package.rglob("*") if path.is_file()},
        )
        for name in builder.FOUNDATION + tuple(
                f"skills/{skill}/SKILL.md" for skill in
                ("coordinate-capabilities", "verify-and-close-outcome")):
            with self.subTest(name=name):
                self.assertEqual((self.current / name).read_bytes(), (self.package / name).read_bytes())
                source = builder.SHARED_MEMBERS[name]
                self.assertEqual(sha256((self.current / name).read_bytes()).hexdigest(), record["sources"][source])
        translation, original = (self.package / name for name in builder.FOUNDATION)
        self.assertIn(f"[Chinese source]({original.name})", translation.read_text(encoding="utf-8"))
        self.assertEqual(translation.parent, original.parent)
        continuity = (self.package / "skills/maintain-task-continuity/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Claude Code’s native history", continuity)
        self.assertIn("A lost connection does not establish whether an operation stopped or succeeded.", continuity)
        self.assertNotIn("read_task_input", continuity)
        self.assertTrue((self.package / "skills/coordinate-capabilities/references/native-capabilities.md").is_file())

    def test_coordination_skill_reads_the_foundation_only_when_missing(self):
        name = f"skills/{builder.ENTRY}/SKILL.md"
        codex = (self.current / name).read_text(encoding="utf-8")
        claude = (self.package / name).read_text(encoding="utf-8")
        source = (builder.ROOT / builder.ENTRY_SOURCE).read_text(encoding="utf-8")
        intro = source.split("<!-- accord:host-entry -->\n", 1)[1].split("\n<!-- /accord -->", 1)[0]
        self.assertEqual(1, codex.count(intro))
        self.assertEqual(codex.replace(intro, builder.CLAUDE_ENTRY), claude)
        self.assertNotIn("<!-- accord:", claude)
        self.assertIn("meta-guidance already present in this task. When it is missing, read the bundled\n"
                      "[English translation](references/meta-guidance.md) before applying these duties.", claude)

    def test_codex_coordination_projection_matches_the_packaged_skill(self):
        output = self.market.parent / "codex coordination.md"
        done = subprocess.run(
            [sys.executable, "-B", str(Path(builder.__file__)), "--codex-entry-output", str(output)],
            capture_output=True, timeout=10, check=False,
        )
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertEqual((self.current / f"skills/{builder.ENTRY}/SKILL.md").read_bytes(), output.read_bytes())

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for native Hook tests")
    def test_reordered_source_metadata_still_loads_in_the_codex_entry_hook(self):
        package = shutil.copytree(self.current, self.market.parent / "codex entry")
        source = (builder.ROOT / builder.ENTRY_SOURCE).read_bytes().splitlines(keepends=True)
        source[1], source[2] = source[2], source[1]
        marker = b"<!-- accord:scope -->\n"
        edited = b"".join(source).replace(marker, marker + b"Revised scope. ", 1)
        skill, _ = builder.compose_entry(edited)
        (package / f"skills/{builder.ENTRY}/SKILL.md").write_bytes(skill)
        done = self.invoke_hook(b'{"hook_event_name":"SessionStart","source":"startup"}', package)
        self.assertEqual(0, done.returncode, done.stderr)
        context = json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Revised scope. ", context)
        self.assertNotIn("<!-- accord:", context)

    def test_codex_lifecycle_source_matches_the_packaged_skill(self):
        output = self.market.parent / "codex lifecycle.md"
        done = subprocess.run(
            [sys.executable, "-B", str(Path(builder.__file__)), "--codex-lifecycle-output", str(output)],
            capture_output=True, timeout=10, check=False,
        )
        self.assertEqual(0, done.returncode, done.stderr)
        manifest = json.loads((self.current / ".codex-plugin/plugin.json").read_bytes())
        onboarding = manifest["extensions"]["com.openai"]["onboardingSkill"]
        self.assertEqual((self.current / onboarding).read_bytes(), output.read_bytes())
        codex = output.read_text(encoding="utf-8")
        claude = (self.package / builder.LIFECYCLE_SKILL).read_text(encoding="utf-8")
        for route in ("Settings → Hooks", "indicator beside the chat input", "`/hooks`",
                      "only while approval is pending", "Once allowed, verify the relevant Hook event"):
            with self.subTest(route=route):
                self.assertIn(route, codex)
        self.assertNotIn("Settings → Hooks", claude)

    def test_interrupted_codex_projection_is_retryable_and_preserves_existing_output(self):
        original_open = Path.open

        @contextmanager
        def fail_during_write(stream):
            with stream:
                class InterruptedWriter:
                    def write(self, data):
                        stream.write(data[:8])
                        raise OSError("simulated disk full")
                yield InterruptedWriter()

        def interrupt(path, mode="r", *args, **kwargs):
            stream = original_open(path, mode, *args, **kwargs)
            if mode in ("xb", "wb"):
                return fail_during_write(stream)
            return stream

        for flag, name in (("--codex-entry-output", f"skills/{builder.ENTRY}/SKILL.md"),
                           ("--codex-lifecycle-output", builder.LIFECYCLE_SKILL)):
            with self.subTest(flag=flag), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                output = self.market.parent / flag.lstrip("-")
                with patch.object(sys, "argv", ["build", flag, str(output)]):
                    with patch.object(Path, "open", interrupt), self.assertRaises(SystemExit) as failed:
                        builder.main()
                    self.assertEqual(1, failed.exception.code)
                    self.assertFalse(output.exists())
                    builder.main()
                    self.assertEqual((self.current / name).read_bytes(), output.read_bytes())
                    output.write_bytes(b"existing work")
                    with self.assertRaises(SystemExit) as exists:
                        builder.main()
                    self.assertEqual(1, exists.exception.code)
                    self.assertEqual(b"existing work", output.read_bytes())

    def test_projection_detects_short_writes_and_respects_a_concurrent_creator(self):
        output = self.market.parent / "result.md"
        with patch.object(Path, "write_bytes", return_value=2), self.assertRaises(OSError):
            builder.write_new_projection(output, b"complete")
        self.assertFalse(output.exists())

        write = Path.write_bytes

        def create_competing_output(staged, content):
            write(output, b"other writer")
            return write(staged, content)

        with patch.object(Path, "write_bytes", create_competing_output), self.assertRaises(FileExistsError):
            builder.write_new_projection(output, b"complete")
        self.assertEqual(b"other writer", output.read_bytes())

    def test_unavailable_atomic_publication_leaves_the_destination_free_for_retry(self):
        output = self.market.parent / "retry.md"
        operation = (Path, "rename") if os.name == "nt" else (os, "link")
        with patch.object(*operation, side_effect=OSError(errno.EPERM, "publication denied")):
            with self.assertRaises(OSError):
                builder.write_new_projection(output, b"complete")
        self.assertFalse(output.exists())
        builder.write_new_projection(output, b"complete")
        self.assertEqual(b"complete", output.read_bytes())

    def test_codex_lifecycle_edit_leaves_claude_package_unchanged(self):
        source_root = self.copy_build_sources()
        record = (self.market / "build.json").read_bytes()
        codex_skill = f"plugins/yiyuan-accord-codex/{builder.LIFECYCLE_SKILL}"
        codex_paths = (builder.CODEX_LIFECYCLE_SOURCE, codex_skill)
        for name in codex_paths:
            data = (builder.ROOT / name).read_bytes() + b"\nTemporary Codex lifecycle note.\n"
            copy = source_root / name
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(data)
        with patch.object(builder, "ROOT", source_root):
            codex = builder.build_codex_lifecycle(self.market.parent / "revised codex.md")
            rebuilt = builder.build(self.market.parent / "rebuilt market")
        self.assertEqual((source_root / codex_skill).read_bytes(), codex.read_bytes())
        self.assertEqual(record, (rebuilt.parents[1] / "build.json").read_bytes())
        for name in json.loads(record)["packageFiles"]:
            self.assertEqual((self.package / name).read_bytes(), (rebuilt / name).read_bytes(), name)

    def test_each_host_builds_from_source_without_the_peer_directory(self):
        root = self.copy_build_sources()
        self.assertFalse((root / "plugins/yiyuan-accord-codex").exists())
        script = root / "scripts/build_claude_plugin.py"
        output = self.market.parent / "without codex"
        subprocess.run([sys.executable, "-B", str(script), "--output", str(output)], check=True,
                       capture_output=True)
        expected = {p.relative_to(self.market): p.read_bytes() for p in self.market.rglob("*") if p.is_file()}
        actual = {p.relative_to(output): p.read_bytes() for p in output.rglob("*") if p.is_file()}
        self.assertEqual(expected, actual)

        (root / "plugins/yiyuan-accord-claude-code").rename(root / "withheld")
        source = root / builder.CODEX_LIFECYCLE_SOURCE
        shutil.copyfile(builder.ROOT / builder.CODEX_LIFECYCLE_SOURCE, source)
        for flag, member in (("entry", f"skills/{builder.ENTRY}/SKILL.md"),
                             ("lifecycle", builder.LIFECYCLE_SKILL)):
            dest = root / f"{flag}.md"
            subprocess.run([sys.executable, "-B", str(script), f"--codex-{flag}-output", str(dest)],
                           check=True, capture_output=True)
            self.assertEqual((self.current / member).read_bytes(), dest.read_bytes())

    def test_codex_skill_check_passes_current_files_and_reports_drift(self):
        self.assertEqual(builder.check_codex_skills(), 7)
        member = "skills/coordinate-capabilities/SKILL.md"
        source = builder.ROOT / builder.SHARED_MEMBERS[member]
        read = Path.read_bytes

        def read_changed_source(path):
            data = read(path)
            return data + b"\nNew shared duty.\n" if path == source else data

        with patch.object(Path, "read_bytes", read_changed_source):
            with self.assertRaisesRegex(ValueError, f"{member} is out of sync"):
                builder.check_codex_skills()

    def test_build_rejects_existing_market_without_editing_it(self):
        record = (self.market / "build.json").read_bytes()
        with self.assertRaises(FileExistsError):
            builder.build(self.market)
        self.assertEqual(record, (self.market / "build.json").read_bytes())

    def test_failed_member_write_publishes_neither_manifest_and_allows_retry(self):
        output = self.market.parent / "failed market"
        write_bytes = Path.write_bytes

        def fail_member(path, data):
            if path.name == "NOTICE":
                self.assertFalse((output / ".claude-plugin/marketplace.json").exists())
                self.assertFalse((output / "plugins" / builder.PACKAGE / ".claude-plugin/plugin.json").exists())
                raise OSError("simulated member write failure")
            return write_bytes(path, data)

        with patch.object(Path, "write_bytes", fail_member):
            with self.assertRaisesRegex(OSError, "simulated member write failure"):
                builder.build(output)
        self.assertFalse(output.exists())
        package = builder.build(output)
        self.assertTrue((package / ".claude-plugin/plugin.json").is_file())
        self.assertTrue((output / ".claude-plugin/marketplace.json").is_file())

    def test_failed_publication_leaves_destination_absent_and_allows_retry(self):
        output = self.market.parent / "interrupted publication"

        def fail_publish(staged, destination):
            self.assertTrue((staged / ".claude-plugin/marketplace.json").is_file())
            self.assertTrue((staged / "plugins" / builder.PACKAGE / ".claude-plugin/plugin.json").is_file())
            self.assertFalse(destination.exists())
            raise OSError("simulated publication failure")

        with patch.object(accord_skill_sources, "_rename_new_directory", fail_publish):
            with self.assertRaisesRegex(OSError, "simulated publication failure"):
                builder.build(output)
        self.assertFalse(output.exists())
        package = builder.build(output)
        self.assertTrue((package / ".claude-plugin/plugin.json").is_file())

    def test_publication_preserves_a_concurrent_destination(self):
        rename = accord_skill_sources._rename_new_directory
        for directory in (False, True):
            with self.subTest(directory=directory):
                output = self.market.parent / f"concurrent output {directory}"

                def publish(staged, destination):
                    if directory:
                        destination.mkdir()
                    else:
                        destination.write_bytes(b"independent contents")
                    return rename(staged, destination)

                with patch.object(accord_skill_sources, "_rename_new_directory", publish):
                    with self.assertRaises(FileExistsError):
                        builder.build(output)
                if directory:
                    self.assertEqual([], list(output.iterdir()))
                else:
                    self.assertEqual(b"independent contents", output.read_bytes())

    def test_cleanup_error_reports_published_package(self):
        output = self.market.parent / "completed market"

        @contextmanager
        def fail_cleanup(parent, prefix):
            staging = Path(parent) / f"{prefix}test"
            staging.mkdir()
            yield str(staging)
            shutil.rmtree(staging)
            raise OSError("cleanup failure")

        with patch.object(accord_skill_sources, "_staging_directory", fail_cleanup):
            with self.assertRaisesRegex(OSError, "Package published"):
                builder.build(output)
        self.assertTrue((output / ".claude-plugin/marketplace.json").is_file())

        proj = self.market.parent / "completed-projection.md"
        with patch.object(accord_skill_sources, "_staging_directory", fail_cleanup):
            with self.assertRaisesRegex(OSError, "Projection published"):
                accord_skill_sources.write_new_projection(proj, b"# entry\n")
        self.assertEqual(b"# entry\n", proj.read_bytes())

    def invoke_hook(self, data, package=None):
        return subprocess.run(
            ["node", str((package or self.package) / "runtime/accord-hook.cjs")], input=data, capture_output=True,
            cwd=self.market, timeout=5, check=False,
        )

    def copy_build_sources(self):
        root = self.market.parent / "source copy"
        for name in json.loads((self.market / "build.json").read_bytes())["sources"]:
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(builder.ROOT / name, target)
        return root

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for native Hook tests")
    def test_edits_follow_named_duties_through_build_and_hook(self):
        root = self.copy_build_sources()
        source = root / builder.ENTRY_SOURCE
        text = source.read_text(encoding="utf-8")
        lines = text.splitlines(keepends=True)
        lines[1], lines[2] = lines[2], lines[1]
        text = "".join(lines)
        revised = {"scope": "Apply the current scope.", "action": "Use the authorized means.",
                   "verification": "Check\nthe result.\n\n复核原件。"}
        for role, value in revised.items():
            marker = f"<!-- accord:{role} -->\n"
            original = text.split(marker, 1)[1].split("\n<!-- /accord -->", 1)[0]
            text = text.replace(marker + original, marker + value, 1)
        outside = "Verify the claimed consequence in an unrelated example."
        source.write_text(text + "\n" + outside + "\n", encoding="utf-8")
        with patch.object(builder, "ROOT", root):
            package = builder.build(self.market.parent / "reworded")
        skill = (package / f"skills/{builder.ENTRY}/SKILL.md").read_text(encoding="utf-8")
        self.assertIn(outside, skill)
        done = self.invoke_hook(b'{"hook_event_name":"SessionStart","source":"startup"}', package)
        self.assertEqual(0, done.returncode, done.stderr)
        context = json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]
        for value in revised.values():
            self.assertIn(value, context)
            self.assertIn(value, skill)
        self.assertNotIn(outside, context)
        self.assertNotIn("<!-- accord:", context)

    def test_invalid_source_or_oversized_event_fails_before_publication(self):
        root = self.copy_build_sources()
        source = root / builder.ENTRY_SOURCE
        original = source.read_text(encoding="utf-8")
        marker = "<!-- accord:scope -->\n"
        scope = original.split(marker, 1)[1].split("\n<!-- /accord -->", 1)[0]
        changes = {
            "missing": original.replace(marker, ""),
            "duplicate": original.replace("<!-- accord:action -->", "<!-- accord:scope -->"),
            "empty": original.replace(marker + scope, marker),
            "unknown": original.replace(marker, "<!-- accord:unspecified -->\n"),
            "over budget": original.replace(marker, marker + "界" * 601),
            "oversized full Skill": original + "x" * 10001,
            "incorrect identity": original.replace("name: " + builder.ENTRY, "name: different-skill", 1),
            "extra field": original.replace("name: ", "unhandled-setting: enabled\nname: ", 1),
        }
        output = self.market.parent / "retryable build"
        with patch.object(builder, "ROOT", root):
            for case, changed in changes.items():
                with self.subTest(case=case):
                    source.write_text(changed, encoding="utf-8")
                    with self.assertRaises(ValueError):
                        builder.build(output)
                    self.assertFalse(output.exists())
            source.write_text(original, encoding="utf-8")
            self.assertTrue(builder.build(output).is_dir())

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for native Hook tests")
    def test_a_longer_event_can_exceed_the_budget_while_startup_still_fits(self):
        startup = self.invoke_hook(b'{"hook_event_name":"SessionStart","source":"startup"}')
        self.assertEqual(0, startup.returncode, startup.stderr)
        context = json.loads(startup.stdout)["hookSpecificOutput"]["additionalContext"]
        padding = "x" * (1800 - len(context.encode("utf-8")))
        source = (builder.ROOT / builder.ENTRY_SOURCE).read_bytes()
        marker = b"<!-- accord:action -->\n"
        revised = source.replace(marker, marker + padding.encode("ascii"), 1)
        skill, sections = builder.compose_entry(revised, builder.CLAUDE_ENTRY)
        with self.assertRaisesRegex(ValueError, "1800-byte context budget"):
            builder.compile_entry_hook((builder.ROOT / builder.HOOK_SOURCE).read_bytes(), skill, sections)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for native Hook tests")
    def test_hook_recognizes_line_endings_and_rejects_a_damaged_or_missing_skill(self):
        skill = self.package / f"skills/{builder.ENTRY}/SKILL.md"
        original = skill.read_bytes()
        event = b'{"hook_event_name":"SessionStart","source":"startup"}'
        expected = self.invoke_hook(event)
        self.assertEqual(0, expected.returncode, expected.stderr)
        skill.write_bytes(original.replace(b"\n", b"\r\n"))
        converted = self.invoke_hook(event)
        self.assertEqual(0, converted.returncode, converted.stderr)
        self.assertEqual(expected.stdout, converted.stdout)
        for data in (original.replace(b"Claude Code", b"Other Code", 1), b"\xff", None):
            with self.subTest(damage="missing" if data is None else len(data)):
                if data is None:
                    skill.unlink()
                else:
                    skill.write_bytes(data)
                done = self.invoke_hook(event)
                self.assertNotEqual(0, done.returncode)
                self.assertEqual(b"", done.stdout)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for native Hook tests")
    def test_native_entry_events_carry_current_guidance_without_task_data(self):
        hooks = json.loads((self.package / "hooks/hooks.json").read_bytes())["hooks"]
        self.assertEqual({"SessionStart", "SubagentStart"}, set(hooks))
        self.assertEqual("node", hooks["SessionStart"][0]["hooks"][0]["command"].split()[0])
        source = (builder.ROOT / builder.ENTRY_SOURCE).read_text(encoding="utf-8")
        foundation = (self.current / builder.FOUNDATION[0]).read_bytes().decode("utf-8").strip()
        expected_duties = [source.split(f"<!-- accord:{role} -->\n", 1)[1].split("\n<!-- /accord -->", 1)[0]
                           for role in ("scope", "action", "verification")]
        sources = hooks["SessionStart"][0]["matcher"].split("|")
        events = [{"hook_event_name": "SessionStart", "source": source} for source in sources]
        events.append({"hook_event_name": "SubagentStart", "agent_id": "synthetic-id", "agent_type": "Explore"})
        for event in events:
            with self.subTest(event=event):
                data = json.dumps({**event, "prompt": "never-forward-this"}).encode()
                done = self.invoke_hook(data)
                self.assertEqual(0, done.returncode, done.stderr)
                result = json.loads(done.stdout)
                self.assertEqual({"hookSpecificOutput"}, set(result))
                output = result["hookSpecificOutput"]
                self.assertEqual(event["hook_event_name"], output["hookEventName"])
                context = output["additionalContext"]
                self.assertLessEqual(len(context.encode("utf-8")), 1800)
                for paragraph in expected_duties:
                    self.assertIn(paragraph, context)
                self.assertIn(f"{builder.PACKAGE}:{builder.ENTRY}", context)
                self.assertNotIn(foundation, context)
                self.assertNotIn("never-forward-this", context)
                self.assertNotIn("synthetic-id", context)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for native Hook tests")
    def test_unsupported_or_damaged_events_do_not_emit_guidance(self):
        for data in (
            b'{"hook_event_name":"Stop"}',
            b'{"hook_event_name":"SessionStart","source":"unknown"}',
            b'{"hook_event_name":"SessionStart","source":"__proto__"}',
            b'{"hook_event_name":"SessionStart","source":["startup"]}',
            b'{"hook_event_name":"SubagentStart","agent_type":"Explore"}',
            b'"\xff"',
            b" " * 65537,
        ):
            with self.subTest(data=data[:60]):
                done = self.invoke_hook(data)
                self.assertNotEqual(0, done.returncode)
                self.assertEqual(b"", done.stdout)

    def test_claude_projection_avoids_codex_tools_and_covers_fallback_and_transfer(self):
        codex_only = (
            "search_skill_catalog",
            "inventoryRead",
            "reviewedSkillRead",
            "skillRequest.useInCurrentTask",
            "spawn_agent",
            "send_input",
            "coordinate_task_execution",
            "accord_request_handoff",
            "inspect_task_state",
            "manage_task_state",
            "read_task_input",
            "$name",
        )
        for doc in self.package.rglob("*.md"):
            content = doc.read_text(encoding="utf-8")
            for token in codex_only:
                self.assertNotIn(token, content, f"{token} leaked into Claude {doc.name}")
        native = (self.package / "skills/coordinate-capabilities/references/native-capabilities.md").read_text(encoding="utf-8")
        self.assertIn("## Transfer responsibility", native)
        self.assertIn("fall back to available host tools", " ".join(native.split()))
