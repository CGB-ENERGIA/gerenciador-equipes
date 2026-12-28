"""Integração com o Pegasus: totais do ponto por equipe e dia, só leitura e com chave própria."""

import json
from datetime import date, timedelta

import pytest

import app as modulo_app
from integracoes import integracao_ponto as ip

H = lambda h, m=0: h * 60 + m  # noqa: E731
SEG = date(2026, 12, 14)
PREFIXO = "MA-BCB-O006M"
CHAVE = "chave-do-pegasus-123"


def pessoa(chapa, nome="ANA SILVA", equipe=PREFIXO):
    return {"chapa": chapa, "nome": nome, "funcao": "ELETRICISTA", "base": "BACABAL", "setor": "",
            "coordenador": "", "supervisor": "SUP", "equipe": equipe}


def linha(chapa, dia, batidas, hbase=510, htrab=None):
    return {"chapa": chapa, "data": dia, "batidas": batidas, "previsto": [H(7), H(12), H(14), H(17, 30)],
            "hbase": hbase, "htrab": htrab}


# ------------------------------------------------------------ equipe

def test_so_as_pessoas_da_equipe_pedida_entram():
    todas = [pessoa("1"), pessoa("2", equipe="MA-BCB-G202M"), pessoa("3", equipe=" ma-bcb-o006m ")]
    assert [p["chapa"] for p in ip.da_equipe(todas, PREFIXO)] == ["1", "3"]
    assert ip.da_equipe(todas, "") == []


def test_equipe_cadastrada_com_sufixo_e_achada_pelo_prefixo():
    """Na Escala há "MA-BCB-O007M - PLA"; o Pegasus e o SGPO chamam a mesma equipe de MA-BCB-O007M."""
    com_sufixo = [pessoa("1", equipe="MA-BCB-O007M - PLA"), pessoa("2", equipe="MA-BCB-O007"), pessoa("3", equipe="MA-BCB-O0071 - PLA")]
    assert [p["chapa"] for p in ip.da_equipe(com_sufixo, "MA-BCB-O007M")] == ["1"]
    assert [p["chapa"] for p in ip.da_equipe(com_sufixo, "ma-bcb-o007m - pla")] == ["1"]
    # existindo as duas, o nome exato é a equipe pedida
    assert [p["chapa"] for p in ip.da_equipe([*com_sufixo, pessoa("4", equipe="MA-BCB-O007M")], "MA-BCB-O007M")] == ["4"]


# ------------------------------------------------------------ conta do dia

def test_extra_e_o_saldo_acima_da_tolerancia_por_pessoa():
    pessoas = [pessoa("1"), pessoa("2", nome="BIA SOUZA")]
    linhas = [
        linha("1", SEG, [H(7), H(12), H(14), H(19)]),            # 5h + 5h = 10h, base 8h30: +1h30
        linha("2", SEG, [H(7), H(12), H(14), H(17, 30)]),        # 8h30: sem extra
    ]
    dias = ip.calcular(pessoas, linhas, {}, {}, SEG, SEG)
    assert dias == [{"data": "2026-12-14", "pessoas_com_ponto": 2, "trabalhado_medio_min": 555,
                     "extras_total_min": 90, "extras_medio_min": 45}]


def test_dez_minutos_nao_contam_e_onze_contam_tudo():
    for saida, esperado in ((H(17, 40), 0), (H(17, 41), 11)):
        linhas = [linha("1", SEG, [H(7), H(12), H(14), saida])]
        [dia] = ip.calcular([pessoa("1")], linhas, {}, {}, SEG, SEG)
        assert dia["extras_total_min"] == esperado


def test_dia_sem_nenhuma_batida_nao_aparece():
    linhas = [linha("1", SEG, [])]
    assert ip.calcular([pessoa("1")], linhas, {}, {}, SEG, SEG) == []
    assert ip.calcular([], [], {}, {}, SEG, SEG) == []


def test_domingo_sem_carga_todo_o_trabalhado_e_extra():
    domingo = SEG + timedelta(days=6)
    linhas = [linha("1", domingo, [H(8), H(13)], hbase=0)]
    [dia] = ip.calcular([pessoa("1")], linhas, {}, {}, domingo, domingo)
    assert dia["trabalhado_medio_min"] == H(5) and dia["extras_total_min"] == H(5) and dia["extras_medio_min"] == H(5)


