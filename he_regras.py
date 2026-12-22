"""Regras das cargas e do cadastro das Horas Extras, portadas da Gestão
(api/he-carga.js, _lib/he-base-lib.js, _lib/bases.js, _lib/datas.js). Só
funções puras. O hash de cada linha precisa sair IGUAL ao de lá: é ele que diz,
num reenvio, se a linha mudou (ver tests/test_horas_extras.py)."""

import hashlib
import json
import math
import re
import unicodedata
from datetime import date

# ------------------------------------------------------------
# Base
# ------------------------------------------------------------

_ALIAS_DE_BASE = {
    "BCB": "BACABAL", "PDT": "PRESIDENTE DUTRA", "PDS": "PEDREIRAS",
    "PRES DUTRA": "PRESIDENTE DUTRA", "STI": "SANTA INES", "ITM": "ITAPECURU",
    "BDC": "BARRA DO CORDA",
}


def padronizar_base(base):
    chave = "".join(
        c for c in unicodedata.normalize("NFKD", str(base or "")) if not unicodedata.combining(c)
    )
    chave = " ".join(chave.split()).upper()
    return _ALIAS_DE_BASE.get(chave) or " ".join(str(base or "").split()).upper()


def normalizar_nome(nome):
    """Para comparar nomes entre sistemas: sem acento, maiúsculas e espaços simples."""
    sem = "".join(c for c in unicodedata.normalize("NFKD", str(nome or "")) if not unicodedata.combining(c))
    return " ".join(sem.upper().split())


def data_real(valor):
    """AAAA-MM-DD que existe no calendário, ou None."""
    if not isinstance(valor, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor) or valor < "1900-01-01":
        return None
    try:
        date.fromisoformat(valor)
    except ValueError:
        return None
    return valor


def _texto_js(valor):
    """String(v) do JavaScript para o que chega num JSON."""
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor)


def texto(valor, limite):
    return _texto_js(valor).strip()[:limite]


def inteiro(valor, minimo, maximo):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    if isinstance(valor, float) and not valor.is_integer():
        return None
    return int(valor) if minimo <= valor <= maximo else None


