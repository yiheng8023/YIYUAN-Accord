'use strict';
// Fixed local protocol fixture. No model, network, credentials or user settings.
const readline = require('node:readline');
const fs = require('node:fs');
const logPath = process.argv[2], largePages = process.argv[3] === 'policy-readonly-paged';
const notice = /^(?<replacement>replacement-)?terminal-(?<view>summary|full)-(?<change>[a-z]+)-(?<turn>[123])$/
  .exec(process.argv[3])?.groups;
const paged = largePages || notice?.view === 'summary';
// The concurrent-scope fixture has a separate host per independent task.
// A recovery reader in the other fixtures reopens its original target.
const separate = process.argv[3] === 'independent-writers';
const targetId = separate ? 'wire-target-' + process.pid : 'wire-target';
const replacement = /^replacement-(initialize|requirements|resume)-(target|other)$/.exec(process.argv[3]);
const closing = /^(replacement-)?(intakeclose|finalclose)-(target|other|partial)$/.exec(process.argv[3]);
const simultaneous = /^replacement-revise-(created|connected|resumed)-(early|close)-(target|other)$/.exec(process.argv[3]);
const interrupted = /^(write-interrupted|late-write-on-close|write-ack-loss):(target|other|steer|partial)$/.exec(process.argv[3]);
const interruptedCause = process.argv[3] === 'interrupted-cause';
const mode = interrupted?.[1] || (interruptedCause && 'write-interrupted') || (separate || simultaneous || closing?.[1] || replacement || notice?.replacement
  ? 'workspace-write' : paged ? 'policy-readonly' : process.argv[3]);
