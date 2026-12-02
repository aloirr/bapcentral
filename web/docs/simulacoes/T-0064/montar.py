"""T-0064 (2ª rodada): monta `proposta.html` (o desenho; um <template> por cenário) a partir de blocos repetidos.
Um layout só para todos os estados: Agora, Período, Diagnóstico (6 passos em 2 colunas de 3), Últimas rodadas.
Os textos são os da proposta; a implementação os monta no servidor (Jinja) a partir do estado do cron.
Uso: python docs/simulacoes/T-0064/montar.py"""
from pathlib import Path

CSS = """
/* --- Agora: a rodada em andamento, a barra fina e a prova de vida --- */
.vz-agora{gap:8px}
.vz-agora-txt{margin:0;font-weight:600;font-size:var(--t-corpo)}
.vz-prog{height:6px;border-radius:3px;background:var(--borda);overflow:hidden}
.vz-prog i{display:block;height:100%;border-radius:3px;background:var(--verde-escuro)}
.vz-agora-pe{display:flex;justify-content:space-between;gap:2px 16px;flex-wrap:wrap}
/* --- Período: campos, nota e a barra de botões no rodapé --- */
.vz-datas input{min-height:36px}
/* --- Diagnóstico: título + selo, a introdução, 6 passos em 2 colunas de 3 --- */
.vz-cab{display:flex;justify-content:flex-start;align-items:center;gap:6px 10px;flex-wrap:wrap}
.vz-cab p{margin:0;flex:1 1 100%}.vz-cab p b{color:var(--texto);font-weight:600}
.vz .selo-cinza{color:var(--texto)}                      /* contraste do selo cinza (Na fila, Diagnóstico no histórico) */
.vz button:disabled{opacity:1;background:var(--fundo);border:1px solid var(--borda);color:var(--suave);cursor:not-allowed}   /* um só botão apagado, texto legível */
.vz-passos{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));grid-auto-flow:column;grid-template-rows:repeat(3,auto);gap:4px 28px}
.vz-passos li{display:grid;grid-template-columns:24px minmax(0,1fr);gap:0 10px;align-items:start;padding:7px 8px;border-radius:8px}
.vz-passos li>div{display:grid;gap:1px;min-width:0}.vz-passos li b{font-size:var(--t-corpo)}
.vz-passos .vz-nota,.vz-passos .vz-nr,.vz-passos .vz-ult{overflow-wrap:anywhere}
.vz-ic{width:24px;height:24px;border-radius:50%;display:grid;place-items:center;font-size:13px;font-weight:700;line-height:1;box-sizing:border-box;background:var(--borda);color:var(--suave)}
.vz-ic:empty{background:none;border:2px solid var(--suave)}          /* ainda não: círculo vazio, contraste 3:1 ou mais */
.vz-feito .vz-ic{background:var(--c-d3f9d8);color:var(--c-1b5e20)}
.vz-andando{background:var(--verde-claro)}
.vz-andando .vz-ic:empty{border:2px solid var(--verde-escuro);background:radial-gradient(circle,var(--verde-escuro) 0 4px,transparent 5px)}
.vz-falhou{background:var(--alerta-claro)}.vz-falhou .vz-ic{background:var(--alerta);color:var(--branco)}
.vz-nr{font-size:13px;font-weight:600}.vz-nr small,.vz-ult,.vz-ult small{font-weight:400;font-size:12px;color:var(--suave)}
.vz-erro-txt{margin:4px 0 0;display:grid;gap:2px;font-size:13px}.vz-erro-txt b{font-size:var(--t-corpo);color:var(--alerta)}
.vz-barra{align-items:center}                        /* a regra .vz-barra que já existe ganha esta linha (sem classe nova) */
.selo-roda{background:var(--branco);color:var(--c-1b5e20);border:1px solid var(--verde-escuro)}   /* "rodando": contorno verde, texto 8:1; só nesta tela */
@media(max-width:700px){
  .vz-passos{grid-template-columns:minmax(0,1fr);grid-auto-flow:row;grid-template-rows:none}
  .vz-agora-pe{flex-direction:column}
  .vz-barra .vz-nota{flex:1 1 100%}
  .vz-linha.vz-datas{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.vz-datas input{width:100%;box-sizing:border-box;min-height:var(--alvo)}
}
"""

