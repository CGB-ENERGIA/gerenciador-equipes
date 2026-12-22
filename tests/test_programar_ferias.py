from datetime import date, timedelta

from ferias import programar_ferias as pf

HOJE = date(2026, 12, 15)


def pessoa(n, limite, supervisor="LUIS CARLOS", grupo="Motoristas", situacao="em_dia", lancamentos=None):
    return {"chapa": str(n), "nome": f"P{n}", "supervisor": supervisor, "grupo_funcao": grupo,
            "ferias": {"situacao": situacao, "limite": limite}, "lancamentos": lancamentos or []}


def por_mes(propostas):
    contagem = {}
    for p in propostas:
        chave = p["inicio"][:7]
        contagem[chave] = contagem.get(chave, 0) + 1
    return contagem


def test_a_cota_do_mes_soma_o_total_do_grupo():
    for total in (1, 4, 6, 12, 25):
        assert sum(pf.cota_do_mes(total, m) for m in range(1, 13)) == total
    assert [pf.cota_do_mes(12, m) for m in range(1, 13)] == [1] * 12


def test_doze_motoristas_com_o_mesmo_vencimento_ficam_um_por_mes_e_o_que_nao_cabe_vai_marcado():
    pessoas = [pessoa(n, "2027-06-30") for n in range(12)]
    propostas, _ = pf.programar(pessoas, HOJE)
    assert len(propostas) == 12
    dentro = [p for p in propostas if not p["acima_da_cota"]]
    assert max(por_mes(dentro).values()) == 1  # nunca 4 no mesmo mês dentro da cota
    assert all(p["inicio"] <= p["limite"] for p in propostas)  # sempre começam até a data limite


def test_o_inicio_e_segunda_com_30_dias_de_aviso_e_dura_30_dias():
    propostas, _ = pf.programar([pessoa(n, "2027-03-31") for n in range(12)], HOJE)
    for p in propostas:
        inicio = date.fromisoformat(p["inicio"])
        assert inicio.weekday() == 0
        assert inicio >= HOJE + timedelta(days=30)
        assert (date.fromisoformat(p["fim"]) - inicio).days == 29


def test_cada_supervisor_e_cada_funcao_tem_a_propria_cota():
    pessoas = [pessoa(n, "2027-05-31") for n in range(12)] + [pessoa(100 + n, "2027-05-31", supervisor="OUTRO") for n in range(12)]
    propostas, _ = pf.programar(pessoas, HOJE)
    for supervisor in ("LUIS CARLOS", "OUTRO"):
        meus = [p for p in propostas if p["supervisor"] == supervisor and not p["acima_da_cota"]]
        assert max(por_mes(meus).values()) == 1


def test_quem_ja_tem_ferias_marcadas_fica_de_fora_e_ocupa_a_cota_do_mes():
    marcada = pessoa(1, "2027-04-30", situacao="programada", lancamentos=[["2027-02-01", "2027-03-03"]])
    outras = [pessoa(n, "2027-04-30") for n in range(2, 13)]
    propostas, _ = pf.programar([marcada] + outras, HOJE)
    assert "1" not in {p["chapa"] for p in propostas}
    assert por_mes([p for p in propostas if not p["acima_da_cota"]]).get("2027-02", 0) == 0  # fevereiro já está cheio


def test_sem_data_limite_nao_programa_e_avisa():
    propostas, sem = pf.programar([pessoa(1, None), pessoa(2, "2027-06-30")], HOJE)
    assert [p["chapa"] for p in propostas] == ["2"] and sem == ["1"]


def test_vencida_vai_para_o_primeiro_mes_possivel_marcada_como_atrasada():
    propostas, _ = pf.programar([pessoa(1, "2026-10-01", situacao="vencida")], HOJE)
    assert propostas[0]["atrasada"] is True
    assert date.fromisoformat(propostas[0]["inicio"]) >= HOJE + timedelta(days=30)


def test_saida_no_maximo_30_dias_antes_do_limite_e_nunca_antes_de_completar_o_periodo():
    propostas, _ = pf.programar([pessoa(n, "2027-09-30") for n in range(20)], HOJE)
    for p in propostas:
        assert "2026-10-01" <= p["inicio"] <= "2027-08-31"
    propostas, _ = pf.programar([pessoa(1, "2028-10-31")], HOJE)
    assert propostas[0]["inicio"] > "2027-10-31"  # o período só completa em outubro de 2027


def test_a_curva_fica_suave_mesmo_com_todos_vencendo_juntos():
    propostas, _ = pf.programar([pessoa(n, "2027-09-30") for n in range(21)], HOJE)
    contagem = por_mes(propostas).values()
    assert max(contagem) - min(contagem) <= 1


def test_ferias_marcadas_a_mao_sao_respeitadas_mesmo_depois_da_data_limite():
    # marcada para depois do limite (situação "no_prazo" não vale): a marcação existente continua valendo
    manual = pessoa(1, "2027-01-31", situacao="critico", lancamentos=[["2027-03-01", "2027-03-31"]])
    atual = pessoa(2, "2027-06-30", situacao="critico", lancamentos=[["2026-12-01", "2026-12-31"]])
    livre = pessoa(3, "2027-06-30")
    propostas, _ = pf.programar([manual, atual, livre], HOJE)
    assert {p["chapa"] for p in propostas} == {"3"}
