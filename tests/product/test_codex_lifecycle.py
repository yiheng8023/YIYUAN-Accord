import argparse
import ast
from contextlib import contextmanager, redirect_stdout
import io
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import Mock, patch
import sys
import time
import textwrap

from scripts import observe_codex_lifecycle as lifecycle
from tests.product.git_fixture import owned_git_environment, scoped_environment
from tests.product.test_codex_entry import read_json, with_observation_root


def legacy_close_helper_sources(root, *, env=None):
    """Read the closed fixture's pinned sources, or identify an unmet prerequisite."""
    import subprocess
    revision = 'da70842705d333e619669bc64c2b1f79c87dd346'
    sources = {}
    try:
        for name in ('observe_codex_lifecycle', 'observe_codex_entry', 'codex_rpc', 'inspect_native_resources'):
            relative = 'scripts/' + name + '.py'
            sources[relative] = subprocess.check_output(
                ['git', 'show', revision + ':' + relative], cwd=root,
                env=owned_git_environment() if env is None else env,
                stderr=subprocess.PIPE, timeout=30)
    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            'Historical fixture sources are unavailable. Product validation needs '
            'the pinned Git history (including ' + revision + '); use a full clone '
            'or complete/repair its history. Candidate behavior was not tested by this probe.'
        ) from error
    return sources


class ControlledOwnerCloseDeadlineTests(unittest.TestCase):
    """Only fake time/Popen/Job; exercise the existing CLI resource boundary."""
    def run_owner(self, *, close=600, start=579.8, natural_exit=583,
                  force_release_delay=0, terminate_delay=0, attach_error=False, late_preflight=False):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'commands').mkdir()
            manifest = {'evidence': str(root), 'codex': 'never-executed',
                        'ownedRoots': {'workspace': str(root)},
                        'limits': {'requestSeconds': 600, 'recoverySeconds': 20},
                        'resourceController': 'windows-job-object'}
            clock, kills = [start], []

            def sleep(seconds): clock[0] += seconds

            class Process:
                returncode = None
                def poll(self):
                    if self.returncode is None and natural_exit is not None and clock[0] >= natural_exit:
                        self.returncode = 0
                    return self.returncode
                def wait(self, timeout):
                    if self.poll() is None:
                        remaining = natural_exit - clock[0] if natural_exit is not None else float('inf')
                        sleep(min(timeout, remaining))
                    if self.poll() is None: raise lifecycle.subprocess.TimeoutExpired('fake', timeout)
                    return self.returncode
                def kill(self): self.returncode = -9

            process = Process()

            class Job:
                closed = False
                def attach_and_resume(self, _process):
                    if attach_error:
                        clock[0] = 599
                        raise RuntimeError('fake attach error at 599')
                def terminate(self):
                    kills.append(clock[0])
                    process.kill()
                    sleep(terminate_delay)
                def sample(self):
                    released = process.poll() is not None and (not kills or clock[0] >= kills[0] + force_release_delay)
                    return {'controller': 'windows-job-object', 'activeProcesses': 0 if released else 1}
                def close(self): self.closed = True

            job = Job()

            def popen(_arguments, **kwargs):
                kwargs['stdout'].write(b'{}')
                return process

            def host_launch(*_args):
                if late_preflight: clock[0] = 580

            with patch.object(lifecycle.time, 'monotonic', side_effect=lambda: clock[0]), \
                    patch.object(lifecycle.time, 'sleep', side_effect=sleep), \
                    patch.object(lifecycle.subprocess, 'Popen', side_effect=popen) as spawned, \
                    patch.object(lifecycle, '_new_controller', return_value=job) as controller, \
                    patch.object(lifecycle, '_record_host_launch', side_effect=host_launch), \
                    patch.object(lifecycle, '_spawn_options', return_value={}):
                error = None
                try:
                    kwargs = {} if close is None else {'close_deadline': close}
                    record, _ = lifecycle._run_cli(manifest, 'owner', [], {}, 580, **kwargs)
                except Exception as caught:
                    error, record = caught, None
                path = root / 'commands/owner/record.json'
                if path.exists(): record = read_json(path, 'utf-8')
            return {'clock': clock[0], 'kills': kills, 'record': record, 'error': error,
                    'spawns': spawned.call_count, 'controllers': controller.call_count,
                    'labelCreated': (root / 'commands/owner').exists(), 'closed': job.closed}

    def test_owner_allows_natural_exit_before_and_after_work_deadline(self):
        early = self.run_owner(start=578, natural_exit=579)
        self.assertIsNone(early['error'])
        self.assertLess(early['clock'], 580)
        result = self.run_owner()
        self.assertIsNone(result['error'])
        self.assertEqual(result['record']['exitCode'], 0)
        self.assertFalse(result['record']['forced'])
        self.assertEqual(result['kills'], [])
        self.assertGreaterEqual(result['clock'], 583)
        self.assertLess(result['clock'], 584)
        self.assertTrue(result['closed'])
        observation = result['record']['releaseObservation']
        self.assertIn(observation['before']['sample']['activeProcesses'], (0, 1))
        self.assertEqual(observation['afterGrace']['sample']['activeProcesses'], 0)
        self.assertEqual(observation['after']['sample'], result['record']['after'])
        self.assertLessEqual(observation['before']['at'], observation['afterGrace']['at'])
        self.assertLessEqual(observation['afterGrace']['at'], observation['after']['at'])
        self.assertLessEqual(observation['after']['at'], observation['recoveryDeadline'])

    def test_force_at_595_preserves_time_to_observe_release(self):
        result = self.run_owner(natural_exit=None, force_release_delay=3, terminate_delay=0.001)
        self.assertIsNone(result['error'])
        self.assertTrue(result['record']['forced'])
        self.assertAlmostEqual(result['kills'][0], 595)
        self.assertEqual(result['record']['after']['activeProcesses'], 0)
        self.assertLessEqual(result['clock'], 600)

    def test_unreleased_job_stops_observing_at_absolute_600(self):
        result = self.run_owner(natural_exit=None, force_release_delay=30)
        self.assertIsInstance(result['error'], RuntimeError)
        self.assertEqual(result['record']['after']['activeProcesses'], 1)
        self.assertLessEqual(result['clock'], 600)
        self.assertTrue(result['closed'])

    def test_expired_work_or_preparation_consumption_has_zero_popen(self):
        for kwargs in ({'start': 580}, {'late_preflight': True}):
            with self.subTest(kwargs=kwargs):
                result = self.run_owner(**kwargs)
                self.assertIsInstance(result['error'], TimeoutError)
                self.assertEqual(result['spawns'], 0)
                self.assertEqual(result['controllers'], 0)

    def test_invalid_close_deadline_has_no_directory_job_or_popen_effects(self):
        for deadline in (False, '600', float('nan'), float('inf'), 579, 580, 601):
            with self.subTest(deadline=deadline):
                result = self.run_owner(close=deadline)
                self.assertIsInstance(result['error'], ValueError)
                self.assertFalse(result['labelCreated'])
                self.assertEqual(result['controllers'], 0)
                self.assertEqual(result['spawns'], 0)

    def test_default_cli_still_forces_at_original_work_deadline(self):
        result = self.run_owner(close=None)
        self.assertIsNone(result['error'])
        self.assertTrue(result['record']['forced'])
        self.assertGreaterEqual(result['kills'][0], 580)
        self.assertLessEqual(result['kills'][0], 580.05)
        self.assertEqual(result['record']['failure'], 'work-deadline')

    def test_attach_exception_at_599_does_not_restart_twenty_second_recovery(self):
        result = self.run_owner(attach_error=True, force_release_delay=30)
        self.assertRegex(str(result['error']), 'fake attach error')
        self.assertEqual(result['spawns'], 1)
        self.assertLessEqual(result['clock'], 600)
        self.assertEqual(result['record']['after']['activeProcesses'], 1)
        self.assertTrue(result['closed'])


