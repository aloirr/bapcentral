// Nenhuma dependência de npm. O ZIP de retomada e o histórico ficam na origem.
import { execFileSync } from 'node:child_process';
import { createCipheriv, createDecipheriv, createHash, randomBytes } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const repo = 'aloirr/bapcentral';
const segredo = 'ARTURO_HML_BBAD725';
const revisao = 'bbad7259098b64db8dd796e1025da4752de64608fb6bdce91da121020d5f4dbb';
const zip = 'ee50d21829d1f908bee16c05d56bc578441a0694dbfc4acc65cd30a18596b91b';
const pacote = '5af62699a4ed74af5487243a08acd5f3809f660f44b1d51cf33580fe56040413';
const validade = 15 * 60_000;
const sha = dados => createHash('sha256').update(dados).digest('hex');
const blob = dados => createHash('sha1').update(`blob ${dados.length}\0`).update(dados).digest('hex');
const contexto = fim => Buffer.from([repo, revisao, zip, pacote, fim].join(':'));
const exigir = condicao => { if (!condicao) throw new Error('Verificação recusada'); };

function rodar(cmd, args, input) {
  return execFileSync(cmd, args, { input, maxBuffer: 16 * 1024 * 1024, stdio: 'pipe' });
}

export function origem(arquivo, diretorio) {
  const dados = readFileSync(arquivo);
  exigir(sha(dados) === zip);
  const git = (...args) => rodar('git', ['-C', resolve(diretorio), ...args]);
  exigir(git('rev-parse', 'HEAD').toString().trim() === revisao);
  // Lê os mesmos bytes conferidos, sem extrair o ZIP no checkout.
  const ler = nome => rodar('python3', ['-I', '-c',
    'import io,sys,zipfile; sys.stdout.buffer.write(zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())).read(sys.argv[1]))',
    nome], dados);
  exigir(git('archive', '--format=zip', '--prefix=arturo/', revisao).equals(ler('Arturo-fonte-bbad725.zip')));
  const tar = ler('Arturo-homologacao.tar.gz');
  exigir(sha(tar) === pacote);
  return tar;
}

export function cifrar(tar) {
  const chave = randomBytes(32);
  const iv = randomBytes(12);
  const fim = Date.now() + validade;
  const aes = createCipheriv('aes-256-gcm', chave, iv);
  aes.setAAD(contexto(fim));
  const dados = Buffer.concat([iv, aes.update(tar), aes.final(), aes.getAuthTag()]);
  return { dados, recibo: [blob(dados), fim, chave.toString('hex')].join(':') };
}

export function abrir(recibo, obter) {
  exigir(/^[a-f0-9]{40}:\d{13}:[a-f0-9]{64}$/.test(recibo));
  const [id, fim, chave] = recibo.split(':');
  const agora = Date.now();
  exigir(+fim > agora && +fim <= agora + validade);
  const dados = obter(id);
  exigir(blob(dados) === id);
  const aes = createDecipheriv('aes-256-gcm', Buffer.from(chave, 'hex'), dados.subarray(0, 12));
  aes.setAAD(contexto(fim));
  aes.setAuthTag(dados.subarray(-16));
  const tar = Buffer.concat([aes.update(dados.subarray(12, -16)), aes.final()]);
  exigir(sha(tar) === pacote && Date.now() < +fim);
  return tar;
}

const api = (caminho, ...args) => ['api', `repos/${repo}/${caminho}`, ...args];

function existeSegredo() {
  return rodar('gh', api('actions/secrets', '--paginate', '--jq', '.secrets[].name'))
    .toString().split('\n').includes(segredo);
}

function entregar(dados, recibo) {
  // Exige permissão de Secrets antes de gravar qualquer objeto. Nunca substitui segredo conhecido.
  exigir(!existeSegredo());
  rodar('gh', api('actions/secrets/public-key'));
  const resposta = rodar('gh', api('git/blobs', '--method', 'POST', '--input', '-'),
    JSON.stringify({ encoding: 'base64', content: dados.toString('base64') }));
  exigir(JSON.parse(resposta.toString()).sha === blob(dados));
  rodar('gh', ['secret', 'set', segredo, '--repo', repo], recibo);

  // Revogação no cliente que publicou. O executor não pode administrar segredos.
  const retirar = () => {
    try {
      rodar('gh', ['secret', 'delete', segredo, '--repo', repo]);
      exigir(!existeSegredo());
      console.log('Segredo temporário removido e ausência conferida.');
    } catch {
      console.error('Verifique e remova o segredo ARTURO_HML_BBAD725 no GitHub.');
      process.exitCode = 1;
    }
  };
  process.once('exit', retirar);
  for (const sinal of ['SIGINT', 'SIGTERM', 'SIGHUP']) {
    process.once(sinal, () => process.exit(1));
  }
  console.log('Entrega pronta. Mantenha o cliente aberto até a retirada automática.');
  setTimeout(() => {}, Math.max(0, Number(recibo.split(':')[1]) - Date.now()));
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    const [, , modo, caminho, diretorio] = process.argv;
    if (modo === 'receber') {
      const recibo = process.env.ARTURO_HML;
      delete process.env.ARTURO_HML;
      const tar = abrir(recibo, id => rodar('gh', api(`git/blobs/${id}`, '-H', 'Accept: application/vnd.github.raw+json')));
      writeFileSync(caminho, tar, { mode: 0o600, flag: 'wx' });
    } else {
      exigir(modo === 'conferir' || modo === 'entregar');
      const tar = origem(caminho, diretorio);
      const { dados, recibo } = cifrar(tar);
      exigir(abrir(recibo, () => dados).equals(tar));
      if (modo === 'entregar') entregar(dados, recibo);
    }
    console.log('Pacote de homologação do Arturo conferido.');
  } catch {
    console.error('Arturo recusado. Confira origem, integridade, permissões e validade da entrega.');
    process.exitCode = 1;
  }
}
