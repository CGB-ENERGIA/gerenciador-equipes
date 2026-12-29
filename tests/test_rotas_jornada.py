"""As rotas da Jornada: permissão, escopo e filtros. As contas e as equipes são
as de test_regras_acesso_jornada; o SQL do Postgres é trocado por um falso."""

import json

import pytest
from sqlalchemy.orm import sessionmaker

import app as modulo_app
import auth
from jornada import jornada_he
from database.models import Usuario
from tests.test_regras_acesso_jornada import (  # noqa: F401
    ADMIN,
    INDIRETO,
    SEM_VINCULO,
    SUP_BACABAL,
    sessao,
)


class Banco:
    """Responde às consultas pelo trecho do SQL e anota o que foi gravado."""

    def __init__(self):
        self.docs = {}       # col -> {id: data}
        self.he_base = []
        self.gravacoes = []

    def __call__(self, session, sql, **p):
        sql = " ".join(sql.split())
        if sql.startswith(("insert into jornada_docs", "delete from jornada_docs")):
            self.gravacoes.append(p)
            return []
        if sql.startswith("insert into jornada_auditoria"):
            return []
        if "id = 'sai'" in sql:
            sai = self.docs.get("tp", {}).get("sai")
            return [{"data": sai}] if sai else []
        if "col = 'bh' and id = :id" in sql:
            doc = self.docs.get("bh", {}).get(p["id"])
            return [{"data": doc}] if doc else []
        if "from jornada_docs" in sql:
            linhas = self.docs.get(p["col"], {})
            if "count(*)" in sql:
                return [{"n": len(linhas), "m": "1"}]
            return [{"id": i, "data": d, "m": "1"} for i, d in sorted(linhas.items())]
        if "from he_base" in sql:
            if "'Sem vínculo'" in sql:
                return []
            return [dict(r) for r in self.he_base]
        raise AssertionError(sql)


@pytest.fixture
def banco(sessao, monkeypatch):
    fabrica = sessionmaker(bind=sessao.get_bind(), autoflush=False)
    monkeypatch.setattr(auth, "SessionLocal", fabrica)
    monkeypatch.setattr(jornada_he, "SessionLocal", fabrica)
    monkeypatch.setitem(modulo_app.app.config, "SECRET_KEY", "teste")
    falso = Banco()
    monkeypatch.setattr(jornada_he, "consulta", falso)
    return falso


def cliente(usuario_id):
    c = modulo_app.app.test_client()
    with c.session_transaction() as s:
        s[auth.CHAVE_SESSAO] = usuario_id
        s[auth.CHAVE_MARCA_SENHA] = auth.marca_da_senha("x")
    return c


def postar(usuario_id, col, id, data=None, op="update", **extra):
    corpo = {"op": op, "col": col, "id": id, "data": data, **extra}
    return cliente(usuario_id).post("/api/jornada", json=corpo)


def test_sem_login_e_sem_vinculo_nao_entram(banco):
    assert modulo_app.app.test_client().get("/api/jornada?col=emps").status_code == 401
    assert cliente(SEM_VINCULO).get("/api/jornada?col=emps").status_code == 403
    assert postar(SEM_VINCULO, "aj", "10", {"m": {}}).status_code == 403


def test_eu_no_formato_da_gestao(banco):
    assert cliente(ADMIN).get("/api/eu").get_json()["modulos"]["horas"]["nivel"] == "gestor"
    assert cliente(SUP_BACABAL).get("/api/eu").get_json()["modulos"]["horas"]["nivel"] == "usuario"
    assert cliente(SEM_VINCULO).get("/api/eu").get_json()["modulos"] == {}


def test_leitura_so_do_escopo_com_a_versao_de_todos(banco):
    banco.docs = {
        "aj": {"10": {"m": {}}, "20": {"m": {}}},
        "bh": {"2026-12": {"items": {"a": {"mat": "10"}, "b": {"mat": "20"}}}},
        "tp": {"sai": {"t": {"x": {"chapa": "20"}}}, "cfg": {"t": {"hq|20": 1}}},
    }
    r = cliente(SUP_BACABAL).get("/api/jornada?col=aj").get_json()
    assert [d["id"] for d in r["docs"]] == ["10"] and r["v"] == "2|1"
    assert cliente(SUP_BACABAL).get("/api/jornada?col=aj&ver=1").get_json() == {"v": "2|1"}
    bh = cliente(SUP_BACABAL).get("/api/jornada?col=bh").get_json()["docs"][0]
    assert list(bh["data"]["items"]) == ["a"]
    tp = {d["id"]: d["data"] for d in cliente(SUP_BACABAL).get("/api/jornada?col=tp").get_json()["docs"]}
    assert tp["sai"]["t"] == {} and tp["cfg"]["t"] == {"hq|20": 1}
    assert len(cliente(ADMIN).get("/api/jornada?col=aj").get_json()["docs"]) == 2