INTRO = "Teste de saúde do robô, sem guardar nada. Usa 1 dos 8 acessos de hoje (no máximo 2 testes por dia)."
PASSOS = [("Entrar na Máxima", "Faz o login de verdade, como uma pessoa."),
          ("Abrir o maxGestão", "Abre o módulo onde ficam as visitas."),
          ("Aplicar filtros", "Escolhe o dia e as opções do relatório."),
          ("Baixar 1 dia de 2 vendedores", "Baixa ontem e descarta as planilhas."),
          ("Conferir dados pessoais", "Confere que não sobrou nome, CNPJ, telefone nem e-mail de cliente."),
          ("Medir tempo e memória", "Mede quanto levou e quanta memória usou.")]
# o último diagnóstico sem problema (27/11 06h06): o número pequeno dentro de cada passo
OK = '<span class="selo selo-ok">ok</span>'
ULT = ["Último: 8 s", "Último: 6 s", "Último: 11 s", "Último: 14 s e 13 s", f"Último: nenhum {OK}",
       f"Último: duração 52 s {OK} <small>limite 15 min</small><br>memória 984 MB {OK} <small>limite 1.600 MB</small>"]
ICONE = {"feito": '<span class="vz-ic" role="img" aria-label="feito">✓</span>',
         "andando": '<span class="vz-ic" role="img" aria-label="em andamento"></span>',
         "espera": '<span class="vz-ic" role="img" aria-label="ainda não"></span>',
         "falhou": '<span class="vz-ic" role="img" aria-label="falhou">✗</span>'}
CLASSE = {"feito": "vz-feito", "andando": "vz-andando", "espera": "", "falhou": "vz-falhou"}

HIST_AGENDA = {"30": ("30/11 06h01", "Atualizado às 06h01."), "29": ("29/11 06h02", "Atualizado às 06h02."),
               "28": ("28/11 06h01", "Atualizado às 06h01.")}


def agora(texto, pct=None, inicio=None, viva=True):
    """Rodada em andamento (`inicio`): 1ª linha, barra (só se `pct`) e a linha de tempo com a prova de vida.
    Nada rodando: uma linha só, com a hora da última atualização."""
    if inicio is None:
        pe = "Atualizada às 11h58 · atualiza sozinha a cada 20 s" if viva else "Atualizada às 11h58"
        return (f'<section class="vz-cx vz-agora" role="status"><h2>Agora</h2>'
                f'<div class="vz-agora-pe"><span class="vz-agora-txt">{texto}</span><span class="vz-nota">{pe}</span></div></section>')
    barra = (f'<div class="vz-prog" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="{pct}" aria-label="Andamento"><i style="width:{pct}%"></i></div>'
             if pct is not None else "")
    return (f'<section class="vz-cx vz-agora" role="status"><h2>Agora</h2><p class="vz-agora-txt">{texto}</p>{barra}'
            f'<div class="vz-agora-pe vz-nota"><span>{inicio}</span><span>Atualizada às 11h58 · atualiza sozinha a cada 20 s</span></div></section>')


def periodo(nota=None, travado=False):
    """Campos e, no rodapé do bloco, a barra: botões juntos e o porquê à direita."""
    dis = " disabled" if travado else ""
    principal = "bt-neutro" if travado else "bt-principal"
    return ('<section class="vz-cx"><h2>Período</h2>'
            f'<div class="vz-linha vz-datas"><label>De <input type="date" value="2026-11-24"{dis}></label>'
            f'<label>Até <input type="date" value="2026-11-30"{dis}></label></div>'
            + f'<div class="vz-linha vz-barra"><button type="button" class="{principal}"{dis}>Atualizar visitas</button>'
              f'<button type="button" class="bt-neutro"{dis}>Baixar de novo</button>'
            + (f'<span class="vz-nota">{nota}</span>' if nota else "") + "</div></section>")


