"""Fast source-contract regressions; none of these tests runs an Agent host."""

from copy import deepcopy
import hashlib
from contextlib import contextmanager
from itertools import product
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tests.product.git_fixture import owned_git_environment, scoped_environment
from yiyuan_accord.guardrails import package_builder, projection_package

from yiyuan_accord import admission, control, development
from yiyuan_accord.development import (
    DEVELOPMENT_FILE, development_contract_errors, development_is_declared,
    V5_SCHEMA, delivery_adapter_contract, development_observations,
    query_release_graph, render_development_plan, verify_development,
)


ROOT = Path(__file__).resolve().parents[2]
V4_REVISION = "cf13486db9e5d0e9a6eef2d9df187d5e0405ee88"
# Independent expectations. A new target does not acquire release authority.
SELECTED_PATCHES = tuple(f"3.3.{n}" for n in range(14, 26))
DUAL_PATCHES = tuple(v for v in SELECTED_PATCHES if int(v.split(".")[-1]) >= 22)
QUALIFICATION_PATCHES = ("3.3.21", *DUAL_PATCHES)


def historical_development():
    return json.loads(subprocess.check_output(
        ["git", "show", f"{V4_REVISION}:{DEVELOPMENT_FILE}"], cwd=ROOT,
        env=owned_git_environment(), timeout=30))


def package_sources(contract):
    for p in contract["delivery"]["hostProjections"]:
        package = projection_package(p)
        builder = package_builder(package)
        yield p, package, builder, builder.METADATA_SOURCE if builder else p["manifest"]


def overlay_current_tree(destination):
    """Carry working-tree deletions into a task-owned clone before overlaying it."""
    destination = Path(destination).resolve()
    git_env = owned_git_environment()
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=destination, env=git_env).decode("utf-8")
    removed = []
    for locator in filter(None, tracked.split("\0")):
        source = ROOT / locator
        if source.exists() or source.is_symlink():
            continue
        if not (destination / locator).resolve().is_relative_to(destination):
            raise ValueError("fixture cleanup escaped the owned repository")
        removed.append(locator)
    if removed:
        # Removing from the clone's index also keeps active-tree inventory honest.
        subprocess.run(["git", "rm", "--quiet", "--force", "--", *removed],
                       cwd=destination, env=git_env, check=True, timeout=30)
    shutil.copytree(ROOT, destination, dirs_exist_ok=True, ignore=shutil.ignore_patterns(
        ".git", ".tmp", ".remember", "__pycache__", "*.pyc"))


class WorkingTreeOverlayTests(unittest.TestCase):
    def protected_repository(self, root):
        env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
        env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        root.mkdir()
        for name in ('keep.txt', 'retired.txt'):
            (root / name).write_text('protected-' + name, encoding='utf-8')
        subprocess.run(['git', 'init', '--quiet', str(root)], env=env, check=True, timeout=30)
        subprocess.run(['git', 'add', '.'], cwd=root, env=env, check=True, timeout=30)
        return env

    def protected_bytes(self, root):
        return {name: (root / name).read_bytes() if (root / name).exists() else None
                for name in ('.git/config', '.git/index', 'keep.txt', 'retired.txt')}

    def test_overlay_git_commands_ignore_other_owned_repository_routes(self):
        for routing in ('all', 'work-tree', 'index'):
            with self.subTest(routing=routing), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary).resolve()
                protected, source, clone = (root / name for name in ('protected', 'source', 'clone'))
                clean = self.protected_repository(protected)
                source.mkdir(); clone.mkdir()
                (source / 'keep.txt').write_text('current')
                for name in ('keep.txt', 'retired.txt'):
                    (clone / name).write_text('old')
                subprocess.run(['git', 'init', '--quiet', str(clone)], env=clean, check=True, timeout=30)
                subprocess.run(['git', 'add', '.'], cwd=clone, env=clean, check=True, timeout=30)
                routes = {'GIT_DIR': str(protected / '.git'), 'GIT_WORK_TREE': str(protected),
                          'GIT_INDEX_FILE': str(protected / '.git/index')}
                if routing == 'work-tree': routes = {'GIT_WORK_TREE': routes['GIT_WORK_TREE']}
                if routing == 'index': routes = {'GIT_INDEX_FILE': routes['GIT_INDEX_FILE']}
                before = self.protected_bytes(protected)
                with scoped_environment({**clean, **routes}, clear=True), patch(__name__ + '.ROOT', source):
                    overlay_current_tree(clone)
                self.assertEqual(self.protected_bytes(protected), before)
                self.assertEqual((clone / 'keep.txt').read_text(), 'current')
                self.assertFalse((clone / 'retired.txt').exists())
                self.assertNotIn(b'retired.txt', subprocess.check_output(['git', 'ls-files'], cwd=clone, env=clean))

    def test_overlay_fixture_init_and_add_ignore_other_owned_repository(self):
        with tempfile.TemporaryDirectory() as temporary:
            protected = Path(temporary).resolve() / 'protected'
            clean = self.protected_repository(protected)
            before = self.protected_bytes(protected)
            with scoped_environment({**clean, 'GIT_DIR': str(protected / '.git'), 'GIT_WORK_TREE': str(protected),
                                     'GIT_INDEX_FILE': str(protected / '.git/index')}, clear=True):
                self.test_deleted_sources_are_not_restored_by_a_clone_overlay()
            self.assertEqual(self.protected_bytes(protected), before)

    def test_delivery_clone_fixture_ignores_other_owned_repository_routes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            protected, source = root / 'protected', root / 'source'
            clean = self.protected_repository(protected)
            self.protected_repository(source)
            (source / 'product').mkdir()
            (source / 'product/development.json').write_text('{"fixture":"owned-clone"}', encoding='utf-8')
            subprocess.run(['git', 'add', '.'], cwd=source, env=clean, check=True, timeout=30)
            subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                            'commit', '--quiet', '-m', 'Own synthetic source'],
                           cwd=source, env=clean, check=True, timeout=30)
            before = self.protected_bytes(protected)
            class OwnedClone(DevelopmentDeliveryTests):
                pass
            try:
                with scoped_environment({**clean, 'GIT_DIR': str(protected / '.git'), 'GIT_WORK_TREE': str(protected),
                                         'GIT_INDEX_FILE': str(protected / '.git/index')}, clear=True), \
                        patch(__name__ + '.ROOT', source):
                    OwnedClone.setUpClass()
                self.assertEqual(OwnedClone.contract, {'fixture': 'owned-clone'})
                self.assertTrue((OwnedClone.root / '.git').is_dir())
                self.assertEqual((OwnedClone.root / 'keep.txt').read_text(), 'protected-keep.txt')
                self.assertEqual(self.protected_bytes(protected), before)
            finally:
                OwnedClone.doClassCleanups()

    def test_deleted_sources_are_not_restored_by_a_clone_overlay(self):
        with tempfile.TemporaryDirectory() as temporary:
            git_env = owned_git_environment()
            source, clone = Path(temporary) / "source", Path(temporary) / "clone"
            source.mkdir()
            clone.mkdir()
            (source / "keep.txt").write_text("current")
            (clone / "keep.txt").write_text("old")
            (clone / "retired.txt").write_text("old-only")
            subprocess.run(["git", "init", "--quiet", str(clone)], env=git_env, check=True, timeout=30)
            subprocess.run(["git", "add", "."], cwd=clone, env=git_env, check=True, timeout=30)
            with patch(__name__ + ".ROOT", source):
                overlay_current_tree(clone)
            self.assertEqual((clone / "keep.txt").read_text(), "current")
            self.assertFalse((clone / "retired.txt").exists())
            self.assertNotIn(b"retired.txt", subprocess.check_output(["git", "ls-files"], cwd=clone, env=git_env))
            self.assertEqual((source / "keep.txt").read_text(), "current")


class ImmutableGitReadTests(unittest.TestCase):
    def test_exact_revision_reads_ignore_commit_tree_and_blob_replacements(self):
        from yiyuan_accord import control, identity
        with tempfile.TemporaryDirectory(prefix='accord-git-identity-') as temporary:
            root = Path(temporary).resolve()
            environment = owned_git_environment()

            def git(*args):
                return subprocess.check_output(['git', '-C', str(root), *args],
                    env=environment, stderr=subprocess.PIPE, timeout=30)

            def commit(content):
                (root / 'source.txt').write_bytes(content)
                git('add', '.')
                git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                    'commit', '--quiet', '-m', 'Bind synthetic source')
                return {kind: git('rev-parse', expression).decode().strip()
                        for kind, expression in (('commit', 'HEAD'), ('tree', 'HEAD^{tree}'),
                                                 ('blob', 'HEAD:source.txt'))}

            git('init', '--quiet')
            original = commit(b'original source\n')
            replacement = commit(b'replacement source\n')
            locator = original['commit'] + ':source.txt'
            for kind in ('commit', 'tree', 'blob'):
                git('replace', original[kind], replacement[kind])
                self.assertEqual(git('show', locator), b'replacement source\n')
                self.assertEqual(git('--no-replace-objects', 'show', locator), b'original source\n')
                with scoped_environment({'GIT_NO_REPLACE_OBJECTS': '0', 'GIT_NO_LAZY_FETCH': '0',
                                         'GIT_REPLACE_REF_BASE': 'refs/foreign-replacements'}):
                    before = dict(os.environ)
                    self.assertEqual(identity._git_read_environment()['GIT_NO_LAZY_FETCH'], '1')
                    reads = {
                        'bounded': identity._bounded_git_bytes(root, ['show', locator]),
                        'uncached': control._snapshot_bytes(root, 'source.txt', original['commit']),
                        'cached': control._SnapshotBlobCache().read(root, 'source.txt', original['commit']),
                    }
                    for reader, value in reads.items():
                        with self.subTest(kind=kind, reader=reader):
                            self.assertEqual(value, b'original source\n')
                    self.assertEqual(dict(os.environ), before)
                self.assertEqual(git('show', locator), b'replacement source\n')
                git('replace', '-d', original[kind])
            self.assertEqual(git('replace', '-l'), b'')


class SkillReferencePackageTests(unittest.TestCase):
    @contextmanager
    def package(self):
        from yiyuan_accord.guardrails import validate_projection_package
        definition = json.loads((ROOT / DEVELOPMENT_FILE).read_text(encoding="utf-8"))
        projection = definition["delivery"]["hostProjections"][0]
        package_path = Path(projection["manifest"]).parent.parent
        manifest = json.loads((ROOT / projection["manifest"]).read_text(encoding="utf-8"))
        assets = [(package_path / manifest["interface"][key][2:]).as_posix()
                  for key in ("composerIcon", "logo", "logoDark")]
        with tempfile.TemporaryDirectory(prefix="accord-skill-ref-tests-") as temporary:
            root = Path(temporary)
            shutil.copytree(ROOT / package_path, root / package_path)
            for name in ("LICENSE", "NOTICE"):
                shutil.copy2(ROOT / name, root / name)

            def check(references=None, supporting=None):
                return validate_projection_package(root, "codex", projection["manifest"],
                    projection["contract"], projection["skill"], projection["metadataFiles"],
                    projection["legalFiles"], assets, projection["mechanismFiles"],
                    projection["referenceFiles"] if references is None else references,
                    projection.get("supportingSkills", []) if supporting is None else supporting)

            yield root, projection, check

    def test_reference_changes_change_the_exact_package_identity(self):
        with self.package() as (root, projection, check):
            original, errors = check()
            self.assertEqual(errors, [])
            self.assertEqual(original, projection["packageSha256"])
            reference = root / projection["supportingSkills"][0]
            reference.write_text(reference.read_text(encoding="utf-8") + "\nChanged duty.\n", encoding="utf-8")
            changed, errors = check()
            self.assertEqual(errors, [])
            self.assertNotEqual(changed, original)

    def test_missing_or_undeclared_reference_is_rejected(self):
        with self.package() as (root, projection, check):
            _, errors = check(supporting=[])
            self.assertTrue(errors)
            reference = root / projection["supportingSkills"][0]
            reference.unlink()
            digest, errors = check()
            self.assertIsNone(digest)
            self.assertTrue(errors)

    def test_reference_must_be_nonempty_readable_markdown_in_its_declared_directory(self):
        with self.package() as (root, projection, check):
            reference = root / projection["supportingSkills"][0]
            for invalid in (b"", b"\xff\xfe"):
                with self.subTest(content=invalid):
                    reference.write_bytes(invalid)
                    self.assertTrue(check()[1])
            self.assertTrue(check(supporting=[projection["manifest"]])[1])

    def test_supporting_skill_identity_and_links_cannot_borrow_another_package(self):
        with self.package() as (root, projection, check):
            target = root / projection["supportingSkills"][0]
            original = target.read_text(encoding="utf-8")
            for invalid in (original.replace("name: coordinate-capabilities", "name: other"),
                            original.replace("../deliver-demand-driven-outcome/SKILL.md", "../../../outside/SKILL.md")):
                target.write_text(invalid, encoding="utf-8")
                self.assertTrue(check()[1])
            target.write_text(original, encoding="utf-8")
            self.assertEqual(check()[1], [])

    def test_optional_plain_references_remain_supported_and_bounded(self):
        with self.package() as (root, projection, check):
            locator = (Path(projection["skill"]).parent / "references/example.md").as_posix()
            target = root / locator
            target.parent.mkdir(exist_ok=True)
            target.write_text("A conditional detail.\n", encoding="utf-8")
            references = [*projection["referenceFiles"], locator]
            self.assertEqual(check(references=references)[1], [])
            self.assertTrue(check(references=[])[1])
            target.write_bytes(b"")
            self.assertTrue(check(references=references)[1])

    def test_declared_specialist_reference_is_hashed_without_accepting_other_directories(self):
        with self.package() as (root, projection, check):
            specialist = projection['supportingSkills'][0]
            locator = (Path(specialist).parent / 'references/native-capabilities.md').as_posix()
            self.assertIn(locator, projection['referenceFiles'])
            original, errors = check()
            self.assertEqual(errors, [])
            reference = root / locator
            reference.write_bytes(reference.read_bytes() + b'\nChanged native detail.\n')
            changed, errors = check()
            self.assertEqual(errors, [])
            self.assertNotEqual(changed, original)
            self.assertTrue(check(references=[r for r in projection['referenceFiles'] if r != locator])[1])
            self.assertTrue(check(supporting=[s for s in projection['supportingSkills'] if s != specialist])[1])
            outside = Path(projection['manifest']).parent.parent / 'assets/outside.md'
            (root / outside).write_text('Not a Skill reference.\n', encoding='utf-8')
            self.assertTrue(check(references=[*projection['referenceFiles'], outside.as_posix()])[1])

    def test_startup_guidance_is_an_explicit_variant_not_a_relabelled_predecessor(self):
        previous = delivery_adapter_contract("codex", "yiyuan-accord-codex", development_schema=V5_SCHEMA)
        current = delivery_adapter_contract("codex", "yiyuan-accord-codex",
                                            development_schema=V5_SCHEMA, startup_entry=True)
        self.assertNotIn("startupEntry", previous["ordinaryInputParticipation"])
        self.assertIn("startupEntry", current["ordinaryInputParticipation"])
        self.assertIn("enabled-currently-trusted-startup-hook", current["ordinaryPrerequisites"])
        self.assertEqual(previous["optionalTaskCheckpoint"], current["optionalTaskCheckpoint"])

    def test_input_notice_variant_preserves_historical_guidance_and_state_contract(self):
        options = dict(development_schema=V5_SCHEMA, startup_entry=True, meta_guidance=True)
        previous = delivery_adapter_contract("codex", "yiyuan-accord-codex", **options)
        current = delivery_adapter_contract("codex", "yiyuan-accord-codex", input_state_notice=True, **options)
        old_input, new_input = (item["ordinaryInputParticipation"] for item in (previous, current))
        self.assertEqual(old_input["effect"], "inject-necessary-task-duties-without-skill-selection-prerequisite")
        self.assertEqual(new_input["effect"], "capture-input-and-inject-bounded-state-reconciliation-notice")
        self.assertEqual(old_input["metaGuidance"], new_input["metaGuidance"])
        self.assertEqual(previous["optionalTaskCheckpoint"], current["optionalTaskCheckpoint"])
        self.assertEqual(old_input["existingCheckpoint"], new_input["existingCheckpoint"])

    def test_v332_translation_contract_preserves_both_released_predecessors(self):
        options = dict(development_schema=V5_SCHEMA, startup_entry=True, meta_guidance=True)
        foundation = lambda version: delivery_adapter_contract(
            'codex', 'yiyuan-accord-codex', package_version=version, **options
        )['ordinaryInputParticipation']['metaGuidance']
        original = foundation('3.3.0')
        translated = foundation('3.3.1')
        self.assertEqual(original['sourceSha256'],
                         '511861ec00a15e051c97221d9d62e9586856a5d659724eff2d2953f002f457bc')
        self.assertNotIn('originalSource', original)
        self.assertEqual(translated['sourceSha256'],
                         '14f33a094f14cbbe5c721808a2070058f70728c4b0d365ade3cfc7c66b89f026')
        self.assertEqual(translated['originalSourceSha256'],
                         '9f9019523491d9e41f7d3e41ee5bd3c783b0a1049fb280242959198fb88a439a')
        builds = [f'3.3.{i}' for i in range(2, 14)] + ['3.3.2-dev.1+codex.20261021091952']
        builds += [f'3.3.{i}-dev.1' for i in range(11, 14)]
        for target in SELECTED_PATCHES[:4]:
            builds.extend((target, target+'-dev.1+fixture'))
        for version in builds:
            with self.subTest(version=version):
                self.assertEqual(foundation(version), translated)

        self.assertEqual(foundation('3.3.20-dev.77+r223'), translated)
        final = foundation('3.3.20')
        self.assertEqual(foundation('3.3.21-dev.1'), final)
        self.assertEqual(foundation('3.3.21-dev.1+fixture'), final)
        current = foundation('3.3.21-dev.2+fixture')
        self.assertEqual(current, foundation('3.3.21'))
        for target, suffix in product(DUAL_PATCHES, ('-dev.1', '')):
            self.assertEqual(current, foundation(target + suffix))
        self.assertNotIn('originalSource', current)
        self.assertEqual((current['sourceLanguage'], current['translationLanguage']), ('en', 'zh-CN'))
        self.assertEqual(final['sourceSha256'], 'c11b7cc3448c185fe24911c12b1abffe620478d9bab3dd512edbdce59ed77234')
        self.assertEqual(final['originalSourceSha256'], '41024df22f72f82bb11783388275637c401fff97f7f3d0abac3c7295100ba35f')
        self.assertEqual(foundation('3.3.20-dev.78+guidance.31cb607')['sourceSha256'],
                         '1d339d9757de7bf39bef23ffb85f61ddb7b17749ce4d5965ef337bf057cd18ff')

    def test_v332_execution_tool_description_is_version_bound(self):
        options = dict(development_schema=V5_SCHEMA, native_state_mcp=True,
                       carrier_handoff=True, carrier_session=True)
        for version in ('3.3.0', '3.3.1'):
            before = delivery_adapter_contract('codex', 'yiyuan-accord-codex',
                                              package_version=version, **options)
            self.assertNotIn('executionTool', before['nativeTaskStateMcp'])
            self.assertNotIn('execution', before['nativeTaskStateMcp'])
        current = delivery_adapter_contract('codex', 'yiyuan-accord-codex',
            package_version='3.3.2-dev.1+codex.20261021091952', **options)
        older = [f'3.3.{patch}' for patch in range(3, 14)]
        older.extend(('3.3.11-dev.1', '3.3.12-dev.1', '3.3.13-dev.1', '3.3.20-dev.13+r159'))
        for target in SELECTED_PATCHES[:4]:
            older.extend((target, target + '-dev.1+fixture'))
        for version in older:
            with self.subTest(version=version):
                self.assertEqual(delivery_adapter_contract('codex', 'yiyuan-accord-codex',
                    package_version=version, **options), current)
        execution = current['nativeTaskStateMcp']
        self.assertEqual(execution['executionTool'], 'coordinate_task_execution')
        self.assertEqual(execution['execution']['entry'], 'runtime/native-task-execution.cjs')
        self.assertEqual(execution['execution']['capabilityEntry'], 'runtime/codex-capabilities.cjs')
        self.assertEqual(execution['execution']['handoffEntry'], 'runtime/external-handoff.cjs')
        self.assertEqual(execution['transportConfiguration'], {
            'envVars': ['YIYUAN_ACCORD_TASK_STATE_DIR', 'CODEX_HOME', 'CODEX_CLI_PATH'],
            'startupTimeoutSeconds': 10, 'toolTimeoutSeconds': 30,
        })
        self.assertEqual(current['behaviorEvidenceState'], 'unverified')

    def test_conditional_handoff_requires_the_current_adapter(self):
        def execution(version):
            return delivery_adapter_contract('codex', 'yiyuan-accord-codex',
                development_schema=V5_SCHEMA, native_state_mcp=True,
                package_version=version)['nativeTaskStateMcp']['execution']
        previous = execution('3.3.24')
        self.assertNotIn('conditionalPreparation', previous)
        for version in ('3.3.25-dev.1', '3.3.25'):
            with self.subTest(version=version):
                current = execution(version)
                self.assertIn('prepare-if-needed', current.pop('conditionalPreparation'))
                self.assertEqual(previous, current)

    def test_v332_mcp_query_window_and_existing_cli_selection_are_declared(self):
        configuration = json.loads((ROOT / 'plugins/yiyuan-accord-codex/.mcp.json').read_text(
            encoding='utf-8'))['mcpServers']['accord-state']
        self.assertEqual(configuration['tool_timeout_sec'], 30)
        self.assertEqual(configuration['startup_timeout_sec'], 10)
        self.assertEqual(configuration['env_vars'],
                         ['YIYUAN_ACCORD_TASK_STATE_DIR', 'CODEX_HOME', 'CODEX_CLI_PATH', 'CODEX_APP_RUNTIME_CLI_PATH'])
        self.assertNotIn('env', configuration)

    def test_v332_execution_modules_are_exact_declared_package_members(self):
        with self.package() as (root, projection, check):
            original, errors = check()
            self.assertEqual(errors, [])
            self.assertEqual(original, projection['packageSha256'])
            for name in ('codex-capabilities', 'external-handoff', 'native-task-execution'):
                locator = 'plugins/yiyuan-accord-codex/runtime/' + name + '.cjs'
                self.assertIn(locator, projection['mechanismFiles'])
                target = root / locator
                raw = target.read_bytes()
                with self.subTest(module=name):
                    target.write_bytes(raw + b'\n// changed executable dependency\n')
                    changed, errors = check()
                    self.assertEqual(errors, [])
                    self.assertNotEqual(changed, original)
                    target.unlink()
                    missing, errors = check()
                    self.assertIsNone(missing)
                    self.assertTrue(any('package declared file is unsafe' in x for x in errors))
                target.write_bytes(raw)


class NativeOnboardingContractTests(unittest.TestCase):
    SKILL = "./skills/manage-plugin-lifecycle/SKILL.md"

    def setUp(self):
        definition = json.loads((ROOT / DEVELOPMENT_FILE).read_text(encoding="utf-8"))
        self.delivery = definition["delivery"]
        self.frozen = definition["status"] == "candidate-frozen"
        self.projection = next(p for p in self.delivery["hostProjections"] if p["id"] == "codex")
        self.manifest = json.loads((ROOT / self.projection["manifest"]).read_text(encoding="utf-8"))
        self.identity = json.loads((ROOT / "product/constitution.json").read_text(
            encoding="utf-8"))["identity"]

    def errors(self, manifest, **options):
        from yiyuan_accord.guardrails import manifest_shape_errors
        return manifest_shape_errors("codex", manifest, self.identity, "yiyuan-accord",
            self.projection["interfaceDefaultPrompt"], unified_name=True, **options)

    def test_installation_commands_select_the_public_package_in_both_languages(self):
        command = "codex plugin marketplace add yiheng8023/YIYUAN-Accord"
        source = self.delivery["publicInstallationSource"]
        self.assertRegex(source, r"^[0-9a-f]{40}$")
        released = json.loads(subprocess.check_output(
            ["git", "show", f"{source}:{self.projection['manifest']}"], cwd=ROOT,
            env=owned_git_environment(), timeout=30))
        self.assertRegex(released["version"], r"^[0-9]+\.[0-9]+\.[0-9]+$")
        public_tag = f"refs/tags/v{released['version']}"
        tagged = subprocess.run(["git", "rev-parse", "--verify", public_tag + "^{commit}"],
                                cwd=ROOT, env=owned_git_environment(), timeout=30,
                                capture_output=True, text=True)
        self.assertEqual(tagged.returncode, 0, f"The validation checkout needs {public_tag}")
        self.assertEqual(tagged.stdout.strip(), source, f"{public_tag} must point to the declared public source")
        # A frozen candidate prepares its own tag before publication can create it.
        install_tag = f"refs/tags/v{self.manifest['version']}" if self.frozen else public_tag
        expected = [*command.split(), "--ref", install_tag]
        for document, count in (("README.md", 1), ("README.zh-CN.md", 1), ("docs/user-guide.md", 2)):
            with self.subTest(document=document):
                lines = (ROOT / document).read_text(encoding="utf-8").splitlines()
                commands = [line.split() for line in lines if line.lstrip().startswith(command)]
                self.assertEqual([expected] * count, commands)

    def test_3325_install_links_and_copyable_requests_preserve_publication_prerequisite(self):
        if self.delivery['version'] != '3.3.25':
            self.skipTest("Applies to the 3.3.25 installation path")
        for filename, stop in (('README.md', 'stop'), ('README.zh-CN.md', '停')):
            text = (ROOT / filename).read_text(encoding='utf-8')
            fallback = '/blob/v3.3.24/' + filename
            self.assertLess(text.index(fallback), text.index('](#install-'))
            for host, action in (('antigravity', 'yiyuan-accord-antigravity-3.3.25.zip'),
                                 ('codex', 'refs/tags/v3.3.25')):
                with self.subTest(file=filename, host=host):
                    section = text.split(f'<a id="install-{host}"></a>', 1)[1]
                    lead = section.split(action, 1)[0]
                    self.assertIn(fallback, lead)
                    prompt = next(line for line in section.splitlines() if line.startswith('> '))
                    self.assertIn('3.3.25', prompt)
                    self.assertIn(stop, prompt.lower().split(action)[0])

    def test_onboarding_is_explicit_and_preserves_the_previous_adapter_contract(self):
        options = dict(development_schema=V5_SCHEMA, startup_entry=True, meta_guidance=True,
                       input_state_notice=True)
        previous = delivery_adapter_contract("codex", "yiyuan-accord-codex", **options)
        disabled = delivery_adapter_contract("codex", "yiyuan-accord-codex",
                                            native_onboarding=False, **options)
        current = delivery_adapter_contract("codex", "yiyuan-accord-codex",
                                           native_onboarding=True, **options)
        self.assertEqual(disabled, previous)
        self.assertNotIn("nativeOnboarding", previous)
        self.assertEqual(current["nativeOnboarding"]["skill"], self.SKILL)
        self.assertEqual({key: value for key, value in current.items()
                          if key != "nativeOnboarding"}, previous)
        self.assertEqual(current["behaviorEvidenceState"], "unverified")

    def test_legacy_and_onboarding_manifest_shapes_are_separate(self):
        legacy = deepcopy(self.manifest)
        legacy.pop("extensions", None)
        before = deepcopy(legacy)
        self.assertEqual(self.errors(legacy), [])
        self.assertEqual(legacy, before)
        current = {**legacy, "extensions": {"com.openai": {"onboardingSkill": self.SKILL}}}
        self.assertEqual(self.errors(current, onboarding_skill=self.SKILL), [])
        self.assertTrue(self.errors(current))
        self.assertTrue(self.errors(legacy, onboarding_skill=self.SKILL))
        self.assertEqual(current["interface"], legacy["interface"])

    def test_onboarding_extension_rejects_unknown_fields_and_unbound_targets(self):
        legacy = deepcopy(self.manifest)
        legacy.pop("extensions", None)
        invalid = [
            None, {}, {"com.openai": {}},
            {"com.openai": {"onboardingSkill": self.SKILL}, "other.vendor": {}},
            {"com.openai": {"onboardingSkill": self.SKILL, "extra": True}},
        ]
        invalid += [{"com.openai": {"onboardingSkill": target}} for target in (
            None, "", "./skills/unknown/SKILL.md", "./../outside/SKILL.md",
            "/skills/manage-plugin-lifecycle/SKILL.md", "./skills/manage-plugin-lifecycle/../SKILL.md",
        )]
        for extension in invalid:
            with self.subTest(extension=extension):
                self.assertTrue(self.errors({**legacy, "extensions": extension},
                                            onboarding_skill=self.SKILL))