def test_conferir_filtra_o_cadastro(banco):
    banco.he_base = [
        {"chapa": c, "supervisor": "CLIMACO", "coordenador": "JOSE CLIMACO"} for c in ("10", "20")
    ]
    r = cliente(SUP_BACABAL).get("/api/jornada?conferir=1").get_json()
    assert [x["chapa"] for x in r["colab"]] == ["10"]
    assert r["colab"][0]["supervisor"] == "JOSE CLIMACO"


@pytest.mark.parametrize("pedido", [
    {"col": "aj", "id": "20", "data": {"m": {}}},
    {"col": "emps", "id": "20", "data": {}, "op": "set"},
    {"col": "emps", "id": "10", "data": {"mat": "20"}, "op": "set"},
    {"col": "pt", "id": "20_2026-12", "data": {}},
    {"col": "bh", "id": "2026-12", "data": {"items": {"n": {"mat": "20"}}}},
    {"col": "bh", "id": "2026-12", "data": {"items": {"b": None}}},
    {"col": "bh", "id": "2026-12", "data": {"items": {}}, "op": "set"},
    {"col": "tp", "id": "cfg", "data": {"t": {"hq|10": 1, "sob|20|2026-12-20": 1}}},
    {"col": "tp", "id": "cfg", "data": {"t": {"ADMINISTRATIVO": {}}}},
    {"col": "tp", "id": "cfg", "data": {"t": None}},
    {"col": "cic", "id": "x", "data": {}},
    {"col": "aj", "id": "10", "op": "delete"},
])
def test_supervisor_recebe_403_fora_do_que_alcanca(banco, pedido):
    banco.docs = {"bh": {"2026-12": {"items": {"b": {"mat": "20"}}}}}
    r = postar(SUP_BACABAL, **pedido)
    assert r.status_code == 403 and r.get_json()["erro"]
    assert banco.gravacoes == []


def test_supervisor_grava_o_que_e_dele(banco):
    banco.he_base = [{"chapa": "10", "base": "Bacabal", "equipe": "MA-BCB-E001M", "grupo": "Alocado",
                      "tipo_equipe": "CONSTRUÇÃO", "responsavel": None}]
    assert postar(SUP_BACABAL, "aj", "10", {"m": {}}).status_code == 200
    assert postar(SUP_BACABAL, "bh", "2026-12", {"items": {"a": {"mat": "10"}}}).status_code == 200
    chaves = {"hq|10": {"q": "1"}, "cf|2026-12|Bacabal · MA-BCB-E001M": None}
    banco.he_base[0]["base"] = "BACABAL"
    assert postar(SUP_BACABAL, "tp", "cfg", {"t": chaves}).status_code == 200
    assert len(banco.gravacoes) == 3


def test_lote_com_alguem_de_fora_e_recusado_inteiro(banco):
    docs = [{"id": "10", "data": {}}, {"id": "20", "data": {}}]
    r = cliente(SUP_BACABAL).post("/api/jornada", json={"op": "setmany", "col": "aj", "docs": docs})
    assert r.status_code == 403 and "20" in r.get_json()["erro"]
    assert banco.gravacoes == []
    r = cliente(SUP_BACABAL).post("/api/jornada", json={"op": "setmany", "col": "aj", "docs": docs[:1]})
    assert r.get_json() == {"ok": True, "n": 1}


def test_atualizacao_automatica_da_copia_grava_so_quem_e_da_conta(banco):
    docs = [{"id": "10", "data": {"mat": "10"}}, {"id": "20", "data": {"mat": "20"}}]
    pedido = {"op": "setmany", "col": "emps", "docs": docs}
    assert cliente(SUP_BACABAL).post("/api/jornada", json=pedido).status_code == 403  # gravação da pessoa: continua recusada
    r = cliente(SUP_BACABAL).post("/api/jornada", json={**pedido, "auto": True})
    assert r.get_json() == {"ok": True, "n": 1}
    assert [d["id"] for d in json.loads(banco.gravacoes[0]["docs"])] == ["10"]
    r = cliente(SUP_BACABAL).post("/api/jornada", json={**pedido, "docs": docs[1:], "auto": True})
    assert r.get_json() == {"ok": True, "n": 0}
    r = cliente(SUP_BACABAL).post("/api/jornada", json={**pedido, "col": "aj", "auto": True})
    assert r.status_code == 403 and len(banco.gravacoes) == 1  # só vale para a cópia da escala


def test_conta_so_de_indiretos_nao_grava_a_operacao(banco):
    assert postar(INDIRETO, "aj", "10", {"m": {}}).status_code == 403
    assert postar(INDIRETO, "aj", "70", {"m": {}}).status_code == 200


def test_administrador_grava_tudo_menos_o_historico_de_desligados(banco, sessao):
    assert postar(ADMIN, "cic", "x", {}, op="set").status_code == 200
    assert postar(ADMIN, "aj", "20", op="delete").status_code == 200
    assert postar(ADMIN, "tp", "sai", {"t": {}}).status_code == 403
    assert postar(ADMIN, "tp", "cfg", op="delete").status_code == 403
    assert sessao.get(Usuario, ADMIN)


