import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
import {spawn,spawnSync} from 'node:child_process';
import {constants,generateKeyPairSync,verify} from 'node:crypto';
import {once} from 'node:events';
import {test} from 'node:test';
import {createReader,kalshiHeaders} from './providers.mjs';
const rpc=(method,params={},id=1)=>({jsonrpc:'2.0',method,params,id});
test('Kalshi path and bounded output',async()=>{
 const d=createReader({},async(u,opt)=>{
  assert.equal(u,'https://external-api.demo.kalshi.co/trade-api/v2/margin/markets?limit=1');
  assert.equal(opt.method,'GET');assert.equal(opt.redirect,'error');
  return Response.json({markets:[{ticker:'TEST',internal:'excluded'}],cursor:'next'});
 });
 const r=await d.list_perps({limit:1});assert.equal(r.markets[0].ticker,'TEST');assert.equal(r.markets[0].internal,undefined);assert(r.has_more);
 await assert.rejects(d.list_perps({limit:11}),/limit/);
});
test('CF Benchmarks direct auth, envelope, and input validation',async()=>{
 const d=createReader({CFB_ROUTE:'direct',CFB_USERNAME:'example',CFB_API_KEY:'fake'},async(u,opt)=>{
  assert.equal(u,'https://www.cfbenchmarks.com/api/v1/values?id=BRTI');
  assert.equal(opt.headers.Authorization,'Basic '+Buffer.from('example:fake').toString('base64'));
  return Response.json({serverTime:'2026-01-01T00:00:00Z',payload:{value:'1.23'}});
 });
 assert.equal((await d.get_index_value({index_id:'BRTI'})).payload.value,'1.23');
 await assert.rejects(d.get_index_value({index_id:'../orders'}),/Choose/);
});
test('Kalshi RSA and Ed25519 signatures exclude the query',()=>{
 const p='/trade-api/v2/cfbenchmarks/values';
 for(const algo of ['rsa','ed25519']){
  const {privateKey,publicKey}=generateKeyPairSync(algo,algo==='rsa'?{modulusLength:2048}:{});
  const h=kalshiHeaders('example',privateKey,p+'?id=BRTI','123');
  assert(verify(algo==='rsa'?'sha256':null,Buffer.from('123GET'+p),algo==='rsa'?{key:publicKey,padding:constants.RSA_PKCS1_PSS_PADDING,saltLength:32}:publicKey,Buffer.from(h['KALSHI-ACCESS-SIGNATURE'],'base64')));
 }
});
test('Stdio initializes and exposes exactly two read-only tools',()=>{
 const msgs=[rpc('initialize',{protocolVersion:'2025-11-25'},1),rpc('tools/list',{},2),rpc('tools/call',{name:'get_index_value',arguments:{index_id:'BRTI'}},3),rpc('tools/call',{name:'place_order'},4)];
 const p=spawnSync(process.execPath,[fileURLToPath(new URL('./server.mjs', import.meta.url)),'--stdio'],{env:{...process.env,DEMO_FIXTURES:'1'},input:msgs.map(x=>JSON.stringify(x)).join('\n')+'\n',encoding:'utf8',timeout:8000});
 assert.equal(p.status,0,p.stderr);
 const a=p.stdout.trim().split('\n').map(x=>JSON.parse(x));
 assert.equal(a[0].result.protocolVersion,'2025-11-25');
 assert.deepEqual(a[1].result.tools.map(t=>t.name),['list_perps','get_index_value']);
 assert(a[1].result.tools.every(t=>t.annotations.readOnlyHint));
 assert.equal(JSON.parse(a[2].result.content[0].text).source,'FIXTURE - NOT LIVE');
 assert.equal(a[3].error.code,-32602);
});
test('HTTP enforces token and Origin, and returns MCP tool fixtures',{timeout:10000},async(t)=>{
 const token='a'.repeat(64);
 const p=spawn(process.execPath,[fileURLToPath(new URL('./server.mjs', import.meta.url))],{env:{...process.env,PORT:'8787',BRIDGE_TOKEN:token,DEMO_FIXTURES:'1'},stdio:['ignore','ignore','pipe']});
 t.after(()=>p.kill());await Promise.race([once(p.stderr,'data'),once(p,'exit').then(()=>{throw Error('Server stopped');})]);
 const url='http://127.0.0.1:8787/mcp',headers={'Content-Type':'application/json',Accept:'application/json, text/event-stream'};
 const post=(msg,h={})=>fetch(url,{method:'POST',headers:{...headers,...h},body:JSON.stringify(msg)});
 const auth={Authorization:'Bearer '+token};
 assert.equal((await post(rpc('tools/list'))).status,401);
 assert.equal((await post(rpc('tools/list'),{...auth,Origin:'https://unexpected.example'})).status,403);
 const l=await (await post(rpc('tools/list'),auth)).json();assert.equal(l.result.tools.length,2);
 const b=await (await post(rpc('tools/call',{name:'list_perps'}),auth)).json();
 assert.equal(JSON.parse(b.result.content[0].text).source,'FIXTURE - NOT LIVE');
});