class ClaudeUpdateInspectionTests(unittest.TestCase):
    def run_fixture(self, **conditions):
        expected_validations = conditions.pop("expectedValidations", 1)
        request_overrides = conditions.pop("request", {})
        node = shutil.which("node")
        self.assertIsNotNone(node, "the existing delivered Hook already requires Node")
        with tempfile.TemporaryDirectory(prefix="accord-inspection-") as temporary:
            root = Path(temporary).resolve()
            # Preserve the regression against its immutable historical implementation.
            inspector = root / "historical-inspect-plugin-update.cjs"
            inspector.write_bytes(subprocess.check_output([
                "git", "show", f"{V4_REVISION}:plugins/yiyuan-accord-claude/runtime/inspect-plugin-update.cjs"
            ], cwd=ROOT, env=owned_git_environment(), timeout=30))
            market, source, installed = root / "market", root / "market/plugins/target", root / "installed"
            for directory in (market / ".claude-plugin", source / ".claude-plugin", installed / ".claude-plugin"):
                directory.mkdir(parents=True, exist_ok=True)
            entry = {"name": "target", "source": "./plugins/target", **conditions.pop("entry", {})}
            (market / ".claude-plugin/marketplace.json").write_text(json.dumps({
                "name": "fixture", "plugins": [entry]}))
            (source / ".claude-plugin/plugin.json").write_text(
                json.dumps({"name": conditions.get("sourceName", "target"), "version": "1.1.0"})
                if conditions.get("validSource") else '{"name":"target",')
            if conditions.get("sourceBom"):
                manifest = source / ".claude-plugin/plugin.json"
                manifest.write_bytes(b"\xef\xbb\xbf" + manifest.read_bytes())
            (installed / ".claude-plugin/plugin.json").write_text(json.dumps({
                "name": "target", "version": conditions.get("currentVersion", "1.0.0")}))
            (installed / "retained.txt").write_bytes(b"prior payload\n")
            state = {"market": str(market), "source": str(source), "installed": str(installed), **conditions}
            (root / "state.json").write_text(json.dumps(state))
            cli = root / "native-fixture.cjs"
            cli.write_text('''const fs = require('node:fs');
const path = require('node:path');
const root = __dirname, state = JSON.parse(fs.readFileSync(path.join(root, 'state.json')));
const args = process.argv.slice(2);
fs.appendFileSync(path.join(root, 'calls.jsonl'), JSON.stringify(args) + '\\n');
const calls = fs.readFileSync(path.join(root, 'calls.jsonl'), 'utf8').trim().split('\\n').map(JSON.parse);
if (state.truncateAfterValidation && args[1] !== 'validate' && calls.some(a => a[1] === 'validate')) {
  process.stdout.write('[{"name":'); process.exit(0);
}
if (args.join(' ') === 'plugin marketplace list --json') {
  console.log(JSON.stringify([{name: 'fixture', source: 'directory', path: state.market, installLocation: state.market}]));
} else if (args.join(' ') === 'plugin list --json') {
  console.log(JSON.stringify([{id: 'target@fixture', scope: 'user', version: '1.0.0', installPath: state.installed}]));
} else if (args.length === 4 && args[0] === 'plugin' && args[1] === 'validate' && args[3] === '--json') {
  if (state.validationUnavailable) { console.error('inspection unavailable'); process.exit(7); }
  let success = true;
  try { JSON.parse(fs.readFileSync(path.join(args[2], '.claude-plugin/plugin.json'), 'utf8').replace(/^\\uFEFF/, '')); }
  catch { success = !!state.validationSucceeds; }
  process.exitCode = success ? 0 : 1;
  const file = path.join(args[2], '.claude-plugin/plugin.json');
  console.log(JSON.stringify({success, strict: false, target: state.validationTarget || file,
    manifest: {file, type: 'plugin', errors: success ? [] : [{message: 'Invalid JSON syntax'}], warnings: [], notes: []}, contents: []}));
  if (state.sourceDrift) fs.writeFileSync(path.join(state.source, '.claude-plugin/plugin.json'), '{"name":"target"}');
} else { fs.writeFileSync(path.join(state.installed, 'unexpected-mutation'), 'wrong operation'); process.exitCode = 9; }
''', encoding="utf-8")
            request = root / "request.json"
            request.write_text(json.dumps({"cli": [node, str(cli)], "plugin": "target@fixture", "scope": "user", **request_overrides}))
            result = subprocess.run([node, str(inspector),
                                     str(request)], cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=40)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            calls_path = root / "calls.jsonl"
            self.assertTrue(calls_path.is_file(),
                            f"native fixture produced no calls log; inspection report: {json.dumps(report)}")
            calls = [json.loads(line) for line in calls_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(sum(call == ["plugin", "validate", str(source), "--json"] for call in calls), expected_validations)
            self.assertFalse(any("update" in call or "install" in call for call in calls))
            self.assertEqual((installed / "retained.txt").read_bytes(), b"prior payload\n")
            self.assertEqual({p.relative_to(installed).as_posix() for p in installed.rglob('*') if p.is_file()},
                             {"retained.txt", ".claude-plugin/plugin.json"})
            return report, str(source)

    def test_invalid_native_resolved_source_finishes_with_hold_and_preserves_target(self):
        report, source = self.run_fixture()
        self.assertEqual(report["status"], "hold")
        self.assertEqual(report["reason"], "native-validation-rejected")
        self.assertFalse(report["sourceManifestJsonValid"])
        self.assertEqual(report["source"]["path"], source)
        self.assertTrue(report["poststate"]["targetMatchesBefore"])

    def test_native_success_cannot_override_observed_invalid_source(self):
        report, _ = self.run_fixture(validationSucceeds=True)
        self.assertEqual(report["status"], "unknown")
        self.assertEqual(report["reason"], "conflicting-validation-result")
        self.assertFalse(report["sourceManifestJsonValid"])
        self.assertTrue(report["nativeValidationPassed"])

    def test_marketplace_components_cannot_be_ignored_by_directory_only_inspection(self):
        report, _ = self.run_fixture(entry={"hooks": {"PreToolUse": []}}, expectedValidations=0)
        self.assertEqual(report["status"], "unknown")
        self.assertEqual(report["reason"], "unsupported-entry-overrides")

    def test_source_drift_preserves_the_earlier_invalid_fact_but_is_unknown(self):
        report, _ = self.run_fixture(sourceDrift=True)
        self.assertEqual(report["status"], "unknown")
        self.assertEqual(report["reason"], "observed-state-drift")
        self.assertFalse(report["sourceManifestJsonValid"])
        self.assertFalse(report["poststate"]["sourceMatchesBefore"])

    def test_unreadable_poststate_preserves_the_native_failure(self):
        report, _ = self.run_fixture(truncateAfterValidation=True)
        self.assertEqual(report["status"], "unknown")
        self.assertEqual(report["failedStage"], "locate-after")
        self.assertFalse(report["sourceManifestJsonValid"])
        self.assertFalse(report["nativeValidationPassed"])
        validation = next(item for item in report["nativeCalls"] if item["arguments"][1] == "validate")
        self.assertEqual(validation["exitCode"], 1)

    def test_valid_inspection_is_not_approval_and_expected_identity_still_binds(self):
        report, _ = self.run_fixture(validSource=True)
        self.assertEqual(report["status"], "inspection-complete")
        self.assertIsNone(report["expectedSourceMatches"])
        report, _ = self.run_fixture(validSource=True, request={"expectedSourceSha256": "0" * 64})
        self.assertEqual(report["status"], "hold")
        self.assertEqual(report["reason"], "expected-source-mismatch")

    def test_valid_json_does_not_prove_the_requested_source_or_current_identity(self):
        for conditions in ({"sourceName": "other"}, {"currentVersion": "0.9.0"}):
            with self.subTest(conditions=conditions):
                report, _ = self.run_fixture(validSource=True, **conditions)
                self.assertEqual(report["status"], "unknown")
                self.assertEqual(report["reason"], "plugin-identity-mismatch")

    def test_unavailable_validator_is_not_reported_as_source_rejection(self):
        report, _ = self.run_fixture(validSource=True, validationUnavailable=True)
        self.assertEqual(report["status"], "unknown")
        self.assertEqual(report["reason"], "native-validation-inconclusive")
        report, _ = self.run_fixture(validSource=True, validationTarget="different-target")
        self.assertEqual(report["status"], "unknown")
        self.assertFalse(report["nativeValidationReportMatches"])

    def test_supported_manifest_encoding_does_not_manufacture_an_invalid_fact(self):
        report, _ = self.run_fixture(validSource=True, sourceBom=True)
        self.assertEqual(report["status"], "inspection-complete")
        self.assertTrue(report["sourceManifestJsonValid"])


class ContractTestCase(unittest.TestCase):
    def setUp(self):
        self.tasks = [task["id"] for task in json.loads(
            (ROOT / "evals/golden-tasks.json").read_text(encoding="utf-8")
        )["tasks"]]

    def errors(self, contract):
        return development_contract_errors(contract, self.tasks)

    @contextmanager
    def rejected_change(self):
        altered = deepcopy(self.contract)
        yield altered
        self.assertTrue(self.errors(altered))


class DevelopmentContractTests(ContractTestCase):
    def setUp(self):
        super().setUp()
        self.contract = historical_development()

    def test_current_mapping_is_valid_but_not_behavior_or_release(self):
        for name in ("program", "acceptance", "reshaping-guidance"):
            text = (ROOT / f"product/{name}.json").read_text(encoding="utf-8")
            self.assertFalse(any(term in text for term in (
                '"goalModePrompt"', '"canonicalGoalObjectiveSha256"')), name)
        report = verify_development(ROOT)
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(report["dutiesMapped"], 13)
        self.assertEqual(report["goldenTasksCovered"], len(self.tasks))
        self.assertFalse(report["functionalCompletion"])
        self.assertFalse(report["candidateEligible"])
        self.assertEqual(report["currentHostBehavior"], "unverified")
        current = json.loads((ROOT / DEVELOPMENT_FILE).read_text(encoding='utf-8'))
        expected_intent = ('conditional-v3.3-release-after-acceptance'
            if current['authority']['conditionalRelease']['decision'] == 'user-authorized-after-acceptance'
            else 'not-authorized')
        self.assertEqual(report["releaseIntent"], expected_intent)

    def test_conditional_release_requires_commit_push_and_remaining_evidence(self):
        with self.rejected_change() as altered:
            altered["authority"]["conditionalRelease"]["ready"] = True
        with self.rejected_change() as altered:
            altered["authority"]["conditionalRelease"]["conditions"] = ["some-check"]
        for condition in self.contract["authority"]["conditionalRelease"]["conditions"]:
            with self.subTest(removed=condition):
                altered = deepcopy(self.contract)
                altered["authority"]["conditionalRelease"]["conditions"].remove(condition)
                self.assertTrue(self.errors(altered), "bound publication condition was lost")

    def test_release_plan_follows_bound_conditions_without_freezing_extra_guards(self):
        altered = deepcopy(self.contract)
        conditions = altered["authority"]["conditionalRelease"]["conditions"]
        conditions.reverse()
        conditions.append("additional task-bound release check")
        self.assertFalse(self.errors(altered))
        plan = render_development_plan(altered)
        self.assertIn("additional task-bound release check", plan)
        self.assertLess(plan.index("更新日志与精确候选及证据相符"),
                        plan.index("完整改动已提交并推送精确候选"))

    def test_capability_matrix_requires_sources_conditions_and_complete_duty_mapping(self):
        cases = [
            ("scope", "runtime-ready"), ("reviewedAt", "yesterday"),
            ("reviewedAt", "2026-09-05T00:45:00"), ("reviewedAt", None),
            ("refreshRule", ""), ("runtimeGap", ""), ("localObservations", []),
            ("native", []), ("accord", []),
        ]
        for field, value in cases:
            with self.subTest(field=field, value=value), self.rejected_change() as altered:
                altered["capabilityMap"][field] = value
        for collection, field, value in (
            ("native", "officialSource", "https://unrelated.example/capability"),
            ("native", "officialSource", "https://[invalid"),
            ("native", "host", "new-host"), ("native", "conditions", ""),
            ("native", "currentEffect", "verified"),
            ("native", "layer", "universal-guarantee"),
            ("native", "localObservationIds", ["missing"]),
            ("native", "localObservationIds", ["claude-cli-help"]),
            ("accord", "nativeIds", ["missing"]), ("accord", "nextProbe", ""),
            ("accord", "assessment", "verified"),
            ("localObservations", "subject", ""), ("localObservations", "claimLimit", ""),
        ):
            with self.subTest(collection=collection, field=field, value=value), self.rejected_change() as altered:
                altered["capabilityMap"][collection][0][field] = value
        for collection in ("native", "accord", "localObservations"):
            with self.rejected_change() as altered:
                altered["capabilityMap"][collection].append(deepcopy(altered["capabilityMap"][collection][0]))

    def test_entry_surfaces_cannot_promote_shared_engine_or_installation_to_effect(self):
        for field, value in (("rule", ""), ("reviewedAt", "yesterday"),
                             ("reviewedAt", "2026-09-05T00:00:00"), ("rows", []),
                             ("rows", None), ("rows", [None])):
            with self.rejected_change() as altered:
                altered["capabilityMap"]["entrySurfaces"][field] = value
        for field, value in (("host", "new-vendor"), ("host", []),
                             ("officialSource", "https://unrelated.example"),
                             ("officialSource", "https://[invalid"),
                             ("execution", ""), ("environment", ""),
                             ("observation", ""), ("currentEffect", "verified")):
            with self.rejected_change() as altered:
                altered["capabilityMap"]["entrySurfaces"]["rows"][0][field] = value
        with self.rejected_change() as altered:
            rows = altered["capabilityMap"]["entrySurfaces"]["rows"]
            rows.append(deepcopy(rows[0]))

    def test_entry_surface_set_is_revisable_and_visible_from_one_source(self):
        altered = deepcopy(self.contract)
        entries = altered["capabilityMap"]["entrySurfaces"]
        entries["rule"] = "Bind the actual execution surface."
        row = deepcopy(entries["rows"][0])
        row.update(id="newly-reviewed-entry", name="Newly reviewed entry")
        entries["rows"].append(row)
        self.assertEqual(self.errors(altered), [])
        rendered = render_development_plan(altered)
        self.assertIn(entries["rule"], rendered)
        for row in entries["rows"]:
            self.assertIn(row["name"], rendered)
            self.assertIn(row["environment"], rendered)
            self.assertIn(row["observation"], rendered)

    def test_shared_capability_mapping_does_not_force_a_native_route_or_a_runtime(self):
        altered = deepcopy(self.contract)
        altered["capabilityMap"]["accord"][0]["nativeIds"] = []
        altered["capabilityMap"]["accord"][0]["role"] = "No sufficient native candidate demonstrated; inspect the gap."
        self.assertEqual(self.errors(altered), [])
        for field, value in (("runtimeRequirement", ""),):
            with self.rejected_change() as altered:
                altered["implementation"][field] = value
        with self.rejected_change() as altered:
            altered["implementation"]["modelSelection"]["capabilityRefs"] = ["missing"]

    def test_plan_mapping_cannot_lose_a_function_or_an_acceptance_exit(self):
        for field, value in (("duties", ["unknown-function"]), ("procedure", ""),
                             ("exit", ""), ("state", "published")):
            with self.rejected_change() as altered:
                altered["systemOptimization"]["workSequence"][0][field] = value
        with self.rejected_change() as altered:
            for stage in altered["systemOptimization"]["workSequence"]:
                stage["duties"] = [item for item in stage["duties"] if item != "verification-and-value"]

    def test_work_sequence_can_change_shape_without_losing_acceptance(self):
        altered = deepcopy(self.contract)
        stages = altered["systemOptimization"]["workSequence"]
        extra = deepcopy(stages[0])
        extra["id"] = "bounded-source-counterexample"
        extra["title"] = "A newly evidenced source check"
        extra["state"] = "pending"
        stages.insert(1, extra)
        self.assertEqual(self.errors(altered), [])
        removed = stages.pop(0)
        stages[0]["duties"] = sorted(set(stages[0]["duties"] + removed["duties"]))
        removed = stages.pop(1)
        stages[0]["duties"] = sorted(set(stages[0]["duties"] + removed["duties"]))
        self.assertEqual(len(stages), len(self.contract["systemOptimization"]["workSequence"]) - 1)
        self.assertEqual(self.errors(altered), [])

    def test_quality_floor_cannot_be_listed_without_an_execution_stage(self):
        altered = deepcopy(self.contract)
        axes = [axis["id"] for axis in altered["systemOptimization"]["qualityAxes"]]
        for stage in altered["systemOptimization"]["workSequence"]:
            stage["qualityAxes"] = axes[:]
        self.assertEqual(self.errors(altered), [])
        for stage in altered["systemOptimization"]["workSequence"]:
            stage["qualityAxes"].remove("maintainability-and-resource-cost")
        self.assertTrue(self.errors(altered))

    def test_complexity_targets_remain_explicit_positive_integers(self):
        current = json.loads((ROOT / DEVELOPMENT_FILE).read_text(encoding="utf-8"))
        fields = ("maxTrackedFiles", "maxProductCodeAndTestBytes", "maxPrimaryInstructionBytes")
        for source, field in product((self.contract, current), fields):
            altered = deepcopy(source)
            budget = altered["changeBoundary"]["complexityBudget"]
            budget[field] = 28000
            self.assertEqual(self.errors(altered), [])
            for value in (None, True, 0, -1, "28000"):
                with self.subTest(schema=source["schema"], field=field, value=value):
                    budget[field] = value
                    self.assertTrue(self.errors(altered))
            del budget[field]
            self.assertTrue(self.errors(altered))

    def test_old_development_schema_cannot_claim_the_new_mapping_contract(self):
        altered = deepcopy(self.contract)
        for version in (2, 3):
            altered["schema"] = f"yiyuan-accord-development/v{version}"
            self.assertTrue(self.errors(altered))

    def test_plan_exposes_current_admission_scope_and_not_a_pass_ledger(self):
        policy = self.contract["acceptance"]["admission"]
        policy["rule"] = "Fixture source and scope rule; this is not functional evidence."
        rendered = render_development_plan(self.contract)
        self.assertTrue(policy["rule"] in rendered, "source admission rule missing from plan")
        self.assertTrue(policy["schema"] in rendered, "admission version missing from plan")
        for claim, ids in policy["requiredCoverage"].items():
            self.assertTrue(claim in rendered, claim)
            for scope_id in ids:
                self.assertTrue(scope_id in rendered, scope_id)

    def test_current_admission_policy_requires_bounded_explicit_definitions(self):
        for field, value in (("schema", "yiyuan-accord-evidence-admission/v1"), ("rule", ""),
                             ("reviewMaxAgeSeconds", True), ("scopes", {}), ("cases", [{}]),
                             ("requiredCoverage", {}), ("requiredCoverage", [])):
            altered = deepcopy(self.contract)
            altered["acceptance"]["admission"][field] = value
            self.assertTrue(self.errors(altered), field)
        for value in ([], None, [["nested"]], [""], ["x", "x"], ["x"] * 129):
            altered = deepcopy(self.contract)
            altered["acceptance"]["admission"]["requiredCoverage"]["function"] = value
            self.assertTrue(self.errors(altered), value)

    def test_quality_mapping_rejects_missing_malformed_or_unknown_references(self):
        for value in (None, {}, [], ["unknown-quality"], [["nested"]],
                      ["functional-coverage", "functional-coverage"]):
            with self.subTest(value=value), self.rejected_change() as altered:
                altered["systemOptimization"]["workSequence"][0]["qualityAxes"] = value
        with self.rejected_change() as altered:
            del altered["systemOptimization"]["workSequence"][0]["qualityAxes"]
        with self.rejected_change() as altered:
            altered["systemOptimization"]["qualityAxes"][0]["name"] = ""

    def test_quality_plan_follows_source_floor_and_stage_allocation(self):
        altered = deepcopy(self.contract)
        axis = altered["systemOptimization"]["qualityAxes"][-1]
        axis.update(name="Revised maintenance need", floor="Bounded verification cost.")
        stages = altered["systemOptimization"]["workSequence"]
        for stage in stages:
            stage["qualityAxes"] = [item for item in stage["qualityAxes"] if item != axis["id"]]
        stages[0]["qualityAxes"].append(axis["id"])
        self.assertEqual(self.errors(altered), [])
        rendered = render_development_plan(altered)
        self.assertIn(f"| {axis['name']} | {axis['floor']} | {stages[0]['title']} | 未验证 |", rendered)
        self.assertIn(altered["systemOptimization"]["rule"], rendered)

    def test_isolation_is_not_a_clean_host_product_requirement(self):
        for field, value in (("cleanHostRequiredForProduct", True),
                             ("evaluationRule", ""), ("selfUseBoundary", ""),
                             ("arms", []), ("adaptationScenarios", [])):
            with self.rejected_change() as altered:
                altered["environmentControl"][field] = value

    def test_visible_plan_is_derived_and_stale_progress_is_rejected(self):
        original = development._bounded_regular_bytes
        expected = development.render_development_plan(self.contract)
        self.assertEqual((ROOT / development.PLAN_FILE).read_text(encoding="utf-8"), expected)
        legacy_program = subprocess.check_output(
            ["git", "show", f"{V4_REVISION}:product/program.json"], cwd=ROOT,
            env=owned_git_environment(), timeout=30)

        def stale(path):
            if path == ROOT / DEVELOPMENT_FILE:
                return json.dumps(self.contract).encode(), None
            if path == ROOT / "product/program.json":
                return legacy_program, None
            if path == ROOT / development.PLAN_FILE:
                return b"stale progress\n", None
            return original(path)

        with patch.object(development, "_bounded_regular_bytes", side_effect=stale):
            self.assertNotIn("historical reference retirement changed", verify_development(ROOT)["errors"])
            self.assertIn("visible plan is missing or out of sync with the development contract",
                          verify_development(ROOT)["errors"])

    def test_visible_environment_policy_follows_current_source(self):
        altered = deepcopy(self.contract)
        policy = "Inspect only the currently consequential environment fields."
        altered["environmentControl"]["handlingRule"] = policy
        rendered = render_development_plan(altered)
        self.assertIn(policy, rendered)
        self.assertNotIn("核对全局、父目录与项目的 AGENTS.md、config.toml 等全部生效配置", rendered)

    def test_visible_coverage_follows_revised_acceptance_not_a_fixed_issue_list(self):
        altered = deepcopy(self.contract)
        altered["acceptance"]["coverageRule"] = "Discover unlisted gaps in the required outcomes."
        self.assertIn(altered["acceptance"]["coverageRule"], render_development_plan(altered))

    def test_contextual_variation_and_order_are_not_frozen(self):
        altered = deepcopy(self.contract)
        altered["source"]["variables"].append("future-host-surface")
        altered["implementation"]["modes"].reverse()
        altered["acceptance"]["duties"].reverse()
        altered["acceptance"]["duties"][0]["normalEntry"] = "A future supported host's suitable executor."
        self.assertEqual(self.errors(altered), [])

    def test_development_target_does_not_expand_hosts_or_claim_publication(self):
        for field, value in (("targetVersion", "latest"), ("targetVersion", True),
                             ("versionState", "published"),
                             ("existingHosts", ["codex"]),
                             ("existingHosts", ["codex", "claude-code", "new-host"]),
                             ("additionalHostAdaptation", "enabled")):
            with self.subTest(field=field, value=value), self.rejected_change() as altered:
                altered["cycle"][field] = value

    def test_final_candidate_freeze_keeps_external_qualification_required(self):
        candidate = deepcopy(self.contract)
        candidate["status"] = "candidate-frozen"
        candidate["cycle"]["versionState"] = "final-candidate-not-publication-proof"
        candidate["delivery"]["version"] = candidate["cycle"]["targetVersion"]
        for projection in candidate["delivery"]["hostProjections"]:
            projection["packageVersion"] = candidate["delivery"]["version"]
        self.assertEqual(self.errors(candidate), [])
        self.assertIn("版本冻结不证明外部验收或发布", render_development_plan(candidate))
        for section, field in (("authority", "conditionalRelease"), ("claimCeiling", "candidateEligible"),
                               ("claimCeiling", "functionalCompletion")):
            altered = deepcopy(candidate)
            if section == "authority":
                altered[section][field]["ready"] = True
            else:
                altered[section][field] = True
            self.assertTrue(self.errors(altered))
        for section, field, value in (("cycle", "versionState", "published"),
                                       ("cycle", "versionState", "development-target-not-published"),
                                       ("delivery", "version", "3.2.0-dev.17"),
                                       ("delivery", "version", "3.3.0")):
            altered = deepcopy(candidate)
            altered[section][field] = value
            self.assertTrue(self.errors(altered))
        altered = deepcopy(candidate)
        altered["status"] = "in-development"
        self.assertTrue(self.errors(altered))
        for malformed in (None, [], "published"):
            altered = deepcopy(candidate)
            altered["authority"]["conditionalRelease"] = malformed
            self.assertTrue(self.errors(altered))

    def test_patch_cycle_requires_matching_bounded_release_authority(self):
        for target in ("3.2.0", "3.2.1"):
            with self.subTest(target=target):
                altered = deepcopy(self.contract)
                altered["status"] = "in-development"
                altered["cycle"]["targetVersion"] = target
                altered["cycle"]["versionState"] = "development-target-not-published"
                altered["authority"]["conditionalRelease"]["target"] = target
                altered["delivery"]["version"] = target + "-dev.1"
                for projection in altered["delivery"]["hostProjections"]:
                    projection["packageVersion"] = altered["delivery"]["version"]
                self.assertEqual(self.errors(altered), [])
                self.assertIn(f"Accord {target} 开发计划", render_development_plan(altered))
                altered["authority"]["conditionalRelease"]["target"] = (
                    "3.2.1" if target == "3.2.0" else "3.2.0")
                self.assertIn("conditional release target must match", " ".join(self.errors(altered)))
        altered["cycle"]["targetVersion"] = "3.3.0"
        altered["authority"]["conditionalRelease"]["target"] = "3.3.0"
        altered["delivery"]["version"] = "3.3.0-dev.1"
        for projection in altered["delivery"]["hostProjections"]:
            projection["packageVersion"] = altered["delivery"]["version"]
        self.assertTrue(self.errors(altered), "future planning is not release authority")

    def test_development_package_phase_remains_valid_after_candidate_support(self):
        altered = deepcopy(self.contract)
        altered["status"] = "in-development"
        altered["cycle"]["versionState"] = "development-target-not-published"
        altered["delivery"]["version"] = altered["cycle"]["targetVersion"] + "-dev.17"
        for projection in altered["delivery"]["hostProjections"]:
            projection["packageVersion"] = altered["delivery"]["version"]
        self.assertEqual(self.errors(altered), [])
        altered["status"] = "candidate-frozen"
        self.assertTrue(self.errors(altered))

    def test_development_build_metadata_never_promotes_publication_or_accepts_paths(self):
        for suffix, valid in (("+codex.20260920015610", True), ("+build-1.0", True),
                              ("+", False), ("+codex..x", False), ("+../escape", False)):
            with self.subTest(suffix=suffix):
                altered = deepcopy(self.contract)
                altered['status'] = 'in-development'
                altered['cycle']['versionState'] = 'development-target-not-published'
                version = altered['cycle']['targetVersion'] + '-dev.1' + suffix
                altered['delivery']['version'] = version
                for projection in altered['delivery']['hostProjections']:
                    projection['packageVersion'] = version
                self.assertEqual(not self.errors(altered), valid)
                if valid:
                    altered['status'] = 'candidate-frozen'
                    self.assertTrue(self.errors(altered))

    def test_system_floors_cannot_be_deleted_averaged_or_promoted(self):
        for field, value in (("aggregation", "weighted-average"),
                             ("qualityAxes", self.contract["systemOptimization"]["qualityAxes"][:-1]),
                             ("rule", "")):
            with self.subTest(field=field), self.rejected_change() as altered:
                altered["systemOptimization"][field] = value
        for field, value in (("id", []), ("id", {}), ("floor", ""),
                             ("assessment", "verified")):
            with self.subTest(field=field, value=value), self.rejected_change() as altered:
                altered["systemOptimization"]["qualityAxes"][0][field] = value

    def test_local_strategy_cannot_become_a_global_invariant(self):
        altered = deepcopy(self.contract)
        altered["source"]["globalInvariants"].append({
            "id": "always-use-a-hook", "scope": "global", "meaning": "fixture",
        })
        self.assertIn("only the compliance boundary", " ".join(self.errors(altered)))

    def test_supporting_principles_require_their_safety_and_functional_floor(self):
        for field, value in (("class", "global"), ("precondition", ""),
                             ("subtraction", ""), ("restraint", ""),
                             ("fallback", ""), ("gapFilling", "")):
            with self.subTest(field=field), self.rejected_change() as altered:
                altered["supportingPrinciples"][field] = value

    def test_form_bias_and_cost_before_function_are_rejected(self):
        for field, value in (("runtimeEligible", False), ("formNeutral", False),
                             ("mandatoryMechanisms", ["pure-core"]),
                             ("mandatoryMechanisms", ["synchronous-hook"]),
                             ("selectionOrder", list(reversed(
                                 self.contract["implementation"]["selectionOrder"]))),
                             ("modes", ["accord-contained"])):
            with self.subTest(field=field, value=value), self.rejected_change() as altered:
                altered["implementation"][field] = value

    def test_accounting_stop_function_outcome_and_value_stay_distinct(self):
        for state in self.contract["source"]["successStates"]:
            with self.subTest(state=state):
                altered = deepcopy(self.contract)
                del altered["source"]["successStates"][state]
                self.assertIn("must remain distinct", " ".join(self.errors(altered)))

    def test_model_routing_binds_both_roles_and_observed_execution(self):
        for field, value in (("roles", ["main-agent"]), ("selection", ""),
                             ("authority", ""), ("nativeReplacement", ""),
                             ("verification", ""), ("failureOracle", "")):
            with self.rejected_change() as altered:
                altered["implementation"]["modelSelection"][field] = value

    def test_every_inherited_function_requires_a_disposition_even_if_tasks_overlap(self):
        for duty in self.contract["acceptance"]["duties"]:
            with self.subTest(duty=duty["id"]):
                altered = deepcopy(self.contract)
                altered["acceptance"]["duties"] = [
                    item for item in altered["acceptance"]["duties"]
                    if item["id"] != duty["id"]
                ]
                self.assertIn("functional responsibility coverage", " ".join(self.errors(altered)))

    def test_a_function_can_retire_with_a_reason_and_reconciled_acceptance(self):
        altered = deepcopy(self.contract)
        duty = next(item for item in altered["acceptance"]["duties"] if item["id"] == "native-replacement-and-retirement")
        altered["acceptance"]["duties"].remove(duty)
        altered["acceptance"]["retiredDuties"] = [{
            "id": duty["id"], "goldenTasks": duty["goldenTasks"],
            "reason": "Fixture: merge native replacement into context-dependent routing.",
            "acceptanceChange": "Fixture: routing now owns sufficient replacement, failure and cleanup.",
        }]
        for item in (altered["systemOptimization"]["workSequence"]
                     + altered["environmentControl"]["adaptationScenarios"]
                     + altered["acceptance"]["admission"]["scopes"]
                     + altered["acceptance"]["admission"]["cases"]):
            item["duties"] = list(dict.fromkeys(
                "relations-routing-and-form" if key == duty["id"] else key for key in item["duties"]
            ))
        self.assertTrue(self.errors(altered))  # Stale capability consumer still refers to the retired duty.
        rows = altered["capabilityMap"]["accord"]
        retired_row = next(row for row in rows if row["dutyId"] == duty["id"])
        routing = next(row for row in rows if row["dutyId"] == "relations-routing-and-form")
        routing["nativeIds"] = sorted(set(routing["nativeIds"] + retired_row["nativeIds"]))
        routing["role"] += " " + retired_row["role"]
        routing["nextProbe"] += " " + retired_row["nextProbe"]
        rows.remove(retired_row)
        self.assertEqual(self.errors(altered), [])
        altered["acceptance"]["retiredDuties"][0]["acceptanceChange"] = ""
        self.assertTrue(self.errors(altered))

    def test_entry_effect_failure_and_dependency_are_required(self):
        for field, value in (("normalEntry", ""), ("requiredOutcome", ""),
                             ("failureOracle", ""), ("activationWhen", ""),
                             ("dependsOn", ["missing-duty"]),
                             ("dependsOn", ["goal-authority-correction"]),
                             ("goldenTasks", ["GT-unknown"])):
            with self.subTest(field=field, value=value), self.rejected_change() as altered:
                altered["acceptance"]["duties"][0][field] = value

    def test_source_checks_cannot_promote_historical_passes_or_scope(self):
        mutations = [
            ("claimCeiling", "functionalCompletion", True),
            ("claimCeiling", "candidateEligible", True),
            ("claimCeiling", "releaseIntent", "publish"),
            ("claimCeiling", "currentHostBehavior", "verified"),
            ("claimCeiling", "incrementalValue", "verified"),
            ("authority", "scope", self.contract["authority"]["scope"] + ["existing-codex-candidate-installation-and-recovery"]),
        ]
        for section, field, value in mutations:
            with self.subTest(section=section, field=field), self.rejected_change() as altered:
                altered[section][field] = value
        for field, value in (("assessment", "verified"), ("evidence", ["historical-PASS"])):
            with self.rejected_change() as altered:
                altered["acceptance"]["duties"][0][field] = value

    def test_malformed_shapes_fail_without_crashing(self):
        for altered in (None, [], {}, {**self.contract, "source": []},
                        {**self.contract, "predecessorSnapshot": 9}):
            with self.subTest(altered_type=type(altered).__name__):
                self.assertTrue(self.errors(altered))

    def test_missing_or_duplicate_source_fails_closed(self):
        with tempfile.TemporaryDirectory(prefix="accord-source-") as temporary:
            root = Path(temporary)
            (root / "AGENTS.md").write_text(f"Read {DEVELOPMENT_FILE}\n", encoding="utf-8")
            self.assertTrue(development_is_declared(root))
            self.assertFalse(verify_development(root)["valid"])
            (root / "product").mkdir()
            (root / DEVELOPMENT_FILE).write_text('{"schema":1,"schema":2}', encoding="utf-8")
            self.assertFalse(verify_development(root)["valid"])

    def test_reference_copy_rejects_drift_and_retired_prompt_restoration(self):
        original = development._bounded_regular_bytes
        revision = self.contract["predecessorSnapshot"].split(":", 1)[0]
        prior = subprocess.check_output(["git", "show", f"{revision}:product/acceptance.json"], cwd=ROOT,
                                        env=owned_git_environment(), timeout=30)

        def changed(path):
            data, state = original(path)
            if path == ROOT / "product/acceptance.json":
                return replacement or data + b"\n", state
            return data, state

        for replacement in (None, prior):
            with patch.object(development, "_bounded_regular_bytes", side_effect=changed):
                report = verify_development(ROOT)
            self.assertFalse(report["valid"])
            self.assertIn("historical reference retirement changed", report["errors"])

    def test_unrelated_mutation_is_not_development_authority(self):
        original = development._bounded_git_bytes

        def changed(root, arguments, *args, **kwargs):
            data = original(root, arguments, *args, **kwargs)
            if arguments[0] == "diff":
                return data + b"unrelated-project/file.json\0"
            return data

        with patch.object(development, "_bounded_git_bytes", side_effect=changed):
            report = verify_development(ROOT)
        self.assertFalse(report["valid"])
        self.assertIn("observed changes exceed the development implementation boundary", report["errors"])

    def test_historical_subject_is_not_promoted_to_current_subject(self):
        from yiyuan_accord.evidence import _behavior_subject_revision_errors
        revision = self.contract["predecessorSnapshot"].split(":", 1)[0]
        task = {"behaviorSubjectFiles": ["CONTEXT.md"]}
        observation = {"evaluatedRevision": revision}
        self.assertTrue(_behavior_subject_revision_errors(
            ROOT, "current", observation, task,
        ))

    def test_cli_exposes_the_narrow_claim_boundary(self):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "yiyuan_accord", "verify-development", "--json"],
            cwd=ROOT, text=True, encoding="utf-8", capture_output=True, timeout=30, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["scope"], "development-source-conformance-only")
        self.assertFalse(report["functionalCompletion"])



