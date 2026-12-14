import assert from 'node:assert/strict';
import { writeFileSync } from 'node:fs';
import { abrir, cifrar, origem } from './arturo.mjs';

// Nem um cifrador legítimo pode substituir o tar aprovado.
const falso = Buffer.from('pacote de teste');
const { dados, recibo } = cifrar(falso);
assert(!dados.includes(falso));
assert.throws(() => abrir(recibo, () => dados), /recusada/);
for (const valor of ['', 'outra origem', recibo.replace(/:\d+:/, ':1000000000000:')]) {
  let pediu = false;
  assert.throws(() => abrir(valor, () => { pediu = true; }));
  assert(!pediu);
}
assert.throws(() => abrir(recibo, () => Buffer.concat([dados, falso])));
const outraChave = cifrar(falso).recibo.split(':')[2];
assert.throws(() => abrir(recibo.slice(0, -64) + outraChave, () => dados), /authenticate/);
console.log('OK validade, pacote não aprovado, adulteração e chave incorreta');

// O ensaio positivo é local, com a cópia privada e o Git originais.
if (process.env.ARTURO_ZIP) {
  const tar = origem(process.env.ARTURO_ZIP, process.env.ARTURO_GIT);
  const transporte = cifrar(tar);
  assert(abrir(transporte.recibo, () => transporte.dados).equals(tar));
  writeFileSync(`${process.env.p}/blob`, transporte.dados, { flag: 'wx', mode: 0o600 });
  writeFileSync(`${process.env.p}/recibo`, transporte.recibo, { flag: 'wx', mode: 0o600 });
}
