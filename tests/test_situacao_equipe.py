"""Integração com o Pegasus: folga, falta e a equipe dos próximos dias, sem motivo de ausência nem chapa."""

import json
from datetime import date, timedelta

import app as modulo_app
from integracoes import integracao_ponto as ip
from integracoes import situacao_equipe as se

H = lambda h, m=0: h * 60 + m  # noqa: E731
QUA = date(2026, 12, 23)
UM = timedelta(days=1)
CHAVE = "chave-do-pegasus-123"


def pessoa(chapa, nome="ANA SILVA"):
    return {"chapa": chapa, "nome": nome, "funcao": "ELETRICISTA", "base": "", "setor": "", "coordenador": "", "supervisor": "", "equipe": "EQ"}


def linha(chapa, dia, batidas, previsto=(H(7), H(12), H(14), H(17, 30)), hbase=510):
    return {"chapa": chapa, "data": dia, "batidas": batidas, "previsto": list(previsto), "hbase": hbase, "htrab": None}


def previsto(dia, cod="T", s=(H(7), H(12), H(14), H(17, 30)), hb=510):
    trabalha = cod in ("T", "AR", "TF")
    return {"data": dia, "cod": cod, "trabalha": trabalha, "turno": None, "s": list(s) if trabalha else [0, 0, 0, 0], "hb": hb if trabalha else 0}


def escala(*dias):
    return {d["data"]: d for d in dias}


# ------------------------------------------------------------ a situação de um dia

def test_o_codigo_da_escala_vira_uma_situacao_sem_o_motivo():
    casos = {"T": "trabalha", "AR": "trabalha", "TF": "trabalha", "F": "folga", "FO": "folga", "FC": "folga", "FB": "folga", "FE": "feriado",
             "SA": "sobreaviso", "FI": "falta", "SB": "falta", "FER": "ausente", "AF": "ausente", "FJ": "ausente", "DES": "ausente", "?": None, "BR": None, "NOVO": None}
    for cod, esperado in casos.items():
        assert se.situacao(previsto(QUA, cod)) == esperado, cod
    assert se.situacao(None) is None


# ------------------------------------------------------------ dias sem batida

def sem_ponto(linhas=(), previstos=None, ausencias=None, faixa=(QUA - 30 * UM, QUA + UM), fim=QUA + 2 * UM, de=QUA, ate=QUA, com_ponto=()):
    return se.sem_ponto({r["data"]: r for r in linhas}, previstos or {}, ausencias or [], faixa, fim, set(com_ponto), de, ate)


def test_quem_nao_bateu_estava_de_folga_ausente_ou_faltou():
    assert sem_ponto(previstos=escala(previsto(QUA, "F"))) == [{"data": "2026-12-23", "motivo": "folga"}]
    assert sem_ponto(previstos=escala(previsto(QUA))) == [{"data": "2026-12-23", "motivo": "falta"}]
    assert sem_ponto(previstos=escala(previsto(QUA)), ausencias=[(QUA - UM, QUA)]) == [{"data": "2026-12-23", "motivo": "ausente"}]
    assert sem_ponto(ausencias=[(QUA - 3 * UM, QUA - UM)]) == []
    assert sem_ponto(previstos=escala(previsto(QUA)), com_ponto=[QUA]) == []


def test_so_e_falta_em_dia_encerrado_e_perto_dos_registros_da_pessoa():
    """A mesma regra do Ponto Diário (ponto_diario.sem_registro)."""
    na_escala = escala(previsto(QUA))
    assert sem_ponto(previstos=na_escala, fim=QUA) == []                                   # o dia ainda corre
    assert sem_ponto(previstos=na_escala, faixa=None) == []                                # nunca teve registro
    assert sem_ponto(previstos=na_escala, faixa=(QUA + UM, QUA + 5 * UM)) == []            # antes do primeiro
    assert sem_ponto(previstos=na_escala, faixa=(QUA - 60 * UM, QUA - 16 * UM)) == []      # mais de 15 dias depois do último
    assert sem_ponto(previstos=escala(previsto(QUA, "F")), fim=QUA) == [{"data": "2026-12-23", "motivo": "folga"}]


def test_antes_da_escala_vale_a_planilha_de_batidas():
    dia = date(2026, 12, 10)
    aberto = {"fim": QUA, "de": dia, "ate": dia, "faixa": (dia - UM, QUA)}
    assert sem_ponto([linha("1", dia, [], (0, 0, 0, 0), 0)], **aberto) == [{"data": "2026-12-10", "motivo": "folga"}]
    assert sem_ponto([linha("1", dia, [])], **aberto) == [{"data": "2026-12-10", "motivo": "falta"}]
    assert sem_ponto(**aberto) == []
    # a escala que ainda não valia não decide nada
    assert sem_ponto(previstos=escala(previsto(dia, "F")), **aberto) == []


# ------------------------------------------------------------ hoje e amanhã

def equipe(linhas, previstos, ausencias=None, de=QUA, ate=QUA + UM, pessoas=None):
    return se.proximos_dias(pessoas or [pessoa("1")], linhas, previstos, ausencias or {}, de, ate)


