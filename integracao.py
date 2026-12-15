"""Integração com outros sistemas (hoje: módulo Horas Extras da Gestão Administrativa).

Uma rota só, de LEITURA: GET /api/integracao/base-resumo devolve o mesmo que a
planilha base-resumo traz (uma linha por chapa, já com o grupo: Alocado,
Indireto, Não alocado ou Sem vínculo), mas em JSON e sempre com o estado de agora.
O outro sistema busca quando o usuário pede para sincronizar; nada é gravado
aqui por esta rota e nenhuma alteração do outro lado volta para cá.

Acesso: não usa o login de usuário. Quem chama manda a chave da integração
(variável de ambiente INTEGRACAO_TOKEN) em "Authorization: Bearer <chave>". Sem a
variável configurada, a rota fica desligada.

O MOTIVO de estar fora de operação NÃO sai daqui: nem justificativa, nem data, nem
quem registrou, nem se foi afastamento ou desligamento. Só a marca "FORA DE
OPERAÇÃO" (campo fora_operacao).

A OBSERVAÇÃO do colaborador também não sai: é texto livre escrito no Banco de Dados
e costuma trazer o motivo ("AFASTADO - ATESTADO", "INAPTO - AFASTADO PELO MÉDICO"),
inclusive dado de saúde.
"""

import hmac
import os
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from sqlalchemy.orm import joinedload

from database.database import SessionLocal
from database.models import (
    AlocacaoIndireto,
    Colaborador,
    ComposicaoEquipe,
    MembroEquipe,
    Rateio,
)

bp = Blueprint("integracao", __name__)

MARCA_FORA_DE_OPERACAO = "FORA DE OPERAÇÃO"

# nome de cada aba da base-resumo, usado na cópia das colunas originais ("bruto")
ABA_ALOCADOS = "Pessoas alocadas"
ABA_INDIRETOS = "Indiretos"
ABA_NAO_ALOCADOS = "Pessoas não alocadas"
ABA_COLABORADORES = "Colaboradores"


def _texto(valor):
    return "" if valor is None else str(valor).strip()


def _data_iso(valor):
    return valor.strftime("%Y-%m-%d") if valor else ""


def chave_confere(enviada):
    """Compara a chave enviada com a configurada, sem vazar nada pelo tempo de
    resposta. Chave não configurada = integração desligada (nunca confere)."""
    esperada = os.getenv("INTEGRACAO_TOKEN", "")
    if not esperada or not enviada:
        return False
    return hmac.compare_digest(enviada.encode(), esperada.encode())


def _chave_da_requisicao():
    cabecalho = request.headers.get("Authorization", "")
    prefixo = "Bearer "
    return cabecalho[len(prefixo):].strip() if cabecalho.startswith(prefixo) else ""