def test_varios_dias_saem_em_ordem_e_so_os_que_tem_ponto():
    terca = SEG + timedelta(days=1)
    quarta = SEG + timedelta(days=2)
    linhas = [linha("1", terca, [H(7), H(12), H(14), H(18)]), linha("1", SEG, [H(7), H(12), H(14), H(17, 30)])]
    dias = ip.calcular([pessoa("1")], linhas, {}, {}, SEG, quarta)
    assert [d["data"] for d in dias] == ["2026-12-14", "2026-12-15"]


# ------------------------------------------------------------ pedido e resposta

def test_pedido_valido_e_invalido():
    assert ip.validar_pedido(PREFIXO, "2026-12-14", "2026-12-18") == (PREFIXO, date(2026, 12, 14), date(2026, 12, 18))
    for prefixo, de, ate in [("", "2026-12-14", "2026-12-18"), (PREFIXO, "14/12", "2026-12-18"), (PREFIXO, "2026-12-14", None),
                             (PREFIXO, "2026-12-18", "2026-12-14"), (PREFIXO, "2026-01-01", "2026-12-31")]:
        with pytest.raises(ValueError):
            ip.validar_pedido(prefixo, de, ate)


def test_a_resposta_nao_leva_nome_nem_chapa():
    pessoas = [pessoa("0123", nome="MARIA APARECIDA DOS SANTOS")]
    dias = ip.calcular(pessoas, [linha("123", SEG, [H(7), H(12), H(14), H(19)])], {}, {}, SEG, SEG)
    corpo = ip.montar_resposta(PREFIXO, pessoas, dias, date(2026, 12, 12), "2026-12-12T20:00:00Z")
    texto = json.dumps(corpo)
    assert "MARIA" not in texto and "0123" not in texto and "chapa" not in texto and "nome" not in texto
    assert corpo["equipe"] == {"prefixo": PREFIXO, "pessoas": 1}
    assert corpo["ponto_ate"] == "2026-12-12" and corpo["ultima_carga"] == "2026-12-12T20:00:00Z" and corpo["dias"] == dias


def test_equipe_sem_pessoas_e_banco_sem_ponto():
    corpo = ip.montar_resposta(PREFIXO, [], [], None, None)
    assert corpo["equipe"]["pessoas"] == 0 and corpo["ponto_ate"] is None and corpo["ultima_carga"] is None and corpo["dias"] == []


# ------------------------------------------------------------ chave da rota

def chamar(monkeypatch, enviada=CHAVE, configurada=CHAVE, outra=None, query="?prefixo=MA-BCB-O006M&de=2026-12-14&ate=2026-12-18"):
    for nome, valor in (("INTEGRACAO_TOKEN_PEGASUS", configurada), ("INTEGRACAO_TOKEN", outra)):
        if valor is None:
            monkeypatch.delenv(nome, raising=False)
        else:
            monkeypatch.setenv(nome, valor)
    cabecalhos = {"Authorization": f"Bearer {enviada}"} if enviada else {}
    return modulo_app.app.test_client().get("/api/integracao/ponto-equipe" + query, headers=cabecalhos)


def test_sem_a_chave_do_pegasus_a_rota_fica_desligada(monkeypatch):
    assert chamar(monkeypatch, configurada=None).status_code == 503


def test_chave_errada_ou_ausente_e_recusada(monkeypatch):
    assert chamar(monkeypatch, enviada="outra").status_code == 401
    assert chamar(monkeypatch, enviada="").status_code == 401


def test_a_chave_da_outra_integracao_nao_serve(monkeypatch):
    r = chamar(monkeypatch, enviada="chave-da-gestao", configurada=CHAVE, outra="chave-da-gestao")
    assert r.status_code == 401


def test_pedido_invalido_da_400_antes_de_tocar_no_banco(monkeypatch):
    assert chamar(monkeypatch, query="?prefixo=&de=2026-12-14&ate=2026-12-18").status_code == 400
    assert chamar(monkeypatch, query="?prefixo=X&de=ontem&ate=hoje").status_code == 400


# ------------------------------------------------------------ ligação com o banco e resposta da rota

