// Somente para a versão temporária do servidor de origem durante o corte.
// Fixar a chave pública SPKI da VM no build. Jamais aceitá-la na requisição.
const enc=new TextEncoder()
const bytes=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))
const b64=b=>{
 let result=''
 const v=new Uint8Array(b)
 for(let i=0;i<v.length;i+=8192)result+=String.fromCharCode(...v.subarray(i,i+8192))
 return btoa(result)
}
export function manutencao(servidor,spki){
 const headers={'Cache-Control':'private, no-store','Referrer-Policy':'no-referrer'}
 return {async fetch(req,env,ctx){
  const u=new URL(req.url)
  // O servidor anterior não recebe escritas durante a exportação.
  if(u.pathname==='/api/room')return Response.json({error:'Salas em manutenção. Tente novamente em breve.'},
   {status:503,headers:{...headers,'Retry-After':'60'}})
  if(u.pathname!=='/api/cubo-migracao')return servidor.fetch(req,env,ctx)
  const negar=()=>new Response(null,{status:403,headers})
  if(req.method!=='POST'||u.search||u.origin!=='https://cubo-prime.sweetpesto.chatgpt.site'||
    !(Number(req.headers.get('Content-Length'))>0&&Number(req.headers.get('Content-Length'))<=2048))return negar()
  try{
   const msg=await req.text()
   if(msg.length>2048)return negar()
   const {nonce,instante,destino,assinatura}=JSON.parse(msg)
   if(!Number.isSafeInteger(instante)||Math.abs(Date.now()-instante)>90000||
      !/^[a-f0-9]{64}$/.test(nonce)||typeof destino!=='string')return negar()
   const signed=enc.encode(JSON.stringify(['cuboprime-salas-v1',nonce,instante,destino]))
   const auth=await crypto.subtle.importKey('spki',bytes(spki),{name:'ECDSA',namedCurve:'P-256'},false,['verify'])
   if(!await crypto.subtle.verify({name:'ECDSA',hash:'SHA-256'},auth,bytes(assinatura),signed))return negar()
   const target=await crypto.subtle.importKey('spki',bytes(destino),{name:'RSA-OAEP',hash:'SHA-256'},false,['encrypt'])
   if(target.algorithm.modulusLength!==3072)return negar()
   const [count,rows]=await env.DB.batch([
    env.DB.prepare('SELECT count(*) AS n FROM trio_rooms'),
    env.DB.prepare('SELECT code,revision,expires,data FROM trio_rooms ORDER BY code')])
   const total=count.results[0].n
   if(!count.success||!rows.success||!total||total!==rows.results.length)throw Error()
   const json=JSON.stringify(rows.results)
   if(enc.encode(json).length>4194304)throw Error()
   const sha=b64(await crypto.subtle.digest('SHA-256',enc.encode(json)))
   const aes=await crypto.subtle.generateKey({name:'AES-GCM',length:256},true,['encrypt'])
   const iv=crypto.getRandomValues(new Uint8Array(12))
   const chave=await crypto.subtle.encrypt('RSA-OAEP',target,await crypto.subtle.exportKey('raw',aes))
   const body=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:signed},aes,
     enc.encode(JSON.stringify({json,sha,total})))
   return Response.json({iv:b64(iv),chave:b64(chave),body:b64(body)},{headers})
  }catch{return negar()}
 }}
}