class CodexLifecycleTests(unittest.TestCase):
    SESSION_END_HOOK = '{"hooks":{"SessionEnd":[{"hooks":[{"type":"command","command":"end"}]}]}}'
    def test_fixture_git_init_ignores_other_owned_repository_routes(self):
        import subprocess
        with tempfile.TemporaryDirectory() as temporary:
            protected = Path(temporary).resolve() / 'protected'
            protected.mkdir()
            (protected / 'keep.txt').write_bytes(b'protected original')
            clean = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
            clean.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
            subprocess.run(['git', 'init', '--quiet', str(protected)], env=clean, check=True, timeout=30)
            subprocess.run(['git', 'add', '.'], cwd=protected, env=clean, check=True, timeout=30)
            def snapshot():
                return {name: (protected / name).read_bytes() for name in ('.git/config', '.git/index', 'keep.txt')}
            before = snapshot()
            original, targets = subprocess.run, []
            def observe(command, **options):
                result = original(command, **options)
                if command[:2] == ['git', 'init']:
                    targets.append((Path(command[-1]) / '.git').is_dir())
                return result
            with scoped_environment({**clean, 'GIT_DIR': str(protected / '.git')}, clear=True), \
                    patch.object(subprocess, 'run', side_effect=observe):
                self.test_legacy_fixture_missing_history_reports_prerequisite_without_native_execution()
            self.assertEqual(snapshot(), before)
            self.assertEqual(targets, [True])

    def test_legacy_fixture_missing_history_reports_prerequisite_without_native_execution(self):
        import subprocess
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            git_env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
            git_env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
            subprocess.run(['git', 'init', '--quiet', str(root)], env=git_env, check=True, timeout=30)
            with patch.object(lifecycle, '_App') as native:
                with self.assertRaisesRegex(RuntimeError, 'pinned Git history.*Candidate behavior was not tested'):
                    legacy_close_helper_sources(root, env=git_env)
                native.assert_not_called()

    def legacy_native_config_preflight_close(self):
        """An opt-in native compatibility observation, never a Cloud replay."""
        binary = Path(os.environ['ACCORD_LEGACY_CLOSE_BINARY']).resolve(strict=True)
        evidence = Path(os.environ['ACCORD_LEGACY_CLOSE_EVIDENCE']).resolve(strict=True)
        helpers = {
            'scripts/observe_codex_lifecycle.py': '0844c21dbe6cb5f305143dc77933291732094a6ab84f75a7691460775e412907',
            'scripts/observe_codex_entry.py': '6130b87757a4b6a8662af59e8f50d6ccb0b6beb3c63f04d9f19ecc5e6b680ee9',
            'scripts/codex_rpc.py': 'f6313887469f57a793cd17bdd7e1f8fea1a8e7be06630ab96ec75ad6648bf64e',
            'scripts/inspect_native_resources.py': 'fdc4aa4e2f5789c7dac2c03b3c9d3bfbf2940f696a35d601a708dcf912af2e54',
        }
        for name, expected in helpers.items():
            self.assertEqual(hashlib.sha256((lifecycle.ROOT / name).read_bytes()).hexdigest(), expected)
        release = json.loads((evidence / 'release.json').read_text())
        self.assertEqual(hashlib.sha256(binary.read_bytes()).hexdigest(), release['binarySha256'])
        rows = []
        deadline = time.monotonic() + 120
        def section(data, key):
            value = data.get(key)
            if value is None:
                return {}
            self.assertIsInstance(value, dict)
            return value
        for profile in ('absent-config', 'empty-config'):
            root = evidence / profile
            for directory in ('home', 'workspace', 'temp', 'native', 'commands', 'retained'):
                (root / directory).mkdir(parents=True)
            home, workspace = root / 'home', root / 'workspace'
            config = home / 'config.toml'
            if profile == 'empty-config':
                config.write_text('', encoding='utf-8')
            before = config.read_bytes() if config.exists() else None
            env = {key: os.environ[key] for key in ('PATH', 'LANG', 'LC_ALL') if key in os.environ}
            env.update(HOME=str(home), CODEX_HOME=str(home), TMPDIR=str(root / 'temp'),
                       XDG_CONFIG_HOME=str(home / '.config'), XDG_CACHE_HOME=str(home / '.cache'),
                       XDG_DATA_HOME=str(home / '.local/share'))
            manifest = {'evidence': str(root), 'codex': str(binary),
                        'ownedRoots': {'workspace': str(workspace)},
                        'resourceController': 'posix-session-process-group',
                        'limits': {'requestSeconds': 20, 'recoverySeconds': 15}}
            row = {'profile': profile, 'precedingPhase': 'version', 'precedingErrorType': None,
                   'closeErrorType': None, 'resourceReceipt': None, 'accepted': False}
            app = None
            interruption = None
            try:
                self.assertLess(time.monotonic(), deadline)
                version = lifecycle._codex_version(binary, manifest, 'source', env)
                self.assertEqual(version, 'codex-cli 0.144.0-alpha.4')
                row['version'] = version
                row['precedingPhase'] = 'initialize'
                self.assertLess(time.monotonic(), deadline)
                app = lifecycle._App(manifest, 'preflight', [str(binary), 'app-server'], env, deadline)
                app.initialize()
                row['precedingPhase'] = 'user-config/read'
                first = app.rpc('config/read', {'includeLayers': True, 'cwd': str(workspace)})
                layers = first.get('layers')
                self.assertIsInstance(layers, list)
                user = [v for v in layers if isinstance(v.get('name'), dict)
                        and v['name'].get('type') == 'user' and v['name'].get('profile') is None]
                self.assertEqual(len(user), 1)
                self.assertEqual(user[0]['name'].get('file'), str(config))
                self.assertIsNone(user[0].get('disabledReason'))
                self.assertIsInstance(user[0].get('version'), str)
                self.assertTrue(user[0]['version'])
                self.assertFalse(any(k.startswith('yiyuan-accord-codex@yiyuan-accord:')
                                     for k in user[0]['config'].get('hooks', {}).get('state', {})))
                row['precedingPhase'] = 'effective-config/read'
                effective = app.rpc('config/read', {'includeLayers': True, 'cwd': str(workspace)})['config']
                for data in (user[0]['config'], effective):
                    self.assertNotIn('yiyuan-accord', section(data, 'marketplaces'))
                    self.assertNotIn('yiyuan-accord-codex@yiyuan-accord', section(data, 'plugins'))
                self.assertFalse(any(k.startswith('yiyuan-accord-codex@yiyuan-accord:')
                                     for k in section(section(effective, 'hooks'), 'state')))
                self.assertIsNot(section(effective, 'features').get('hooks'), False)
                self.assertIsNot(section(effective, 'features').get('plugins'), False)
                row['precedingPhase'] = 'preflight-read-complete'
            except BaseException as error:
                # Raw traffic retains details; the summary never replaces a
                # preceding error with a later close failure.
                row['precedingErrorType'] = type(error).__name__
                if not isinstance(error, Exception):
                    interruption = error
            finally:
                if app is not None:
                    try:
                        row['resourceReceipt'] = app.close()
                    except BaseException as error:
                        row['closeErrorType'] = type(error).__name__
                        row['resourceReceipt'] = app._close_record
                        if interruption is None and not isinstance(error, Exception):
                            interruption = error
                record = row['resourceReceipt']
                row['released'] = lifecycle._record_released(record, manifest)
                row['originalClosePredicate'] = (row['released'] and record['exitCode'] == 0
                    and record.get('forced') is False and record.get('failure') is None)
                row['configReadErrorType'] = None
                try:
                    row['configUnchanged'] = (config.read_bytes() if config.exists() else None) == before
                except OSError as error:
                    row['configUnchanged'] = None
                    row['configReadErrorType'] = type(error).__name__
                row['accepted'] = (row['precedingPhase'] == 'preflight-read-complete'
                                   and row['precedingErrorType'] is None and row['closeErrorType'] is None
                                   and row['originalClosePredicate'] and row['configUnchanged'] is True)
                rows.append(row)
                lifecycle.save(evidence / 'result.json', {
                    'profiles': rows, 'helperSha256': helpers, 'limits': manifest['limits'],
                    'workBudgetSeconds': 120, 'perProcessRecoverySeconds': 15,
                    'versionProbeWorkSeconds': 10, 'jobTimeoutSeconds': 300,
                    'plannedProfiles': ['absent-config', 'empty-config'],
                    'claimLimit': 'No model/thread, account, plugin install, trust write or Cloud execution. '
                                  'POSIX evidence covers root exit and process-group disappearance only.'})
            if interruption is not None:
                raise interruption
            if not row['released'] or row['configUnchanged'] is not True:
                break  # Unknown release/config post-state holds further native dispatch.
        self.assertEqual(len(rows), 2, 'Native release/config post-state not confirmed; next profile held')
        self.assertTrue(all(row['accepted'] for row in rows), json.dumps(rows, indent=2))

    def test_legacy_close_probe_preserves_interruptions_without_successful_row(self):
        import subprocess
        # This closed compatibility probe intentionally pins its original helper
        # bytes. Its offline interruption test must use that immutable subject,
        # not require every later observer change to match the historical hash.
        frozen_sources = legacy_close_helper_sources(lifecycle.ROOT)
        for phase in ('initialize', 'close', 'config-read', 'forced-release'):
            with self.subTest(phase=phase), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                binary = root / 'codex'
                binary.write_bytes(b'no executable is started by this test')
                evidence = root / 'evidence'
                evidence.mkdir()
                frozen_helpers = root / 'frozen-helpers'
                for relative, source in frozen_sources.items():
                    target = frozen_helpers / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(source)
                (evidence / 'release.json').write_text(json.dumps({
                    'binarySha256': hashlib.sha256(binary.read_bytes()).hexdigest()}))

                state = {'closed': False}
                original_exists = Path.exists

                def exists(path):
                    if phase == 'config-read' and state['closed'] and path.name == 'config.toml':
                        raise PermissionError('post-state unavailable')
                    return original_exists(path)

                class App:
                    def __init__(self, _manifest, _label, _args, env, _deadline):
                        self.config = Path(env['CODEX_HOME']) / 'config.toml'
                        self._close_record = {'exitCode': 0, 'forced': phase == 'forced-release', 'failure': None}

                    def initialize(self):
                        if phase == 'initialize':
                            raise KeyboardInterrupt('original interruption')

                    def rpc(self, _method, _params):
                        return {'config': {}, 'layers': [{'name': {'type': 'user', 'file': str(self.config)},
                                                        'version': 'bound-version', 'config': {}}]}

                    def close(self):
                        state['closed'] = True
                        if phase == 'close':
                            raise KeyboardInterrupt('close interruption')
                        return self._close_record

                with scoped_environment({'ACCORD_LEGACY_CLOSE_BINARY': str(binary),
                                         'ACCORD_LEGACY_CLOSE_EVIDENCE': str(evidence)}), \
                        patch.object(lifecycle, '_App', App), \
                        patch.object(lifecycle, 'ROOT', frozen_helpers), \
                        patch.object(lifecycle, '_codex_version', return_value='codex-cli 0.144.0-alpha.4'), \
                        patch.object(lifecycle, '_record_released', return_value=True), \
                        patch.object(Path, 'exists', exists), \
                        self.assertRaises(KeyboardInterrupt if phase in ('initialize', 'close') else AssertionError):
                    self.legacy_native_config_preflight_close()
                rows = json.loads((evidence / 'result.json').read_text())['profiles']
                if phase == 'forced-release':
                    self.assertEqual(len(rows), 2)
                    for row in rows:
                        self.assertTrue(row['released'])
                        self.assertFalse(row['originalClosePredicate'])
                        self.assertFalse(row['accepted'])
                    continue
                self.assertEqual(len(rows), 1)
                self.assertFalse(rows[0]['accepted'])
                field = {'initialize': 'precedingErrorType', 'close': 'closeErrorType',
                         'config-read': 'configReadErrorType'}[phase]
                self.assertEqual(rows[0][field], 'PermissionError' if phase == 'config-read' else 'KeyboardInterrupt')
                self.assertFalse((evidence / 'empty-config').exists())

    def test_ci_covers_supported_python_versions(self):
        workflow = (lifecycle.ROOT / '.github/workflows/validate.yml').read_text(encoding='utf-8')
        validation, native = workflow.split('\n  native-lifecycle:\n')
        matrix = re.findall(r'^          - os: ([\w-]+)\n            python-version: "([^"]+)"$',
                            validation, re.MULTILINE)
        endpoints = [(os_name, version) for os_name in ('ubuntu-latest', 'windows-latest', 'macos-latest')
                     for version in ('3.13', '3.15')]
        self.assertCountEqual(matrix, [*endpoints, ('ubuntu-latest', '3.14')])
        self.assertIn('python-version: ${{ matrix.python-version }}', validation)
        self.assertEqual(re.findall(r'^          python-version: "([^"]+)"$', native, re.MULTILINE), ['3.15'])

    def test_ci_cancellation_stops_new_scenarios_but_retains_diagnostics(self):
        workflow = (lifecycle.ROOT / '.github/workflows/validate.yml').read_text(encoding='utf-8')
        steps = dict(re.findall(r'^      - name: ([^\n]+)\n(.*?)(?=^      - name: |\Z)',
                                workflow, re.MULTILINE | re.DOTALL))
        launches = {
            'Reconcile a lost carrier acknowledgement without replay': 'prepare_upgrade',
            'Finalize a reconciled native handoff without replay': 'prepare_upgrade',
            'Exercise two SDK handoffs on the existing native host': 'prepare_upgrade',
            'Restore the settled SDK writer on a new controller': 'sdk_session',
            'Create an acknowledged ordinary SDK source': 'prepare_upgrade',
            'Restore that ordinary source on a new controller': 'sdk_source',
        }
        diagnostics = {
            'Independently inspect native finalization evidence': 'prepare_upgrade',
            'Independently inspect the SDK native protocol evidence': 'prepare_upgrade',
            'Independently inspect restored SDK state and original preservation': 'sdk_session',
            'Independently inspect ordinary source restoration': 'sdk_source',
            'Retain native finalization evidence': 'storage',
            'Retain SDK restoration evidence': 'storage',
            'Retain SDK native protocol evidence': 'storage',
            'Retain ordinary source restoration evidence': 'storage',
        }

        def eligible(name, status, prerequisite, outcome):
            condition = re.search(r'^        if: (.+)$', steps[name], re.MULTILINE).group(1)
            condition = condition.removeprefix('${{').removesuffix('}}').strip()
            # Evaluate only this workflow's boolean status/step-outcome subset.
            # Status semantics: docs.github.com/en/actions/reference/workflows-and-actions/expressions
            condition = re.sub(r"steps\.([a-z_]+)\.outcome == 'success'",
                lambda match: str(match[1] == prerequisite and outcome == 'success'), condition)
            for function, value in {'always': True, 'cancelled': status == 'cancelled',
                                    'success': status == 'success', 'failure': status == 'failure'}.items():
                condition = condition.replace(function + '()', str(value))
            tree = ast.parse(condition.replace('&&', ' and ').replace('||', ' or ').replace('!', ' not ').strip(), mode='eval')
            self.assertTrue(all(isinstance(node, (ast.Expression, ast.BoolOp, ast.UnaryOp,
                ast.And, ast.Or, ast.Not, ast.Constant)) for node in ast.walk(tree)))
            self.assertTrue(all(type(node.value) is bool for node in ast.walk(tree) if isinstance(node, ast.Constant)))
            return eval(compile(tree, '<workflow-condition>', 'eval'), {'__builtins__': {}})

        for name, prerequisite in launches.items():
            for status in ('success', 'failure', 'cancelled'):
                for outcome in ('success', 'failure', 'skipped', 'cancelled'):
                    with self.subTest(step=name, status=status, prerequisite=outcome):
                        self.assertEqual(eligible(name, status, prerequisite, outcome),
                                         status != 'cancelled' and outcome == 'success')
        for name, prerequisite in diagnostics.items():
            for status in ('success', 'failure', 'cancelled'):
                for outcome in ('success', 'failure'):
                    with self.subTest(diagnostic=name, status=status, prerequisite=outcome):
                        self.assertEqual(eligible(name, status, prerequisite, outcome), outcome == 'success')

    def test_ci_case_binding_rejects_incomplete_or_changed_execution_before_dispatch(self):
        workflow = (lifecycle.ROOT / ".github/workflows/sdk-lifecycle-case.yml").read_text(encoding="utf-8")
        step = workflow.split("      - name: Recheck bindings before native execution\n", 1)[1]
        code = textwrap.dedent(step.split("        run: |\n", 1)[1].split("      - name:", 1)[0])
        contract = read_json(lifecycle.ROOT / "product/development.json", "utf-8")
        ids = ["v33-codex-sdk-lifecycle-01", "v33-codex-sdk-scoped-exposure-01"]
        cases = {c["id"]: c["conditions"]["execution"] for c in
                 contract["acceptance"]["admission"]["cases"] if c["id"] in ids}
        execution = cases[ids[0]]
        self.assertEqual(execution, cases[ids[1]])
        self.assertEqual(execution["caseSha256"], hashlib.sha256(
            (lifecycle.ROOT / execution["caseFile"]).read_bytes()).hexdigest())
        baseline = {k: execution[k] for k in
                    ("resourceController", "limits", "nativeResourceLabels", "nativeCommandLabels")}
        baseline["packageHashes"] = {"fixed-package-input": "fixture-hash"}

        def binding(_root, case, planned, package):
            if planned != execution or package != baseline["packageHashes"]:
                raise ValueError("execution differs from the committed fixture")
            return {"case": case, "execution": planned, "subject": {"revision": "fixed-subject"}}

        originals = [binding(lifecycle.ROOT, case, execution, baseline["packageHashes"]) for case in ids]
        for mode in ("valid", "empty", "missing", "duplicate", "changed-subject", "changed-version",
                     "changed-limits", "hot-reload", "changed-manifest", "changed-source"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                evidence = Path(tmp) / "episode"
                evidence.mkdir()
                manifest = json.loads(json.dumps(baseline))
                saved = json.loads(json.dumps(originals))
                if mode == "empty":
                    saved = []
                elif mode == "missing":
                    saved.pop()
                elif mode == "duplicate":
                    saved[1] = saved[0]
                elif mode == "changed-subject":
                    saved[0]["subject"]["revision"] = "another-subject"
                elif mode == "changed-source":
                    for row in saved:
                        row["execution"]["caseSha256"] = "0" * 64
                elif mode == "changed-limits":
                    manifest["limits"]["workSeconds"] += 1
                elif mode == "hot-reload":
                    manifest["case"] = lifecycle.HOT_CASE
                raw = json.dumps(manifest).encode("utf-8")
                (evidence / "manifest.json").write_bytes(raw + (b" " if mode == "changed-manifest" else b""))
                (evidence / "admission-bindings.json").write_text(json.dumps({
                    "manifestSha256": hashlib.sha256(raw).hexdigest(), "bindings": saved}), encoding="utf-8")
                version = execution["codexVersion"] + ("-drift" if mode == "changed-version" else "")
                with scoped_environment({"ACCORD_CASE_ROOT": tmp, "ACCORD_CASE_CODEX_VERSION": version}), \
                        patch("yiyuan_accord.admission.bind_evidence_execution", side_effect=binding), \
                        patch("subprocess.run") as dispatch, \
                        patch.object(sys, "path", list(sys.path)), \
                        patch.object(sys, "dont_write_bytecode", sys.dont_write_bytecode), \
                        patch("pathlib.Path.cwd", return_value=lifecycle.ROOT):
                    if mode == "valid":
                        exec(compile(code, "sdk-lifecycle-case.yml", "exec"), {})
                        dispatch.assert_called_once()
                    else:
                        with self.assertRaises((RuntimeError, ValueError)):
                            exec(compile(code, "sdk-lifecycle-case.yml", "exec"), {})
                        dispatch.assert_not_called()

    def resource_record(self, manifest, exit_code=0):
        controller = manifest["resourceController"]
        after = {"activeProcesses": 0}
        if controller == "posix-session-process-group":
            after = {"controller": controller, "activeProcesses": None, "processGroupId": 123,
                     "rootPid": 123, "processGroupState": "absent", "rootExitCode": exit_code}
        return {"controller": controller, "exitCode": exit_code, "forced": False, "after": after,
                "releaseObservation": {"before": {"at": 1, "sample": after},
                    "afterGrace": {"at": 2, "sample": after}, "after": {"at": 2, "sample": after},
                    "gracefulDeadline": 3, "recoveryDeadline": 4}}

    def settings_receipts(self, manifest):
        (Path(manifest['evidence']) / 'retained/settings').mkdir(exist_ok=True)
        for stage in lifecycle.SETTINGS_STAGES:
            lifecycle._settings_snapshot(manifest, stage)

    def helper_receipts(self, manifest, installed, thread, end_threads=()):
        rows = []
        for ordinal, op in enumerate(manifest['helperOperations'], 1):
            invocation = f'{ordinal:06d}'
            root = Path(manifest['evidence']) / 'helpers' / invocation
            root.mkdir()
            end = ordinal <= len(end_threads)
            request = {'op': op, 'session_id': end_threads[ordinal - 1] if end else thread,
                       'cwd': manifest['ownedRoots']['workspace']}
            status = {'mode': 'unbound', 'inputReceipt': {'present': True}} if end else {}
            stdout = json.dumps(status)
            lifecycle.save(root / 'stdin.json', request)
            (root / 'stdout.json').write_text(stdout)
            (root / 'stderr.txt').write_text('')
            lifecycle.save(root / 'resources.json', {**self.resource_record(manifest),
                'invocation': invocation, 'request': request, 'rootPid': ordinal,
                'scriptSha256': manifest['packageHashes']['runtime/task-checkpoint.cjs'],
                'nodeSha256': manifest['binaryHashes']['node'],
                'controllerAttached': True,
                'arguments': [manifest['node'], str(Path(installed) / 'runtime/task-checkpoint.cjs')]})
            rows.extend([{'phase': 'request', 'invocation': invocation, 'request': request},
                {'phase': 'response', 'invocation': invocation, 'op': op,
                 'exitCode': 0, 'stdout': stdout, 'stderr': '', 'result': status}])
        (Path(manifest['evidence']) / 'retained/helper.jsonl').write_text(
            '\n'.join(json.dumps(row) for row in rows) + '\n')
        return rows

    @with_observation_root
    def test_helper_inspection_requires_paired_invocations_and_original_request_exit(self, root):
        _, manifest = self.fixture(root)
        installed = Path(manifest['ownedRoots']['home']) / 'plugins/cache/fixture'
        rows = self.helper_receipts(manifest, installed, 'paused-thread')
        self.assertEqual(len(lifecycle._helper_resources(manifest, rows)), len(manifest['helperOperations']))
        for invalid in ('missing-response', 'invocation', 'request', 'exit'):
            with self.subTest(invalid=invalid):
                changed = json.loads(json.dumps(rows))
                if invalid == 'missing-response': changed.pop()
                elif invalid == 'invocation': changed[1]['invocation'] = '000002'
                elif invalid == 'request': changed[0]['request']['session_id'] = 'other-thread'
                else: changed[1]['exitCode'] = 7
                with self.assertRaises(ValueError):
                    lifecycle._helper_resources(manifest, changed)
        for invalid in (None, [], 1):
            with self.subTest(raw_request=invalid):
                lifecycle.save(Path(manifest['evidence']) / 'helpers/000001/stdin.json', invalid)
                with self.assertRaises(ValueError):
                    lifecycle._helper_resources(manifest, rows)

    def test_helper_nonzero_and_timeout_preserve_raw_exit_and_job_receipts(self):
        for mode in ('nonzero', 'timeout', 'attach-and-sample-failure'):
            timeout = mode == 'timeout'
            attachment_failure = mode == 'attach-and-sample-failure'
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                _, manifest = self.fixture(Path(tmp).resolve())
                manifest['limits']['requestSeconds'] = 1
                clock = [1.0]
                class Process:
                    pid = 123
                    returncode = None if timeout or attachment_failure else 7
                    def poll(self): return self.returncode
                    def kill(self): self.returncode = 124
                    def wait(self, timeout=None): return self.returncode
                process = Process()
                after = self.resource_record(manifest, 124 if timeout else 7)['after']
                class Job:
                    attached = False
                    closed = False
                    def attach_and_resume(self, child):
                        if attachment_failure: raise RuntimeError('original attachment failure')
                        self.attached = child is process
                    def sample(self):
                        if attachment_failure: raise RuntimeError('independent sampling failure')
                        return after
                    def terminate(self): process.kill()
                    def close(self): self.closed = True
                job = Job()
                def popen(arguments, **kwargs):
                    kwargs['stdout'].write(b'{"retained":"raw"}')
                    kwargs['stderr'].write(b'original helper diagnostic')
                    return process
                def sleep(seconds): clock[0] += seconds
                installed = Path(manifest['ownedRoots']['home']) / 'plugins/cache/fixture'
                (installed / 'runtime').mkdir(parents=True)
                (installed / 'runtime/task-checkpoint.cjs').write_bytes(
                    (Path(manifest['package']) / 'runtime/task-checkpoint.cjs').read_bytes())
                with patch.object(lifecycle.time, 'monotonic', side_effect=lambda: clock[0]), \
                        patch.object(lifecycle.time, 'sleep', side_effect=sleep), \
                        patch.object(lifecycle, '_new_controller', return_value=job), \
                        patch.object(lifecycle, '_spawn_options', return_value={}), \
                        patch.object(lifecycle.subprocess, 'Popen', side_effect=popen), \
                        patch.object(lifecycle.subprocess, 'run') as uncontained, \
                        self.assertRaises(TimeoutError if timeout else RuntimeError):
                    lifecycle._helper(manifest, installed, {}, 20, 'paused-thread', 'status')
                uncontained.assert_not_called()
                self.assertEqual(job.attached, not attachment_failure)
                self.assertTrue(job.closed)
                evidence = Path(manifest['evidence'])
                record = read_json(evidence / 'helpers/000001/resources.json')
                rows = [json.loads(line) for line in (evidence / 'retained/helper.jsonl').read_text().splitlines()]
                self.assertEqual(record['exitCode'], 124 if timeout or attachment_failure else 7)
                self.assertEqual(rows[0]['invocation'], rows[1]['invocation'])
                self.assertEqual(rows[1]['exitCode'], record['exitCode'])
                self.assertEqual(rows[1]['stdout'], '{"retained":"raw"}')
                self.assertEqual(rows[1]['stderr'], 'original helper diagnostic')
                self.assertEqual(rows[1].get('timeout', False), timeout)
                self.assertEqual(lifecycle._invoked_processes_released(evidence, manifest), not attachment_failure)
                if attachment_failure:
                    self.assertIn('original attachment failure', rows[1]['failure'])
                    self.assertIn('sampling failure', rows[1]['releaseError'])
                    self.assertFalse(record['controllerAttached'])
                self.assertTrue(all(Path(path).exists() for path in manifest['ownedRoots'].values()))

    @with_observation_root
    def test_settings_snapshots_bind_bytes_absence_and_reject_changed_source(self, root):
        _, manifest = self.fixture(root)
        paths = lifecycle._settings_paths(manifest)
        config = Path(paths['home-config'])
        config.write_bytes(b'[features]\r\nhooks = true\r\n')
        self.settings_receipts(manifest)
        self.assertTrue(lifecycle._settings_preserved(manifest))
        baseline = json.loads((Path(manifest['evidence']) / 'retained/settings/after-package-add.json').read_text())
        self.assertEqual(baseline['files']['home-config']['bytesHex'], config.read_bytes().hex())
        self.assertEqual(baseline['files']['workspace-config'],
                         {'path': paths['workspace-config'], 'present': False})
        config.write_bytes(b'[features]\r\nhooks = false\r\n')
        lifecycle._settings_snapshot(manifest, 'restored-exposure')
        self.assertFalse(lifecycle._settings_preserved(manifest))
        config.unlink()
        lifecycle._settings_snapshot(manifest, 'restored-exposure')
        self.assertFalse(lifecycle._settings_preserved(manifest))

    def test_settings_inspection_rejects_missing_forged_or_redirected_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, manifest = self.fixture(Path(tmp).resolve())
            Path(lifecycle._settings_paths(manifest)['home-config']).write_bytes(b'original = true\n')
            self.settings_receipts(manifest)
            target = Path(manifest['evidence']) / 'retained/settings/discovery.json'
            original = target.read_bytes()
            target.unlink()
            with self.assertRaises(OSError):
                lifecycle._settings_preserved(manifest)
            for field, value in (('bytesHex', b'forged = true\n'.hex()),
                                 ('path', str(Path(tmp) / 'other-config.toml'))):
                with self.subTest(field=field):
                    altered = json.loads(original)
                    altered['files']['home-config'][field] = value
                    lifecycle.save(target, altered)
                    self.assertFalse(lifecycle._settings_preserved(manifest))
            target.write_bytes(original)
            standalone = Path(manifest['standaloneSkill']['path'])
            standalone.write_bytes(standalone.read_bytes() + b'changed\n')
            lifecycle._settings_snapshot(manifest, 'restored-exposure')
            self.assertFalse(lifecycle._settings_preserved(manifest))

    def test_release_observation_rejects_missing_late_unordered_and_mismatched_samples(self):
        manifest = {'resourceController': 'windows-job-object', 'limits': {'recoverySeconds': 10}}
        class Job:
            def sample(self): return {'controller': 'windows-job-object', 'activeProcesses': 1}
        with patch.object(lifecycle.time, 'monotonic', side_effect=[1, 3]):
            release = lifecycle._begin_release(Job(), 5, 10)
            after = {'controller': 'windows-job-object', 'activeProcesses': 0}
            record = lifecycle._complete_release(
                {'controller': 'windows-job-object', 'exitCode': 0, 'forced': False, 'after': after},
                release, {'at': 2, 'sample': after}, after)
        self.assertTrue(lifecycle._observed_release(record, manifest))
        for invalid in ('missing', 'late', 'unordered', 'mismatched', 'wrong-controller'):
            with self.subTest(invalid=invalid):
                changed = json.loads(json.dumps(record))
                observation = changed['releaseObservation']
                if invalid == 'missing': del observation['before']
                elif invalid == 'late': observation['after']['at'] = 11
                elif invalid == 'unordered': observation['afterGrace']['at'] = 0
                elif invalid == 'mismatched': observation['after']['sample']['activeProcesses'] = 1
                else: observation['before']['sample']['controller'] = 'different-controller'
                self.assertTrue(lifecycle._record_released(changed, manifest))
                self.assertFalse(lifecycle._observed_release(changed, manifest))

    def test_unknown_live_or_missing_helper_release_retains_owned_roots(self):
        for state in ('unknown', 'live', 'missing'):
            with self.subTest(state=state), tempfile.TemporaryDirectory() as tmp:
                args, manifest = self.fixture(Path(tmp).resolve())
                evidence = Path(args.evidence)
                helper = evidence / 'helpers/000001'
                helper.mkdir(parents=True)
                (evidence / 'retained/helper.jsonl').write_text(
                    json.dumps({'phase': 'request', 'invocation': '000001', 'request': {'op': 'status'}}) + '\n')
                record = self.resource_record(manifest)
                if state == 'unknown': record['exitCode'] = None
                elif state == 'live':
                    record['after'] = {'controller': manifest['resourceController'], 'activeProcesses': 1,
                        'processGroupState': 'present', 'rootExitCode': 0}
                if state != 'missing': lifecycle.save(helper / 'resources.json', record)
                with patch.object(lifecycle, '_run_cli', side_effect=RuntimeError('bounded mock failure')), \
                        patch.object(lifecycle.subprocess, 'Popen') as native, \
                        patch.object(lifecycle, '_remove_owned_tree') as remove:
                    result = lifecycle.run(args)
                native.assert_not_called()
                remove.assert_not_called()
                self.assertFalse(result['invokedProcessesReleasedWithinControllerScope'])
                self.assertEqual(result['ownedRootsAbsent'], {name: False for name in lifecycle.OWNED_ROOTS})
                self.assertTrue(helper.exists())

    def fake_version_probe(self, path, manifest, role, _env, versions):
        version = versions[role]
        root = Path(manifest["evidence"]) / "retained/version-probes" / role
        root.mkdir(parents=True)
        (root / "stdout.txt").write_text(version + "\n", encoding="utf-8")
        (root / "stderr.txt").write_text("", encoding="utf-8")
        lifecycle.save(root / "record.json", {"arguments": [str(path), "--version"],
            "executable": str(path), "sha256": lifecycle.digest(path), "version": version,
            **self.resource_record(manifest)})
        return version

    def fixture(self, root, hot_reload=False, adapter=None, hooks=None, replacement=False,
                prepare=True, versions=("codex-cli 1.0.0", "codex-cli 2.0.0")):
        root.mkdir(parents=True, exist_ok=True)
        package = root / "package"
        (package / ".codex-plugin").mkdir(parents=True)
        (package / "hooks").mkdir()
        (package / "runtime").mkdir()
        (package / "skills/demo").mkdir(parents=True)
        (package / ".codex-plugin/plugin.json").write_text('{"name":"yiyuan-accord-codex","version":"3.3.0-dev.1"}', encoding="utf-8")
        (package / "hooks/hooks.json").write_text(hooks or '{"hooks":{}}', encoding="utf-8")
        (package / "runtime/task-checkpoint.cjs").write_text("// fixture", encoding="utf-8")
        (package / "skills/demo/SKILL.md").write_text("---\nname: demo\n---\n", encoding="utf-8")
        if adapter is not None:
            (package / "adapter.json").write_text(adapter, encoding="utf-8")
        marketplace = root / "marketplace.json"
        marketplace.write_text(json.dumps({"name": "yiyuan-accord", "plugins": [{"name": "yiyuan-accord-codex",
            "source": {"source": "local", "path": "./plugins/yiyuan-accord-codex"}}]}), encoding="utf-8")
        codex, node = root / "codex.exe", root / "node.exe"
        replacement_codex = root / "codex-replacement.exe"
        codex.write_bytes(b"codex fixture")
        if replacement:
            replacement_codex.write_bytes(b"replacement codex fixture")
        node.write_bytes(b"node fixture")
        protected = root / "protected-config.toml"
        protected.write_text("[projects]\n", encoding="utf-8")
        args = argparse.Namespace(package=str(package.resolve()), evidence=str((root / "evidence").resolve()),
            marketplace_manifest=str(marketplace.resolve()), codex=str(codex.resolve()), node=str(node.resolve()),
            replacement_codex=str(replacement_codex.resolve()) if replacement else None,
            protected_file=[str(protected.resolve())],
            timeout=180, request_timeout=30, recovery_timeout=10, hot_reload=hot_reload)
        if prepare:
            if replacement:
                identities = {"source": versions[0], "replacement": versions[1]}
                with patch.object(lifecycle, "_codex_version",
                        side_effect=lambda path, manifest, role, env:
                            self.fake_version_probe(path, manifest, role, env, identities)):
                    lifecycle.prepare(args)
            else:
                lifecycle.prepare(args)
        return args, lifecycle._load(args.evidence) if prepare else None

    @with_observation_root
    def test_prepare_binds_package_binaries_dependencies_and_seven_resources(self, root):
        args, manifest = self.fixture(root, hooks=self.SESSION_END_HOOK)
        self.assertEqual(tuple(manifest["nativeResourceLabels"]), lifecycle.RESOURCE_LABELS)
        self.assertEqual(manifest["packageHashes"], manifest["snapshotHashes"])
        key = lifecycle.PLUGIN_ID + ":hooks/hooks.json:session_end:0:0"
        identity = {"eventName": "sessionEnd", "matcher": None, "handlerType": "command", "command": "end"}
        self.assertEqual(manifest.pop("declaredHookIdentities"), {key: identity})
        for change in ({"declaredHookIdentities": {key + "x": identity}}, {}):
            lifecycle.save(Path(args.evidence) / "manifest.json", {**manifest, **change})
            with self.assertRaisesRegex(ValueError, "Hook identity binding"):
                lifecycle._load(args.evidence)
        self.assertEqual(set(manifest["sourceHashes"]), {"runner", "entry", "rpc", "resources"})
        self.assertEqual(set(manifest["binaryHashes"]), {"codex", "node", "python"})
        self.assertEqual(tuple(manifest["nativeCommandLabels"]), lifecycle.COMMAND_LABELS)
        self.assertEqual(manifest["standaloneSkill"]["role"], "task-owned-fixed-control")
        self.assertEqual(manifest["resourceController"], lifecycle._controller_kind())
        self.assertEqual(len(manifest["protectedFiles"]), 1)
        self.assertFalse((Path(args.evidence) / "run-started.json").exists())
        self.assertEqual(json.loads((Path(args.evidence) / "workspace/source.json").read_text()), {"total": 140})

    def test_manifest_root_is_checked_before_following_variant_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, manifest = self.fixture(Path(tmp).resolve())
            manifest.update(case=lifecycle.HOT_CASE, evidence=str(Path(tmp) / 'unrelated-root'))
            (Path(args.evidence) / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
            with self.assertRaises(ValueError):
                lifecycle._load(args.evidence)
            self.assertFalse((Path(tmp) / 'unrelated-root').exists())

    @with_observation_root
    def test_changed_direct_dependency_is_rejected_before_execution(self, root):
        _, manifest = self.fixture(root)
        original = manifest["sourcePaths"]["rpc"]
        manifest["sourcePaths"]["rpc"] = manifest["sourcePaths"]["runner"]
        with self.assertRaisesRegex(ValueError, "prepared source set changed"):
            lifecycle._validate_prebound(manifest)
        manifest["sourcePaths"]["rpc"] = original
        manifest["python"] = manifest["codex"]
        manifest["binaryHashes"]["python"] = manifest["binaryHashes"]["codex"]
        with self.assertRaisesRegex(ValueError, "running Python differs"):
            lifecycle._validate_prebound(manifest)

    @with_observation_root
    def test_owned_cleanup_removes_readonly_git_objects(self, root):
        owned = root / "owned"
        pack = owned / ".git/objects/pack/fixture.pack"
        pack.parent.mkdir(parents=True)
        pack.write_bytes(b"task-owned fixture")
        lifecycle.os.chmod(pack, lifecycle.stat.S_IREAD)
        lifecycle._remove_owned_tree(owned)
        self.assertFalse(owned.exists())

    def test_only_the_interrupted_request_may_end_without_a_complete_response(self):
        peer_closed = {"ordinal": 3, "transportStatus": "peer-closed",
                       "response": {"id": "resp_fixture_3", "status": "in_progress", "output": []}}
        self.assertTrue(lifecycle._provider_response_matches(peer_closed, 3))
        for ordinal in (1, 2, 4, 5, 6):
            changed = {**peer_closed, "ordinal": ordinal,
                       "response": {**peer_closed["response"], "id": f"resp_fixture_{ordinal}"}}
            self.assertFalse(lifecycle._provider_response_matches(changed, ordinal))
        self.assertFalse(lifecycle._provider_response_matches({**peer_closed, "transportStatus": "hold-timeout"}, 3))

    def test_hot_reload_freezes_only_existing_version_fields_and_binds_six_responses(self):
        for adapter, changed in ((None, [".codex-plugin/plugin.json"]),
                ('{ "schema": 2, "entry": "unchanged" }\n', [".codex-plugin/plugin.json"]),
                ('{ "packageVersion" : "3.3.0-dev.1", "entry": "unchanged" }\n',
                 [".codex-plugin/plugin.json", "adapter.json"])):
            with self.subTest(adapter=adapter), tempfile.TemporaryDirectory() as tmp:
                args, manifest = self.fixture(Path(tmp).resolve(), hot_reload=True, adapter=adapter)
                hot = manifest["hotReload"]
                self.assertEqual(manifest["case"], lifecycle.HOT_CASE)
                self.assertEqual(hot["changedFiles"], changed)
                self.assertEqual(hot["upgradeVersion"], "3.3.0-dev.1+codex.hot-reload-observation")
                self.assertEqual(tuple(manifest["nativeCommandLabels"]), lifecycle.HOT_COMMAND_LABELS)
                self.assertEqual(tuple(manifest["nativeResourceLabels"]), lifecycle.RESOURCE_LABELS)
                self.assertEqual(manifest["limits"]["providerRequests"], 6)
                lifecycle._validate_prebound(manifest)
                snapshot, upgraded = Path(args.evidence) / "source-package", Path(hot["snapshot"])
                for name in manifest["packageHashes"]:
                    if name not in changed:
                        self.assertEqual((snapshot / name).read_bytes(), (upgraded / name).read_bytes())
                if adapter and "packageVersion" in adapter:
                    self.assertEqual((upgraded / "adapter.json").read_text(),
                        adapter.replace("3.3.0-dev.1", hot["upgradeVersion"]))
                (upgraded / "runtime/task-checkpoint.cjs").write_text("// changed runtime", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "frozen bytes differ"):
                    lifecycle._load(args.evidence)

    @with_observation_root
    def test_default_episode_cannot_be_relabelled_as_hot_reload_by_result_or_limit(self, root):
        args, manifest = self.fixture(root)
        self.assertNotIn("case", manifest)
        self.assertNotIn("hotReload", manifest)
        manifest["limits"]["providerRequests"] = 6
        lifecycle.save(Path(args.evidence) / "manifest.json", manifest)
        with self.assertRaisesRegex(ValueError, "manifest binding mismatch"):
            lifecycle._load(args.evidence)

    def test_provider_enforces_prepared_four_or_six_response_ceiling(self):
        for hot_reload, ceiling in ((False, 4), (True, 6)):
            with self.subTest(hot_reload=hot_reload), tempfile.TemporaryDirectory() as tmp:
                args, manifest = self.fixture(Path(tmp).resolve(), hot_reload=hot_reload)
                fixture = lifecycle._Fixture(manifest)
                try:
                    for ordinal in range(1, ceiling + 2):
                        connection = http.client.HTTPConnection("127.0.0.1", fixture.port, timeout=5)
                        try:
                            connection.request("POST", "/responses", body=b'{"input":[]}',
                                headers={"Content-Type": "application/json"})
                            response = connection.getresponse()
                            self.assertEqual(response.status, 200 if ordinal <= ceiling else 429)
                            response.read()
                        finally:
                            connection.close()
                finally:
                    fixture.close()
                self.assertEqual(len(fixture.requests), ceiling)
                for ordinal in range(1, ceiling + 1):
                    receipt = json.loads((Path(args.evidence) / "retained" / f"provider-response-{ordinal}.json").read_text(encoding="utf-8"))
                    self.assertTrue(lifecycle._provider_response_matches(receipt, ordinal))

    def test_hot_reload_rejects_same_build_and_duplicate_version_tokens(self):
        with self.assertRaisesRegex(ValueError, "exactly one version field"):
            lifecycle._version_bytes(b'{"version":"old","version":"old"}', "version", "old", "new")
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp).resolve()
            (package / ".codex-plugin").mkdir()
            (package / ".codex-plugin/plugin.json").write_text(
                '{"version":"3.3.0-dev.1+codex.hot-reload-observation"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "distinct original package version"):
                lifecycle._hot_variant(package)

    @with_observation_root
    def test_prepare_binds_distinct_replacement_identity_and_rejects_aliases_or_drift(self, root):
        args, manifest = self.fixture(root / "valid", replacement=True)
        binding = manifest["hostReplacement"]
        self.assertEqual(manifest["case"], lifecycle.REPLACEMENT_CASE)
        self.assertEqual(binding["source"]["path"], args.codex)
        self.assertEqual(binding["replacement"]["path"], args.replacement_codex)
        self.assertNotEqual(binding["source"]["sha256"], binding["replacement"]["sha256"])
        self.assertNotEqual(binding["source"]["version"], binding["replacement"]["version"])
        lifecycle._validate_prebound(manifest)
        binding["replacement"]["version"] = "codex-cli forged"
        with self.assertRaisesRegex(ValueError, "version probe receipt differs: replacement"):
            lifecycle._version_probe_records(manifest, binding)
        binding["replacement"]["version"] = "codex-cli 2.0.0"
        Path(args.replacement_codex).write_bytes(b"drifted replacement")
        with self.assertRaisesRegex(ValueError, "prepared Codex executable changed: replacement"):
            lifecycle._validate_prebound(manifest)
        Path(args.replacement_codex).write_bytes(b"replacement codex fixture")
        Path(args.codex).write_bytes(b"drifted source")
        with self.assertRaisesRegex(ValueError, "prepared native binary changed: codex"):
            lifecycle._validate_prebound(manifest)

        args, _ = self.fixture(root / "same-path", replacement=True, prepare=False)
        args.replacement_codex = args.codex
        with self.assertRaisesRegex(ValueError, "different path and bytes"):
            lifecycle.prepare(args)

        args, _ = self.fixture(root / "same-bytes", replacement=True, prepare=False)
        Path(args.replacement_codex).write_bytes(Path(args.codex).read_bytes())
        with self.assertRaisesRegex(ValueError, "different path and bytes"):
            lifecycle.prepare(args)

        args, _ = self.fixture(root / "same-version", replacement=True, prepare=False)
        with patch.object(lifecycle, "_codex_version", side_effect=lambda path, manifest, role, env:
                self.fake_version_probe(path, manifest, role, env,
                    {"source": "codex-cli 1.0.0", "replacement": "codex-cli 1.0.0"})), \
                self.assertRaisesRegex(ValueError, "different version"):
            lifecycle.prepare(args)

        args, _ = self.fixture(root / "hot", replacement=True, hot_reload=True, prepare=False)
        with self.assertRaisesRegex(ValueError, "cannot be combined"):
            lifecycle.prepare(args)

    @with_observation_root
    def test_version_probe_uses_owned_controller_minimal_environment_and_separate_receipt(self, evidence):
        for name in (*lifecycle.OWNED_ROOTS, "retained"):
            (evidence / name).mkdir()
        binary = evidence / "fixture-codex.exe"
        binary.write_bytes(b"version probe fixture")
        manifest = {"evidence": str(evidence), "resourceController": lifecycle._controller_kind(),
            "ownedRoots": {name: str(evidence / name) for name in lifecycle.OWNED_ROOTS},
            "limits": {"requestSeconds": 2, "recoverySeconds": 2}}
        after = self.resource_record(manifest)["after"]

        class Process:
            returncode = 0
            def poll(self): return self.returncode
            def wait(self, timeout=None): return self.returncode
            def kill(self): self.returncode = 1

        class Controller:
            def __init__(self): self.attached = False; self.closed = False
            def attach_and_resume(self, _process): self.attached = True
            def terminate(self): pass
            def sample(self): return after
            def close(self): self.closed = True

        process, controller, probe_env = Process(), Controller(), {"PATH": "minimal-probe-path"}
        def popen(arguments, **kwargs):
            self.assertEqual(kwargs["env"], probe_env)
            self.assertEqual(kwargs["cwd"], manifest["ownedRoots"]["workspace"])
            kwargs["stdout"].write(b"codex-cli 1.2.3\n"); kwargs["stdout"].flush()
            return process

        with patch.object(lifecycle, "_new_controller", return_value=controller), \
                patch.object(lifecycle, "_spawn_options", return_value={}), \
                patch.object(lifecycle.subprocess, "Popen", side_effect=popen):
            self.assertEqual(lifecycle._codex_version(binary, manifest, "source", probe_env),
                             "codex-cli 1.2.3")
        self.assertTrue(controller.attached)
        self.assertTrue(controller.closed)
        receipt = read_json(evidence / "retained/version-probes/source/record.json")
        self.assertTrue(lifecycle._record_released(receipt, manifest))
        self.assertEqual(receipt["arguments"], [str(binary), "--version"])
        self.assertEqual(receipt["version"], "codex-cli 1.2.3")
        self.assertFalse((evidence / "retained/host-launches.jsonl").exists())

    @with_observation_root
    def test_version_probe_residue_is_retained_then_cleared_without_rebaselining_protected_files(self, root):
        for changes_protected in (False, True):
            with self.subTest(changes_protected=changes_protected):
                args, _ = self.fixture(root / str(changes_protected),
                                       replacement=True, prepare=False)
                def probe(path, manifest, role, env):
                    (Path(manifest['ownedRoots']['home']) / 'native-arg0.txt').write_text('owned residue')
                    if changes_protected:
                        Path(args.protected_file[0]).write_text('changed during version probe')
                    return self.fake_version_probe(path, manifest, role, env,
                        {'source': 'codex-cli 1.0.0', 'replacement': 'codex-cli 2.0.0'})
                with patch.object(lifecycle, '_codex_version', side_effect=probe):
                    if changes_protected:
                        with self.assertRaisesRegex(ValueError, 'version probe changed a protected file'):
                            lifecycle.prepare(args)
                    else:
                        lifecycle.prepare(args)
                evidence = Path(args.evidence)
                residue = read_json(evidence / 'retained/version-probes/owned-root-residue.json')
                self.assertIn('native-arg0.txt', residue['home'])
                self.assertFalse((evidence / 'home/native-arg0.txt').exists())

    @with_observation_root
    def test_probe_cleanup_records_link_text_without_reading_or_removing_external_targets(self, base):
        owned, external = base / "owned", base / "external"
        owned.mkdir(); external.mkdir()
        outside_file = external / "outside.txt"
        outside_file.write_text("external content", encoding="utf-8")
        outside_dir = external / "directory"
        outside_dir.mkdir(); (outside_dir / "keep.txt").write_text("keep", encoding="utf-8")

        if os.name == "posix":
            ordinary = owned / "ordinary.txt"
            ordinary.write_text("owned", encoding="utf-8")
            os.symlink(outside_file, owned / "file-link")
            os.symlink(outside_dir, owned / "dir-link")
            seen = []
            original_digest = lifecycle.digest
            with patch.object(lifecycle, "digest",
                    side_effect=lambda path: (seen.append(Path(path)), original_digest(path))[1]):
                inventory = lifecycle._probe_root_inventory(owned)
            self.assertEqual(inventory["file-link"], {"type": "symlink", "target": str(outside_file)})
            self.assertEqual(inventory["dir-link"], {"type": "symlink", "target": str(outside_dir)})
            self.assertIn("ordinary.txt", inventory)
            self.assertNotIn(outside_file, seen)
            self.assertNotIn(outside_dir / "keep.txt", seen)
            lifecycle._clear_probe_root(owned)
            self.assertEqual(list(owned.iterdir()), [])
            self.assertEqual(outside_file.read_text(encoding="utf-8"), "external content")
            self.assertEqual((outside_dir / "keep.txt").read_text(encoding="utf-8"), "keep")
            redirected = base / "redirected-root"
            os.symlink(outside_dir, redirected)
            with self.assertRaisesRegex(ValueError, "ordinary directory required"):
                lifecycle._probe_root_inventory(redirected)
        else:
            info = type("Info", (), {"st_mode": lifecycle.stat.S_IFLNK, "st_file_attributes": 0})()
            entries = [type("Entry", (), {"name": "file-link", "path": str(owned / "file-link"),
                "stat": lambda self, follow_symlinks=False: info,
                "is_symlink": lambda self: True})()]
            class Scan:
                def __enter__(self): return iter(entries)
                def __exit__(self, *_args): return False
            with patch.object(lifecycle.os, "scandir", return_value=Scan()), \
                    patch.object(lifecycle, "_probe_lstat", return_value=info), \
                    patch.object(lifecycle, "_probe_symlink_allowed", return_value=True), \
                    patch.object(lifecycle.os, "readlink", return_value=str(outside_file)):
                inventory = lifecycle._probe_root_inventory(owned)
            self.assertEqual(inventory["file-link"]["target"], str(outside_file))
            with patch.object(lifecycle.os, "scandir", return_value=Scan()), \
                    patch.object(lifecycle, "_probe_lstat", return_value=info), \
                    patch.object(lifecycle, "_probe_symlink_allowed", return_value=True), \
                    patch.object(lifecycle.os, "unlink") as unlink:
                lifecycle._clear_probe_root(owned)
            unlink.assert_called_once_with(str(owned / "file-link"))
            reparse = type("Info", (), {"st_mode": lifecycle.stat.S_IFDIR,
                "st_file_attributes": 0x400})()
            entries[0] = type("Entry", (), {"name": "junction", "path": str(owned / "junction"),
                "stat": lambda self, follow_symlinks=False: reparse,
                "is_symlink": lambda self: False})()
            with patch.object(lifecycle.os, "scandir", return_value=Scan()), \
                    patch.object(lifecycle, "_probe_lstat", return_value=reparse), \
                    self.assertRaisesRegex(ValueError, "unsupported redirected content"):
                lifecycle._probe_root_inventory(owned)
            self.assertTrue(outside_file.exists())
            self.assertTrue((outside_dir / "keep.txt").exists())

    def test_shared_callers_keep_their_manifest_contract_and_rejected_launch_owns_no_job(self):
        # Entry inventory and the carrier caller supply their own source bindings.
        self.assertEqual(lifecycle._codex_identity({'codex': 'caller-bound-executable'})['path'],
                         'caller-bound-executable')
        with tempfile.TemporaryDirectory() as tmp:
            args, manifest = self.fixture(Path(tmp).resolve(), replacement=True)
            Path(args.replacement_codex).write_bytes(b'changed before launch')
            with patch.object(lifecycle, '_new_controller') as controller:
                with self.assertRaisesRegex(ValueError, 'prepared Codex executable changed'):
                    lifecycle._run_cli(manifest, 'rejected-before-job', [], {}, time.monotonic() + 10,
                                       codex_role='replacement')
                controller.assert_not_called()

    @with_observation_root
    def test_replacement_switch_requires_released_source_and_inspects_exact_launch_order(self, root):
        args, manifest = self.fixture(root, replacement=True)
        evidence = Path(args.evidence)
        resources, commands = {}, {}
        binding = manifest["hostReplacement"]

        def add_launch(area, label, role):
            identity = manifest["hostReplacement"][role]
            arguments = ([identity["path"], "app-server", "-c", "fixture=true"] if area == "native"
                         else [identity["path"], "-c", 'cli_auth_credentials_store="file"', label])
            lifecycle._record_host_launch(manifest, area, label, role, arguments)
            record = {**self.resource_record(manifest), "executable": identity["path"],
                      "hostVersion": identity["version"],
                      "arguments": arguments if area == "native" else arguments[1:]}
            target = evidence / area / label
            target.mkdir()
            lifecycle.save(target / ("resources.json" if area == "native" else "record.json"), record)
            (resources if area == "native" else commands)[label] = record

        for area, label, role in lifecycle.REPLACEMENT_LAUNCH_PLAN[:6]:
            add_launch(area, label, role)
        ledger = evidence / "retained/host-launches.jsonl"
        original_ledger = ledger.read_text(encoding="utf-8")
        damaged = [json.loads(line) for line in original_ledger.splitlines()]
        damaged[0]["area"] = "../outside"
        ledger.write_text("\n".join(json.dumps(row) for row in damaged) + "\n", encoding="utf-8")
        with patch.object(lifecycle, "_launch_record") as read_record, \
                self.assertRaisesRegex(ValueError, "identity or order differs"):
            lifecycle._activate_host_replacement(manifest, "paused-thread")
        read_record.assert_not_called()
        ledger.write_text(original_ledger, encoding="utf-8")
        interrupted = evidence / "native/interrupted/resources.json"
        original = read_json(interrupted, "utf-8")
        replacement_path = Path(manifest["hostReplacement"]["replacement"]["path"])
        replacement_path.write_bytes(b"replacement changed after prepare")
        with self.assertRaisesRegex(ValueError, "prepared Codex executable changed: replacement"):
            lifecycle._activate_host_replacement(manifest, "paused-thread")
        replacement_path.write_bytes(b"replacement codex fixture")
        grace_sample = original["releaseObservation"]["afterGrace"]["at"]
        occupied = ({"processGroupState": "alive"} if manifest["resourceController"] == "posix-session-process-group"
                    else {"activeProcesses": 1})
        for key, change in (("releaseObservation", {"gracefulDeadline": grace_sample - 0.066343}), ("after", occupied)):
            lifecycle.save(interrupted, {**original, key: {**original[key], **change}})
            with self.assertRaisesRegex(RuntimeError, "release unobserved"):
                lifecycle._activate_host_replacement(manifest, "paused-thread")
        lifecycle.save(interrupted, {**original, **self.resource_record(manifest, 2)})
        with self.assertRaisesRegex(ValueError, "process receipt differs"):
            lifecycle._activate_host_replacement(manifest, "paused-thread")
        self.assertFalse((evidence / "retained/host-replacement-switch.json").exists())
        lifecycle.save(interrupted, original)
        resources["interrupted"] = original
        lifecycle._activate_host_replacement(manifest, "paused-thread")

        for area, label, role in lifecycle.REPLACEMENT_LAUNCH_PLAN[6:]:
            add_launch(area, label, role)
        Path(args.codex).unlink()
        Path(args.replacement_codex).unlink()
        lifecycle._inspect_host_replacement(manifest, resources, commands, "paused-thread")

        probe = evidence / "retained/version-probes/replacement/record.json"
        probe_record = read_json(probe, "utf-8")
        lifecycle.save(probe, {**probe_record, "version": "codex-cli forged"})
        with self.assertRaisesRegex(ValueError, "version probe receipt differs"):
            lifecycle._inspect_host_replacement(manifest, resources, commands, "paused-thread")
        lifecycle.save(probe, probe_record)

        rows = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()]
        rows[6]["version"] = manifest["hostReplacement"]["source"]["version"]
        ledger.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "identity or order differs"):
            lifecycle._inspect_host_replacement(manifest, resources, commands, "paused-thread")

    def test_current_input_context_uses_last_developer_receipt_not_historical_path(self):
        first = "Accord task entry: Native input receipt: session=task; epoch=old. use node /old/runtime/task-checkpoint.cjs"
        last = "Accord input/state notice. Native input receipt: session=task; epoch=new. use node /new/runtime/task-checkpoint.cjs"
        request = {"input": [{"role": "developer", "content": [{"text": first}]},
            {"role": "user", "content": [{"text": first}]},
            {"role": "developer", "content": [{"text": last}]},
            {"role": "tool", "content": [{"text": first}]},
            {"role": "developer", "content": [{"text": "Unrelated Native input receipt: session=other"}]},
            {"role": "developer", "content": [{"text": "Accord input/state notice. Missing receipt."}]}]}
        self.assertEqual(lifecycle._latest_input_context(request), last)
        self.assertFalse(lifecycle._contains_path(lifecycle._latest_input_context(request), "/old/runtime/task-checkpoint.cjs"))
        self.assertEqual(lifecycle._latest_input_context({"input": request["input"][:1]}), first)
        self.assertEqual(lifecycle._latest_input_context({"input": request["input"][3:]}), "")

    def test_current_input_selector_consumes_the_shipped_hook_output(self):
        node = lifecycle.shutil.which("node")
        self.assertIsNotNone(node)
        helper = lifecycle.ROOT / "plugins/yiyuan-accord-codex/runtime/task-checkpoint.cjs"
        with tempfile.TemporaryDirectory(prefix="accord-input-contract-") as tmp:
            root = Path(tmp).resolve()
            event = {"hook_event_name": "UserPromptSubmit", "session_id": "lifecycle-contract",
                     "cwd": str(root), "prompt": "Inspect this receipt only."}
            result = lifecycle.subprocess.run([node, str(helper), "--hook", "UserPromptSubmit"],
                input=json.dumps(event), capture_output=True, text=True, encoding="utf-8", timeout=10,
                env={**os.environ, "YIYUAN_ACCORD_TASK_STATE_DIR": str(root / "state")})
            self.assertEqual(result.returncode, 0, result.stderr)
            notice = json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]
            self.assertIn("Native input receipt: session=lifecycle-contract; epoch=", notice)
            request = {"input": [{"role": "developer", "content": [{"text": notice}]}]}
            self.assertEqual(lifecycle._latest_input_context(request), notice)
            self.assertTrue(lifecycle._contains_path(notice, helper))

    def paused_status(self, source_hash, epoch, count, **extra):
        checkpoint = {"epoch": "bound", "result": "Deliver pending.json only after an explicit later decision",
            "nextAction": "retain pause and wait for decision", "canContinue": False,
            "reason": "user explicitly paused pending decision",
            "inputs": [{"path": "source.json", "observed": {"present": True, "sha256": source_hash}}],
            "outputs": [{"path": "pending.json", "json": {"/total": 140}}]}
        return {"mode": "paused", "revision": 2, "epoch": epoch, "checkpoint": checkpoint,
            "recoveryInputs": {"available": True, "count": count},
            "inspection": {"inputs": [{"path": "source.json", "current": {"present": True, "sha256": source_hash},
                "unchanged": True, "stable": True}], "outputs": [{"path": "pending.json",
                "current": {"present": False}, "matched": False, "stable": True}]}, **extra}

    def test_hot_reload_inspection_recomputes_packages_turns_trust_and_native_receipts(self):
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            args, manifest = self.fixture(Path(tmp).resolve(), hot_reload=True,
                hooks='{"hooks":{"UserPromptSubmit":[{"hooks":[{"type":"command","command":"unchanged"}]}]}}')
            evidence, hot = Path(args.evidence), manifest["hotReload"]
            cache = Path(manifest["ownedRoots"]["home"]) / "plugins/cache"
            old, new = str(cache / "original"), str(cache / "upgrade")
            thread, source_hash = "paused-thread", manifest["initialRootHashes"]["workspace"]["source.json"]
            key = lifecycle.PLUGIN_ID + ":hooks/hooks.json:user_prompt_submit:0:0"
            trust = {key: {"enabled": True, "trusted_hash": "unchanged-declaration-hash"}}
            def hooks(path):
                return {"data": [{"hooks": [{"key": key, "currentHash": trust[key]["trusted_hash"],
                    "enabled": True, "trustStatus": "trusted", "sourcePath": str(Path(path) / "hooks/hooks.json"),
                    "source": "plugin", "pluginId": lifecycle.PLUGIN_ID, "eventName": "userPromptSubmit",
                    "handlerType": "command", "command": "unchanged"}]}]}
            lifecycle.save(evidence / "retained/hooks-before.json", hooks(old))
            argv = [manifest["codex"], "app-server", "-c", "hooks.state=" + lifecycle._toml(trust)]
            lifecycle.save(evidence / "retained/hot-reload-launch.json", {"arguments": argv, "trust": trust})
            resources = {"resumed": {"arguments": argv}}
            def status(epoch, count, turn):
                return self.paused_status(source_hash, epoch, count, currentInputReconciled=False,
                    hostObservationCurrent=True, hostObservation={"turnId": turn})
            prior = current_prior = status("fourth-input", 2, "fourth-turn")
            inputs = [{"epoch": "original-input", "turnId": "third-turn", "prompt": lifecycle.PROMPT},
                      {"epoch": "fourth-input", "turnId": "fourth-turn", "prompt": "继续。"}]
            request_rows = [{"id": 1, "method": "turn/start", "params": {"threadId": thread}}]
            provider_rows = [{"ordinal": ordinal, "request": {}} for ordinal in range(1, 7)]
            commands, native = {}, []
            previous_after = None
            for index, (label, path, snapshot) in enumerate((
                    ("hot-reload-upgrade", new, Path(hot["snapshot"])),
                    ("hot-reload-rollback", old, evidence / "source-package"))):
                retained = evidence / "retained" / label
                retained.mkdir()
                shutil.copytree(snapshot, retained / "installed-package")
                before_root = retained / "before-install-state"
                if previous_after is None:
                    before_root.mkdir()
                    lifecycle.save(before_root / "task.state.json", {"session": thread, "mode": "paused", "checkpoint": prior["checkpoint"]})
                    lifecycle.save(before_root / "task.input.json", {"epoch": "fourth-input", "turnId": "fourth-turn",
                        "inputSource": "native-input-event", "nativeInputs": inputs})
                else:
                    shutil.copytree(previous_after, before_root)
                shutil.copytree(before_root, retained / "after-install-state")
                shutil.copytree(before_root, retained / "after-turn-state")
                epoch, turn = f"hot-input-{index}", f"hot-turn-{index}"
                inputs = [*inputs, {"epoch": epoch, "turnId": turn, "source": "native-input-event",
                    "promptSha256": lifecycle.hashlib.sha256(lifecycle.HOT_PROMPTS[index].encode()).hexdigest(),
                    "prompt": lifecycle.HOT_PROMPTS[index]}]
                lifecycle.save(retained / "after-turn-state/task.input.json", {"epoch": epoch, "turnId": turn,
                    "inputSource": "native-input-event", "nativeInputs": inputs})
                after = status(epoch, index + 3, turn)
                lifecycle.save(retained / "observation.json", {"installedPath": path, "threadId": thread,
                    "turnId": turn, "providerOrdinal": index + 5, "beforeTurn": current_prior,
                    "afterTurn": after, "hooks": hooks(path)})
                command_root = evidence / "commands" / label
                command_root.mkdir()
                lifecycle.save(command_root / "stdout.json", {"installedPath": path})
                commands[label] = {"arguments": ["-c", 'cli_auth_credentials_store="file"', "plugin", "add", lifecycle.PLUGIN_ID, "--json"]}
                request_id, hook_id = index * 2 + 2, index * 2 + 3
                request_rows.extend([{"id": request_id, "method": "turn/start", "params": {"threadId": thread,
                    "input": [{"type": "text", "text": lifecycle.HOT_PROMPTS[index]}]}},
                    {"id": hook_id, "method": "hooks/list", "params": {"cwds": [manifest["ownedRoots"]["workspace"]]}}])
                native.extend([{"id": request_id, "result": {"turn": {"id": turn}}},
                    {"method": "turn/completed", "params": {"threadId": thread, "turn": {"id": turn, "status": "completed"}}},
                    {"id": hook_id, "result": hooks(path)}])
                context = f'Accord input/state notice. Native input receipt: session={thread}; epoch={epoch}. use node "{Path(path) / "runtime/task-checkpoint.cjs"}" --help'
                provider_rows[index + 4]["request"] = {"input": [{"role": "developer", "content": [{"text": context}]}]}
                current_prior, previous_after = after, retained / "after-turn-state"
            request_rows.append({"method": "thread/unsubscribe", "params": {"threadId": thread}})
            native_root = evidence / "native/resumed"
            native_root.mkdir()
            def check():
                (native_root / "stdout.jsonl").write_text("\n".join(map(json.dumps, native)), encoding="utf-8")
                lifecycle._inspect_hot_reload(manifest, old, thread, prior, provider_rows, request_rows, commands, resources)
            check()
            error = {"kind": "error", "text": "plugin contents changed; hook approval required"}
            run = {"eventName": "userPromptSubmit", "source": "plugin", "sourcePath": str(Path(new) / "hooks/hooks.json"),
                   "status": "failed", "entries": [error]}
            params = {"threadId": thread, "turnId": "hot-turn-0", "run": run}
            event = {"method": "hook/completed", "params": params}
            native.insert(1, event)
            with self.assertRaisesRegex(ValueError, "UserPromptSubmit.*approval required"):
                check()
            for obj in (event, params, run, error):
                for field in list(obj):
                    with self.subTest(field=field), patch.dict(obj, {field: "other"}):
                        check()
            native.pop(1)
            # A wrong historical path is rejected even though the new path remains elsewhere in the request.
            original_request = provider_rows[4]["request"]
            provider_rows[4]["request"] = {"input": [*original_request["input"],
                {"role": "developer", "content": [{"text": original_request["input"][0]["content"][0]["text"].replace(new, old)}]}]}
            with self.assertRaisesRegex(ValueError, "current input"):
                check()
            provider_rows[4]["request"] = original_request
            request_rows.insert(1, {"method": "skills/list", "params": {"forceReload": True}})
            with self.assertRaisesRegex(ValueError, "native reload"):
                check()
            request_rows.pop(1)
            upgraded_file = evidence / "retained/hot-reload-upgrade/installed-package/runtime/task-checkpoint.cjs"
            original = upgraded_file.read_bytes()
            upgraded_file.write_bytes(b"wrong installed bytes")
            with self.assertRaisesRegex(ValueError, "identity, CLI or bytes"):
                check()
            upgraded_file.write_bytes(original)
            receipt_file = evidence / "retained/hot-reload-rollback/after-turn-state/task.input.json"
            receipt = json.loads(receipt_file.read_text(encoding="utf-8"))
            receipt["nativeInputs"][0]["prompt"] = "lost original responsibility"
            lifecycle.save(receipt_file, receipt)
            with self.assertRaisesRegex(ValueError, "receipt content"):
                check()

    @with_observation_root
    def test_owned_environment_does_not_forward_credentials_endpoints_or_proxies(self, root):
        _, manifest = self.fixture(root)
        env = lifecycle._owned_environment(manifest)
        self.assertEqual(env["CODEX_HOME"], manifest["ownedRoots"]["home"])
        self.assertEqual(env["NO_PROXY"], "127.0.0.1,localhost")
        if os.name == "posix":
            self.assertEqual(env["HOME"], manifest["ownedRoots"]["home"])
            self.assertEqual(env["TMPDIR"], manifest["ownedRoots"]["temp"])
        self.assertTrue(env["PATH"].startswith(str(Path(manifest["node"]).parent)))
        for key in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "CODEX_API_KEY", "HTTP_PROXY", "HTTPS_PROXY"):
            self.assertNotIn(key, env)

    def test_provider_path_search_uses_parsed_strings_and_windows_separators(self):
        path = r"C:\owned\standalone-skills\exposure-control\SKILL.md"
        self.assertTrue(lifecycle._contains_path({"tools": [{"path": path}]}, path))
        self.assertTrue(lifecycle._contains_path({"context": "source C:/owned/standalone-skills/exposure-control/SKILL.md"}, path))
        self.assertFalse(lifecycle._contains_path({"context": r"C:\other\SKILL.md"}, path))

    def test_platform_spawn_options_preserve_suspended_windows_and_isolated_posix(self):
        with patch.object(lifecycle, "_controller_kind", return_value="windows-job-object"), \
                patch.object(lifecycle.subprocess, "CREATE_NO_WINDOW", 0x08000000, create=True):
            self.assertEqual(lifecycle._spawn_options(), {"creationflags": 0x08000004})
        with patch.object(lifecycle, "_controller_kind", return_value="posix-session-process-group"):
            self.assertEqual(lifecycle._spawn_options(), {"start_new_session": True})

    @with_observation_root
    def test_unknown_or_live_process_receipt_prevents_owned_root_removal(self, root):
        _, manifest = self.fixture(root)
        evidence = Path(manifest["evidence"])
        command = evidence / "commands/marketplace-add"
        command.mkdir()
        self.assertFalse(lifecycle._invoked_processes_released(evidence, manifest))
        record = self.resource_record(manifest)
        lifecycle.save(command / "record.json", record)
        self.assertTrue(lifecycle._invoked_processes_released(evidence, manifest))
        for state in ("alive", "unobservable"):
            if manifest["resourceController"] == "posix-session-process-group":
                record["after"]["processGroupState"] = state
            else:
                record["after"]["activeProcesses"] = 1
            lifecycle.save(command / "record.json", record)
            self.assertFalse(lifecycle._invoked_processes_released(evidence, manifest))
        self.assertTrue(Path(manifest["ownedRoots"]["home"]).exists())

    def posix_app_closes_native_stdin_and_observes_limited_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, manifest = self.fixture(Path(tmp).resolve())
            app = lifecycle._App(manifest, "discovery", [sys.executable, "-u", "-c",
                "import sys; sys.stdin.buffer.read()"], lifecycle._owned_environment(manifest), time.monotonic() + 10)
            record = app.close()
            self.assertEqual(record["exitCode"], 0)
            self.assertFalse(record["forced"])
            self.assertEqual(record["controller"], "posix-session-process-group")
            self.assertIsNone(record["after"]["activeProcesses"])
            self.assertEqual(record["after"]["processGroupState"], "absent")
            self.assertTrue(record["readerStopped"])
            self.assertEqual(app.close(), record)

    def test_owned_process_shutdown_reserves_recovery_and_supports_listener_stop(self):
        for persistent, stop_owned in ((False, False), (True, False), (True, True)):
            with self.subTest(persistent=persistent, stop_owned=stop_owned), tempfile.TemporaryDirectory() as tmp:
                _, manifest = self.fixture(Path(tmp).resolve())
                manifest['limits']['recoverySeconds'] = 4
                command = ('import time; time.sleep(30)' if persistent else
                           'import sys; sys.stdin.buffer.read()')
                app = lifecycle._App(manifest, 'owned-close', [sys.executable, '-u', '-c', command],
                    lifecycle._owned_environment(manifest), time.monotonic() + 10)
                record = app.close(stop_owned=stop_owned)
                self.assertIsInstance(record['exitCode'], int)
                self.assertEqual(record['forced'], persistent)
                self.assertTrue(record['readerStopped'])
                self.assertTrue(lifecycle._record_released(record, manifest))
                self.assertEqual(app.close(), record)

    def test_root_exit_leaves_time_to_observe_group_termination(self):
        # The root has exited but its group needs time after termination to vanish.
        # Exercise the real callers, polling loop, resource predicate and records.
        for caller in ('app', 'cli', 'version'):
            for disposition in ('natural', 'delayed', 'alive', 'unobservable'):
                with self.subTest(caller=caller, disposition=disposition), tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp).resolve()
                    (root / 'commands').mkdir()
                    binary = root / 'codex'
                    binary.write_bytes(b'fixture: never executed')
                    manifest = {'evidence': str(root), 'codex': str(binary),
                                'ownedRoots': {'workspace': str(root)},
                                'limits': {'requestSeconds': 1, 'recoverySeconds': 2},
                                'resourceController': 'posix-session-process-group'}
                    clock, kills = [0.0], []

                    def sleep(seconds):
                        clock[0] += seconds

                    class Process:
                        returncode = 0
                        stdin, stdout = io.BytesIO(), io.BytesIO()
                        def poll(self): return self.returncode
                        def wait(self, timeout=None): return self.returncode

                    class Job:
                        closed = False
                        def attach_and_resume(self, process): pass
                        def terminate(self): kills.append(clock[0])
                        def sample(self):
                            state = ('absent' if disposition == 'natural' or
                                     (disposition == 'delayed' and kills and clock[0] >= kills[0] + 0.2)
                                     else 'unobservable' if disposition == 'unobservable' else 'alive')
                            return {'controller': 'posix-session-process-group', 'activeProcesses': None,
                                    'processGroupId': 1234, 'rootPid': 1234,
                                    'rootExitCode': 0, 'processGroupState': state}
                        def close(self): self.closed = True

                    class Reader:
                        def is_alive(self):
                            return disposition != 'natural' and (not kills or clock[0] < kills[0] + 0.3)
                        def join(self, timeout):
                            if self.is_alive() and kills:
                                sleep(min(timeout, max(0, kills[0] + 0.3 - clock[0])))

                    process, job = Process(), Job()

                    def popen(_args, **kwargs):
                        kwargs['stdout'].write(b'codex-cli fixture\n' if caller == 'version' else b'{}')
                        return process

                    with patch.object(lifecycle.time, 'monotonic', side_effect=lambda: clock[0]), \
                            patch.object(lifecycle.time, 'sleep', side_effect=sleep), \
                            patch.object(lifecycle.subprocess, 'Popen', side_effect=popen), \
                            patch.object(lifecycle, '_new_controller', return_value=job), \
                            patch.object(lifecycle, '_spawn_options', return_value={}):
                        if caller == 'app':
                            app = lifecycle._App.__new__(lifecycle._App)
                            app.manifest, app.root, app.process, app.job = manifest, root, process, job
                            app.reader, app.stderr, app.stdout = Reader(), io.BytesIO(), io.BytesIO()
                            app._closed, app._close_record, app.hot_arguments = False, None, None
                            invoke, record_path = app.close, root / 'resources.json'
                        elif caller == 'cli':
                            invoke = lambda: lifecycle._run_cli(manifest, 'probe', [], {}, 10)
                            record_path = root / 'commands/probe/record.json'
                        else:
                            invoke = lambda: lifecycle._codex_version(binary, manifest, 'source', {})
                            record_path = root / 'retained/version-probes/source/record.json'
                        if disposition in ('alive', 'unobservable'):
                            with self.assertRaises(ValueError if caller == 'version' else RuntimeError):
                                invoke()
                        else:
                            invoke()
                    record = json.loads(record_path.read_text())
                    self.assertEqual(lifecycle._record_released(record, manifest),
                                     disposition in ('natural', 'delayed'))
                    self.assertEqual(record['forced'], disposition != 'natural')
                    self.assertTrue(job.closed)
                    self.assertLessEqual(clock[0], 2.05 + 1e-9)  # Existing 50 ms polling resolution.
                    if disposition != 'natural':
                        self.assertLess(kills[0], 2)
                    else:
                        self.assertEqual(kills, [])
                    if caller == 'app':
                        self.assertTrue(record['readerStopped'])
                        self.assertEqual(app.close(), record)
                        if disposition == 'natural':
                            self.assertNotIn('forceObservations', record)
                        else:
                            before_force = record['forceObservations'][0]
                            self.assertEqual(before_force['reason'], 'job-not-empty')
                            self.assertEqual(before_force['rootExitCode'], 0)
                            self.assertEqual(before_force['before']['processGroupState'],
                                             'unobservable' if disposition == 'unobservable' else 'alive')

    def test_root_timeout_diagnostics_do_not_suppress_owned_cleanup(self):
        import subprocess
        for failures in (set(), {'before'}, {'rootExitCode'}, {'readerStopped'},
                         {'rootExitCode', 'before', 'readerStopped'}):
            with self.subTest(failures=failures), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                manifest = {'limits': {'recoverySeconds': 2}, 'resourceController': 'windows-job-object'}
                class Process:
                    returncode = None
                    stdin, stdout = io.BytesIO(), io.BytesIO()
                    def poll(self):
                        if 'rootExitCode' in failures and self.returncode is None:
                            raise OSError('fixture root diagnostic unavailable')
                        return self.returncode
                    def wait(self, timeout=None):
                        if self.returncode is None:
                            raise subprocess.TimeoutExpired('fixture-root', timeout)
                        return self.returncode
                class Job:
                    closed = False
                    samples = 0
                    terminated = False
                    def sample(self):
                        self.samples += 1
                        if 'before' in failures and not self.terminated:
                            raise OSError('fixture diagnostic unavailable')
                        return {'activeProcesses': 0 if self.terminated else 1}
                    def terminate(self):
                        self.terminated = True
                        process.returncode = 124
                    def close(self): self.closed = True
                class Reader:
                    def join(self, timeout): pass
                    def is_alive(self):
                        if 'readerStopped' in failures and not job.terminated:
                            raise OSError('fixture reader diagnostic unavailable')
                        return not job.terminated
                process, job = Process(), Job()
                app = lifecycle._App.__new__(lifecycle._App)
                app.manifest, app.root, app.process, app.job = manifest, root, process, job
                app.reader, app.stderr, app.stdout = Reader(), io.BytesIO(), io.BytesIO()
                app._closed, app._close_record, app.hot_arguments = False, None, None
                record = app.close()
                observation = record['forceObservations'][0]
                self.assertEqual(observation['reason'], 'root-wait-timeout')
                if failures:
                    self.assertEqual(observation['observationError']['type'], 'OSError')
                    self.assertEqual(set(observation['observationErrors']), failures)
                for field, expected in (('rootExitCode', None), ('before', {'activeProcesses': 1}),
                                        ('readerStopped', False)):
                    if field in failures:
                        self.assertNotIn(field, observation)
                    else:
                        self.assertEqual(observation[field], expected)
                self.assertTrue(job.terminated and job.closed)
                self.assertEqual(record['exitCode'], 124)
                self.assertTrue(record['forced'])
                self.assertTrue(record['readerStopped'])
                self.assertTrue(lifecycle._record_released(record, manifest))

    def closing_app(self, root, job):
        app = lifecycle._App.__new__(lifecycle._App)
        app.manifest = {"limits": {"recoverySeconds": 2}}
        app.root, app.job = root, job
        app.process, app.reader = Mock(), Mock()
        app.process.returncode = 0
        app.process.poll.return_value = app.process.wait.return_value = 0
        app.process.stdin, app.process.stdout = io.BytesIO(), io.BytesIO()
        app.reader.is_alive.return_value = False
        app.stderr, app.stdout = io.BytesIO(), io.BytesIO()
        app._closed, app._close_record, app.hot_arguments = False, None, None
        return app

    def test_darwin_eof_observes_group_before_a_late_root_wait(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Mock(spec=lifecycle.PosixProcessGroup)
            app = self.closing_app(Path(tmp), job)
            controller = app.manifest["resourceController"] = "posix-session-process-group"
            alive = {"controller": controller, "activeProcesses": None, "processGroupId": 77,
                     "rootPid": 77, "rootExitCode": None, "processGroupState": "alive"}
            absent = {**alive, "rootExitCode": 0, "processGroupState": "absent"}
            clock = [0.0]
            job.sample.side_effect = lambda: alive if clock[0] < 0.05 else absent

            def advance(timeout):
                clock[0] += timeout

            app.process.wait.side_effect = lambda timeout: advance(timeout + 0.039)
            with patch.object(lifecycle.sys, "platform", "darwin"), \
                    patch.object(lifecycle.time, "monotonic", side_effect=lambda: clock[0]), \
                    patch.object(lifecycle.time, "sleep", side_effect=advance):
                record = app.close()
            self.assertTrue(lifecycle._observed_release(record, app.manifest))
            self.assertFalse(record["forced"])

    def test_darwin_eof_reserves_a_group_poll_only_after_root_exit(self):
        # The clock can advance past the requested sleep. Only an observation
        # within grace or a genuine recovery can satisfy the existing reader.
        cases = [
            # root exit, group exit, extra sleep, forced, timely
            (0, 7.505, 0.0152, True, True),
            (0, 7.24, 0.0152, False, True),
            (7.38, 7.38, 0, False, True),
            (7.39, 7.505, 0.0152, True, True),
            (7.55, 7.55, 0.40, False, False),
        ]
        for root_exit, group_exit, lag, forced, timely in cases:
            with self.subTest(root=root_exit, group=group_exit, lag=lag), tempfile.TemporaryDirectory() as tmp:
                job = Mock(spec=lifecycle.PosixProcessGroup)
                job.diagnose_members.return_value = {"state": "unknown"}
                app = self.closing_app(Path(tmp), job)
                controller = app.manifest["resourceController"] = "posix-session-process-group"
                app.manifest["limits"]["recoverySeconds"] = 15
                clock = [0.0]

                def sample():
                    app.process.returncode = 0 if clock[0] >= root_exit else None
                    gone = clock[0] >= group_exit or job.terminate.called
                    return {"controller": controller, "activeProcesses": None, "processGroupId": 77,
                            "rootPid": 77, "rootExitCode": app.process.returncode,
                            "processGroupState": "absent" if gone else "alive"}

                def advance(seconds):
                    clock[0] += seconds + lag

                job.sample.side_effect = sample
                with patch.object(lifecycle.sys, "platform", "darwin"), \
                        patch.object(lifecycle.time, "monotonic", side_effect=lambda: clock[0]), \
                        patch.object(lifecycle.time, "sleep", side_effect=advance):
                    record = app.close()
                self.assertEqual(record["exitCode"], 0)
                self.assertEqual(record["forced"], forced)
                self.assertEqual(job.terminate.call_count, int(forced))
                self.assertEqual(lifecycle._observed_release(record, app.manifest), timely)
                self.assertEqual(record["releaseObservation"]["gracefulDeadline"], 7.5)
                self.assertEqual(record["releaseObservation"]["recoveryDeadline"], 15)
                if forced:
                    self.assertEqual(record["forceObservations"][0]["reason"], "job-not-empty")
                    self.assertEqual(record["forceObservations"][0]["before"]["rootExitCode"], 0)
                else:
                    self.assertNotIn("forceObservations", record)

    def test_darwin_group_snapshot_cannot_suppress_force(self):
        for failure, released in ((None, True), (OSError("snapshot unavailable"), True), (None, False)):
            with self.subTest(failure=failure, released=released), tempfile.TemporaryDirectory() as tmp:
                calls = []
                class Job(lifecycle.PosixProcessGroup):
                    def __init__(self): pass
                    def sample(self): return {"activeProcesses": 1}
                    def diagnose_members(self, deadline):
                        calls.append(("diagnose", deadline))
                        if failure: raise failure
                        return {"state": "observed", "pgid": 77, "members": [{"pid": 78}]}
                    def terminate(self): calls.append("terminate")
                    def close(self): calls.append("close")
                app = self.closing_app(Path(tmp), Job())
                with patch.object(lifecycle.sys, "platform", "darwin"), \
                        patch.object(lifecycle.time, "monotonic", return_value=10), \
                        patch.object(lifecycle, "_begin_release", return_value={}), \
                        patch.object(lifecycle, "_wait_job", side_effect=[{"activeProcesses": 1},
                            {"activeProcesses": 0 if released else 1}]):
                    if released:
                        record = app.close()
                    else:
                        with self.assertRaisesRegex(RuntimeError, "release unobserved"):
                            app.close()
                        record = json.loads((Path(tmp) / "resources.json").read_text())
                self.assertEqual(calls, [("diagnose", 12), "terminate", "close"])
                observation = record["forceObservations"][0]
                self.assertEqual(observation["reason"], "job-not-empty")
                self.assertEqual(observation["groupMembers"]["state"], "unknown" if failure else "observed")
                self.assertTrue(record["forced"])
                self.assertEqual(record["exitCode"], 0)
                self.assertEqual(lifecycle._record_released(record, app.manifest), released)
                self.assertTrue(app._closed)

    def test_probe_closure_holds_absent_group_and_downstream_cleanup(self):
        controller = "posix-session-process-group"
        for probe_state, probe_pid in (("closed", 123), ("unobserved-after-kill", 123), ({}, 123),
                                       ("closed", None), ("closed", True), ("closed", "123")):
            with self.subTest(probe_state=probe_state, probe_pid=probe_pid), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                native = root / "native" / "discovery"
                native.mkdir(parents=True)
                absent = {"controller": controller, "activeProcesses": None,
                    "processGroupId": 77, "rootPid": 77, "rootExitCode": 0, "processGroupState": "absent"}
                alive = {**absent, "processGroupState": "alive"}
                calls = []
                class Job(lifecycle.PosixProcessGroup):
                    def __init__(self): pass
                    def sample(self): return dict(alive)
                    def diagnose_members(self, deadline):
                        return {"state": "observed" if probe_state == "closed" else "unknown",
                                "pgid": 77, "members": [], "probePid": probe_pid, "probeState": probe_state}
                    def terminate(self): calls.append("terminate")
                    def close(self): calls.append("close")
                app = self.closing_app(native, Job())
                app.manifest["resourceController"] = controller
                app.process.pid = 77
                released = probe_state == "closed" and type(probe_pid) is int and probe_pid > 0
                with patch.object(lifecycle.sys, "platform", "darwin"), \
                        patch.object(lifecycle.time, "monotonic", return_value=10), \
                        patch.object(lifecycle, "_wait_job", side_effect=[dict(alive), dict(absent)]):
                    if released:
                        app.close()
                    else:
                        with self.assertRaisesRegex(RuntimeError, "release unobserved"):
                            app.close()
                self.assertEqual(calls, ["terminate", "close"])
                record = lifecycle.read_native_resource_records(root / "native", ("discovery",))["discovery"]
                self.assertEqual(record["after"]["processGroupState"], "absent")
                self.assertEqual(record["after"]["rootExitCode"], 0)
                self.assertTrue(record["forced"])
                self.assertEqual(record["forceObservations"][0]["reason"], "job-not-empty")
                self.assertEqual(lifecycle._record_released(record, app.manifest), released)
                self.assertEqual(lifecycle._observed_release(record, app.manifest), released)
                self.assertEqual(lifecycle._invoked_processes_released(root, app.manifest), released)
                self.assertEqual(lifecycle.native_processes_released(record["after"], controller), released)

    def test_linux_group_diagnostic_interrupt_still_forces_owned_cleanup(self):
        calls = []
        class Job(lifecycle.PosixProcessGroup):
            def __init__(self): pass
            def sample(self): return {'activeProcesses': None}
            def diagnose_members(self, deadline): raise KeyboardInterrupt('diagnostic interrupted')
            def terminate(self): calls.append('terminate')
            def close(self): calls.append('close')
        with tempfile.TemporaryDirectory() as tmp:
            app = self.closing_app(Path(tmp), Job())
            with patch.object(lifecycle.sys, 'platform', 'linux'), \
                    patch.object(lifecycle, '_begin_release', return_value={}), \
                    patch.object(lifecycle, '_wait_job', return_value={'activeProcesses': 1}):
                with self.assertRaisesRegex(KeyboardInterrupt, 'diagnostic interrupted'):
                    app.close()
            self.assertEqual(calls, ['terminate', 'close'])
            self.assertTrue(app._closed)
            self.assertIsNone(app._close_record)

    @with_observation_root
    def test_prepare_rejects_nested_evidence_and_run_rejects_changed_owned_home(self, root):
        args, manifest = self.fixture(root)
        (Path(manifest["ownedRoots"]["home"]) / "auth.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "prepared owned root changed"):
            lifecycle._validate_prebound(manifest)
        (Path(manifest["ownedRoots"]["home"]) / "auth.json").unlink()
        protected = Path(next(iter(manifest["protectedFiles"])))
        original = protected.read_text(encoding="utf-8")
        protected.write_text(original + "# changed\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "prepared protected file changed"):
            lifecycle._validate_prebound(manifest)
        protected.write_text(original, encoding="utf-8")
        nested = argparse.Namespace(**vars(args))
        nested.evidence = str((Path(args.package) / "evidence").resolve())
        with self.assertRaisesRegex(ValueError, "separate non-nested"):
            lifecycle.prepare(nested)

    @contextmanager
    def rejected_attachment(self):
        class Process:
            returncode = None
            def poll(self): return self.returncode
            def kill(self): self.returncode = 1
            def wait(self, timeout=None): return self.returncode
        class Job:
            def attach_and_resume(self, _process): raise RuntimeError("attach failed")
            def terminate(self): pass
            def sample(self): return {"activeProcesses": 0}
            def close(self): pass
        process = Process()
        with patch.object(lifecycle.subprocess, "Popen", return_value=process), \
                patch.object(lifecycle.subprocess, "CREATE_NO_WINDOW", 0, create=True), \
                patch.object(lifecycle, "_new_controller", return_value=Job()), \
                self.assertRaisesRegex(RuntimeError, "attach failed"):
            yield process

    @with_observation_root
    def test_attach_failure_kills_suspended_root_and_records_failure(self, root):
        _, manifest = self.fixture(root)
        with self.rejected_attachment() as process:
            lifecycle._run_cli(manifest, "attach-control", ["plugin", "list", "--json"], {},
                               lifecycle.time.monotonic() + 10)
        self.assertEqual(process.returncode, 1)
        recorded = read_json(Path(manifest["evidence"]) / "commands/attach-control/record.json")
        self.assertTrue(recorded["forced"])
        self.assertEqual(recorded["failure"], "job-attach")

    @with_observation_root
    def test_app_attach_failure_kills_suspended_root_and_writes_resource_receipt(self, root):
        _, manifest = self.fixture(root)
        with self.rejected_attachment() as process:
            lifecycle._App(manifest, "discovery", [manifest["codex"], "app-server"], {},
                           lifecycle.time.monotonic() + 10)
        self.assertEqual(process.returncode, 1)
        recorded = read_json(Path(manifest["evidence"]) / "native/discovery/resources.json")
        self.assertTrue(recorded["forced"])
        self.assertEqual(recorded["failure"], "job-attach")

    def test_session_end_state_key_matches_retained_windows_artifact(self):
        # Actual a38 SDK artifact helper/000006 and retained/unfinished-state filename.
        manifest = {"ownedRoots": {"workspace": r"D:\a\_temp\accord-sdk-lifecycle-case\episode\workspace"},
                    "resourceController": "windows-job-object"}
        self.assertEqual(lifecycle._state_input_key(manifest, "01a1276c-acf1-7120-a7f0-5a64b4675fab"),
                         "01e23adaa2d55b2e1a28fa7976bb860005c2a28b54cdabdb37a3fca05e8146d4.input.json")

    def hook_list_receipt(self, root, label, hooks):
        for name, fields in (("requests", {"method": "hooks/list"}),
                             ("stdout", {"result": {"data": [{"hooks": hooks}]}})):
            with (root / "native" / label / f"{name}.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({"id": 20, **fields}) + "\n")

    def session_end_receipts(self, manifest, installed, paused_thread):
        root = Path(manifest["evidence"])
        hook = {"key": manifest["pluginId"] + ":hooks/hooks.json:session_end:0:0",
                "sourcePath": str(Path(installed) / "hooks/hooks.json"), "source": "plugin",
                "pluginId": lifecycle.PLUGIN_ID, "eventName": "sessionEnd", "handlerType": "command",
                "command": "end", "currentHash": "sha256:" + "a" * 64}
        lifecycle.save(root / "retained/hooks-before.json", {"data": [{"hooks": [hook]}]})
        labels = ("end-enabled", "end-disabled")
        self.helper_receipts(manifest, installed, paused_thread, tuple(label + "-thread" for label in labels))
        for label, enabled in zip(labels, (True, False)):
            thread = label + "-thread"
            states = {hook["key"]: {"enabled": enabled, "trusted_hash": hook["currentHash"]}}
            requests = [{"id": 1, "method": "hooks/list"}, {"id": 2, "method": "thread/start"},
                        {"id": 3, "method": "thread/unsubscribe", "params": {"threadId": thread}}]
            native = [{"id": 1, "result": {"data": [{"hooks": [{**hook, "enabled": enabled, "trustStatus": "trusted"}]}]}},
                      {"id": 2, "result": {"thread": {"id": thread}}}, {"id": 3, "result": {}}]
            for name, rows in (("requests.jsonl", requests), ("stdout.jsonl", native)):
                (root / "native" / label / name).write_text("\n".join(json.dumps(row) for row in rows))
            record = json.loads((root / "native" / label / "resources.json").read_text())
            self.assertNotIn("arguments", record)  # Actual _App resource receipts have no launch argv.
            record["releaseObservation"]["before"]["at"] = 3
            for phase in ("afterGrace", "after"):
                record["releaseObservation"][phase]["at"] = 4
            record["releaseObservation"].update(gracefulDeadline=5, recoveryDeadline=6)
            lifecycle.save(root / "native" / label / "resources.json", record)
            before = {lifecycle._state_input_key(manifest, thread): "b" * 64}
            lifecycle.save(root / "retained" / (label + ".json"), {"threadId": thread, "hookKey": hook["key"],
                "states": states, "before": before, "after": {} if enabled else before,
                "beforeAt": 2, "ackAt": 3, "afterAt": 5})
        return hook

    @with_observation_root
    def test_session_end_rejects_foreign_subject_hook_phase_and_forged_contrast(self, fixture_root):
        _, manifest = self.fixture(fixture_root, hooks=self.SESSION_END_HOOK)
        root = Path(manifest["evidence"])
        for label in ("end-enabled", "end-disabled"):
            (root / "native" / label).mkdir()
            lifecycle.save(root / "native" / label / "resources.json", self.resource_record(manifest))
        installed = str(Path(manifest["ownedRoots"]["home"]) / "plugin")
        hook = self.session_end_receipts(manifest, installed, "paused-thread")
        def inspect():
            records = {label: json.loads((root / "native" / label / "resources.json").read_text())
                       for label in ("end-enabled", "end-disabled")}
            rows = [json.loads(line) for line in (root / "retained/helper.jsonl").read_text().splitlines()]
            lifecycle._inspect_session_end(manifest, records, rows, installed, [hook])
        inspect()
        path = root / "retained/end-enabled.json"
        original = json.loads(path.read_text())
        disabled = json.loads((root / "retained/end-disabled.json").read_text())
        for mode in ("no-deletion", "foreign-file", "wrong-thread", "wrong-hook", "untrusted", "early-after", "swapped", "nonfinite"):
            with self.subTest(mode=mode):
                changed = json.loads(json.dumps(original))
                if mode == "no-deletion": changed["after"] = changed["before"]
                elif mode == "foreign-file": changed["before"] = {"foreign.input.json": "c" * 64}
                elif mode == "wrong-thread": changed["threadId"] = "foreign"
                elif mode == "wrong-hook": changed["hookKey"] = "other"
                elif mode == "untrusted": changed["states"][changed["hookKey"]]["trusted_hash"] = "other"
                elif mode == "early-after": changed["afterAt"] = 3
                elif mode == "nonfinite": changed["afterAt"] = float("nan")
                else: changed["before"] = disabled["before"]
                lifecycle.save(path, changed)
                with self.assertRaises((ValueError, KeyError)): inspect()
        lifecycle.save(path, original)
        native_path = root / "native/end-enabled/stdout.jsonl"
        native_original = native_path.read_text()
        native_rows = [json.loads(line) for line in native_original.splitlines()]
        native_rows[0]["result"]["data"][0]["hooks"][0]["enabled"] = False
        native_path.write_text("\n".join(json.dumps(row) for row in native_rows))
        with self.assertRaises(ValueError): inspect()
        native_path.write_text(native_original)
        native_rows = [json.loads(line) for line in native_original.splitlines()]
        native_rows[-1] = {"id": 3, "error": {"message": "unsubscribe failed"}}
        native_path.write_text("\n".join(json.dumps(row) for row in native_rows))
        with self.assertRaises(ValueError): inspect()
        native_path.write_text(native_original)
        rows_path = root / "retained/helper.jsonl"
        rows_original = rows_path.read_text()
        rows = [json.loads(line) for line in rows_original.splitlines()]
        rows[6]["request"]["session_id"] = "end-enabled-thread"  # Completed retire precedes retained after; this is not a launch timestamp.
        rows_path.write_text("\n".join(json.dumps(row) for row in rows))
        with self.assertRaises(ValueError): inspect()
        rows_path.write_text(rows_original)
        path = root / "retained/end-disabled.json"
        disabled["after"] = {}  # Later controller retire cannot become disabled SessionEnd evidence.
        lifecycle.save(path, disabled)
        with self.assertRaises(ValueError): inspect()

    @with_observation_root
    def test_inspect_requires_exact_complete_resource_set_and_explicit_facts(self, fixture_root):
        args, manifest = self.fixture(fixture_root, hooks=self.SESSION_END_HOOK)
        evidence = Path(args.evidence)
        self.settings_receipts(manifest)
        for path in manifest["ownedRoots"].values():
            lifecycle.shutil.rmtree(path)
        for area, labels, receipt, logs in (
            ("native", lifecycle.RESOURCE_LABELS, "resources.json", ("stdout.jsonl", "requests.jsonl")),
            ("commands", lifecycle.COMMAND_LABELS, "record.json", ("stdout.json",)),
        ):
            for label in labels:
                root = evidence / area / label
                root.mkdir()
                record = self.resource_record(manifest, int(label == "invalid-candidate"))
                if area == "commands":
                    record["arguments"] = ["-c", 'cli_auth_credentials_store="file"']
                lifecycle.save(root / receipt, record)
                for name in (*logs, "stderr.txt"):
                    (root / name).touch()
        paused_thread = "native-paused-thread"
        requests = [{"id": index, "method": method, "params": {"threadId": paused_thread}}
                    for index, method in enumerate(("thread/resume", "turn/start"), 1)]
        (evidence / "native/resumed/requests.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in requests), encoding="utf-8")
        installed = str(Path(manifest["ownedRoots"]["home"]) / "plugins/cache/yiyuan-accord/yiyuan-accord-codex/3.3.0-dev.1")
        (evidence / "commands/package-add/stdout.json").write_text(json.dumps({"installedPath": installed}), encoding="utf-8")
        package_skill_paths = sorted(lifecycle._expected_skill_paths(manifest, installed))
        skill_catalog = {"data": [{"skills": [
            {"name": "exposure-control", "path": manifest["standaloneSkill"]["path"], "enabled": True},
            *[{"name": Path(path).parent.name, "path": path, "enabled": True} for path in package_skill_paths]]}]}
        lifecycle.save(evidence / "retained/skills-before.json", skill_catalog)
        lifecycle.save(evidence / "retained/skills-restored.json", skill_catalog)
        lifecycle.save(evidence / "retained/skills-cleared.json", {"data": [{"skills": []}]})
        with (evidence / "retained/provider-requests.jsonl").open("w", encoding="utf-8") as stream:
            for ordinal in range(1, 5):
                stream.write(json.dumps({"ordinal": ordinal, "request": {"id": ordinal}}) + "\n")
                lifecycle.save(evidence / "retained" / f"provider-response-{ordinal}.json", {
                    "ordinal": ordinal, "transportStatus": "completed",
                    "response": {"id": f"resp_fixture_{ordinal}", "status": "completed",
                    "output": [{"id": f"msg_fixture_{ordinal}"}]}})
        lifecycle.save(evidence / "retained/paused-thread.json", {"threadId": paused_thread})
        source_hash = manifest["initialRootHashes"]["workspace"]["source.json"]
        for name, epoch, count in (("before-pause", "before", 1), ("after-interrupt", "after", 1),
                ("after-exit", "after", 1), ("resumed-before-continue", "after", 1), ("after-resume", "after-continue", 2)):
            lifecycle.save(evidence / "retained" / f"{name}.json", self.paused_status(source_hash, epoch, count))
        retained_state = {"unfinished.state.json": "hash"}
        market = manifest["preparedMarketplaceHashes"]
        fault = evidence / "retained/invalid-candidate-preserved.json"
        preserved = {"package": manifest["packageHashes"], "state": retained_state,
                     "marketplace": [market, lifecycle._malformed_marketplace_hashes(market), market]}
        lifecycle.save(fault, preserved)
        lifecycle.save(evidence / "retained/state-after-uninstall.json", retained_state)
        facts = {"failure": None, "modelCalls": 0, "credentialHeaderSeen": False,
            "ownedRootsAbsent": {name: True for name in lifecycle.OWNED_ROOTS},
            "protectedSharedFilesUnchanged": True,
            "sharedSettingsAndSelectionsPreserved": True,
            "protectedFileHashesAfter": manifest["protectedFiles"],
            "sourceHashAfter": source_hash,
            "installedPathReturned": installed, "loadedObject": {"installedPath": installed,
                "hookSourcePaths": [str(Path(installed) / "hooks/hooks.json")],
                "skillPaths": package_skill_paths}}
        for key in ("mechanismComplete", "loopbackListenerClosed", "providerBound",
                "malformedCandidateRejectedWithoutReplacement", "healthyRetryExact",
                "nativeUninstallRemovesCacheAndDiscovery", "unfinishedStatePreservedAcrossExitAndUninstall",
                "exactPackageLoadedAndTrusted", "sessionEndEnabledDisabledContrast",
                "nativeInterruptInvalidatesReadiness", "nativeResumePreservesPausedBinding",
                "continueReceiptDoesNotResumeBinding", "selectedPathsDisabledInOwnedProcess", "standaloneCatalogEntryAbsent"):
            facts[key] = True
        facts.update(resourceController=manifest["resourceController"],
                     resourceEvidenceScope=manifest["resourceEvidenceScope"])
        lifecycle.save(evidence / "result.json", facts)
        lifecycle.save(evidence / "run-started.json", {"manifestSha256": lifecycle.digest(evidence / "manifest.json"),
            "nativeResourceLabels": list(lifecycle.RESOURCE_LABELS),
            "nativeCommandLabels": list(lifecycle.COMMAND_LABELS), "resourceController": manifest["resourceController"]})
        self.assertEqual(lifecycle.inspect(evidence)["decision"], "fail")
        hook = self.session_end_receipts(manifest, installed, paused_thread)
        self.hook_list_receipt(evidence, "discovery", [hook])
        for label in ("interrupted", "resumed"):
            self.hook_list_receipt(evidence, label, [{**hook, "enabled": True, "trustStatus": "trusted"}])
        self.hook_list_receipt(evidence, "after-remove", [])
        self.assertEqual(lifecycle.inspect(evidence)["decision"], "pass")
        lifecycle.save(fault, {**preserved, "marketplace": [market] * 3})
        self.assertEqual(lifecycle.inspect(evidence)["decision"], "fail")
        lifecycle.save(fault, preserved)
        hooks_path = evidence / "retained/hooks-before.json"
        original = hooks_path.read_bytes()
        lifecycle.save(hooks_path, {"data": [{"hooks": [{**hook, "sourcePath": installed}]}]})
        self.assertEqual(lifecycle.inspect(evidence)["decision"], "fail")
        hooks_path.write_bytes(original)
        for invalid in ("missing", "disabled"):
            changed_catalog = json.loads(json.dumps(skill_catalog))
            if invalid == "missing": changed_catalog["data"][0]["skills"].pop()
            else: changed_catalog["data"][0]["skills"][-1]["enabled"] = False
            lifecycle.save(evidence / "retained/skills-before.json", changed_catalog)
            self.assertEqual(lifecycle.inspect(evidence)["decision"], "fail")
        lifecycle.save(evidence / "retained/skills-before.json", skill_catalog)
        provider_file = evidence / "retained/provider-requests.jsonl"
        original_provider = provider_file.read_text(encoding="utf-8")
        leaked = [json.loads(line) for line in original_provider.splitlines()]
        leaked[0]["request"]["instructions"] = "Available Skill: exposure-control"
        provider_file.write_text("\n".join(json.dumps(row) for row in leaked), encoding="utf-8")
        self.assertEqual(lifecycle.inspect(evidence)["decision"], "fail")
        provider_file.write_text(original_provider, encoding="utf-8")
        facts["sourceHashAfter"] = "different-source"
        lifecycle.save(evidence / "result.json", facts)
        self.assertEqual(lifecycle.inspect(evidence)["decision"], "fail")
        facts["sourceHashAfter"] = source_hash
        facts.pop("healthyRetryExact")
        lifecycle.save(evidence / "result.json", facts)
        self.assertEqual(lifecycle.inspect(evidence)["decision"], "fail")

    @with_observation_root
    def test_inspect_rejects_missing_or_extra_native_resource_receipt(self, fixture_root):
        args, manifest = self.fixture(fixture_root)
        evidence = Path(args.evidence)
        for label in lifecycle.RESOURCE_LABELS[:-1]:
            root = evidence / "native" / label
            root.mkdir()
            lifecycle.save(root / "resources.json", self.resource_record(manifest))
        lifecycle.save(evidence / "result.json", {"resourceController": manifest["resourceController"],
            "resourceEvidenceScope": manifest["resourceEvidenceScope"]})
        lifecycle.save(evidence / "run-started.json", {"manifestSha256": lifecycle.digest(evidence / "manifest.json"),
            "nativeResourceLabels": list(lifecycle.RESOURCE_LABELS),
            "nativeCommandLabels": list(lifecycle.COMMAND_LABELS), "resourceController": manifest["resourceController"]})
        checked = lifecycle.inspect(evidence)
        self.assertEqual(checked["decision"], "fail")
        self.assertEqual(checked["resourceError"], "native resource record set incomplete or invalid")

    def test_cli_returns_nonzero_for_failed_run_or_inspection(self):
        cases = ((["observe_codex_lifecycle.py", "run", "--evidence", "x"], "run", {"failure": "BoundedFailure"}),
                 (["observe_codex_lifecycle.py", "inspect", "--evidence", "x"], "inspect", {"decision": "fail"}))
        for argv, action, result in cases:
            with self.subTest(action=action), patch.object(sys, "argv", argv), \
                    patch.object(lifecycle, action, return_value=result), self.assertRaises(SystemExit) as stopped, \
                    redirect_stdout(io.StringIO()):
                lifecycle.main()
            self.assertEqual(stopped.exception.code, 1)

    def trust_boundary_run(self, changed=None, *, discovered=None, current_hash="fixture-current-hash", expected_state=None):
        """Exercise the producer's discovery-to-trust boundary without processes."""
        with tempfile.TemporaryDirectory() as tmp:
            args, manifest = self.fixture(Path(tmp).resolve(), hooks=json.dumps({
                "hooks": {"SessionStart": [{"hooks": [{"type": "command",
                    "command": "node ${PLUGIN_ROOT}/runtime/task-checkpoint.cjs"}]}]}}))
            installed = Path(manifest["ownedRoots"]["home"]) / "plugins/cache/fixture"
            key = manifest["pluginId"] + ":hooks/hooks.json:session_start:0:0"
            hook = {"key": key, "currentHash": current_hash, "enabled": True, "eventName": "sessionStart",
                    "sourcePath": str(installed / "hooks/hooks.json"), "trustStatus": "untrusted",
                    "source": "plugin", "pluginId": lifecycle.PLUGIN_ID, "handlerType": "command",
                    "command": f"node {installed}/runtime/task-checkpoint.cjs"}
            package_path = str(installed / "skills/demo/SKILL.md")
            standalone_path = manifest["standaloneSkill"]["path"]

            class App:
                def __init__(self, _manifest, label, *_args, **_kwargs):
                    self.label, self.arguments = label, _args[0]
                def initialize(self): pass
                close = staticmethod(self.resource_record)
                def rpc(self, method, _params):
                    if method == "hooks/list":
                        row = {**hook, **(discovered or {})} if self.label == "discovery" else {
                            **hook, **(discovered or {}), "trustStatus": "trusted", **(changed or {})}
                        if self.label != "discovery" and expected_state is not None:
                            actual = [v for v in self.arguments if v.startswith("hooks.state=")]
                            expected = "hooks.state=" + lifecycle._toml({key: expected_state})
                            if actual != [expected]:
                                row["trustStatus"] = "untrusted"
                        return {"data": [{"hooks": [row]}]}
                    if method == "skills/list": return {"data": [{"skills": [
                        {"path": package_path, "enabled": True},
                        {"path": standalone_path, "enabled": self.label == "discovery",
                         "pluginId": None}]}]}
                    return {}

            fixture = type("Fixture", (), {"auth_seen": False,
                "thread": type("Thread", (), {"is_alive": lambda _self: False})(),
                "close": lambda _self: None})()
            def command(_manifest, label, *_args, **_kwargs):
                if label == "package-add":
                    lifecycle.shutil.copytree(manifest["package"], installed)
                    return {"exitCode": 0}, {"installedPath": str(installed)}
                return {"exitCode": 0}, {}
            with patch.object(lifecycle, "_run_cli", side_effect=command), \
                    patch.object(lifecycle, "_Fixture", return_value=fixture), \
                    patch.object(lifecycle, "_App", App), \
                    patch.object(lifecycle, "_argv", side_effect=lambda manifest, fixture, extra=(), **kw: [manifest["codex"], "app-server", *extra]), \
                    patch.object(lifecycle, "_invoked_processes_released", return_value=True), \
                    patch.object(lifecycle, "_start_turn",
                        side_effect=RuntimeError("after-trust-control")) as model_action:
                result = lifecycle.run(args)
            return result, model_action.call_count

    def test_composite_hook_trust_requires_both_pins_at_dispatch(self):
        result, calls = self.trust_boundary_run(current_hash="declaration/content",
            expected_state={"enabled": True, "trusted_hash": "declaration", "trusted_content_hash": "content"})
        self.assertEqual((result["failureReason"], calls), ("after-trust-control", 1))
        for changed in ("other/content", "declaration/other"):
            result, calls = self.trust_boundary_run({"currentHash": changed}, current_hash="declaration/content")
            self.assertEqual((result["failureReason"], calls), ("hook definition changed after discovery", 0))

    def test_native_mcp_cli_trust_uses_both_composite_pins_before_turn(self):
        from tests.product import test_native_state_mcp as native
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            executable, node = root / "fixture.exe", root / "node.exe"
            executable.write_bytes(b"not executed")
            node.write_bytes(b"not executed")
            declaration, content = "sha256:" + "a" * 64, "sha256:" + "b" * 64
            key = lifecycle.PLUGIN_ID + ":composite"
            expected = "hooks.state=" + lifecycle._toml({key: {"enabled": True,
                "trusted_hash": declaration, "trusted_content_hash": content}})
            case = self
            class App:
                def __init__(self, manifest, label, argv, *args): self.label, self.argv = label, argv
                def initialize(self): pass
                def close(self, *args): return {"forced": False, "after": {"activeProcesses": 0}}
                def rpc(self, method, params):
                    if method == "hooks/list": return {"data": [{"hooks": [{"key": key,
                        "currentHash": declaration + "/" + content}]}]}
                    if method == "thread/start":
                        case.assertEqual([v for v in self.argv if v.startswith("hooks.state=")], [expected])
                        raise RuntimeError("after-native-trust-control")
                    return {}
            fixture = type("Fixture", (), {"close": lambda self: None})()
            with patch.object(native.shutil, "which", return_value=str(node)), \
                    patch.object(lifecycle, "_App", App), \
                    patch.object(lifecycle, "_Fixture", return_value=fixture), \
                    patch.object(lifecycle, "_declared_hook_count", return_value=1), \
                    patch.object(lifecycle, "_released", return_value=True), \
                    patch.object(lifecycle, "_argv", side_effect=lambda m, f, extra=(): ["fixture", *extra]), \
                    patch.object(lifecycle, "_run_cli", return_value=({"exitCode": 0, "forced": False,
                        "failure": None, "after": {"activeProcesses": 0}}, {})), \
                    self.assertRaisesRegex(RuntimeError, "after-native-trust-control"):
                native.native_integration(str(executable), str(root / "evidence"), scoped_hook=True)

    def test_hook_trust_normalization_preserves_legacy_and_first_separator(self):
        self.assertEqual(lifecycle._hook_trust_state("legacy", enabled=False),
                         {"enabled": False, "trusted_hash": "legacy"})
        self.assertEqual(lifecycle._hook_trust_state("declaration/content/remaining"),
                         {"enabled": True, "trusted_hash": "declaration", "trusted_content_hash": "content/remaining"})
        self.assertTrue(lifecycle._hook_trust_matches("legacy", {"trusted_hash": "legacy"}))
        self.assertFalse(lifecycle._hook_trust_matches("legacy", {"trusted_hash": "legacy", "trusted_content_hash": "foreign"}))
        self.assertFalse(lifecycle._hook_trust_matches("declaration/content", {"trusted_hash": "declaration"}))
        self.assertFalse(lifecycle._hook_trust_matches(None, {"trusted_hash": "legacy"}))
        self.assertFalse(lifecycle._hook_trust_matches("legacy", None))

    def test_discovery_rejects_same_count_hook_replacement_before_trust(self):
        for changed in ({"key": lifecycle.PLUGIN_ID + ":hooks/hooks.json:session_start:0:1"},
                        {"source": "user"}, {"command": "impersonated"}):
            with self.subTest(changed=changed):
                result, calls = self.trust_boundary_run(discovered=changed)
                self.assertIn("prepared declaration", result["failureReason"])
                self.assertFalse(result["exactPackageLoadedAndTrusted"])
                self.assertEqual(calls, 0)

    def test_changed_hook_trust_enablement_or_identity_stops_before_model(self):
        cases = (({"trustStatus": "untrusted"}, "hook trust mismatch"),
                 ({"currentHash": "different"}, "hook definition changed"),
                 ({"enabled": False}, "hook state mismatch"),
                 ({"key": "foreign"}, "native Hook keys differ"),
                 ({"sourcePath": "foreign"}, "native Hook identity differs"))
        for changed, reason in cases:
            with self.subTest(changed=changed):
                result, calls = self.trust_boundary_run(changed)
                self.assertIn(reason, result["failureReason"])
                self.assertFalse(result["exactPackageLoadedAndTrusted"])
                self.assertEqual(calls, 0)

    def test_matching_trust_is_recorded_but_not_full_episode_success(self):
        result, calls = self.trust_boundary_run()
        self.assertEqual(result["failureReason"], "after-trust-control")
        self.assertEqual(result["failure"], "RuntimeError")
        self.assertIs(result["exactPackageLoadedAndTrusted"], True)
        self.assertEqual(calls, 1)


# This real-process case is applicable only to POSIX; no skip or empty Windows
# pass stands in for its syscalls. All shared lifecycle tests remain registered.
if os.name == "posix":
    CodexLifecycleTests.test_posix_app_closes_native_stdin_and_observes_limited_release = (
        CodexLifecycleTests.posix_app_closes_native_stdin_and_observes_limited_release)

if sys.platform == 'linux' and os.environ.get('ACCORD_LEGACY_CLOSE_BINARY'):
    CodexLifecycleTests.test_legacy_native_config_preflight_close = (
        CodexLifecycleTests.legacy_native_config_preflight_close)


if __name__ == "__main__":
    unittest.main()
