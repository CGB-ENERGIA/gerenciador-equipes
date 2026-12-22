"""As regras de equipe do servidor têm de ser as mesmas do motor da Jornada (frontend/src/utils/jornada/motor.js)."""

import re
from pathlib import Path

from jornada import catalogo

MOTOR = (Path(__file__).parent.parent / "frontend/src/utils/jornada/motor.js").read_text(encoding="utf-8")


def test_mesmos_ciclos_nas_duas_listas():
    bloco = re.search(r"const DEFC=(\[.*?\]);", MOTOR).group(1)
    assert tuple(re.findall(r"\{id:'([^']+)'", bloco)) == catalogo.CICLOS_PADRAO


def test_nomes_e_grupos_como_na_tela():
    assert catalogo.chave_do_tipo("Emerg 16h") == "emerg_16h"
    assert catalogo.grupo_de({"base": "BCB", "tipo_equipe": "EMERG 16H", "equipe": "MA-BCB-E001M"}) == (
        "EMERG 16H", "BCB|MA-BCB-E001")
    assert catalogo.grupo_de({"base": "BCB", "indireto": True, "supervisor": "Ana"}) == ("ADMINISTRATIVO", "BCB|ANA")


def test_uma_linha_por_equipe_com_ciclo_e_inicio():
    pessoas = [{"chapa": str(n), "base": "BCB", "tipo_equipe": "EMERG 16H", "equipe": f"E1{'MT'[n % 2]}"}
               for n in range(4)]
    linha, = catalogo.equipes(pessoas, set(catalogo.CICLOS_PADRAO), {"ini|BCB|E1": {"ini": "2027-01-01"}})
    assert (linha["ciclo"], linha["inicio"], linha["pessoas"]) == ("PL16-4x2", "2027-01-01", 4)