def passo(i, estado, extra=""):
    nome, o_que = PASSOS[i]
    return (f'<li class="{CLASSE[estado]}">{ICONE[estado]}<div><b>{i + 1} · {nome}</b>{f'<span class="vz-nota">{o_que}</span>' if o_que else ""}{extra}</div></li>')


def diagnostico(selo, ultimo, passos, botao_ativo, porque=""):
    cab = f'<p class="vz-nota">{INTRO}' + (f' <b>{ultimo}</b>' if ultimo else "") + "</p>"
    dis = "" if botao_ativo else " disabled"
    return (f'<section class="vz-cx vz-admin"><div class="vz-cab"><h2>Diagnóstico</h2>{selo}{cab}</div>'
            f'<ol class="vz-passos">{"".join(passos)}</ol>'
            f'<div class="vz-linha vz-barra"><button type="button" class="{"bt-neutro" if not botao_ativo else "bt-principal"}"{dis}>Rodar diagnóstico</button>'
            + (f'<span class="vz-nota">{porque}</span>' if porque else "") + "</div></section>")


def historico(linhas):
    """linhas: (quando, tipo, texto); tipo: ok | diag | erro"""
    li = []
    for n, (q, tipo, t) in enumerate(linhas):
        selo = {"ok": '<span class="selo selo-ok">Em dia</span>', "diag": '<span class="selo selo-cinza">Diagnóstico</span>'}[tipo]
        li.append(f'<li class="{"vz-topo" if n == 0 else ""}"><span class="vz-quando">{q}</span>{selo}<span class="vz-texto">{t}</span></li>')
    return f'<section class="vz-cx"><h2>Últimas rodadas</h2><ul class="vz-lista">{"".join(li)}</ul></section>'


def tpl(nome, situacao, cor, *blocos):
    return f'<template id="{nome}">\n<!--faixa:{situacao}|{cor}-->\n' + "\n".join(blocos) + "\n</template>\n"


def levou(txt):
    return f'<span class="vz-nr">{txt}</span>'


def ult(i):
    return f'<span class="vz-ult">{ULT[i]}</span>'


ULT_OK = "Último concluído: 27/11 06h06 · sem problema"
ULT_SEM = "Último sem problema: 27/11 06h06"
H_DIAG_ANTIGO = ("27/11 06h06", "diag", "Sem problema")
H_AGENDAS = [HIST_AGENDA["30"], HIST_AGENDA["29"], HIST_AGENDA["28"], ("27/11 06h03", "Atualizado às 06h03.")]
H_ROT = [(q, "ok", t) for q, t in H_AGENDAS]
FILA_ESPERA = [passo(i, "espera", ult(i)) for i in range(6)]
CONCLUIDO = [passo(0, "feito", levou("Levou 7 s")), passo(1, "feito", levou("Levou 6 s")),
             passo(2, "feito", levou("Levou 10 s")), passo(3, "feito", levou("Levou 13 s e 11 s (um por vendedor)")),
             passo(4, "feito", levou(f'Nenhum {OK}')),
             passo(5, "feito", levou(f'Duração 47 s {OK} <small>limite 15 min</small><br>Memória 912 MB {OK} <small>limite 1.600 MB</small>'))]

out = ['<!doctype html>',
       '<!-- T-0064 (2ª rodada): o desenho. Gerado por montar.py. Um <template> por cenário no lugar do conteúdo do `.vz` da tela real;',
       '     o comentário `faixa:` diz a "Situação" da faixa verde (mesmo estado do bloco Agora). O <style> traz só as classes NOVAS. -->',
       f"<style>{CSS}</style>"]

PEDIDO = "Pedido de 21/11 a 27/11 · dia 26/11 (4º de 5 a baixar) · vendedor 5 de 10"
# o histórico não lista o diagnóstico que o bloco Diagnóstico já mostra (o em andamento, o concluído ou o "último")
out.append(tpl("a-na-fila", "Atualizando pedido", "ok",
               agora(PEDIDO, 70, "Começou às 11h42 · há 16 min"),
               periodo("Aguarde a rodada em andamento terminar.", True),
               diagnostico('<span class="selo selo-cinza">Na fila · começa depois desta rodada</span>', ULT_OK, FILA_ESPERA, False),
               historico(H_ROT)))