class ReleaseGraphTests(unittest.TestCase):
    def test_selected_subject_roles_follow_the_case_declaration(self):
        policy = json.loads((ROOT / DEVELOPMENT_FILE).read_bytes())['acceptance']['admission']
        selected = [c for c in policy['cases'] if 'subjectEntries' in c['conditions']]
        self.assertEqual(len(selected), 3)
        def selected_outcome(case, value, episode, pointer='/effect/completed'):
            original = {'episodeId': episode, 'subject': {'revision': 'a' * 40, 'tree': 'b' * 40},
                        'packageSha256': '1' * 64, 'recordSha256': '2' * 64, 'definitionSha256': '3' * 64}
            effect = True
            for part in reversed(pointer.split('/')[2:]):
                effect = {part: effect}
            return admission._source_outcome({**value, 'effect': effect}, pointer, original, case)

        foreign = admission._FOREIGN_SOURCE
        for case in selected:
            observer = case['entry']
            conditions = case['conditions']
            episode = next((conditions[key]['episodeId'] for key in ('currentDecisionBinding', 'liveDevelopmentBinding')
                            if key in conditions), 'ordinary')
            for target in conditions['subjectEntries']:
                roles = {'observerEntry': observer, 'subjectEntry': target}
                with self.subTest(case=case['id'], target=target):
                    remote = conditions['selectedModes'][target] == ['remote']
                    for claim in (roles, {'conditions': roles}):
                        self.assertIs(selected_outcome(case, claim, episode), foreign if remote else True)
                        if remote:
                            link = f'/effect/entryCapabilityCoverage/{target}/modes/remote/messageAndResultCorrelated'
                            self.assertIs(selected_outcome(case, claim, episode, link), True)
                    other_run = {**roles, 'execution': {'episodeId': episode + '-other'}}
                    self.assertIs(selected_outcome(case, {'conditions': other_run}, episode), foreign)
                    if target != observer:
                        swapped = dict(observerEntry=target, subjectEntry=observer)
                        self.assertIs(selected_outcome(case, swapped, episode), foreign)
            self.assertIs(selected_outcome(case, {'subjectEntry': 'cx-xcode'}, episode), foreign)
        single = next(c for c in policy['cases'] if c['id'] == policy['supplementalContinuityEvidence']['baseCase'])
        self.assertIs(selected_outcome(single, {'subjectEntry': 'cx-sdk'}, 'ordinary'), foreign)
        actor = {'entry': single['entry'], 'profile': {'mode': 'remote'}}
        live = {'liveDevelopmentBinding': {'episodeId': 'ordinary', 'actor': actor}}
        self.assertIs(selected_outcome(single, live, 'ordinary'), foreign)

    def test_selected_receivers_do_not_own_computer_effects(self):
        policy = json.loads((ROOT / DEVELOPMENT_FILE).read_bytes())['acceptance']['admission']
        case = next(c for c in policy['cases'] if c['id'] == 'v33-whole-host-lifecycle-current-development-02')
        episode = case['conditions']['currentDecisionBinding']['episodeId']
        original = {'episodeId': episode, 'subject': {'revision': 'a' * 40, 'tree': 'b' * 40},
                    'packageSha256': '1' * 64, 'recordSha256': '2' * 64, 'definitionSha256': '3' * 64}
        key = 'defaultAndCustomInstallTrustLoadUseObserved'
        computer = {'entry': 'cx-desktop', 'host': 'codex'}
        phone = {'entry': 'chatgpt-mobile', 'host': 'codex', 'profile': {'mode': 'remote'}}

        def derive(receiver, executor=computer, role='consumer'):
            facts = {'subjectEntry': executor['entry'], 'observerEntry': computer['entry'],
                     'execution': {'roles': {'executor': executor, role: receiver}},
                     'effect': {'lifecycle': {key: True}}}
            return admission._source_outcome(facts, '/effect/lifecycle/' + key, original, case)

        self.assertIs(derive(phone), True)
        self.assertIs(derive(dict(phone, entry='chatgpt-desktop')), True)
        for wrong in (dict(phone, host='antigravity'), dict(phone, episodeId='other'),
                      dict(phone, entry='cx-xcode'), dict(phone, mode='work-local'),
                      dict(phone, profile={'mode': 'chat'}), dict(phone, profile=None)):
            with self.subTest(wrong=wrong):
                self.assertIs(derive(wrong), admission._FOREIGN_SOURCE)
        self.assertIs(derive(computer, executor=phone), admission._FOREIGN_SOURCE)
        self.assertIs(derive(phone, role='observer'), admission._FOREIGN_SOURCE)
        self.assertIs(derive(phone, executor=dict(computer, profile={'mode': 'local'})), True)
        local = dict(computer, entry='chatgpt-desktop', mode='work-local', profile={'mode': 'work-local'})
        with patch.dict(case['conditions']['selectedModes'], {'chatgpt-desktop': ['work-local', 'remote']}):
            self.assertIs(derive(phone, executor=local), True)
            self.assertIs(derive(phone, executor=dict(local, mode='remote')), admission._FOREIGN_SOURCE)
        for location in ({'mode': 'remote'}, {'profile': {'mode': 'remote'}}, {'mode': 'remote '},
                         {'mode': 'remote', 'profile': {'mode': 'local'}},
                         {'mode': 'local', 'profile': {'mode': 'remote'}}):
            with self.subTest(location=location):
                self.assertIs(derive(phone, executor={**computer, **location}), admission._FOREIGN_SOURCE)

        # Equivalent declarations on the selected path must agree with one another.
        sdk = dict(computer, entry='cx-sdk')
        for owner, valid in (
                ({'executor': computer, 'comparison': {'executor': sdk}}, True),
                ({'executor': sdk}, False), ({'executor': None}, False),
                ({'confirmedExecutor': sdk}, False),
                ({'roles': {'executor': sdk, 'consumer': phone}}, False),
                ({'roles': {'executor': computer, 'consumer': phone}}, True),
                ({'execution': {'executor': sdk}}, False),
                ({'execution': {'roles': {'executor': computer}}, 'executor': sdk}, False),
                ({'executor': dict(computer, mode='local'),
                  'execution': {'roles': {'executor': dict(computer, profile={'mode': 'local'})}}}, True),
                ({'executor': dict(computer, mode='local'),
                  'execution': {'roles': {'executor': dict(computer, profile={'mode': 'other'})}}}, False),
                ({'conditions': {'executor': dict(computer, host='antigravity')}}, False),
                ({'execution': dict(computer, profile={'mode': 'remote'})}, False)):
            with self.subTest(owner=owner):
                facts = {'subjectEntry': computer['entry'], 'effect': {'lifecycle': {key: True, **owner}}}
                self.assertIs(admission._source_outcome(facts, '/effect/lifecycle/' + key, original, case),
                              True if valid else admission._FOREIGN_SOURCE)

    def _complete_projection(self):
        contract = json.loads((ROOT / DEVELOPMENT_FILE).read_bytes())
        policy = contract['acceptance']['admission']
        verdicts, observed = {}, []
        for requirement in policy['acceptanceRequirements']:
            observed.extend(row['id'] for row in requirement['outcomeObligations'])
            verdicts[requirement['id']] = {
                'complete': True, 'missingObligations': [], 'missingObligationReasons': {},
                'missingScopes': {claim: [] for claim in requirement['requiredCoverage']}}
        verdicts['A08']['blockedBy'] = []
        count = sum(map(len, policy['requiredCoverage'].values()))
        report = admission.assess_development_evidence(ROOT, contract, None)
        progress = report['progress']
        progress.update(casesAccepted=len(policy['cases']), coverageVerified=count, coverageScorePercent=100.0,
                        coverageDefinedButUnverified=0, requirementsComplete=len(verdicts))
        report.update(acceptedCases=[c['id'] for c in policy['cases']], candidateEligible=True,
                      functionalCompletion=True, acceptanceRequirements=verdicts, unjoinedCoverage={'function': []})
        sdk = 'v33-codex-sdk-lifecycle'
        sdk_gap = deepcopy(report['openCoverage'][sdk])
        for row in report['openCoverage'].values():
            for claim in row['claims'].values():
                for gaps in claim.values():
                    gaps.clear()
        view = {'observedObligations': observed, 'obligationCount': len(observed), 'progress': progress}
        surfaces = contract['capabilityMap']['entrySurfaces']
        selection = admission._entry_selection(policy, {r['id']: r['host'] for r in surfaces['rows']},
                                              surfaces['modeCatalog'])
        selected = {k: selection[k] for k in ('final', 'selectedModes', 'pendingModes')}
        selected['selected'] = sorted(selection['selected'])
        report['entrySelection'] = selected
        return contract, report, view, sdk_gap

    def test_projected_applicability_requires_distinct_review_digests(self):
        contract, report, view, _ = self._complete_projection()
        # Only the projected fields are used here. An admitted case can
        # lack an applicability review, but a retained review needs its own pin.
        direct, parent = 'v33-codex-sdk-scoped-exposure-01', 'v33-codex-sdk-lifecycle-01'
        original = {'subject': {'revision': 'a' * 40, 'tree': 'b' * 40}}
        rows = {'currentApplicability': {direct: {'original': original, 'evidenceSha256': '1' * 64}},
                'currentParentApplicability': {parent: {'original': original, 'evidenceSha256': '2' * 64}}}
        report.update(rows)
        projected, _ = development._release_relations(contract, report, view)
        for section, group in rows.items():
            (key, item), = group.items()
            props = projected['case:' + key]['properties'][section]
            self.assertEqual(props['evidenceSha256'], item['evidenceSha256'])
            for bad in (None, False, [], 'A' * 64, 'a' * 63, 'g' * 64, 'a' * 65):
                with self.subTest(section=section, bad=bad), patch.dict(item, evidenceSha256=bad):
                    with self.assertRaisesRegex(ValueError, 'applicability'):
                        development._release_relations(contract, report, view)
            with self.subTest(missing=section), patch.dict(item, {'original': original}, clear=True):
                with self.assertRaisesRegex(ValueError, 'applicability'):
                    development._release_relations(contract, report, view)
            with patch.dict(report, caseRejections={key: ['current-applicability-changed']}):
                with self.assertRaisesRegex(ValueError, 'rejection'):
                    development._release_relations(contract, report, view)
        goal = contract['acceptance']['admission']['supplementalGoalEvidence']
        supplement = {'baseCase': goal['baseCase'], 'evidenceSha256': '3' * 64,
                      'supportedObligations': [goal['obligation']],
                      'current': {'subject': original['subject'], 'packageSha256': '4' * 64,
                                  'context': {k: ['source'] for k in
                                              ('configuration', 'authority', 'helpers', 'continuingState')}}}
        with patch.dict(report, obligationEvidence={'separate': supplement}):
            development._release_relations(contract, report, view)
            for section, collision in (('ordinary', '1' * 64), ('parent', '2' * 64)):
                with self.subTest(duplicate=section), patch.dict(supplement, evidenceSha256=collision):
                    with self.assertRaisesRegex(ValueError, 'distinct'):
                        development._release_relations(contract, report, view)
        # Isolate a second owner, a repeated digest and an unknown case.
        for owner, pin in ((direct, '3'), (parent, '1'), ('undeclared', '3')):
            changed = {owner: {'original': original, 'evidenceSha256': pin * 64}}
            with self.subTest(owner=owner), patch.dict(rows['currentParentApplicability'], changed):
                with self.assertRaisesRegex(ValueError, 'applicability'):
                    development._release_relations(contract, report, view)

    def test_eligibility_requires_every_scenario_duty(self):
        contract, report, view, sdk_gap = self._complete_projection()
        sdk = 'v33-codex-sdk-lifecycle'
        selected, verdicts, progress = report['entrySelection'], report['acceptanceRequirements'], report['progress']
        count = progress['coverageVerified']
        nodes, _ = development._release_relations(contract, report, view)
        takeover = 'a05-necessary-independent-takeover'
        self.assertEqual(nodes['obligation:' + takeover]['properties']['state'], 'supported')
        continuity = report['openCoverage']['v33-autonomous-continuity']['claims']['function']
        for row, field, value in ((continuity, 'outcomeObligations', [takeover]),
                                  (report, 'caseBindingGaps', {sdk: {}}),
                                  (report['unboundCoverage'], 'incremental-value', [sdk]),
                                  (report['unjoinedCoverage'], 'function', [sdk]),
                                  (report['productCoverage']['codex'], 'duties', ['package-lifecycle'])):
            with self.subTest(gap=field), patch.dict(row, {field: value}):
                with self.assertRaisesRegex(ValueError, 'coverage'):
                    development._release_relations(contract, report, view)
        for key, value in (('final', False), ('final', 1), ('selected', selected['selected'][:-1]),
                           ('selectedModes', {**selected['selectedModes'], 'chatgpt-desktop': ['work-local']}),
                           ('pendingModes', {**selected['pendingModes'], 'chatgpt-mobile': ['remote']})):
            with self.subTest(entrySelection=key, value=value), patch.dict(selected, {key: value}):
                with self.assertRaisesRegex(ValueError, 'entry selection'):
                    development._release_relations(contract, report, view)
        # A pending selection cannot include its dependent cases even if
        # the report correctly repeats the unfinished selection.
        pending = deepcopy(contract)
        for collection in ('scopes', 'cases'):
            for row in pending['acceptance']['admission'][collection]:
                if 'selectionFinal' in row['conditions']:
                    row['conditions']['selectionFinal'] = False
        with patch.dict(selected, final=False), self.assertRaisesRegex(ValueError, 'entry selection'):
            development._release_relations(pending, report, view)
        # Agreement between the two lists does not erase an explicit denial.
        veto = {'v33-codex-sdk-lifecycle-01': ['current-conditions-changed']}
        for conflicts in (veto, {'unlisted': ['unknown']}, ['case'], None):
            with self.subTest(rejections=conflicts), patch.dict(report, caseRejections=conflicts):
                with self.assertRaisesRegex(ValueError, 'rejection'):
                    development._release_relations(contract, report, view)
        # Keep eligibility false. A balanced counter cannot make the SDK
        # lifecycle scope covered while its only required case is absent.
        without = [k for k in report['acceptedCases'] if k != 'v33-codex-sdk-lifecycle-01']
        with patch.dict(report, acceptedCases=without, candidateEligible=False, functionalCompletion=False), \
                patch.dict(progress, casesAccepted=len(without)):
            with self.assertRaisesRegex(ValueError, 'scope'):
                development._release_relations(contract, report, view)
            with patch.dict(verdicts['A06'], complete=False, missingScopes={
                    **verdicts['A06']['missingScopes'], 'package-lifecycle': ['v33-codex-sdk-lifecycle']}), \
                    patch.dict(report['openCoverage'], {sdk: sdk_gap}), \
                    patch.dict(progress, coverageVerified=count-1, requirementsComplete=len(verdicts)-2,
                               coverageDefinedButUnverified=1, coverageScorePercent=round(100 * (count-1) / count, 2)):
                with patch.dict(verdicts['A08'], complete=False, blockedBy=admission._integration_blockers(verdicts)):
                    with patch.dict(report, caseRejections=veto):
                        development._release_relations(contract, report, view)
                        for field, value in (('coverageScorePercent', 100), ('coverageDefinedButUnverified', 0),
                                             ('coverageDefined', count-1), ('coverageUnbound', 1),
                                             ('coverageWithCaseBindingGaps', 1), ('coverageWithoutCases', False),
                                             ('casesDefined', len(without)), ('requirementsTotal', len(verdicts)-2),
                                             ('scope', 'effort')):
                            with self.subTest(field=field), patch.dict(progress, {field: value}):
                                with self.assertRaisesRegex(ValueError, 'progress'):
                                    development._release_relations(contract, report, view)
        for gap in ({'codex': {'scenario': ['missing']}}, [], None):
            with patch.dict(report, scenarioDutyGaps=gap), self.assertRaises(ValueError):
                development._release_relations(contract, report, view)
        with patch.dict(report, candidateEligible=False):
            report.pop('scenarioDutyGaps')
            with self.assertRaises(ValueError):
                development._release_relations(contract, report, view)
        verdicts['A08']['complete'] = False
        progress['requirementsComplete'] -= 1
        with self.assertRaises(ValueError):
            development._release_relations(contract, report, view)

    def test_readback_checks_reuse_against_the_declared_case_and_current_package(self):
        contract = json.loads((ROOT / DEVELOPMENT_FILE).read_bytes())
        cases = {c['id']: c for c in contract['acceptance']['admission']['cases']}
        key = next(k for k, c in cases.items() if c.get('packageFiles'))
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        binding = admission.case_bindings(cases, [key], packages)
        current = binding[key]['packageSha256']
        binding[key].update(evaluatedRevision='a' * 40, evaluatedPackageSha256='b' * 64)
        row = {'evaluatedRevision': 'a' * 40, 'evaluatedPackageSha256': 'b' * 64,
               'currentRevision': 'c' * 40, 'currentPackageSha256': current,
               'packageFiles': sorted(cases[key]['packageFiles']),
               'claimLimit': 'selected-files-unchanged-not-dependency-completeness'}
        report = {'acceptedCases': [key], 'caseBindings': binding, 'packageReuse': {key: row},
                  'candidateEligible': False}
        view = {'caseBindings': deepcopy(binding), 'observedObligations': [], 'obligationToCase': {},
                'subject': {'revision': 'c' * 40, 'tree': 'd' * 40}}

        def check():
            development._check_case_bindings(contract, packages, report, view, True)
        check()
        for subject in (None, {}, {'revision': 'c' * 39}, {'revision': True}):
            with self.subTest(subject=subject), patch.dict(view):
                if subject is None:
                    del view['subject']
                else:
                    view['subject'] = subject
                with self.assertRaisesRegex(ValueError, 'lacks a current revision'):
                    check()
        for field, value in [('currentRevision', 'e' * 40), ('currentPackageSha256', 'e' * 64),
                             ('evaluatedRevision', 'c' * 40), ('evaluatedPackageSha256', current),
                             ('packageFiles', row['packageFiles'][1:]), ('claimLimit', 'complete')]:
            with self.subTest(field=field), patch.dict(row, {field: value}), self.assertRaises(ValueError):
                check()
        with patch.dict(report, packageReuse={'unrelated': row}), self.assertRaises(ValueError):
            check()
        with patch.dict(report, packageReuse={}):
            with self.assertRaises(ValueError):
                check()
            for side in (binding, view['caseBindings']):
                with patch.dict(side[key], evaluatedPackageSha256=current), self.assertRaises(ValueError):
                    check()
            # Dropping the evaluated identity on both sides cannot downgrade a
            # current sparse case to the former host/entry/current-package tuple.
            old = admission.case_bindings(cases, [key], packages)
            with patch.dict(report, caseBindings=old), patch.dict(view, caseBindings=old):
                with self.assertRaises(ValueError):
                    check()
            for side in (binding, view['caseBindings']):
                side[key].update(evaluatedRevision='c' * 40, evaluatedPackageSha256=current)
            check()
        with self.assertRaises(ValueError):
            check()

    def test_published_3324_sparse_cases_keep_the_original_binding_format(self):
        revision = '473ad70bae3ac81a676e9a3e14463796089004c0'
        contract = self._contract(revision)
        cases = {c['id']: c for c in contract['acceptance']['admission']['cases'] if c.get('packageFiles')}
        self.assertEqual(len(cases), 2)
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        bindings = {key: {'host': c['host'], 'entry': c['entry'], 'packageSha256': packages[c['host']]}
                    for key, c in cases.items()}
        report = {'acceptedCases': sorted(cases), 'caseBindings': bindings, 'candidateEligible': False}
        view = {'caseBindings': deepcopy(bindings), 'observedObligations': [], 'obligationToCase': {},
                'subject': admission.evidence_subject(ROOT, revision)}
        development._check_case_bindings(contract, packages, report, view, True, published_3324=True, root=ROOT)

    def test_repinning_package_reuse_rechecks_both_git_snapshots_before_filtering(self):
        from tests.product.test_admission import CurrentDevelopmentEvidenceTests

        class OwnedFixture(CurrentDevelopmentEvidenceTests):
            pass

        self.addCleanup(OwnedFixture.doClassCleanups)
        OwnedFixture.setUpClass()
        fixture = OwnedFixture()
        root, contract = fixture.root, fixture.contract
        policy = contract['acceptance']['admission']
        keys = {'v33-resource-pressure-current-capacity-02', 'v33-environment-adaptation-current-capacity-02'}
        cases = {c['id']: c for c in policy['cases'] if c['id'] in keys}
        self.assertEqual(cases.keys(), keys)
        projection = next(p for p in contract['delivery']['hostProjections'] if p['id'] == 'codex')
        key = next(iter(cases))
        selected = root / projection['skill']
        original = selected.read_bytes()

        def commit():
            fixture.update_package_identity(contract)
            fixture.commit(contract)
            return {'evaluatedRevision': fixture.git('rev-parse', 'HEAD'),
                    'evaluatedPackageSha256': projection['packageSha256']}

        projection['packageSha256'] = 'd' * 64
        fixture.commit(contract)
        stale = {'evaluatedRevision': fixture.git('rev-parse', 'HEAD'), 'evaluatedPackageSha256': 'd' * 64}
        selected.write_bytes(original + b'Changed selected file.\n')
        changed = commit()
        selected.write_bytes(original)
        selected.chmod(0o755)
        fixture.git('add', '--chmod=+x', '--', projection['skill'])
        mode = commit()
        selected.chmod(0o644)
        fixture.git('add', '--chmod=-x', '--', projection['skill'])
        oracle = root / 'yiyuan_accord/admission.py'
        before = oracle.read_bytes()
        oracle.write_bytes(before + b'\n# different execution oracle\n')
        wrong = commit()
        historical, history = fixture.capture()
        fixture.assess(contract, historical)
        oracle.write_bytes(before)
        prior = commit()
        self.assertEqual(wrong['evaluatedPackageSha256'], prior['evaluatedPackageSha256'])
        self.assertEqual(mode['evaluatedPackageSha256'], prior['evaluatedPackageSha256'])
        capture, records = fixture.capture()
        fresh = fixture.assess(contract, capture)
        observed = [r for r in records() if r['case'] in cases]
        fresh_bindings = {k: fresh['caseBindings'][k] for k in cases}
        for case in cases:
            self.assertNotIn(case, fresh['packageReuse'])
            self.assertEqual(fresh_bindings[case], {'host': 'codex', 'entry': cases[case]['entry'],
                                                    'packageSha256': projection['packageSha256'], **prior})
        # A later commit with the same package and execution dependencies
        # needs a verifiable origin but no selected-file comparison row.
        fixture.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                    'commit', '--allow-empty', '--quiet', '-m', 'Same package and execution dependencies')
        same = fixture.assess(contract, fixture.replay(observed))
        self.assertEqual(same['caseBindings'], fresh_bindings)
        self.assertEqual(same['packageReuse'], {})
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        view = {'caseBindings': deepcopy(fresh_bindings), 'observedObligations': [], 'obligationToCase': {},
                'subject': admission.evidence_subject(root)}
        development._check_case_bindings(contract, packages, same, view, True, root=root)
        notice = root / projection_package(projection) / 'NOTICE'
        notice.write_bytes(notice.read_bytes() + b'Unselected file.\n')
        commit()
        initial = fixture.assess(contract, fixture.replay([r for r in history() if r['case'] in cases]))
        for case in cases:
            self.assertIn('execution-dependency-changed', initial['caseRejections'][case])
        result = fixture.assess(contract, fixture.replay(observed))
        self.assertEqual(result['packageReuse'].keys(), cases.keys(), result['errors'])
        self.assertNotIn('currentApplicability', result)
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        report, view = self._observation(admission.evidence_subject(root), contract['delivery']['version'],
                                         packages, result['acceptedCases'])
        report.update(productId=contract['productId'], evidenceAdmission=result)
        mapping = {o['id']: sorted(admission.obligation_sources(cases, cases, o, {}, {})[0])
                   for req in policy['acceptanceRequirements'] for o in req['outcomeObligations']
                   if o['id'] not in result['acceptanceRequirements'][req['id']]['missingObligations']}
        bindings = admission.case_bindings(cases, cases, packages)
        for record in observed:
            bindings[record['case']].update(evaluatedRevision=record['evaluatedRevision'],
                                            evaluatedPackageSha256=record['packageSha256'])
        self.assertEqual(bindings, result['caseBindings'])
        view.update(caseBindings=bindings, candidateEligible=False, progress=result['progress'],
                    obligationToCase=mapping, observedObligations=list(mapping), obligationCount=len(mapping))

        def pin(name, record):
            data = json.dumps(record).encode()
            (root.parent / name).write_bytes(data)
            return hashlib.sha256(data).hexdigest()

        def replay():
            view['reportSha256'] = pin('report.json', report)
            return query_release_graph(root, run=root.parent, report_sha256=view['reportSha256'],
                                       readback_sha256=pin('readback.json', view), labels=['host=antigravity'])

        with patch.object(admission, '_PACKAGE_ASSESSMENT_CALLS', 6):
            graph = replay()
            self.assertTrue(graph['valid'], graph.get('error'))
        with self.subTest(reason='shared budget'), patch.object(admission, '_PACKAGE_ASSESSMENT_CALLS', 5):
            self.assertFalse(replay()['valid'])
        with patch.dict(result['packageReuse']):
            del result['packageReuse'][key]
            invalid = replay()
            self.assertFalse(invalid['valid'])
            self.assertEqual(invalid['nodes'], [])
            # Relabelling the old package on both sides must still fail against Git.
            current = packages['codex']
            with patch.dict(result['caseBindings'][key], evaluatedPackageSha256=current), \
                    patch.dict(bindings[key], evaluatedPackageSha256=current):
                self.assertFalse(replay()['valid'])
            with patch.dict(result['caseBindings'][key], evaluatedRevision=view['subject']['revision'],
                            evaluatedPackageSha256=current):
                self.assertFalse(replay()['valid'])
        unrelated = fixture.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                                'commit-tree', prior['evaluatedRevision'] + '^{tree}', '-m', 'Other history')
        fixture.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                    'tag', '-a', 'reuse-fixture', '-m', 'Not a commit', prior['evaluatedRevision'])
        tag = fixture.git('rev-parse', 'refs/tags/reuse-fixture')
        for reason, damage in (
                ('execution oracle', wrong),
                ('stale declaration', stale), ('tag', {'evaluatedRevision': tag}),
                ('bytes', changed), ('mode', mode), ('unrelated', {'evaluatedRevision': unrelated}),
                ('missing', {'evaluatedRevision': 'f' * 40}), ('digest', {'evaluatedPackageSha256': 'a' * 64})):
            with self.subTest(reason=reason), patch.dict(result['packageReuse'][key], damage), \
                    patch.dict(result['caseBindings'][key], damage), patch.dict(bindings[key], damage):
                invalid = replay()
                self.assertFalse(invalid['valid'])
                self.assertEqual(invalid['nodes'], [])

    def test_direct_desktop_recall_matches_the_separately_pinned_episode_and_record(self):
        from tests.product.test_admission import recall_fixture
        contract = json.loads((ROOT / DEVELOPMENT_FILE).read_bytes())
        cases = {c['id']: c for c in contract['acceptance']['admission']['cases']}
        key = 'v33-ag-continuity-01'
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        bindings = admission.case_bindings(cases, [key], packages)
        bindings[key].update(episodeId='desk', recordSha256='c' * 64)
        trace = recall_fixture(key, 'desk')
        receipt = {'host': cases[key]['host'], 'entry': cases[key]['entry'], 'recordSha256': 'c' * 64,
                   'trace': trace, 'evidenceSha256': admission._hash(trace)}
        report = {'acceptedCases': [key], 'caseBindings': bindings, 'candidateEligible': False,
                  'recallEvidence': {key: receipt}}
        view = {'caseBindings': deepcopy(bindings), 'observedObligations': [], 'obligationToCase': {}}
        development._check_case_bindings(contract, packages, report, view, True)
        for field, value in (('episodeId', 'other'), ('recordSha256', 'd' * 64)):
            for owner in (report, view):
                with patch.dict(owner['caseBindings'][key], {field: value}), self.assertRaises(ValueError):
                    development._check_case_bindings(contract, packages, report, view, True)

    def test_current_witnesses_need_distinct_authenticated_evidence(self):
        from tests.product.test_admission import recall_fixture

        contract = json.loads((ROOT / DEVELOPMENT_FILE).read_bytes())
        policy = contract['acceptance']['admission']
        goal, handoff = (policy[name] for name in ('supplementalGoalEvidence', 'supplementalContinuityEvidence'))
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        subject = {'revision': '1' * 40, 'tree': '2' * 40}
        cases = {c['id']: c for c in policy['cases']}
        for base, keys in ((goal['baseCase'], [goal['obligation']]),
                           ('v33-dynamic-routing-current-development-02', ['a02-delegated-managed-selection']),
                           (handoff['baseCase'], handoff['obligations'])):
            conditions = cases[base]['conditions']
            bindings = admission.case_bindings(cases, [base], packages)
            episode = next((conditions[k]['episodeId'] for k in ('liveDevelopmentBinding', 'currentDecisionBinding')
                            if k in conditions), 'original-goal')
            bindings[base].update(episodeId=episode, recordSha256='5' * 64)
            witness = {'baseCase': base, 'episodeId': 'additional', 'operationId': 'first',
                       'baseEpisodeId': episode, 'baseRecordSha256': '5' * 64,
                       'executor': {'entry': 'cx-sdk' if base == handoff['baseCase'] else cases[base]['entry']},
                       'supportedObligations': sorted(keys),
                       'evidenceSha256': '3' * 64, 'current': {'subject': subject, 'packageSha256': packages['codex'],
                           'context': {k: ['actual'] for k in ('configuration', 'authority', 'helpers', 'continuingState')}}}
            if base == 'v33-dynamic-routing-current-development-02':
                witness['writer'] = {'entry': 'cx-desktop'}
            # The SDK supplement cannot itself certify a desktop outcome.
            mapping = {} if base == handoff['baseCase'] else {k: [base] for k in keys}
            view = {'observedObligations': list(mapping), 'obligationToCase': mapping,
                    'subject': subject, 'caseBindings': bindings}

            def check(rows, *, mutate=None):
                report = {'acceptedCases': [base], 'caseBindings': bindings, 'candidateEligible': False,
                          'obligationEvidence': rows}
                if base == handoff['baseCase']:
                    trace = recall_fixture(base, conditions['liveDevelopmentBinding']['episodeId'])
                    report['recallEvidence'] = {base: {
                        'host': 'codex', 'entry': 'cx-desktop', 'recordSha256': '5' * 64,
                        'trace': trace, 'evidenceSha256': admission._hash(trace)}}
                if mutate:
                    mutate(report)
                development._check_case_bindings(contract, packages, report, view, True)

            check({'sample': witness})
            for change in ({'context': {}}, {'maxAgeSeconds': 1}, {'observedAt': '2020-01-01T00:00:00Z'}):
                with self.subTest(base=base, change=change), patch.dict(witness['current'], change):
                    with self.assertRaises(ValueError):
                        check({'sample': witness})
            for role in ('executor', 'writer'):
                if role not in witness:
                    continue
                for site in (None, {'entry': 'chatgpt-mobile', 'mode': 'remote'},
                             {'entry': 'chatgpt-desktop', 'mode': 'remote'}, {'entry': 'cx-xcode'},
                             {'entry': 'cx-cli', 'mode': 'remote'}, {'entry': 'chatgpt-mobile'}):
                    sample = {**witness, role: site}
                    if site is None:
                        del sample[role]
                    with self.subTest(base=base, role=role, site=site), self.assertRaises(ValueError):
                        check({'sample': sample})
            if base == goal['baseCase']:
                with self.assertRaises(ValueError):
                    check({'sample': dict(witness, executor={'entry': 'cx-desktop'})})
            if base == handoff['baseCase']:
                for wrong in ('cx-desktop', 'cx-cli'):
                    with self.subTest(base=base, wrong=wrong), self.assertRaises(ValueError):
                        check({'sample': dict(witness, executor={'entry': wrong})})
            for mutation in ({'baseEpisodeId': 'wrong'}, {'baseRecordSha256': '4' * 64},
                             {'episodeId': episode}, {'evidenceSha256': '5' * 64}):
                with self.subTest(base=base, mutation=mutation), self.assertRaises(ValueError):
                    check({'sample': dict(witness, **mutation)})
            for field in ('baseEpisodeId', 'baseRecordSha256'):
                missing = dict(witness)
                del missing[field]
                with self.assertRaises(ValueError):
                    check({'sample': missing})
            if base == handoff['baseCase']:
                def change_trace(report):
                    item = report['recallEvidence'][base]
                    item['trace']['channels']['nativeMemory'] = 'observed'
                    item['evidenceSha256'] = admission._hash(item['trace'])

                for mutate in (lambda r: r.pop('recallEvidence'), change_trace,
                               lambda r: r['recallEvidence'][base].update(recordSha256='0' * 64),
                               lambda r: r['recallEvidence'][base].update(host='antigravity'),
                               lambda r: r['recallEvidence'][base].update(evidenceSha256='0' * 64)):
                    with self.assertRaises(ValueError):
                        check({'sample': witness}, mutate=mutate)
            for change in ('absent', 'short', 'missing', 'blank', 'space', 'hidden', 'missing-operation',
                           'duplicate', 'duplicate-digest', 'duplicate-operation',
                           'subject', 'package', 'currentDecisionBinding', 'liveDevelopmentBinding'):
                rows = {'sample': deepcopy(witness)}
                row = rows['sample']
                if change == 'absent':
                    del row['evidenceSha256']
                elif change == 'short':
                    row['evidenceSha256'] = 'abc'
                elif change == 'missing':
                    del row['episodeId']
                elif change == 'blank':
                    row['episodeId'] = ' '
                elif change == 'space':
                    row['episodeId'] += ' '
                elif change == 'hidden':
                    row['operationId'] += '\u200b'
                elif change == 'missing-operation':
                    del row['operationId']
                elif change.startswith('duplicate'):
                    other = rows['extra'] = deepcopy(row)
                    if change == 'duplicate':
                        other.update(evidenceSha256='4' * 64, episodeId='another')
                    elif base == 'v33-dynamic-routing-current-development-02':
                        other['supportedObligations'] = ['a02-explicit-policy-native-adoption']
                        if change == 'duplicate-operation':
                            other['evidenceSha256'] = '4' * 64
                        else:
                            other['operationId'] = 'another'
                elif change == 'subject':
                    row['current']['subject']['tree'] = '0' * 40
                elif change == 'package':
                    row['current']['packageSha256'] = packages['antigravity']
                elif change in conditions:
                    row['episodeId'] = conditions[change]['episodeId']
                else:
                    continue
                with self.subTest(base=base, change=change), self.assertRaises(ValueError):
                    check(rows)
            if base == 'v33-dynamic-routing-current-development-02':
                other = dict(witness, evidenceSha256='4' * 64, operationId='another',
                             supportedObligations=['a02-explicit-policy-native-adoption'])
                check({'first': witness, 'second': other})

    def test_published_3324_graph_uses_the_published_build_record_without_running_old_code(self):
        revision = '473ad70bae3ac81a676e9a3e14463796089004c0'
        with patch.object(package_builder('plugins/yiyuan-accord-antigravity'), 'build_package_files',
                          side_effect=AssertionError('the current builder cannot attest the old package')):
            graph = self._view(revision=revision)
            self.assertEqual(graph['state'], 'declared')
            self.assertEqual(graph['subject']['revision'], revision)
            self.assertFalse(any(e["type"] == "implementation-depends-on" for e in graph["edges"]))
            self.assertEqual(len([n for n in graph['nodes'] if n['kind'] == 'case']), 29)
            self.assertEqual(graph['subject']['packageSha256ByHost']['antigravity'],
                             'bc4345049a0b9333b4814b357c5f6314ba943cfdc48364f6a329f74c2f33d28e')
            self.assertEqual(graph['sources']['publishedBuild']['sha256'],
                             'd0a76c06525815036a5c946582c6baac23c23732703c309e0f758dbcc9ac01f0')
            path = 'plugins/yiyuan-accord-antigravity/plugin.json'
            focused = self._view(revision=revision, focus=path)
            self.assertEqual(focused['sources']['focusedFile']['sha256'],
                             'b604dc0d0ce5c5076c88433f5aed0bea8e7e74938a6c1112c5d19057aba7876e')
            self.assertIn('build.json', focused['sources']['focusedFile']['locator'])
        with patch('yiyuan_accord.development._bounded_regular_bytes', return_value=(b'{}', None)):
            self.assertFalse(query_release_graph(ROOT, revision=revision)['valid'])

    def test_reported_3324_supplement_is_not_current_desktop_evidence(self):
        revision = '473ad70bae3ac81a676e9a3e14463796089004c0'
        contract = self._contract(revision)
        policy = contract['acceptance']['admission']
        rule = policy['supplementalContinuityEvidence']
        base, keys = rule['baseCase'], rule['obligations']
        case = next(row for row in policy['cases'] if row['id'] == base)
        packages = {p['id']: p['packageSha256'] for p in contract['delivery']['hostProjections']}
        bindings = admission.case_bindings({base: case}, [base], packages)
        subject = {'revision': revision, 'tree': '688f32e7fb1a2a6e5172e86a7a80fd5474b817e0'}
        supplement = {'baseCase': base, 'episodeId': 'another-episode', 'supportedObligations': list(keys),
                      'evidenceSha256': '3' * 64, 'current': {'subject': subject, 'packageSha256': packages['codex']}}
        report = {'acceptedCases': [base], 'caseBindings': bindings, 'candidateEligible': False,
                  'obligationEvidence': {'sdk': supplement}}
        view = {'observedObligations': keys, 'obligationToCase': {k: [base] for k in keys},
                'subject': subject, 'caseBindings': bindings}

        def check(data, *, history):
            development._check_case_bindings(contract, packages, data, view, True, published_3324=history)

        check(report, history=True)
        with self.assertRaises(ValueError):
            check(report, history=False)
        for change in ('missing', 'partial', 'base', 'unbound', 'subject', 'package', 'duplicate'):
            data = deepcopy(report)
            row = data['obligationEvidence']['sdk']
            if change == 'missing':
                data['obligationEvidence'].clear()
            elif change == 'partial':
                row['supportedObligations'].pop()
            elif change == 'base':
                row['baseCase'] = 'different-case'
            elif change == 'subject':
                row['current']['subject']['tree'] = '0' * 40
            elif change == 'package':
                row['current']['packageSha256'] = packages['antigravity']
            elif change == 'duplicate':
                data['obligationEvidence']['other'] = deepcopy(row)
            else:
                row['episodeId'] = ''
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(data, history=True)
        contract['delivery']['version'] = '3.3.25'
        with self.assertRaises(ValueError):
            check(report, history=True)

    def test_historical_readback_checks_only_the_retained_chain_and_interpretation(self):
        criterion = {'path': 'a.md'}
        criteria = {'k': {'scope': 's', 'claim': 'function', 'source': criterion}}
        case = {'id': 'example', 'scope': 's', 'claims': ['function'], 'oracleFiles': ['a.md']}
        origin = {'recordSha256': '1' * 64, 'packageSha256': '2' * 64, 'episodeId': 'work'}
        raw = {'recordSha256': '3' * 64, 'phase': 'one'}
        node = {'sequence': 1, 'episodeId': 'work', 'source': 'event', 'facts': raw}
        verdict = {'originalSha256s': [admission._hash(raw)], 'value': True, 'obligation': 'k', 'episodeId': 'work'}
        evidence = {**origin, 'case': 'example', 'criterion': criterion, 'obligation': 'k', 'chain': [node],
                    'basis': 'original interpretation', 'currentSources': ['review'],
                    'disposition': 'current-applicable', 'currentOutcome': {'source': 'review', 'facts': verdict}}

        def check(item):
            return development._reported_outcomes_3324(case, criteria, origin, [item])

        self.assertEqual(check(evidence), {'derivedOutcomes': ['k']})
        with self.assertRaises(ValueError):
            development._reported_outcomes_3324(case, criteria, origin, {})
        pending = dict(evidence, disposition='unresolved')
        pending.pop('currentOutcome')
        self.assertEqual(check(pending), {'derivedOutcomes': [], 'unsupportedOutcomes': ['k']})
        for change in ('fact', 'order', 'episode', 'verdict', 'reference'):
            row = deepcopy(evidence)
            if change == 'fact':
                row['chain'][0]['facts']['phase'] = 'later'
            elif change == 'order':
                row['chain'].append(deepcopy(node))
            elif change == 'episode':
                row['chain'][0]['episodeId'] = 'different'
            elif change == 'verdict':
                row['currentOutcome']['facts']['value'] = False
            else:
                row['currentOutcome']['source'] = 'foreign'
            with self.subTest(change=change), self.assertRaises(ValueError):
                check(row)

    def _view(self, root=ROOT, **query):
        view = query_release_graph(root, **query)
        self.assertTrue(view["valid"], view.get("error"))
        return view

    def _contract(self, revision="HEAD"):
        return json.loads(subprocess.check_output(
            ["git", "-C", str(ROOT), "show", f"{revision}:{DEVELOPMENT_FILE}"], env=owned_git_environment()))

    def test_scenario_focus_shows_only_direct_selections(self):
        for key in ("mid-task-user-steering", "conflicting-extension"):
            focus = "scenario:" + key
            view = self._view(focus=focus)
            self.assertIsNone(view["acceptance"])
            contract = self._contract(view["subject"]["revision"])
            policy = contract["acceptance"]["admission"]
            nodes = {n["id"]: n["properties"] for n in view["nodes"]}
            scenario = next(r for r in contract["environmentControl"]["adaptationScenarios"] if r["id"] == key)
            self.assertEqual(nodes[focus]["failureOracle"], scenario["failureOracle"])
            expected = {kind + ":" + r["id"] for kind in ("scope", "case")
                        for r in policy[kind + "s"] if key in r["scenarios"]}
            self.assertEqual(set(nodes), expected | {focus} | {"duty:" + d for d in scenario["duties"]})
            self.assertEqual({e["from"] for e in view["edges"] if e["to"] == focus}, expected)

    def test_duty_implementation_edges_match_each_declared_precondition(self):
        view = self._view(labels=("kind=duty",))
        contract = self._contract(view["subject"]["revision"])
        expected = {
            (f"duty:{duty['id']}", f"duty:{dependency}", f"/acceptance/duties/{i}/dependsOn/{j}")
            for i, duty in enumerate(contract["acceptance"]["duties"])
            for j, dependency in enumerate(duty["dependsOn"])
        }
        self.assertTrue(expected)
        actual = []
        for edge in view["edges"]:
            if edge["type"] == "implementation-depends-on":
                ref, = edge["sourceRefs"]
                self.assertEqual(ref["source"], "development")
                actual.append((edge["from"], edge["to"], ref["pointer"]))
        self.assertCountEqual(actual, expected)
        self.assertIsNone(view["acceptance"])

        # A shared prerequisite does not imply that either dependent needs the other.
        focus = "duty:resources-and-cleanup"
        local = self._view(focus=focus, labels=("kind=duty",))
        self.assertEqual({n["id"] for n in local["nodes"]},
                         {k for a, b, _ in expected if focus in (a, b) for k in (a, b)})
        self.assertNotIn("duty:recovery-and-rollback", {n["id"] for n in local["nodes"]})

    def test_invalid_implementation_order_cannot_produce_a_partial_graph(self):
        original = self._contract()
        root = "goal-authority-correction"
        for deps in (None, "missing", ["unknown"], [root], [root, root], ["context-and-task-continuity"]):
            with self.subTest(deps=deps):
                contract = deepcopy(original)
                selected = next(d for d in contract["acceptance"]["duties"] if d["id"] == root)
                selected["dependsOn"] = deps
                with self.assertRaises(ValueError):
                    development._release_relations(contract, None, None)

    def test_duty_focus_traces_design_host_interfaces_and_declared_cases(self):
        view = self._view(focus="duty:research-learning-and-reuse")
        self.assertEqual((view["domain"], view["state"], view["acceptance"]), ("maintenance", "declared", None))
        nodes = {node["id"]: node for node in view["nodes"]}
        duty = nodes["duty:research-learning-and-reuse"]
        policy = self._contract(view["subject"]["revision"])
        definition = next(row for row in policy["acceptance"]["duties"] if row["id"] == duty["key"])
        mapping = next(row for row in policy["capabilityMap"]["accord"] if row["dutyId"] == duty["key"])
        self.assertEqual(duty["properties"]["failureOracle"], definition["failureOracle"])
        self.assertEqual(duty["properties"]["designReview"]["nextProbe"], mapping["nextProbe"])
        edges = view["edges"]
        self.assertEqual({nodes[e["to"]]["key"] for e in edges if e["type"] == "maps-to-native-capability"},
                         set(mapping["nativeIds"]))
        self.assertEqual({nodes[e["from"]]["key"] for e in edges if e["type"] == "case-tests-duty"},
                         {row["id"] for row in policy["acceptance"]["admission"]["cases"] if duty["key"] in row["duties"]})
        for edge in edges:
            ref, = edge["sourceRefs"]
            value = policy
            for key in ref["pointer"][1:].split("/"):
                value = value[int(key)] if isinstance(value, list) else value[key]
            self.assertEqual(value, nodes[edge["to"]]["key"])
        self.assertEqual(nodes["native-capability:cx-extensions"]["properties"]["state"], "declared")

    def test_file_focus_separates_case_dependencies_from_document_criteria(self):
        source = "plugins/yiyuan-accord-codex/runtime/native-state-mcp.cjs"
        view = self._view(focus=source)
        revision = view["subject"]["revision"]
        raw = subprocess.check_output(["git", "show", f"{revision}:{source}"], cwd=ROOT,
                                      env=owned_git_environment(), timeout=30)
        self.assertEqual(view["sources"]["focusedFile"], {
            "locator": f"{revision}:{source}", "sha256": hashlib.sha256(raw).hexdigest()})
        policy = self._contract(revision)["acceptance"]["admission"]
        declared = {row["id"] for row in policy["cases"] if source in row.get("packageFiles", [])}
        direct = [edge for edge in view["edges"]
                  if edge["to"] == "file:" + source and edge["from"].startswith("case:")]
        self.assertEqual({(edge["from"], edge["type"]) for edge in direct},
                         {("case:" + name, "declares-package-file") for name in declared})
        self.assertTrue(any(node["kind"] == "duty" for node in view["nodes"]))
        self.assertTrue(any(node["kind"] == "obligation" for node in view["nodes"]))

        document = "docs/operations/ACCEPTANCE-v3.3.md"
        docs = self._view(revision=revision, focus=document)
        actual = {edge["from"]: edge["properties"]["anchor"] for edge in docs["edges"]
                  if edge["type"] == "has-criterion-in-file" and edge["to"] == "file:" + document}
        expected = {"obligation:" + item["id"]: item["source"]["anchor"]
                    for rule in policy["acceptanceRequirements"] for item in rule["outcomeObligations"]
                    if item["source"]["path"] == document}
        self.assertEqual(actual, expected)
        self.assertEqual({edge["from"] for edge in docs["edges"] if edge["type"] == "uses-oracle-file"},
                         {"case:" + row["id"] for row in policy["cases"] if document in row["oracleFiles"]})

    def test_entry_review_tracks_actual_section_consumers(self):
        from functools import cache
        from scripts import build_antigravity_plugin as ag, build_claude_plugin as cc, build_pi_extension as pi
        from scripts.accord_skill_sources import ENTRY, ENTRY_SOURCE, compose_entry
        from tests.product.test_antigravity_adapter import DSH_EXAMPLE, assemble_dsh
        raw = (ROOT / ENTRY_SOURCE).read_text(encoding="utf-8").encode()
        dsh = next(k for k in self._contract()["cycle"]["qualificationHosts"] if k.startswith("deepseek-"))
        _, parts = compose_entry(raw)
        parts["unmarked-body"] = raw.decode().split("<!-- accord:verification -->")[0].rsplit("<!-- /accord -->", 1)[1].strip()
        self.assertTrue(parts["unmarked-body"])
        entry = f"skills/{ENTRY}/SKILL.md"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            extension = root / "accord.mjs"
            pi.build(extension)
            rendered = {
                "codex": (ROOT / "plugins/yiyuan-accord-codex" / entry).read_bytes(),
                "claude": (cc.build(root / "cc") / entry).read_bytes(),
                "antigravity": (ag.build(root / "ag") / entry).read_bytes(),
                "pi": extension.read_bytes(),
                dsh: (assemble_dsh(root) / ENTRY / "SKILL.md").read_bytes(),
            }

        @cache
        def focus(path):
            return self._view(focus="file:" + path)

        def consumers(path, relation="reads-guidance-source"):
            view = focus(path)
            keys = {e["from"] for e in view["edges"] if e["type"] == relation and e["to"] == "file:" + path}
            return {n["key"]: set(n["labels"]["host"]) for n in view["nodes"]
                    if n["id"] in keys and n["kind"] == "guidance-section" and n["properties"]["state"] == "review-only"}

        self.assertEqual(consumers(ENTRY_SOURCE), {key: {host for host, data in rendered.items()
            if (json.dumps(text)[1:-1] if host == "pi" else text).encode() in data} for key, text in parts.items()})
        for host, module in (("pi", pi), ("claude", cc), ("antigravity", ag)):
            path = Path(module.__file__).relative_to(ROOT).as_posix()
            self.assertEqual(consumers(path), {host + "-entry": {host}})
        self.assertEqual(consumers(DSH_EXAMPLE), {"dsh-entry": {dsh}})
        shared = "scripts/accord_skill_sources.py"
        self.assertFalse(consumers(shared))
        self.assertEqual(consumers(shared, "composed-by").keys(),
                         parts.keys() | {"claude-entry", "antigravity-entry", "dsh-entry"})
        self.assertEqual(consumers(shared, "writes-entry-file-via"), {"host-entry": {"codex"}, "pi-entry": {"pi"}})
        self.assertEqual(consumers(shared, "writes-entry-package-via"),
                         {h + "-entry": {h} for h in ("claude", "antigravity")})
        self.assertEqual(consumers("scripts/build_claude_plugin.py", "exports-entry-via"), {"host-entry": {"codex"}})

    def test_qualification_targets_do_not_inherit_packages_or_observations(self):
        view = self._view()
        hosts = self._contract(view["subject"]["revision"])["cycle"]["qualificationHosts"]
        targets = [n for n in view["nodes"] if n["kind"] == "qualification-host"]
        self.assertEqual([n["key"] for n in targets], hosts)
        linked = {e[k] for e in view["edges"] for k in ("from", "to")}
        for node in targets:
            self.assertNotIn(node["id"], linked)
            self.assertEqual(node["properties"], {"state": "qualification-only"})

    def test_host_focus_traces_runtime_and_bundled_guidance_to_their_sources(self):
        projections = self._contract()["delivery"]["hostProjections"]
        self.assertTrue(projections)
        for offset, projection in enumerate(projections):
            host_id = "host-projection:" + projection["id"]
            view = self._view(focus=host_id)
            self.assertIsNone(view["acceptance"])
            nodes = {n["id"]: n["properties"] for n in view["nodes"]}
            self.assertEqual(nodes[host_id]["packageSha256"], projection["packageSha256"])
            for kind in ("mechanism", "reference"):
                field = kind + "Files"
                for index, path in enumerate(projection.get(field, [])):
                    self.assertIn({
                        "from": host_id, "to": "file:" + path, "properties": {},
                        "type": f"declares-package-{kind}-file",
                        "sourceRefs": [{"source": "development", "pointer": f"/delivery/hostProjections/{offset}/{field}/{index}"}],
                    }, view["edges"])

    @contextmanager
    def _graph_repository(self):
        with tempfile.TemporaryDirectory(prefix="accord-release-graph-") as temporary:
            root = Path(temporary).resolve()
            env = owned_git_environment()

            def git(*args):
                return subprocess.check_output(["git", "-C", str(root), *args],
                    env=env, stderr=subprocess.PIPE, timeout=30).decode().strip()

            def write(path, value):
                source = json.dumps(value).encode()
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(source)
                return hashlib.sha256(source).hexdigest()

            git("init")
            manifest = "plugins/yiyuan-accord-codex/.codex-plugin/plugin.json"
            version = "3.3.20-dev.48+r194"
            manifest_sha = write(root / manifest, {"name": "yiyuan-accord-codex", "version": version})
            package_sha = hashlib.sha256(manifest.encode() + b"\0" + bytes.fromhex(manifest_sha)).hexdigest()
            declaration = {"schema": development.CURRENT_SCHEMA,
                "scopes": [{"id": "ordinary", "claims": ["function", "lifecycle"]},
                           {"id": "isolated", "claims": ["function", "lifecycle"]}],
                "cases": [{"id": "example", "scope": "ordinary", "claims": ["function"]}],
                "requiredCoverage": {"function": ["ordinary"]},
                "acceptanceRequirements": [{"id": "A01", "requiredCoverage": {"function": ["ordinary"]},
                    "outcomeObligations": [{"id": "result", "scope": "ordinary", "claim": "function"}]}]}
            contract = {"schema": development.V5_SCHEMA, "productId": "test-accord",
                "acceptance": {"admission": declaration}, "delivery": {"version": version,
                    "hostProjections": [{"id": "codex", "manifest": manifest, "packageId": "yiyuan-accord-codex",
                                         "packageSha256": package_sha, "packageVersion": version}]}}

            def commit(*paths):
                write(root / DEVELOPMENT_FILE, contract)
                git("add", DEVELOPMENT_FILE, "plugins", *paths)
                git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "commit", "--quiet", "-m", "Declare graph sources")
                return {"revision": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}")}

            yield root, contract, write, commit

    def test_host_selection_follows_the_requested_revision(self):
        with self._graph_repository() as (root, contract, _, commit):
            row = {"id": "pi", "name": "Pi", "sources": ["https://example.org/pi"]}
            cycle = contract["cycle"] = {"futureAdaptationCandidates": [row]}
            before = commit()["revision"]
            cycle["additionalHostAdaptation"] = "qualification-only"
            unbound = commit()["revision"]
            cycle["qualificationHosts"] = ["pi"]
            commit()
            for rev, states in ((before, ["candidate-only"]), (unbound, []), ("HEAD", ["qualification-only"])):
                view = self._view(root, revision=rev, labels=["host=pi"])
                self.assertEqual([n["properties"]["state"] for n in view["nodes"]], states)
                self.assertIsNone(view["acceptance"])

    def test_generated_package_uses_only_revision_sources(self):
        from scripts import build_antigravity_plugin as ag
        with self._graph_repository() as (root, contract, write, commit):
            version = contract["delivery"]["version"]
            metadata, _, sources, _ = ag.build_package_files(delivery=True)
            sources[ag.METADATA_SOURCE] = ag.json_bytes({**metadata, "version": version})
            for path, data in sources.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_bytes(data)
            _, manifest, _, files = ag.build_package_files(sources, delivery=True)
            from yiyuan_accord.guardrails import package_sha256
            codex = contract["delivery"]["hostProjections"][0]
            codex["packageSha256"] = package_sha256(root, [codex["manifest"], ag.LOGO_SOURCE])
            self.assertEqual(files[manifest["logo"]], sources[ag.LOGO_SOURCE])
            self.assertNotIn("logo", ag.build_package_files()[1])
            self.assertEqual(manifest["version"], version)
            package = "plugins/" + ag.PACKAGE
            digest = hashlib.sha256()
            for name, data in sorted(files.items()):
                digest.update(f"{package}/{name}".encode() + b"\0" + hashlib.sha256(data).digest())
            projection = ag.delivery_projection(version, digest.hexdigest())
            contract["delivery"]["hostProjections"].append(projection)
            self.assertEqual(list(package_sources(contract)), [
                (codex, "plugins/yiyuan-accord-codex", None, codex["manifest"]),
                (projection, package, ag, ag.METADATA_SOURCE)])
            contract["acceptance"]["admission"]["requiredHosts"] = ["codex", "antigravity"]
            contract["cycle"] = {"qualificationHosts": [], "existingHosts": ["antigravity", "codex"]}
            original = commit(*sources)["revision"]
            def check_static():
                errors = []
                details = control.validate_host_projection(root, projection, {}, "yiyuan-accord",
                    {"repository": metadata["repository"]}, errors, control._read_json, control.GOLDEN_TASKS_FILE)
                self.assertEqual(details["staticReady"], not errors)
                self.assertEqual(details["behaviorEvidenceState"], "unverified")
                return errors
            self.assertFalse(check_static())
            shadow = root / package
            shadow.mkdir()
            self.assertTrue(check_static())
            self._view(root, revision=original)
            with patch.object(ag, "ROOT", root), self.assertRaisesRegex(ValueError, "shadow"):
                ag.build(root / "shadowed", delivery=True)
            self.assertFalse((root / "shadowed").exists())
            shadow.rmdir()
            skill = root / ag.ENTRY_SOURCE
            skill.write_bytes(skill.read_bytes() + b"Changed duty\n")
            self.assertTrue(check_static())
            view = self._view(root)
            self.assertEqual(view["subject"]["packageSha256ByHost"]["antigravity"], digest.hexdigest())
            for path in [projection["manifest"], *projection["referenceFiles"]]:
                focused = self._view(root, focus=path)
                raw = files[path.removeprefix(package + "/")]
                self.assertEqual(focused["sources"]["focusedFile"], {
                    "locator": f"generated:{original}:{path}", "sha256": hashlib.sha256(raw).hexdigest()})
            with patch.object(ag, "ROOT", root):
                built = ag.build(root / "release", delivery=True)
                self.assertEqual({p.relative_to(built).as_posix(): p.read_bytes()
                                  for p in built.rglob("*") if p.is_file()}, files)
                record = json.loads((root / "release/build.json").read_bytes())
                self.assertEqual(record["subject"]["revision"], original)
                self.assertEqual(record["packageSha256"], digest.hexdigest())
                self.assertEqual(record["sources"], {k: hashlib.sha256(v).hexdigest() for k, v in sources.items()})
                archive = root / "release" / f"{ag.PACKAGE}-{version}.zip"
                with ZipFile(archive) as bundle:
                    members = {f"{ag.PACKAGE}/{k}": v for k, v in files.items()}
                    self.assertEqual(bundle.namelist(), sorted(members))
                    self.assertEqual({k: bundle.read(k) for k in members}, members)
                    self.assertEqual(bundle.comment, (root / "release/build.json").read_bytes())
            commit(ag.ENTRY_SOURCE)
            self.assertFalse(query_release_graph(root)["valid"])
            with patch.object(ag, "ROOT", root), self.assertRaises(ValueError):
                ag.build(root / "stale", delivery=True)
            self.assertFalse((root / "stale").exists())
            skill.write_bytes(sources[ag.ENTRY_SOURCE])
            renderer = "scripts/build_antigravity_plugin.py"
            (root / renderer).write_bytes(b"raise SystemExit()\n")
            commit(ag.ENTRY_SOURCE, renderer)
            self.assertFalse(query_release_graph(root)["valid"])
            (root / renderer).write_bytes(sources[renderer])
            write(root / package / "plugin.json", manifest)
            commit(renderer)
            self.assertFalse(query_release_graph(root)["valid"])
            historical = self._view(root, revision=original, focus=projection["manifest"])
            self.assertEqual(historical["subject"], view["subject"])

    def _two_packages(self, root, contract, write):
        hosts = contract["delivery"]["hostProjections"]
        package = "yiyuan-accord-claude"
        manifest = f"plugins/{package}/.claude-plugin/plugin.json"
        digest = write(root / manifest, {"name": package, "version": contract["delivery"]["version"]})
        second_sha = hashlib.sha256(manifest.encode() + b"\0" + bytes.fromhex(digest)).hexdigest()
        hosts.append({**hosts[0], "id": "claude-code", "packageId": package,
                      "manifest": manifest, "packageSha256": second_sha})
        return hosts

    def test_release_graph_pins_each_package_before_filtering(self):
        with self._graph_repository() as (root, contract, write, commit):
            hosts = self._two_packages(root, contract, write)
            manifest, second_sha = hosts[1]["manifest"], hosts[1]["packageSha256"]
            commit()
            view = self._view(root, focus="host-projection:claude-code")
            self.assertIsNone(view["acceptance"])
            self.assertNotIn("packageSha256", view["subject"])
            self.assertEqual(view["subject"]["packageSha256ByHost"],
                             {"codex": hosts[0]["packageSha256"], "claude-code": second_sha})
            edge, = view["edges"]
            self.assertEqual(edge["to"], "file:" + manifest)
            self.assertEqual(edge["sourceRefs"][0]["pointer"], "/delivery/hostProjections/1/manifest")
            unbound = query_release_graph(root, run=root, report_sha256="a" * 64, readback_sha256="b" * 64)
            self.assertIn("host-specific admission", unbound["error"])
            second = hosts[1]
            for change in ({"packageSha256": hosts[0]["packageSha256"]}, {"id": "codex"},
                           {"referenceFiles": [hosts[0]["manifest"]]}, {**hosts[0], "id": "claude-code"},
                           {"skill": hosts[0]["manifest"]}, {"contract": hosts[0]["manifest"]}):
                hosts[1] = {**second, **change}
                commit()
                with self.subTest(change=change):
                    self.assertFalse(query_release_graph(root, labels=["host=codex"])["valid"])
            hosts[1] = second
            hosts[0]["id"], hosts[1]["id"] = "claude-code", "codex"
            commit()
            self.assertFalse(query_release_graph(root)["valid"])
            hosts[0]["id"], hosts[1]["id"] = "codex", "claude-code"
            contract["cycle"] = {"qualificationHosts": ["claude-code"]}
            commit()
            self.assertFalse(query_release_graph(root)["valid"])

    def _observation(self, subject, version, packages, cases):
        common = {"acceptedCases": cases, "progress": {"casesAccepted": len(cases), "requirementsComplete": 1,
                  "coverageTotal": 1, "coverageVerified": 1}, "candidateEligible": True}
        report = {"valid": True, "productId": "test-accord", "release": version,
            "hostChecks": {host: {"identity": {"packageSha256": sha}} for host, sha in packages.items()},
            "evidenceAdmission": {**common, "functionalCompletion": True, "errors": [],
                "acceptanceRequirements": {"A01": {"complete": True, "missingObligations": [],
                   "missingObligationReasons": {}, "missingScopes": {"function": []}}}}}
        receipt = {"threadId": "current-thread", "turnId": "current-turn", "inputCount": 1,
                   "promptSha256": "3" * 64, "epoch": "current-input", "revision": 1, "checkpointSha256": "a" * 64}
        readback = {**common, "subject": subject, "projectionMatchesOfficial": True,
            "scopeSha256": "b" * 64, "observedObligations": ["result"],
            "phases": [{"phase": "observe", "root": receipt, "nonce": "c" * 32,
                        "nativeSha256": "d" * 64, "controlSha256": "e" * 64},
                       {"phase": "recheck", "root": receipt, "nonce": "f" * 32,
                        "nativeSha256": "1" * 64, "controlSha256": "2" * 64}],
            "obligationCount": 1}
        return report, readback

    def test_current_graph_checks_pinned_progress_and_scope_gaps_before_filtering(self):
        contract = self._contract()
        packages = {row['id']: row['packageSha256'] for row in contract['delivery']['hostProjections']}
        report, readback = self._observation(admission.evidence_subject(ROOT), contract['delivery']['version'],
                                             packages, [])
        result = admission.assess_development_evidence(ROOT, contract, None)
        report.update(productId=contract['productId'], evidenceAdmission=result)
        readback.update(caseBindings={}, obligationToCase={}, observedObligations=[], obligationCount=0,
                        candidateEligible=False)
        with tempfile.TemporaryDirectory() as temporary:
            run = Path(temporary)

            def write(name, record):
                raw = json.dumps(record).encode()
                (run / name).write_bytes(raw)
                return hashlib.sha256(raw).hexdigest()

            def filtered(**override):
                digest = write('report.json', report)
                readback.update(reportSha256=digest, progress={**result['progress'], **override})
                return query_release_graph(ROOT, run=run, report_sha256=digest,
                                           readback_sha256=write('readback.json', readback),
                                           labels=['host=antigravity'])

            graph = filtered()
            self.assertTrue(graph['valid'], graph.get('error'))
            self.assertEqual(graph['acceptance']['progress']['coverageVerified'], 0)
            self.assertFalse(filtered(casesAccepted=False)['valid'])
            gaps = result['openCoverage']['v33-autonomous-continuity']['claims']['function']
            self.assertIn('a05-necessary-independent-takeover', gaps['outcomeObligations'])
            for row, field, bad in ((gaps, 'outcomeObligations', []), (gaps, 'duties', []),
                                    (result['progress'], 'coverageScorePercent', 100)):
                with self.subTest(field=field), patch.dict(row, {field: bad}):
                    invalid = filtered()
                    self.assertFalse(invalid['valid'])
                    self.assertEqual(invalid['nodes'], [])

    def test_observed_cases_bind_each_entry_before_filtering(self):
        with self._graph_repository() as (root, contract, write, commit):
            hosts = self._two_packages(root, contract, write)
            policy = contract["acceptance"]["admission"]
            packages = {p["id"]: p["packageSha256"] for p in hosts}
            policy["requiredHosts"] = list(packages)
            policy["cases"] = []
            policy["acceptanceRequirements"][0]["outcomeObligations"][0].update(
                pointer="/task/done", source={"path": DEVELOPMENT_FILE, "anchor": "ordinary"})
            bindings = {}
            entries = []
            for scope, host in zip(policy["scopes"], packages, strict=True):
                entry = host + "-cli"
                entries.append({"id": entry, "host": host})
                scope.update(host=host, entry=entry)
                policy["cases"].append({"id": host, "scope": scope["id"], "host": host,
                                        "entry": entry, "claims": ["function"],
                                        "expected": {"task": {"done": True}}, "oracleFiles": [DEVELOPMENT_FILE]})
                bindings[host] = {"host": host, "entry": entry, "packageSha256": packages[host]}
            contract["capabilityMap"] = {"entrySurfaces": {"rows": entries}}
            run = root / "run"
            def view():
                sha = write(run / "report.json", report)
                pin = write(run / "readback.json", {**readback, "reportSha256": sha})
                return query_release_graph(root, run=run, report_sha256=sha, readback_sha256=pin,
                                           labels=["host=codex"])

            for _ in range(2):
                hosts.reverse()
                report, readback = self._observation(commit(), contract["delivery"]["version"],
                                                     packages, list(bindings))
                report["evidenceAdmission"]["caseBindings"] = deepcopy(bindings)
                readback.update(caseBindings=deepcopy(bindings), obligationToCase={"result": ["codex"]})
                observed = view()
                self.assertTrue(observed["valid"], observed.get("error"))
                self.assertEqual(observed["acceptance"]["hosts"], sorted(packages))
                admission = report["evidenceAdmission"]
                for section in ("currentApplicability", "currentParentApplicability"):
                    # The v1 report predates the contemporary source delta.
                    item = {"original": {"subject": readback["subject"]}, "evidenceSha256": "a" * 64,
                            "current": {"subject": readback["subject"], "packageSha256": packages["codex"]}}
                    admission[section] = {"codex": item}
                    legacy = view()
                    self.assertTrue(legacy["valid"], legacy.get("error"))
                    props = next(n["properties"] for n in legacy["nodes"] if n["id"] == "case:codex")
                    self.assertIsNone(props[section]["sourceDelta"])
                    item["definitionComparison"] = {"kind": "contemporary-original-contribution"}
                    self.assertFalse(view()["valid"])
                    for bad in (None, {}, {"sourceDelta": {"source": "delta", "sha256": "not-a-hash"}}):
                        item["contemporary"] = bad
                        self.assertFalse(view()["valid"])
                    delta = {"source": "delta", "sha256": "7" * 64}
                    item["contemporary"] = {"sourceDelta": delta}
                    result = view()
                    self.assertTrue(result["valid"], result.get("error"))
                    props = next(n["properties"] for n in result["nodes"] if n["id"] == "case:codex")
                    self.assertEqual(props[section]["sourceDelta"], delta)
                    del admission[section]
                for owner in (report["evidenceAdmission"], readback):
                    for key in ("entry", "packageSha256", "host"):
                        owner["caseBindings"]["claude-code"][key] = bindings["codex"][key]
                        self.assertFalse(view()["valid"])
                        owner["caseBindings"] = deepcopy(bindings)
                evidence = report["evidenceAdmission"]
                evidence["obligationEvidence"] = {"extra": {"baseCase": "claude-code",
                    "current": {"subject": readback["subject"], "packageSha256": packages["codex"]}}}
                self.assertFalse(view()["valid"])
                del evidence["obligationEvidence"]
                evidence["obligationEvidence"] = {"extra": {"entry": "unknown",
                    "current": {"subject": readback["subject"], "packageSha256": packages["codex"]}}}
                self.assertIn("undeclared entry", view()["error"])
                del evidence["obligationEvidence"]
                readback["obligationToCase"]["result"] = ["claude-code"]
                self.assertFalse(view()["valid"])
                readback["obligationToCase"]["result"] = ["codex"]
                del report["hostChecks"]["claude-code"]
                self.assertFalse(view()["valid"])

            hosts.pop()
            policy["cases"].pop()
            policy["requiredHosts"] = ["codex"]
            report, readback = self._observation(commit(), contract["delivery"]["version"],
                                                 {"codex": packages["codex"]}, ["codex"])
            self.assertTrue(view()["valid"])
            readback["obligationToCase"] = {"result": ["codex"]}  # Single-host 3.3.21
            self.assertTrue(view()["valid"])
            report["evidenceAdmission"]["obligationToCase"] = {"result": ["claude-code"]}
            self.assertFalse(view()["valid"])
            del report["evidenceAdmission"]["obligationToCase"]
            readback["obligationToCase"]["result"] = ["claude-code"]
            self.assertFalse(view()["valid"])
            readback["obligationToCase"]["result"] = ["codex"]
            readback["caseBindings"] = {"codex": bindings["codex"]}
            self.assertFalse(view()["valid"])
            report["evidenceAdmission"]["caseBindings"] = readback["caseBindings"]
            self.assertTrue(view()["valid"])
            readback["caseBindings"] = {"codex": bindings["claude-code"]}
            self.assertFalse(view()["valid"])

    def test_release_graph_rechecks_pinned_sources_and_keeps_isolated_nodes(self):
        with self._graph_repository() as (root, contract, write, commit):
            contract["cycle"] = {"qualificationHosts": ["pi"], "futureAdaptationCandidates": [
                {"id": name, "name": name.title(), "sources": ["https://example.org/"]} for name in ("pi", "other")]}
            contract["acceptance"]["duties"] = [dict.fromkeys(
                ("id", "name", "activationWhen", "requiredOutcome", "normalEntry", "failureOracle"), "sample")]
            host, = contract["delivery"]["hostProjections"]
            version, package_sha, manifest = host["packageVersion"], host["packageSha256"], host["manifest"]
            writer = "plugins/preview/writer.py"
            write(root / writer, "preview")
            contract["capabilityMap"] = {"coordinationEntry": {"source": DEVELOPMENT_FILE, "sections": [
                {"id": "scope", "host": ["pi"], "duties": ["sample"], "fileWriter": writer},
                {"id": "dual", "host": ["codex"], "duties": ["sample"], "source": manifest}]}}
            subject = commit()
            (root / DEVELOPMENT_FILE).write_text("Changed working tree", encoding="utf-8")
            declared = self._view(root, focus="scope:isolated", labels=["claim=function", "claim=lifecycle"])
            self.assertEqual((declared["state"], declared["acceptance"], declared["edges"]), ("declared", None, []))
            self.assertEqual([node["id"] for node in declared["nodes"]], ["scope:isolated"])
            focus = self._view(root, focus=manifest)
            self.assertEqual({n["kind"] for n in focus["nodes"]}, {"file", "host-projection", "guidance-section"})
            file, = [n for n in focus["nodes"] if n["kind"] == "file"]
            self.assertEqual(file["properties"]["behavioralImpact"], "unknown")

            run = root / "run"
            report, readback = self._observation(subject, version, {"codex": package_sha}, ["example"])
            report_path = run / "report.json"
            readback["reportSha256"] = report_sha = write(report_path, report)
            receipt = readback["phases"][0]["root"]
            readback_path = run / "readback.json"
            pins = {"report_sha256": report_sha, "readback_sha256": write(readback_path, readback)}
            observed = self._view(root, run=run, focus="A01", **pins)
            self.assertEqual(observed["state"], "observed")
            self.assertEqual(observed["subject"]["packageSha256"], package_sha)
            self.assertEqual({node["id"] for node in observed["nodes"]},
                {"requirement:A01", "scope:ordinary", "case:example", "obligation:result"})
            self.assertTrue(observed["acceptance"]["candidateEligible"])
            self.assertTrue(observed["acceptance"]["obligationsRechecked"])
            package = self._view(root, run=run, focus=manifest, **pins)
            self.assertEqual(package["acceptance"], observed["acceptance"])
            for selection in ({"focus": "qualification-host:pi"}, {"labels": ["host=pi"]},
                              {"focus": "guidance-section:scope"}, {"focus": "guidance-section:dual"},
                              {"focus": "file:" + DEVELOPMENT_FILE}, {"focus": writer},
                              {"labels": ["kind=qualification-host"]}, {"labels": ["kind=candidate-host"]}):
                preview = query_release_graph(root, run=run, **selection, **pins)
                self.assertIn("no applicable", preview.get("error", ""))
            self.assertEqual(observed["acceptance"]["host"], "codex")

            with patch.dict(report["evidenceAdmission"], packageReuse={"example": {}}):
                altered = write(report_path, report)
                pin = write(readback_path, {**readback, "reportSha256": altered})
                invalid = query_release_graph(root, run=run, report_sha256=altered, readback_sha256=pin)
                self.assertIn("package reuse", invalid.get("error", ""))
            write(report_path, report)
            altered = write(readback_path, {**readback, "subject": {"threadId": "an-application-task"}})
            foreign = query_release_graph(root, run=run, **{**pins, "readback_sha256": altered})
            self.assertEqual(foreign["state"], "unavailable", foreign)
            self.assertIn("same acceptance subject", foreign["error"])
            drift = deepcopy(readback)
            drift["phases"][1]["root"] = {**receipt, "epoch": "different-input"}
            changed_pin = write(readback_path, drift)
            self.assertFalse(query_release_graph(root, run=run, **{**pins, "readback_sha256": changed_pin})["valid"])
            write(readback_path, readback)
            build = development._release_relations

            def change_during_query(*arguments, **options):
                relations = build(*arguments, **options)
                report_path.write_bytes(b"Changed while deriving the graph")
                return relations

            with patch.object(development, "_release_relations", side_effect=change_during_query):
                raced = query_release_graph(root, run=run, **pins)
            self.assertEqual((raced["state"], raced["nodes"]), ("unavailable", []))
            self.assertIn("differs from its pin", raced["error"])

            for field in ("mechanismFiles", "referenceFiles"):
                host[field] = [DEVELOPMENT_FILE]
                commit()
                invalid = query_release_graph(root, focus=DEVELOPMENT_FILE)
                self.assertEqual((invalid["state"], invalid["nodes"]), ("unavailable", []))
                self.assertIn("absent from the Git package", invalid["error"])
                del host[field]


