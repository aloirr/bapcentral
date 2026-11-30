"""T-0064 (RN-VIS-010): o diagnóstico das visitas passo a passo e a atualização automática da tela.
O estado do diagnóstico e da rodada sai de UMA função pura (`visitas.estado_da_tela`); a tela só o mostra. Tudo fictício:
nenhum nome, CNPJ, telefone ou e-mail. Regra: o diagnóstico mostra o estado e o passo; só o último concluído dá números;
os botões do Período ficam apagados com rodada ou diagnóstico a esperar; a tela se atualiza sozinha enquanto há o que esperar."""
import json
import re
import secrets
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import visitas
from app.main import criar_app
from app.visitas import MANAUS, estado_da_tela
from conftest import token_form

VTOKEN = secrets.token_urlsafe(32)
H = {"Authorization": f"Bearer {VTOKEN}"}
AGORA = datetime(2026, 11, 30, 11, 58, 0, tzinfo=MANAUS)           # segunda-feira, em Manaus


def em(dias=0, h=11, m=58):
    return (AGORA.replace(hour=h, minute=m) + timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%S-04:00")


def ymd(dias=0):
    return (AGORA + timedelta(days=dias)).strftime("%Y%m%d")


def estado(diag="ok", ra=None, pedido=None, pausado=None, barrado=None, total=1, por_motivo=None, indice=None, diag_em=None, diag_codigo=None):
    return {"diagnostico": {"estado": diag, "em": diag_em or em(0, 11, 58), "codigo": diag_codigo or ("OK" if diag == "ok" else None)},
            "pausado": pausado, "pedido": pedido, "rodada_ativa": ra, "login_barrado": barrado,
            "falhas_seguidas": {"fase": None, "n": 0}, "indice": indice or {}, "pc": {},
            "tentativas_hoje": {"dia": ymd(), "total": total, "por_motivo": por_motivo or {}},
            "fechados_pc_em": None, "conhecidas": {}, "avisos": {"lotes_sem_confirmar_vencidos": 0}}


def rodada(motivo="diagnostico", codigo="OK", quando=None, fase=None, dur=47, pico=912, medidas="padrao", dias=None, **kw):
    if medidas == "padrao":
        medidas = {"tempos_s": {"login": 7.4, "maxgestao": 6.1, "filtros": 10.3, "vendedor": [12.9, 10.8]}, "fonte_pico": "cgroup",
                   "chromium": "x", "espelho": {"colunas_fora": ["KM DIST", "BONIF"], "limpos": {"CLIENTE": 3}}}
    return {"id": "R" + (quando or em(0, 11, 55))[:19].replace("-", "").replace(":", ""), "motivo": motivo, "codigo": codigo,
            "status": visitas.STATUS_DO_CODIGO[codigo], "fase": fase, "dias": dias or [ymd(-1)], "dias_ok": [], "dias_faltando": [],
            "erros_vendedor": 0, "duracao_s": dur, "pico_mb": pico, "achados": None, "medidas": medidas, "proxima": "",
            "em": quando or em(0, 11, 55), **kw}


def ativa(motivo="diagnostico", fase="grade", dia=None, feitos=1, total=2, dias=None, inicio=None):
    return {"id": "R20261130T115500", "vence_em": em(0, 12, 30), "motivo": motivo, "dias": dias or [ymd(-1)], "fase": fase,
            "inicio": inicio or em(0, 11, 55), "dia": dia or ymd(-1), "feitos": feitos, "total": total}


def tela(e, rodadas=(), agora_=AGORA):
    return estado_da_tela(e, list(rodadas), agora_)


def passos(t):
    return {p["n"]: p for p in t["diag"]["passos"]}


def texto_dos_passos(t):
    return json.dumps(t["diag"]["passos"], ensure_ascii=False)


DIAG_ANTIGO = rodada(quando=em(-3, 6, 6), dur=52, pico=984,
                     medidas={"tempos_s": {"login": 8.1, "maxgestao": 6.4, "filtros": 11.2, "vendedor": [14.3, 12.7]}})


# ---------------------------------------------------------------- o mapa fase -> passo (contrato v1.4, §3.3)
@pytest.mark.parametrize("fase,passo", [(None, 1), ("login", 1), ("inicio", 1), ("maxgestao", 2), ("menu", 2), ("filtros", 3),
                                        ("grade", 4), ("espelho", 4), ("salvar", 4), ("filtro", 5)])
def test_RN_VIS_010_fase_do_cron_vira_o_passo_do_diagnostico(fase, passo):
    t = tela(estado("pendente", ra=ativa(fase=fase, feitos=None, total=None)), [DIAG_ANTIGO])
    assert t["diag"]["passo_atual"] == passo and t["diag"]["selo"]["texto"] == f"Rodando · passo {passo} de 6"
    p = passos(t)
    assert [p[i]["estado"] for i in range(1, 7)] == ["feito"] * (passo - 1) + ["andando"] + ["espera"] * (6 - passo)


def test_RN_VIS_010_o_passo_6_so_fecha_no_fim_e_a_falha_vai_para_o_passo_da_fase():
    assert visitas.PASSO_DA_FASE.get("fim") is None and 6 not in visitas.PASSO_DA_FASE.values()
    assert visitas.passo_da_falha({"fase": "filtros"}) == 3 and visitas.passo_da_falha({"fase": "filtro"}) == 5
    assert visitas.passo_da_falha({"fase": None}, "PARCIAL_TEMPO") == 4 and visitas.passo_da_falha({"fase": None}) == 1


# ---------------------------------------------------------------- cada estado do diagnóstico
def test_RN_VIS_010_na_fila_depois_da_rodada_em_andamento():
    e = estado("pendente", ra=ativa("pedido", dias=[ymd(-8), ymd(-7), ymd(-5), ymd(-4), ymd(-3)], dia=ymd(-4), feitos=5, total=10),
               pedido={"id": "P1", "de": ymd(-9), "ate": ymd(-3), "refazer": False, "perfil": "gerente", "pedido_em": em(0, 11, 40), "rodadas": 1})
    t = tela(e, [DIAG_ANTIGO])
    assert t["situacao"] == "Atualizando pedido" and t["situacao_cor"] == "ok"
    assert t["diag"]["selo"] == {"texto": "Na fila · começa depois desta rodada", "cls": "selo-cinza"}
    assert t["diag"]["ultimo"] == "Último concluído: 27/11 06h06 · sem problema" and t["diag"]["botao_ativo"] is False
    assert t["periodo"]["nota"] == visitas.TRAVADO["rodada"] and t["periodo"]["travado"] and t["espera"] is True
    assert t["agora"]["texto"] == "Pedido de 21/11 a 27/11 · dia 26/11 (4º de 5 a baixar) · vendedor 5 de 10"
    assert t["agora"]["inicio"] == "Começou às 11h55 · há 3 min"
    assert t["agora"]["pe"] == "Atualizada às 11h58 · atualiza sozinha a cada 20 s"


def test_RN_VIS_010_na_fila_sem_rodada_comeca_em_ate_10_min():
    t = tela(estado("pendente"), [DIAG_ANTIGO])
    assert t["situacao"] == "Diagnóstico na fila" and t["situacao_cor"] == "ok"
    assert t["diag"]["selo"]["texto"] == "Na fila · começa em até 10 min"
    assert t["agora"]["texto"] == "Nada rodando." and t["periodo"]["nota"] == visitas.TRAVADO["diagnostico"]
    assert t["espera"] is True and t["agora"]["pe"].endswith("atualiza sozinha a cada 20 s")
    assert all(p["estado"] == "espera" for p in t["diag"]["passos"])


def test_RN_VIS_010_rodando_no_passo_4_com_vendedor_e_sem_numeros_do_anterior_como_se_fossem_deste():
    t = tela(estado("pendente", ra=ativa(fase="grade", feitos=1, total=2)), [DIAG_ANTIGO])
    assert t["situacao"] == "Diagnóstico rodando" and t["diag"]["selo"] == {"texto": "Rodando · passo 4 de 6", "cls": "selo-roda"}
    assert t["agora"]["texto"] == "Diagnóstico do robô" and t["agora"]["inicio"] == "Começou às 11h55 · há 3 min"
    p = passos(t)
    assert [p[i]["estado"] for i in range(1, 7)] == ["feito", "feito", "feito", "andando", "espera", "espera"]
    assert p[4]["linhas"][0]["partes"][0]["txt"] == "Vendedor 1 de 2"
    visto = texto_dos_passos(t)
    assert "Levou" not in visto and "Último: 8 s" in visto and "Último: 14 s e 13 s" in visto     # o anterior, rotulado "Último"
    assert t["diag"]["botao_ativo"] is False and t["diag"]["porque"] == ""


def test_RN_VIS_010_concluido_sem_problema_mostra_os_numeros_deste_diagnostico_com_ok_e_limite():
    novo = rodada(quando=em(0, 11, 58), dur=47, pico=912)
    t = tela(estado("ok"), [novo, DIAG_ANTIGO])
    assert t["situacao"] == "Em dia" and t["diag"]["selo"] == {"texto": "Concluído às 11h58 · sem problema", "cls": "selo-ok"}
    antigo = tela(estado("ok", diag_em=em(-3, 6, 6)), [DIAG_ANTIGO])                     # outro dia: o formato único `dia_hora`
    assert antigo["diag"]["selo"]["texto"] == "Concluído 27/11 06h06 · sem problema"
    assert tela(estado("falhou", diag_em=em(-1, 9, 5)), [rodada(codigo="TELA_MUDOU", fase="filtros")])["diag"]["selo"]["texto"] == "Falhou 29/11 09h05"
    assert t["diag"]["ultimo"] == "" and t["espera"] is False and "atualiza sozinha" not in t["agora"]["pe"]
    p = passos(t)
    assert all(p[i]["estado"] == "feito" for i in range(1, 7))
    assert p[1]["linhas"][0]["partes"][0]["txt"] == "Levou 7 s" and p[3]["linhas"][0]["partes"][0]["txt"] == "Levou 10 s"
    assert p[4]["linhas"][0]["partes"][0]["txt"] == "Levou 13 s e 11 s (um por vendedor)"
    assert p[5]["linhas"][0]["partes"] == [{"txt": "Nenhum", "selo": "ok"}]
    assert p[6]["linhas"][0]["partes"] == [{"txt": "Duração 47 s", "selo": "ok", "limite": "limite 15 min"},
                                           {"txt": "Memória 912 MB", "selo": "ok", "limite": "limite 1.600 MB"}]
    assert t["diag"]["botao_ativo"] is True and t["diag"]["porque"] == visitas.DIAG_AVISO       # B7: avisa que trava agenda e pedidos (só com o diagnóstico em dia)


def test_RN_VIS_010_limites_so_onde_ha_fonte_duracao_15_min_memoria_1600_mb_dados_pessoais():
    ok = visitas.numeros_do_passo(rodada(dur=900, pico=1600), 6, True)
    assert [x["selo"] for x in ok] == ["ok", "ok"]
    alto = visitas.numeros_do_passo(rodada(dur=901, pico=1601), 6, True)
    assert [x["selo"] for x in alto] == ["alto", "alto"] and alto[1]["txt"] == "Memória 1.601 MB"
    for n in (1, 2, 3, 4):                                                       # login, maxGestão, filtros e vendedor: só "Levou N s"
        for parte in visitas.numeros_do_passo(rodada(), n, True):
            assert "selo" not in parte and "limite" not in parte
    assert visitas.numeros_do_passo(rodada(dur=180, pico=618), 6, True)[0]["txt"] == "Duração 3 min"     # acima de 2 min: "N min"
    achado = rodada(achados=[{"coluna": "CELULA", "tipo": "cpf", "n": 2}])
    assert visitas.numeros_do_passo(achado, 5, True) == [{"txt": "Levou 2 achados"}]
    assert visitas.numeros_do_passo(None, 1, True) is None and visitas.numeros_do_passo(rodada(medidas=None), 3, False) is None


def test_RN_VIS_010_com_problema_no_passo_3_fica_ate_pedir_de_novo_sem_ultimo_no_passo_que_falhou():
    falha = rodada(codigo="TELA_MUDOU", quando=em(0, 11, 58), fase="filtros", medidas={"tempos_s": {"login": 7.6, "maxgestao": 5.9, "filtros": 6.2, "vendedor": []}})
    e = estado("falhou", diag_codigo="TELA_MUDOU")
    t = tela(e, [falha, DIAG_ANTIGO])
    assert t["situacao"] == "Parado: diagnóstico com problema" and t["situacao_cor"] == "alerta"
    assert t["diag"]["selo"] == {"texto": "Falhou às 11h58", "cls": "selo-erro"} and t["diag"]["ultimo"] == "Último sem problema: 27/11 06h06"
    assert t["agora"]["texto"] == "Nada rodando. Agenda e pedidos parados até um diagnóstico sem problema." and t["espera"] is False
    assert t["periodo"]["nota"] == visitas.TRAVADO["diagnostico_falhou"] and t["diag"]["botao_ativo"] is True
    assert t["diag"]["porque"] == ""                                                   # a trava já vale e o Agora já diz (D3)
    p = passos(t)
    assert [p[i]["estado"] for i in range(1, 7)] == ["feito", "feito", "falhou", "espera", "espera", "espera"]
    assert p[1]["linhas"][0]["partes"][0]["txt"] == "Levou 8 s"
    assert p[3]["erro"] == {"texto": "A tela da Máxima mudou. Use o Atualizar visitas do programa do PC (BAP Tools) por enquanto.",
                            "codigo": "Código para o suporte: TELA_MUDOU · etapa filtros"} and p[3]["linhas"] == []   # sem "Último" no ✗
    assert all(p[i]["linhas"][0]["partes"] == [{"txt": "Não chegou"}] for i in (4, 5, 6))
    # o tempo passa e ninguém pede de novo: continua "com problema" (não volta sozinho para a fila)
    t2 = tela(e, [falha, DIAG_ANTIGO], AGORA + timedelta(hours=5))
    assert t2["situacao"] == "Parado: diagnóstico com problema" and t2["diag"]["modo"] == "falhou"


def test_RN_VIS_010_dado_pessoal_no_passo_5_e_a_pausa_diz_a_frase_uma_vez():
    falha = rodada(codigo="DADO_PESSOAL", fase="filtro", achados=[{"coluna": "CELULA", "tipo": "cpf", "n": 1}])
    e = estado("falhou", pausado={"codigo": "DADO_PESSOAL", "desde": em(0, 11, 58)}, diag_codigo="DADO_PESSOAL")
    t = tela(e, [falha])
    p = passos(t)
    assert [p[i]["estado"] for i in range(1, 7)] == ["feito"] * 4 + ["falhou", "espera"]
    assert p[5]["erro"]["texto"] == "" and p[5]["erro"]["codigo"] == "Código para o suporte: DADO_PESSOAL"      # a caixa da pausa já diz a frase
    assert t["situacao"] == "Pausado" and t["agora"]["texto"] == "Nada rodando." and t["periodo"]["nota"] == "Pausado." == visitas.TRAVADO["pausado"]
    sem_pausa = tela(estado("falhou", diag_codigo="DADO_PESSOAL"), [falha])
    assert "uma célula que parecia CPF" in passos(sem_pausa)[5]["erro"]["texto"]


@pytest.mark.parametrize("nome,e,quando,esperado", [
    ("teto 2/2", estado("pendente", total=3, por_motivo={"diagnostico": {"n": 2}}), AGORA, "Não roda hoje · tenta amanhã às 06h00"),
    ("login barrado", estado("pendente", barrado={"dia": ymd(), "codigo": "MAXIMA_BLOQUEIO"}), AGORA, "Não roda hoje · tenta amanhã às 06h00"),
    ("teto de 8 logins", estado("pendente", total=8), AGORA, "Não roda hoje · tenta amanhã às 06h00"),
    ("fora da janela", estado("pendente"), AGORA.replace(hour=22, minute=0), "Não roda hoje · tenta amanhã às 06h00"),
    ("pausa", estado("pendente", pausado={"codigo": "MAXIMA_CAPTCHA", "desde": em(0, 11, 0)}), AGORA, "Na fila · começa depois do Retomar"),
    ("antes das 06h00", estado("pendente"), AGORA.replace(hour=5, minute=30), "Na fila · começa às 06h00"),
])
def test_RN_VIS_010_na_fila_mas_nao_roda_agora_ou_hoje(nome, e, quando, esperado):
    t = tela(e, [DIAG_ANTIGO], quando)
    assert t["diag"]["selo"]["texto"] == esperado, nome
    if esperado.startswith("Não roda hoje"):
        assert t["diag"]["selo"]["cls"] == "selo-erro" and t["situacao"] == "Parado até amanhã" and t["situacao_cor"] == "alerta"
        assert t["agora"]["texto"].startswith("Nada rodando. Agenda e pedidos parados.")
        assert t["espera"] is False and "atualiza sozinha" not in t["agora"]["pe"]         # D5: o estado só muda amanhã, a tela não pede
        assert ("Use o Atualizar visitas do programa do PC (BAP Tools)." in t["agora"]["texto"]) is (nome in ("login barrado", "teto de 8 logins"))
        assert "amanhã" not in t["agora"]["texto"]                                          # o "amanhã" fica na faixa e no selo
    else:
        assert t["espera"] is True and t["agora"]["pe"].endswith("atualiza sozinha a cada 20 s")        # pausa e na fila: ainda pode mudar hoje
    if nome == "pausa":
        assert t["agora"]["texto"] == "Nada rodando."


def test_RN_VIS_010_teto_de_2_testes_porque_do_botao_e_a_nota_do_periodo():
    falhas = [rodada(codigo="ERRO_INTERNO", quando=em(0, 11, 30), fase="filtros"), rodada(codigo="ERRO_INTERNO", fase="filtros")]
    t = tela(estado("pendente", total=3, por_motivo={"diagnostico": {"n": 2}}), falhas + [DIAG_ANTIGO])
    assert t["diag"]["botao_ativo"] is False and t["diag"]["porque"] == "2 de 2 testes hoje"
    assert t["periodo"]["nota"] == visitas.TRAVADO["diagnostico_teto"] == "Limite de testes de hoje atingido."
    assert t["agora"]["texto"] == "Nada rodando. Agenda e pedidos parados."
    assert passos(t)[3]["estado"] == "falhou" and t["diag"]["ultimo"] == "Último sem problema: 27/11 06h06"
    for post in (False, True):                                                          # o botão e o 409 dizem a mesma frase
        assert visitas.chave_travada(estado("pendente", por_motivo={"diagnostico": {"n": 2}}), AGORA, post=post) == "diagnostico_teto"


# ---------------------------------------------------------------- Agora: pedido, agenda, "dia N (Xº de Y a baixar)"
def test_RN_VIS_010_posicao_do_dia_no_pedido_e_agenda_de_ontem():
    dias = [ymd(-8), ymd(-7), ymd(-5), ymd(-4), ymd(-3)]
    ped = {"id": "P1", "de": ymd(-9), "ate": ymd(-3), "refazer": False, "perfil": "admin", "pedido_em": em(0, 11, 40), "rodadas": 1}
    for dia, ordinal in ((dias[0], "1º"), (dias[3], "4º"), (dias[4], "5º")):
        t = tela(estado("ok", ra=ativa("pedido", dias=dias, dia=dia, feitos=3, total=10), pedido=ped))
        assert f"dia {dia[6:]}/{dia[4:6]} ({ordinal} de 5 a baixar) · vendedor 3 de 10" in t["agora"]["texto"]
    um = tela(estado("ok", ra=ativa("pedido", dias=[ymd(-3)], dia=ymd(-3), feitos=0, total=10), pedido=ped))
    assert "a baixar" not in um["agora"]["texto"] and "vendedor" not in um["agora"]["texto"]                 # 1 dia só e nenhum vendedor pronto
    ag = tela(estado("ok", ra=ativa("agenda", dias=[ymd(-1)], dia=ymd(-1), feitos=5, total=10)))
    assert ag["situacao"] == "Atualizando agenda" and ag["agora"]["texto"] == "Agenda de ontem (29/11) · vendedor 5 de 10"
    cedo = tela(estado("ok", ra=ativa("agenda", fase="login", feitos=None, total=None)))
    assert cedo["agora"]["texto"] == "Agenda de ontem (29/11) · entrando na Máxima"


def test_RN_VIS_010_nada_rodando_em_dia_diz_a_proxima_rodada_e_nao_se_atualiza_sozinha():
    t = tela(estado("ok", por_motivo={"agenda": {"n": 1, "codigo": "OK"}}), [rodada(quando=em(0, 11, 58))])
    assert t["agora"]["texto"] == "Nada rodando. Próxima rodada: agenda de amanhã, a partir das 06h00."
    assert t["agora"]["pe"] == "Atualizada às 11h58" and t["espera"] is False and t["periodo"] == {"nota": "", "chave": "", "travado": False}
    limite = tela(estado("ok", total=8), [rodada()])
    assert limite["agora"]["texto"] == f"Nada rodando. {visitas.LOGIN_BARRADO_TEXTO}" and limite["periodo"]["nota"] == visitas.TRAVADO["teto"]


# ---------------------------------------------------------------- botões do Período: motivos, ordem e a mesma frase no 409
@pytest.mark.parametrize("e,chave", [
    (estado("ok"), ""),
    (estado("ok", pedido={"id": "P1", "de": ymd(-1), "ate": ymd(0)}), "pedido"),
    (estado("ok", pausado={"codigo": "MAXIMA_SENHA", "desde": em(0, 11, 0)}), "pausado"),
    (estado("ok", barrado={"dia": ymd(), "codigo": "MAXIMA_BLOQUEIO"}), "login"),
    (estado("ok", ra=ativa("agenda")), "rodada"),
    (estado("ok", ra=ativa("pedido"), pedido={"id": "P1", "de": ymd(-1), "ate": ymd(0)}), "rodada"),    # a rodada do próprio pedido não é "pedido na fila"
    (estado("pendente"), "diagnostico"),
    (estado("pendente", total=3, por_motivo={"diagnostico": {"n": 2}}), "diagnostico_teto"),
    (estado("pendente", ra=ativa("diagnostico")), "rodada"),
    (estado("falhou"), "diagnostico_falhou"),
    (estado("ok", total=8), "teto"),
])
def test_RN_VIS_010_motivo_do_botao_apagado_por_ordem(e, chave):
    assert visitas.chave_travada(e, AGORA) == chave
    assert tela(e)["periodo"]["travado"] is bool(chave)


def test_RN_VIS_010_o_teto_de_8_so_apaga_o_botao_o_post_segue_aceito():
    assert visitas.chave_travada(estado("ok", total=8), AGORA, post=True) == ""


@pytest.fixture
def v(amb, monkeypatch):
    monkeypatch.setenv("BAP_VISITAS_TOKEN", VTOKEN)
    monkeypatch.setattr(visitas, "agora", lambda: AGORA)
    with TestClient(criar_app(), base_url="https://testserver") as c:
        c.app_dados = amb
        yield c


def gravar(v, e, rodadas=()):
    pasta = v.app_dados / "visitas"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "estado.json").write_text(json.dumps(e), encoding="utf-8")
    (pasta / "rodadas.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rodadas), encoding="utf-8")


def pedido_do_cron(v):
    return v.get("/api/visitas/trabalho", headers=H).json()["pedido"]


@pytest.mark.parametrize("e,chave", [
    (estado("pendente"), "diagnostico"), (estado("falhou"), "diagnostico_falhou"), (estado("ok", ra=ativa("agenda")), "rodada"),
    (estado("pendente", total=3, por_motivo={"diagnostico": {"n": 2}}), "diagnostico_teto"),
    (estado("ok", pausado={"codigo": "MAXIMA_SENHA", "desde": em(0, 11, 0)}), "pausado"),
    (estado("ok", barrado={"dia": ymd(), "codigo": "MAXIMA_BLOQUEIO"}), "login"),
    (estado("ok", pedido={"id": "P1", "de": ymd(-2), "ate": ymd(-1), "refazer": False, "perfil": "admin", "pedido_em": em(0, 11, 0), "rodadas": 0}), "pedido"),
])
def test_RN_VIS_010_o_servidor_recusa_com_a_mesma_frase_do_botao_apagado(v, admin, e, chave):
    gravar(v, e)
    pag = admin.get("/visitas/atualizar").text
    barra = pag.split('data-vz="periodo-barra"')[1].split("</div>")[0]
    assert "disabled" in barra and visitas.TRAVADO[chave] in barra                       # a frase, à vista no botão apagado
    antes = pedido_do_cron(v)
    csrf = token_form(admin, "/visitas/atualizar")
    for rota in ("/visitas/atualizar", "/visitas/refazer"):
        r = admin.post(rota, data={"csrf": csrf, "de": ymd(-2)[:4] + "-" + ymd(-2)[4:6] + "-" + ymd(-2)[6:],
                                   "ate": "2026-11-29"}, follow_redirects=True)
        assert visitas.TRAVADO[chave] in r.text.split('data-vz="agora"')[0]               # o erro 409 do servidor, na tela
    assert pedido_do_cron(v) == antes                                                    # e nada entrou na fila


def test_RN_VIS_010_a_ordem_dos_motivos_no_post_e_o_do_contrato():
    ped = {"id": "P1", "de": ymd(-2), "ate": ymd(-1)}
    e = estado("pendente", ra=ativa("agenda"), pedido=ped, pausado={"codigo": "MAXIMA_SENHA", "desde": em(0, 11, 0)},
               barrado={"dia": ymd(), "codigo": "MAXIMA_SENHA"})
    for tirar, esperado in ((None, "pedido"), ("pedido", "pausado"), ("pausado", "login"), ("login_barrado", "rodada"),
                            ("rodada_ativa", "diagnostico")):
        if tirar:
            e[tirar] = None
        assert visitas.chave_travada(e, AGORA, post=True) == esperado
    e["diagnostico"]["estado"] = "falhou"
    assert visitas.chave_travada(e, AGORA, post=True) == "diagnostico_falhou"


def test_RN_VIS_010_codigo_para_suporte_e_proxima_retentativa_sao_funcoes_puras():
    assert visitas.codigo_para_suporte("TELA_MUDOU", "filtros") == "Código para o suporte: TELA_MUDOU · etapa filtros"
    assert visitas.codigo_para_suporte("MAXIMA_FORA", "login") == "Código para o suporte: MAXIMA_FORA"      # só PEDE_FASE leva a etapa
    assert visitas.codigo_para_suporte("ERRO_INTERNO", None) == "Código para o suporte: ERRO_INTERNO"
    assert [visitas.proxima_retentativa(n, "MAXIMA_FORA") for n in (0, 1, 2, 3, 4)] == ["", "06h30", "07h00", "07h30", ""]
    assert visitas.proxima_retentativa(1, "OK") == "" and visitas.proxima_retentativa(1, None) == ""


def test_RN_VIS_010_diagnostico_livre_aceita_o_pedido_e_o_post_do_diagnostico_nao_mostra_flash(v, admin):
    gravar(v, estado("ok"))
    csrf = token_form(admin, "/visitas/atualizar")
    r = admin.post("/visitas/atualizar", data={"csrf": csrf, "de": "2026-11-27", "ate": "2026-11-29"}, follow_redirects=True)
    assert "Pedido enviado." in r.text and pedido_do_cron(v)["de"] == "20261127"
    gravar(v, estado("falhou"))
    d = admin.post("/visitas/diagnostico", data={"csrf": csrf}, follow_redirects=True).text
    assert "Diagnóstico pedido." not in d and "Na fila · começa em até 10 min" in d              # o bloco já diz "Na fila"


# ---------------------------------------------------------------- a tela: sem nome de coluna, sem linha duplicada
def test_RN_VIS_010_a_tela_nao_traz_nome_de_coluna_nem_valor_de_celula(v, admin):
    medidas = {"tempos_s": {"login": 7.4, "maxgestao": 6.1, "filtros": 10.3, "vendedor": [12.9, 10.8]}, "fonte_pico": "cgroup", "chromium": "x",
               "espelho": {"colunas_fora": ["KM DIST", "BONIF", "OBSERVACAO"], "limpos": {"CLIENTE": 3, "JUSTIFICATIVA": 1}}}
    gravar(v, estado("ok"), [rodada(quando=em(0, 11, 58), medidas=medidas)])
    t = admin.get("/visitas/atualizar").text
    for proibido in ("KM DIST", "BONIF", "OBSERVACAO", "CLIENTE", "JUSTIFICATIVA", "Colunas retiradas", "Células limpas", "Achados"):
        assert proibido not in t, proibido
    assert "Levou 7 s" in t and "Memória 912 MB" in t and "limite 1.600 MB" in t


def test_RN_VIS_010_o_historico_nao_repete_o_diagnostico_que_o_bloco_ja_mostra(v, admin):
    f1 = rodada(codigo="ERRO_INTERNO", quando=em(0, 11, 30), fase="filtros")
    f2 = rodada(codigo="ERRO_INTERNO", quando=em(0, 11, 58), fase="filtros")
    ag = rodada("agenda", "OK", quando=em(0, 6, 1))
    gravar(v, estado("falhou", diag_codigo="ERRO_INTERNO"), [DIAG_ANTIGO, ag, f1, f2])
    pag = admin.get("/visitas/atualizar").text
    hist = pag.split('data-vz="historico"')[1]
    assert "30/11 11h30" in hist and "Falhou no passo 3" in hist       # o de 11h30 fica
    assert "30/11 11h58" not in hist and "27/11 06h06" not in hist                     # o 11h58 está no bloco e o antigo no cabeçalho
    assert hist.count('class="selo selo-cinza">Diagnóstico<') == 1 and "ERRO_INTERNO" not in hist     # sem código no histórico
    assert pag.count("Código para o suporte: ERRO_INTERNO") == 1                        # o código fica só no passo
    assert "Atualizado às 06h01." in hist
    linhas = visitas.Visitas(v.app_dados).tela(AGORA)["rodadas"]
    assert [(r["diag"], r["cod"], r["selo_cls"]) for r in linhas[:2]] == [(True, "", "selo-erro"), (False, "", "selo-ok")]
    gravar(v, estado("ok"), [DIAG_ANTIGO, rodada(quando=em(0, 11, 58))])
    ok = admin.get("/visitas/atualizar").text.split('data-vz="historico"')[1]
    assert "Sem problema" in ok and "30/11 11h58" not in ok and "27/11 06h06" in ok     # o antigo não está no bloco: continua na lista


# ---------------------------------------------------------------- atualização automática
def blocos(html):
    return re.findall(r'data-vz="([a-z-]+)"', html)


def test_RN_VIS_010_html_da_atualizacao_traz_os_blocos_e_liga_so_quando_ha_o_que_esperar(v, admin):
    gravar(v, estado("pendente"))
    pag = admin.get("/visitas/atualizar", headers={"X-Requested-With": "fetch"}).text
    assert set(blocos(pag)) >= {"aviso", "agora", "periodo-campos", "periodo-barra", "diag-cab", "diag-passos", "diag-recado",
                                "diag-barra", "importar", "historico"}
    assert 'data-atualiza="20"' in pag and "/static/visitas.js" in pag and "Situação" in pag
    for e in (estado("ok"), estado("falhou")):                                          # nada a esperar: o atributo some (a tela para)
        gravar(v, e)
        pag = admin.get("/visitas/atualizar").text
        assert "data-atualiza" not in pag and "/static/visitas.js" not in pag and "atualiza sozinha" not in pag
    gravar(v, estado("ok", ra=ativa("agenda")))
    assert 'data-atualiza="20"' in admin.get("/visitas/atualizar").text


def test_RN_VIS_010_a_atualizacao_nao_consome_a_mensagem_da_acao_e_nao_traz_dado_novo(v, admin):
    gravar(v, estado("ok"))
    csrf = token_form(admin, "/visitas/atualizar")
    r = admin.post("/visitas/atualizar", data={"csrf": csrf, "de": "2026-11-27", "ate": "2026-11-29"}, follow_redirects=False)
    assert r.status_code == 303
    sozinha = admin.get("/visitas/atualizar", headers={"X-Requested-With": "fetch"}).text
    assert "Pedido enviado." not in sozinha                                              # a página sozinha não pega a mensagem
    assert "Pedido enviado." in admin.get("/visitas/atualizar").text                     # quem pede a página, pega


def test_RN_VIS_010_gerente_nao_ve_o_diagnostico_e_o_diretor_nao_ve_os_botoes(v, admin):
    from test_T0045_visitas import logar
    gravar(v, estado("pendente"))
    ger = logar(v, admin, "ger.dez", "gerente").get("/visitas/atualizar").text
    assert 'data-vz="periodo-barra"' in ger and "Rodar diagnóstico" not in ger and "diag-passos" not in ger and "Levou" not in ger
    dire = logar(v, admin, "dir.dez", "diretor").get("/visitas/atualizar").text
    assert "periodo-barra" not in dire and 'data-vz="agora"' in dire and "Atualizar visitas</button>" not in dire


def test_RN_VIS_010_o_script_pede_so_a_propria_tela_e_respeita_aba_e_digitacao():
    js = (Path(visitas.__file__).parent / "static" / "visitas.js").read_text(encoding="utf-8")
    assert "fetch('/visitas/atualizar'" in js and js.count("fetch(") == 1 and "/api/" not in js        # sem rota nova nem JSON de estado
    assert "visibilitychange" in js and "document.hidden" in js and "data-vz-digitavel" in js and "data-atualiza" in js
    assert "alert(" not in js and "innerHTML" not in js and "console." not in js                      # sem mensagem de erro, sem HTML cru
    assert visitas.ATUALIZA_S == 20


def test_RN_VIS_010_acessibilidade_icone_com_nome_e_botao_apagado_so_na_tela(v, admin):
    gravar(v, estado("falhou"), [rodada(codigo="TELA_MUDOU", fase="filtros")])
    pag = admin.get("/visitas/atualizar").text
    for nome in ("feito", "falhou", "ainda não"):
        assert f'role="img" aria-label="{nome}"' in pag
    css = (Path(visitas.__file__).parent / "static" / "estilo.css").read_text(encoding="utf-8")
    assert re.search(r"(^|\n)\.vz button:disabled\{", css) and not re.search(r"(^|\n)button:disabled\{[^}]*background", css)      # escopo .vz
    assert ".vz .selo-roda" in css