def test_a_leitura_do_banco_liga_as_pecas_com_a_janela_e_as_chapas_certas(monkeypatch):
    from datetime import datetime, timezone

    chamadas = {}
    monkeypatch.setattr(ip, "roster", lambda session: [pessoa("0123"), pessoa("9", equipe="OUTRA")])

    def consulta(session, sql, parametros=()):
        if "max(data)" in sql:
            return [{"ate": date(2026, 12, 12)}]
        return [{"quando": datetime(2026, 12, 12, 20, 0, tzinfo=timezone.utc)}]

    def ler(session, de, ate, chapas):
        chamadas["ler"] = (de, ate, chapas)
        return [linha("123", SEG, [H(7), H(12), H(14), H(19)])]

    def escala(session, pessoas, de, ate):
        chamadas["escala"] = (de, ate, [p["chapa"] for p in pessoas])
        return {}

    monkeypatch.setattr(ip.nucleo, "consulta_posicional", consulta)
    monkeypatch.setattr(ip.ponto_diario, "_ler", ler)
    monkeypatch.setattr(ip.ponto_diario, "carregar_escala", escala)
    monkeypatch.setattr(ip, "ler_colecao", lambda session, nome: {"a": {"chapa": "0123", "tipo": "FER", "inicio": "2026-12-01", "fim": "2026-12-05"}})

    pessoas, dias, ponto_ate, ultima_carga = ip._ler_do_banco(None, PREFIXO, SEG, SEG)
    assert [p["chapa"] for p in pessoas] == ["0123"]                      # só a equipe pedida
    assert chamadas["ler"] == (SEG - timedelta(days=8), SEG + timedelta(days=2), ["0123", "123"])
    assert chamadas["escala"][2] == ["0123"]
    assert dias[0]["extras_total_min"] == 90                              # a férias de dezembro 1-5 não anula o dia 14
    assert ponto_ate == date(2026, 12, 12) and ultima_carga == "2026-12-12T20:00:00+00:00"


def test_equipe_sem_pessoas_nao_consulta_batidas(monkeypatch):
    monkeypatch.setattr(ip, "roster", lambda session: [pessoa("1", equipe="OUTRA")])
    monkeypatch.setattr(ip.nucleo, "consulta_posicional", lambda *a, **k: [{"ate": date(2026, 12, 12), "quando": None}])
    monkeypatch.setattr(ip.ponto_diario, "_ler", lambda *a: pytest.fail("não devia ler batidas"))
    pessoas, dias, _, ultima = ip._ler_do_banco(None, PREFIXO, SEG, SEG)
    assert pessoas == [] and dias == [] and ultima is None


def test_a_rota_devolve_so_os_totais_e_nao_guarda_cache(monkeypatch):
    dias = [{"data": "2026-12-14", "pessoas_com_ponto": 2, "trabalhado_medio_min": 555, "extras_total_min": 90, "extras_medio_min": 45}]
    monkeypatch.setattr(ip, "_ler_do_banco", lambda session, prefixo, de, ate: ([pessoa("1"), pessoa("2")], dias, date(2026, 12, 12), "2026-12-12T20:00:00+00:00"))
    r = chamar(monkeypatch)
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    assert r.get_json() == {"equipe": {"prefixo": PREFIXO, "pessoas": 2}, "ponto_ate": "2026-12-12",
                            "ultima_carga": "2026-12-12T20:00:00+00:00", "dias": dias}


def test_falha_no_banco_da_500_sem_detalhes(monkeypatch):
    def quebra(*a):
        raise RuntimeError("senha do banco: segredo")

    monkeypatch.setattr(ip, "_ler_do_banco", quebra)
    r = chamar(monkeypatch)
    assert r.status_code == 500 and "segredo" not in r.get_data(as_text=True)


# ------------------------------------------------------------ hora extra de cada pessoa