class SuccessorDevelopmentTests(ContractTestCase):
    def setUp(self):
        super().setUp()
        self.contract = json.loads((ROOT / DEVELOPMENT_FILE).read_text(encoding="utf-8"))

    def test_development_grant_and_withdrawal_move_intent_but_never_readiness(self):
        contract = self.contract
        self._check_release_projection(contract, frozen=False)
        release = contract["authority"]["conditionalRelease"]
        claims = contract["claimCeiling"]
        for field in ("ready", "candidateEligible", "functionalCompletion"):
            with self.subTest(field=field), self.rejected_change() as changed:
                (changed["authority"]["conditionalRelease"] if field == "ready"
                 else changed["claimCeiling"])[field] = True
        release["decision"] = "not-authorized"
        self.assertTrue(self.errors(contract))
        claims["releaseIntent"] = "not-authorized"
        self.assertEqual(self.errors(contract), [])
        release["decision"] = "user-authorized-after-acceptance"
        self.assertTrue(self.errors(contract))

    def test_3325_requires_co_review_and_integration_even_with_nonempty_release_text(self):
        for frozen in (False, True):
            candidate = deepcopy(self.contract)
            candidate["cycle"]["targetVersion"] = "3.3.25"
            release = candidate["authority"]["conditionalRelease"]
            release["target"] = "3.3.25"
            self._check_release_projection(candidate, frozen=frozen)
            for condition in (
                    "independent-review-and-hosted-checks",
                    "antigravity-review-of-same-candidate-before-pr-merge",
                    "pr-integration-and-recheck-of-integrated-revision",
                    "existing-scope-installation-and-effect-verification"):
                with self.subTest(frozen=frozen, condition=condition):
                    altered = deepcopy(candidate)
                    rule = altered["authority"]["conditionalRelease"]
                    rule["rule"] = "Complete release checks."
                    rule["conditions"] = [c for c in rule["conditions"] if c != condition]
                    self.assertIn("conditional publication authority is not present readiness",
                                  self.errors(altered))

    def test_reviewed_formats_do_not_set_authority_or_relax_historical_budgets(self):
        self.assertEqual(admission.DUAL_HOST_TARGETS, DUAL_PATCHES)
        self.assertEqual(development._QUALIFICATION_TARGETS, QUALIFICATION_PATCHES)
        self.assertEqual(admission.ADVISORY_COMPLEXITY_TARGETS, DUAL_PATCHES[1:])
        self.assertNotIn(self.unselected_patch_target(), admission.ADVISORY_COMPLEXITY_TARGETS)

    def test_only_early_3322_development_allowed_one_package(self):
        for target, frozen in product(DUAL_PATCHES, (False, True)):
            with self.subTest(target=target, frozen=frozen):
                candidate = deepcopy(self.contract)
                candidate['cycle']['targetVersion'] = candidate['authority']['conditionalRelease']['target'] = target
                self._check_release_projection(candidate, frozen=frozen)
                self.isolate_codex(candidate)
                errors = self.errors(candidate)
                direct = admission.admission_contract_errors(candidate)
                if target == '3.3.22' and not frozen:
                    self.assertEqual(errors, [])
                    self.assertEqual(direct, [])
                    # The early one-host projection cannot inherit a later
                    # Antigravity observation, even with the authentic ID.
                    observations = candidate['capabilityMap']['localObservations']
                    foreign = next(o for o in self.contract['capabilityMap']['localObservations']
                                   if o['host'] == 'antigravity')
                    self.assertNotIn(foreign, observations)
                    observations.append(deepcopy(foreign))
                    self.assertIn('capability observation identity is invalid', self.errors(candidate))
                else:
                    self.assertIn('delivery hosts must match the authorized version scope', errors)
                    self.assertTrue(direct, 'direct admission must require both packages')

    @staticmethod
    def isolate_codex(contract):
        from tests.product.test_admission import CurrentDevelopmentEvidenceTests
        CurrentDevelopmentEvidenceTests.isolate_codex_history(contract)

    def test_selected_package_does_not_inherit_other_hosts_coverage(self):
        self.assertEqual(self.errors(self.contract), [])
        report = admission.assess_development_evidence(ROOT, self.contract, None)
        self.assertFalse(report["candidateEligible"])
        self.assertFalse(report["acceptedCases"])
        rows = self.contract["capabilityMap"]["entrySurfaces"]["rows"]
        next(r for r in rows if r["host"] == "antigravity")["officialSource"] = "https://developers.openai.com/codex/"
        self.assertTrue(self.errors(self.contract))

    def test_delivery_cannot_skip_a_host_or_count_a_preview(self):
        contract = self.contract
        projections = contract["delivery"]["hostProjections"]
        previews = contract["cycle"]["qualificationHosts"]
        self.assertFalse(admission.admission_contract_errors(contract))
        for group, extra in ((previews, projections[0]["id"]), (projections, projections[0]),
                             (projections, {**projections[0], "id": "unassessed"})):
            group.append(extra)
            with self.subTest(extra=extra if isinstance(extra, str) else extra["id"]):
                self.assertTrue(admission.admission_contract_errors(contract))
            group.pop()

    def test_distinct_entry_and_shared_lifecycle(self):
        contract = self.contract
        policy = contract["acceptance"]["admission"]
        lifecycle = next(c for c in policy["cases"] if c["scope"] == "v33-ag-lifecycle")
        def identity():
            return admission._reuse_definition(contract, lifecycle)
        original = identity()
        entries = contract["capabilityMap"]["entrySurfaces"]["rows"]
        editor = next(e for e in entries if e["id"] == "ag-vscode")
        with patch.dict(editor, execution="other"):
            self.assertNotEqual(identity(), original)
        codex = next(p for p in contract["delivery"]["hostProjections"] if p["id"] == "codex")
        with patch.dict(codex, packageSha256="a" * 64):
            self.assertNotEqual(identity(), original)
        with patch.dict(lifecycle["conditions"], relatedEntries=["ag-vscode"]):
            self.assertTrue(admission.admission_contract_errors(contract))
        for row in policy["cases"] + policy["scopes"]:
            if row["entry"] == "ag-vscode":
                row["entry"] = "ag-acp"
        self.assertTrue(admission.admission_contract_errors(contract))

    def test_root_manifest_cannot_claim_sibling_package_files(self):
        host = next(p for p in self.contract["delivery"]["hostProjections"] if p["id"] == "codex")
        original = host["manifest"]
        host.update(packageId="yiyuan-accord-antigravity",
                    manifest="plugins/yiyuan-accord-antigravity/plugin.json")
        for case in self.contract["acceptance"]["admission"]["cases"]:
            if "packageFiles" in case:
                case["packageFiles"] = [host["manifest"] if f == original else f for f in case["packageFiles"]]
        self.assertTrue(admission.admission_contract_errors(self.contract))

    def test_entry_responsibilities_bind_their_own_consequences(self):
        from yiyuan_accord.admission import admission_contract_errors
        from yiyuan_accord.development import _release_relations

        self.assertEqual(admission_contract_errors(self.contract), [])
        nodes, _ = _release_relations(self.contract, None, None)
        for entry in ("chatgpt-desktop", "chatgpt-mobile"):
            node = nodes["obligation:a02-remote-message-result-" + entry]
            self.assertEqual(node["labels"]["entry"], [entry])
            self.assertEqual(node["properties"]["role"], "communication")
            self.assertTrue(node["properties"]["predicate"].endswith("/modes/remote/messageAndResultCorrelated"))
            self.assertEqual(node["properties"]["state"], "unobserved")
        self.assertEqual(nodes["obligation:a02-ide-shared-core-use"]["properties"]["role"], "shared-core-client")
        self.assertEqual(nodes["obligation:a02-sdk-operation-outcome"]["properties"]["role"], "sdk")
        policy = self.contract["acceptance"]["admission"]
        a02 = next(rule for rule in policy["acceptanceRequirements"] if rule["id"] == "A02")
        message = next(item for item in a02["outcomeObligations"] if item["id"] == "a02-remote-message-result-chatgpt-desktop")
        pointer = message["pointer"]
        for substituted in (pointer.replace("desktop", "mobile"), pointer.replace("desktop", "desktopp"),
                            "/authority/noUnrequestedModeActivation"):
            with self.subTest(pointer=substituted):
                message["pointer"] = substituted
                self.assertTrue(admission_contract_errors(self.contract))
                with self.assertRaisesRegex(ValueError, "A02 obligations"):
                    _release_relations(self.contract, None, None)
        message["pointer"] = pointer
        lifecycle_scope = next(s for s in policy["scopes"] if s["id"] == "v33-admitted-entry-lifecycle")
        model = lifecycle_scope["conditions"].pop("entryEvidenceModel")
        self.assertTrue(admission_contract_errors(self.contract))
        lifecycle_scope["conditions"]["entryEvidenceModel"] = model
        coverage = next(c for c in policy["cases"] if c["scope"] == "v33-codex-entry-coverage")
        rows = coverage["expected"]["effect"]["entryCapabilityCoverage"]
        remote = rows["chatgpt-mobile"]["modes"]["remote"]
        for wrong in (rows["cx-cli"], {"authorizedHostAndTaskBound": True}, {**remote, "messageAndResultCorrelated": 1}):
            with self.subTest(fields=wrong):
                rows["chatgpt-mobile"]["modes"]["remote"] = wrong
                self.assertTrue(admission_contract_errors(self.contract))
        rows["chatgpt-mobile"]["modes"]["remote"] = remote
        lifecycle = next(c for c in policy["cases"] if c["scope"] == "v33-admitted-entry-lifecycle")
        matrix = lifecycle["expected"]["effect"]["entryLifecycle"]
        matrix["chatgpt-desktop"]["modes"]["remote"] = matrix["cx-cli"]
        self.assertTrue(admission_contract_errors(self.contract))

    def test_public_installation_source_retains_legacy_contracts_and_rejects_invalid_references(self):
        message = 'public installation source must identify a full, nonzero Git commit'
        for bad in (None, 'invalid', '0' * 40):
            with self.subTest(source=bad):
                candidate = deepcopy(self.contract)
                if bad is None:
                    candidate['delivery'].pop('publicInstallationSource')
                else:
                    candidate['delivery']['publicInstallationSource'] = bad
                self.assertIn(message, self.errors(candidate))
        legacy = historical_development()
        self.assertNotIn('publicInstallationSource', legacy['delivery'])
        self.assertNotIn(message, self.errors(legacy))

    def unselected_patch_target(self):
        patch = max(int(v.split(".")[-1]) for v in (*SELECTED_PATCHES, self.contract["cycle"]["targetVersion"]))
        return f"3.3.{patch + 1}"

    def _check_release_projection(self, candidate, *, frozen):
        cycle = candidate['cycle']
        release = candidate['authority']['conditionalRelease']
        claims = candidate['claimCeiling']
        release['decision'] = 'user-authorized-after-acceptance'
        claims['releaseIntent'] = 'conditional-v3.3-release-after-acceptance'
        candidate['status'] = 'candidate-frozen' if frozen else 'in-development'
        cycle['versionState'] = ('final-candidate-not-publication-proof'
                                 if frozen else 'development-target-not-published')
        version = cycle['targetVersion'] if frozen else cycle['targetVersion'] + '-dev.1'
        candidate['delivery']['version'] = version
        for p in candidate["delivery"]["hostProjections"]:
            p["packageVersion"] = version
        self.assertEqual(self.errors(candidate), [])
        self.assertFalse(release['ready'])
        self.assertFalse(claims['functionalCompletion'])
        self.assertFalse(claims['candidateEligible'])

    def test_selected_targets_retain_unversioned_future_and_unqualified_claims(self):
        for target, frozen in product(SELECTED_PATCHES, (False, True)):
            with self.subTest(target=target, frozen=frozen):
                candidate = deepcopy(self.contract)
                candidate['cycle']['targetVersion'] = target
                if target not in DUAL_PATCHES:
                    self.isolate_codex(candidate)
                if target not in QUALIFICATION_PATCHES:
                    candidate['cycle'].pop('qualificationHosts')
                    candidate['cycle']['additionalHostAdaptation'] = 'deferred'
                    scope = candidate['authority']['scope']
                    scope[scope.index('selected-host-qualification')] = 'conditional-v3.3-release'
                candidate['authority']['conditionalRelease']['target'] = target
                self._check_release_projection(candidate, frozen=frozen)
                candidate['cycle']['futureAdaptationVersion'] = '3.4'
                self.assertIn('future candidates must retain their version-bound planning status, not current delivery',
                              self.errors(candidate))

    def test_authorized_v33_final_freeze_preserves_unqualified_claims(self):
        candidate = deepcopy(self.contract)
        self._check_release_projection(candidate, frozen=True)
        for kind in ('missing-authority', 'unauthorized', 'wrong-authority', 'ready', 'complete', 'eligible',
                     'target', 'unselected-patch', 'published', 'state', 'status', 'dev-version', 'final-build', 'projection'):
            altered = deepcopy(candidate)
            release = altered['authority']['conditionalRelease']
            if kind == 'missing-authority': altered['authority'].pop('conditionalRelease')
            elif kind == 'unauthorized': release['decision'] = 'not-authorized'
            elif kind == 'wrong-authority': release['target'] = '3.2.1'
            elif kind == 'ready': release['ready'] = True
            elif kind == 'complete': altered['claimCeiling']['functionalCompletion'] = True
            elif kind == 'eligible': altered['claimCeiling']['candidateEligible'] = True
            elif kind in ('target', 'unselected-patch'):
                target = '3.4.0' if kind == 'target' else self.unselected_patch_target()
                altered['cycle']['targetVersion'] = release['target'] = target
                altered['delivery']['version'] = target
                altered['delivery']['hostProjections'][0]['packageVersion'] = target
            elif kind == 'published': altered['cycle']['versionState'] = 'published'
            elif kind == 'state': altered['cycle']['versionState'] = 'development-target-not-published'
            elif kind == 'status': altered['status'] = 'in-development'
            elif kind == 'dev-version': altered['delivery']['version'] = '3.3.0-dev.1'
            elif kind == 'final-build': altered['delivery']['version'] = '3.3.0+codex.20261021000000'
            else: altered['delivery']['hostProjections'][0]['packageVersion'] = '3.3.0-dev.1'
            with self.subTest(kind=kind):
                errors = self.errors(altered)
                self.assertTrue(errors)
                if kind in ('target', 'unselected-patch'):
                    for error in ('conditional publication authority is not present readiness',
                                  '3.3 candidate freezing requires the bound conditional release authority'):
                        self.assertIn(error, errors)

    def test_unselected_development_target_is_not_admitted(self):
        for target in (self.unselected_patch_target(), '3.4.0'):
            with self.subTest(target=target):
                altered = deepcopy(self.contract)
                altered['status'] = 'in-development'
                altered['cycle']['versionState'] = 'development-target-not-published'
                altered['cycle']['targetVersion'] = altered['authority']['conditionalRelease']['target'] = target
                altered['delivery']['version'] = target+'-dev.1'
                altered['delivery']['hostProjections'][0]['packageVersion'] = target+'-dev.1'
                self.assertIn('conditional publication authority is not present readiness', self.errors(altered))

    def test_native_codex_source_accepts_help_center_without_promoting_effect(self):
        altered = deepcopy(self.contract)
        native = next(row for row in altered["capabilityMap"]["native"]
                      if row["host"] == "codex")
        native["officialSource"] = (
            "https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex")
        self.assertEqual(self.errors(altered), [])
        self.assertEqual(native["currentEffect"], "unverified")
        for source in ("http://help.openai.com/en/articles/20001275",
                       "https://help.openai.com.attacker.example/article",
                       "https://support.claude.com/article",
                       "https://user@help.openai.com/article"):
            native["officialSource"] = source
            with self.subTest(source=source):
                self.assertIn("native capability needs the relevant official host source",
                              self.errors(altered))

    def test_cli_reports_unicode_as_utf8_under_legacy_output_encoding(self):
        # Exercise the real CLI/stream boundary without coupling an encoding
        # assertion to task evidence or unknown residue in the source checkout.
        # Whole-source validity is checked separately on an exact clean snapshot.
        for options in ([], ['--json']):
            for valid in (True, False):
                with self.subTest(options=options, valid=valid):
                    script = ("from unittest.mock import patch\n"
                              "from yiyuan_accord.__main__ import main\n"
                              "with patch('yiyuan_accord.__main__.verify_product', return_value="
                              + repr({'valid': valid, 'message': '纳入开发'}) + ") as producer:\n"
                              "    status = main()\n"
                              "    producer.assert_called_once()\n"
                              "    raise SystemExit(status)\n")
                    result = subprocess.run(
                        [sys.executable, '-B', '-c', script, 'verify', *options],
                        cwd=ROOT, env={**os.environ, 'PYTHONIOENCODING': 'cp1252'},
                        capture_output=True, timeout=30)
                    self.assertEqual(result.returncode, 0 if valid else 1,
                                     result.stderr.decode('utf-8', errors='replace'))
                    output = result.stdout.decode('utf-8')
                    self.assertIn('纳入开发', output)
                    self.assertIs(json.loads(output)['valid'], valid)

    def test_current_and_historical_contracts_keep_separate_authority(self):
        self.assertEqual(self.errors(self.contract), [])
        old = historical_development()
        self.assertEqual(self.errors(old), [])
        self.assertEqual(old["status"], "candidate-frozen")
        self.assertEqual(old["authority"]["conditionalRelease"]["decision"],
                         "user-authorized-after-acceptance")
        self.assertIn(self.contract["authority"]["conditionalRelease"]["decision"],
                      ("not-authorized", "user-authorized-after-acceptance"))
        self.assertFalse(self.contract["authority"]["conditionalRelease"]["ready"])
        manifest = json.loads((ROOT / self.contract["delivery"]["hostProjections"][0]["manifest"])
                              .read_text(encoding="utf-8"))
        self.assertEqual(self.contract["delivery"]["version"], manifest["version"])
        self.assertEqual(json.loads((ROOT / "product/plugin-metadata.json").read_bytes())["version"],
                         manifest["version"])
        base_version = manifest["version"].split('-', 1)[0].split('+', 1)[0]
        self.assertEqual(self.contract["authority"]["conditionalRelease"]["target"], base_version)
        if self.contract["status"] == 'candidate-frozen':
            self.assertEqual(manifest["version"], base_version)
        self.assertEqual(self.contract["predecessorSnapshot"], old["predecessorSnapshot"])
        self.assertEqual({p["id"] for p in self.contract["delivery"]["hostProjections"]}, {"codex", "antigravity"})
        self.assertEqual({p["id"] for p in old["delivery"]["hostProjections"]}, {"codex", "claude-code"})
        self.assertEqual(self.contract["cycle"]["claudeAdaptation"], "candidate-only")
        self.assertEqual(self.contract["cycle"]["futureAdaptationVersion"], "undecided")
        self.assertEqual(self.contract["cycle"]["existingHosts"], ["codex", "antigravity"])

    def test_development_cannot_borrow_publication_or_expand_hosts(self):
        for section, field, value in (
                ("authority", "scope", self.contract["authority"]["scope"] + ["conditional-v3.2-release"]),
                ("cycle", "priorityHosts", ["codex"]),
                ("cycle", "additionalHostAdaptation", "deferred"),
                ("cycle", "qualificationHosts", ["claude"] * 4),
                ("cycle", "futureAdaptationCandidates", self.contract["cycle"]["futureAdaptationCandidates"][:1]),
                ("cycle", "claudeAdaptation", "automatically-enabled"),
                ("cycle", "claudeAdaptation", "next-version-not-in-v3.3-distribution"),
                ("cycle", "claudeAdaptation", "cancelled-by-user"),
                ("cycle", "futureAdaptationVersion", "3.3"),
                ("cycle", "futureAdaptationVersion", "3.4"),
                ("cycle", "claudeAdaptation", "candidate-for-v3.4"),
                ("cycle", "futureAdaptationCandidates", []),
                ("cycle", "existingHosts", ["codex", "claude-code", "new-host"]),
                ("cycle", "versionState", ("development-target-not-published"
                    if self.contract["status"] == "candidate-frozen" else "final-candidate-not-publication-proof")),
                ("claimCeiling", "functionalCompletion", True),
                ("claimCeiling", "releaseIntent", "conditional-v3.2-release-after-acceptance"),
                ("acceptance", "currentQualification", "qualified"),
                ("ordinaryUser", "manualRescueAcceptance", True),
                ("ordinaryUser", "modePrerequisites", ["goal"]),
                ("ordinaryUser", "modeActivation", "automatic"),
                ("ordinaryUser", "technicalOrchestration", "user-owned")):
            with self.subTest(section=section, field=field), self.rejected_change() as changed:
                changed[section][field] = value
        for field, value in (("decision", "automatically-authorized"), ("ready", True)):
            with self.rejected_change() as changed:
                changed["authority"]["conditionalRelease"][field] = value

    def test_previous_identity_and_current_scope_cannot_be_rewritten(self):
        with self.rejected_change() as changed:
            changed["previousDevelopmentSnapshot"] = "main:product/development.json"
        with self.rejected_change() as changed:
            changed["delivery"]["hostProjections"].append(historical_development()["delivery"]["hostProjections"][1])
        for field, value in (("path", "docs/operations/BASELINE-v3.3.md"),
                             ("procedures", "docs/operations/PROCEDURE-v3.3.md"),
                             ("reviewState", "functionally-complete"),
                             ("id", None), ("id", "unbound"),
                             ("revision", None), ("revision", "r0")):
            with self.rejected_change() as changed:
                changed["consensusNode"][field] = value

    def test_future_host_removal_loses_plan_alignment(self):
        cycle = self.contract["cycle"]
        cycle["futureAdaptationCandidates"] = [
            row for row in cycle["futureAdaptationCandidates"] if row["id"] in cycle["qualificationHosts"]]
        self.assertIn("future hosts differ between plan and machine projection",
                      development._successor_navigation_errors(ROOT, self.contract["consensusNode"], cycle))

    def test_preview_host_substitution_loses_plan_alignment(self):
        cycle = self.contract["cycle"]
        cycle["qualificationHosts"][-1] = "opencode"
        self.assertIn("preview hosts differ between plan and machine projection",
                      development._successor_navigation_errors(ROOT, self.contract["consensusNode"], cycle))

    def test_consensus_revision_is_data_but_must_match_the_plan(self):
        changed = deepcopy(self.contract)
        revision = "r" + str(int(self.contract["consensusNode"]["revision"][1:]) + 1)
        changed["consensusNode"]["revision"] = revision
        self.assertEqual(self.errors(changed), [])
        self.assertIn("current consensus node metadata differs between plan and machine projection",
                      development._successor_navigation_errors(ROOT, changed["consensusNode"]))
        original = development._bounded_regular_bytes
        plan = ROOT / development.V5_DOCUMENTS["PLAN"]
        def revised(path):
            data, state = original(path)
            if path == plan:
                old = ("修订：" + self.contract["consensusNode"]["revision"]).encode()
                data = data.replace(old, ("修订：" + revision).encode(), 1)
            return data, state
        with patch.object(development, "_bounded_regular_bytes", side_effect=revised):
            self.assertEqual(development._successor_navigation_errors(ROOT, changed["consensusNode"]), [])

    def test_dynamic_documents_allow_prose_updates_but_require_mappings(self):
        original = development._bounded_regular_bytes
        baseline = ROOT / development.V5_DOCUMENTS["BASELINE"]
        replacement = None

        def changed(path):
            data, state = original(path)
            if path == baseline:
                return (replacement if replacement is not None else data + b"\nRevised prose.\n"), state
            return data, state

        with patch.object(development, "_bounded_regular_bytes", side_effect=changed):
            self.assertTrue(verify_development(ROOT)["valid"])
            replacement = baseline.read_bytes().replace(b"F08", b"missing")
            self.assertTrue(any("mappings unresolved" in error for error in verify_development(ROOT)["errors"]))
        with self.assertRaisesRegex(ValueError, "human-maintained"):
            development.render_development_plan(self.contract)

    def test_input_adapter_change_is_versioned_and_codex_only(self):
        previous = delivery_adapter_contract("codex", "yiyuan-accord-codex")
        current = delivery_adapter_contract("codex", "yiyuan-accord-codex", development_schema=V5_SCHEMA)
        self.assertEqual(previous["entry"], "host-skill")
        self.assertEqual(current["entry"], "direct-native-input-duties")
        self.assertEqual(previous["ordinaryPrerequisites"], [])
        self.assertIn("host-path-node", current["ordinaryPrerequisites"])
        self.assertIn("supported-native-task-hooks", current["ordinaryPrerequisites"])
        self.assertIn("enabled-currently-trusted-input-hook", current["ordinaryPrerequisites"])
        current_checkpoint = dict(current["optionalTaskCheckpoint"])
        self.assertNotIn("Stop", current_checkpoint["nativeEvents"])
        self.assertEqual(current_checkpoint["effect"], "inspect-local-results-and-preserve-unfinished-state")
        self.assertIn("Stop", previous["optionalTaskCheckpoint"]["nativeEvents"])
        self.assertEqual(current_checkpoint["nativeEvents"][-1], "SessionStart")
        self.assertEqual(current_checkpoint["nativeEvents"][:-1], [
            event for event in previous["optionalTaskCheckpoint"]["nativeEvents"] if event != "Stop"])
        current_checkpoint["nativeEvents"] = previous["optionalTaskCheckpoint"]["nativeEvents"]
        current_checkpoint["effect"] = previous["optionalTaskCheckpoint"]["effect"]
        self.assertIn("caller-rechecks-authority", current_checkpoint.pop("resumeReconciliation"))
        self.assertIn("native-window-not-occupancy", current_checkpoint.pop("contextAssessment"))
        self.assertIn("connection-and-turn-bound", current_checkpoint.pop("contextSignals"))
        self.assertIn("missing-is-unknown", current_checkpoint.pop("nativeContext"))
        self.assertIn("missing-is-unknown", current_checkpoint.pop("nativeHostObservation"))
        storage = current_checkpoint.pop("storage")
        self.assertEqual(storage["override"], "YIYUAN_ACCORD_TASK_STATE_DIR")
        self.assertEqual(storage["default"], "user-home/.yiyuan-accord/task-state")
        self.assertEqual(previous["optionalTaskCheckpoint"], current_checkpoint)
        self.assertEqual(delivery_adapter_contract("claude-code", "yiyuan-accord-claude"),
                         delivery_adapter_contract("claude-code", "yiyuan-accord-claude", development_schema=V5_SCHEMA))

    def test_unavailable_previous_definition_fails_as_a_report(self):
        original = development._bounded_git_bytes

        def unavailable(root, args, **kwargs):
            if args == ("show", development.PREVIOUS_DEVELOPMENT):
                raise subprocess.SubprocessError("historical object unavailable")
            return original(root, args, **kwargs)

        with patch.object(development, "_bounded_git_bytes", side_effect=unavailable):
            result = verify_development(ROOT)
        self.assertFalse(result["valid"])
        self.assertTrue(any("historical object unavailable" in error for error in result["errors"]))


