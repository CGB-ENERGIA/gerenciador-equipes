"""Bases, funções, datas, células de planilha e afastamentos."""

import unicodedata
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import pandas as pd
from flask import request

import auth
from database.depara import DE_PARA_SECAO
from database.models import MembroEquipe


# O Flask NÃO serve os arquivos do frontend. Na Vercel, `frontend/dist/spa` é
# publicado como site estático pelo CDN deles (ver vercel.json na raiz) —
# este processo Python só responde `/api/*`. O redirecionamento de `/resumo`
# é uma regra de redirect no vercel.json.


# ============================================================
# DE/PARA DAS BASES E SEÇÕES
# ============================================================

DE_PARA_BASES = {
    "BACABAL": "BCB",
    "ITAPECURU": "ITM",
    "ITAPECURU MIRIM": "ITM",
    "SANTA INES": "STI",
    "SPOT STI": "SPOT STI",
    "PEDREIRAS": "PDS",
    "PRES DUTRA": "PDT",
    "PRESIDENTE DUTRA": "PDT",
    "BARRA DO CORDA": "BDC",
}


# DE_PARA_SECOES vinha hardcoded aqui; agora vem de database/depara.py, que
# le o de-para importado uma unica vez da planilha do Igor (ver o modulo
# pra origem e data). E a MESMA traducao usada tanto pra agrupar "nao
# alocados" por base (base_da_secao, logo abaixo) quanto pra coluna "Secao
# tratada" da tela de Colaboradores (ver ComposicaoEquipe... na verdade
# Colaborador.SEÇÃO_TRATADA, calculada em importar_colaboradores.py).
DE_PARA_SECOES = DE_PARA_SECAO


ORDEM_FUNCOES = {
    "ENCARREGADO": 1,
    "ELETRICISTA": 2,
    "MOTORISTA": 3,
    "AUXILIAR DE ELETRICISTA": 4,
    "PODADOR": 5,
}


# ============================================================
# FUNÇÕES AUXILIARES
# ============================================================

@lru_cache(maxsize=4096)
def _normalizar_texto(texto):
    texto = texto.strip().upper()
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def normalizar(texto):
    """Caixa alta e sem acento, para comparar nomes vindos de fontes diferentes.

    O resultado so depende do texto, entao fica em cache: uma unica carga do
    resumo chama esta funcao alguns milhares de vezes sobre um punhado de
    valores repetidos (bases, prefixos, funcoes).
    """
    if texto is None:
        return ""
    return _normalizar_texto(str(texto))


def padronizar_funcao(funcao):
    """Reduz as variacoes de nome de funcao as categorias do sistema.

    O cadastro traz nomes detalhados ("MOTORISTA OP DE GUINCHO",
    "ENCARREGADO DE PODA", "ELETRICISTA MONTADOR"), entao a regra e por
    palavra contida, nao por nome exato.
    """
    funcao_norm = normalizar(funcao)
    if not funcao_norm:
        return ""

    if "ENCARREGADO" in funcao_norm:
        return "ENCARREGADO"

    if "MOTORISTA" in funcao_norm:
        return "MOTORISTA"

    # precisa das duas palavras: existem AUXILIAR ADMINISTRATIVO, AUXILIAR DE
    # ALMOXARIFADO e outros que nao tem nada a ver com eletricista
    if "AUXILIAR" in funcao_norm and "ELETRICISTA" in funcao_norm:
        return "AUXILIAR DE ELETRICISTA"

    if "ELETRICISTA" in funcao_norm:
        return "ELETRICISTA"

    # "ENCARREGADO DE PODA" nao cai aqui: encarregado e testado antes
    if "PODADOR" in funcao_norm:
        return "PODADOR"

    # funcoes administrativas e afins: exibe em caixa alta, igual as outras
    return str(funcao).strip().upper()


