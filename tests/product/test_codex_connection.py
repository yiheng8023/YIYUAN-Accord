"""Codex native connection and task-state MCP transport."""
from copy import deepcopy
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tests.product.test_native_state_mcp import BRIDGE, NativeStateMcpFixture, read_fixture_json

MODULE = ROOT / 'runtime' / 'codex-connection.cjs'


NODE_SCENARIO = r'''
const {PassThrough, Writable} = require('node:stream');
const {performance} = require('node:perf_hooks');
const {createOwnedAppServerConnection,CONTEXT_OBSERVATION_TOOL} = require(process.argv[1]);
const out = new PassThrough(); let writes=[];
const input = new Writable({write(c,e,done){writes.push(c.toString());done();}});
const options={stdin:input,stdout:out,connectionId:'c1',hostVersion:'v1',maxJournalBytes:process.argv[2]?Number(process.argv[2]):undefined,maxMessageBytes:process.argv[3]==='oversize'?128:undefined};
const c=createOwnedAppServerConnection(options);
const until=(ms=300)=>performance.now()+ms;
const emit=(v, split=false)=>{const b=Buffer.from(JSON.stringify(v)+'\n'); if(split){out.write(b.subarray(0,3));out.write(b.subarray(3));}else out.write(b)};
(async()=>{let r={}; try {
 if(process.argv[3]==='success'){
  const p=c.transport.request('thread/start',{},until()); emit({jsonrpc:'2.0',id:'accord-owned:1',result:{thread:{id:'t1'},model:'m1'}},true); await p;
  await c.transport.notify('initialized',{},until()); emit({method:'turn/started',params:{threadId:'t1',turn:{id:'u1'}}}); emit({method:'thread/tokenUsage/updated',params:{threadId:'t1',turnId:'u1',tokenUsage:{modelContextWindow:1000,last:{totalTokens:100}}}}); const context=c.context('t1','u1',1000);
  emit({jsonrpc:'2.0',id:9,method:'item/tool/call',params:{threadId:'t1',turnId:'u1',callId:'x',tool:'accord_request_handoff',arguments:{reason:'r'}}});
  const q=await c.receiveRequest(x=>x.id===9,until()); let got=[]; const ch=c.proposalChannel(q,()=>({scopeRef:'s',authorityRef:'a',stateRef:'z',writerThreadId:'t1'})); const clone=JSON.parse(JSON.stringify(q)); const stop=ch.subscribe(x=>got.push(x.method),clone);
  await ch.respond({jsonrpc:'2.0',id:9,result:{ok:true}},until()); emit({method:'item/completed',params:{threadId:'t1',turnId:'u1',item:{id:'x'}}}); emit({method:'turn/completed',params:{threadId:'t1',turn:{id:'u1',status:'completed'}}});
  const term=await c.transport.waitTerminal('t1','u1',until()); stop(); let duplicate=null; try{await ch.respond({id:9,result:{}},until())}catch(e){duplicate=e.message}; r={got,term,writes,duplicate,context};
 } else if(process.argv[3].startsWith('guard-')){
  const threadId='main',turnId='turn';
  const proposal=process.argv[3]==='guard-proposal';
  async function bind(id,method,model='m') {
    const start=c.transport.request(method,{threadId:id},until());
    emit({id:JSON.parse(writes.at(-1)).id,result:{thread:{id},model}});
    await start;
  }
  await bind(threadId,'thread/start');
  const event=proposal ? {id:5,method:'item/tool/call',params:{threadId,turnId,callId:'p'}} :
    {method:'turn/completed',params:{threadId,turn:{id:turnId,status:'completed'}}};
  emit(event);
  const anchor=proposal?await c.receiveRequest(v=>v.id===5,until()):event;
  const observe=()=>proposal?c.proposalGuard(anchor):c.completedTurnGuard(anchor);
  function check(make){try {make()();return true}catch {return false}}
  const early=observe();
  await bind('unrelated','thread/resume','m2');
  await bind(threadId,'thread/read','m2');
  r.same=[check(()=>early),check(observe)];
  await bind(threadId,'thread/resume','m2');
  r.changed=[check(()=>early),check(observe)];
  } else if(process.argv[3].startsWith('receipt-')){
    const edge=process.argv[3].slice(8), threadId='source', turnId='turn';
    const descriptor=Object.getOwnPropertyDescriptor(c.transport.request,'ownedSourceTurnState');
    const read=()=>{try{return descriptor.value(threadId,turnId)}catch{return 'threw'}};
    r.readOnly=!descriptor.writable&&!descriptor.configurable&&!descriptor.enumerable;
    const started=c.transport.request('turn/start',{threadId,input:[{type:'text',text:'draft'}]},until());
    emit({id:JSON.parse(writes[0]).id,result:{turn:{id:turnId,status:'inProgress'}}});
    await started;
    r.active=read();
    if (edge==='prior') {
      emit({id:3,method:'approval/request',params:{threadId,turnId}});
      const request=await c.receiveRequest(x=>x.id===3,until());
      await c.respondRequest(request,{result:{decision:'decline'}},until());
    }
    const end=status=>emit({method:'turn/completed',...(edge==='request'?{id:12}:{}),
      params:{threadId,turn:{id:turnId,status}}});
    if (edge!=='missing') end('interrupted');
    if (edge==='conflict') end('completed');
    if (edge==='evicted') emit({method:'other',params:{data:'x'.repeat(400)}});
    if (edge==='error') out.emit('error',new Error('failed stream'));
    else out.emit('end');
    const before=writes.length;
    try { c.targetTurnState(threadId,turnId); r.live=true; } catch { r.live=false; }
    r.after=read();
    c.close();
    r.closed=read();
    r.writes=writes.length-before;
  } else if(process.argv[3].startsWith('terminal-')){
    const threadId='t',turnId='d', mode=process.argv[3].slice(9);
    async function call(method,params,result){
      const pending=c.transport.request(method,params,until());
      emit({id:JSON.parse(writes.at(-1)).id,result});
      await pending;
    }
    const input=[{type:'text',text:'Draft.'}], a={type:'userMessage',id:'a',content:input};
    const b={...a,id:'b',content:[{type:'text',text:'Pause.'}]};
    await call('thread/start',{},{thread:{id:threadId},model:'m'});
    await call('turn/start',{threadId,input},{turn:{id:turnId,status:'inProgress',items:mode==='tail'?[a]:[]}});
    emit({method:'turn/started',params:{threadId,turn:{id:turnId}}});
    const notice=(method,item)=>emit({method,params:{threadId,turnId,item}});
    const seen=['tail','ordered','reversed','changed','echoes','raw-order','start-order','same'].includes(mode);
    const single=['one','raw-pause','started-pause','raw-repeat','no-stream','raw-only'].includes(mode);
    const users=single?[a]:mode==='duplicate'?[a,a]:mode==='same'?[a,{...b,content:input}]:[a,b];
    const raw=item=>notice('rawResponseItem/completed',{type:'message',role:'user',id:'raw-'+item.id,
      content:item.content.map(part=>({type:'input_text',text:part.text}))});
    if (mode==='started-pause') notice('item/started',{...b,id:'a'});
    if (mode==='start-order'||mode==='echoes')
      for (const item of mode==='start-order'?[b,a]:[a,b]) notice('item/started',{...item,completedAtMs:null});
    if (seen||['raw-pause','started-pause','raw-repeat','duplicate'].includes(mode))
      for (const item of users) notice('item/completed',item);
    if (mode==='raw-pause'||mode==='raw-only'||mode==='echoes') raw(b);
    if (mode==='raw-order'||mode==='raw-repeat') { raw(mode==='raw-order'?b:a); raw(a); }
    if (mode==='no-stream') raw(a);
    emit({method:'thread/tokenUsage/updated',params:{threadId,turnId,
      tokenUsage:{modelContextWindow:1000,last:{totalTokens:100}}}});
    r.live=c.context(threadId,turnId,1000).state;
    const summary=mode==='tail'||mode==='only'?[b]:mode==='reversed'?[b,a]:
      mode==='changed'?[a,{...b,content:input}]:users;
    const turn={id:turnId,status:'completed',items:summary,
      itemsView:mode==='tail'?'summary':'full'};
    const terminal={method:'turn/completed',params:{threadId,turn}};
    emit(terminal);
    r.state=c.completedTurnContext(terminal,1000).state;
    try { c.transport.ownedSourceGuard(terminal)(); r.retain=true; } catch { r.retain=false; }
    try {
      c.transport.ownedSourceGuard(terminal,true)({...turn,items:users,itemsView:'full'});
      r.history=true;
    } catch { r.history=false; }
  } else if(process.argv[3]==='late-usage'){
    const threadId='t';
    async function run(name,tail) {
      const turnId=name;
      const report=(last,total)=>emit({method:'thread/tokenUsage/updated',params:{threadId,turnId,tokenUsage:{
        modelContextWindow:10000,last:{totalTokens:last},...(total===null?{}:{total:{totalTokens:total}})}}});
      emit({method:'turn/started',params:{threadId,turn:{id:turnId}}});
      if(name==='legacy') report(4000,null);
      else {report(4000,10000); report(9000,19000);}
      if(!['legacy','lost','recovered'].includes(name)) for (const method of ['item/started','item/completed']) {
        emit({method,params:{threadId,turnId,item:{type:'userMessage',id:'changed'}}});
        if(method==='item/started') report(1000,20000);
      }
      for(const pair of tail) report(...pair);
      const sample=c.context(threadId,turnId,1000);
      emit({method:'turn/completed',params:{threadId,turn:{id:turnId,status:'completed'}}});
      const end=await c.transport.waitTerminal(threadId,turnId,until());
      r[name]=[sample,c.completedTurnContext(end,1000)].map(s=>[s.state,s.occupancy]);
    }
    const started=c.transport.request('thread/start',{},until());
    emit({id:JSON.parse(writes.at(-1)).id,result:{thread:{id:threadId},model:'m1'}});
    await started;
    await run('earlier',[[4000,10000]]);
    await run('repeated',[[1000,20000]]);
    await run('missing',[[3000,null]]);
    await run('advanced',[[3000,23000],[4000,10000]]);
    await run('flat',[[1000,21000]]);
    await run('conflict',[[3000,23000],[1000,23000]]);
    await run('lost',[[1000,null]]);
    await run('recovered',[[1000,null],[2500,21500]]);
    await run('legacy',[[1500,null]]);
 } else if(process.argv[3]==='resume-context'){
  const threadId='t1';
  async function bind(method,model) {
    const started=c.transport.request(method,method==='thread/resume'?{threadId}:{},until());
    emit({id:JSON.parse(writes.at(-1)).id,result:{thread:{id:threadId},model}});
    await started;
  }
  function usage(turnId,totalTokens) {
    emit({method:'turn/started',params:{threadId,turn:{id:turnId}}});
    emit({method:'thread/tokenUsage/updated',params:{threadId,turnId,
      tokenUsage:{modelContextWindow:1000,last:{totalTokens}}}});
  }
  async function ask(id,turnId) {
    emit({id,method:'item/tool/call',params:{threadId,turnId,callId:'call-'+id,
      tool:CONTEXT_OBSERVATION_TOOL.name,arguments:{}}});
    const q=await c.receiveRequest(v=>v.id===id,until());
    return (await c.replyContext(q,until())).observation;
  }
  await bind('thread/start','m1');
  usage('old',100);
  r.before=c.context(threadId,'old',1000);
  // Rejoin a thread without receiving the previous turn's terminal notification.
  await bind('thread/resume','m2');
  r.missing=c.context(threadId,'old',1000);
  r.replyMissing=await ask(9,'old');
  emit({method:'thread/settings/updated',params:{threadId,threadSettings:{model:'retired'}}});
  await bind('thread/resume','m3');
  usage('new',240);
  r.current=c.context(threadId,'new',1000);
  r.replyCurrent=await ask(10,'new');
 } else if(process.argv[3]==='timeout'){try{await c.receiveRequest(()=>true,until(5))}catch(e){r.timeout=e.message;r.timeoutCode=e.code}; out.end(); await new Promise(x=>setTimeout(x,5)); r.broken=c.context('x','y',5).reason;
 } else if(process.argv[3]==='bad'){out.write(Buffer.from('{bad}\n')); await new Promise(x=>setTimeout(x,5)); r={reason:c.context('x','y',5).reason};
 } else if(process.argv[3]==='context-missing'){emit({method:'turn/started',params:{threadId:'t1',turn:{id:'u1'}}}); emit({method:'thread/tokenUsage/updated',params:{threadId:'t1',turnId:'u1',tokenUsage:{modelContextWindow:1000,last:{totalTokens:2}}}}); r={reason:c.context('t1','u1',1000).reason};
 } else if(process.argv[3]==='close-pending'){const rpc=c.transport.request('thread/read',{},until(60000)).catch(e=>e.message);const terminal=c.transport.waitTerminal('t','u',until(60000)).catch(e=>e.message);c.close();r={rpc:await rpc,terminal:await terminal};
 } else if(process.argv[3]==='stdin-error'){try{await c.transport.notify('x',{},NaN)}catch(e){r.invalid=e.message};input.destroy(new Error('write failed'));try{await c.transport.notify('initialized',{},until())}catch(e){r.error=e.message}
 } else if(process.argv[3]==='evict'){emit({jsonrpc:'2.0',id:3,method:'item/tool/call',params:{threadId:'t',turnId:'u',callId:'x',tool:'a',arguments:{reason:'r'}}});const q=await c.receiveRequest(()=>true,until());emit({method:'notice',params:{padding:'x'.repeat(100)}});try{const ch=c.proposalChannel(q,()=>({}));ch.subscribe(()=>{},q)}catch(e){r.error=e.message}
 } else if(process.argv[3].startsWith('context-tool')){
  const scenario=process.argv[3];
  if(scenario!=='context-tool-unknown'){
    const p=c.transport.request('thread/start',{},until());emit({id:'accord-owned:1',result:{thread:{id:'t'},model:'native-model'}});await p;
    emit({method:'turn/started',params:{threadId:'t',turn:{id:'u'}}});emit({method:'thread/tokenUsage/updated',params:{threadId:'t',turnId:'u',tokenUsage:{modelContextWindow:1000,last:{totalTokens:100}}}});
  }
  const argumentsValue=scenario==='context-tool-override'?{threadId:'foreign',maxAgeMs:1000}:scenario==='context-tool-invalid-age'?{maxAgeMs:-1}:{};
  emit({id:9,method:'item/tool/call',params:{threadId:'t',turnId:'u',callId:'x',tool:CONTEXT_OBSERVATION_TOOL.name,namespace:scenario==='context-tool-namespace'?'foreign':null,arguments:argumentsValue}});
  const q=await c.receiveRequest(()=>true,until());const before=writes.length;
  try{r.payload=await c.replyContext(q,until());}catch(e){r.error=e.message}
  r.sent=writes.length-before;
  if(r.sent){r.response=JSON.parse(writes[writes.length-1]);try{await c.replyContext(q,until())}catch(e){r.duplicate=e.message}}
  r.totalAfter=writes.length-before;
 } else if(process.argv[3]==='expired-reply'){emit({id:9,method:'item/tool/call',params:{threadId:'t',turnId:'u',callId:'x'}});const q=await c.receiveRequest(()=>true,until());const ch=c.proposalChannel(q,()=>({}));try{await ch.respond({id:9,result:{}},performance.now()-1)}catch(e){r.expired=e.message}r.before=writes.length;await ch.respond({id:9,result:{}},until());r.after=writes.length;
 } else if(process.argv[3]==='null-error'){const p=c.transport.request('thread/read',{},until()).catch(e=>e.message);emit({id:'accord-owned:1',error:null});r={error:await p};
 } else if(process.argv[3]==='oversize'){out.write(Buffer.alloc(1024*1024,65));r={reason:c.context('t','u',100).reason,attached:out.listenerCount('data')};
 } else if(process.argv[3]==='stream-replacement'){let foreignWrites=0;options.stdin=new Writable({write(c,e,done){foreignWrites++;done();}});await c.transport.notify('initialized',{},until());r={original:writes.length,foreign:foreignWrites};
 } else if(process.argv[3]==='listener-error'){emit({id:9,method:'item/tool/call',params:{threadId:'t',turnId:'u',callId:'x'}});const q=await c.receiveRequest(()=>true,until());c.proposalChannel(q,()=>({})).subscribe(()=>{throw new Error('caller listener failed')},q);emit({method:'notice',params:{threadId:'t'}});r={reason:c.context('t','u',100).reason,attached:out.listenerCount('data')};
 } else if(process.argv[3]==='rpc-error-reference'){
  const result=p=>p.catch(e=>({message:e.message,code:e.code??null,reference:e.rpcRequest,frozen:Object.isFrozen(e.rpcRequest)}));
  const first=result(c.transport.request('turn/start',{threadId:'t'},until()));
  const second=result(c.transport.request('thread/read',{threadId:'t'},until()));
  out.end();r.errors=await Promise.all([first,second]);r.requests=writes;
 } else if(process.argv[3]==='expired'){for(const method of ['request','notify']){try{await c.transport[method]('thread/start',{},performance.now()-1)}catch(e){r[method]=e.message;r[method+'Code']=e.code}}r.writes=writes.length;
 } else if(process.argv[3]==='bad-cleanup'){out.write(Buffer.from('{}\n'));r={data:out.listenerCount('data'),end:out.listenerCount('end'),stdinError:input.listenerCount('error')};
 } else if(process.argv[3]==='close'){c.close(); r={destroyed:input.destroyed||out.destroyed,writeEnded:input.writableEnded};}
 }catch(e){r.error=e.message} console.log(JSON.stringify(r));})()
'''


