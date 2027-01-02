from contextlib import contextmanager
from functools import partial
import hashlib
import sys
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest


ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / 'plugins/yiyuan-accord-codex/runtime/codex-capabilities.cjs'
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.observe_codex_lifecycle import _new_controller, _wait_job
from tests.product.git_fixture import scoped_environment
from tests.product.test_native_state_mcp import NativeStateMcpFixture


@contextmanager
def owned_process(command, **options):
    """Contain fixed test peers before dispatch; never repair the tested result."""
    controller = _new_controller()
    process = None
    with tempfile.TemporaryDirectory() as directory:
        # Native launchers create their own POSIX group. Retain their actual
        # ChildProcess in the harness, since the outer group cannot contain it.
        preload = Path(directory) / 'owned-fixture-cleanup.cjs'
        preload.write_text(r"""
const cp=require('node:child_process'),spawn=cp.spawn,kill=process.kill.bind(process),owned=[];
cp.spawn=(file,args,options)=>{const child=spawn(file,args,options);
 const row={child,group:options?.detached===true,closed:false};owned.push(row);
 child.once('close',()=>{row.closed=true;});return child;};
let disposing;
function dispose(){return disposing||=(async()=>{
 for(const row of owned){const child=row.child;
  if(child.exitCode===null&&child.signalCode===null&&child._handle){
   if(row.group){try{kill(-child.pid,'SIGKILL');}catch(e){if(e.code!=='ESRCH')throw e;}}
   else child.kill('SIGKILL');
  }
 }
 const end=Date.now()+5000;
 while(owned.some(r=>!r.closed)&&Date.now()<end)await new Promise(r=>setTimeout(r,10));
 if(owned.some(r=>!r.closed))throw Error('fixture native closure unverified');
})();}
if(process.platform!=='win32'){
 process.once('beforeExit',()=>dispose().catch(e=>{console.error(e.message);process.exitCode=125;}));
 process.once('SIGTERM',()=>dispose().then(()=>process.exit(124),e=>{console.error(e.message);process.exit(125);}));
}
""", encoding='utf-8')
        command = [command[0], '--require', str(preload), *command[1:]]
        try:
            launch = {'creationflags': subprocess.CREATE_NO_WINDOW | 4} if os.name == 'nt' else {'start_new_session': True}
            process = subprocess.Popen(command, **options, **launch)
            controller.attach_and_resume(process)
            process.fixture_controller = controller
            yield process
        finally:
            try:
                if process is not None and process.poll() is None:
                    if os.name == 'nt':
                        controller.terminate()
                        if process.poll() is None:
                            process.kill()  # exact Popen handle, including attachment failure
                    else:
                        process.terminate()  # original Popen; native cleanup runs in the retained harness
                    process.communicate(timeout=7)
                if process is not None:
                    sample = controller.sample()
                    if os.name == 'nt' and sample['activeProcesses']:
                        controller.terminate()
                        _wait_job(controller, time.monotonic() + 5)
                    sample = controller.sample()
                    assert (sample['activeProcesses'] == 0 if os.name == 'nt' else
                            sample['processGroupState'] == 'absent'), sample
            finally:
                controller.close()


def owned_run(command, *, input=None, timeout=25, **options):
    with owned_process(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, **options) as process:
        output, error = process.communicate(input, timeout=timeout)
        result = subprocess.CompletedProcess(command, process.returncode, output, error)
        controller = process.fixture_controller
        result.fixture_resources = (_wait_job(controller, time.monotonic() + 1)
                                    if os.name == 'nt' else controller.sample())
        return result