def test_posicoes_automaticas_de_fora_nao_derrubam_o_lote(banco):
    assert postar(SUP_BACABAL, "tp", "cfg", {"t": {"of|10": {"i": 0}, "of|20": {"i": 1}}}).status_code == 200
    assert list(json.loads(banco.gravacoes[0]["dados"])["t"]) == ["of|10"]
    assert postar(SUP_BACABAL, "tp", "cfg", {"t": {"of|20": {"i": 1}}}).status_code == 200
    assert len(banco.gravacoes) == 1


# ---- leitura das batidas do mês (uma consulta, filtro por faixa de data) ----

def _batidas_com(monkeypatch, linhas, escopo=None):
    from jornada import jornada_he
    chamadas = []

    def falsa(session, sql, **parametros):
        chamadas.append((sql, parametros))
        if "max(data)" in sql:
            return [{"d": "2026-12-20"}]
        return linhas

    monkeypatch.setattr(jornada_he, "consulta", falsa)
    monkeypatch.setattr(jornada_he, "_escopo", lambda *a, **k: escopo)
    return jornada_he._batidas(None, None, "2026-12"), chamadas


def test_batidas_mes_uma_leitura_com_faixa_de_data(monkeypatch):
    linhas = [
        {"chapa": "100", "d": "2026-12-01", "batidas": [420, 720]},
        {"chapa": "100", "d": "2026-12-02", "batidas": []},
        {"chapa": "200", "d": "2026-12-01", "batidas": []},
    ]
    resposta, chamadas = _batidas_com(monkeypatch, linhas)
    assert resposta["linhas"] == [["100", "2026-12-01", [420, 720]]]
    # quem só tem dia sem batida continua em "chapas"
    assert resposta["chapas"] == ["100", "200"]
    assert resposta["ultimo"] == "2026-12-20"
    leitura = [c for c in chamadas if "he_batidas" in c[0] and "max(data)" not in c[0]]
    assert len(leitura) == 1
    sql, parametros = leitura[0]
    assert "to_char(data, 'YYYY-MM')" not in sql
    assert parametros == {"ini": "2026-12-01", "fim": "2027-01-01"}


def test_batidas_mes_respeita_o_escopo(monkeypatch):
    linhas = [
        {"chapa": "100", "d": "2026-12-01", "batidas": [420]},
        {"chapa": "200", "d": "2026-12-01", "batidas": [420]},
    ]
    resposta, _ = _batidas_com(monkeypatch, linhas, escopo={"200"})
    assert resposta["linhas"] == [["200", "2026-12-01", [420]]]
    assert resposta["chapas"] == ["200"]


def test_batidas_mes_inexistente_vem_vazio(monkeypatch):
    from jornada import jornada_he
    assert jornada_he._limites_do_mes("2026-13") is None
    assert jornada_he._limites_do_mes("2026-01") == (__import__("datetime").date(2026, 1, 1), __import__("datetime").date(2026, 2, 1))


def test_reconfirmar_equipe_ja_confirmada_exige_justificativa_no_servidor(banco):
    chave = "cf|2026-12|Bacabal · MA-BCB-E001M"
    banco.he_base = [{"chapa": "10", "base": "Bacabal", "equipe": "MA-BCB-E001M", "grupo": "Alocado",
                      "tipo_equipe": "CONSTRUÇÃO", "responsavel": None}]
    # primeira confirmação: não há nada antes, não pede justificativa
    assert postar(ADMIN, "tp", "cfg", {"t": {chave: {"sig": "a", "snap": {}}}}).status_code == 200

    banco.docs["tp"] = {"cfg": {"t": {chave: {"sig": "a", "snap": {}, "jus": [{"txt": "primeira justificativa"}]}}}}
    # reconfirmar sem justificativa nova, ou com texto curto, é recusado
    sem = {"sig": "b", "snap": {}, "jus": [{"txt": "primeira justificativa"}]}
    curta = {"sig": "b", "snap": {}, "jus": [{"txt": "primeira justificativa"}, {"txt": "curta"}]}
    assert postar(ADMIN, "tp", "cfg", {"t": {chave: sem}}).status_code == 422
    assert postar(ADMIN, "tp", "cfg", {"t": {chave: curta}}).status_code == 422
    # com justificativa nova de verdade, passa; desfazer (sig vazio) também
    boa = {"sig": "b", "snap": {}, "jus": [{"txt": "primeira justificativa"}, {"txt": "ajuste da folga de sábado"}]}
    assert postar(ADMIN, "tp", "cfg", {"t": {chave: boa}}).status_code == 200
    assert postar(ADMIN, "tp", "cfg", {"t": {chave: {"sig": "", "des": "2026-12-21"}}}).status_code == 200