WEBSOCKET_SCENARIO = r'''
const {EventEmitter} = require('node:events');
const {performance} = require('node:perf_hooks');
const {createOwnedAppServerWebSocketConnection} = require(process.argv[1]);
class Socket extends EventEmitter {
 constructor(){super();this.readyState=1;this.bufferedAmount=0;this.sent=[];this.closes=0;}
 addEventListener(n,f){this.on(n,f)} removeEventListener(n,f){this.off(n,f)}
 send(data){if(this.throwSend)throw Error('native send failed');this.sent.push(JSON.parse(data));}
 close(){this.closes++}
 message(value){this.emit('message',{data:JSON.stringify(value,null,2)})}
}
(async()=>{
 const s=new Socket(), foreign=()=>{}; s.on('message',foreign);
 const mode=process.argv[2], until=()=>performance.now()+60000;
 if(mode==='not-open'){s.readyState=0;try{createOwnedAppServerWebSocketConnection({socket:s,connectionId:'c',hostVersion:'v'})}catch(e){console.log(JSON.stringify({error:e.message,listeners:s.listenerCount('message')}));}return;}
 const c=createOwnedAppServerWebSocketConnection({socket:s,connectionId:'c',hostVersion:'v',maxMessageBytes:512,maxBufferedBytes:600});
 let result={};
 if(mode==='success'){
  const p=c.transport.request('thread/start',{},until());
  s.message({id:s.sent[0].id,result:{thread:{id:'t'},model:'m'}}); await p;
  s.message({method:'turn/started',params:{threadId:'t',turn:{id:'u'}}});
  s.message({method:'thread/tokenUsage/updated',params:{threadId:'t',turnId:'u',tokenUsage:{modelContextWindow:1000,last:{totalTokens:100}}}});
  result.context=c.context('t','u',1000);
  s.message({id:9,method:'item/tool/call',params:{threadId:'t',turnId:'u',callId:'x',tool:'accord_request_handoff',arguments:{reason:'r'}}});
  const request=await c.receiveRequest(()=>true,until());
  const channel=c.proposalChannel(request,()=>({scopeRef:'s',authorityRef:'a',stateRef:'z',writerThreadId:'t'}));
  result.events=[];const off=channel.subscribe(x=>result.events.push(x.method),request);
  await channel.respond({id:9,result:{success:true}},until());
  s.message({method:'turn/completed',params:{threadId:'t',turn:{id:'u',status:'completed'}}});
  result.terminal=await c.transport.waitTerminal('t','u',until());off();
 }else if(['buffer','unknown-buffer','send-error'].includes(mode)){
  if(mode==='buffer')s.bufferedAmount=600;if(mode==='unknown-buffer')s.bufferedAmount=undefined;if(mode==='send-error')s.throwSend=true;
  try{await c.transport.request('thread/read',{},until())}catch(e){result.error=e.message}
 }else{
  const rpc=c.transport.request('thread/read',{},until()).catch(e=>e.message);
  const terminal=c.transport.waitTerminal('t','u',until()).catch(e=>e.message);
  const inbound=c.receiveRequest(()=>true,until()).catch(e=>e.message);
  if(mode==='close')c.close();
  if(mode==='disconnect'){s.readyState=3;s.emit('close',{})}
  if(mode==='error')s.emit('error',{});
  if(mode==='bad')s.emit('message',{data:'{bad}'});
  if(mode==='binary')s.emit('message',{data:Buffer.from('{}')});
  if(mode==='oversize')s.emit('message',{data:' '.repeat(513)});
  if(mode==='closing-context'){s.readyState=2;result.context=c.context('t','u',1000);}
  if(mode==='concurrent-send-error'||mode==='concurrent-not-open'){
   if(mode==='concurrent-send-error')s.throwSend=true;else s.readyState=2;
   try{await c.transport.notify('initialized',{},until())}catch(e){result.failure=e.message}
  }
  result.rpc=await rpc;result.terminal=await terminal;result.inbound=await inbound;
  result.listenersBeforeClose={message:s.listenerCount('message'),close:s.listenerCount('close'),error:s.listenerCount('error')};
 }
 c.close();result.sent=s.sent;result.closes=s.closes;
 result.listeners={message:s.listenerCount('message'),close:s.listenerCount('close'),error:s.listenerCount('error')};
 console.log(JSON.stringify(result));
})().catch(error=>{console.error(error);process.exitCode=1});
'''