@unittest.skipUnless(shutil.which('node'), 'Node required')
class CodexCapabilitiesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.skill = self.root / 'managed' / 'sample' / 'SKILL.md'
        self.skill.parent.mkdir(parents=True)
        self.skill.write_text('---\nname: sample\n---\nReview current work.\n', encoding='utf-8')
        self.policy = self.skill.parent / 'agents' / 'openai.yaml'
        self.policy.parent.mkdir()
        self.policy.write_text('interface:\n  display_name: "Review"\n', encoding='utf-8')
        self.log = self.root / 'methods.jsonl'

    def fixture(self, *, enabled=True, duplicate=False, mode='normal', extra_skills=(), load_error=True, late_skills=(), late_ms=0):
        rows = [{'name': 'sample', 'path': str(self.skill), 'enabled': enabled, 'scope': 'user',
                 'description': 'sensitive-unused-description'}]
        if duplicate:
            rows.append({**rows[0], 'path': str(self.root / 'other' / 'SKILL.md')})
        rows.extend(extra_skills)
        result = {'data': [{'cwd': str(self.root), 'skills': rows,
                           'errors': [{'path': str(self.root / 'broken' / 'SKILL.md'),
                                       'message': 'secret-native-error-must-not-escape'}] if load_error else []}]}
        fixture = self.root / 'native.cjs'
        fixture.write_text('''
const fs=require('node:fs');
const rl=require('node:readline').createInterface({input:process.stdin});
const rows=RESULT; const mode=MODE; const log=LOG;
if (mode === 'transport') {
  require('node:assert/strict').equal(process.env.GIT_ALLOW_PROTOCOL, process.platform === 'win32' ? '' : 'https');
}
const lateSkills=LATE; let reads=0, added=false;
const began=performance.now();
const coldPeer = mode==='cold-peer' && fs.existsSync(log);
if(mode==='hang'||mode==='tree'||mode==='quiet-hang')setInterval(()=>{},1000);
if(mode==='group-exit-on-signal'){
 setInterval(()=>{},1000);
 process.on('SIGTERM',()=>process.exit(0));
}
if(mode==='tree'||mode==='owner-exited'){
 const child=require('node:child_process').spawn(process.execPath,['-e','setInterval(()=>{},1000)'],{
  stdio:mode==='owner-exited'?['ignore',process.stdout,process.stderr]:'ignore',windowsHide:true,detached:mode==='owner-exited'});
 fs.writeFileSync(log+'.child',String(child.pid));
}
if(mode.startsWith('group-tail-')){
 const lifetime=mode==='group-tail-natural'?250:15000;
 const worker="setTimeout(()=>{},"+lifetime+")";
 const nest="const fs=require('node:fs');const {spawn}=require('node:child_process');"+
   "const worker=spawn(process.execPath,['-e',"+JSON.stringify(worker)+"],{stdio:'ignore'});"+
   "fs.writeFileSync("+JSON.stringify(log+'.grandchild')+",String(worker.pid));worker.unref();";
 require('node:child_process').spawn(process.execPath,['-e',nest],{stdio:'ignore'});
}
rl.on('close',()=>{if(mode==='owner-exited')process.exit(0);});
rl.on('line',line=>{const m=JSON.parse(line);fs.appendFileSync(log,JSON.stringify(m.method)+'\\n');
 if(mode==='quiet-hang')return; // Resident cleanup-negative peer, never writes a response.
 if(m.method==='initialize')process.stdout.write(JSON.stringify({id:m.id,result:{userAgent:'fixture'}})+'\\n');
 if(m.method==='skills/list'){
  reads++;
  if(mode==='recheck-timeout'&& reads>1)return;
  const ready = mode==='timed-late' ? performance.now()-began >= LATE_MS : reads === (mode==='cold-list' || coldPeer ? 2 : 1);
  if (!added && ready) { rows.data[0].skills.push(...lateSkills); added=true; }
  if(mode==='disappear' && reads===2)rows.data[0].skills.pop();
  if(mode==='hang'||mode==='tree')return;
  if(mode==='rpc-error'){process.stdout.write(JSON.stringify({id:m.id,error:{code:-32001,message:'secret-rpc-error'}})+'\\n');return;}
  if(mode==='invalid'){process.stdout.write('{invalid}\\n');return;}
  rows.data[0].cwd=mode==='foreign-cwd'?require('node:path').join(m.params.cwds[0],'foreign'):m.params.cwds[0];
  if(mode==='missing-skills')delete rows.data[0].skills;
  process.stdout.write(JSON.stringify({id:m.id,result:rows})+'\\n');
 }
});
'''.replace('RESULT', json.dumps(result)).replace('MODE', json.dumps(mode)).replace('LOG', json.dumps(str(self.log)))
            .replace('LATE_MS', str(late_ms)).replace('LATE', json.dumps(late_skills)), encoding='utf-8')
        return fixture

    def call(self, op, request=None, *, fixture=None, timeout_ms=1800, cleanup_ms=5000,
             query=None, semantic_offset=None, **fixture_options):
        if fixture is None:
            fixture = self.fixture(**fixture_options)
        else:
            self.assertFalse(fixture_options, 'Pass a fixture or options for a new one.')
        command = [shutil.which('node'), str(MODULE), op, '--cwd', str(self.root),
                   '--codex', str(fixture), '--deadline-ms', str(timeout_ms), '--cleanup-ms', str(cleanup_ms)]
        if query is not None:
            for phrase in query if isinstance(query, list) else [query]:
                command.extend(['--skill-query', phrase])
        if semantic_offset is not None:
            command.extend(['--semantic-offset', str(semantic_offset)])
        result = owned_run(command, input='' if request is None else json.dumps(request),
                           text=True, encoding='utf-8', timeout=25)
        self.assertNotIn('secret-', result.stdout)
        self.assertEqual(result.stderr, '')
        self.last_fixture_resources = result.fixture_resources
        return result.returncode, json.loads(result.stdout)

    def checked_call(self, op, *, error=None, **options):
        code, result = self.call(op, **options)
        self.assertEqual(code, 0 if error is None else 1, result)
        if error is not None:
            self.assertEqual(result['error']['code'], error, result)
        return result

    def inventory(self, query=None, **options):
        return self.checked_call('inventory', query=query, **options)

    def prepare(self, request=None, **options):
        return self.checked_call('prepare', request=self.request() if request is None else request, **options)

    def request(self, name='sample'):
        return {'originalRequest': 'Fix the current coordination defect and review the change.',
                'delegation': {'sourceRef': 'current-user-input:3', 'scope': 'Read-only review of the current candidate.'},
                'selection': {'name': name, 'path': str(self.skill)}}

    def test_desktop_runtime_is_an_absolute_native_fallback(self):
        filename = 'codex.exe' if os.name == 'nt' else 'codex'
        bundled = self.root / filename
        bundled.touch()
        bundled.chmod(0o755)
        other = self.root / 'cli' / filename
        other.parent.mkdir()
        other.touch()
        other.chmod(0o755)
        script = self.root / 'codex.cmd'
        script.touch()
        probe = """const {launcher} = require(process.argv[1]);
try { console.log(launcher(process.argv[2]).executable); }
catch (error) { console.log(error.code); }"""
        missing = 'LAUNCHER_UNAVAILABLE'
        cases = [
            (bundled, '', [], bundled), (filename, '', [], missing),
            (self.root / 'missing' / filename, '', [], missing), (script, '', [], missing),
            (bundled, str(other.parent), [], other), (bundled, '', [str(other)], other),
            (bundled, '', [str(self.root / 'missing')], missing),
        ]
        if os.name == 'nt':
            rooted = str(bundled)[len(bundled.drive):]
            cases.extend(((rooted, '', [], missing), (bundled, '', [rooted], missing)))
        else:
            skipped = self.root / 'no-execute' / filename
            skipped.parent.mkdir()
            skipped.touch(mode=0o600)
            cases.extend(((skipped, '', [], missing), (bundled, str(skipped.parent), [], bundled)))
        for pointer, search, explicit, expected in cases:
            with self.subTest(pointer=pointer, search=search, explicit=explicit):
                result = owned_run([shutil.which('node'), '-e', probe, str(MODULE), *explicit],
                    cwd=self.root, env={**os.environ, 'PATH': search, 'CODEX_APP_RUNTIME_CLI_PATH': str(pointer)},
                    text=True, encoding='utf-8')
                self.assertEqual((result.returncode, result.stdout.strip()), (0, str(expected)), result.stderr)

    def test_inventory_is_native_cwd_scoped_projected_and_closed(self):
        with scoped_environment(GIT_ALLOW_PROTOCOL='https'):
            result = self.inventory(mode='transport')
        self.assertTrue(os.path.samefile(result['cwd'], self.root))
        self.assertEqual(result['skills'], [{'name': 'sample', 'path': str(self.skill), 'enabled': True, 'scope': 'user'}])
        self.assertEqual(result['errors'][0]['path'], str(self.root / 'broken' / 'SKILL.md'))
        self.assertNotIn('sensitive-unused-description', json.dumps(result))
        self.assertEqual(self.native_methods(),
                         ['initialize', 'initialized', 'skills/list'])
        self.assertTrue(result['process']['stdinClosed'])
        self.assertTrue(result['process']['exitObserved'])
        self.assertFalse(result['process']['forced'])
        self.assertEqual(result['process']['exitCode'], 0)
        if sys.platform == 'linux':
            self.assertEqual(result['process']['processGroupState'], 'absent')
            self.assertEqual(result['process']['groupSample'], {'live': 0, 'zombies': 0})
            self.assertNotEqual(result['process']['processGroupId'], result['process']['pid'])

    def catalog_row(self, name, directory=None, **metadata):
        path = self.skill if directory is None else self.root / directory / 'SKILL.md'
        return {'name': name, 'path': str(path), 'enabled': True, 'scope': 'user', **metadata}

    def test_task_words_recover_a_matching_native_description_without_loading_a_skill(self):
        description = 'Write documents for agents. Use when editing a Skill or AGENTS.md.'
        row = self.catalog_row('opaque', 'missing', description=description, interface={'displayName': '交付核验'})
        fixture = self.fixture(extra_skills=[row])
        result = self.inventory('  EDITING   agents ', fixture=fixture)
        self.assertEqual([(row['name'], row['description']) for row in result['skills']], [('opaque', description)])
        for condition in ('remaining gap', 'host marketplace search', 'public terms only', 'installation or trust'):
            self.assertIn(condition, result.get('nextStep', ''), 'One matching description cannot establish task fit.')
        self.assertEqual(result['totalMatches'], 1)
        self.assertNotIn('sensitive-unused-description', json.dumps(result))
        self.assertTrue(result['process']['exitObserved'])
        localized = self.inventory('交付核验', fixture=fixture)
        self.assertEqual(localized['skills'], result['skills'])

    def test_interface_only_match_returns_the_short_description(self):
        description = 'Check invoice totals.'
        row = self.catalog_row('opaque', 'missing', interface={'shortDescription': description})
        result = self.inventory('invoice', extra_skills=[row])
        self.assertEqual([(item['name'], item['description']) for item in result['skills']], [('opaque', description)])

    def test_broad_query_reports_omitted_matches_and_prefers_an_exact_name(self):
        rows = [self.catalog_row(f'other-{index}', str(index), description='review files') for index in range(9)]
        rows.append({**rows[0], 'name': 'review', 'description': 'Check a change'})
        result = self.inventory('review', extra_skills=rows)
        self.assertEqual((result['skills'][0]['name'], len(result['skills']), result['totalMatches']),
                         ('review', 8, 10))
        self.assertIn('semanticOffset', result['semanticGuidance'])
        self.assertIn('MCP', result['nextStep'])
        self.assertNotIn('semanticCandidates', result)

    def test_alternate_task_phrases_use_one_native_inventory(self):
        row = self.catalog_row('continuity', description='Preserve work for interruption, recovery and handoff.')
        result = self.inventory(['接续', 'handoff', 'preserve work'],
                                extra_skills=[row, {**row, 'name': 'disabled', 'enabled': False}])
        self.assertEqual((result['totalMatches'], [skill['name'] for skill in result['skills']]), (1, ['continuity']))
        for query in [['one', 'two', 'three', 'four'], ['valid', 'x' * 161]]:
            self.inventory(query, error='INVALID_INPUT')
        self.assertEqual(self.native_methods().count('skills/list'), 1)

    def test_broad_matches_leave_room_for_specific_task_vocabulary(self):
        rows = [self.catalog_row(f'generic-{index}', str(index), description='Review current work.')
                for index in range(12)]
        rows.append(self.catalog_row('opaque', 'unread', description='Review invoice reconciliation.'))
        result = self.inventory(['review', 'invoice reconciliation'], extra_skills=rows)
        self.assertEqual((result['totalMatches'], len(result['skills'])), (13, 8))
        self.assertIn('opaque', [entry['name'] for entry in result['skills']])
        self.assertEqual(self.native_methods().count('skills/list'), 1)

    def test_zero_match_distinguishes_enabled_inventory_and_load_errors(self):
        for enabled, load_error, advice in [(True, False, 'one lookup'), (False, False, 'host tools'),
                                            (False, True, 'incomplete'), (True, True, 'incomplete')]:
            with self.subTest(enabled=enabled, load_error=load_error):
                result = self.inventory('接续' if enabled else 'sample', enabled=enabled, load_error=load_error)
                self.assertEqual((result['skills'], result['totalMatches']), ([], 0))
                self.assertEqual((result['enabledSkillCount'], result['loadErrorCount']),
                                 (int(enabled), int(load_error)))
                self.assertIn(advice, result['nextStep'])

    def test_semantic_candidates_expose_enabled_descriptions_on_cross_language_miss(self):
        description = 'Ask which skill or flow fits your situation. A router over the skills in this repo.'
        candidate = self.catalog_row('ask-matt', 'ask-matt', description=description)
        fixture = self.fixture(extra_skills=[candidate, {**candidate, 'name': 'disabled', 'enabled': False}])
        value = self.inventory('任务该用哪种工作流', fixture=fixture)
        self.assertEqual((value['skills'], value['totalMatches']), ([], 0))
        items = value['semanticCandidates']['items']
        self.assertEqual(next(row['description'] for row in items if row['name'] == 'ask-matt'), description)
        self.assertNotIn('disabled', [row['name'] for row in items])
        self.assertIsNone(value['semanticCandidates']['nextOffset'])
        exact = self.inventory('ask-matt', fixture=fixture)
        self.assertEqual((exact['totalMatches'], exact['skills'][0]['name']), (1, 'ask-matt'))
        self.assertNotIn('semanticCandidates', exact)
        browse = self.inventory('sample', fixture=fixture, semantic_offset=0)
        self.assertEqual([row['name'] for row in browse['skills']], ['sample'])
        self.assertIn('ask-matt', [row['name'] for row in browse['semanticCandidates']['items']])

    def test_semantic_page_continues_through_large_catalog_and_bounds_descriptions(self):
        rows = [self.catalog_row(f'catalog:workflow-{index:02}', f'workflow-{index}', description='x' * 500)
                for index in reversed(range(30))]
        rows.append(self.catalog_row('base-workflow', 'base-workflow', scope='system', description='Base workflow'))
        fixture = self.fixture(extra_skills=rows, load_error=False)
        first = self.inventory('任务拆分', fixture=fixture)
        page = first['semanticCandidates']
        self.assertEqual((len(page['items']), page['totalCandidates'], page['nextOffset']), (24, 32, 24))
        self.assertEqual(page['items'][0]['name'], 'sample')
        last = self.inventory('任务拆分', fixture=fixture, semantic_offset=page['nextOffset'])
        rest = last['semanticCandidates']
        self.assertIsNone(rest['nextOffset'])
        self.assertIn('nextOffset', first['semanticGuidance'])
        self.assertNotIn('nextOffset', last['semanticGuidance'])
        items = page['items'] + rest['items']
        self.assertEqual(len({row['name'] for row in items}), 32)
        self.assertEqual(items[-1]['name'], 'base-workflow')
        self.assertTrue(all(len(row['description']) <= 192 for row in items))
        code, invalid = self.call('inventory', fixture=fixture, query='任务拆分', semantic_offset=-1)
        self.assertNotEqual(code, 0)
        self.assertEqual(invalid['error']['code'], 'INVALID_INPUT')

    def installed_skill(self):
        return self.catalog_row('catalog:installed', description='Review installed workflow evidence')

    def native_methods(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def run_probe(self, script, fixture, *args):
        command = [shutil.which('node'), '-e', script, str(MODULE), str(self.root), str(fixture), *args]
        result = owned_run(command, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_exact_plugin_skill_is_rechecked_in_the_same_native_connection(self):
        value = self.inventory('catalog:installed', mode='cold-list', load_error=False,
                               late_skills=[self.installed_skill()])
        self.assertEqual([row['name'] for row in value['skills']], ['catalog:installed'])
        self.assertEqual(value['catalogCoverage'], {'state': 'native-snapshot', 'reads': 2,
            'requestedExactUnconfirmed': [], 'priorNamespacesMissing': 0, 'firstGeneralLookup': False})
        self.assertEqual(self.native_methods(),
                         ['initialize', 'initialized', 'skills/list', 'skills/list'])

    def test_broad_query_rechecks_a_plugin_family_previously_seen_in_the_same_workspace(self):
        remote = self.installed_skill()
        fixture = self.fixture(mode='cold-peer', load_error=False, late_skills=[remote])
        script = """
const {inventory}=require(process.argv[1]); const [cwd,codexPath]=process.argv.slice(2);
const options={cwd,codexPath,skillQuery:'workflow evidence'};
(async()=>console.log(JSON.stringify([await inventory({...options,deadlineMs:900}),await inventory(options),
  await inventory({...options,cwd:require('node:path').dirname(cwd),skillQuery:'sample'})])))()
  .catch(e=>{console.error(e);process.exitCode=1;});
"""
        first, second, other = self.run_probe(script, fixture)
        self.assertTrue(first['catalogCoverage']['firstGeneralLookup'])
        self.assertTrue(second['catalogCoverage']['firstGeneralLookup'])
        self.assertGreaterEqual(second['catalogCoverage']['reads'], 2)
        self.assertEqual(other['catalogCoverage']['reads'], 1)
        self.assertEqual(first['skills'], second['skills'])
        self.assertEqual([m['name'] for m in other['skills']], ['sample'])

    def test_task_query_discovers_new_plugin_after_earlier_process_checked_startup(self):
        stage = self.root / 'plugin-enabled'
        fixture = self.fixture(mode='cold-list', load_error=False, late_skills=[self.installed_skill()])
        source = fixture.read_text(encoding='utf-8')
        self.assertIn('if (!added && ready)', source)
        fixture.write_text(source.replace('if (!added && ready)',
            f'if (fs.existsSync({json.dumps(str(stage))}) && !added && ready)'), encoding='utf-8')
        script = """
const {inventory}=require(process.argv[1]);
const [cwd,codexPath,stage,query]=process.argv.slice(2);
const options={cwd,codexPath,skillQuery:JSON.parse(query),deadlineMs:2400};
(async()=>{
  const before=await inventory(options);
  require('node:fs').writeFileSync(stage,'enabled');
  console.log(JSON.stringify([before,await inventory(options),await inventory(options)]));
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
        for query, initial in [('workflow evidence', []),
                               (['sample', 'workflow evidence'], ['sample'])]:
            with self.subTest(query=query):
                stage.unlink(missing_ok=True)
                before, first, second = self.run_probe(script, fixture, str(stage), json.dumps(query))
                self.assertEqual([row['name'] for row in before['skills']], initial)
                for value in (first, second):
                    self.assertCountEqual([row['name'] for row in value['skills']],
                                          [*initial, 'catalog:installed'])
                    self.assertGreaterEqual(value['catalogCoverage']['reads'], 2)

    def test_task_lookup_reports_plugin_lost_during_the_same_query(self):
        result = self.inventory('workflow evidence', mode='disappear', load_error=False,
                                extra_skills=[self.installed_skill()])
        self.assertGreaterEqual(result['catalogCoverage']['reads'], 2)
        self.assertEqual(result['totalMatches'], 0)
        self.assertEqual(result['catalogCoverage']['priorNamespacesMissing'], 1)
        self.assertIn('Coverage is incomplete', result['nextStep'])

    def test_first_task_word_query_rechecks_empty_and_partial_cold_snapshots(self):
        late = self.installed_skill()
        for start in ([], [{**late, 'name': 'local-review'}]):
            with self.subTest(initial_candidates=len(start)):
                result = self.inventory('workflow evidence', mode='cold-list', load_error=False,
                                        extra_skills=start, late_skills=[late])
                self.assertEqual(result['totalMatches'], len(start) + 1)
                self.assertIn('catalog:installed', [row['name'] for row in result['skills']])
                self.assertTrue(result['catalogCoverage']['firstGeneralLookup'])
                self.assertEqual(result['catalogCoverage']['reads'], 3)

    def test_prepare_rechecks_the_exact_source_and_retains_same_name_ambiguity(self):
        target = self.installed_skill()
        alternate = {**target, 'path': str(self.root/'another'/'SKILL.md')}
        result = self.prepare(self.request(target['name']), mode='cold-list', load_error=False,
                              extra_skills=[alternate], late_skills=[target])
        self.assertEqual(result['nativeInput'][1], {'type': 'skill', 'name': target['name'], 'path': target['path']})
        self.assertEqual((result['cli']['available'], result['cli']['reason']), (False, 'ambiguous-enabled-name'))
        self.assertEqual(result['catalogCoverage']['reads'], 2)
        self.assertFalse(result['catalogCoverage']['requestedSourceUnconfirmed'])

    def test_only_hash_bound_selected_sources_use_the_late_preparation_window(self):
        selected = self.installed_skill()
        request = self.request(selected['name'])
        fixture = self.fixture(mode='timed-late', load_error=False, late_skills=[selected], late_ms=1400)
        self.prepare(request, fixture=fixture, timeout_ms=2500, error='SKILL_CATALOG_UNCONFIRMED')
        request['selection']['expectedSha256'] = hashlib.sha256(self.skill.read_bytes()).hexdigest()
        value = self.prepare(request, fixture=fixture, timeout_ms=2500)
        self.assertEqual(value['catalogCoverage']['latePreparationReads'], 1)
        self.assertEqual(value['nativeInput'][1]['path'], selected['path'])
        value = self.prepare(request, load_error=False, extra_skills=[selected])
        self.assertEqual(value['catalogCoverage']['reads'], 1)
        self.assertNotIn('latePreparationReads', value['catalogCoverage'])

    def test_recheck_timeout_preserves_the_prior_valid_native_snapshot_with_a_gap(self):
        result = self.inventory(['unused description', 'catalog:late'], mode='recheck-timeout',
                                load_error=False, timeout_ms=900)
        self.assertEqual([row['name'] for row in result['skills']], ['sample'])
        self.assertTrue(result['catalogCoverage']['recheckFailed'])
        self.assertEqual(result['catalogCoverage']['requestedExactUnconfirmed'], ['catalog:late'])
        self.assertEqual(result['process']['queryPhase'], 'skills-list-recheck')
        self.assertTrue(result['process']['closeObserved'])

    def test_plugin_catalog_preserves_disabled_load_error_and_unconfirmed_distinctions(self):
        disabled = {**self.installed_skill(), 'enabled': False}
        for rows, load_error, missing in [([disabled], False, []), ([], True, ['catalog:installed']),
                                          ([], False, ['catalog:installed'])]:
            with self.subTest(disabled=bool(rows), load_error=load_error):
                value = self.inventory('catalog:installed', load_error=load_error, extra_skills=rows, timeout_ms=500)
                self.assertEqual(value['totalMatches'], 0)
                self.assertEqual(value['catalogCoverage']['requestedExactUnconfirmed'], missing)
                self.assertEqual(value['loadErrorCount'], int(load_error))
                if rows or load_error:
                    self.assertEqual(value['catalogCoverage']['reads'], 1)
                if missing:
                    self.assertIn('incomplete', value['nextStep'])

    def test_filtered_inventory_holds_an_oversize_result_after_closing_its_peer(self):
        rows = [{'name': f'sample-{index}', 'enabled': True, 'scope': 'user',
                 'path': str(self.root / str(index) / ('x' * 15000) / 'SKILL.md')} for index in range(8)]
        result = self.inventory('sample', extra_skills=rows, error='bounded-capability-result-exceeded')
        self.assertTrue(result['process']['closeObserved'])

    def check_invocation(self, failure=None):
        result = self.prepare(error=failure)
        if failure:
            self.assertNotIn('nativeInput', result)
        return result

    def test_coordinator_checks_a_deliberate_invocation_before_preparing_it(self):
        for value in ('true', 'true # explicit entry', 'ambiguous'):
            with self.subTest(value=value):
                self.skill.write_text(f'---\nname: sample\ndisable-model-invocation: {value}\n---\n',
                                      encoding='utf-8')
                self.check_invocation('SKILL_INVOCATION_RESTRICTED' if value == 'ambiguous'
                                      else 'SKILL_INVOCATION_REVIEW_REQUIRED')

    def test_delegated_native_input_keeps_the_original_unnamed_request_and_review(self):
        self.skill.write_text('---\nname: sample\ndisable-model-invocation: true\n---\nReview the current change.\n',
                              encoding='utf-8')
        self.policy.unlink()
        req = self.request()
        review = {'disposition': 'delegated-explicit', 'basis': 'Authorized read-only review.', 'sourceRef': 'fixture:source-review'}
        req['selection'].update(expectedSha256=hashlib.sha256(self.skill.read_bytes()).hexdigest(),
                                expectedPolicySha256=None, invocationReview=review)
        result = self.prepare(req)
        self.assertNotIn('sample', req['originalRequest'])
        self.assertEqual(result['origin']['selection'], 'coordinator-dispatched')
        self.assertEqual(result['origin']['originalRequest'], req['originalRequest'])
        self.assertEqual(result['origin']['invocationReview'], review)
        self.assertEqual(result['nativeInput'][1], {'type': 'skill', 'name': 'sample', 'path': str(self.skill)})
        review['disposition'] = 'personal-action-required'
        self.prepare(req, error='SKILL_INVOCATION_RESTRICTED')

    def test_explicit_dispatch_preserves_the_observed_first_selection(self):
        for origin, prompt, expected in (
                ('coordinator', 'Review the candidate.', 'coordinator'),
                ('user-named', 'Use $sample to review the candidate.', 'user-named'),
                ('user-reminder', 'Remember the available review methods.', 'user-reminder'),
                ('controller-preselected', 'Review the candidate.', 'controller-preselected'),
                ('coordinator', 'Use $sample to review the candidate.', 'unknown')):
            with self.subTest(origin=origin, prompt=prompt):
                req = self.request()
                req['originalRequest'] = prompt
                req['selection']['firstSelection'] = {'origin': origin, 'sourceRef': 'fixture:first-choice'}
                result = self.prepare(req)
                self.assertEqual(result['origin']['firstSelection'], {'origin': expected, 'sourceRef': 'fixture:first-choice'})
                self.assertEqual(result['origin']['originalRequest'], prompt)
                self.assertIn('skill', [part['type'] for part in result['nativeInput']])

    def test_policy_reads_the_direct_native_setting_and_inline_comments(self):
        for yaml, expected in (
                ('policy:\n  notes:\n    allow_implicit_invocation: false\n', 'unspecified'),
                ('policy: # native controls\n  allow_implicit_invocation: false # use the explicit path\n', False),
                ('---\npolicy:\n  note: |\n    allow_implicit_invocation: false\n  allow_implicit_invocation: true\n...\n', True),
                ('policy: {allow_implicit_invocation: true}\n', True),
                ('policy: {allow_implicit_invocation: false} # explicit\n', False),
                ('policy: {allow_implicit_invocation: False}\n', False),
                ('policy: {allow_implicit_invocation: TRUE}\n', True),
                ('policy:\n  allow_implicit_invocation: FALSE # explicit\n', False),
                ('policy:\n  allow_implicit_invocation: True\n', True),
                ('policy: {allow_implicit_invocation: FaLse}\n', 'unknown'),
                ('policy: {allow_implicit_invocation:false}\n', 'unknown'),
                ("policy:\n  allow_implicit_invocation: 'false'\n", 'unknown'),
                ('policy:\n  allow_implicit_invocation: false\n  allow_implicit_invocation: true\n', 'unknown')):
            with self.subTest(yaml=yaml):
                self.policy.write_text(yaml, encoding='utf-8')
                failure = {False: 'SKILL_INVOCATION_REVIEW_REQUIRED', 'unknown': 'SKILL_INVOCATION_RESTRICTED'}.get(expected)
                result = self.check_invocation(failure)
                if not failure:
                    self.assertEqual(result['source']['policy']['allowImplicitInvocation'], expected)

    def test_source_policy_handles_root_indentation_and_ambiguous_mappings(self):
        restricted = 'SKILL_INVOCATION_RESTRICTED'
        for frontmatter, failure in (
                ('  name: sample\n  "disable-model-invocation": true\n---\n', 'SKILL_INVOCATION_REVIEW_REQUIRED'),
                ('{name: sample, disable-model-invocation: true}\n---\n', restricted),
                ('name: sample\n<<: *defaults\n---\n', restricted),
                ('name: sample\ndisable-model-invocation: true\n', restricted),
                ('  name: sample\n  description: |\n    disable-model-invocation: true\n---\n', None)):
            with self.subTest(frontmatter=frontmatter):
                self.skill.write_text('---\n' + frontmatter, encoding='utf-8')
                self.check_invocation(failure)

    def test_indented_content_cannot_end_source_review_early(self):
        self.policy.unlink()
        for description, gap, key in (
                ('|\n  Review changes.', '  ', 'disable-model-invocation'),
                ('>-', '  ', 'disable-model-invocation'),
                ('Review changes.', '  ', 'disable-model-invocation'),
                ('Review changes.', '\t', '"disable-model-invocation"'),
                ('Review changes.', '\u00a0', "'disable-model-invocation'")):
            with self.subTest(description=description, gap=gap):
                self.skill.write_text(f'---\nname: sample\ndescription: {description}\n{gap}---\n'
                                      f'{key}: true\n---\nReview current work.\n', encoding='utf-8')
                self.check_invocation('SKILL_INVOCATION_RESTRICTED')
                request = self.request()
                request['useInCurrentTask'] = True
                request['selection'].update(expectedSha256=hashlib.sha256(self.skill.read_bytes()).hexdigest(),
                                            expectedPolicySha256=None)
                result = self.prepare(request, error='SKILL_INVOCATION_RESTRICTED')
                self.assertNotIn('reviewedSource', result)
                self.assertNotIn('skillItem', result)

        # An aligned native delimiter ends the mapping. Examples in the body
        # cannot change a source policy.
        self.skill.write_text('---\n  name: sample\n  description: |\n    Review changes.\n  ---\n'
                              'disable-model-invocation: true\n---\n', encoding='utf-8')
        self.check_invocation()

    def test_native_indented_close_alone_does_not_block_selection(self):
        for gap in ('  ', '\t', '\u00a0'):
            with self.subTest(gap=gap):
                header = f'---\nname: sample\ndescription: "Review"\n{gap}---\n'
                self.skill.write_text(header + 'Do it.\n', encoding='utf-8')
                self.check_invocation()
                self.skill.write_text(header + 'Do it.\n---\ndisable-model-invocation: true\n---\n', encoding='utf-8')
                self.check_invocation()

    def test_native_delimiters_and_unrelated_sequence_metadata_preserve_author_choice(self):
        for policy, allowed in (('disable-model-invocation: true', False),
                                ('disable-model-invocation: false', True), ('', True)):
            with self.subTest(policy=policy):
                self.skill.write_text('  ---\t\nname: sample\ndescription: Review changes\n'
                                      'tags:\n- review\n' + policy + '\n\t---  \nReview current work.\n',
                                      encoding='utf-8')
                self.check_invocation(None if allowed else 'SKILL_INVOCATION_REVIEW_REQUIRED')
        self.skill.write_text('---\nname: sample\ndescription: Review changes\ntags:\n- review\n---\n',
                              encoding='utf-8')
        self.check_invocation()

    def test_native_cwd_alias_uses_the_requested_canonical_inventory(self):
        alias = self.root / 'cwd-alias'
        if os.name == 'nt':
            executable = os.path.join(os.environ['SystemRoot'], 'System32', 'cmd.exe')
            command = ('"' + executable + '" /d /v:off /c mklink /J '
                       '"%ACCORD_JUNCTION_ALIAS%" "%ACCORD_JUNCTION_TARGET%"')
            subprocess.run(command, executable=executable,
                env={**os.environ, 'ACCORD_JUNCTION_ALIAS': str(alias),
                     'ACCORD_JUNCTION_TARGET': str(self.root.resolve())},
                check=True, timeout=30, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            alias.symlink_to(self.root, target_is_directory=True)
        self.addCleanup(alias.rmdir if os.name == 'nt' else alias.unlink)
        self.root = alias
        result = self.inventory()
        self.assertTrue(os.path.samefile(result['cwd'], alias))
        self.assertNotEqual(result['cwd'], str(alias))
        self.assertEqual(result['process']['queryPhase'], 'complete')

    def test_native_inventory_rejects_a_foreign_cwd(self):
        (self.root / 'foreign').mkdir()
        result = self.inventory(mode='foreign-cwd', error='NATIVE_QUERY_FAILED')
        self.assertTrue(result['process']['exitObserved'])

    def test_prepare_retains_delegated_origin_and_exact_source_without_executing(self):
        request = self.request()
        result = self.prepare(request)
        self.assertEqual(result['origin'], {'selection': 'coordinator-dispatched', **request['delegation'],
                                           'firstSelection': {'origin': 'unknown', 'sourceRef': None}, 'originalMentionsSkill': False,
                                           'originalRequest': request['originalRequest']})
        self.assertEqual(result['source']['sha256'], hashlib.sha256(self.skill.read_bytes()).hexdigest())
        self.assertEqual(result['source']['policy']['allowImplicitInvocation'], 'unspecified')
        self.assertEqual(result['source']['policy']['disableModelInvocation'], 'unspecified')
        self.assertEqual(result['nativeInput'][1], {'type': 'skill', 'name': 'sample', 'path': str(self.skill)})
        self.assertIn('coordinator-dispatched', result['cli']['stdin'])
        self.assertTrue(result['cli']['requiresNativeLoadVerification'])
        self.assertEqual(len(self.native_methods()), 3)

    def test_disabled_selection_is_rejected(self):
        result = self.prepare(enabled=False, error='SKILL_DISABLED')
        self.assertTrue(result['process']['exitObserved'])

    def test_duplicate_name_preserves_native_path_but_withholds_cli_input(self):
        result = self.prepare(duplicate=True)
        self.assertEqual(result['nativeInput'][1]['path'], str(self.skill))
        self.assertFalse(result['cli']['available'])
        self.assertEqual(result['cli']['reason'], 'ambiguous-enabled-name')
        self.assertIsNone(result['cli']['stdin'])

    def test_plugin_skill_uses_its_complete_native_name_and_author_policy(self):
        request = self.request('review-tools:sample')
        peer = self.fixture(extra_skills=[{**request['selection'], 'scope': 'user', 'enabled': True}])
        result = self.prepare(request, fixture=peer)
        self.assertEqual(result['nativeInput'][1], {'type': 'skill', **request['selection']})
        self.skill.write_text('---\nname: sample\ndisable-model-invocation: true\n---\n', encoding='utf-8')
        self.prepare(request, fixture=peer, error='SKILL_INVOCATION_REVIEW_REQUIRED')

    def test_previously_reviewed_source_and_policy_drift_are_rejected(self):
        for field, expected in [('expectedSha256', '0' * 64), ('expectedPolicySha256', '1' * 64)]:
            with self.subTest(field=field):
                request = self.request()
                request['selection']['expectedSha256'] = hashlib.sha256(self.skill.read_bytes()).hexdigest()
                request['selection'][field] = expected
                self.prepare(request, error='SOURCE_CHANGED')

    def test_policy_review_requires_skill_hash_and_source_byte_limit_is_real(self):
        request = self.request()
        request['selection']['expectedPolicySha256'] = '0' * 64
        self.prepare(request, error='INVALID_INPUT')
        self.assertFalse(self.log.exists())
        self.skill.write_bytes(b'x' * 262145)
        self.prepare(error='INVALID_SOURCE')

    def test_same_source_alias_is_not_a_false_name_conflict(self):
        alias = self.root / 'alias'
        try:
            alias.symlink_to(self.skill.parent, target_is_directory=True)
        except OSError:
            self.fail('directory symlink unavailable: native alias coverage prerequisite')
        fixture = self.fixture(duplicate=True)
        text = fixture.read_text(encoding='utf-8').replace(json.dumps(str(self.root / 'other' / 'SKILL.md')),
                                                        json.dumps(str(alias / 'SKILL.md')))
        fixture.write_text(text, encoding='utf-8')
        result = self.prepare(fixture=fixture)
        self.assertTrue(result['cli']['available'])

    def test_windows_selected_path_case_does_not_change_native_identity(self):
        request = self.request()
        request['selection']['path'] = str(self.skill).upper()
        result = self.prepare(request)
        self.assertEqual(result['nativeInput'][1]['path'], str(self.skill))

    def test_invalid_origin_or_oversized_input_starts_no_query(self):
        for request in [{'selection': self.request()['selection']},
                        {**self.request(), 'originalRequest': 'x' * 70000}]:
            with self.subTest(size=len(json.dumps(request))):
                self.prepare(request, error='INVALID_INPUT')
                self.assertFalse(self.log.exists())

    def test_unfinished_piped_input_has_a_deadline_before_launch(self):
        fixture = self.fixture()
        process = subprocess.Popen([shutil.which('node'), str(MODULE), 'prepare', '--cwd', str(self.root),
                                    '--codex', str(fixture), '--deadline-ms', '100'],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            process.stdin.write(b'{')
            process.stdin.flush()
            process.wait(timeout=3)
            result = json.loads(process.stdout.read())
            self.assertEqual(result['error']['code'], 'INVALID_INPUT')
            self.assertFalse(self.log.exists())
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=3)
            process.stdin.close()
            process.stdout.close()
            process.stderr.close()

    def test_rpc_and_protocol_failures_close_the_owned_process(self):
        for mode in ['rpc-error', 'invalid', 'missing-skills']:
            with self.subTest(mode=mode):
                result = self.inventory(mode=mode, error='NATIVE_QUERY_FAILED')
                self.assertTrue(result['process']['stdinClosed'])
                self.assertTrue(result['process']['exitObserved'])

    def test_deadline_escalates_only_owned_process_and_reports_exit(self):
        result = self.inventory(mode='hang', timeout_ms=250, error='NATIVE_QUERY_FAILED')
        self.assertTrue(result['process']['stdinClosed'], result)
        self.assertTrue(result['process']['forced'], result)
        self.assertTrue(result['process']['exitObserved'], result)
        self.assertTrue(result['process']['closeObserved'], result)
        # Attempted query stage is not a receipt; the fixed peer records intake.
        self.assertTrue(self.log.is_file(), result)
        self.assertIn('initialize', self.native_methods())
        self.assertIn(result['process']['queryPhase'], ['initialize', 'initialized', 'skills-list'])
        self.assertGreaterEqual(result['process']['terminationElapsedMs'], 0)
        self.assertIsNone(result['process']['terminationError'])

    def test_tree_stop_keeps_exact_original_handle_until_helper_returns(self):
        script = r'''
const cp=require('node:child_process'), originalSpawn=cp.spawn, originalSync=cp.spawnSync;
let owner, observation=null, asynchronousStop=false;
cp.spawn=(file,args,options)=>{const child=originalSpawn(file,args,options);
 if(file.toLowerCase().endsWith('taskkill.exe'))asynchronousStop=true;else owner=child;
 return child;};
cp.spawnSync=(file,args,options)=>{const handle=owner._handle;
 const before=handle!==null&&owner.exitCode===null&&owner.signalCode===null;
 const result=originalSync(file,args,options);
 observation={before,after:owner._handle===handle&&owner.exitCode===null&&owner.signalCode===null,
  pidMatched:args[args.indexOf('/PID')+1]===String(owner.pid)};return result;};
require(process.argv[1]).inventory({cwd:process.argv[2],codexPath:process.argv[3],deadlineMs:250,cleanupMs:5000})
 .then(()=>{throw Error('fixture should time out')},error=>console.log(JSON.stringify({code:error.code,
  process:error.processState,observation,asynchronousStop})));
'''
        value = self.run_probe(script, self.fixture(mode='hang'))
        self.assertEqual(value['code'], 'NATIVE_QUERY_FAILED', value)
        self.assertFalse(value['asynchronousStop'])
        self.assertEqual(value['observation'], {'before': True, 'after': True, 'pidMatched': True})
        self.assertTrue(value['process']['exitObserved'])

    def test_uncompleted_stop_retains_unknown_and_safe_helper_diagnostics(self):
        # Deterministic failed OS-stop seam, never a timing-tolerance assertion.
        # The outer owned harness releases the actual fixed peer after capture.
        script = r"""
const cp=require('node:child_process');
cp.spawnSync=()=>({status:null,signal:'SIGTERM',error:{code:'ETIMEDOUT',message:'secret-helper-detail'}});
const originalKill=process.kill;
process.kill=(pid,signal)=>{if(pid<0)throw Object.assign(Error('secret-group-detail'),{code:'ESRCH'});
 return originalKill(pid,signal);};
require(process.argv[1]).inventory({cwd:process.argv[2],codexPath:process.argv[3],deadlineMs:250,cleanupMs:50})
 .then(()=>{throw Error('expected unknown cleanup');},e=>{console.log(JSON.stringify({code:e.code,process:e.processState}));
  setInterval(()=>{},1000);});
setTimeout(()=>process.exit(2),5000).unref();
"""
        with owned_process([shutil.which('node'), '-e', script, str(MODULE),
                            str(self.root), str(self.fixture(mode='quiet-hang'))],
                           text=True, encoding='utf-8', stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE) as process:
            # Keep the owner alive until the raw result and peer state have been
            # checked. Parent exit itself may otherwise change child lifetime.
            output = process.stdout.readline()
            self.assertTrue(output)
            self.assertNotIn('secret-', output)
            value = json.loads(output)
            self.assertTrue(self.log.is_file(), value)
            self.assertIn('initialize', self.native_methods())
            self.assertEqual(value['code'], 'CLEANUP_UNVERIFIED', value)
            self.assertFalse(value['process']['exitObserved'], value)
            self.assertFalse(value['process']['closeObserved'], value)
            self.assertTrue(value['process']['forced'], value)
            self.assertGreaterEqual(value['process']['terminationElapsedMs'], 0)
            self.assertIsNone(value['process']['terminationExitCode'])
            self.assertEqual(value['process']['terminationError'], 'ETIMEDOUT' if os.name == 'nt' else 'ESRCH')
            self.assertEqual(value['process']['terminationSignal'], 'SIGTERM' if os.name == 'nt' else None)
            if os.name == 'nt':
                self.assertGreater(process.fixture_controller.sample()['activeProcesses'], 1,
                                   ('raw unknown captured before Job finally released the fixture', value))

    def test_exited_owner_with_open_descendant_pipe_is_held_without_stale_pid_stop(self):
        fixture = self.fixture(mode='owner-exited')
        child_file = Path(str(self.log)+'.child')
        owner = owned_process([shutil.which('node'), str(MODULE), 'inventory', '--cwd',
            str(self.root), '--codex', str(fixture), '--deadline-ms', '1800', '--cleanup-ms', '300'],
            text=True, encoding='utf-8', stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        with owner as process:
            handle = None
            try:
                end = time.monotonic()+5
                while not child_file.exists() and time.monotonic() < end:
                    time.sleep(0.01)
                self.assertTrue(child_file.exists())
                pid = int(child_file.read_text())
                if os.name == 'nt':
                    import ctypes
                    from ctypes import wintypes
                    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
                    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
                    kernel.OpenProcess.restype = wintypes.HANDLE
                    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
                    kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
                    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
                    handle = kernel.OpenProcess(0x00100001, False, pid)
                    self.assertTrue(handle)
                else:
                    import select
                    import signal
                    handle = os.pidfd_open(pid)
                    poller = select.poll(); poller.register(handle, select.POLLIN)
                output, error = process.communicate(timeout=10)
                self.assertEqual(process.returncode, 1, error)
                value = json.loads(output)
                self.assertEqual(value['error']['code'], 'CLEANUP_UNVERIFIED')
                self.assertTrue(value['process']['exitObserved'])
                self.assertFalse(value['process']['closeObserved'])
                self.assertIsNone(value['process']['terminationAttempt'])
                self.assertFalse(value['process']['forced'])
                self.assertEqual(value['process']['descendantVerification'], 'unknown-launcher-exited-with-open-pipes')
                if os.name == 'nt':
                    self.assertEqual(kernel.WaitForSingleObject(handle, 0), 258)
                else:
                    self.assertFalse(poller.poll(0))
            finally:
                if handle is not None:
                    if os.name == 'nt':
                        try:
                            if kernel.WaitForSingleObject(handle, 0) != 0:
                                self.assertTrue(kernel.TerminateProcess(handle, 1))
                                self.assertEqual(kernel.WaitForSingleObject(handle, 1000), 0)
                        finally:
                            kernel.CloseHandle(handle)
                    else:
                        try:
                            if not poller.poll(0):
                                signal.pidfd_send_signal(handle, signal.SIGTERM)
                                self.assertTrue(poller.poll(1000))
                        finally:
                            os.close(handle)

    def test_timeout_reclaims_an_actual_owned_descendant(self):
        code, result = self.call('inventory', mode='tree', timeout_ms=250)
        self.assertEqual(code, 1)
        self.assertTrue(Path(str(self.log) + '.child').is_file(), result)
        self.assertTrue(result['process']['exitObserved'], result)
        self.assertTrue(result['process']['closeObserved'], result)
        self.assertEqual(self.last_fixture_resources['activeProcesses'], 0,
                         (result, self.last_fixture_resources))

    def test_linux_detached_group_waits_for_a_no_pipe_grandchild_to_exit(self):
        result = self.inventory(mode='group-tail-natural')
        self.assertTrue(Path(str(self.log) + '.grandchild').is_file())
        self.assertEqual(result['process']['processGroupState'], 'absent', result)
        self.assertFalse(result['process']['forced'], result)

    def test_completed_linux_query_retains_snapshot_after_owned_tail_cleanup(self):
        fixture = self.fixture(mode='group-tail-stuck', load_error=False)
        result = self.inventory('sample', fixture=fixture, cleanup_ms=700)
        self.assertEqual(result['skills'][0]['name'], 'sample')
        self.assertIn('Background discovery completion is unconfirmed.', result['nextStep'])
        self.assertEqual(result['catalogCoverage']['backgroundCompletion'], 'unconfirmed-after-owned-group-stop')
        process = result['process']
        self.assertTrue(process['exitObserved'] and process['closeObserved'] and process['forced'], result)
        self.assertEqual(process['exitCode'], 0, result)
        self.assertEqual(process['terminationScope'], 'after-native-exit', result)
        self.assertEqual(process['processGroupState'], 'absent', result)
        grandchild = int(Path(str(self.log) + '.grandchild').read_text())
        self.assertFalse(Path(f'/proc/{grandchild}').exists(), result)

        request = self.request()
        request['selection']['expectedSha256'] = hashlib.sha256(self.skill.read_bytes()).hexdigest()
        prepared = self.prepare(request, fixture=fixture, cleanup_ms=700)
        self.assertEqual(prepared['nativeInput'][1], {'type': 'skill', 'name': 'sample', 'path': str(self.skill)})
        self.assertEqual(prepared['source']['sha256'], request['selection']['expectedSha256'])
        self.assertFalse(prepared['cli']['available'], prepared)

    def test_completed_response_is_held_when_native_peer_exits_zero_only_after_signal(self):
        result = self.inventory(mode='group-exit-on-signal', cleanup_ms=700, error='NATIVE_QUERY_FAILED')
        self.assertNotIn('skills', result)
        process = result['process']
        self.assertEqual(process['exitCode'], 0, result)
        self.assertEqual(process['queryPhase'], 'complete', result)
        self.assertTrue(process['forced'], result)
        self.assertEqual(process['processGroupState'], 'absent', result)
        self.assertNotIn('terminationScope', process)

    def test_linux_no_pipe_grandchild_zombie_keeps_group_cleanup_unverified(self):
        import ctypes
        import select
        import signal
        prctl = ctypes.CDLL(None, use_errno=True).prctl
        original = ctypes.c_int()
        self.assertEqual(prctl(37, ctypes.byref(original), 0, 0, 0), 0)  # PR_GET_CHILD_SUBREAPER
        self.assertEqual(prctl(36, 1, 0, 0, 0), 0)  # Adopt, but do not reap until observation.
        pid = None
        pidfd = None
        try:
            fixture = self.fixture(mode='group-tail-stuck')
            command = [shutil.which('node'), str(MODULE), 'inventory', '--cwd', str(self.root),
                       '--codex', str(fixture), '--cleanup-ms', '700']
            completed = owned_run(command, text=True, encoding='utf-8', timeout=12)
            pid = int(Path(str(self.log) + '.grandchild').read_text())
            pidfd = os.pidfd_open(pid)
            poller = select.poll()
            poller.register(pidfd, select.POLLIN)
            self.assertEqual(completed.returncode, 1, completed.stdout)
            value = json.loads(completed.stdout)
            self.assertEqual(value['error']['code'], 'CLEANUP_UNVERIFIED', value)
            self.assertNotIn('skills', value)
            process = value['process']
            self.assertTrue(process['exitObserved'] and process['closeObserved'], value)
            self.assertEqual(process['processGroupState'], 'present', value)
            self.assertTrue(process['forced'], value)
            self.assertEqual(process['groupSample'], {'live': 0, 'zombies': 1}, value)
            self.assertTrue(poller.poll(0), value)
            stat = Path(f'/proc/{pid}/stat').read_text().rsplit(') ', 1)[1].split()
            self.assertEqual((stat[0], int(stat[2]), int(stat[3])),
                             ('Z', process['processGroupId'], process['processGroupId']))
        finally:
            if pidfd is not None:
                if not poller.poll(0):
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                os.waitpid(pid, 0)
                os.close(pidfd)
            self.assertEqual(prctl(36, original.value, 0, 0, 0), 0)



class NativeSkillCatalogTests(NativeStateMcpFixture, unittest.TestCase):
    def search_catalog(self, send, responses, arguments):
        request_id = send('tools/call', {**self.params, 'name': 'search_skill_catalog', 'arguments': arguments})
        response = responses.get(timeout=5)
        self.assertEqual(response['id'], request_id, response)
        return response['result']

    def test_readonly_catalog_prepares_a_pinned_native_item_without_delivering_source_or_starting_work(self):
        fixture, request = self.execution_skill()
        _, responses, send, _ = self.start_execution_wire(capability_cli=fixture)
        search = partial(self.search_catalog, send, responses)
        args = {'cwd': str(self.work), 'skillRequest': request}
        self.assertEqual(search(args)['structuredContent']['reason'], 'native-workspace-unavailable')
        self.catalog_workspace(send, responses)
        selection = request['selection']
        selection['firstSelection'] = {'origin': 'coordinator', 'sourceRef': 'fixture:method-choice'}
        reply = search(args)
        self.assertFalse(reply['isError'], reply)
        value = reply['structuredContent']
        self.assertEqual(value['skillItem'], {k: selection[k] for k in ('name', 'path')} | {'type': 'skill'})
        self.assertEqual(value['firstSelection'], selection['firstSelection'])
        self.assertEqual((value['sha256'], value['policySha256']),
                         (selection['expectedSha256'], selection['expectedPolicySha256']))
        self.assertNotIn('originalRequest', json.dumps(value))
        self.assertFalse(self.state.exists())
        for change, reason in (({'skillQuery': 'sample'}, 'explicit-workspace-and-skill-query-required'),
                               ({'cwd': str(self.root)}, 'native-workspace-mismatch')):
            self.assertEqual(search({**args, **change})['structuredContent']['reason'], reason)
        selection['expectedSha256'] = '0' * 64
        self.assertEqual(search(args)['structuredContent']['reason'], 'SOURCE_CHANGED')
        del selection['expectedPolicySha256']
        self.assertEqual(search(args)['structuredContent']['reason'], 'reviewed-skill-hashes-required')

    def test_default_explicit_skill_can_supply_verified_instructions_to_the_current_task(self):
        fixture, request = self.execution_skill()
        request['originalRequest'] = '继续核对发布候选的实际变更。'
        request['useInCurrentTask'] = True
        _, responses, send, _ = self.start_execution_wire(capability_cli=fixture)
        self.catalog_workspace(send, responses)
        search = partial(self.search_catalog, send, responses)
        args = {'cwd': str(self.work), 'skillRequest': request}

        reply = search(args)
        self.assertFalse(reply['isError'], reply)
        value = reply['structuredContent']
        path = request['selection']['path']
        self.assertEqual(value['reviewedSource'], {'path': path, 'text': Path(path).read_bytes().decode('utf-8')})
        self.assertEqual(value['skillItem'], {'type': 'skill', 'name': 'sample', 'path': path})
        self.assertFalse(value['originalMentionsSkill'])
        # The same unnamed follow-up can come after a reminder or an
        # independent choice. Loading identical instructions cannot decide who chose.
        self.assertEqual(value['firstSelection'], {'origin': 'unknown', 'sourceRef': None})
        for origin in ('user-named', 'user-reminder', 'coordinator', 'controller-preselected'):
            with self.subTest(first_selection=origin):
                first = {'origin': origin, 'sourceRef': f'fixture:{origin}'}
                request['selection']['firstSelection'] = first
                loaded = search(args)['structuredContent']
                self.assertFalse(loaded['originalMentionsSkill'])
                self.assertEqual(loaded['firstSelection'], first)
                self.assertEqual(loaded['reviewedSource'], value['reviewedSource'])
        self.assertFalse(self.state.exists())

        request['selection']['invocationReview']['disposition'] = 'personal-action-required'
        unavailable = search(args)
        self.assertTrue(unavailable['isError'], unavailable)
        self.assertEqual(unavailable['structuredContent']['reason'], 'SKILL_INVOCATION_RESTRICTED')
        self.assertNotIn('reviewedSource', unavailable['structuredContent'])

    def test_conflicting_workspaces_offer_current_task_review_only_in_the_executor(self):
        fixture, request = self.execution_skill()
        request['useInCurrentTask'] = True
        self.env['CODEX_CLI_PATH'] = str(fixture)
        _, responses, send, _ = self.start_execution_wire(direct=True)
        self.catalog_workspace(send, responses)
        self.catalog_workspace(send, responses, cwd=self.root)
        args = {'cwd': str(self.root/'unverified'), 'skillRequest': request}
        search = partial(self.search_catalog, send, responses)
        result = search(args)['structuredContent']
        self.assertEqual(result['workspaceObservation'], 'conflicting')
        self.assertNotIn('reviewedSource', result)
        recipe = result['reviewedSkillRead']
        lookup = search({'cwd': str(self.work), 'skillQuery': 'sample'})
        self.assertEqual(lookup['structuredContent']['reviewedSkillRead'], recipe)
        self.assertEqual(recipe['args'], ['prepare', '--cwd', '.', '--codex', str(fixture)])
        command = [self.node, recipe['helperPath'], *recipe['args']]

        def read():
            run = owned_run(command, cwd=self.work, input=json.dumps(request).encode())
            data = json.loads(run.stdout)
            self.assertEqual(run.returncode, int('error' in data))
            return data

        item = read()
        self.assertEqual(item['reviewedSource']['text'], Path(request['selection']['path']).read_bytes().decode())
        self.assertNotIn('originalRequest', item)
        request['selection']['invocationReview']['disposition'] = 'personal-action-required'
        self.assertEqual(read()['error']['code'], 'SKILL_INVOCATION_RESTRICTED')
        request['selection']['expectedSha256'] = '0' * 64
        self.assertEqual(read()['error']['code'], 'SOURCE_CHANGED')
        del request['selection']['expectedPolicySha256']
        self.assertEqual(read()['error']['code'], 'INVALID_INPUT')
        self.assertFalse(self.state.exists())

    def test_readonly_skill_catalog_uses_the_native_inventory_and_validates_its_scope(self):
        fixture, _ = self.execution_skill()
        self.env['CODEX_CLI_PATH'] = str(fixture)
        _, responses, send, legacy = self.start_execution_wire(direct=True)
        search = partial(self.search_catalog, send, responses)
        args = {'cwd': str(self.work), 'skillQuery': ['接续', 'unused description']}
        self.catalog_workspace(send, responses, turn_id='previous-turn')
        missing = search({**args, 'cwd': str(self.root/'unverified')})['structuredContent']
        self.assertEqual(missing['reason'], 'native-workspace-unavailable')
        self.assertEqual(missing['workspaceObservation'], 'not-observed')
        recipe = missing['inventoryRead']
        self.assertEqual(recipe['args'][:3], ['inventory', '--cwd', '.'])
        self.assertEqual(recipe['args'][-2:], ['--codex', str(fixture)])
        run = owned_run([self.node, recipe['helperPath'], *recipe['args']], cwd=self.work)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertTrue(os.path.samefile(json.loads(run.stdout)['cwd'], self.work))
        self.catalog_workspace(send, responses)
        result = search(args)
        self.assertFalse(result['isError'], result)
        value = result['structuredContent']
        previous = legacy('inventory', skillQuery=args['skillQuery'])['structuredContent']
        self.assertEqual(value['totalMatches'], 2)
        self.assertEqual(value['skills'], previous['skills'])
        self.assertEqual(json.loads(result['content'][0]['text']), value)
        self.assertNotIn('nativePreparation', value['skillUse'])
        empty = search({**args, 'skillQuery': 'no-such-native-match'})
        self.assertFalse(empty['isError'], empty)
        self.assertEqual(empty['structuredContent']['totalMatches'], 0)
        self.assertGreater(empty['structuredContent']['enabledSkillCount'], 0)
        before = self.files()
        for invalid, reason in (
                ({'cwd': str(self.work)}, 'explicit-workspace-and-skill-query-required'),
                ({**args, 'action': 'cancel'}, 'explicit-workspace-and-skill-query-required'),
                ({**args, 'skillQuery': []}, 'INVALID_INPUT'),
                ({**args, 'cwd': str(self.root/'missing')}, 'native-workspace-mismatch'),
                ({**args, 'cwd': str(self.root)}, 'native-workspace-mismatch')):
            with self.subTest(invalid=invalid):
                unavailable = search(invalid)
                self.assertTrue(unavailable['isError'], unavailable)
                detail = unavailable['structuredContent']
                self.assertEqual(detail['reason'], reason)
                self.assertNotIn('skills', detail)
                self.assertNotIn('inventoryRead', detail)
        if os.name == 'nt':
            network = search({**args, 'cwd': r'\\not-a-local-root\lookup'})
            self.assertEqual(network['structuredContent']['reason'], 'local-workspace-required')
        source = self.params['_meta']['x-codex-turn-metadata']
        self.catalog_workspace(send, responses, cwd=self.root)
        conflict = search(args)['structuredContent']
        self.assertEqual(conflict['reason'], 'native-workspace-unavailable')
        self.assertEqual(conflict['workspaceObservation'], 'conflicting')
        self.assertEqual(self.files(), before)
        call_id = self.params['_meta']['callId']
        self.catalog_workspace(send, responses, call_id=call_id)
        self.catalog_workspace(send, responses, cwd=self.root, call_id='separate-tool')
        self.assertEqual(search(args)['structuredContent'].get('totalMatches'), 2)
        before = self.files()
        self.assertEqual(search({**args, 'cwd': str(self.root)})['structuredContent']['reason'],
                         'native-workspace-mismatch')
        self.catalog_workspace(send, responses, cwd=self.root, call_id=call_id)
        self.assertEqual(search(args)['structuredContent']['workspaceObservation'], 'conflicting')
        source['turn_id'] = 'missing-workspace-turn'
        missing = self.root/'missing'
        self.catalog_workspace(send, responses, cwd=missing)
        self.assertEqual(search({**args, 'cwd': str(missing)})['structuredContent']['reason'], 'execution-directory-missing')
        source['thread_id'] = 'child-review'
        fallback = search(args)
        self.assertTrue(fallback['isError'], fallback)
        self.assertEqual(fallback['structuredContent']['reason'], 'shared-session-scope-requires-reconciliation')
        self.assertNotIn('reviewedSkillRead', fallback['structuredContent'])
        self.assertEqual(fallback['structuredContent']['inventoryRead']['args'],
                         ['inventory', '--cwd', str(self.work), '--skill-query', '接续', '--skill-query', 'unused description'])
        del source['turn_id']
        self.assertEqual(search(args)['structuredContent']['reason'], 'native-call-metadata-unavailable')
        self.assertEqual(self.files(), before)
        self.assertFalse(self.state.exists())

    def test_readonly_skill_catalog_leaves_an_owned_execution_untouched(self):
        contract = self.execution_contract()
        _, responses, send, execute = self.start_execution_wire()
        operation_id = self.execution_intake(execute, contract)
        # Changing a protected input would stop the execution if this lookup
        # passed through the ordinary execution observer.
        (self.work/'drain.json').write_text('changed quiescence evidence', encoding='utf-8')
        before = self.files()
        self.catalog_workspace(send, responses)
        result = self.search_catalog(send, responses, {'cwd': str(self.work), 'skillQuery': 'review'})
        self.assertFalse(result['isError'], result)
        self.assertEqual(self.files(), before)
        execute('inspect', operationId=operation_id)
        self.execution_at_phase(execute, operation_id, 'cancelled-held')
        self.assertNotEqual(self.files(), before)

    def test_readonly_skill_catalog_distinguishes_failed_native_list_from_zero_matches(self):
        fixture, _ = self.execution_skill(catalog_mode='foreign-cwd')
        _, responses, send, _ = self.start_execution_wire(capability_cli=fixture)
        self.catalog_workspace(send, responses)
        result = self.search_catalog(send, responses, {'cwd': str(self.work), 'skillQuery': 'sample'})
        self.assertTrue(result['isError'], result)
        value = result['structuredContent']
        self.assertEqual((value['state'], value['reason']), ('unavailable', 'NATIVE_QUERY_FAILED'))
        self.assertNotIn('totalMatches', value)
        self.assertTrue(value['process']['closeObserved'])
        self.assertFalse(self.state.exists())


# Applicability, not skips: these cases exercise Windows handles/path identity,
# or a retained native process identity only available on Windows/Linux pidfd.
if os.name != 'nt':
    for name in ('test_windows_selected_path_case_does_not_change_native_identity',
                 'test_tree_stop_keeps_exact_original_handle_until_helper_returns',
                 'test_timeout_reclaims_an_actual_owned_descendant'):
        delattr(CodexCapabilitiesTests, name)
if os.name != 'nt' and not hasattr(os, 'pidfd_open'):
    delattr(CodexCapabilitiesTests, 'test_exited_owner_with_open_descendant_pipe_is_held_without_stale_pid_stop')
if sys.platform == 'linux':
    # The direct-launcher failed-stop seam is superseded on Linux by the
    # observed retained group and no-pipe negative case under a live owner.
    delattr(CodexCapabilitiesTests, 'test_uncompleted_stop_retains_unknown_and_safe_helper_diagnostics')
else:
    for name in ('test_linux_detached_group_waits_for_a_no_pipe_grandchild_to_exit',
                 'test_completed_linux_query_retains_snapshot_after_owned_tail_cleanup',
                 'test_completed_response_is_held_when_native_peer_exits_zero_only_after_signal'):
        delattr(CodexCapabilitiesTests, name)
if sys.platform != 'linux' or not hasattr(os, 'pidfd_open'):
    delattr(CodexCapabilitiesTests, 'test_linux_no_pipe_grandchild_zombie_keeps_group_cleanup_unverified')

if __name__ == '__main__':
    unittest.main()