def _sha1(lista):
    corpo = json.dumps(lista, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha1(corpo.encode("utf-8")).hexdigest()


# ------------------------------------------------------------
# Cargas
# ------------------------------------------------------------

def normalizar_batida(r):
    if not isinstance(r, dict):
        return None
    chapa, dia = texto(r.get("chapa"), 20), data_real(r.get("data"))
    p = r.get("p")
    if not chapa or not dia or not isinstance(p, list) or len(p) > 10:
        return None
    p = [inteiro(v, 0, 1439) for v in p]
    if None in p:
        return None
    s = r.get("s")
    s = [inteiro(v, 0, 1439) or 0 for v in s] if isinstance(s, list) and len(s) == 4 else [0, 0, 0, 0]
    x = r.get("x") if isinstance(r.get("x"), dict) else {}

    def extra(chave):
        return inteiro(x.get(chave), 0, 5999) or 0

    o = {
        "chapa": chapa, "data": dia, "nome": texto(r.get("nome"), 120),
        "funcao": texto(r.get("funcao"), 80), "p": p, "s": s,
        "ht": None if r.get("ht") is None else inteiro(r.get("ht"), 0, 5999),
        "hb": None if r.get("hb") is None else inteiro(r.get("hb"), 0, 5999),
        "xe": extra("ent"), "xa": extra("alm"), "xs": extra("sai"),
        "xe2": extra("ent2"), "xs2": extra("sai2"),
    }
    o["hash"] = _sha1([o[k] for k in ("p", "s", "ht", "hb", "xe", "xa", "xs", "xe2", "xs2")])
    return o


def normalizar_cadastro(r):
    if not isinstance(r, dict):
        return None
    chapa = texto(r.get("chapa"), 20)
    if not chapa:
        return None
    limites = {"grupo": 40, "setor": 80, "coord": 120, "sup": 120, "eq": 120, "teq": 80, "tf": 40}
    o = {"chapa": chapa, "base": texto(padronizar_base(r.get("base")), 80)}
    o.update({k: texto(r.get(k), n) for k, n in limites.items()})
    return o


def _minutos(valor):
    n = inteiro(valor, -999999, 999999)
    return 0 if n is None else n


def normalizar_banco(r):
    if not isinstance(r, dict):
        return None
    chapa = texto(r.get("chapa"), 20)
    if not chapa:
        return None
    perc = r.get("perc")
    if isinstance(perc, (int, float)) and not isinstance(perc, bool) and math.isfinite(perc):
        perc = max(0, min(100, math.floor(perc * 100 + 0.5) / 100))
        perc = int(perc) if float(perc).is_integer() else perc
    else:
        perc = None
    o = {
        "chapa": chapa, "codccusto": texto(r.get("codccusto"), 30), "ccusto": texto(r.get("ccusto"), 120),
        "nome": texto(r.get("nome"), 120), "secao": texto(r.get("secao"), 120),
        "funcao": texto(r.get("funcao"), 80), "perc": perc,
    }
    campos = ("ea", "fa", "aa", "sa", "ee", "fe", "ae", "s")
    o.update({k: _minutos(r.get(k)) for k in campos})
    o["hash"] = _sha1([o[k] for k in ("ccusto", "secao", "perc", *campos)])
    return o


def normalizar_banco_din(r):
    if not isinstance(r, dict):
        return None
    chapa = texto(r.get("chapa"), 20)
    if not chapa:
        return None
    o = {"chapa": chapa, "nome": texto(r.get("nome"), 120), "funcao": texto(r.get("funcao"), 80)}
    for k in ("ar", "aa", "as", "tr", "ta", "ts", "pos", "neg"):
        o[k] = inteiro(r.get(k), 0, 999999) or 0

    # o valor da planilha vale, salvo se fugir das fórmulas por mais de 1 minuto
    def pela_formula(valor, formula):
        return formula if abs(valor - formula) > 1 else valor

    o["as"] = pela_formula(o["as"], max(o["ar"] - o["aa"], 0))
    o["ts"] = pela_formula(o["ts"], max(o["tr"] - o["ta"], 0))
    o["pos"] = pela_formula(o["pos"], max(o["ar"] - o["aa"] + o["tr"] - o["ta"], 0))
    o["neg"] = pela_formula(o["neg"], max(o["aa"] + o["ta"] - o["ar"] - o["tr"], 0))
    o["hash"] = _sha1([o[k] for k in ("ar", "aa", "as", "tr", "ta", "ts", "pos", "neg")])
    return o


def normalizar_premissa(r):
    if not isinstance(r, dict) or r.get("tipo") not in ("processo", "base"):
        return None
    chave, valor = texto(r.get("chave"), 160).upper(), texto(r.get("valor"), 120)
    return {"tipo": r["tipo"], "chave": chave, "valor": valor} if chave and valor else None


NORMALIZAR = {
    "batidas": normalizar_batida, "cadastro": normalizar_cadastro, "banco": normalizar_banco,
    "premissas": normalizar_premissa, "bancodin": normalizar_banco_din,
}

CHAVE = {
    "batidas": lambda o: f"{o['chapa']}|{o['data']}",
    "cadastro": lambda o: o["chapa"],
    "banco": lambda o: f"{o['chapa']}|{o['codccusto']}",
    "premissas": lambda o: f"{o['tipo']}|{o['chave']}",
    "bancodin": lambda o: o["chapa"],
}

MOSTRA = {
    "batidas": lambda o: {"chapa": o["chapa"], "nome": o["nome"], "data": o["data"]},
    "cadastro": lambda o: {"chapa": o["chapa"], "nome": ""},
    "banco": lambda o: {"chapa": o["chapa"], "nome": o["nome"], "data": o["ccusto"]},
    "premissas": lambda o: {"chapa": o["chave"], "nome": o["tipo"]},
    "bancodin": lambda o: {"chapa": o["chapa"], "nome": o["nome"]},
}


def motivo_invalida(tipo, r):
    """Por que a linha não serve (o texto vai para a tela)."""
    if not isinstance(r, dict):
        return "linha vazia"
    if tipo == "premissas":
        if not texto(r.get("chave"), 160) or not texto(r.get("valor"), 120):
            return "centro de custo/seção ou valor em branco"
        return "tipo de premissa inválido"
    if not texto(r.get("chapa"), 20):
        return "chapa em branco"
    if tipo == "batidas":
        if not data_real(r.get("data")):
            return "data da batida inválida"
        p = r.get("p")
        if not isinstance(p, list) or len(p) > 10:
            return "mais de 10 batidas no dia"
        if any(inteiro(v, 0, 1439) is None for v in p):
            return "horário de batida fora de 00:00 a 23:59"
    return "linha inválida"


def _hm(m):
    if m is None:
        return "—"
    return f"{'−' if m < 0 else ''}{abs(m) // 60:02d}:{abs(m) % 60:02d}"


def _lista(a):
    return " · ".join(_hm(v) for v in a) if isinstance(a, list) and a else "—"


def _txt(v):
    return "—" if v is None or v == "" else _texto_js(v)


CAMPOS = {
    "batidas": [("p", "batidas", _lista), ("s", "previsto", _lista), ("ht", "HTRAB", _hm), ("hb", "HBASE", _hm),
                ("xe", "EXTRA ENTRADA", _hm), ("xa", "EXTRA ALMOÇO", _hm), ("xs", "EXTRA SAIDA", _hm),
                ("xe2", "EXTRA ENTRADA2", _hm), ("xs2", "EXTRA SAIDA2", _hm)],
    "banco": [("ccusto", "CCUSTO", _txt), ("secao", "SECAO", _txt), ("perc", "PERC_RAT", _txt),
              ("ea", "EXTRA_ANT", _hm), ("fa", "FALTA_ANT", _hm), ("aa", "ATRASO_ANT", _hm), ("sa", "SALDOANT", _hm),
              ("ee", "EXTRA_ATU", _hm), ("fe", "FALTA_ATU", _hm), ("ae", "ATRASO_ATU", _hm), ("s", "SALDO", _hm)],
    "bancodin": [("ar", "Ant. realizadas", _hm), ("aa", "Ant. atrasos", _hm), ("as", "Ant. saldo", _hm),
                 ("tr", "Atual realizadas", _hm), ("ta", "Atual atrasos", _hm), ("ts", "Atual saldo", _hm),
                 ("pos", "Positivas", _hm), ("neg", "Negativas", _hm)],
    "cadastro": [("grupo", "Grupo", _txt), ("base", "Base", _txt), ("setor", "Setor", _txt),
                 ("coord", "Coordenador", _txt), ("sup", "Supervisor / responsável", _txt),
                 ("eq", "Equipe", _txt), ("teq", "Tipo de equipe", _txt), ("tf", "Direto / Indireto", _txt)],
    "premissas": [("valor", "Valor", _txt)],
}


def mudancas_da_carga(tipo, novo, atual):
    """[{campo, de, para}] entre a linha da planilha e a do banco."""
    saida = []
    for campo, rotulo, formato in CAMPOS[tipo]:
        a, b = novo.get(campo), atual.get(campo)
        if campo == "perc":
            a = None if a is None else float(a)
            b = None if b is None else float(b)
        if a != b:
            saida.append({"campo": rotulo, "de": formato(atual.get(campo)), "para": formato(novo.get(campo))})
    return saida


# ------------------------------------------------------------
# Cadastro unificado (he_base)
# ------------------------------------------------------------

GRUPOS = ("Alocado", "Indireto", "Não alocado", "Sem vínculo")
TEXTOS = (
    "nome", "funcao", "tipo_funcao", "secao", "situacao", "rateio", "grpccusto", "tipo_ccusto", "observacao",
    "afastado", "desligamento", "base", "equipe", "tipo_equipe", "funcao_vaga", "vaga", "setor", "supervisor",
    "coordenador", "subsetor", "funcao_setor", "chapa_responsavel", "responsavel", "chapa_chefe",
    "chefe_imediato", "alocado_por", "alocado_em", "fora_operacao", "justificativa", "justificado_por",
    "data_justificativa",
)
VINCULO = (
    "grupo", "base", "equipe", "tipo_equipe", "funcao_vaga", "vaga", "setor", "supervisor", "coordenador",
    "subsetor", "funcao_setor", "chapa_responsavel", "responsavel", "chapa_chefe", "chefe_imediato",
)
EDITAVEIS = (
    "base", "equipe", "tipo_equipe", "funcao_vaga", "vaga", "setor", "supervisor", "coordenador", "subsetor",
    "funcao_setor", "responsavel",
)
# o motivo de estar fora de operação: nunca vem na sincronização
SENSIVEIS = ("afastado", "desligamento", "justificativa", "justificado_por", "data_justificativa", "observacao")
CAMPOS_COMPARA = ("grupo", "admissao") + TEXTOS


def txt_ou_nada(valor, limite=200):
    return texto(valor, limite) or None


def normalizar_base_he(r):
    if not isinstance(r, dict):
        return None
    chapa = txt_ou_nada(r.get("chapa"), 20)
    if not chapa:
        return None
    o = {
        "chapa": chapa,
        "grupo": r.get("grupo") if r.get("grupo") in GRUPOS else "Sem vínculo",
        "admissao": data_real(txt_ou_nada(r.get("admissao"), 10)),
    }
    o.update({k: txt_ou_nada(r.get(k)) for k in TEXTOS})
    if o["base"]:
        o["base"] = padronizar_base(o["base"])
    o["bruto"] = r["bruto"] if isinstance(r.get("bruto"), dict) else {}
    return o


def iguais(a, b):
    return all(_texto_js(a.get(k)) == _texto_js(b.get(k)) for k in CAMPOS_COMPARA)