def test_cada_pessoa_com_a_situacao_e_a_entrada_de_cada_dia():
    [ana] = equipe([], {"1": escala(previsto(QUA), previsto(QUA + UM, "F"))})
    assert ana == {"nome": "ANA SILVA", "funcao": "ELETRICISTA", "dias": [
        {"data": "2026-12-23", "situacao": "trabalha", "entrada": "07:00", "saida": "17:30", "avisos": []},
        {"data": "2026-12-24", "situacao": "folga", "entrada": None, "saida": None, "avisos": []}]}
    [sem_escala] = equipe([], {})
    assert [d["situacao"] for d in sem_escala["dias"]] == [None, None]
    [ferias] = equipe([], {"1": escala(previsto(QUA))}, {"1": [(QUA, QUA)]})
    assert ferias["dias"][0] == {"data": "2026-12-23", "situacao": "ausente", "entrada": None, "saida": None, "avisos": []}


def test_descanso_de_onze_horas_diz_a_partir_de_que_horas():
    """Josenilton em 27/12: saiu às 21:16, só pode entrar às 08:16."""
    ontem = linha("1", QUA - UM, [H(12), H(21, 16)])
    [ana] = equipe([ontem], {"1": escala(previsto(QUA - UM), previsto(QUA), previsto(QUA + UM))})
    assert ana["dias"][0]["avisos"] == [{"tipo": "entrada", "a_partir": "08:16", "motivo": "Art. 66: a jornada terminou às 21:16; são 11h de descanso até a próxima."}]
    assert ana["dias"][1]["avisos"] == []
    # de folga no dia, não há o que adiar
    [folga] = equipe([ontem], {"1": escala(previsto(QUA), previsto(QUA, "F"))})
    assert folga["dias"][0]["avisos"] == []


def test_jornada_ainda_aberta_nao_gera_aviso():
    """Só a entrada batida: a última batida não é o fim da jornada."""
    [ana] = equipe([linha("1", QUA - UM, [H(20)])], {"1": escala(previsto(QUA))})
    assert ana["dias"][0]["avisos"] == []


def test_seis_dias_seguidos_pedem_folga_e_dias_longos_pedem_reducao():
    seis = [linha("1", QUA - n * UM, [H(7), H(12), H(13), H(19)]) for n in range(6, 0, -1)]
    [ana] = equipe(seis, {"1": escala(*[previsto(QUA - n * UM) for n in range(-1, 7)])})
    avisos = ana["dias"][0]["avisos"]
    assert [a["tipo"] for a in avisos] == ["folga", "jornada"] and all(a["a_partir"] is None for a in avisos)
    assert "6 dias seguidos" in avisos[0]["motivo"]


# ------------------------------------------------------------ alertas do dia trabalhado e rotas

def test_so_os_alertas_que_nao_dependem_do_almoco_saem():
    """Intervalo e excesso de horas quem decide é o Pegasus, que conhece a SI."""
    linhas = [linha("1", QUA - UM, [H(14, 57), H(28, 3)]), linha("1", QUA, [H(14), H(23)])]
    [ana] = ip.por_pessoa([pessoa("1")], linhas, {}, {}, QUA, QUA)
    assert ana["dias"][0]["alertas"] == [{"codigo": "interjornada", "detalhe": "9h57 entre as jornadas (mínimo 11h00)."}]


def chamar(monkeypatch, rota, enviada=CHAVE, query="?prefixo=EQ&de=2026-12-23&ate=2026-12-24"):
    monkeypatch.setenv("INTEGRACAO_TOKEN_PEGASUS", CHAVE)
    return modulo_app.app.test_client().get(f"/api/integracao/{rota}{query}", headers={"Authorization": f"Bearer {enviada}"})


def test_as_rotas_trazem_a_situacao_sem_chapa_nem_motivo(monkeypatch):
    material = ([pessoa("0123456")], [], {"123456": escala(previsto(QUA, "AF"), previsto(QUA + UM))}, {}, QUA, None)
    monkeypatch.setattr(ip, "_material", lambda session, prefixo, de, ate: material)
    monkeypatch.setattr(ip, "_registros", lambda session, pessoas: ({}, {}, QUA + 2 * UM))
    assert chamar(monkeypatch, "equipe-dias", enviada="outra").status_code == 401
    r = chamar(monkeypatch, "equipe-dias")
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    assert [d["situacao"] for d in r.get_json()["pessoas"][0]["dias"]] == ["ausente", "trabalha"]
    ponto = chamar(monkeypatch, "ponto-pessoas").get_json()
    assert ponto["pessoas"][0]["sem_ponto"] == [{"data": "2026-12-23", "motivo": "ausente"}]
    for corpo in (r.get_data(as_text=True), json.dumps(ponto)):
        assert "123456" not in corpo and "chapa" not in corpo and '"AF"' not in corpo


def test_equipe_dias_so_olha_poucos_dias(monkeypatch):
    assert chamar(monkeypatch, "equipe-dias", query="?prefixo=EQ&de=2026-12-01&ate=2026-12-31").status_code == 400