# Nomes de funcao de VAGA que sao a mesma funcao na operacao, e nao so a
# mesma palavra em outra caixa (decisao do usuario — ver migrations/016).
APELIDOS_FUNCAO_VAGA = {
    "MUNQUEIRO/MOTORISTA": "MOTORISTA",
}


def funcao_da_vaga(texto):
    """Nome canonico da funcao de uma vaga (ComposicaoEquipe.FUNÇÃO_ER):
    maiusculas, sem espaco sobrando, com os apelidos acima resolvidos.

    Sem isto, "Eletricista" e "ELETRICISTA" viravam duas colunas na planilha
    de equipes e duas funcoes diferentes na edicao de vagas. Todo ponto que
    GRAVA ou COMPARA FUNÇÃO_ER passa por aqui.
    """
    funcao = " ".join(str(texto or "").split()).upper()
    return APELIDOS_FUNCAO_VAGA.get(funcao, funcao)


def ordem_funcao(funcao):
    funcao_padrao = padronizar_funcao(funcao)
    return ORDEM_FUNCOES.get(funcao_padrao, 99)


def ordem_folguista(prefixo):
    """Chave de ordenacao: a equipe Folguista aparece depois das demais."""
    return 1 if normalizar(prefixo) == "FOLGUISTA" else 0


def chapas_alocadas_do_banco(session):
    """CHAPAs que ja ocupam alguma vaga."""
    return {
        str(registro.CHAPA).strip()
        for registro in session.query(MembroEquipe.CHAPA)
        .filter(MembroEquipe.CHAPA.isnot(None))
        .all()
    }


def base_da_secao(secao):
    base = DE_PARA_SECOES.get(
        normalizar(secao),
        str(secao).strip() if secao is not None else ""
    )
    return {
        "nome": base,
        "codigo": DE_PARA_BASES.get(normalizar(base), base),
    }


# ============================================================
# API - SESSÃO
# ============================================================

def id_da_vaga(valor):
    """Id de vaga vindo da tela, como inteiro. Vazio, texto ou numero fora do
    que o banco guarda viram None (a rota responde "Vaga não informada.")."""
    try:
        numero = int(valor)
    except (TypeError, ValueError, OverflowError):
        return None
    return numero if 0 < numero <= 2_147_483_647 else None


def corpo_json():
    """Corpo da requisicao como dicionario, ou None.

    request.get_json() puro, com corpo invalido ou sem Content-Type JSON,
    responde um 400/415 em HTML do Werkzeug, fora do formato {"erro": ...}
    que a tela espera. E um JSON valido que nao e objeto (uma lista, um
    numero) quebraria no dados.get(...) e viraria 500. Aqui os dois casos
    viram None, e cada rota ja responde "Dados não enviados." com 400.
    """
    dados = request.get_json(silent=True)
    return dados if isinstance(dados, dict) else None


# horário de Brasília (o Maranhão não tem horário de verão): datas gravadas
# em UTC aparecem na planilha no horário local
FUSO_LOCAL = timezone(timedelta(hours=-3))


def data_br(valor):
    """Data (ou data e hora) no formato dd/mm/aaaa para as planilhas."""
    if not valor:
        return ""
    if isinstance(valor, datetime):
        if valor.tzinfo:
            valor = valor.astimezone(FUSO_LOCAL)
        return valor.strftime("%d/%m/%Y %H:%M")
    return valor.strftime("%d/%m/%Y")


def justificativa_visivel(colaborador):
    """A justificativa do afastamento, só para quem pode ver o motivo."""
    if not auth.pode_ver_motivo_fora_de_operacao(auth.usuario_logado()):
        return ""
    return colaborador.JUSTIFICATIVA_AFASTAMENTO or ""


