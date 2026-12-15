// A conta do painel é criada na origem. Apenas os pontos públicos AT1 e VM1
// passam pelo executor. A chave pessoal PK1 permanece no aparelho do titular.
import { createECDH, createHash, createPrivateKey, createPublicKey, diffieHellman,
  generateKeyPairSync, hkdfSync } from 'node:crypto';
import { fstatSync, readFileSync, writeFileSync } from 'node:fs';

const contexto = 'arturo.macuxifdv.com.br/aloirr/primeiro-acesso/v1';
const par = () => generateKeyPairSync('ec', { namedCurve: 'prime256v1' });
const codificar = bytes => bytes.toString('base64url');

function exigir(ok) {
  if (!ok) throw new Error();
}

function decodificar(texto, tamanho) {
  const b = Buffer.from(texto, 'base64url');
  exigir(b.length === tamanho && codificar(b) === texto);
  return b;
}

function ponto(chave) {
  const { crv, x, y } = chave.export({ format: 'jwk' });
  exigir(crv === 'P-256');
  return Buffer.concat([Buffer.from([4]), decodificar(x, 32), decodificar(y, 32)]);
}

function importar(bytes) {
  exigir(bytes[0] === 4);
  // OpenSSL verifica se o ponto não comprimido pertence à curva.
  const key = { kty: 'EC', crv: 'P-256', x: codificar(bytes.subarray(1, 33)),
    y: codificar(bytes.subarray(33)) };
  const publica = createPublicKey({ key, format: 'jwk' });
  exigir(ponto(publica).equals(bytes));
  return publica;
}

function destinatario(texto) {
  exigir(texto.startsWith('AT1.') && texto.length === 91);
  return importar(decodificar(texto.slice(4), 65));
}

// Os dois lados usam os mesmos papéis, contexto e ordem. A marca identifica
// a dupla de chaves públicas. A origem do retorno é conferida no run aprovado.
function combinar(privada, outra, origem) {
  const local = ponto(createPublicKey(privada));
  const remoto = ponto(outra);
  exigir(!local.equals(remoto));
  const [titular, vm] = origem ? [remoto, local] : [local, remoto];
  const sal = createHash('sha256').update(titular).update(vm).digest();
  const comum = diffieHellman({ privateKey: privada, publicKey: outra });
  const material = Buffer.from(hkdfSync('sha256', comum, sal, contexto, 32));
  comum.fill(0);
  const senha = 'A7!' + codificar(material);
  material.fill(0);
  return { senha, retorno: 'VM1.' + sal.toString('hex').slice(0, 32) + '.' + codificar(vm) };
}

function entrada() {
  const b = readFileSync(0);
  exigir(b.length <= 220);
  return b.toString('utf8');
}

function privado() {
  exigir(fstatSync(0).isFIFO());
  const texto = entrada();
  exigir(texto.startsWith('PK1.'));
  const der = decodificar(texto.slice(4), 138);
  const chave = createPrivateKey({ key: der, format: 'der', type: 'pkcs8' });
  exigir(chave.asymmetricKeyType === 'ec' && chave.asymmetricKeyDetails.namedCurve === 'prime256v1');
  exigir(der.equals(chave.export({ format: 'der', type: 'pkcs8' })));
  // Um PKCS#8 canônico pode trazer um ponto incompatível com o escalar privado.
  const curva = createECDH('prime256v1');
  curva.setPrivateKey(decodificar(chave.export({ format: 'jwk' }).d, 32));
  exigir(curva.getPublicKey().equals(ponto(createPublicKey(chave))));
  return chave;
}

function executar(acao, resposta) {
  exigir(process.argv.length === (acao === 'receber' ? 4 : 3));
  if (acao === 'validar') {
    destinatario(entrada());
    return;
  }
  if (acao === 'publico') {
    process.stdout.write('AT1.' + codificar(ponto(createPublicKey(privado()))));
    return;
  }
  // Bash captura dados privados em pipe anônimo. Nunca em terminal ou arquivo.
  exigir(fstatSync(1).isFIFO());
  if (acao === 'origem') {
    const publica = destinatario(entrada());
    const { senha, retorno } = combinar(par().privateKey, publica, true);
    writeFileSync('retorno', retorno + '\n', { mode: 0o600, flag: 'wx' });
    process.stdout.write(senha);
  } else if (acao === 'gerar') {
    const der = par().privateKey.export({ type: 'pkcs8', format: 'der' });
    process.stdout.write('PK1.' + codificar(der));
  } else if (acao === 'receber') {
    exigir(/^VM1\.[a-f0-9]{32}\.[A-Za-z0-9_-]{87}$/.test(resposta));
    const outra = importar(decodificar(resposta.split('.')[2], 65));
    const { senha, retorno } = combinar(privado(), outra, false);
    exigir(resposta === retorno);
    process.stdout.write(senha);
  } else {
    throw new Error();
  }
}

try {
  executar(process.argv[2], process.argv[3]);
} catch {
  console.error('Arturo Web: código de acesso ou canal privado inválido.');
  process.exitCode = 1;
}