ACTIVITY_SCENARIO = r'''
const {PassThrough, Writable} = require('node:stream');
const {performance} = require('node:perf_hooks');
const {createOwnedAppServerConnection} = require(process.argv[1]);
const out = new PassThrough(), writes=[];
const input = new Writable({write(c,e,done){writes.push(JSON.parse(c));done();}});
const c=createOwnedAppServerConnection({stdin:input,stdout:out,connectionId:'c',hostVersion:'v'});
const until=(ms=500)=>performance.now()+ms;
const emit=x=>out.write(JSON.stringify(x)+'\n');
const req=(id,threadId='t',turnId='u')=>({jsonrpc:'2.0',id,method:'item/commandExecution/requestApproval',params:{threadId,turnId}});
const terminal=(turnId='u')=>({method:'turn/completed',params:{threadId:'t',turn:{id:turnId,status:'completed'}}});
(async()=>{let r={};try{
 const mode=process.argv[2];
 if(mode==='terminal-wins'){
  const pending=c.receiveTurnActivity('t','u',until());emit(terminal());r.first=await pending;
  emit(req(1));r.next=await c.receiveRequest(()=>true,until());
 }else if(mode==='request-wins'){
  const pending=c.receiveTurnActivity('t','u',until());emit(req(1));r.first=await pending;
  const second=c.receiveTurnActivity('t','v',until());emit(terminal());emit(req(2,'t','v'));r.second=await second;
 }else if(mode==='ordering'){
  emit(req(1));emit(terminal());emit(req(2));
  r.first=await c.receiveTurnActivity('t','u',until());r.second=await c.receiveTurnActivity('t','u',until());
  r.last=await c.receiveRequest(()=>true,until());
 }else if(mode==='scope'){
  emit(req(1,'other'));emit(req(2,'t','other'));emit(req(3,null,null));emit(req(4));
  r.bound=await c.receiveTurnActivity('t','u',until());
  r.global=await c.receiveTurnActivity('t','u',until(),{includeUnscoped:true});
  r.foreign=[];for(let i=0;i<2;i++)r.foreign.push(await c.receiveRequest(()=>true,until()));
 }else if(mode==='timeout'){
  try{await c.receiveTurnActivity('t','u',until(5))}catch(e){r.timeout=e.message}
  emit(req(1));r.next=await c.receiveRequest(()=>true,until());
 }else if(mode.startsWith('retry-')){
  emit({method:'error',params:{threadId:'t',turnId:'u',willRetry:true,error:{message:'transient'}}});
  emit({method:'turn/completed',params:{threadId:'other',turn:{id:'u',status:'completed'}}});
  emit(terminal('other'));
  if(mode==='retry-request'){
   emit(req(1));r.request=await c.receiveTurnActivity('t','u',until());
   await c.respondRequest(r.request.request,{result:{decision:'decline'}},until());
   emit(terminal());r.terminal=await c.receiveTurnActivity('t','u',until());r.writes=writes;
  }else{
   if(mode==='retry-eof')out.end();
   try{r.unexpected=await c.receiveTurnActivity('t','u',until(25))}catch(e){r.error=e.message}
  }
 }else if(mode==='close'){
  const p=c.receiveTurnActivity('t','u',until(60000)).catch(e=>e.message);c.close();r.error=await p;
 }else if(mode==='reply'){
  emit(req(1));const request=await c.receiveRequest(()=>true,until());
  try{await c.respondRequest({...request,params:{threadId:'other'}},{result:{decision:'decline'}},until())}catch(e){r.forged=e.message}
  try{await c.respondRequest(request,{id:1,result:{}},until())}catch(e){r.badBody=e.message}
  r.badData=[];
  for(const value of [Symbol('missing'), {missing:undefined}, ()=>{}, NaN, 1n]){
   try{await c.respondRequest(request,{result:value},until())}catch(e){r.badData.push(e.message)}
  }
  try{await c.respondRequest(request,{result:{}},performance.now()-1)}catch(e){r.expired=e.message}
  await c.respondRequest(request,{result:{decision:'decline'}},until());
  try{await c.respondRequest(request,{result:{decision:'accept'}},until())}catch(e){r.duplicate=e.message}
  r.writes=writes;
 }else if(mode==='reply-shared-once'){
  const request={id:1,method:'item/tool/call',params:{threadId:'t',turnId:'u',callId:'x',tool:'accord_inspect_context',arguments:{}}};
  emit(request);const q=await c.receiveRequest(()=>true,until());await c.replyContext(q,until());
  try{await c.respondRequest(q,{result:{}},until())}catch(e){r.duplicate=e.message}r.writes=writes;
 }
 }finally{c.close()}console.log(JSON.stringify(r));
})().catch(e=>{console.error(e);process.exitCode=1});
'''