def dados_afastamento(colaborador):
    """Quem marcou o afastamento e quando, no formato das tabelas. Quem não
    pode ver o motivo (ver auth.pode_ver_motivo_fora_de_operacao) recebe só os
    campos vazios: sabe que a pessoa está fora de operação (o campo
    "afastado"), sem justificativa, data, tipo nem quem registrou."""
    if not auth.pode_ver_motivo_fora_de_operacao(auth.usuario_logado()):
        return {
            "afastado_por": "",
            "afastado_em": "",
            "desligado": False,
            "data_desligamento": "",
        }
    return {
        "afastado_por": colaborador.AFASTADO_POR or "",
        "afastado_em": (
            colaborador.AFASTADO_EM.isoformat() if colaborador.AFASTADO_EM else ""
        ),
        # fora de operacao por desligamento (AFASTADO tambem fica True)
        "desligado": colaborador.DATA_DESLIGAMENTO is not None,
        "data_desligamento": (
            colaborador.DATA_DESLIGAMENTO.isoformat() if colaborador.DATA_DESLIGAMENTO else ""
        ),
    }


def dados_observacao(colaborador):
    """Observação livre do colaborador, quem escreveu e quando."""
    if not auth.pode_ver_observacao(auth.usuario_logado()):
        return {"observacao": "", "observacao_por": "", "observacao_em": ""}
    return {
        "observacao": colaborador.OBSERVACAO or "",
        "observacao_por": colaborador.OBSERVACAO_POR or "",
        "observacao_em": (
            colaborador.OBSERVACAO_EM.isoformat() if colaborador.OBSERVACAO_EM else ""
        ),
    }


def dados_tipo_funcao(colaborador):
    """Quem trocou DIRETO/INDIRETO na tela e quando, no formato das tabelas."""
    return {
        "tipo_funcao_alterado_por": colaborador.TIPO_FUNÇÃO_ALTERADO_POR or "",
        "tipo_funcao_alterado_em": (
            colaborador.TIPO_FUNÇÃO_ALTERADO_EM.isoformat()
            if colaborador.TIPO_FUNÇÃO_ALTERADO_EM else ""
        ),
    }


class EntradaInvalida(ValueError):
    """Valor digitado/enviado que nao da para usar. A mensagem vai para a
    tela como esta (400), apontando o campo — em vez de cair no except
    generico da rota e virar um 500 "Não foi possível..."."""


def quantidade_da_celula(valor):
    """Quantidade de vagas vinda da planilha ou da tela. Vazio conta como 0.

    Recusa o que nao for inteiro (ValueError): antes, int(float("2.5"))
    virava 2 em silencio. Aceita virgula decimal ("2,0") porque e assim que
    o Excel em portugues escreve.
    """
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return 0
    if isinstance(valor, bool):
        raise ValueError("booleano não é quantidade")
    texto = str(valor).strip().replace(",", ".")
    if not texto or texto.lower() == "nan":
        return 0
    numero = float(texto)
    if not numero.is_integer():
        raise ValueError(f"{valor} não é inteiro")
    return int(numero)


def quantidade_do_formulario(valor, funcao):
    """quantidade_da_celula para o corpo JSON das telas: erro vira
    EntradaInvalida com o nome da funcao, para a mensagem dizer qual campo."""
    try:
        return quantidade_da_celula(valor)
    except (TypeError, ValueError):
        raise EntradaInvalida(
            f"Quantidade inválida para {funcao or 'a vaga'}: '{valor}'. "
            "Use um número inteiro (0, 1, 2...)."
        ) from None


def texto_da_celula(valor):
    texto = str(valor or "").strip()
    return "" if texto.lower() == "nan" else texto


def texto_ou_none(valor):
    texto = texto_da_celula(valor)
    return texto or None


def chapa_da_celula(valor):
    """Igual a texto_da_celula, mas tira o ".0" que o Excel/pandas acrescenta
    quando a coluna e lida como numero em vez de texto (mesma regra usada em
    normalizar_linha_colaborador, database/importacao/importar_colaboradores.py)."""
    chapa = texto_da_celula(valor)
    if chapa.endswith(".0"):
        chapa = chapa[:-2]
    return chapa
