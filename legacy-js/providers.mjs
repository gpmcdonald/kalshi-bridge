import {readFile} from 'node:fs/promises';
import {constants, createPrivateKey, sign} from 'node:crypto';
const PROD='https://external-api.kalshi.com';
const DEMO='https://external-api.demo.kalshi.co';
export const IDX=['BRTI','BNBUSD_RTI'];
export function kalshiHeaders(keyId,key,path,ts=String(Date.now())){
  path=path.split('?')[0];
  const msg=Buffer.from(ts+'GET'+path);
  const sig=key.asymmetricKeyType==='ed25519'?sign(null,msg,key):
    key.asymmetricKeyType==='rsa'?sign('sha256',msg,{key,padding:constants.RSA_PKCS1_PSS_PADDING,saltLength:32}):null;
  if(!sig) throw Error('Expected an RSA or Ed25519 Kalshi private key');
  return {'KALSHI-ACCESS-KEY':keyId,'KALSHI-ACCESS-TIMESTAMP':ts,'KALSHI-ACCESS-SIGNATURE':sig.toString('base64')};
}
export function createReader(env=process.env,fetcher=fetch){
  const get=async(url,headers={})=>{
    let r;try{r=await fetcher(url,{method:'GET',headers:{Accept:'application/json',...headers},redirect:'error',signal:AbortSignal.timeout(8000)});}
    catch{throw Error('Data provider was unreachable or timed out');}
    if(!r.ok) throw Error('Upstream HTTP '+r.status+(r.status===401||r.status===403?' (check credentials, environment and data entitlement)':r.status===429?' (rate limited; wait and retry)':''));
    return r.json();
  };
  const signed=async(path)=>{
    if(!env.KALSHI_API_KEY_ID||!env.KALSHI_PRIVATE_KEY_FILE) throw Error('Set KALSHI_API_KEY_ID and KALSHI_PRIVATE_KEY_FILE on the bridge');
    let key;try{key=createPrivateKey(await readFile(env.KALSHI_PRIVATE_KEY_FILE));}catch{throw Error('Could not load the configured Kalshi private key');}
    return kalshiHeaders(env.KALSHI_API_KEY_ID,key,path);
  };
  return {
    async list_perps({limit=5}={}){
      if(!Number.isInteger(limit)||limit<1||limit>10) throw Error('limit must be an integer from 1 through 10');
      const source=env.KALSHI_ENV==='production'?'production':'demo';
      if(env.DEMO_FIXTURES==='1') return {source:'FIXTURE - NOT LIVE',markets:[{ticker:'EXAMPLE-PERP',title:'Example perp',status:'active'}],has_more:false};
      const path='/trade-api/v2/margin/markets';
      const d=await get((source==='production'?PROD:DEMO)+path+'?limit='+limit);
      if(!Array.isArray(d.markets)) throw Error('Unexpected Kalshi markets response');
      return {source:'Kalshi '+source,retrieved_at:new Date().toISOString(),has_more:!!d.cursor,markets:d.markets.slice(0,limit).map(x=>({ticker:x.ticker,title:x.title,status:x.status,contract_size:x.contract_size,underlying_multiplier:x.underlying_multiplier}))};
    },
    async get_index_value({index_id}={}){
      if(!IDX.includes(index_id)) throw Error('Choose BRTI or BNBUSD_RTI');
      const route=env.CFB_ROUTE||'kalshi';
      if(!['kalshi','direct'].includes(route)) throw Error('CFB_ROUTE must be kalshi or direct');
      if(env.DEMO_FIXTURES==='1') return {source:'FIXTURE - NOT LIVE',index_id,provider_time:'2026-01-01T00:00:00Z',payload:{value:'12345.67'}};
      let d;
      if(route==='kalshi'){
        const path='/trade-api/v2/cfbenchmarks/values';
        d=(await get(PROD+path+'?'+new URLSearchParams({id:index_id}),await signed(path))).data;
      }else{
        if(!env.CFB_USERNAME||!env.CFB_API_KEY) throw Error('Set licensed CF Benchmarks credentials on the bridge');
        const creds=Buffer.from(env.CFB_USERNAME+':'+env.CFB_API_KEY).toString('base64');
        d=await get('https://www.cfbenchmarks.com/api/v1/values?'+new URLSearchParams({id:index_id}),{Authorization:'Basic '+creds});
      }
      if(!d||!Object.hasOwn(d,'payload')||d.error) throw Error('No benchmark payload returned');
      return {source:route==='kalshi'?'CF Benchmarks via Kalshi':'CF Benchmarks direct',index_id,provider_time:d.serverTime??null,payload:d.payload};
    }
  };
}

