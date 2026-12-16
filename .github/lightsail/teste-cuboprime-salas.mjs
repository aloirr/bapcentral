import {generateKeyPairSync,randomBytes} from 'node:crypto'
import assert from 'node:assert/strict'
import {mkdtempSync,rmSync,readdirSync} from 'node:fs'
import {join,resolve} from 'node:path'
import {tmpdir} from 'node:os'
import {DatabaseSync} from 'node:sqlite'
import {pathToFileURL} from 'node:url'
import {transferir} from './cuboprime-salas.mjs'
import {manutencao} from './cuboprime-origem.mjs'

const {importar}=await import(pathToFileURL(resolve(process.argv[2],'servidor/importar.mjs')))
const dir=mkdtempSync(join(tmpdir(),'salas-'))
const {privateKey,publicKey}=generateKeyPairSync('ec',{namedCurve:'P-256'})
const key=privateKey.export({format:'pem',type:'pkcs8'})
const spki=publicKey.export({format:'der',type:'spki'}).toString('base64')
const rows=Array.from({length:8},(_,i)=>({
 code:randomBytes(32).toString('hex'),revision:i+1,expires:Date.now()+1e6,
 data:JSON.stringify({game:{players:[{},null,null],phase:'walk',caderno:'Áurea'.repeat(i>=5?8000:20)},occupied:[randomBytes(32).toString('hex'),null,null]})
}))
let chamadas=0,total=8,anteriores
const env={DB:{prepare:q=>q,batch:async queries=>{
 assert.equal(queries.length,2)
 assert.ok(queries.every(q=>q.startsWith('SELECT ')))
 chamadas++
 return [{success:true,results:[{n:total}]},{success:true,results:rows}]
}}}
const src=manutencao({fetch:()=>new Response('jogo')},spki)
const request=(url,opt)=>{
 const headers=new Headers(opt.headers)
 headers.set('Content-Length',Buffer.byteLength(opt.body||''))
 return src.fetch(new Request(url,{...opt,headers}),env)
}
const origin='https://cubo-prime.sweetpesto.chatgpt.site'
const simular=async(url,opt)=>{
 assert.equal(url,origin+'/api/cubo-migracao')
 assert.equal(opt.redirect,'error')
 const r=await request(url,opt)
 if(r.ok){
  const body=await r.clone().text()
  assert.ok(!body.includes(rows[0].code)&&!body.includes('occupied'))
  anteriores=body
 }
 return r
}
const importarLocal=(f=simular)=>transferir(key,importar,dir,f)
try{
 assert.equal((await request(origin+'/api/room',{method:'POST'})).status,503)
 assert.equal(await (await request(origin+'/',{})).text(),'jogo')
 assert.equal((await request(origin+'/api/cubo-migracao',{method:'POST',body:'{}'})).status,403)
 await assert.rejects(importarLocal((url,opt)=>{
  const data=JSON.parse(opt.body)
  data.nonce='0'.repeat(64)
  return request(url,{...opt,body:JSON.stringify(data)})
 }))
 assert.equal(chamadas,0)
 total=9
 await assert.rejects(importarLocal())
 total=8
 const full=rows[7].data
 rows[7].data=full.slice(0,-1)
 await assert.rejects(importarLocal())
 rows[7].data=full
 await assert.rejects(importarLocal(async()=>new Response(anteriores)))
 assert.deepEqual(readdirSync(dir),[])
 assert.equal(await importarLocal(),8)
 await assert.rejects(importarLocal())
 assert.deepEqual(readdirSync(dir),['salas.sqlite'])
 const db=new DatabaseSync(join(dir,'salas.sqlite'),{readOnly:true})
 const all=db.prepare('SELECT * FROM trio_rooms ORDER BY revision').all()
 db.close()
 assert.equal(JSON.stringify(all),JSON.stringify(rows))
 console.log('8 salas sintéticas, 3 extensas. Pausa, autenticação, sigilo, rejeição de repetição e restauração conferidos.')
}finally{rmSync(dir,{recursive:true,force:true})}