class DeclarationCaseBindingTests(unittest.TestCase):
    """Static declaration diagnostics; no Agent, observer or evidence execution."""

    def setUp(self):
        self.contract = json.loads((ROOT / DEVELOPMENT_FILE).read_text(encoding="utf-8"))

    def test_current_static_cli_exposes_gaps_without_promoting_qualification(self):
        from yiyuan_accord import __main__ as cli
        with patch.object(sys, "argv", ["yiyuan_accord", "verify-development", "--root", str(ROOT), "--json"]), \
                patch.object(cli, "_emit") as emit:
            self.assertEqual(cli.main(), 0)
        report, as_json = emit.call_args.args
        self.assertTrue(as_json)
        self.assertTrue(report["valid"], report["errors"])
        release = self.contract["authority"]["conditionalRelease"]
        if release["target"] == "3.3.25":
            self.assertEqual(report["releaseChecks"],
                             dict.fromkeys(release["conditions"], "not-evaluated-by-verifier"))
        summary = report["declarationSummary"]
        self.assertEqual(summary["scope"], "current-v3.3-case-binding-declarations-only")
        self.assertIn("No evidence observed", summary["claimLimit"])
        # This CLI runs against the live declaration, not a frozen twelve-case
        # fixture. New legitimate cases must change its counts and gap rows.
        policy = self.contract["acceptance"]["admission"]
        required = {(scope_id, claim) for claim, ids in policy["requiredCoverage"].items()
                    for scope_id in ids}
        declared = {(scope["id"], claim) for scope in policy["scopes"] for claim in scope["claims"]}
        bound = {(case["scope"], claim) for case in policy["cases"] for claim in case["claims"]}
        without_cases = {scope_id for scope_id, claim in required - bound}
        self.assertEqual({key: summary[key] for key in (
            "coverageTotal", "coverageDefined", "coverageUnbound", "coverageWithoutCases", "casesDefined")}, {
                "coverageTotal": len(required), "coverageDefined": len(required & declared),
                "coverageUnbound": len(required - declared), "coverageWithoutCases": len(without_cases),
                "casesDefined": len(policy["cases"])})
        gaps = summary["caseBindingGaps"]
        joint_scopes = set(next(row for row in policy["acceptanceRequirements"] if row["id"] == "A08")
                           ["requiredCoverage"].get("function", []))
        expected_gap_pairs = set()
        for scope in policy["scopes"]:
            for claim in scope["claims"]:
                if (scope["id"], claim) not in required:
                    continue
                cases = [case for case in policy["cases"]
                         if case["scope"] == scope["id"] and claim in case["claims"]]
                dimensions = ("duties", "qualityAxes", "scenarios")
                missing = any(set(scope[key]) - {value for case in cases for value in case[key]}
                              for key in dimensions)
                joint_missing = claim == "function" and scope["id"] in joint_scopes and not any(
                    all(set(scope[key]) <= set(case[key]) for key in dimensions) for case in cases)
                if not cases or missing or joint_missing:
                    expected_gap_pairs.add((scope["id"], claim))
        # Zero declaration gaps still leave evidence and qualification unverified.
        self.assertEqual(summary["coverageWithCaseBindingGaps"], len(expected_gap_pairs))
        self.assertEqual({(scope_id, claim) for scope_id, claims in gaps.items() for claim in claims},
                         expected_gap_pairs)
        self.assertEqual({scope_id for scope_id, claims in gaps.items()
                          if any(not gap["caseIds"] for gap in claims.values())}, without_cases)
        # Ended one-use instances retain evidence, not a future PASS obligation.
        for scope_id, claim in required - bound:
            gap = gaps[scope_id][claim]
            scope = next(s for s in policy['scopes'] if s['id'] == scope_id)
            for key in ('duties', 'qualityAxes', 'scenarios'):
                self.assertEqual(set(gap['missingDimensions'][key]), set(scope[key]))
        self.assertFalse(report["functionalCompletion"])
        self.assertFalse(report["candidateEligible"])
        self.assertEqual(report["currentHostBehavior"], "unverified")
        self.assertEqual(report["incrementalValue"], "unverified")

    def test_summary_matches_admission_and_never_observes_or_mutates(self):
        before = deepcopy(self.contract)
        with patch.object(admission, "_git", side_effect=AssertionError("unexpected Git observation")), \
                patch.object(admission, "evidence_subject", side_effect=AssertionError("unexpected subject lookup")), \
                patch.object(admission.subprocess, "run", side_effect=AssertionError("unexpected external program")):
            summary = admission.declaration_case_binding_summary(self.contract)
            report = admission.assess_development_evidence(ROOT, self.contract, None)
        self.assertEqual(self.contract, before)
        self.assertEqual(summary["caseBindingGaps"], report["caseBindingGaps"])
        for key in ("coverageTotal", "coverageDefined", "coverageUnbound", "coverageWithoutCases",
                    "coverageWithCaseBindingGaps", "casesDefined"):
            self.assertEqual(summary[key], report["progress"][key], key)
        self.assertEqual(report["acceptedCases"], [])
        self.assertFalse(report["functionalCompletion"])
        self.assertFalse(report["candidateEligible"])

    def test_aggregate_case_dimensions_do_not_replace_one_complete_episode(self):
        from yiyuan_accord.admission import declaration_case_binding_summary, assess_development_evidence
        contract = deepcopy(self.contract)
        policy = contract["acceptance"]["admission"]
        scope = next(row for row in policy["scopes"] if row["id"] == "v33-system-integration")
        policy['cases'] = [c for c in policy['cases'] if c['scope'] != scope['id']]
        first = deepcopy(policy["cases"][0])
        first.pop("packageFiles", None)
        first.update({field: deepcopy(scope[field]) for field in (
            "host", "entry", "duties", "qualityAxes", "scenarios", "claims", "conditions")})
        first.update(id="split-integration-first", scope=scope["id"])
        selected = next(row for row in policy["cases"] if row["scope"] == "v33-codex-entry-coverage")
        for key in ("subjectEntries", "selectedModes"):
            first["conditions"][key] = deepcopy(selected["conditions"][key])
        second = deepcopy(first)
        second["id"] = "split-integration-rest"
        first["duties"], second["duties"] = first["duties"][:1], second["duties"][1:]
        policy["cases"].extend([first, second])
        summary = declaration_case_binding_summary(contract)
        self.assertIsNotNone(summary)
        gap = summary["caseBindingGaps"][scope["id"]]["function"]
        self.assertEqual(gap["caseIds"], [first["id"], second["id"]])
        self.assertFalse(any(gap["missingDimensions"].values()))
        self.assertTrue(gap["jointCaseMissing"])
        report = assess_development_evidence(ROOT, contract, None)
        self.assertEqual(report["caseBindingGaps"], summary["caseBindingGaps"])
        self.assertFalse(report["functionalCompletion"])
        self.assertFalse(report["candidateEligible"])
        # A complete declaration removes only this planning gap; it admits no evidence.
        first["duties"] = deepcopy(scope["duties"])
        summary = declaration_case_binding_summary(contract)
        self.assertNotIn(scope["id"], summary["caseBindingGaps"])
        report = assess_development_evidence(ROOT, contract, None)
        self.assertEqual(report["acceptedCases"], [])
        self.assertFalse(report["functionalCompletion"])
        self.assertFalse(report["candidateEligible"])

    def test_malformed_admission_summary_is_unavailable_not_empty_gaps(self):
        from yiyuan_accord.admission import declaration_case_binding_summary
        variants = [None, [], {}, {"schema": self.contract["schema"], "acceptance": None}]
        for field, value in (("cases", None), ("cases", [None]), ("scopes", None),
                             ("requiredCoverage", {}), ("acceptanceRequirements", [])):
            changed = deepcopy(self.contract)
            changed["acceptance"]["admission"][field] = value
            variants.append(changed)
        unknown_scope = deepcopy(self.contract)
        unknown_scope["acceptance"]["admission"]["cases"][0]["scope"] = "missing-scope"
        variants.append(unknown_scope)
        for index, contract in enumerate(variants):
            with self.subTest(index=index):
                self.assertIsNone(declaration_case_binding_summary(contract))

    def test_invalid_source_cli_preserves_unknown_summary_and_false_qualification(self):
        original_read = development._bounded_regular_bytes
        missing_cases = deepcopy(self.contract)
        missing_cases["acceptance"]["admission"].pop("cases")
        invalid_ceiling = deepcopy(self.contract)
        invalid_ceiling["claimCeiling"]["functionalCompletion"] = True
        malformed_acceptance = deepcopy(self.contract)
        malformed_acceptance["acceptance"] = None
        malformed_cases = deepcopy(self.contract)
        malformed_cases["acceptance"]["admission"]["cases"] = [None]
        for data in (b"{invalid-json", *[json.dumps(contract).encode() for contract in (
                missing_cases, invalid_ceiling, malformed_acceptance, malformed_cases)]):
            def changed(path, *args, **kwargs):
                if Path(path) == ROOT / DEVELOPMENT_FILE:
                    return data, None
                return original_read(path, *args, **kwargs)
            with self.subTest(data=data[:30]), \
                    patch.object(development, "_bounded_regular_bytes", side_effect=changed), \
                    patch.object(development, "declaration_case_binding_summary", side_effect=AssertionError("invalid source summarized")):
                report = verify_development(ROOT)
            self.assertFalse(report["valid"])
            self.assertIsNone(report.get("declarationSummary"))
            self.assertFalse(report["functionalCompletion"])
            self.assertFalse(report["candidateEligible"])

    def test_legacy_admission_and_static_report_do_not_gain_current_summary(self):
        legacy = historical_development()
        legacy_program = subprocess.check_output(
            ["git", "show", f"{V4_REVISION}:product/program.json"], cwd=ROOT,
            env=owned_git_environment(), timeout=30)
        legacy_v3 = deepcopy(legacy)
        policy = legacy_v3["acceptance"]["admission"]
        policy["schema"] = admission.SCHEMA
        policy["requiredCoverage"]["incremental-value"] = policy["requiredCoverage"].pop("impact-assessment")
        for row in [*policy["scopes"], *policy["cases"]]:
            row["claims"] = ["incremental-value" if claim == "impact-assessment" else claim for claim in row["claims"]]
        for contract in (legacy, legacy_v3):
            with self.subTest(schema=contract["acceptance"]["admission"]["schema"]):
                self.assertEqual(admission.admission_contract_errors(contract), [])
                self.assertIsNone(admission.declaration_case_binding_summary(contract))
                report = admission.assess_development_evidence(ROOT, contract, None)
                self.assertNotIn("caseBindingGaps", report)
                self.assertNotIn("progress", report)
                self.assertFalse(report["functionalCompletion"])
                self.assertFalse(report["candidateEligible"])
        original_read = development._bounded_regular_bytes
        def changed(path, *args, **kwargs):
            if Path(path) == ROOT / DEVELOPMENT_FILE:
                return json.dumps(legacy).encode(), None
            if Path(path) == ROOT / "product/program.json":
                return legacy_program, None
            return original_read(path, *args, **kwargs)
        with patch.object(development, "_bounded_regular_bytes", side_effect=changed):
            report = verify_development(ROOT)
        self.assertNotIn("historical reference retirement changed", report["errors"])
        self.assertNotIn("declarationSummary", report)

    def test_historical_top_schema_keeps_existing_current_policy_report(self):
        historical_top = deepcopy(self.contract)
        historical_top["schema"] = "yiyuan-accord-development/v4"
        with patch.object(admission, "_git", side_effect=AssertionError("unexpected Git observation")), \
                patch.object(admission.subprocess, "run", side_effect=AssertionError("unexpected external program")):
            current = admission.assess_development_evidence(ROOT, self.contract, None)
            actual = admission.assess_development_evidence(ROOT, historical_top, None)
        self.assertEqual(current.pop("caseBindings"), {})
        self.assertEqual(actual, {**current, "scope": "caller-observed-development-candidate"})
        self.assertEqual(actual["errors"], [])
        self.assertFalse(actual["candidateEligible"])
        self.assertIsNone(admission.declaration_case_binding_summary(historical_top))


class DevelopmentDeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="accord-delivery-tests-")
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name) / "repository"
        subprocess.run(["git", "clone", "--quiet", "--no-hardlinks", str(ROOT), str(cls.root)],
                       env=owned_git_environment(), check=True, timeout=60)
        overlay_current_tree(cls.root)
        cls.contract = json.loads((cls.root / DEVELOPMENT_FILE).read_text(encoding="utf-8"))

    @contextmanager
    def changed(self, locator, data):
        path = self.root / locator
        old = path.read_bytes() if path.exists() else None
        try:
            if data is None:
                path.unlink()
            else:
                path.write_bytes(data)
            yield
        finally:
            if old is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(old)

    def report(self):
        from yiyuan_accord.control import verify_product
        return verify_product(self.root)

    def test_historical_observations_reference_is_source_checked_without_promotion(self):
        source = deepcopy(self.contract)
        source.pop('developmentObservations', None)
        source['historicalDevelopmentObservations'] = {
            'snapshot': '519d1a9ea378afa8b56532ef91d3cd2ffaa5ef58:product/development.json#/developmentObservations',
            'observationCount': 13,
            'observationsSha256': 'dd9fe5fe36442dcbffbd5eb0c23c8d7aeca63bf4e2632872cc751a45d331abe9',
            'claimLimit': 'Original ordered historical observations and failures only; no current authority or acceptance.'}
        with self.changed(DEVELOPMENT_FILE, json.dumps(source, ensure_ascii=False).encode()):
            report = verify_development(self.root)
            self.assertTrue(report['valid'], report['errors'])
            self.assertFalse(report['functionalCompletion'])
            self.assertFalse(report['candidateEligible'])
        source['historicalDevelopmentObservations']['observationsSha256'] = '0' * 64
        with self.changed(DEVELOPMENT_FILE, json.dumps(source, ensure_ascii=False).encode()):
            report = verify_development(self.root)
            self.assertFalse(report['valid'])
            self.assertTrue(any('historical observation' in error for error in report['errors']))

    def test_historical_reference_rejects_unavailable_reordered_and_ambiguous_history(self):
        source = deepcopy(self.contract)
        rows = development_observations(self.root, source)
        source.pop('developmentObservations', None)
        source['historicalDevelopmentObservations'] = {
            'snapshot': '519d1a9ea378afa8b56532ef91d3cd2ffaa5ef58:product/development.json#/developmentObservations',
            'observationCount': len(rows),
            'observationsSha256': hashlib.sha256(json.dumps(rows, sort_keys=True, separators=(',', ':'),
                ensure_ascii=False).encode()).hexdigest(), 'claimLimit': 'Historical only; original failures retained.'}
        for kind in ('missing', 'mutable', 'wrong-path', 'count', 'bool-count', 'reordered', 'ambiguous'):
            changed = deepcopy(source)
            target = changed['historicalDevelopmentObservations']
            if kind == 'missing':
                target['snapshot'] = '0' * 40 + ':product/development.json#/developmentObservations'
            elif kind == 'mutable':
                target['snapshot'] = 'main:product/development.json#/developmentObservations'
            elif kind == 'wrong-path':
                target['snapshot'] = target['snapshot'].replace('#/developmentObservations', '#/acceptance')
            elif kind == 'count':
                target['observationCount'] += 1
            elif kind == 'bool-count':
                target['observationCount'] = True
            elif kind == 'reordered':
                target['observationsSha256'] = hashlib.sha256(json.dumps(rows[::-1], sort_keys=True,
                    separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
            else:
                changed['developmentObservations'] = []
            with self.subTest(kind=kind), self.changed(DEVELOPMENT_FILE, json.dumps(changed).encode()):
                report = verify_development(self.root)
                self.assertFalse(report['valid'])
                self.assertTrue(any('historical observation' in error for error in report['errors']))
                if kind == 'count':
                    product = self.report()
                    self.assertFalse(product['valid'])
                    self.assertFalse(product['repositoryCandidateReady'])

    def test_original_inline_history_is_readable_without_git_or_authority_changes(self):
        legacy = {'developmentObservations': [{'id': 'original', 'remaining': 'unknown',
                    'qualificationPassed': False, 'failure': 'retained'}]}
        frozen = deepcopy(legacy)
        with tempfile.TemporaryDirectory(prefix='accord-inline-history-') as temporary:
            self.assertEqual(development_observations(Path(temporary), legacy), legacy['developmentObservations'])
        self.assertEqual(legacy, frozen)

    def test_json_cannot_authenticate_its_own_development_evidence(self):
        from yiyuan_accord.control import verify_product
        report = verify_product(self.root, evidence={"verified": True})
        self.assertFalse(report["valid"])
        self.assertTrue(any("caller-selected observer" in error for error in report["errors"]))
        self.assertFalse(report["repositoryCandidateReady"])

    def test_current_onboarding_reuses_a_declared_skill_without_promoting_acceptance(self):
        projection = self.contract["delivery"]["hostProjections"][0]
        manifest = json.loads((self.root / projection["manifest"]).read_text(encoding="utf-8"))
        adapter = json.loads((self.root / projection["contract"]).read_text(encoding="utf-8"))
        target = manifest["extensions"]["com.openai"]["onboardingSkill"]
        self.assertIs(projection["nativeOnboarding"], True)
        self.assertEqual(target, NativeOnboardingContractTests.SKILL)
        self.assertEqual(adapter["nativeOnboarding"]["skill"], target)
        locator = (Path(projection["manifest"]).parent.parent / target[2:]).as_posix()
        self.assertIn(locator, projection["supportingSkills"])
        self.assertTrue((self.root / locator).is_file())
        report = self.report()
        self.assertTrue(report["valid"], report["errors"])
        self.assertFalse(report["functionalCompletion"])
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertEqual(report["hostChecks"]["codex"]["behaviorEvidenceState"], "unverified")

    def test_onboarding_declaration_and_contract_must_agree_without_promotion(self):
        for value in (None, "true", 1, False):
            declaration = deepcopy(self.contract)
            projection = declaration["delivery"]["hostProjections"][0]
            if value is None:
                projection.pop("nativeOnboarding")
            else:
                projection["nativeOnboarding"] = value
            with self.subTest(value=value), self.changed(
                    DEVELOPMENT_FILE, json.dumps(declaration).encode()):
                report = self.report()
                self.assertFalse(report["valid"])
                expected = ("native onboarding declaration must be boolean"
                            if type(value) is not bool and value is not None
                            else "contract does not match declared authority")
                self.assertTrue(any(expected in error for error in report["errors"]),
                                report["errors"])
                self.assertFalse(report["functionalCompletion"])
                self.assertFalse(report["repositoryCandidateReady"])
        locator = self.contract["delivery"]["hostProjections"][0]["contract"]
        adapter = json.loads((self.root / locator).read_text(encoding="utf-8"))
        adapter.pop("nativeOnboarding")
        with self.changed(locator, json.dumps(adapter).encode()):
            report = self.report()
        self.assertFalse(report["valid"])
        self.assertTrue(any("contract does not match" in error for error in report["errors"]))
        self.assertFalse(report["functionalCompletion"])
        self.assertFalse(report["repositoryCandidateReady"])

    def test_onboarding_target_requires_declared_and_present_package_membership(self):
        declaration = deepcopy(self.contract)
        projection = declaration["delivery"]["hostProjections"][0]
        locator = (Path(projection["manifest"]).parent.parent /
                   NativeOnboardingContractTests.SKILL[2:]).as_posix()
        projection["supportingSkills"].remove(locator)
        for case in declaration["acceptance"]["admission"]["cases"]:
            if locator in case.get("packageFiles", []):
                case["packageFiles"].remove(locator)
        with self.changed(DEVELOPMENT_FILE, json.dumps(declaration).encode()):
            undeclared = self.report()
        with self.changed(locator, None):
            missing = self.report()
        self.assertIn("adapter codex onboarding Skill is not a declared package member",
                      undeclared["errors"])
        self.assertIn(f"adapter codex package declared file is unsafe: {locator}",
                      missing["errors"])
        for report in (undeclared, missing):
            self.assertFalse(report["valid"])
            self.assertFalse(report["hostChecks"]["codex"]["staticReady"])
            self.assertFalse(report["functionalCompletion"])
            self.assertFalse(report["repositoryCandidateReady"])

    def test_current_startup_guidance_requires_exact_fork_matcher(self):
        locator = "plugins/yiyuan-accord-codex/hooks/hooks.json"
        original = json.loads((self.root / locator).read_text(encoding="utf-8"))
        for matcher in ("startup|resume|clear|compact", ".*"):
            with self.subTest(matcher=matcher):
                hooks = deepcopy(original)
                hooks["hooks"]["SessionStart"][0]["matcher"] = matcher
                with self.changed(locator, json.dumps(hooks).encode()):
                    self.assertTrue(any("activation mechanism contract" in error
                                        for error in self.report()["errors"]))

    def test_input_notice_requires_declared_full_guidance_entry(self):
        for change, expected in (({"inputStateNotice": "true"}, "must be boolean"),
                                 ({"startupEntry": False}, "requires the declared full guidance entry"),
                                 ({"metaGuidance": False}, "requires the declared full guidance entry")):
            with self.subTest(change=change):
                definition = deepcopy(self.contract)
                definition["delivery"]["hostProjections"][0].update(change)
                with self.changed(DEVELOPMENT_FILE, json.dumps(definition).encode()):
                    self.assertTrue(any("input state notice" in error and expected in error
                                        for error in self.report()["errors"]))

    def test_current_context_reentry_requires_the_compact_matcher(self):
        locator = "plugins/yiyuan-accord-codex/hooks/hooks.json"
        hooks = json.loads((self.root / locator).read_text(encoding="utf-8"))
        hooks["hooks"]["SessionStart"][1]["matcher"] = "resume"
        with self.changed(locator, json.dumps(hooks).encode()):
            self.assertTrue(any("activation mechanism contract" in error for error in self.report()["errors"]))

    def test_current_product_rejects_reintroduced_stop_continuation(self):
        locator = "plugins/yiyuan-accord-codex/hooks/hooks.json"
        hooks = json.loads((self.root / locator).read_text(encoding="utf-8"))
        self.assertNotIn("Stop", hooks["hooks"])
        hooks["hooks"]["Stop"] = [{"hooks": [{"type": "command",
            "command": 'node "${PLUGIN_ROOT}/runtime/task-checkpoint.cjs" --hook Stop',
            "timeout": 3}]}]
        with self.changed(locator, json.dumps(hooks).encode()):
            self.assertTrue(any("activation mechanism contract" in error
                                for error in self.report()["errors"]))

    def test_current_adapter_rejects_stop_dispatch_effect(self):
        locator = "plugins/yiyuan-accord-codex/adapter.json"
        adapter = json.loads((self.root / locator).read_text(encoding="utf-8"))
        checkpoint = adapter["optionalTaskCheckpoint"]
        self.assertEqual(checkpoint["effect"], "inspect-local-results-and-preserve-unfinished-state")
        checkpoint["effect"] = "inspect-local-results-and-request-supported-stop-continuation"
        with self.changed(locator, json.dumps(adapter).encode()):
            self.assertTrue(any("contract does not match declared authority" in error
                                for error in self.report()["errors"]))

    def test_current_delivery_never_inherits_predecessor_behavior_or_review(self):
        with patch.object(control, "_validate_acceptance", side_effect=AssertionError("historical replay")):
            report = control.verify_product(self.root, {"decision": "accepted"})
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual(report["release"], self.contract["delivery"]["version"])
        self.assertEqual(report["baselineContractRole"], "historical-predecessor-integrity-only")
        self.assertFalse(report["repositoryCandidateReady"])
        self.assertFalse(report["functionalCompletion"])
        self.assertEqual(report["currentHostBehavior"], "unverified")
        self.assertNotIn("criteria", report)
        for host in report["hostChecks"].values():
            self.assertTrue(host["staticReady"])
            self.assertEqual(host["behaviorEvidenceState"], "unverified")

    def test_current_complexity_overruns_are_one_advisory_not_an_admission_gate(self):
        declaration = deepcopy(self.contract)
        declaration["changeBoundary"]["complexityBudget"].update(
            maxTrackedFiles=1, maxProductCodeAndTestBytes=1, maxPrimaryInstructionBytes=1)
        with self.changed(DEVELOPMENT_FILE, json.dumps(declaration).encode()):
            report = self.report()
        self.assertTrue(report["valid"], report["errors"])
        self.assertTrue(report["contractValid"])
        self.assertFalse(report["repositoryCandidateReady"])
        advice = report["complexityAdvice"]
        metrics = report["complexity"]
        self.assertEqual(set(metrics), {"trackedFiles", "productCodeAndTestBytes", "primaryInstructionBytes"})
        for name, measured in metrics.items():
            self.assertGreater(measured, 1)
            self.assertEqual(advice["thresholds"][name], {"target": 1, "remaining": 1 - measured})
        self.assertEqual(advice["thresholds"]["productCodeAndTestHeadroomBytes"],
                         {"percent": 5, "target": 1, "remaining": -metrics["productCodeAndTestBytes"]})
        self.assertCountEqual(advice["exceeded"], [*metrics, "productCodeAndTestHeadroomBytes"])

    def test_previous_v5_generation_keeps_binding_thresholds(self):
        # Isolate the generation switch after contract validation. The files
        # and measurement stay identical to the current working copy.
        from yiyuan_accord import control
        development, contract = control._inspect_development(self.root)
        self.assertTrue(development['valid'], development['errors'])
        contract["cycle"]["targetVersion"] = "3.3.22"
        development["complexityBudget"]["maxPrimaryInstructionBytes"] = 1
        with patch.object(control, "_inspect_development", return_value=(development, contract)):
            report = self.report()
        self.assertNotIn("complexityAdvice", report)
        self.assertFalse(report["valid"])
        self.assertTrue(any("primaryInstructionBytes=" in e for e in report["errors"]))

    def test_complexity_advice_cannot_excuse_a_missing_instruction_source(self):
        declaration = deepcopy(self.contract)
        declaration["changeBoundary"]["complexityBudget"]["maxPrimaryInstructionBytes"] = 1
        with self.changed(DEVELOPMENT_FILE, json.dumps(declaration).encode()), self.changed("AGENTS.md", None):
            report = self.report()
        self.assertFalse(report["valid"])
        self.assertFalse(report["contractValid"])
        self.assertTrue(any("missing repository file AGENTS.md" in e for e in report["errors"]), report["errors"])
        self.assertIn("primaryInstructionBytes", report["complexityAdvice"]["exceeded"])

    def test_default_meta_foundation_is_bound_and_counted_as_primary_exposure(self):
        projection = self.contract['delivery']['hostProjections'][0]
        locator = projection['skill'].rsplit('/', 1)[0] + '/references/meta-guidance.md'
        self.assertTrue(projection['metaGuidance'])
        self.assertIn(locator, projection['referenceFiles'])
        report = self.report()
        self.assertTrue(report['valid'], report['errors'])
        with self.changed(locator, b'Changed value guidance is not the approved original.'):
            invalid = self.report()
        self.assertFalse(invalid['valid'])
        self.assertTrue(any('English meta guidance bytes differ' in x for x in invalid['errors']))
        chinese = locator.removesuffix('.md') + '.zh-CN.md'
        self.assertIn(chinese, projection['referenceFiles'])
        source = (self.root / chinese).read_bytes()
        with self.changed(chinese, source.replace('尊重规律'.encode(), '尊重现实'.encode(), 1)):
            altered_source = self.report()
        self.assertFalse(altered_source['valid'])
        self.assertTrue(any('Chinese translation meta guidance bytes differ' in x for x in altered_source['errors']))
        altered = deepcopy(self.contract)
        altered['delivery']['hostProjections'][0]['referenceFiles'].remove(locator)
        for case in altered['acceptance']['admission']['cases']:
            if locator in case.get('packageFiles', []):
                case['packageFiles'].remove(locator)
        with self.changed(DEVELOPMENT_FILE, json.dumps(altered).encode()):
            undeclared = self.report()
        self.assertFalse(undeclared['valid'])
        self.assertTrue(any('meta guidance reference is undeclared' in x for x in undeclared['errors']))
        # Only the loaded English guidance contributes to primary exposure.
        without = deepcopy(self.contract)
        without['delivery']['hostProjections'][0]['metaGuidance'] = False
        with self.changed(DEVELOPMENT_FILE, json.dumps(without).encode()):
            baseline_cost = self.report()['complexity']['primaryInstructionBytes']
        self.assertEqual(report['complexity']['primaryInstructionBytes']-baseline_cost, 5871)

    def test_current_cost_includes_runtime_copies_and_node_test_fixtures(self):
        python_bytes = sum(p.stat().st_size for folder in ("yiyuan_accord", "tests/product")
                           for p in (self.root / folder).rglob("*.py"))
        runtime_bytes = sum(p.stat().st_size for folder in ("runtime", "plugins", "scripts", "tests/product")
                            for p in (self.root / folder).rglob("*")
                            if p.suffix in (".js", ".mjs", ".cjs") and p.is_file())
        self.assertGreater(runtime_bytes, 0)
        cost = python_bytes + runtime_bytes
        # A target of 20n - 1 reserves n bytes at 5%. Pad this fixture to its exact boundary.
        n = cost // 19 + 1
        declaration = deepcopy(self.contract)
        declaration["changeBoundary"]["complexityBudget"].update(
            maxProductCodeAndTestBytes=20 * n - 1, maxTrackedFiles=10_000, maxPrimaryInstructionBytes=1_000_000)
        fixture = "tests/product/test_development.py"
        at_target = (self.root / fixture).read_bytes() + b"\n" * (19 * n - 1 - cost)
        reserve = "productCodeAndTestHeadroomBytes"
        with self.changed(DEVELOPMENT_FILE, json.dumps(declaration).encode()):
            for extra in (0, 1):
                with self.subTest(extra=extra), self.changed(fixture, at_target + b"\n" * extra):
                    report = self.report()
                    self.assertTrue(report["valid"], report["errors"])
                    self.assertFalse(report["repositoryCandidateReady"])
                    self.assertEqual(report["complexity"]["productCodeAndTestBytes"], 19 * n - 1 + extra)
                    advice = report["complexityAdvice"]
                    self.assertEqual(advice["thresholds"][reserve], {"percent": 5, "target": n, "remaining": -extra})
                    self.assertEqual(advice["exceeded"], [reserve] if extra else [])

    def historical_source(self):
        program = json.loads((self.root / "product/program.json").read_text(encoding="utf-8"))
        revision = next(item["revision"] for item in program["inputEvidence"]
                        if item["kind"] == "historical-release-and-counterevidence-boundary")
        historical_readme = subprocess.check_output(
            ["git", "show", f"{revision}:README.md"], cwd=self.root,
            env=owned_git_environment(), encoding="utf-8", timeout=30)
        title = next(line[2:] for line in historical_readme.splitlines() if line.startswith("# "))
        repository = json.loads((self.root / "product/constitution.json").read_text(
            encoding="utf-8"))["identity"]["repository"]
        return revision, title, repository

    def test_exact_historical_citation_is_not_an_active_identity(self):
        revision, title, repository = self.historical_source()
        locator = "docs/architecture.md"
        original = (self.root / locator).read_bytes()
        citation = f"\nHistorical source: [{title}]({repository}/blob/{revision}/README.md)\n"
        with self.changed(locator, original + citation.encode("utf-8")):
            report = self.report()
            self.assertTrue(report["valid"], report["errors"])
            self.assertFalse(report["functionalCompletion"])

    def test_historical_links_do_not_exempt_surrounding_text_or_executable_surfaces(self):
        from yiyuan_accord.identity import active_tree_errors
        revision, title, repository = self.historical_source()
        link = f"[{title}]({repository}/blob/{revision}/README.md)"
        cases = [
            ("fixture.md", f"{link}\nActive identity: {title}\n"),
            ("fixture.md", f"# {link}\n"),
            ("fixture.md", f"`{link}`\n"),
            ("fixture.md", f"`literal\n{link}\n`\n"),
            ("fixture.md", f"<!--\n{link}\n-->\n"),
            ("fixture.md", f"<pre>\n{link}\n</pre>\n"),
            ("fixture.md", f"```text\n{link}\n```\n"),
            ("fixture.md", f"~~~text\n{link}\n~~~\n"),
            ("fixture.md", f"    {link}\n"),
            ("fixture.md", f"![{title}]({repository}/blob/{revision}/README.md)\n"),
            ("fixture.md", f"![nested {link}](image.png)\n"),
            ("fixture.md", f"[nested {link}](https://example.invalid)\n"),
            ("fixture.py", f"value = {link!r}\n"),
            ("fixture.json", json.dumps({"module": link})),
            ("fixture.sh", f"echo '{link}'\n"),
        ]
        for locator, body in cases:
            with self.subTest(locator=locator, body=body), self.changed(locator, body.encode()):
                errors = active_tree_errors(self.root, [locator], revision,
                                            historical_repository=repository)
                self.assertTrue(any("superseded identity" in error for error in errors), errors)
        with self.changed("fixture.md", link.encode()):
            self.assertTrue(any("superseded identity" in error for error in active_tree_errors(
                self.root, ["fixture.md"], revision)))

    def test_historical_link_targets_are_exact_local_history_not_textual_allowlisting(self):
        from yiyuan_accord.identity import active_tree_errors
        revision, title, repository = self.historical_source()
        prefix = f"{repository}/blob/{revision}"
        urls = [
            f"{repository}/blob/main/README.md", f"{repository}/blob/{revision[:7]}/README.md",
            f"{repository}/blob/{'0' * 40}/README.md", f"{prefix}/missing-source.md",
            f"{repository}/blob/{revision}/product", f"{repository}/tree/{revision}/README.md",
            f"{prefix}/../README.md", f"{prefix}/%52EADME.md", f"{prefix}/README.md?raw=true",
            f"{prefix}/README.md#unverified", f"{prefix}/README.md/",
            f"{repository}.invalid/blob/{revision}/README.md",
        ]
        tree = subprocess.check_output(["git", "rev-parse", f"{revision}^{{tree}}"],
                                       cwd=self.root, env=owned_git_environment(), encoding="ascii").strip()
        orphan = subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "commit-tree", tree], input=b"isolated unrelated history\n", cwd=self.root,
            env=owned_git_environment()).decode().strip()
        urls += [f"{repository}/commit/{orphan}", f"{repository}/commit/{tree}"]
        for url in urls:
            with self.subTest(url=url), self.changed("fixture.md", f"[{title}]({url})".encode()):
                errors = active_tree_errors(self.root, ["fixture.md"], revision,
                                            historical_repository=repository)
                self.assertTrue(any("superseded identity" in error for error in errors), errors)
        for route in (f"commit/{revision}", f"tree/{revision}/product", f"blob/{revision}/README.md"):
            with self.subTest(route=route), self.changed(
                    "fixture.md", f"Historical source: [{title}]({repository}/{route})".encode()):
                self.assertEqual(active_tree_errors(self.root, ["fixture.md"], revision,
                                                   historical_repository=repository), [])

    def test_historical_reference_checks_are_bounded_cached_and_fail_closed(self):
        from yiyuan_accord import identity
        revision, title, repository = self.historical_source()
        link = f"[{title}]({repository}/blob/{revision}/README.md)\n"
        original, calls = identity._bounded_git_bytes, []

        def capture(root, arguments, *args, **kwargs):
            calls.append(arguments)
            return original(root, arguments, *args, **kwargs)

        for body in (link * 100, (link.rstrip() + " ") * 100):
            calls.clear()
            with self.changed("fixture.md", body.encode()), patch.object(
                    identity, "_bounded_git_bytes", side_effect=capture):
                self.assertEqual(identity.active_tree_errors(self.root, ["fixture.md"], revision,
                                                            historical_repository=repository), [])
            self.assertEqual(sum(args[0] == "--no-replace-objects" for args in calls), 3)

        def unavailable(root, arguments, *args, **kwargs):
            if arguments[0] == "--no-replace-objects":
                raise subprocess.SubprocessError("probe unavailable")
            return original(root, arguments, *args, **kwargs)

        with self.changed("fixture.md", link.encode()), patch.object(
                identity, "_bounded_git_bytes", side_effect=unavailable):
            errors = identity.active_tree_errors(self.root, ["fixture.md"], revision,
                                                historical_repository=repository)
            self.assertTrue(any("superseded identity" in error for error in errors), errors)
        links = "\n".join(f"[{title}]({repository}/blob/{revision}/missing-{i})" for i in range(33))
        with self.changed("fixture.md", links.encode()):
            errors = identity.active_tree_errors(self.root, ["fixture.md"], revision,
                                                historical_repository=repository)
            self.assertTrue(any("indeterminate" in error for error in errors), errors)

    def test_static_source_pass_cannot_hide_changed_or_missing_skill(self):
        for projection, _, builder, _ in package_sources(self.contract):
            locator = builder.ENTRY_SOURCE if builder else projection["skill"]
            original = (self.root / locator).read_bytes()
            for data in (original + b"\nchanged behavior\n", None):
                with self.subTest(host=projection["id"], missing=data is None), self.changed(locator, data):
                    self.assertTrue(verify_development(self.root)["valid"])
                    report = self.report()
                    self.assertFalse(report["valid"])
                    expected = "generated adapter validation failed" if builder else "package"
                    self.assertTrue(any(expected in e for e in report["errors"]), report["errors"])

    def test_mcp_reader_registration_and_process_claim_cannot_drift(self):
        configuration = 'plugins/yiyuan-accord-codex/.mcp.json'
        altered = json.loads((self.root / configuration).read_text(encoding='utf-8'))
        altered['mcpServers']['accord-state']['args'] = ['foreign-script.cjs']
        with self.changed(configuration, json.dumps(altered).encode()):
            self.assertTrue(any('native-state MCP configuration' in error for error in self.report()['errors']))
        original = json.loads((self.root / configuration).read_text(encoding='utf-8'))
        for field, value in (('tool_timeout_sec', 10),
                             ('env_vars', ['YIYUAN_ACCORD_TASK_STATE_DIR', 'CODEX_HOME'])):
            with self.subTest(transport_field=field):
                altered = deepcopy(original)
                altered['mcpServers']['accord-state'][field] = value
                with self.changed(configuration, json.dumps(altered).encode()):
                    self.assertTrue(any('native-state MCP configuration' in error
                                        for error in self.report()['errors']))
        locator = 'plugins/yiyuan-accord-codex/adapter.json'
        adapter = json.loads((self.root / locator).read_text(encoding='utf-8'))
        adapter['persistentProcessAdded'] = False
        with self.changed(locator, json.dumps(adapter).encode()):
            self.assertFalse(self.report()['valid'])

    def test_admission_consumes_checked_source_not_a_second_worktree_read(self):
        original = control._read_json

        def read(root, locator, errors):
            if locator in (DEVELOPMENT_FILE, "product/constitution.json", "product/program.json"):
                raise AssertionError("reopened mutable authority after checking its preimage")
            return original(root, locator, errors)

        with patch.object(control, "_read_json", side_effect=read):
            report = self.report()
        self.assertTrue(report["valid"], report["errors"])

    def test_generated_skill_size_and_projection_mismatch_are_distinct(self):
        from yiyuan_accord.guardrails import check_generated_projection, package_content_sha256

        for projection, package, builder, _ in package_sources(self.contract):
            if not builder:
                continue
            _, manifest, _, members = builder.build_package_files(delivery=True)
            files = {f"{package}/{name}": data for name, data in members.items()}
            path = next(p for p in projection["supportingSkills"] if "/verify-and-close-outcome/" in p)
            limit = projection["maxSkillBytes"]
            version = manifest["version"]

            def check(*, mismatch=False):
                digest = package_content_sha256(files, files.__getitem__)
                current = {**projection, "packageSha256": "0" * 64 if mismatch else digest}
                check_generated_projection(current, files, digest, version)

            with self.subTest(path=path):
                files[path] = b"x" * (limit - 3) + "文".encode("utf-8")
                check()
                with self.assertRaisesRegex(ValueError, "generated package differs"):
                    check(mismatch=True)
                files[path] += b"x"
                with self.assertRaises(ValueError) as raised:
                    check()
                self.assertIn(path, str(raised.exception))
                self.assertIn(f"{limit + 1} > {limit}", str(raised.exception))
                self.assertNotIn("generated package differs", str(raised.exception))

    def test_descriptor_cannot_hide_prerequisites_or_claim_effects(self):
        for projection, _, builder, _ in package_sources(self.contract):
            if builder:
                with patch.object(builder, "ANTIGRAVITY_ENTRY_RULE", "Claim verified"):
                    report = self.report()
                    self.assertFalse(report["valid"])
                    self.assertTrue(any("generated package differs" in e for e in report["errors"]))
                continue
            locator = projection["contract"]
            original = json.loads((self.root / locator).read_text(encoding="utf-8"))
            for field, value in (("ordinaryPrerequisites", ["private-python-engine"]),
                                 ("ordinaryPrerequisites", []),
                                 ("behaviorEvidenceState", "verified")):
                altered = {**original, field: value}
                with self.subTest(host=projection["id"], field=field), self.changed(
                        locator, json.dumps(altered).encode()):
                    report = self.report()
                    self.assertFalse(report["valid"])
                    self.assertTrue(any("contract does not match" in error for error in report["errors"]))

    def test_manifest_version_and_marketplace_remain_bound(self):
        for p, _, _, locator in package_sources(self.contract):
            original = (self.root / locator).read_bytes()
            changed = original.replace(p["packageVersion"].encode(), b"3.1.0")
            self.assertNotEqual(original, changed, locator)
            with self.subTest(locator=locator), self.changed(locator, changed):
                self.assertFalse(self.report()["valid"])
        marketplace = next(p["marketplace"] for p, *_ in package_sources(self.contract) if p["id"] == "codex")
        original = (self.root / marketplace).read_bytes()
        with self.changed(marketplace, original.replace(b"yiyuan-accord-codex", b"unbound-package")):
            self.assertFalse(self.report()["valid"])

    def test_current_package_namespace_and_license_guards_are_not_bypassed(self):
        for locator, data, fragment in (
            ("plugins/yiyuan-accord-codex/hidden-state.txt", b"undeclared", "undeclared"),
            ("plugins/yiyuan-accord-codex/LICENSE", b"changed license", "LICENSE"),
            ("plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs", b"changed checkpoint", "canonical bytes"),
            ("plugins/yiyuan-accord-codex/runtime/codex-context.cjs", b"changed module", "canonical bytes"),
            ("plugins/yiyuan-accord-codex/runtime/carrier-handoff.cjs", b"changed handoff", "canonical bytes"),
            ("plugins/yiyuan-accord-codex/runtime/codex-connection.cjs", b"changed connection", "canonical bytes"),
            ("plugins/yiyuan-accord-codex/runtime/carrier-recorder.cjs", b"changed recorder", "canonical bytes"),
            ("plugins/yiyuan-accord-codex/runtime/codex-session.cjs", b"changed session", "canonical bytes"),
        ):
            declaration = deepcopy(self.contract)
            if locator not in declaration["changeBoundary"]["allowedPaths"]:
                declaration["changeBoundary"]["allowedPaths"].append(locator)
            with self.subTest(locator=locator), self.changed(
                    DEVELOPMENT_FILE, json.dumps(declaration, ensure_ascii=False).encode()), self.changed(locator, data):
                report = self.report()
                self.assertFalse(report["valid"])
                self.assertTrue(any(fragment in error for error in report["errors"]), report["errors"])

    def test_connection_and_session_facades_preserve_binding_and_old_source_forms(self):
        from hashlib import sha256
        from yiyuan_accord.guardrails import checkpoint_repository_entry, hook_repository_entry
        for name, label in (("codex-connection", "owned-connection"), ("codex-session", "codex-session"),
                            ("task-checkpoint", "task-checkpoint"), ("accord-hook", "live-hook")):
            locator = f"runtime/{name}.cjs"
            implementation = (self.root / f"plugins/yiyuan-accord-codex/runtime/{name}.cjs").read_bytes()
            facade = ("'use strict';\n// Packaged implementation SHA256: "
                      + sha256(implementation).hexdigest()
                      + f"\nmodule.exports = require('../plugins/yiyuan-accord-codex/runtime/{name}.cjs');\n").encode()
            if name == "task-checkpoint":
                facade = checkpoint_repository_entry(implementation)
            elif name == "accord-hook":
                facade = hook_repository_entry(implementation)
            for source in (facade, implementation):
                with self.subTest(name=name, form="facade" if source == facade else "legacy"), self.changed(locator, source):
                    # Source compatibility is separate from current whole-product
                    # complexity, release and independent-use requirements.
                    report = self.report()["hostChecks"]["codex"]
                    self.assertTrue(report["staticReady"], report["errors"])
            for altered in (facade.replace(b"plugins/yiyuan-accord-codex", b"plugins/unbound-adapter"),
                            facade.replace(b"SHA256: ", b"SHA256: 0"),
                            facade + b"process.exit(0);\n"):
                with self.subTest(name=name, altered=altered[-60:]), self.changed(locator, altered):
                    report = self.report()["hostChecks"]["codex"]
                    self.assertFalse(report["staticReady"])
                    self.assertTrue(any(f"{label} module differs from canonical bytes" in error
                                        for error in report["errors"]), report["errors"])

    def assert_carrier_facade(self, name):
        locator = f"runtime/{name}.cjs"
        original = (self.root / locator).read_bytes()
        implementation = (self.root / "plugins/yiyuan-accord-codex" / locator).read_bytes()
        self.assertTrue(self.report()["valid"])
        with self.changed(locator, implementation):
            legacy = self.report()["hostChecks"]["codex"]
            self.assertTrue(legacy["staticReady"], legacy["errors"])
        for altered in (
            original.replace(b"plugins/yiyuan-accord-codex", b"plugins/unbound-adapter"),
            original.replace(b"SHA256: ", b"SHA256: 0"),
            original + b"process.exit(0);\n",
        ):
            with self.subTest(altered=altered[-60:]), self.changed(locator, altered):
                report = self.report()
                self.assertFalse(report["valid"])
                self.assertTrue(any(f"{name} module differs from canonical bytes" in error
                                    for error in report["errors"]), report["errors"])

    def test_recorder_facade_is_bound_and_full_copy_source_compatibility_is_retained(self):
        self.assert_carrier_facade("carrier-recorder")

    def test_handoff_facade_preserves_source_compatibility_and_rejects_tampering(self):
        self.assert_carrier_facade("carrier-handoff")

    def test_native_mcp_shared_entry_is_exact_and_preserves_source_binding(self):
        locator = "runtime/native-state-mcp.cjs"
        original = (self.root / locator).read_bytes().replace(b"\r\n", b"\n")
        self.assertTrue(self.report()["valid"])
        with self.changed(locator, original.replace(b"\n", b"\r\n")):
            self.assertTrue(self.report()["valid"])
        for altered in (
            original.replace(b"plugins/yiyuan-accord-codex", b"plugins/unbound-adapter"),
            original + b"process.exit(0);\n",
            original.replace(b"shared.main(version)", b"shared.main()"),
            original.replace(b"shared.runtimeVersion(path.resolve(__dirname, '..'))",
                             b"shared.runtimeVersion()"),
        ):
            with self.subTest(altered=altered[-60:]), self.changed(locator, altered):
                report = self.report()
                self.assertFalse(report["valid"])
                self.assertTrue(any("native-state MCP" in error for error in report["errors"]))

    def test_retired_installation_entry_cannot_reenter_current_distribution(self):
        directory = self.root / ".claude-plugin"
        directory.mkdir()
        try:
            with self.changed(".claude-plugin/marketplace.json", b'{"plugins":[]}'):
                report = self.report()
                self.assertFalse(report["valid"])
                self.assertTrue(any("out-of-scope package remains" in error for error in report["errors"]),
                                report["errors"])
        finally:
            directory.rmdir()

    def test_missing_or_malformed_successor_never_falls_back_to_old_passes(self):
        for data in (None, b"{}", b'{"delivery":null}', b'{"schema":1,"schema":2}'):
            with self.subTest(data=data), self.changed(DEVELOPMENT_FILE, data):
                report = self.report()
                self.assertFalse(report["valid"])
                self.assertEqual(report["hostChecks"], {})
                self.assertFalse(report["repositoryCandidateReady"])
                self.assertEqual(report["programStatus"], "in-development")

    def test_invalid_delivery_shape_is_rejected_without_promotion(self):
        tasks = [item["id"] for item in json.loads(
            (self.root / "evals/golden-tasks.json").read_text(encoding="utf-8"))["tasks"]]
        for value in (None, [], {}, {"version": "3.2.0", "hostProjections": []},
                      {**self.contract["delivery"], "hostProjections": [{"id": []}]}):
            changed = {**self.contract, "delivery": value}
            self.assertTrue(development_contract_errors(changed, tasks))

    def test_host_check_keeps_static_claim_and_rejects_unknown_host(self):
        from yiyuan_accord.control import host_check
        for host in ("codex",):
            report = host_check(self.root, host)
            self.assertTrue(report["valid"], report["errors"])
            self.assertEqual(report["claim"], "static host-admission conformance only")
            self.assertEqual(report["behaviorEvidenceState"], "unverified")
        self.assertFalse(host_check(self.root, "future-host")["valid"])
        self.assertFalse(host_check(self.root, "claude-code")["valid"])