def montar_linhas(session):
    """Uma linha por chapa no formato do módulo Horas Extras (ver he_base lá).

    Prioridade do grupo, como na importação da planilha: Alocado, depois
    Indireto, depois Não alocado (direto sem vaga) e, por fim, Sem vínculo.
    """
    # import tardio: nucleo importa módulos que passam por este
    from indiretos import subsetor_efetivo, topo_do_setor
    from nucleo.comum import base_da_secao
    from nucleo.equipes import eh_extra, tipo_equipe_da_vaga

    colaboradores = {c.CHAPA: c for c in session.query(Colaborador).all()}

    rateios = {}
    for chapa, rateio, grupo in session.query(
        Rateio.CHAPA, Rateio.RATEIO_FUNCIONARIO, Rateio.GRPCCUSTO
    ).all():
        item = rateios.setdefault(chapa, {"rateios": [], "grupos": []})
        if rateio and rateio not in item["rateios"]:
            item["rateios"].append(rateio)
        if grupo and grupo not in item["grupos"]:
            item["grupos"].append(grupo)

    def cadastro(colaborador):
        """Colunas do cadastro que vêm junto em todas as abas."""
        item = rateios.get(colaborador.CHAPA, {})
        return {
            "nome": _texto(colaborador.NOME),
            "funcao": _texto(colaborador.FUNÇÃO),
            "secao": _texto(colaborador.SEÇÃO_TRATADA or colaborador.SEÇÃO),
            "tipo_ccusto": _texto(colaborador.TIPO_CCUSTO),
            "rateio": " / ".join(item.get("rateios", [])),
            "grpccusto": " / ".join(item.get("grupos", [])),
            "situacao": _texto(colaborador.SITUAÇÃO),
            "admissao": _data_iso(colaborador.ADMISSÃO),
        }

    linhas = {}

    def linha(colaborador):
        if colaborador.CHAPA not in linhas:
            linhas[colaborador.CHAPA] = {
                "chapa": colaborador.CHAPA,
                "grupo": "Sem vínculo",
                "bruto": {},
            }
        return linhas[colaborador.CHAPA]

    def preencher(alvo, valores, sobrescreve=True):
        for chave, valor in valores.items():
            if valor in ("", None):
                continue
            if sobrescreve or not alvo.get(chave):
                alvo[chave] = valor

    # ---------- Colaboradores (o cadastro inteiro)
    for colaborador in colaboradores.values():
        alvo = linha(colaborador)
        preencher(alvo, cadastro(colaborador))
        preencher(alvo, {"tipo_funcao": _texto(colaborador.TIPO_FUNÇÃO)})
        if colaborador.AFASTADO:
            # só a marca; o motivo (justificativa, data, tipo) não sai daqui
            alvo["fora_operacao"] = MARCA_FORA_DE_OPERACAO
        alvo["bruto"][ABA_COLABORADORES] = {
            "CHAPA": colaborador.CHAPA,
            "NOME": _texto(colaborador.NOME),
            "FUNÇÃO": _texto(colaborador.FUNÇÃO),
            "TIPO_FUNÇÃO": _texto(colaborador.TIPO_FUNÇÃO),
            "SEÇÃO": _texto(colaborador.SEÇÃO_TRATADA or colaborador.SEÇÃO),
            "SITUAÇÃO": _texto(colaborador.SITUAÇÃO),
            "ADMISSÃO": _data_iso(colaborador.ADMISSÃO),
        }

    # ---------- Não alocados: direto sem vaga
    chapas_alocadas = set()
    membros = (
        session.query(MembroEquipe)
        .options(joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe))
        .all()
    )
    for membro in membros:
        chapas_alocadas.add(membro.CHAPA)

    for colaborador in colaboradores.values():
        if (
            (colaborador.TIPO_FUNÇÃO or "").upper() == "DIRETO"
            and colaborador.CHAPA not in chapas_alocadas
        ):
            alvo = linha(colaborador)
            alvo["grupo"] = "Não alocado"
            preencher(alvo, {"base": base_da_secao(colaborador.SEÇÃO)["codigo"]})

    # ---------- Indiretos (alocados na tela de Indiretos)
    alocacoes = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
    for alocacao in alocacoes.values():
        colaborador = colaboradores.get(alocacao.CHAPA)
        if not colaborador:
            continue
        alvo = linha(colaborador)
        alvo["grupo"] = "Indireto"
        topo = topo_do_setor(alocacoes, alocacao.CHAPA)
        responsavel = colaboradores.get(topo)
        imediato = colaboradores.get(alocacao.RESPONSAVEL_CHAPA)
        preencher(alvo, {
            "base": _texto(alocacao.BASE),
            "setor": _texto(alocacao.SETOR),
            "subsetor": subsetor_efetivo(alocacoes, alocacao.CHAPA) or "GERAL",
            "funcao_setor": _texto(alocacao.FUNCAO) or _texto(colaborador.FUNÇÃO),
            "chapa_responsavel": topo,
            "responsavel": _texto(responsavel.NOME) if responsavel else "",
            "chapa_chefe": _texto(alocacao.RESPONSAVEL_CHAPA),
            "chefe_imediato": _texto(imediato.NOME) if imediato else "",
            "alocado_por": _texto(alocacao.ALOCADO_POR),
            "alocado_em": alocacao.ALOCADO_EM.strftime("%d/%m/%Y %H:%M") if alocacao.ALOCADO_EM else "",
        })
        alvo["bruto"][ABA_INDIRETOS] = {
            "CHAPA": colaborador.CHAPA,
            "COLABORADOR": _texto(colaborador.NOME),
            "SETOR": _texto(alocacao.SETOR),
            "SUBSETOR": alvo.get("subsetor", ""),
            "BASE": _texto(alocacao.BASE),
        }

    # ---------- Alocados (ocupam vaga de equipe): vencem as outras abas
    for membro in membros:
        colaborador = colaboradores.get(membro.CHAPA)
        composicao = membro.composicao
        equipe = composicao.equipe if composicao else None
        if not colaborador or not composicao or not equipe:
            continue
        alvo = linha(colaborador)
        alvo["grupo"] = "Alocado"
        vaga = "EXTRA" if (eh_extra(composicao) or equipe.EXTRA) else "PADRÃO"
        preencher(alvo, {
            "base": _texto(equipe.BASE),
            "equipe": _texto(equipe.PREFIXO),
            "tipo_equipe": tipo_equipe_da_vaga(composicao),
            "funcao_vaga": _texto(composicao.FUNÇÃO_ER),
            "vaga": vaga,
            "setor": _texto(composicao.SETOR),
            "supervisor": _texto(composicao.SUPERVISOR),
            "coordenador": _texto(composicao.COORDENADOR),
        })
        alvo["bruto"][ABA_ALOCADOS] = {
            "BASE": _texto(equipe.BASE),
            "EQUIPE": _texto(equipe.PREFIXO),
            "TIPO EQUIPE": tipo_equipe_da_vaga(composicao),
            "FUNÇÃO DA VAGA": _texto(composicao.FUNÇÃO_ER),
            "VAGA": vaga,
            "SETOR": _texto(composicao.SETOR),
            "SUPERVISOR": _texto(composicao.SUPERVISOR),
            "COORDENADOR": _texto(composicao.COORDENADOR),
            "CHAPA": colaborador.CHAPA,
            "COLABORADOR": _texto(colaborador.NOME),
        }

    return sorted(linhas.values(), key=lambda item: item["chapa"])


@bp.route("/api/integracao/base-resumo", methods=["GET"])
def base_resumo():
    """O que a planilha base-resumo traz, em JSON. Só leitura; exige a chave da
    integração (ver o topo deste arquivo)."""
    if not os.getenv("INTEGRACAO_TOKEN"):
        return jsonify({"erro": "Integração não configurada."}), 503

    if not chave_confere(_chave_da_requisicao()):
        return jsonify({"erro": "Chave da integração inválida."}), 401

    session = SessionLocal()
    try:
        linhas = montar_linhas(session)
        resposta = jsonify({
            "gerado_em": datetime.now(timezone.utc).isoformat(),
            "total": len(linhas),
            "linhas": linhas,
        })
        resposta.headers["Cache-Control"] = "no-store"
        return resposta
    except Exception as erro:
        print(f"[ERRO] integracao.base_resumo: {erro}")
        return jsonify({"erro": "Não foi possível montar a base."}), 500
    finally:
        session.close()
