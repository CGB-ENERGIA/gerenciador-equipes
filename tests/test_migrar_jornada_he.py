"""Scripts da virada: comparação e gravação (em SQLite) e o de-para por nome."""

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import depara_usuarios as depara  # noqa: E402
import migrar_jornada_he as mig  # noqa: E402


def plano(tabela, novas=(), diferentes=()):
    return {"tabela": tabela, "chave": ("id",), "colunas": ["id", "v"], "jsons": set(),
            "novas": list(novas), "diferentes": list(diferentes)}


@pytest.fixture
def destino():
    motor = create_engine("sqlite://")
    with motor.connect() as c, c.begin():
        for tabela in ("he_base", "he_ajustes"):
            c.execute(text(f"create table {tabela} (id integer primary key, v text)"))
            c.execute(text(f"insert into {tabela} values (1, 'daqui')"))
        yield c


def valores(c, tabela):
    return [tuple(x) for x in c.execute(text(f"select id, v from {tabela} order by id"))]


def test_compara_pela_chave_e_ignora_a_forma_do_json():
    origem = [{"id": 1, "j": {"a": 1, "b": 2}}, {"id": 2, "j": []}, {"id": 3, "j": []}]
    no_destino = [{"id": 1, "j": '{"b": 2, "a": 1}'}, {"id": 2, "j": [9]}, {"id": 4, "j": []}]
    novas, diferentes, iguais, so_la = mig.comparar(origem, no_destino, ("id",), ["id", "j"], {"j"})
    assert ([x["id"] for x in novas], [x["id"] for x in diferentes], iguais, so_la) == ([3], [2], 1, 1)


def test_nao_sobrescreve_sem_pedir(destino):
    p = plano("he_base", novas=[{"id": 2, "v": "nova"}], diferentes=[{"id": 1, "v": "de lá"}])
    with pytest.raises(mig.Recusado):
        mig.gravar(destino, [p], sobrescrever=False)
    assert valores(destino, "he_base") == [(1, "daqui")]
    mig.gravar(destino, [p], sobrescrever=True)
    assert valores(destino, "he_base") == [(1, "de lá"), (2, "nova")]


def test_historico_nunca_e_alterado(destino):
    with pytest.raises(mig.Recusado):
        mig.gravar(destino, [plano("he_ajustes", diferentes=[{"id": 1, "v": "x"}])], sobrescrever=True)
    assert valores(destino, "he_ajustes") == [(1, "daqui")]


CONTAS = [{"nome": "José da Silva Souza", "usuario": "jose.souza"}, {"nome": "MARIA LIMA", "usuario": "maria"}]


@pytest.mark.parametrize("nome, usuario, grau", [
    ("JOSE DA SILVA SOUZA", "jose.souza", "igual"),
    ("Jose Souza", "jose.souza", "parecido"),
    ("Pedro Alves", None, "não encontrado"),
])
def test_de_para_por_nome(nome, usuario, grau):
    conta, achado = depara.casar(nome, CONTAS)
    assert ((conta or {}).get("usuario"), achado) == (usuario, grau)