def test_por_pessoa_diz_quanto_cada_um_gerou_em_cada_dia():
    pessoas = [pessoa("2", nome="BIA SOUZA"), pessoa("1")]
    linhas = [
        linha("1", SEG, [H(7), H(12), H(14), H(19)]),
        linha("2", SEG, [H(7), H(12), H(14), H(17, 40)]),
    ]
    saida = ip.por_pessoa(pessoas, linhas, {}, {}, SEG, SEG)
    assert saida == [
        {"nome": "ANA SILVA", "funcao": "ELETRICISTA", "dias": [
            {"data": "2026-12-14", "entrada": "07:00", "saida": "19:00", "vira_a_noite": False, "completo": True,
             "trabalhado_min": 600, "extra_min": 90, "intervalo_min": 120, "almoco_batido": True, "base_min": 510, "alertas": []}]},
        {"nome": "BIA SOUZA", "funcao": "ELETRICISTA", "dias": [
            {"data": "2026-12-14", "entrada": "07:00", "saida": "17:40", "vira_a_noite": False, "completo": True,
             "trabalhado_min": 520, "extra_min": 0, "intervalo_min": 120, "almoco_batido": True, "base_min": 510, "alertas": []}]},
    ]


def test_por_pessoa_a_saida_da_madrugada_fica_no_dia_em_que_a_jornada_comecou():
    terca = SEG + timedelta(days=1)
    linhas = [linha("1", SEG, [H(8), H(12), H(14)]), linha("1", terca, [H(2, 9)])]
    [ana] = ip.por_pessoa([pessoa("1")], linhas, {}, {}, SEG, terca)
    assert ana["dias"] == [{"data": "2026-12-14", "entrada": "08:00", "saida": "02:09", "vira_a_noite": True, "completo": True,
                            "trabalhado_min": 969, "extra_min": 459, "intervalo_min": 120, "almoco_batido": True, "base_min": 510, "alertas": []}]


def test_por_pessoa_batida_sem_par_sai_como_incompleta():
    [ana] = ip.por_pessoa([pessoa("1")], [linha("1", SEG, [H(7), H(12), H(14)])], {}, {}, SEG, SEG)
    [dia] = ana["dias"]
    assert dia["completo"] is False and dia["intervalo_min"] is None and dia["saida"] is None and dia["entrada"] == "07:00"


def test_por_pessoa_o_intervalo_e_o_que_nao_contou_entre_a_entrada_e_a_saida():
    """Duas batidas: o intervalo é o que o ponto descontou; sem horas apuradas, é o almoço previsto."""
    for htrab, esperado in ((None, 120), (H(12, 30), 0), (H(11, 30), 60)):
        [ana] = ip.por_pessoa([pessoa("1")], [linha("1", SEG, [H(6, 49), H(19, 19)], htrab=htrab)], {}, {}, SEG, SEG)
        assert ana["dias"][0]["intervalo_min"] == esperado


def test_por_pessoa_diz_se_o_almoco_foi_batido_e_a_jornada_do_dia():
    """Quem conhece a SI (o Pegasus) precisa saber se o desconto foi batido ou so o previsto, e de quanto e a jornada."""
    casos = [([H(7), H(12), H(14), H(19)], None, True), ([H(7), H(19)], H(10), False), ([H(7), H(12), H(14)], None, False)]
    for batidas, htrab, batido in casos:
        [ana] = ip.por_pessoa([pessoa("1")], [linha("1", SEG, batidas, htrab=htrab)], {}, {}, SEG, SEG)
        assert (ana["dias"][0]["almoco_batido"], ana["dias"][0]["base_min"]) == (batido, 510)
    [ana] = ip.por_pessoa([pessoa("1")], [linha("1", SEG, [H(7), H(19)], hbase=None)], {}, {}, SEG, SEG)
    assert ana["dias"][0]["base_min"] is None


def almoco_de(batidas, htrab=None, previsto=None):
    ponto = {**linha("1", SEG, batidas, htrab=htrab), **({"previsto": previsto} if previsto else {})}
    [ana] = ip.por_pessoa([pessoa("1")], [ponto], {}, {}, SEG, SEG)
    [dia] = ana["dias"]
    return dia["intervalo_min"], dia["almoco_batido"]


def test_acionamento_depois_da_jornada_nao_e_almoco():
    """Quatro batidas, mas a pausa e entre o fim da jornada (17:30) e o acionamento das 21:00."""
    acionado = [H(7), H(17, 30), H(21), H(23)]
    assert almoco_de(acionado, htrab=H(10, 30)) == (120, False)   # as 2h previstas foram so descontadas
    assert almoco_de(acionado, htrab=H(12, 30)) == (0, False)     # nada descontado: trabalhou direto
    assert almoco_de([H(7), H(17, 30), H(19), H(21)], htrab=H(12, 30)) == (0, False)
    # almoco batido de 1h, saida dez minutos antes, e o acionamento
    assert almoco_de([H(7), H(12), H(13), H(17, 20), H(21), H(23)]) == (60, True)


