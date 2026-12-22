"""O vínculo da Jornada e das HE sai do Gerenciador: o que muda na he_base."""

from he import he_regras as regras
from he import vinculo


def linha(chapa, grupo="Alocado", equipe="E1", **extra):
    return regras.normalizar_base_he({"chapa": chapa, "nome": f"N{chapa}", "grupo": grupo, "equipe": equipe, **extra})


def banco(*linhas):
    return {x["chapa"]: {**x, "manual": False} for x in linhas}


def test_so_grava_quem_mudou_ou_entrou():
    antes = banco(linha("1"), linha("2"))
    gravar, excluir, saidas = vinculo.planejar([linha("1"), linha("2", equipe="E2"), linha("3")], antes)
    assert [x["chapa"] for x in gravar] == ["2", "3"]
    assert (excluir, saidas) == ([], {})


def test_edicao_a_mao_perde_para_o_gerenciador():
    antes = banco(linha("1"))
    antes["1"]["manual"] = True
    assert [x["chapa"] for x in vinculo.planejar([linha("1")], antes)[0]] == ["1"]


def test_excluido_do_cadastro_sai_sem_guardar_saida():
    antes = banco(linha("1"), linha("2"))
    assert vinculo.planejar([linha("1")], antes) == ([], ["2"], {})


def test_desligado_que_saiu_da_vaga_guarda_a_data():
    antes = banco(linha("1"), linha("2"))
    feed = [linha("1", grupo="Não alocado", equipe="", desligamento="20/01/2027"), linha("2")]
    assert vinculo.planejar(feed, antes)[2] == {"1": "20/01/2027"}


def test_leitura_pela_metade_nao_exclui_ninguem():
    antes = banco(*(linha(str(n)) for n in range(1, 6)))
    assert vinculo.planejar([linha("1")], antes)[1] == []


def test_fora_do_postgres_nao_faz_nada():
    class Sessao:
        def get_bind(self):
            return type("B", (), {"dialect": type("D", (), {"name": "sqlite"})})

    assert vinculo.atualizar(Sessao()) is None