class CodexConnectionTests(unittest.TestCase):
    def test_replayed_turn_checks_all_user_echoes_against_dispatch(self):
        script = r"""
const assert = require('node:assert/strict');
const {PassThrough, Writable} = require('node:stream');
const {createOwnedAppServerConnection} = require(process.argv[1]);
async function replay(change, order='scr') {
  let id;
  const stdout = new PassThrough(), stdin = new Writable({write(data, _, done) {
    id = JSON.parse(data).id; done();
  }});
  const c = createOwnedAppServerConnection({stdin,stdout,connectionId:'test',hostVersion:'1'});
  const emit = obj => stdout.write(JSON.stringify(obj)+'\n');
  const threadId='t', turnId='u', input=[{type:'text',text:'draft'}];
  const user = {id:'original',type:'userMessage',content:input};
  const turn = {id:turnId,status:'completed',items:[user]};
  const notice = (method,item) => emit({method,params:{threadId,turnId,item}});
  try {
    const p = c.transport.request('turn/start',{threadId,input},performance.now()+1000);
    const interrupted = c.receiverGuard(threadId,null,'turn/dispatch',{requestId:id,input});
    const event = {
      s:()=>notice('item/started',{...user,id:change==='different'?'another':user.id,completedAtMs:null}),
      c:()=>notice('item/completed',{...user,completedAtMs:1234}),
      r:()=>notice('rawResponseItem/completed',{type:'message',role:'user',id:'raw',
        content:[{type:'input_text',text:change==='pause'?'Stop.':'draft'}]})
    };
    event[order[0]]();
    const view = change.endsWith('stop') ? [user,{...user,id:'pause',content:[{type:'text',text:'Wait.'}]}] :
      change.endsWith('id') ? [{...user,id:'former'}] : [user];
    const sent = {id:turnId,status:'inProgress',items:change.startsWith('ack') ? view : []};
    if (change==='ack-final-stop') sent.status='completed';
    emit({id,result:{turn:sent}});
    await p;
    emit({method:'turn/started',params:{threadId,turn:{id:turnId,
      ...(change==='notice-failed'?{status:'failed'}:{}),items:change.startsWith('notice')?view:[]}}});
    for (const view of order.slice(1)) event[view]();
    if (change!=='different') user.completedAtMs=1234;
    const terminal={method:'turn/completed',params:{threadId,turn}};
    emit(terminal);
    const check=()=>c.receiverGuard(threadId,terminal)(turn);
    const recover=()=>c.receiverGuard(threadId,null,'recovery',
      {reader:c.transport.request,original:true,turnId})();
    const watch=()=>c.receiverGuard(threadId,null,'turn/start',turnId)();
    if (['stable','ack','notice'].includes(change)) { check(); recover(); watch(); interrupted(); }
    else {
      assert.throws(interrupted,/receiver/);
      if (change.startsWith('ack') || change.startsWith('notice')) assert.throws(watch,/receiver/);
      assert.throws(check,/receiver/);
      assert.throws(recover,/receiver/);
    }
  } finally { c.close(); }
}
(async()=>{
  for (const order of ['scr','src','csr','crs','rsc','rcs']) await replay('stable', order);
  await replay('pause');
  await replay('different','sr');
  for (const view of 'scr') await replay('duplicate','scr'+view);
  for (const view of ['ack','notice']) {
    await replay(view);
    await replay(view+'-stop');
    await replay(view+'-id');
  }
  await replay('ack-final-stop');
  await replay('notice-failed');
})()
  .catch(e=>{console.error(e);process.exitCode=1});
"""
        result = subprocess.run([shutil.which('node'), '-e', script, str(MODULE)],
                                capture_output=True, text=True, encoding='utf-8', timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_recovery_reads_complete_ordered_pages_and_rejects_changed_views(self):
        test = r'''
const assert = require('node:assert/strict');
const {readRecoveryThread} = require(process.argv[1]);
async function observe(which) {
  const threadId = 'owned', turns = ['a', 'b', 'c'].map(id => ({
    id, status:'completed', itemsView:'full',
    items:[{type:'userMessage', content:[{type:'text',text:'\u7f8e'.repeat(120000)+id}]}],
  }));
  assert(Buffer.byteLength(JSON.stringify(turns)) > 1024*1024);
  let pages=0, headers=0, passes=0;
  const response = await readRecoveryThread(threadId, async (method, params) => {
    assert.equal(params.threadId, threadId);
    if (method === 'thread/read') {
      headers++;
      const thread = {id:threadId, ephemeral:false, status:{type:'idle'}, historyMode:'paginated', turns:[]};
      if (which==='legacy') {
        thread.historyMode = 'legacy';
        if (params.includeTurns) thread.turns = turns;
      } else assert.equal(params.includeTurns,undefined);
      if (headers>1 && which==='moved') thread.status.type='active';
      if (which==='foreign') thread.id='different';
      if (which==='unknown') thread.historyMode='other';
      return {thread};
    }
    assert.equal(method,'thread/turns/list');
    assert.equal(params.itemsView,'full'); assert.equal(params.sortDirection,'asc'); assert.equal(params.limit,1);
    assert(++pages<=6);
    if (!params.cursor) passes++;
    const i=Number(params.cursor||0);
    const page={data:[structuredClone(turns[i])],nextCursor:i===2 ? null : String(i+1)};
    if (which==='revision') page.itemsRevision=i===0?'r':'s';
    if (i===1) {
      if (which==='cycle') page.nextCursor='1';
      if (which==='empty') page.data=[];
      if (which==='no-end') delete page.nextCursor;
      if (which==='duplicate') page.data[0].id='a';
      if (which==='missing') delete page.data[0].items;
      if (which==='partial') page.data[0].itemsView='summary';
      if (which==='running') page.data[0].status='inProgress';
      if (which==='changed' && passes===2) page.data[0].items[0].content[0].text='new';
      if (which==='short' && passes===2) page.nextCursor=null;
    }
    return page;
  });
  assert.deepEqual(response.thread.turns,turns);
  assert.equal(headers,2); assert.equal(pages,which==='legacy'?0:6);
}
(async()=>{
  await observe('ok'); await observe('legacy');
  for (const mode of ['foreign','unknown','moved','revision','cycle','empty','no-end','duplicate',
                     'missing','partial','running','changed','short']) {
    await assert.rejects(()=>observe(mode), {code:'RECOVERY_NATIVE_MISMATCH'}, mode);
  }
})().catch(e=>{console.error(e.message.slice(0,256));process.exitCode=1});
'''
        result = subprocess.run([shutil.which('node'), '-e', test, str(ROOT / 'runtime' / 'carrier-handoff.cjs')],
                                capture_output=True, text=True, encoding='utf-8', timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def activity_case(self, mode):
        result = subprocess.run([shutil.which('node'), '-e', ACTIVITY_SCENARIO, str(MODULE), mode],
                                capture_output=True, text=True, encoding='utf-8', timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_retry_notification_keeps_activity_open_and_foreign_terminals_do_not_complete(self):
        result = self.activity_case('retry-request')
        self.assertEqual(result['request']['request']['id'], 1)
        self.assertEqual(result['writes'], [{'jsonrpc': '2.0', 'id': 1, 'result': {'decision': 'decline'}}])
        self.assertEqual(result['terminal']['terminal']['params']['turn']['id'], 'u')
        for mode in ('retry-eof', 'retry-deadline'):
            with self.subTest(mode=mode):
                failed = self.activity_case(mode)
                self.assertNotIn('unexpected', failed)
                self.assertIn('error', failed)

    def test_activity_waiter_releases_both_alternatives_and_preserves_later_requests(self):
        result = self.activity_case('terminal-wins')
        self.assertEqual(result['first']['type'], 'terminal')
        self.assertEqual(result['next']['id'], 1)
        result = self.activity_case('request-wins')
        self.assertEqual(result['first']['request']['id'], 1)
        self.assertEqual(result['second']['request']['id'], 2)
        result = self.activity_case('timeout')
        self.assertIn('deadline exceeded', result['timeout'])
        self.assertEqual(result['next']['id'], 1)
        self.assertIn('owned connection is closed', self.activity_case('close')['error'])

    def test_activity_uses_event_order_and_leaves_other_owners_requests_queued(self):
        result = self.activity_case('ordering')
        self.assertEqual(result['first']['request']['id'], 1)
        self.assertEqual(result['second']['type'], 'terminal')
        self.assertEqual(result['last']['id'], 2)
        result = self.activity_case('scope')
        self.assertEqual(result['bound']['request']['id'], 4)
        self.assertEqual(result['global']['request']['id'], 3)
        self.assertEqual([r['id'] for r in result['foreign']], [1, 2])

    def test_owner_response_cannot_change_anchor_or_answer_twice(self):
        result = self.activity_case('reply')
        for key in ('forged', 'badBody', 'duplicate'):
            self.assertIn('not available', result[key])
        self.assertIn('deadline', result['expired'])
        self.assertEqual(len(result['badData']), 5)
        self.assertTrue(all('JSON data' in error for error in result['badData']))
        self.assertEqual(result['writes'], [{'jsonrpc': '2.0', 'id': 1, 'result': {'decision': 'decline'}}])
        result = self.activity_case('reply-shared-once')
        self.assertEqual(len(result['writes']), 1)
        self.assertIn('not available', result['duplicate'])

    def websocket_case(self, mode):
        result = subprocess.run([shutil.which('node'), '-e', WEBSOCKET_SCENARIO, str(MODULE), mode],
                                capture_output=True, text=True, encoding='utf-8', timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_websocket_reuses_rpc_context_and_proposal_with_whole_json_messages(self):
        result = self.websocket_case('success')
        self.assertEqual(result['context']['state'], 'window-observed')
        self.assertIn('turn/completed', result['events'])
        self.assertEqual(result['terminal']['params']['turn']['status'], 'completed')
        self.assertEqual(result['sent'][1]['id'], 9)
        self.assertEqual(result['closes'], 0)
        self.assertEqual(result['listeners'], {'message': 1, 'close': 0, 'error': 0})

    def test_websocket_failure_or_close_rejects_pending_work_and_releases_only_owned_listeners(self):
        for mode in ('close', 'disconnect', 'error', 'bad', 'binary', 'oversize', 'closing-context',
                     'concurrent-send-error', 'concurrent-not-open'):
            with self.subTest(mode=mode):
                result = self.websocket_case(mode)
                self.assertIsInstance(result['rpc'], str)
                self.assertIsInstance(result['terminal'], str)
                self.assertIsInstance(result['inbound'], str)
                self.assertEqual(result['closes'], 0)
                self.assertEqual(result['listenersBeforeClose'], {'message': 1, 'close': 0, 'error': 0})
                self.assertEqual(result['listeners'], {'message': 1, 'close': 0, 'error': 0})
                if mode == 'closing-context':
                    self.assertEqual(result['context']['state'], 'unknown')

    def test_websocket_rejects_unavailable_capacity_and_send_failure_without_retry(self):
        for mode in ('buffer', 'unknown-buffer', 'send-error'):
            with self.subTest(mode=mode):
                result = self.websocket_case(mode)
                self.assertIn('buffer' if mode != 'send-error' else 'send failed', result['error'])
                self.assertEqual(result['sent'], [])
                self.assertEqual(result['closes'], 0)
        result = self.websocket_case('not-open')
        self.assertIn('already-open', result['error'])
        self.assertEqual(result['listeners'], 1)

    def run_case(self, case, journal=None):
        command = [shutil.which('node'), '-e', NODE_SCENARIO, str(MODULE), '' if journal is None else str(journal), case]
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_owned_transport_anchor_replay_response_and_terminal(self):
        result = self.run_case('success')
        self.assertEqual(result['got'], ['item/completed', 'turn/completed'])
        self.assertEqual(result['context']['state'], 'window-observed')
        self.assertEqual(result['term']['params']['turn']['status'], 'completed')
        self.assertEqual(len(result['writes']), 3)
        self.assertIn('accord-owned:1', result['writes'][0])
        self.assertIn('"method":"initialized"', result['writes'][1])
        self.assertIn('"id":9', result['writes'][2])
        self.assertIn('not available', result['duplicate'])

    def test_timeout_and_eof_become_unknown_without_writes(self):
        result = self.run_case('timeout')
        self.assertIn('deadline exceeded', result['timeout'])
        self.assertEqual(result.get('timeoutCode'), 'DEADLINE_EXCEEDED')
        self.assertEqual(result['broken'], 'native-connection-unavailable')

    def test_invalid_frame_breaks_connection(self):
        result = self.run_case('bad')
        self.assertEqual(result['reason'], 'native-connection-unavailable')

    def test_non_budget_guards_reject_rebinding_before_and_after_construction(self):
        for name in ('guard-proposal', 'guard-complete'):
            with self.subTest(name=name):
                reply = self.run_case(name)
                self.assertEqual(reply['same'], [True, True])
                self.assertEqual(reply['changed'], [False, False])

    def test_source_terminal_evidence_survives_stream_failure_without_granting_live_access(self):
        event = dict(method='turn/completed', params=dict(threadId='source', turn=dict(id='turn', status='interrupted')))
        for edge in ('eof', 'error', 'prior', 'request', 'missing', 'conflict', 'evicted'):
            with self.subTest(edge=edge):
                r = self.run_case('receipt-' + edge, 480 if edge == 'evicted' else None)
                observed = dict(terminal=event) if edge in ('eof', 'error', 'prior') else None
                self.assertEqual(r, dict(readOnly=True, active=None, live=False, after=observed, closed=None, writes=0))

    def test_terminal_input_must_belong_to_the_dispatch_or_to_an_observed_correction(self):
        for mode in ('one', 'ordered', 'tail', 'extra', 'only', 'reversed', 'changed'):
            with self.subTest(mode=mode):
                reply = self.run_case('terminal-' + mode)
                valid = mode in ('one', 'ordered', 'tail')
                self.assertEqual(reply['state'], 'window-observed' if valid else 'unknown')
                self.assertEqual(reply['history'], valid)
                self.assertEqual(reply['retain'], valid)

    def test_fresh_usage_cannot_override_contradictory_source_notifications(self):
        for mode in ('no-stream', 'echoes', 'same', 'started-pause', 'raw-pause', 'raw-only',
                     'start-order', 'raw-order', 'raw-repeat', 'duplicate'):
            with self.subTest(mode=mode):
                result = self.run_case('terminal-' + mode)
                valid = mode in ('no-stream', 'echoes', 'same')
                sample = 'window-observed' if valid else 'unknown'
                self.assertEqual(result, dict(live=sample, state=sample, retain=valid, history=valid))

    def test_late_pre_correction_usage_does_not_refresh_live_or_terminal_capacity(self):
        result = self.run_case('late-usage')
        self.assertNotIn('error', result)
        for key in ('earlier', 'repeated', 'missing', 'conflict', 'lost'):
            with self.subTest(order=key):
                self.assertEqual(result[key], [['unknown', None]] * 2)
        self.assertEqual(result['advanced'], [['window-observed', 3000]] * 2)
        self.assertEqual(result['flat'], [['window-observed', 1000]] * 2)
        self.assertEqual(result['recovered'], [['window-observed', 2500]] * 2)
        self.assertEqual(result['legacy'], [['window-observed', 1500]] * 2)

    def test_resume_rebinds_live_context_and_tool_to_the_same_new_window(self):
        result = self.run_case('resume-context')
        self.assertNotIn('error', result)
        self.assertEqual(result['before']['conditions']['model'], 'm1')
        for key in ('missing', 'replyMissing'):
            with self.subTest(read=key):
                self.assertEqual(result[key]['state'], 'unknown')
                self.assertFalse(result[key]['sourceReleaseAllowed'])
        for key in ('current', 'replyCurrent'):
            with self.subTest(read=key):
                self.assertEqual(result[key]['state'], 'window-observed')
                self.assertEqual(result[key]['conditions']['model'], 'm3')
                self.assertFalse(result[key]['sourceReleaseAllowed'])

    def test_context_requires_an_unevicted_native_model_response(self):
        result = self.run_case('context-missing')
        self.assertEqual(result['reason'], 'thread-model-response-unavailable')

    def test_evicted_anchor_cannot_be_replayed(self):
        result = self.run_case('evict', 256)
        self.assertEqual(result['error'], 'proposal anchor is unavailable')

    def test_close_detaches_without_destroying_injected_streams(self):
        result = self.run_case('close')
        self.assertFalse(result['destroyed'])
        self.assertFalse(result['writeEnded'])

    def test_close_rejects_pending_rpc_and_terminal_without_leaving_waiters(self):
        result = self.run_case('close-pending')
        self.assertIn('owned connection is closed', result['rpc'])
        self.assertIn('owned connection is closed', result['terminal'])

    def test_stdin_error_and_invalid_deadline_are_rejected(self):
        result = self.run_case('stdin-error')
        self.assertIn('write failed', result['error'])
        self.assertIn('deadline is invalid', result['invalid'])

    def test_expired_calls_do_not_write_even_before_the_timer_turn(self):
        result = self.run_case('expired')
        self.assertEqual(result['writes'], 0)
        self.assertIn('deadline exceeded', result['request'])
        self.assertIn('deadline exceeded', result['notify'])
        self.assertEqual(result.get('requestCode'), 'DEADLINE_EXCEEDED')
        self.assertEqual(result.get('notifyCode'), 'DEADLINE_EXCEEDED')

    def test_each_failed_rpc_keeps_its_own_frozen_request_reference(self):
        result=self.run_case('rpc-error-reference')
        sent=[json.loads(line) for line in result['requests']]
        self.assertEqual(len(result['errors']),2)
        for error, request in zip(result['errors'],sent):
            self.assertEqual(error['reference'],{'connectionId':'c1','hostVersion':'v1',
                'requestId':request['id'],'method':request['method']})
            self.assertTrue(error['frozen'])
            self.assertNotEqual(error['code'], 'DEADLINE_EXCEEDED')
        self.assertNotEqual(result['errors'][0]['reference']['requestId'],
                            result['errors'][1]['reference']['requestId'])

    def test_bad_frame_detaches_owned_listeners(self):
        self.assertEqual(self.run_case('bad-cleanup'), {'data': 0, 'end': 0, 'stdinError': 0})

    def test_options_mutation_cannot_reroute_the_bound_stream(self):
        self.assertEqual(self.run_case('stream-replacement'), {'original': 1, 'foreign': 0})

    def test_live_listener_failure_breaks_connection_without_crashing_host(self):
        self.assertEqual(self.run_case('listener-error'), {'reason': 'native-connection-unavailable', 'attached': 0})

    def test_expired_unsent_response_can_be_reconciled_before_a_single_send(self):
        result = self.run_case('expired-reply')
        self.assertEqual((result['before'], result['after']), (0, 1))
        self.assertIn('deadline', result['expired'])

    def test_null_error_is_not_a_successful_result(self):
        self.assertIn('native RPC returned an error', self.run_case('null-error')['error'])

    def test_oversize_single_chunk_fails_before_frame_accumulation(self):
        self.assertEqual(self.run_case('oversize'), {'reason': 'native-connection-unavailable', 'attached': 0})

    def test_context_tool_replies_once_using_native_request_identity(self):
        result = self.run_case('context-tool-known')
        observation = result['payload']['observation']
        self.assertEqual(observation['conditions']['threadId'], 't')
        self.assertEqual(observation['conditions']['model'], 'native-model')
        self.assertEqual(observation['windowTokens'], 1000)
        self.assertFalse(observation['sourceReleaseAllowed'])
        self.assertTrue(result['response']['result']['success'])
        self.assertEqual((result['sent'], result['totalAfter']), (1, 1))

    def test_context_tool_preserves_absent_signals_as_unknown(self):
        result = self.run_case('context-tool-unknown')
        self.assertEqual(result['payload']['observation']['state'], 'unknown')
        self.assertTrue(result['response']['result']['success'])
        self.assertEqual(result['sent'], 1)

    def test_context_arguments_cannot_override_identity_or_request_a_negative_age(self):
        for scenario in ('context-tool-override', 'context-tool-invalid-age'):
            with self.subTest(scenario=scenario):
                result = self.run_case(scenario)
                self.assertFalse(result['response']['result']['success'])
                self.assertEqual(result['payload']['observation']['reason'], 'invalid-context-arguments')
                self.assertNotIn('conditions', result['payload']['observation'])

    def test_context_tool_does_not_answer_an_unrelated_namespace(self):
        result = self.run_case('context-tool-namespace')
        self.assertEqual(result['sent'], 0)
        self.assertIn('exact owned context request', result['error'])


class NativeStateMcpTransportTests(NativeStateMcpFixture, unittest.TestCase):

    def test_repository_entry_preserves_version_paths_and_transport_failure(self):
        self.wire_entry = ROOT / 'runtime/native-state-mcp.cjs'
        self.test_invalid_utf8_oversize_and_truncated_input_have_no_state_effect()
        self.test_real_stdio_negotiation_zero_id_unknown_method_and_eof()
        self.test_relative_state_override_keeps_its_startup_directory_base()

    def test_transport_backpressure_bounds_synchronous_and_invalid_responses(self):
        script = """
const {Readable,Writable}=require('node:stream');
const bridge=require(process.argv[1]);
(async()=>{
  const results=[];
  const oversized=Buffer.alloc(128*1024+2,32);
  oversized[oversized.length-1]=10;
  for(const mode of ['ping','invalid','oversized']){
    let pulls=0,writes=0,release;
    const input=Readable.from((async function*(){
      for(let id=0;id<200;id++){
        pulls++;yield mode==='oversized'?oversized:Buffer.from(mode==='invalid'?'null!\\n':JSON.stringify({jsonrpc:'2.0',id,method:'ping'})+'\\n');
      }
    })());
    const output=new Writable({highWaterMark:1,write(chunk,encoding,done){
      writes++;if(writes===1)release=done;else done();
    }});
    const running=bridge.serve(input,output,'fixed-backpressure');
    await new Promise(resolve=>setTimeout(resolve,30));
    const blocked=pulls;release();await running;
    results.push({blocked,writes});
  }
  console.log(JSON.stringify(results));
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
        run = subprocess.run([self.node, '-e', script, str(BRIDGE)], capture_output=True,
                             env=self.env, cwd=self.work, timeout=10)
        for result in self.json_output(run):
            self.assertLessEqual(result['blocked'], 2)
            self.assertEqual(result['writes'], 200)

    def test_execution_handler_preserves_numeric_and_string_request_ids_for_cancellation(self):
        script = r"""
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),crypto=require('node:crypto');
const [mcpFile,executionFile]=process.argv.slice(-2);
if(path.basename(mcpFile)!=='native-state-mcp.cjs'||path.basename(executionFile)!=='native-task-execution.cjs')throw Error('Explicit actual module paths required');
const memory=new Map(),cancelled=[];
const stat=(f=false)=>({isDirectory:()=>!f,isFile:()=>f,isSymbolicLink:()=>false,nlink:1,size:0,ino:1n,dev:1n});
const memfs={existsSync:p=>memory.has(p)||!(/\.(json|sqlite|tmp)$/.test(p)),realpathSync:p=>path.resolve(p),lstatSync:p=>({...stat(memory.has(p)),size:memory.get(p)?.length||0}),mkdirSync(){},writeFileSync(p,v){memory.set(p,Buffer.from(v));},readFileSync:p=>memory.get(p),openSync:p=>p,fsyncSync(){},closeSync(){},renameSync(a,b){memory.set(b,memory.get(a));memory.delete(a);},unlinkSync:p=>memory.delete(p),rmdirSync(){}};
let nativeExports;
const fakeEngine=()=>{let s={phase:'new',busy:false,writer:'source',sourceRecovery:'retained',turnStarts:0},done,id;return{inspect:()=>s,prepare(p){id=p.transferId;s={...s,phase:'awaiting-review',busy:true};return new Promise(r=>done=r);},async cancel(){cancelled.push(id);s={...s,phase:'cancelled-held',busy:false};done?.();}}};
const forbid=()=>{throw Error('REAL_PROCESS_OR_NATIVE_FORBIDDEN');};
const fakeRequire=n=>n==='node:fs'?memfs:n==='node:child_process'?{spawn:forbid,spawnSync:forbid}:n==='./task-checkpoint.cjs'?{}:n==='./codex-capabilities.cjs'?{}:n==='./carrier-handoff.cjs'?{readRecoveryThread:forbid}:n==='./external-handoff.cjs'?{createExternalHandoff:fakeEngine}:n==='./native-task-execution.cjs'?nativeExports:n==='./carrier-recorder.cjs'?{openCarrierRecorder:()=>({readScope(){throw Object.assign(Error('SCOPE_NOT_FOUND'),{code:'SCOPE_NOT_FOUND'});},read:forbid,close(){}})}:require(n);
function load(file){const raw=fs.readFileSync(file,'utf8'),box={module:{exports:{}},exports:{},require:fakeRequire,process:{platform:process.platform,env:{},pid:999},AbortController,Buffer,TextDecoder,Date,Map,Set,setTimeout,clearTimeout,__filename:file,__dirname:path.dirname(file)};vm.runInNewContext(raw,box,{filename:file});return {exports:box.module.exports,sha256:crypto.createHash('sha256').update(raw).digest('hex')};}
const native=load(executionFile);nativeExports=native.exports;const bridge=load(mcpFile);
const cwd=path.resolve('mock-request-id-work'),snapshot={epoch:'epoch',revision:1,mode:'active',checkpoint:{canContinue:true},inputReceipt:{present:true},hostObservationCurrent:true,currentInputReconciled:true,nativeInputEvidence:{state:'observed',latestInputReconciled:true,latestNativeInputsComplete:true,pendingInputs:[]},checkpointSource:{sha256:'a'.repeat(64)},inspection:{inputs:[{path:'q.json',current:{present:true,sha256:'a'.repeat(64)},unchanged:true,stable:true}]}};
const h=bridge.exports.createHandler('controlled-in-memory',{readState:()=>snapshot,storageRoot:path.resolve('mock-request-id-store'),nativeFactory:forbid});
h({jsonrpc:'2.0',id:0,method:'initialize',params:{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'memory-proof',version:'1'}}});h({jsonrpc:'2.0',method:'notifications/initialized'});
const params=(scope,callId)=>({name:'coordinate_task_execution',_meta:{callId,'x-codex-turn-metadata':{thread_id:'root',session_id:'root',turn_id:'turn',model:'model',codex_version:'host'}},arguments:{action:'prepare',cwd,epoch:'epoch',expectedRevision:1,scopeRef:scope,model:'model',intake:'read',continuation:'continue',postRelease:'finish',deadlineMs:Date.now()+10000,authoritySourceRef:'authority',quiescenceSourceRef:'q.json'}});
const cancel=async id=>{h({jsonrpc:'2.0',method:'notifications/cancelled',params:{requestId:id}});await new Promise(setImmediate);};
(async()=>{let result;try{const a=await h({jsonrpc:'2.0',id:1,method:'tools/call',params:params('scopeA','callA')}),b=await h({jsonrpc:'2.0',id:'1',method:'tools/call',params:params('scopeB','callB')});if(a.result.isError||b.result.isError)throw Error(JSON.stringify({a,b}));const A=a.result.structuredContent.operationId,B=b.result.structuredContent.operationId;await cancel(1);const afterNumeric=cancelled.slice();await cancel('1');const afterString=cancelled.slice();await cancel(1);await cancel('1');result={kind:'actual-MCP-handler-and-task-execution-in-memory',mcpSourceSha256:bridge.sha256,executionSourceSha256:native.sha256,responseIds:[a.id,b.id],responseIdTypes:[typeof a.id,typeof b.id],numericOperation:A,stringOperation:B,afterNumeric,afterString,afterRepeated:cancelled.slice(),numericCancellationCorrect:afterNumeric.length===1&&afterNumeric[0]===A,stringCancellationCorrect:afterString.length===2&&afterString[0]===A&&afterString[1]===B,cleanupRemovedRequestAssociations:cancelled.length===2,noNativeOrModel:true,noRealFsWrites:true};}finally{await h.close();}console.log(JSON.stringify(result));})().catch(e=>{console.error(e.stack);process.exitCode=1;});

"""
        run = subprocess.run([self.node, '-e', script, str(BRIDGE),
                              str(BRIDGE.with_name('native-task-execution.cjs'))],
                             capture_output=True, text=True, encoding='utf-8',
                             env=self.env, cwd=self.work, timeout=10)
        result = self.json_output(run)
        self.assertEqual(result['responseIds'], [1, '1'])
        self.assertEqual(result['responseIdTypes'], ['number', 'string'])
        self.assertNotEqual(result['numericOperation'], result['stringOperation'])
        self.assertEqual(result['afterNumeric'], [result['numericOperation']])
        self.assertEqual(result['afterString'], [result['numericOperation'], result['stringOperation']])
        self.assertEqual(result['afterRepeated'], result['afterString'])
        self.assertTrue(result['noNativeOrModel'])
        self.assertTrue(result['noRealFsWrites'])

    def run_native_execution_script(self, script):
        run = subprocess.run([self.node, '-e', script, str(BRIDGE),
                              str(BRIDGE.with_name('native-task-execution.cjs'))],
                             capture_output=True, env=self.env, cwd=self.work, timeout=10)
        return self.json_output(run)

    def test_transport_limit_keeps_cancel_ping_and_invalid_input_responsive(self):
        script = """
const {Readable,Writable}=require('node:stream');
const execution=require(process.argv[2]);
let cancelled=0,closed=0,pending=[];
execution.createNativeTaskExecution=()=>({observe(){},
  call(){return new Promise(resolve=>pending.push(resolve));},
  async cancelRequest(){cancelled++;},
  async close(){closed++;pending.forEach(resolve=>resolve({isError:false,value:{fixture:true}}));}
});
const bridge=require(process.argv[1]);
const frames=[{jsonrpc:'2.0',id:0,method:'initialize',params:{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'fixture',version:'1'}}},
  {jsonrpc:'2.0',method:'notifications/initialized'}];
for(let id=1;id<=64;id++)frames.push({jsonrpc:'2.0',id,method:'tools/call',params:{name:'coordinate_task_execution'}});
const text='甲'.repeat(15000);
frames.push({jsonrpc:'2.0',id:99,method:'tools/call',params:{name:'coordinate_task_execution',
    arguments:{action:'prepare-if-needed',intake:text,continuation:text,postRelease:text}}},
  {jsonrpc:'2.0',method:'notifications/cancelled',params:{requestId:1}},
  {jsonrpc:'2.0',id:100,method:'ping'},null,
  {jsonrpc:'2.0',id:101,method:'tools/call',params:{name:'coordinate_task_execution'}});
const rows=[];
const output=new Writable({write(chunk,encoding,done){rows.push(JSON.parse(chunk));done();}});
bridge.serve(Readable.from([Buffer.from(frames.map(x=>JSON.stringify(x)).join('\\n')+'\\n')]),output,'fixed-overload')
  .then(()=>console.log(JSON.stringify({cancelled,closed,rows})))
  .catch(error=>{console.error(error);process.exitCode=1;});
"""
        result = self.run_native_execution_script(script)
        self.assertEqual((result['cancelled'], result['closed']), (1, 1))
        self.assertEqual(len(result['rows']), 69)
        rejected = result['rows'][1]
        self.assertIsNone(rejected['id'])
        self.assertEqual(rejected['error']['code'], -32600)
        self.assertIn('131072 UTF-8 bytes', rejected['error']['message'])
        self.assertNotIn('甲', rejected['error']['message'])
        rows = {row['id']: row for row in result['rows']}
        self.assertEqual(len(rows), 68)
        self.assertEqual(rows[100]['result'], {})
        self.assertEqual(rows[101]['error']['code'], -32001)
        self.assertEqual(rows[None]['error']['code'], -32600)
        self.assertTrue(all(rows[i]['result']['structuredContent']['fixture'] for i in range(1, 65)))

    def test_closed_transport_releases_owned_work_during_backpressure_or_idle_read(self):
        script = """
const {PassThrough,Writable}=require('node:stream');
const execution=require(process.argv[2]);
let closed=0,resolve;
execution.createNativeTaskExecution=()=>({observe(){},
  call(){return new Promise(done=>{resolve=done;});},async cancelRequest(){},
  async close(){closed++;resolve?.({isError:false,value:{fixture:true}});}
});
const bridge=require(process.argv[1]);
(async()=>{
  const reports=[];
  for(const mode of ['blocked-output','idle-output','blocked-input']){
    const input=new PassThrough();let writes=0;
    const output=new Writable({highWaterMark:mode==='idle-output'?16384:1,
      write(chunk,encoding,done){writes++;if(writes===1||mode==='idle-output')done();}
    });
    const done=bridge.serve(input,output,'fixed-close').then(()=>false,()=>true);
    const frames=[{jsonrpc:'2.0',id:0,method:'initialize',params:{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'fixture',version:'1'}}},
      {jsonrpc:'2.0',method:'notifications/initialized'},
      {jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'coordinate_task_execution'}},
      {jsonrpc:'2.0',id:2,method:'ping'}];
    input.write(frames.map(x=>JSON.stringify(x)).join('\\n')+'\\n');
    await new Promise(done=>setTimeout(done,30));
    if(mode==='blocked-input')input.destroy();else output.destroy();
    reports.push({failed:await done,closed,writes});
    input.destroy();output.destroy();
  }
  console.log(JSON.stringify(reports));
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
        result = self.run_native_execution_script(script)
        self.assertEqual([row['closed'] for row in result], [1, 2, 3])
        self.assertTrue(all(row['failed'] for row in result))
        self.assertTrue(all(row['writes'] <= 2 for row in result))

    def test_failed_response_is_handled_while_owned_cleanup_is_pending(self):
        script = """
const {PassThrough,Writable}=require('node:stream');
const execution=require(process.argv[2]);
let closeStarted=0,finishClose,writes=0;
execution.createNativeTaskExecution=()=>({observe(){},
  async call(){return {isError:false,value:{fixture:true}};},async cancelRequest(){},
  async close(){closeStarted++;await new Promise(done=>{finishClose=done;});}
});
const bridge=require(process.argv[1]),input=new PassThrough(),unhandled=[];
const onRejection=error=>unhandled.push(error.message);
process.on('unhandledRejection',onRejection);
const output=new Writable({write(chunk,encoding,done){writes++;done(writes===2?new Error('fixed-output-failure'):undefined);}});
const running=bridge.serve(input,output,'fixed-slow-cleanup').then(()=>false,()=>true);
const frames=[{jsonrpc:'2.0',id:0,method:'initialize',params:{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'fixture',version:'1'}}},
  {jsonrpc:'2.0',method:'notifications/initialized'},
  {jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'coordinate_task_execution'}}];
(async()=>{
  input.write(frames.map(x=>JSON.stringify(x)).join('\\n')+'\\n');
  await new Promise(done=>setTimeout(done,40));
  if(!finishClose)throw new Error('cleanup did not start');
  finishClose();const failed=await running;
  await new Promise(done=>setImmediate(done));
  process.removeListener('unhandledRejection',onRejection);
  console.log(JSON.stringify({closeStarted,failed,unhandled}));
})().catch(error=>{console.error(error);process.exitCode=1;});
"""
        result = self.run_native_execution_script(script)
        self.assertEqual(result, {'closeStarted': 1, 'failed': True, 'unhandled': []})

    def test_real_stdio_negotiation_zero_id_unknown_method_and_eof(self):
        messages = [
            {'jsonrpc': '2.0', 'id': 0, 'method': 'tools/list'},
            {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
                'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'test', 'version': '1'}}},
            {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
            {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': self.params},
            {'jsonrpc': '2.0', 'id': 4, 'method': 'retire'},
            {'jsonrpc': '2.0', 'id': 5, 'method': 'tools/call',
             'params': {**self.params, 'name': 'read_task_input'}},
            {'jsonrpc': '2.0', 'id': 6, 'method': 'tools/call', 'params': {
                **self.params, 'name': 'manage_task_state', 'arguments': {'cwd': str(self.work),
                    'action': 'pause', 'epoch': 'unobserved-epoch', 'expectedRevision': 0,
                    'reason': 'No receipt exists for this request.'}}},
        ]
        p = self.run_wire(('\n'.join(map(json.dumps, messages))+'\n').encode())
        self.assertEqual(p.returncode, 0, p.stderr)
        rows = [json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual([row['id'] for row in rows], [0, 1, 2, 3, 4, 5, 6])
        self.assertEqual(rows[0]['error']['code'], -32002)
        self.assertEqual(rows[1]['result']['protocolVersion'], '2025-06-18')
        package_version = read_fixture_json(ROOT/'plugins/yiyuan-accord-codex/.codex-plugin/plugin.json')['version']
        self.assertEqual(rows[1]['result']['serverInfo']['version'], package_version)
        tools = rows[2]['result']['tools']
        for tool in tools[:3]:
            self.assertFalse(tool['annotations']['readOnlyHint'], tool['name'])
            self.assertTrue(tool['annotations']['destructiveHint'], tool['name'])
        self.assertIn('contextAssessment', tools[0]['inputSchema']['properties'])
        self.assertEqual([tool['name'] for tool in tools[:3]],
                         ['inspect_task_state', 'read_task_input', 'manage_task_state'])
        self.assertEqual(tools[3]['name'], 'coordinate_task_execution')
        for term in ('128 KiB', '131072 UTF-8 bytes before LF', 'envelope', 'host metadata'):
            self.assertIn(term, tools[3]['description'])
        deadline = tools[3]['inputSchema']['properties']['deadlineMs']['description']
        for term in ('Unix time in milliseconds', '1 hour', 'prepare-if-needed', '5 minutes', 'reconcile-target'):
            self.assertIn(term, deadline)
        catalog = tools[4]
        self.assertEqual(catalog['name'], 'search_skill_catalog')
        self.assertEqual(catalog['annotations'], {'readOnlyHint': True, 'destructiveHint': False,
                                                 'idempotentHint': True, 'openWorldHint': False})
        shared = tools[3]['inputSchema']['properties']
        props = {key: deepcopy(shared[key]) for key in ('cwd', 'skillQuery', 'semanticOffset', 'skillRequest')}
        props['skillRequest']['properties']['selection']['required'].extend(['expectedSha256', 'expectedPolicySha256'])
        props['skillRequest']['properties']['useInCurrentTask'] = {'type': 'boolean',
            'description': 'Return the verified source in this response for application in the current task. Requires the same enabled source, pinned policy and invocation review as the native Skill item.'}
        self.assertEqual(catalog['inputSchema'], {
            'type': 'object', 'required': ['cwd'], 'additionalProperties': False, 'minProperties': 2, 'maxProperties': 3,
            'properties': props,
        })
        manage_tool = tools[2]
        fields = manage_tool['inputSchema']['properties']
        self.assertEqual(fields['action']['enum'], ['bind', 'pause', 'retire', 'reconcile-input', 'renew-input-origin'])
        self.assertIn('Bind requires result, inputs, outputs, nextAction and canContinue', manage_tool['description'])
        self.assertIn('adoptedReview.sha256 as reviewedAdoptedHistorySha256', manage_tool['description'])
        self.assertIn('Pause needs a checkpoint', manage_tool['description'])
        for field in ('result', 'inputs', 'outputs', 'nextAction', 'canContinue'):
            self.assertIn('Required for bind', fields[field]['description'])
        feasibility = fields['canContinue']['description']
        self.assertIn('never requests a turn or drives automatic execution', feasibility)
        self.assertNotIn('additional automatic continuation', feasibility)
        self.assertIn('no protected inputs', fields['inputs']['description'])
        self.assertIn('not inherited', fields['outputs']['description'])
        self.assertIn('revisionReason', fields['resumeReason']['description'])
        for term in ('output checks', 'unresolved'):
            self.assertIn(term, fields['revisionReason']['description'])
        self.assertEqual(rows[3]['result']['structuredContent']['source']['threadId'], 'current-thread')
        self.assertEqual(rows[4]['error']['code'], -32601)
        self.assertTrue(rows[5]['result']['isError'])
        self.assertEqual(rows[5]['result']['structuredContent']['reason'], 'native-user-input-receipt-missing')
        self.assertTrue(rows[6]['result']['isError'])
        self.assertEqual(rows[6]['result']['structuredContent']['reason'], 'native-user-input-receipt-missing')
        self.assertFalse(self.state.exists())

    def test_prepare_deadline_accepts_at_most_one_hour_before_reading_state(self):
        reasons = self.run_native_execution_script(r"""
const {createNativeTaskExecution}=require(process.argv[2]);
const now=Date.now();
Date.now=()=>now;
const execution=createNativeTaskExecution({
  sourceOf:()=>({threadId:'root',sessionTreeId:'root',turnId:'one',hostVersion:'test',model:'fixture',callId:'fixture'}),
  readState(){throw Error('fixture-state-read');}
});
const request={cwd:process.cwd(),epoch:'sample',expectedRevision:1,scopeRef:'example',model:'fixture',
  authoritySourceRef:'consent.txt',quiescenceSourceRef:'status.txt',intake:'read',continuation:'work',postRelease:'verify'};
const conditional={inPlaceRecovery:'insufficient',contextAssessment:{epoch:'sample',expectedRevision:1,
  contextGeneration:'a'.repeat(64),sourceRef:'source',observedAtMs:now,validUntilMs:now+10000,integrity:'verified',
  estimates:{contextTailUpperBoundTokens:3,handoffTokens:50,nextWorkTokens:100,recoveryTokens:20,safetyMarginTokens:2,sourceRef:'source'}}};
(async()=>{
  const reasons=[];
  for(const action of ['prepare','prepare-if-needed'])for(const delta of [0,3600000,3600001]){
    const args={...request,action,deadlineMs:now+delta,...(action==='prepare'?{}:conditional)};
    reasons.push((await execution.call({arguments:args})).value.reason);
  }
  await execution.close();
  console.log(JSON.stringify(reasons));
})();
""")
        self.assertEqual(reasons, ['invalid-execution-plan', 'fixture-state-read', 'invalid-execution-plan'] * 2)

    def test_split_utf8_and_oversize_lines_resynchronize_only_at_lf(self):
        rows = self.run_native_execution_script(r"""
const {Readable,Writable}=require('node:stream');
const bridge=require(process.argv[1]);
const ping=id=>Buffer.from(JSON.stringify({jsonrpc:'2.0',id,method:'ping'}));
const exact=Buffer.from(JSON.stringify({jsonrpc:'2.0',id:'甲',method:'ping'}));
const split=exact.indexOf('甲')+1, pad=Buffer.alloc(128*1024-exact.length-1,32);
function* chunks(){
  yield* [exact.subarray(0,split),exact.subarray(split),pad,Buffer.from('\r'),Buffer.from('\n')];
  yield* [exact,pad,Buffer.from(' \r\n')];  // CR counts toward the limit.
  yield Buffer.alloc(128*1024,32);
  let advanced=false;
  setImmediate(()=>{advanced=true;});
  const space=Buffer.from(' ');
  for(let i=0;i<4096;i++)yield space;
  if(!advanced)throw Error('fragmented line starved the event loop');
  yield ping(8);  // A valid suffix belongs to the discarded line.
  yield Buffer.concat([Buffer.from('\n'),ping(9),Buffer.from('\n\n'),ping(10),Buffer.from('\r\n')]);
}
const rows=[];
const output=new Writable({write(chunk,encoding,done){rows.push(JSON.parse(chunk));done();}});
bridge.serve(Readable.from(chunks()),output,'split').then(()=>console.log(JSON.stringify(rows)));
""")
        self.assertEqual([row['id'] for row in rows], ['甲', None, None, 9, None, 10])
        self.assertEqual([row['error']['code'] for row in rows if 'error' in row], [-32600, -32600, -32700])
        self.assertEqual([row['result'] for row in rows if 'result' in row], [{}, {}, {}])

    def test_invalid_utf8_oversize_and_truncated_input_have_no_state_effect(self):
        bad_utf8 = self.run_wire(b'\xff\n')
        self.assertEqual(json.loads(bad_utf8.stdout)['error']['code'], -32700)
        for raw in (b'x' * (128*1024+1), b'{"jsonrpc":"2.0"}'):
            p = self.run_wire(raw)
            self.assertNotEqual(p.returncode, 0)
            self.assertFalse(p.stdout)
        self.assertFalse(self.state.exists())

    def test_transport_failure_after_valid_write_requires_poststate_check(self):
        status = self.receive_current_input('Bind this state before the transport closes.')
        manage = {**self.params, 'name': 'manage_task_state', 'arguments': {
            'cwd': str(self.work), 'action': 'bind', 'epoch': status['epoch'],
            'expectedRevision': status['revision'], 'result': 'Preserve the applied binding',
            'inputs': [], 'outputs': [{'path': 'report.txt'}],
            'nextAction': 'Create and verify report.txt', 'canContinue': True}}
        messages = [
            {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
                'protocolVersion': '2025-06-18', 'capabilities': {},
                'clientInfo': {'name': 'poststate-test', 'version': '1'}}},
            {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': manage},
        ]
        raw = ('\n'.join(map(json.dumps, messages)) + '\n{').encode()
        process = self.run_wire(raw)
        self.assertNotEqual(process.returncode, 0)
        rows = [json.loads(line) for line in process.stdout.splitlines()]
        self.assertFalse(rows[-1]['result']['isError'], rows[-1])
        self.assertNotIn(b'no state mutation was requested', process.stderr)
        self.assertIn(b'inspect task state for prior operation effects before retrying', process.stderr)
        saved = self.stored_status()
        self.assertEqual(saved['checkpoint']['result'], 'Preserve the applied binding')

    def test_incomplete_initialize_does_not_activate_tools(self):
        messages = [
            {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
                'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {}}},
            {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': self.params},
        ]
        p = self.run_wire(('\n'.join(map(json.dumps, messages))+'\n').encode())
        rows = [json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual([row['error']['code'] for row in rows], [-32602, -32002])
        self.assertFalse(self.state.exists())

    def test_package_registers_exact_source_without_an_account_or_network_endpoint(self):
        package = ROOT / 'plugins/yiyuan-accord-codex'
        config = read_fixture_json(package / '.mcp.json')
        self.assertEqual(config, {'mcpServers': {'accord-state': {'command': 'node',
            'args': ['runtime/native-state-mcp.cjs'], 'cwd': '.',
            'env_vars': ['YIYUAN_ACCORD_TASK_STATE_DIR', 'CODEX_HOME', 'CODEX_CLI_PATH', 'CODEX_APP_RUNTIME_CLI_PATH'],
            'startup_timeout_sec': 10, 'tool_timeout_sec': 30}}})
        adapter = read_fixture_json(package / 'adapter.json')
        self.assertTrue(adapter['persistentProcessAdded'])
        self.assertEqual(adapter['nativeTaskStateMcp']['storage'],
                         'existing-task-checkpoint-plus-task-owned-operation-evidence-and-sqlite')
        script = "const a=require(process.argv[1]),b=require(process.argv[2]);process.stdout.write(JSON.stringify(['inspectNativeState','readTaskInput','manageTaskState','main','runtimeVersion'].every(k=>a[k]===b[k])));"
        process = subprocess.run([self.node, '-e', script, str(ROOT / 'runtime/native-state-mcp.cjs'),
            str(BRIDGE)], capture_output=True, text=True, timeout=10)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(process.stdout, 'true')

    def test_running_stdio_server_does_not_pin_plugin_cache_directory(self):
        cache = self.root / 'cache'
        package = cache / 'version'
        shutil.copytree(ROOT / 'plugins/yiyuan-accord-codex', package)
        readers = []
        process = subprocess.Popen([self.node, 'runtime/native-state-mcp.cjs'], cwd=package,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env)
        def exchange(request):
            process.stdin.write((json.dumps(request) + '\n').encode())
            process.stdin.flush()
            output = queue.Queue()
            reader = threading.Thread(target=lambda: output.put(process.stdout.readline()), daemon=True)
            readers.append(reader)
            reader.start()
            return json.loads(output.get(timeout=5))
        try:
            initialized = exchange({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
                'protocolVersion': '2025-06-18', 'capabilities': {},
                'clientInfo': {'name': 'cache-lifecycle-test', 'version': '1'}}})
            self.assertIn('serverInfo', initialized['result'])
            cache.rename(self.root / 'cache-backup')
            self.assertEqual(exchange({'jsonrpc': '2.0', 'id': 2, 'method': 'ping'})['result'], {})
        finally:
            try:
                process.stdin.close()
            except OSError:
                pass
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            for reader in readers:
                reader.join(timeout=5)
            process.stdout.close()
            process.stderr.close()
        self.assertEqual(process.returncode, 0)
        self.assertTrue(all(not reader.is_alive() for reader in readers))

    def test_relative_state_override_keeps_its_startup_directory_base(self):
        self.helper({'hook_event_name': 'UserPromptSubmit', 'prompt': 'Current input.'}, hook='UserPromptSubmit')
        expected = self.stored_status()
        profile = self.root / 'native-home/profile'
        profile.mkdir(parents=True)
        self.env.update(HOME=str(profile), USERPROFILE=str(profile),
            YIYUAN_ACCORD_TASK_STATE_DIR=os.path.relpath(self.state, self.work))
        before = self.files()
        messages = [
            {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {
                'protocolVersion': '2025-06-18', 'capabilities': {},
                'clientInfo': {'name': 'relative-state-test', 'version': '1'}}},
            {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/call', 'params': self.params},
        ]
        p = self.run_wire(('\n'.join(map(json.dumps, messages))+'\n').encode())
        self.assertEqual(p.returncode, 0, p.stderr)
        result = json.loads(p.stdout.splitlines()[-1])['result']['structuredContent']
        self.assertEqual(result['checkpoint'], {'state': 'observed', 'snapshot': expected})
        self.assertEqual(self.files(), before)