def test_acionamento_antes_da_jornada_nao_e_almoco():
    assert almoco_de([H(2), H(4), H(7), H(12), H(14), H(17, 30)]) == (120, True)
    assert almoco_de([H(2), H(4), H(7), H(17, 30)], htrab=H(10, 30)) == (120, False)


def test_almoco_batido_continua_valendo_em_outro_horario_ou_sem_previsto():
    assert almoco_de([H(7), H(12), H(16), H(18)]) == (240, True)
    assert almoco_de([H(14), H(18), H(19), H(23)]) == (60, True)   # entrou depois do almoco previsto: a pausa e a refeicao dele
    assert almoco_de([H(7), H(12), H(13), H(23)], previsto=[0, 0, 0, 0]) == (60, True)
    assert almoco_de([H(19), H(24), H(25), H(31)], previsto=[H(19), H(0), H(1), H(7)]) == (60, True)


def test_diferenca_de_minutos_do_relogio_nao_vira_almoco_descontado():
    assert almoco_de([H(7), H(12), H(14), H(19)], htrab=H(9, 57)) == (123, True)


def test_por_pessoa_quem_nao_bateu_aparece_sem_dias():
    saida = ip.por_pessoa([pessoa("1"), pessoa("2", nome="BIA SOUZA")], [linha("1", SEG, [H(7), H(12), H(14), H(19)])], {}, {}, SEG, SEG)
    assert [(p["nome"], len(p["dias"])) for p in saida] == [("ANA SILVA", 1), ("BIA SOUZA", 0)]


def test_a_soma_das_pessoas_e_o_total_da_equipe():
    pessoas = [pessoa(str(n), nome=f"P{n}") for n in range(1, 5)]
    dias = [SEG + timedelta(days=n) for n in range(3)]
    linhas = [linha(p["chapa"], d, [H(7), H(12), H(14), H(17, 30) + 7 * int(p["chapa"]) * (i + 1)]) for p in pessoas for i, d in enumerate(dias)]
    totais = ip.calcular(pessoas, linhas, {}, {}, dias[0], dias[-1])
    cada = ip.por_pessoa(pessoas, linhas, {}, {}, dias[0], dias[-1])
    for total in totais:
        assert total["extras_total_min"] == sum(d["extra_min"] for p in cada for d in p["dias"] if d["data"] == total["data"])


def chamar_pessoas(monkeypatch, enviada=CHAVE, configurada=CHAVE):
    if configurada is None:
        monkeypatch.delenv("INTEGRACAO_TOKEN_PEGASUS", raising=False)
    else:
        monkeypatch.setenv("INTEGRACAO_TOKEN_PEGASUS", configurada)
    return modulo_app.app.test_client().get(
        "/api/integracao/ponto-pessoas?prefixo=MA-BCB-O006M&de=2026-12-14&ate=2026-12-14", headers={"Authorization": f"Bearer {enviada}"})


def test_a_rota_por_pessoa_exige_a_mesma_chave(monkeypatch):
    assert chamar_pessoas(monkeypatch, configurada=None).status_code == 503
    assert chamar_pessoas(monkeypatch, enviada="outra").status_code == 401


def test_a_rota_por_pessoa_nao_leva_chapa_nem_motivo_de_ausencia(monkeypatch):
    material = ([pessoa("0123456")], [linha("0123456", SEG, [H(7), H(12), H(14), H(19)])], {}, {"123456": "AFASTADO"}, date(2026, 12, 14), None)
    monkeypatch.setattr(ip, "_material", lambda session, prefixo, de, ate: material)
    monkeypatch.setattr(ip, "_registros", lambda session, pessoas: ({}, {}, date(2026, 12, 14)))
    r = chamar_pessoas(monkeypatch)
    corpo = r.get_data(as_text=True)
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    assert "123456" not in corpo and "chapa" not in corpo and "AFASTADO" not in corpo
    assert r.get_json()["ponto_ate"] == "2026-12-14" and r.get_json()["pessoas"][0]["dias"][0]["extra_min"] == 90