class SnapshotReadOptimizationTests(unittest.TestCase):
    def test_related_documents_use_one_bounded_batch_and_fresh_parsed_objects(self):
        revision = "2d09d6d089453d165f5bacb6c1f1492ddfc618aa"
        calls, original = [], control._bounded_git_bytes

        def capture(root, arguments, *args, **kwargs):
            calls.append(tuple(arguments))
            return original(root, arguments, *args, **kwargs)

        @control._snapshot_read_scope
        def read_twice():
            first = control._snapshot_documents(ROOT, revision)
            second = control._snapshot_documents(ROOT, revision)
            self.assertEqual(first, second)
            first[0]["purpose"] = "local test mutation"
            self.assertNotEqual(first[0]["purpose"], second[0]["purpose"])

        with patch.object(control, "_bounded_git_bytes", side_effect=capture):
            read_twice()
        self.assertEqual(sum(call[0] == "ls-tree" for call in calls), 1)
        self.assertEqual(sum(call[:2] == ("cat-file", "--batch") for call in calls), 1)
        self.assertIsNone(control._SNAPSHOT_READ_CACHE.get())

    def test_invocations_release_cache_even_after_failure(self):
        scopes = []

        @control._snapshot_read_scope
        def attempt(fail=False):
            scopes.append(control._SNAPSHOT_READ_CACHE.get())
            if fail:
                raise ValueError("fixture failure")

        with self.assertRaises(ValueError):
            attempt(True)
        self.assertIsNone(control._SNAPSHOT_READ_CACHE.get())
        attempt()
        self.assertIsNot(scopes[0], scopes[1])
        self.assertIsNone(control._SNAPSHOT_READ_CACHE.get())

    def test_worktree_observations_are_not_cached_with_immutable_blobs(self):

        @control._snapshot_read_scope
        def read_twice():
            return (control._snapshot_json(ROOT, "fixture.json"),
                    control._snapshot_json(ROOT, "fixture.json"))

        with patch.object(control, "_read_json", side_effect=[{"generation": 1}, {"generation": 2}]):
            first, second = read_twice()
        self.assertNotEqual(first, second)