b_passos = [passo(i, "feito", ult(i)) for i in range(3)] + [
    passo(3, "andando", f'<span class="vz-nr">Vendedor 1 de 2</span>{ult(3)}')] + [passo(i, "espera", ult(i)) for i in (4, 5)]
out.append(tpl("b-rodando", "Diagnóstico rodando", "ok",
               agora("Diagnóstico do robô", None, "Começou às 11h55 · há 3 min"),
               periodo("Aguarde a rodada em andamento terminar.", True),
               diagnostico('<span class="selo selo-roda">Rodando · passo 4 de 6</span>', ULT_OK, b_passos, False),
               historico(H_ROT)))

out.append(tpl("c-concluido", "Em dia", "ok",
               agora("Nada rodando. Próxima rodada: agenda de amanhã, a partir das 06h00.", viva=False),
               periodo(),
               diagnostico('<span class="selo selo-ok">Concluído às 11h58 · sem problema</span>', "", CONCLUIDO, True),
               historico(H_ROT)))

d_erro = ('<p class="vz-erro-txt"><b>A tela da Máxima mudou. Use o Atualizar visitas do programa do PC (BAP Tools) por enquanto.</b>'
          '<span class="vz-nota">Código para o suporte: TELA_MUDOU · etapa filtros</span></p>')
d_nao = lambda i: '<span class="vz-ult">Não chegou</span>'
d_passos = [passo(0, "feito", levou("Levou 8 s")), passo(1, "feito", levou("Levou 6 s")),
            passo(2, "falhou", d_erro), passo(3, "espera", d_nao(3)), passo(4, "espera", d_nao(4)), passo(5, "espera", d_nao(5))]
out.append(tpl("d-com-problema", "Parado: diagnóstico com problema", "alerta",
               agora("Nada rodando. Agenda e pedidos parados até um diagnóstico sem problema.", viva=False),
               periodo("Falta um diagnóstico sem problema.", True),
               diagnostico('<span class="selo selo-erro">Falhou às 11h58</span>', ULT_SEM, d_passos, True),
               historico(H_ROT)))

out.append(tpl("e-fila-sem-rodada", "Diagnóstico na fila", "ok",
               agora("Nada rodando."),
               periodo("O diagnóstico roda primeiro.", True),
               diagnostico('<span class="selo selo-cinza">Na fila · começa em até 10 min</span>', ULT_OK, FILA_ESPERA, False),
               historico(H_ROT)))

f_erro = ('<p class="vz-erro-txt"><b>Algo deu errado. Use o Atualizar visitas do programa do PC (BAP Tools) e avise o admin.</b>'
          '<span class="vz-nota">Código para o suporte: ERRO_INTERNO · etapa filtros</span></p>')
f_passos = [passo(0, "feito", levou("Levou 8 s")), passo(1, "feito", levou("Levou 6 s")),
            passo(2, "falhou", f_erro), passo(3, "espera", d_nao(3)), passo(4, "espera", d_nao(4)), passo(5, "espera", d_nao(5))]
out.append(tpl("f-limite-2-de-2", "Parado até amanhã", "alerta",
               agora("Nada rodando. Agenda e pedidos parados.", viva=False),
               periodo("Limite de hoje atingido.", True),
               diagnostico('<span class="selo selo-erro">Não roda hoje · tenta amanhã às 06h00</span>', ULT_SEM, f_passos, False, "2 de 2 testes hoje"),
               historico([("30/11 11h30", "diag", "Falhou no passo 3")] + H_ROT[:3])))

out.append(tpl("g-agenda", "Atualizando agenda", "ok",
               agora("Agenda de ontem (29/11) · vendedor 5 de 10", 50, "Começou às 11h42 · há 16 min"),
               periodo("Aguarde a rodada em andamento terminar.", True),
               diagnostico('<span class="selo selo-ok">Concluído às 11h30 · sem problema</span>', "", CONCLUIDO, True),
               historico([H_ROT[1], H_ROT[2], ("27/11 06h06", "diag", "Sem problema")])))

Path(__file__).with_name("proposta.html").write_text("\n".join(out), encoding="utf-8")
print("proposta.html montada")