if (['owned-tree', 'exited-parent'].includes(mode)) {
  const child = require('node:child_process').spawn(process.execPath, ['-e', 'setInterval(()=>{},1000)'],
    {stdio: mode === 'exited-parent' ? ['ignore', process.stdout, process.stderr] : 'ignore', windowsHide: true, detached: true});
  fs.writeFileSync(logPath + '.child', String(child.pid));
}
let turn = !separate && fs.existsSync(logPath) ? fs.readFileSync(logPath, 'utf8').trim().split('\n').filter(line => JSON.parse(line).method === 'turn/start').length : 0;
const historyPath = logPath + (separate ? '.' + targetId : '') + '.turns.json';
const history = () => fs.existsSync(historyPath) ? JSON.parse(fs.readFileSync(historyPath, 'utf8')) : [];
const send = value => process.stdout.write(JSON.stringify(value) + '\n');
const rl = readline.createInterface({input: process.stdin});
let lateWrite = null;
function noticeDuringStop(point) {
  if (!simultaneous || simultaneous[2] !== point) return;
  if (simultaneous[1] === 'created' ? turn !== 0 : turn !== 1 || !replacementPeer) return;
  send({method:'thread/queue/changed', params:{threadId: simultaneous[3] === 'target' ? targetId : 'other'}});
}
const replacementPeer = turn > 0;
rl.on('line', async line => {
  const request = JSON.parse(line);
  fs.appendFileSync(logPath, JSON.stringify({id: request.id ?? null, method: request.method,
    threadId: request.params?.threadId ?? null, params: request.params}) + '\n');
  if (replacement && turn > 0 && request.method ===
      ({initialize:'initialize', requirements:'configRequirements/read', resume:'thread/resume'})[replacement[1]]) {
    send({method:'thread/queue/changed', params:{threadId: replacement[2] === 'target' ? targetId : 'other'}});
  }
  if (request.method === 'initialize') {
    if (simultaneous?.[1] === 'connected') noticeDuringStop('early');
    if (mode === 'reader-queue-open') send({method:'thread/queue/changed', params:{threadId:targetId}});
    if (mode === 'reader-start-cancel') { fs.writeFileSync(logPath + '.reader-initializing', 'entered'); return; }
    return send({id: request.id, result: {platformFamily: 'fixture'}});
  }
  if (request.method === 'initialized') return;
  if (request.method === 'thread/start') noticeDuringStop('early');
  if (request.method === 'thread/start') return send({id: request.id, result: {
    thread: {id: targetId, ephemeral: false, status: {type: 'idle'}},
    cwd: process.cwd(), model: 'fixture', approvalPolicy: 'never', sandbox: {type: 'readOnly'}}});
  if (request.method === 'configRequirements/read') return send({id: request.id, result: {
    requirements: mode === 'requirements-deny' ? {allowedSandboxModes: ['read-only']} : null}});
  if (request.method === 'thread/resume' && mode === 'resume-ack-loss') return;
  if (request.method === 'thread/resume' && mode === 'receive-during-resume')
    send({method: 'thread/queue/changed', params: {threadId:targetId}});
  if (request.method === 'thread/resume' && simultaneous?.[1] === 'resumed') noticeDuringStop('early');
  if (request.method === 'thread/resume') return send({id: request.id, result: {
    thread: {id: targetId, ephemeral: false, status: {type: 'idle'}}, cwd: process.cwd(),
    model: 'fixture', approvalPolicy: 'never', sandbox: mode === 'policy-missing' ? undefined : mode === 'policy-readonly' ? {type: 'readOnly'} :
      {type: 'workspaceWrite', writableRoots: mode === 'policy-extra-root' ? [require('node:path').dirname(process.cwd())] : [],
      networkAccess: mode === 'policy-network', excludeSlashTmp: true, excludeTmpdirEnvVar: true}}});
  if (paged && request.method === 'thread/turns/list' && fs.existsSync(logPath + '.wait-for-source')) {
    fs.renameSync(logPath + '.wait-for-source', logPath + '.reading-page');
    const end = Date.now() + 6000;
    while (!fs.existsSync(logPath + '.source-updated')) {
      if (Date.now() >= end) throw Error('no source update during page read');
      await new Promise(resolve => setTimeout(resolve, 5));
    }
  }
  if (paged && request.method === 'thread/turns/list') {
    const rows = history(), index = Number(request.params.cursor || 0);
    const data = rows.slice(index, index + 1).map(row => ({...row, itemsView:'full'}));
    return send({id: request.id, result: {data, nextCursor:index+1<rows.length ? String(index+1) : null}});
  }
  // Change a selected output only while the receiver is reading history.
  if (mode === 'workspace-write' && request.method === 'thread/read' && request.params.includeTurns &&
      fs.existsSync(logPath + '.drift')) {
    fs.renameSync(logPath + '.drift', logPath + '.observed');
    fs.writeFileSync(require('node:path').join(process.cwd(), 'review.json'), 'separate edit');
  }
  if (mode === 'reader-queue-review' && request.method === 'thread/read' &&
      fs.existsSync(logPath + '.reader-reviewed')) {
    send({method:'thread/queue/changed', params:{threadId:targetId}});
  }
  if (request.method === 'thread/read') return send({id: request.id, result: {
    thread: {id: targetId, ephemeral: false, status: {type: mode === 'target-still-active' ? 'active' : 'idle'},
      ...(paged ? {historyMode:'paginated',turns:request.params.includeTurns ? history() : []} : request.params.includeTurns ? {turns: history()} : {})}}});
  if (request.method === 'turn/start') {
    if (mode === 'lost-turn-receipt') return; // Unknown dispatch, never a replay fixture.
    const turnId = 'wire-turn-' + (++turn);
    const change = notice?.turn === String(turn) ? notice.change : null;
    const start = (id, content, threadId = targetId) => send({method:'item/started',
      params:{threadId,turnId,item:{type:'userMessage',id,content}}});
    const raw = input => send({method:'rawResponseItem/completed',params:{threadId:targetId,turnId,
      item:{type:'message',role:'user',id:'response-'+turn,
        content:input.filter(p=>p.type==='text').map(p=>({type:'input_text',text:p.text}))}}});
    if (change === 'echoskill') {
      raw(request.params.input);
      start('user-item-'+turn, request.params.input);
    }
    if (['workspace-write', 'write-ack-loss', 'write-interrupted'].includes(mode) && request.params.sandboxPolicy?.type === 'workspaceWrite') {
      fs.writeFileSync(require('node:path').join(process.cwd(), 'review.json'), JSON.stringify({fixture: true, turn}));
    }
    if (mode === 'write-ack-loss' && turn === 2) return;
    const ack = {id: request.id, result: {turn: {id: turnId}}};
    if (change === 'ackfailed') ack.result.turn.status = 'failed';
    if (change === 'ackactive') ack.result.turn.status = 'inProgress';
    if (change === 'ackcomplete') ack.result.turn.status = 'completed';
    const ownerStop = mode === 'receipt-owner' && turn === 1;
    // These conflicts test a verified terminal with stale history. Deliver it
    // before the ACK so a slow history write cannot turn this into the
    // separate 'unfinished' case, where the monitor must retain the turn.
    const completedConflict = ['steer', 'newid', 'raw', 'repeat', 'partial', 'revised'].includes(change);
    const buffered = completedConflict || ownerStop || mode === 'receipt-intake' && turn === 1 ||
      mode === 'receipt-supplement' && turn === 2;
    if (!buffered) send(ack);
    if (mode === 'receipt-unfinished') return;
    if (mode === 'late-write-on-close' && request.params.sandboxPolicy?.type === 'workspaceWrite') {
      lateWrite = {id: turnId, turn}; return; // ACK received, real file effect deliberately still pending.
    }
    // The host may agree with itself but differ from the original request.
    if (change === 'alltext') request.params.input.at(-1).extra = [];
    if (change === 'allskill') request.params.input.find(part => part.type === 'skill').extra = [];
    const annotations = change === 'camel' ? {textElements: []} : {text_elements: []};
    send({method: 'item/completed', params: {threadId: targetId, turnId,
      item: {id: 'user-item-' + turn, type: 'userMessage', content: request.params.input.map(item =>
        item.type === 'text' ? {...item, ...annotations} : item)}}});
    if (mode === 'silent-continuation' && turn === 2) {
      const completed = {id: turnId, status: 'completed'};
      const items = [{id: 'user-item-2', type: 'userMessage', content: request.params.input}];
      fs.writeFileSync(historyPath, JSON.stringify([...history(), {...completed, items}]));
      return send({method: 'turn/completed', params: {threadId: targetId, turn: completed}});
    }
    // The stored thread and terminal still show only the original user item.
    const pause = [{type:'text',text:'Pause this work.'}];
    if (change === 'echo' || change === 'repeat') raw(request.params.input);
    if (change === 'echo') start('user-item-'+turn, request.params.input);
    if (change === 'repeat') raw(request.params.input);
    if (change === 'newid') start('another', request.params.input);
    if (change === 'raw') raw(pause);
    if (change === 'partial') raw(request.params.input.slice(-1));
    if (change === 'revised') raw([...request.params.input.slice(0,-1), ...pause]);
    if (change === 'other') start('another', pause, 'other');
    if (change === 'steer' || change === 'unfinished') start('another', pause);
    if (change === 'unfinished') return;
    // Each large page is over half the frame budget. Publish its padding
    // once as a completed item so it cannot masquerade as an unseen reply.
    const padding = largePages && {type:'reasoning',id:'padding-'+turn,summary:['x'.repeat(540000)],content:[]};
    if (padding) send({method:'item/completed', params:{threadId:targetId, turnId, item:padding}});
    const bytes = Buffer.from(JSON.stringify({method: 'item/completed', params: {
      threadId: targetId, turnId, item: {id: 'item-' + turn, type: 'agentMessage', text: '固定协议测试：未调用模型。'}}}) + '\n');
    // Split inside the first Chinese codepoint, across separate stream writes.
    const split = bytes.indexOf(Buffer.from('固定')) + 1;
    process.stdout.write(bytes.subarray(0, split));
    setTimeout(() => {
      process.stdout.write(bytes.subarray(split));
      const completed = {id: turnId, status: ownerStop || (mode === 'write-interrupted' && turn === 2) ? 'interrupted' : 'completed'};
      if (interruptedCause && turn === 2) completed.error = {message:'original interruption'};
      if (ownerStop) send({method:'item/tool/requestUserInput', id: 'pending-owner', params:{threadId:targetId, turnId}});
      const items = [{type: 'userMessage', id: 'user-item-' + turn, content: request.params.input},
        ...(padding ? [padding] : []),
      {type:'agentMessage', id:'item-' + turn, text:'固定协议测试：未调用模型。'}];
      if (mode === 'received-reply-' + turn) items[1].text = 'Hold the handoff until the original is available.';
      if (mode === 'received-id-' + turn) items[1].id = 'another-reply';
      if (mode === 'received-effect-' + turn) items.push({type:'fileChange', id:'extra-effect', status:'completed'});
      if (change === 'history') items[0].content[0].textElements = [];
      fs.writeFileSync(historyPath, JSON.stringify([...history(), {...completed, items}]));
      // Vary the terminal independently of the item stream and saved history.
      if (notice) {
        const full = notice.view === 'full';
        const shown = structuredClone(full || change === 'order' ? items : items.slice(-1));
        if (full) completed.itemsView = 'full';
        if (change === 'reply') shown.at(-1).text = 'Stop pending confirmation.';
        if (change === 'id') shown.at(-1).id = 'different-item';
        if (change === 'effect') shown.push({type:'fileChange', id:'extra-effect', status:'completed'});
        if (change === 'order') shown.reverse();
        if (change === 'omission') shown.shift();
        if (change === 'extra') shown[0].content[0].extra = [];
        if (change === 'mixed') Object.assign(shown[0].content[0], {text_elements: [], textElements: [{}]});
        if (change === 'empty') shown[0].content[0].textElements = [];
        completed.items = shown;
      }
      if (turn === 1 && mode === 'receive-queue')
        send({method: 'thread/queue/changed', params: {threadId:targetId}});
      if (turn === 2 && ['receive-goal', 'receive-peer'].includes(mode))
        send({method: 'thread/goal/updated', params: {threadId:mode === 'receive-peer' ? 'another' : targetId}});
      send({method: 'turn/completed', emittedAtMs: Date.now(), params: {threadId: targetId, turn: completed}});
      if (buffered) send(ack); // No clock race between a monitor timeout and terminal delivery.
    }, 5);
    return;
  }
  send({id: request.id, error: {code: -32601, message: 'unsupported fixture method'}});
});
rl.on('close', () => {
  noticeDuringStop('close');
  if (interrupted && turn === 2) {
    const delivery = interrupted[2];
    if (delivery === 'partial') process.stdout.write('{"method":"thread/queue/');
    else if (delivery === 'steer') send({method:'item/completed', params:{threadId:targetId, turnId:'wire-turn-2',
      item:{type:'userMessage', id:'additional', content:[{type:'text', text:'Please stop.'}]}}});
    else send({method:'thread/queue/changed', params:{threadId:delivery === 'target' ? targetId : 'other'}});
  }
  if (mode === 'reader-queue-close' || mode === 'reader-queue-other')
    send({method:'thread/queue/changed', params:{threadId:mode === 'reader-queue-close' ? targetId : 'another'}});
  if (closing && turn === (closing[2] === 'intakeclose' ? 1 : 3)) {
    if (closing[3] === 'partial') process.stdout.write('{"method":"thread/queue/');
    else send({method:'thread/queue/changed', params:{threadId: closing[3] === 'target' ? targetId : 'other'}});
  }
  if (lateWrite) {
    fs.writeFileSync(require('node:path').join(process.cwd(), 'review.json'),
      JSON.stringify({fixture: true, turn: lateWrite.turn, timing: 'after-stdin-close'}));
    fs.writeFileSync(historyPath, JSON.stringify([...history(), {id: lateWrite.id, status: 'interrupted'}]));
    fs.appendFileSync(logPath, JSON.stringify({method: 'fixture/late-effect', turnId: lateWrite.id}) + '\n');
  }
  if (mode === 'exited-parent') process.exit(0);
  if (mode === 'hang-on-eof' || mode === 'owned-tree') setInterval(() => {}, 1000);
});
