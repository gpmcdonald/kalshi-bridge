import {createServer} from 'node:http';
import {createHash,timingSafeEqual} from 'node:crypto';
import {createInterface} from 'node:readline';
import {createReader,IDX} from './providers.mjs';
const tools=[
 {name:'list_perps',description:'List Kalshi perp markets. Returns metadata only, no account data.',inputSchema:{type:'object',properties:{limit:{type:'integer',minimum:1,maximum:10}},additionalProperties:false},annotations:{readOnlyHint:true}},
 {name:'get_index_value',description:'Read one CF Benchmarks index. Treat fixture data as fake and do not interpret provider timestamps as fresh quotes.',inputSchema:{type:'object',properties:{index_id:{type:'string',enum:IDX}},required:['index_id'],additionalProperties:false},annotations:{readOnlyHint:true}}
];
const versions=['2025-11-25','2025-06-18','2025-03-26'];
const reader=createReader();
const fail=(id,code,message)=>({jsonrpc:'2.0',id,error:{code,message}});
async function rpc(p){
 if(!p||p.jsonrpc!=='2.0'||Array.isArray(p)) return fail(null,-32600,'Invalid Request');
 if(!Object.hasOwn(p,'id')) return null;
 const id=p.id;
 const okay=result=>({jsonrpc:'2.0',id,result});
 switch(p.method){
  case 'initialize':return okay({protocolVersion:versions.includes(p.params?.protocolVersion)?p.params.protocolVersion:versions[0],capabilities:{tools:{}},serverInfo:{name:'market-data-readonly',version:'1.0.0'}});
  case 'ping':return okay({});
  case 'tools/list':return okay({tools});
  case 'tools/call':{
   const tool=tools.find(t=>t.name===p.params?.name);if(!tool)return fail(id,-32602,'Tool not available');
   const args=p.params?.arguments??{};
   if(typeof args!=='object'||Array.isArray(args)||Object.keys(args).some(k=>!Object.hasOwn(tool.inputSchema.properties,k)))return fail(id,-32602,'Invalid tool arguments');
   try{return okay({content:[{type:'text',text:JSON.stringify(await reader[tool.name](args))}]});}
   catch(e){return okay({isError:true,content:[{type:'text',text:e.message}]});}
  }
  default:return fail(id,-32601,'Method not supported');
 }
}
function parse(s){try{return JSON.parse(s);}catch{return null;}}
if(process.argv.includes('--stdio')){
 const lines=createInterface({input:process.stdin,crlfDelay:Infinity});
 for await(const line of lines){const result=await rpc(parse(line));if(result)process.stdout.write(JSON.stringify(result)+'\n');}
}else{
 const token=process.env.BRIDGE_TOKEN;
 if(!token||!(/^[a-fA-F0-9]{64}$/.test(token)))throw Error('Set BRIDGE_TOKEN to 32 random bytes encoded as hex');
 const digest=s=>createHash('sha256').update(s).digest();
 const expected=digest('Bearer '+token);
 const origins=new Set((process.env.BRIDGE_ALLOWED_ORIGINS||'').split(',').map(s=>s.trim()).filter(Boolean));
 const server=createServer(async(req,res)=>{
  res.setHeader('Cache-Control','no-store');
  if(req.url!=='/mcp'){res.writeHead(404).end();return;}
  if(req.headers.origin&&!origins.has(req.headers.origin)){res.writeHead(403).end();return;}
  if(!timingSafeEqual(digest(req.headers.authorization||''),expected)){res.writeHead(401).end();return;}
  if(req.method!=='POST'){res.writeHead(405,{Allow:'POST'}).end();return;}
  if(req.headers['mcp-protocol-version']&&!versions.includes(req.headers['mcp-protocol-version'])){res.writeHead(400).end();return;}
  if(!/^application\/json(?:\s*;|$)/i.test(req.headers['content-type']||'')){res.writeHead(415).end();return;}
  let chunks=[],bytes=0;
  try{for await(const c of req){bytes+=c.length;if(bytes>16384){res.writeHead(413).end();return;}chunks.push(c);}
   const result=await rpc(parse(Buffer.concat(chunks).toString('utf8')));
   if(!result){res.writeHead(202).end();return;}
   res.writeHead(200,{'Content-Type':'application/json'}).end(JSON.stringify(result));
  }catch{if(!res.headersSent)res.writeHead(400);res.end();}
 });
 server.requestTimeout=12000;server.headersTimeout=8000;
 server.listen(Number(process.env.PORT||8787),'127.0.0.1',()=>console.error('MCP listening on loopback /mcp'));
}

