import {randomBytes,generateKeyPairSync,createHash,sign,privateDecrypt,createDecipheriv} from 'node:crypto'
import {readFileSync,writeFileSync,mkdtempSync,rmSync,linkSync} from 'node:fs'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {join} from 'node:path'
import assert from 'node:assert/strict'

const origem='https://cubo-prime.sweetpesto.chatgpt.site'
export async function transferir(privada,importar,dir,requisitar=fetch,area=dir){
 const nonce=randomBytes(32).toString('hex'),instante=Date.now()
 const {publicKey,privateKey}=generateKeyPairSync('rsa',{modulusLength:3072})
 const destino=publicKey.export({format:'der',type:'spki'}).toString('base64')
 const signed=Buffer.from(JSON.stringify(['cuboprime-salas-v1',nonce,instante,destino]))
 const assinatura=sign('sha256',signed,{key:privada,dsaEncoding:'ieee-p1363'}).toString('base64')
 const resp=await requisitar(origem+'/api/cubo-migracao',{method:'POST',redirect:'error',cache:'no-store',
  signal:AbortSignal.timeout(40000),headers:{'Content-Type':'application/json'},
  body:JSON.stringify({nonce,instante,destino,assinatura})})
 assert.equal(resp.status,200)
 let size=0
 const parts=[]
 for await(const part of resp.body){
  size+=part.length
  assert.ok(size<=12582912)
  parts.push(part)
 }
 const dec=v=>Buffer.from(v,'base64')
 const {chave,iv,body}=JSON.parse(Buffer.concat(parts).toString())
 const key=privateDecrypt({key:privateKey,oaepHash:'sha256'},dec(chave))
 const data=dec(body)
 const aes=createDecipheriv('aes-256-gcm',key,dec(iv))
 aes.setAAD(signed)
 aes.setAuthTag(data.subarray(-16))
 const {json,sha,total}=JSON.parse(Buffer.concat([aes.update(data.subarray(0,-16)),aes.final()]).toString())
 assert.ok(Number.isSafeInteger(total)&&total>0&&dec(sha).length===32)
 const digest=createHash('sha256').update(json).digest()
 assert.ok(digest.equals(dec(sha)))
 const tmp=mkdtempSync(join(area,'.receber-'))
 try{
  const file=join(tmp,'transferencia.json')
  writeFileSync(file,json,{mode:0o600,flag:'wx'})
  importar(file,join(tmp,'banco'),total,digest.toString('hex'))
  // O link atômico nunca substitui um banco anterior.
  linkSync(join(tmp,'banco/salas.sqlite'),join(dir,'salas.sqlite'))
 }finally{rmSync(tmp,{recursive:true,force:true})}
 return total
}
if(process.argv[1]===fileURLToPath(import.meta.url)){
 process.umask(0o077)
 try{
  const {importar}=await import(pathToFileURL(process.argv[2]))
  const n=await transferir(readFileSync(0),importar,'/var/lib/cuboprime',fetch,process.argv[3])
  console.log('Salas recuperadas e conferidas na VM:',n)
 }catch{
  console.error('Transferência interrompida. Mantenha a origem e confira a janela de migração.')
  process.exitCode=1
 }
}
