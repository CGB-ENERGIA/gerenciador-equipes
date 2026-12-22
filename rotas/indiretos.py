"""Alocação do pessoal INDIRETO (página "Indiretos").

Cada indireto fica num SETOR, numa BASE (que quem aloca escolhe,
independente do cadastro) e sob um RESPONSÁVEL — por pessoa, então no mesmo
setor e base pode haver mais de um. Tabela alocacoes_indiretos
(migrations/018), uma linha por indireto.

Vagas (BID, migrations/025): o previsto de cada setor, uma linha por vaga
(SETOR + FUNÇÃO). A pessoa alocada ocupa uma vaga do setor dela (VAGA_ID),
mesmo com outra função real; sem vaga, é EXTRA. Sem setor = livre.

Rotas num Blueprint próprio para não engordar as outras rotas. Todos que veem
equipes consultam a página (GET /api/indiretos); alterar — alocar, mover,
trocar responsável, planilha — continua só com o Administrador
(auth.exige_administrador).

A planilha é uma só, no formato do BID da área (previsto à esquerda, real à
direita): segue o padrão das outras (baixar -> preencher -> prévia ->
aplicar) e, como a de usuários, NUNCA tira ninguém do setor: quem não
aparece nela continua onde está (para tirar, use a tela). Já o BID de cada
setor que aparece fica exatamente com as vagas da planilha.
"""

import io
import re
from datetime import datetime, timezone

import pandas as pd
from flask import Blueprint, jsonify, request, send_file
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

import auth
from nucleo import planilhas_estilo as estilo
from database.database import SessionLocal
from database.models import (
    AlocacaoIndireto,
    Colaborador,
    ComposicaoEquipe,
    SetorGerencia,
    VagaIndireto,
)
from nucleo.comum import base_da_secao, id_da_vaga

bp = Blueprint("indiretos", __name__)

TIPO_INDIRETO = "INDIRETO"
# os gerentes: as bases deles dizem quais setores aparecem abaixo de cada um
# no organograma geral, sem mudar o responsável de ninguém
SETOR_GERENCIA = "GERÊNCIA"
# gerente sem base definida: a coluna BASE é obrigatória, e esta não é uma
# base de verdade (não aparece entre as opções)
BASE_GERENCIA = "GERAL"
BASES_PADRAO = ("BCB", "BDC", "ITM", "PDS", "PDT", "STI", "SPOT STI")

ABA_ALOCACAO = "Alocação"
COL_SETOR = "SETOR"
COL_BASE = "BASE"
COL_RESPONSAVEL = "CHAPA RESPONSÁVEL"
COL_INDIRETO = "CHAPA INDIRETO"
# A planilha é preenchida pelo NOME (a chapa vem por fórmula). O RESPONSÁVEL é
# sempre o topo do setor (por base, quando o setor tem responsável por base);
# o CHEFE IMEDIATO é quem fica logo acima na árvore do organograma e, em
# branco, vale o próprio responsável.
COL_NOME_INDIRETO = "NOME INDIRETO"
COL_NOME_RESPONSAVEL = "NOME RESPONSÁVEL"
COL_IMEDIATO = "CHAPA CHEFE IMEDIATO"
COL_NOME_IMEDIATO = "NOME CHEFE IMEDIATO"
SENTINELAS_DE_FORMULA = {"NOME NÃO ENCONTRADO", "CHAPA NÃO ENCONTRADA"}
COL_OBSERVACAO = "OBSERVAÇÃO"
COL_SUBSETOR = "SUBSETOR"
# gerente do SETOR (quem está acima dele no organograma geral): coluna opcional,
# no fim da planilha. Planilha sem ela não mexe nos gerentes de ninguém
COL_NOME_GERENTE = "NOME GERENTE"
COL_GERENTE = "CHAPA GERENTE"
# função prevista da vaga (BID). Coluna opcional: planilha sem ela não mexe
# no BID de ninguém
COL_FUNCAO_BID = "FUNÇÃO (BID)"
COLUNAS_OBRIGATORIAS = (COL_SETOR, COL_BASE)
# como o BID da área: o previsto (setor e função do BID) e depois o real
# (nomes e a chapa em fórmula, para conferir)
COLUNAS_PLANILHA = (
    COL_SETOR, COL_FUNCAO_BID,
    COL_NOME_INDIRETO, COL_INDIRETO, "FUNÇÃO INDIRETO",
    COL_BASE,
    COL_NOME_RESPONSAVEL, COL_RESPONSAVEL,
    COL_NOME_IMEDIATO, COL_IMEDIATO,
    COL_OBSERVACAO, COL_SUBSETOR,
    COL_NOME_GERENTE, COL_GERENTE,
)
LINHAS_EXTRAS_PLANILHA = 600


# ============================================================
# NORMALIZAÇÃO
# ============================================================

def texto_padrao(valor):
    """Maiúsculas, sem espaço sobrando — setor e base são comparados assim
    (mesma ideia de funcao_da_vaga em nucleo/comum.py)."""
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return ""
    return " ".join(str(valor).split()).upper()


def chapa_da_celula(valor):
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    chapa = str(valor).strip()
    if re.fullmatch(r"\d+\.0", chapa):
        chapa = chapa[:-2]
    return chapa


def texto_livre(valor):
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return None
    texto = str(valor).strip()
    return texto or None


def base_do_cadastro(colaborador):
    return base_da_secao(colaborador.SEÇÃO)["codigo"] or ""


def quem_esta_logado():
    return (auth.usuario_logado() or {}).get("usuario")


# ============================================================
# LEITURA
# ============================================================

def descrever_pessoa(colaborador, alocacao):
    return {
        "chapa": colaborador.CHAPA,
        "nome": colaborador.NOME or "",
        "funcao": colaborador.FUNÇÃO or "",
        "base_cadastro": base_do_cadastro(colaborador),
        "afastado": bool(colaborador.AFASTADO),
        "alocacao": None if not alocacao else {
            "setor": alocacao.SETOR,
            "base": alocacao.BASE,
            "responsavel_chapa": alocacao.RESPONSAVEL_CHAPA,
            "observacao": (
                (alocacao.OBSERVACAO or "")
                if auth.pode_ver_observacao(auth.usuario_logado()) else ""
            ),
            "funcao": alocacao.FUNCAO or "",
            "assessoria": bool(alocacao.ASSESSORIA),
            "subsetor": alocacao.SUBSETOR or "",
            "bases_responsavel": bases_da_coluna(alocacao.BASES_RESPONSAVEL),
            "abaixo_de_funcao": alocacao.ABAIXO_DE_FUNCAO or "",
            "vaga_id": alocacao.VAGA_ID,
            "alocado_por": alocacao.ALOCADO_POR or "",
            "alocado_em": alocacao.ALOCADO_EM.isoformat() if alocacao.ALOCADO_EM else "",
        },
    }


def subsetor_efetivo(alocacoes, chapa):
    """Subsetor da pessoa; sem um próprio, herda o do bloco abaixo do qual
    está pendurada (ABAIXO_DE_FUNCAO = "CARGO|SUBSETOR") ou, senão, o do
    chefe (e assim por diante na cadeia, dentro do mesmo setor).
    "" = setor geral. alocacoes: {chapa: AlocacaoIndireto}."""
    atual = alocacoes.get(chapa)
    setor = atual.SETOR if atual else None
    vistos = set()
    while atual and atual.CHAPA not in vistos:
        if atual.SUBSETOR:
            return atual.SUBSETOR
        _, _, do_bloco = (atual.ABAIXO_DE_FUNCAO or "").partition("|")
        if do_bloco:
            return do_bloco
        vistos.add(atual.CHAPA)
        chefe = alocacoes.get(atual.RESPONSAVEL_CHAPA)
        if not chefe or chefe.SETOR != setor:
            return ""
        atual = chefe
    return ""


def topo_do_setor(alocacoes, chapa):
    """Chapa do RESPONSÁVEL da pessoa: o topo do setor dela, e não o chefe
    imediato. alocacoes: {chapa: AlocacaoIndireto}. É o mesmo "topo da cadeia"
    que a tela de Indiretos usa para agrupar o setor.

    Sobe a cadeia de chefes enquanto o chefe estiver alocado no mesmo setor e
    responder a outra pessoa; o último da cadeia é o topo, mesmo que ele não
    esteja alocado em lugar nenhum (o responsável do setor pode estar só no
    cadastro). "Responsável por base" (BASES_RESPONSAVEL) NÃO interrompe a
    subida: quem responde por uma base continua sendo chefe imediato, e o
    responsável é sempre o topo do organograma. A posição no organograma e o
    subsetor não entram nisso."""
    atual = alocacoes.get(chapa)
    if not atual:
        return ""
    topo = atual.RESPONSAVEL_CHAPA or chapa
    vistos = {chapa}
    while topo and topo not in vistos:
        vistos.add(topo)
        chefe = alocacoes.get(topo)
        if chefe is None:
            break
        acima = chefe.RESPONSAVEL_CHAPA
        if chefe.SETOR != atual.SETOR or not acima or acima == topo:
            break
        topo = acima
    return topo or chapa


def bases_da_coluna(valor):
    return [b for b in (valor or "").split(",") if b]


def funcoes_do_cadastro(colaboradores):
    """Funções que já existem no cadastro — as únicas que a página deixa
    escolher para um indireto, para manter o padrão dos nomes."""
    return sorted(
        {(c.FUNÇÃO or "").strip() for c in colaboradores} - {""},
        key=str.casefold,
    )


def setores_de_indiretos(session):
    """Os setores da tela de Indiretos (ADMINISTRATIVO, FROTA...), para o
    Administrador escolher o setor de indiretos de uma conta. Vem do que
    existe nas alocações, nas vagas e na gerência; GERÊNCIA e o setor vazio
    (livre) não são setor de ninguém."""
    setores = set()
    for modelo in (AlocacaoIndireto, VagaIndireto, SetorGerencia):
        setores.update(valor for (valor,) in session.query(modelo.SETOR).distinct())
    return sorted(s for s in setores if s and s != SETOR_GERENCIA)


@bp.route("/api/indiretos", methods=["GET"])
@auth.exige_permissao(auth.VER_INDIRETOS)
def obter_indiretos():
    """Tudo que a página precisa: os indiretos (com a alocação de cada um),
    quem pode ser responsável (o cadastro inteiro, para pesquisar por nome ou
    chapa) e as bases."""
    session = SessionLocal()
    try:
        alocacoes = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
        colaboradores = session.query(Colaborador).order_by(Colaborador.NOME).all()

        usuario = auth.usuario_logado()
        operacao = setores_da_operacao(session)

        def no_escopo(setor, base):
            return auth.indireto_no_escopo(usuario, setor, base, SETOR_GERENCIA, operacao)

        pessoas = [
            descrever_pessoa(c, alocacoes.get(c.CHAPA))
            for c in colaboradores
            if (c.TIPO_FUNÇÃO or "").upper() == TIPO_INDIRETO
            and (
                c.CHAPA not in alocacoes
                or no_escopo(alocacoes[c.CHAPA].SETOR, alocacoes[c.CHAPA].BASE)
            )
        ]
        responsaveis = [
            {"chapa": c.CHAPA, "nome": c.NOME or "", "funcao": c.FUNÇÃO or ""}
            for c in colaboradores
        ]
        bases = list(BASES_PADRAO) + sorted(
            {a.BASE for a in alocacoes.values()} - set(BASES_PADRAO) - {BASE_GERENCIA}
        )
        setores_permitidos = auth.setores_de_indiretos_do_usuario(
            auth.usuario_logado(), setores_da_operacao(session)
        )
        return jsonify({
            # onde esta conta aloca e remove: todos (Administrador) ou uma lista
            "pode_alterar": {
                "todos": setores_permitidos is None,
                "setores": sorted(setores_permitidos or []),
            },
            "pessoas": pessoas,
            "responsaveis": responsaveis,
            "bases": bases,
            "funcoes": funcoes_do_cadastro(colaboradores),
            "setores_gerencia": [
                {
                    "setor": v.SETOR,
                    "responsavel_chapa": v.RESPONSAVEL_CHAPA or "",
                    "gerente_chapa": v.GERENTE_CHAPA,
                    "apoio": bool(v.APOIO),
                }
                for v in session.query(SetorGerencia).all()
            ],
            # quem ocupa cada vaga vem em pessoas[].alocacao.vaga_id
            "vagas": [
                {
                    "id": v.id, "setor": v.SETOR, "funcao": v.FUNCAO, "ordem": v.ORDEM,
                    "base": v.BASE or "", "responsavel_chapa": v.RESPONSAVEL_CHAPA or "",
                }
                for v in session.query(VagaIndireto)
                .order_by(VagaIndireto.SETOR, VagaIndireto.ORDEM, VagaIndireto.id)
                .all()
                if no_escopo(v.SETOR, v.BASE)
            ],
        })
    except Exception as erro:
        print(f"[ERRO] obter_indiretos: {erro}")
        return jsonify({"erro": "Não foi possível carregar os indiretos."}), 500
    finally:
        session.close()


# ============================================================
# AÇÕES DA TELA
# ============================================================

def _corpo():
    dados = request.get_json(silent=True)
    return dados if isinstance(dados, dict) else {}


def problema_da_base(setor, base):
    """Base digitada errado viraria uma base nova sem ninguém perceber. Só as
    siglas conhecidas valem; GERAL só na Gerência (gerente sem base)."""
    if base in BASES_PADRAO or (setor == SETOR_GERENCIA and base == BASE_GERENCIA):
        return None
    return f"BASE '{base}' não existe. Use uma destas: {', '.join(BASES_PADRAO)}."


def _colaborador(session, chapa):
    return session.query(Colaborador).filter(Colaborador.CHAPA == chapa).first()


class FuncaoInvalida(ValueError):
    pass


def funcao_para_gravar(session, pessoa, funcao):
    """Valida a função escolhida na página e devolve o que vai para
    AlocacaoIndireto.FUNCAO: None quando vazia ou igual à do cadastro (não
    precisa guardar); erro se não existir no cadastro."""
    funcao = str(funcao or "").strip()
    if not funcao or funcao == (pessoa.FUNÇÃO or "").strip():
        return None
    if not session.query(Colaborador.id).filter(Colaborador.FUNÇÃO == funcao).first():
        raise FuncaoInvalida("Escolha uma função que já existe no cadastro.")
    return funcao


class VagaInvalida(ValueError):
    pass


def vaga_para_gravar(session, chapa, setor, vaga_id):
    """Vaga escolhida na página para a pessoa: precisa ser do setor dela e
    estar livre (ou já ser dela). Vazio = sem vaga (EXTRA)."""
    if vaga_id in (None, ""):
        return None
    numero = id_da_vaga(vaga_id)
    vaga = session.get(VagaIndireto, numero) if numero else None
    if not vaga or vaga.SETOR != setor:
        raise VagaInvalida("Essa vaga não é do setor escolhido.")
    ocupante = (
        session.query(AlocacaoIndireto)
        .filter(AlocacaoIndireto.VAGA_ID == vaga.id, AlocacaoIndireto.CHAPA != chapa)
        .first()
    )
    if ocupante:
        outro = _colaborador(session, ocupante.CHAPA)
        raise VagaInvalida(f"Essa vaga já está ocupada por {outro.NOME if outro else ocupante.CHAPA}.")
    return vaga.id


def vaga_no_setor(session, vaga_id, setor):
    """A vaga que a pessoa já ocupava continua dela só se for do setor."""
    vaga = session.get(VagaIndireto, vaga_id) if vaga_id else None
    return vaga.id if vaga and vaga.SETOR == setor else None


def setores_da_operacao(session):
    """Setores que existem nas vagas das equipes (GOMAN, GSTC...): o mesmo setor
    vale nos Indiretos (ver auth.setores_de_indiretos_do_usuario)."""
    return {
        str(valor).strip().upper()
        for (valor,) in session.query(ComposicaoEquipe.SETOR).distinct()
        if valor and str(valor).strip()
    }


def erro_de_setor(setor, base=None):
    """Resposta 403 quando a conta nao pode mexer neste setor e base (o escopo
    dela, ver auth.indireto_no_escopo), ou None."""
    usuario = auth.usuario_logado()
    if (usuario or {}).get("ignora_vinculos"):
        return None
    session = SessionLocal()
    try:
        operacao = setores_da_operacao(session)
    finally:
        session.close()
    if auth.pode_alterar_setor_de_indiretos(usuario, setor, SETOR_GERENCIA, operacao, base=base):
        return None
    return jsonify({
        "erro": "Seu acesso não permite alterar indiretos neste setor e base."
    }), 403


@bp.route("/api/indiretos/alocar", methods=["POST"])
@auth.exige_permissao(auth.VER_INDIRETOS)
def alocar_indireto():
    """Aloca, move ou edita: grava setor, base, responsável e — se vierem —
    observação e função do indireto."""
    dados = _corpo()
    chapa = chapa_da_celula(dados.get("chapa"))
    setor = texto_padrao(dados.get("setor"))
    base = texto_padrao(dados.get("base"))
    responsavel = chapa_da_celula(dados.get("responsavel_chapa"))
    observacao = texto_livre(dados.get("observacao"))

    # gerente: sem base e sem responsável, fica acima de todos
    if setor == SETOR_GERENCIA:
        base = base or BASE_GERENCIA
        responsavel = responsavel or chapa

    if not (chapa and setor and base and responsavel):
        return jsonify({"erro": "Informe indireto, setor, base e responsável."}), 400
    # o setor de destino e o que vale; quem ja esta em outro setor pode ser
    # trazido para o seu (mesma regra de vaga de destino da operacao)
    if erro := erro_de_setor(setor, base):
        return erro
    problema_base = problema_da_base(setor, base)
    if problema_base:
        return jsonify({"erro": problema_base}), 400

    session = SessionLocal()
    try:
        pessoa = _colaborador(session, chapa)
        if not pessoa or (pessoa.TIPO_FUNÇÃO or "").upper() != TIPO_INDIRETO:
            return jsonify({"erro": "Indireto não encontrado no cadastro."}), 404
        if not _colaborador(session, responsavel):
            return jsonify({"erro": "Responsável não encontrado no cadastro."}), 404
        try:
            funcao = (
                funcao_para_gravar(session, pessoa, dados.get("funcao"))
                if "funcao" in dados else None
            )
        except FuncaoInvalida as erro:
            return jsonify({"erro": str(erro)}), 400
        try:
            validar_cadeia(responsaveis_de_hoje(session), {chapa: responsavel}, aceita_topo=True)
        except OrganogramaInvalido as erro:
            return jsonify({"erro": str(erro)}), 400

        alocacao = session.query(AlocacaoIndireto).filter(AlocacaoIndireto.CHAPA == chapa).first()
        try:
            vaga = (
                vaga_para_gravar(session, chapa, setor, dados.get("vaga_id"))
                if "vaga_id" in dados
                else vaga_no_setor(session, alocacao.VAGA_ID if alocacao else None, setor)
            )
        except VagaInvalida as erro:
            return jsonify({"erro": str(erro)}), 400
        if not alocacao:
            alocacao = AlocacaoIndireto(CHAPA=chapa)
            session.add(alocacao)
        alocacao.VAGA_ID = vaga
        # outro responsável: deixa de ser assessoria do anterior e de ficar
        # abaixo de um bloco da equipe dele
        if alocacao.RESPONSAVEL_CHAPA != responsavel:
            alocacao.ASSESSORIA = False
            alocacao.ABAIXO_DE_FUNCAO = None
        # outro setor: as bases pelas quais respondia eram do setor anterior
        if alocacao.SETOR and alocacao.SETOR != setor:
            alocacao.BASES_RESPONSAVEL = None
        alocacao.SETOR = setor
        alocacao.BASE = base
        alocacao.RESPONSAVEL_CHAPA = responsavel
        if "observacao" in dados:
            alocacao.OBSERVACAO = observacao
        if "subsetor" in dados:
            alocacao.SUBSETOR = texto_padrao(dados.get("subsetor")) or None
        if "funcao" in dados:
            alocacao.FUNCAO = funcao
        alocacao.ALOCADO_POR = quem_esta_logado()
        alocacao.ALOCADO_EM = datetime.now(timezone.utc)
        session.commit()
        return jsonify({"sucesso": True})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] alocar_indireto: {erro}")
        return jsonify({"erro": "Não foi possível alocar o indireto."}), 500
    finally:
        session.close()


@bp.route("/api/indiretos/responsavel", methods=["POST"])
@auth.exige_administrador
def trocar_responsavel_indiretos():
    """Troca o responsável de um ou mais indiretos de uma vez (o grupo de um
    responsável dentro de uma seção, por exemplo)."""
    dados = _corpo()
    chapas = [chapa_da_celula(c) for c in (dados.get("chapas") or []) if chapa_da_celula(c)]
    responsavel = chapa_da_celula(dados.get("responsavel_chapa"))
    if not chapas or not responsavel:
        return jsonify({"erro": "Informe as pessoas e o novo responsável."}), 400

    session = SessionLocal()
    try:
        if not _colaborador(session, responsavel):
            return jsonify({"erro": "Responsável não encontrado no cadastro."}), 404
        try:
            validar_cadeia(
                responsaveis_de_hoje(session), {c: responsavel for c in chapas}, aceita_topo=True
            )
        except OrganogramaInvalido as erro:
            return jsonify({"erro": str(erro)}), 400
        alteradas = (
            session.query(AlocacaoIndireto)
            .filter(AlocacaoIndireto.CHAPA.in_(chapas))
            .update(
                {
                    AlocacaoIndireto.RESPONSAVEL_CHAPA: responsavel,
                    AlocacaoIndireto.ASSESSORIA: False,
                    AlocacaoIndireto.ABAIXO_DE_FUNCAO: None,
                    AlocacaoIndireto.ALOCADO_POR: quem_esta_logado(),
                    AlocacaoIndireto.ALOCADO_EM: datetime.now(timezone.utc),
                },
                synchronize_session=False,
            )
        )
        session.commit()
        return jsonify({"sucesso": True, "alteradas": alteradas})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] trocar_responsavel_indiretos: {erro}")
        return jsonify({"erro": "Não foi possível trocar o responsável."}), 500
    finally:
        session.close()


# ============================================================
# ORGANOGRAMA (arrastar pessoas)
# ============================================================

class OrganogramaInvalido(ValueError):
    pass


def responsaveis_de_hoje(session):
    return dict(session.query(AlocacaoIndireto.CHAPA, AlocacaoIndireto.RESPONSAVEL_CHAPA).all())


def validar_cadeia(responsavel_de, mudancas, aceita_topo=False):
    """responsavel_de: {chapa: responsavel_chapa} de hoje. Aplica as
    mudanças {chapa: novo_responsavel} e recusa se a cadeia fechar um ciclo
    (A responde a B que, subindo, responde a A).

    Responder a si mesmo é como o topo de um setor fica gravado: o formulário
    e a planilha aceitam (aceita_topo). Arrastar alguém para si mesmo, não."""
    final = {**responsavel_de, **mudancas}
    for chapa in mudancas:
        if final.get(chapa) == chapa:
            if aceita_topo:
                continue
            raise OrganogramaInvalido("Ninguém pode responder a si mesmo.")
        vistos = {chapa}
        acima = final.get(chapa)
        while acima:
            if acima in vistos:
                raise OrganogramaInvalido(
                    "Esse movimento faria a cadeia de responsáveis voltar para a mesma pessoa."
                )
            vistos.add(acima)
            proximo = final.get(acima)
            acima = proximo if proximo != acima else None


@bp.route("/api/indiretos/organograma", methods=["POST"])
@auth.exige_administrador
def mover_no_organograma():
    """Arrastar no organograma: para cada pessoa, a quem ela responde (o mesmo
    responsável dos cartões), se é assessoria dele e, opcionalmente, abaixo
    de qual bloco de função da equipe dele aparece. Tudo ou nada."""
    mudancas = _corpo().get("mudancas")
    if not isinstance(mudancas, list) or not mudancas:
        return jsonify({"erro": "Nenhuma mudança enviada."}), 400

    session = SessionLocal()
    try:
        alocacoes = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
        novos = {}
        for mudanca in mudancas:
            mudanca = mudanca if isinstance(mudanca, dict) else {}
            chapa = chapa_da_celula(mudanca.get("chapa"))
            responsavel = chapa_da_celula(mudanca.get("responsavel_chapa"))
            if chapa not in alocacoes:
                return jsonify({"erro": f"Indireto {chapa} não está alocado."}), 404
            if not responsavel or not _colaborador(session, responsavel):
                return jsonify({"erro": "Responsável não encontrado no cadastro."}), 404
            abaixo = str(mudanca.get("abaixo_de_funcao") or "").strip() or None
            novos[chapa] = (responsavel, bool(mudanca.get("assessoria")), abaixo)

        try:
            validar_cadeia(
                {c: a.RESPONSAVEL_CHAPA for c, a in alocacoes.items() if a.RESPONSAVEL_CHAPA},
                {c: r for c, (r, _, _) in novos.items()},
            )
        except OrganogramaInvalido as erro:
            return jsonify({"erro": str(erro)}), 400

        for chapa, (responsavel, assessoria, abaixo) in novos.items():
            alocacao = alocacoes[chapa]
            alocacao.RESPONSAVEL_CHAPA = responsavel
            alocacao.ASSESSORIA = assessoria
            alocacao.ABAIXO_DE_FUNCAO = abaixo
            alocacao.ALOCADO_POR = quem_esta_logado()
            alocacao.ALOCADO_EM = datetime.now(timezone.utc)
        session.commit()
        return jsonify({"sucesso": True})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] mover_no_organograma: {erro}")
        return jsonify({"erro": "Não foi possível mover no organograma."}), 500
    finally:
        session.close()


def plano_bases_responsavel(alocacoes, chapa, bases):
    """Responsável por base. alocacoes: {chapa: AlocacaoIndireto}. Devolve
    (novos_responsaveis {chapa: responsavel}, bases_por_chapa {chapa: [bases]}).

    - base marcada: as pessoas do setor naquela base que respondiam ao chefe
      dele (ou a quem respondia pela base antes) passam a responder a ele, e
      a base sai de quem respondia por ela;
    - base desmarcada: quem daquela base respondia a ele volta para o chefe
      dele."""
    pessoa = alocacoes[chapa]
    setor = pessoa.SETOR
    chefe = pessoa.RESPONSAVEL_CHAPA if pessoa.RESPONSAVEL_CHAPA != chapa else None
    antigas = set(bases_da_coluna(pessoa.BASES_RESPONSAVEL))
    novas = set(bases)
    do_setor = [a for a in alocacoes.values() if a.SETOR == setor]

    responsaveis = {}
    bases_por_chapa = {chapa: sorted(novas)}
    for base in novas - antigas:
        anteriores = {
            a.CHAPA for a in do_setor
            if a.CHAPA != chapa and base in bases_da_coluna(a.BASES_RESPONSAVEL)
        }
        for c in anteriores:
            restantes = [b for b in bases_da_coluna(alocacoes[c].BASES_RESPONSAVEL) if b != base]
            bases_por_chapa[c] = restantes
        if setor == SETOR_GERENCIA:
            continue
        para_mim = {chefe} | anteriores if chefe else anteriores
        for a in do_setor:
            if a.BASE == base and a.CHAPA not in (chapa, chefe) and a.RESPONSAVEL_CHAPA in para_mim:
                responsaveis[a.CHAPA] = chapa
    for base in antigas - novas:
        if not chefe or setor == SETOR_GERENCIA:
            continue
        for a in do_setor:
            if a.BASE == base and a.RESPONSAVEL_CHAPA == chapa:
                responsaveis[a.CHAPA] = chefe
    return responsaveis, bases_por_chapa


@bp.route("/api/indiretos/responsavel-base", methods=["POST"])
@auth.exige_administrador
def salvar_responsavel_base():
    """Marca as bases do setor pelas quais a pessoa responde (ver
    plano_bases_responsavel)."""
    dados = _corpo()
    chapa = chapa_da_celula(dados.get("chapa"))
    bases = sorted({texto_padrao(b) for b in (dados.get("bases") or []) if texto_padrao(b)})

    session = SessionLocal()
    try:
        alocacoes = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
        if chapa not in alocacoes:
            return jsonify({"erro": "Aloque a pessoa num setor antes de torná-la responsável por base."}), 404
        responsaveis, bases_por_chapa = plano_bases_responsavel(alocacoes, chapa, bases)
        try:
            validar_cadeia(
                {c: a.RESPONSAVEL_CHAPA for c, a in alocacoes.items() if a.RESPONSAVEL_CHAPA},
                responsaveis,
            )
        except OrganogramaInvalido as erro:
            return jsonify({"erro": str(erro)}), 400

        agora = datetime.now(timezone.utc)
        quem = quem_esta_logado()
        for c, responsavel in responsaveis.items():
            alocacoes[c].RESPONSAVEL_CHAPA = responsavel
            alocacoes[c].ASSESSORIA = False
            alocacoes[c].ABAIXO_DE_FUNCAO = None
            alocacoes[c].ALOCADO_POR, alocacoes[c].ALOCADO_EM = quem, agora
        for c, lista in bases_por_chapa.items():
            alocacoes[c].BASES_RESPONSAVEL = ",".join(lista) or None
        session.commit()
        return jsonify({"sucesso": True, "movidos": len(responsaveis)})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] salvar_responsavel_base: {erro}")
        return jsonify({"erro": "Não foi possível salvar o responsável pela base."}), 500
    finally:
        session.close()


@bp.route("/api/indiretos/setor-gerente", methods=["POST"])
@auth.exige_administrador
def ligar_setor_ao_gerente():
    """Arrastar um setor no organograma geral: o setor inteiro (todas as bases)
    fica abaixo do gerente ou, com apoio, ao lado da linha. Com "responsaveis",
    vale só para esses responsáveis do setor e quem está abaixo deles. Sem
    gerente: desfaz a ligação, e volta a seguir o resto do setor."""
    dados = _corpo()
    setor = texto_padrao(dados.get("setor"))
    gerente = chapa_da_celula(dados.get("gerente_chapa"))
    responsaveis = [chapa_da_celula(c) for c in (dados.get("responsaveis") or [])] or [""]
    if not setor:
        return jsonify({"erro": "Informe o setor."}), 400

    session = SessionLocal()
    try:
        if gerente:
            alocacao = session.query(AlocacaoIndireto).filter(AlocacaoIndireto.CHAPA == gerente).first()
            if not alocacao or alocacao.SETOR != SETOR_GERENCIA:
                return jsonify({"erro": "Essa pessoa não está na Gerência."}), 404
            # a equipe de quem já está na Gerência fica abaixo do nome dele:
            # para mudar de lugar, arraste a pessoa, e não a equipe
            na_gerencia = [
                r for r in responsaveis if r and (
                    (a := session.query(AlocacaoIndireto).filter(AlocacaoIndireto.CHAPA == r).first())
                    and a.SETOR == SETOR_GERENCIA
                )
            ]
            if na_gerencia:
                return jsonify({"erro": "Esse responsável está na Gerência: a equipe dele fica abaixo do nome dele. Para mudar de lugar, arraste a pessoa."}), 400
        for responsavel in responsaveis:
            ligacao = session.get(SetorGerencia, (setor, responsavel))
            if not gerente:
                if ligacao:
                    session.delete(ligacao)
                continue
            if not ligacao:
                ligacao = SetorGerencia(SETOR=setor, RESPONSAVEL_CHAPA=responsavel)
                session.add(ligacao)
            ligacao.GERENTE_CHAPA = gerente
            ligacao.APOIO = bool(dados.get("apoio"))
            ligacao.ALOCADO_POR = quem_esta_logado()
            ligacao.ALOCADO_EM = datetime.now(timezone.utc)
        session.commit()
        return jsonify({"sucesso": True})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] ligar_setor_ao_gerente: {erro}")
        return jsonify({"erro": "Não foi possível ligar o setor ao gerente."}), 500
    finally:
        session.close()


@bp.route("/api/indiretos/alocacao/<chapa>", methods=["DELETE"])
@auth.exige_permissao(auth.VER_INDIRETOS)
def remover_alocacao_indireto(chapa):
    session = SessionLocal()
    try:
        alocacao = (
            session.query(AlocacaoIndireto)
            .filter(AlocacaoIndireto.CHAPA == chapa_da_celula(chapa))
            .first()
        )
        if not alocacao:
            return jsonify({"erro": "Este indireto não está alocado."}), 404
        # quem remove precisa ser do setor onde a pessoa esta hoje
        if erro := erro_de_setor(alocacao.SETOR, alocacao.BASE):
            return erro
        removidas = (
            session.query(AlocacaoIndireto)
            .filter(AlocacaoIndireto.CHAPA == chapa_da_celula(chapa))
            .delete(synchronize_session=False)
        )
        session.commit()
        if not removidas:
            return jsonify({"erro": "Este indireto não está alocado."}), 404
        return jsonify({"sucesso": True})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] remover_alocacao_indireto: {erro}")
        return jsonify({"erro": "Não foi possível tirar do setor."}), 500
    finally:
        session.close()


# ============================================================
# PLANILHA: GERAR
# ============================================================

def linhas_da_planilha(session):
    """[(setor, função do BID, AlocacaoIndireto ou None)] como o BID da área:
    setor a setor, as vagas na ordem do BID (com quem ocupa ou vazias) e, no
    fim do setor, os extras com a função do BID em branco."""
    vagas = session.query(VagaIndireto).order_by(VagaIndireto.SETOR, VagaIndireto.ORDEM, VagaIndireto.id).all()
    ocupantes = _ocupantes(session, [v.id for v in vagas])
    alocacoes = (
        session.query(AlocacaoIndireto)
        .order_by(AlocacaoIndireto.SETOR, AlocacaoIndireto.BASE, AlocacaoIndireto.CHAPA)
        .all()
    )
    por_setor = {}
    for vaga in vagas:
        por_setor.setdefault(vaga.SETOR, []).append((vaga.SETOR, vaga.FUNCAO, ocupantes.get(vaga.id)))
    ocupadas = {a.CHAPA for a in ocupantes.values()}
    for alocacao in alocacoes:
        if alocacao.CHAPA not in ocupadas:
            por_setor.setdefault(alocacao.SETOR, []).append((alocacao.SETOR, "", alocacao))
    return [linha for setor in sorted(por_setor) for linha in por_setor[setor]]


def montar_planilha_indiretos(session):
    """Planilha única dos indiretos, no formato do BID: à esquerda o
    previsto (SETOR e FUNÇÃO (BID)), à direita o real (quem ocupa, base,
    responsável). Uma linha por vaga e os extras no fim de cada setor. Mais
    as abas de apoio (Indiretos, com quem falta; Colaboradores, para achar o
    responsável; Bases). As colunas de nome e função são fórmulas só para
    conferência."""
    colaboradores = session.query(Colaborador).order_by(Colaborador.NOME).all()
    linhas = linhas_da_planilha(session)
    indiretos = [c for c in colaboradores if (c.TIPO_FUNÇÃO or "").upper() == TIPO_INDIRETO]
    alocacoes = [a for _, _, a in linhas if a]
    bases = list(BASES_PADRAO) + sorted({a.BASE for a in alocacoes} - set(BASES_PADRAO))

    livro = Workbook()
    aba = livro.active
    aba.title = ABA_ALOCACAO
    for i, titulo in enumerate(COLUNAS_PLANILHA, start=1):
        aba.cell(row=1, column=i, value=titulo)

    # colunas: A SETOR | B FUNÇÃO (BID) | C NOME INDIRETO | D CHAPA INDIRETO |
    # E FUNÇÃO INDIRETO | F BASE | G NOME RESPONSÁVEL | H CHAPA RESPONSÁVEL |
    # I NOME CHEFE IMEDIATO | J CHAPA CHEFE IMEDIATO | K OBSERVAÇÃO | L SUBSETOR |
    # M NOME GERENTE | N CHAPA GERENTE
    # (nome e base preenchem; as chapas e a função vêm por fórmula)
    preencher = {1, 2, 3, 6, 7, 9, 11, 12, 13}
    ultima = len(linhas) + LINHAS_EXTRAS_PLANILHA + 1
    nomes = {c.CHAPA: c.NOME or "" for c in colaboradores}
    todas = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
    # gerente do setor inteiro (a ligação sem responsável específico)
    gerente_do_setor = {
        v.SETOR: v.GERENTE_CHAPA
        for v in session.query(SetorGerencia).all() if not v.RESPONSAVEL_CHAPA and not v.APOIO
    }

    def busca(celula, coluna):
        # nome (digitado) -> dado do cadastro, procurando na aba Colaboradores
        return (
            f'=IF({celula}="","",IFERROR(INDEX(Colaboradores!${coluna}:${coluna},'
            f'MATCH({celula}&"",Colaboradores!$B:$B,0)),"NOME NÃO ENCONTRADO"))'
        )

    for n, (setor, funcao_bid, alocacao) in enumerate(linhas, start=2):
        aba.cell(row=n, column=1, value=setor)
        aba.cell(row=n, column=2, value=funcao_bid)
        chapa_gerente = gerente_do_setor.get(setor)
        if chapa_gerente:
            aba.cell(row=n, column=13, value=nomes.get(chapa_gerente, chapa_gerente))
        if alocacao:
            topo = topo_do_setor(todas, alocacao.CHAPA)
            imediato = alocacao.RESPONSAVEL_CHAPA or ""
            aba.cell(row=n, column=3, value=nomes.get(alocacao.CHAPA, alocacao.CHAPA))
            aba.cell(row=n, column=6, value=alocacao.BASE)
            aba.cell(row=n, column=7, value=nomes.get(topo, topo))
            # em branco quando é o próprio responsável: vale o mesmo
            if imediato and imediato != topo:
                aba.cell(row=n, column=9, value=nomes.get(imediato, imediato))
            aba.cell(row=n, column=11, value=alocacao.OBSERVACAO or "")
            aba.cell(row=n, column=12, value=alocacao.SUBSETOR or "")
    # só o que veio do banco: as colunas de busca logo abaixo são fórmula de verdade
    estilo.gravar_formulas_como_texto(aba)

    for n in range(2, ultima + 1):
        for c in range(1, len(COLUNAS_PLANILHA) + 1):
            celula = aba.cell(row=n, column=c)
            celula.border = estilo.BORDA
            celula.font = Font(name=estilo.FONTE, size=10, color="0000FF" if c in preencher else "000000")
            celula.fill = estilo.FUNDO_PREENCHER if c in preencher else estilo.FUNDO_CONSULTA
        for c in (4, 8, 10, 14):
            aba.cell(row=n, column=c).number_format = "@"
        aba.cell(row=n, column=4, value=busca(f"C{n}", "A"))
        aba.cell(row=n, column=5, value=busca(f"C{n}", "C"))
        aba.cell(row=n, column=8, value=busca(f"G{n}", "A"))
        aba.cell(row=n, column=10, value=busca(f"I{n}", "A"))
        aba.cell(row=n, column=14, value=busca(f"M{n}", "A"))

    larguras = (24, 34, 34, 15, 30, 10, 34, 18, 34, 18, 28, 16, 34, 18)
    for c, (titulo, largura) in enumerate(zip(COLUNAS_PLANILHA, larguras), start=1):
        celula = aba.cell(row=1, column=c)
        celula.font, celula.fill, celula.border = estilo.FONTE_CABECALHO, estilo.FUNDO_CABECALHO, estilo.BORDA
        celula.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        celula.comment = Comment(
            "Preencha esta coluna." if c in preencher
            else "Automático: vem do nome pelo cadastro. Não digite aqui.",
            "Gerenciador de Equipes",
        )
        aba.column_dimensions[celula.column_letter].width = largura
    # BID (previsto) no azul do BID; o resto é o real
    for c in (1, 2):
        aba.cell(row=1, column=c).fill = PatternFill("solid", fgColor="2F5D8A")
    aba.row_dimensions[1].height = 30
    aba.freeze_panes = "D2"
    aba.auto_filter.ref = f"A1:L{ultima}"
    aba.sheet_properties.tabColor = estilo.BORDO

    lista_bases = DataValidation(
        type="list", formula1=f"=Bases!$A$2:$A${len(bases) + 1}", allow_blank=True,
        errorStyle="warning", errorTitle="Base fora da lista",
        error="Essa sigla não está na lista de bases. Confirme se está certa.",
    )
    aba.add_data_validation(lista_bases)
    lista_bases.add(f"F2:F{ultima}")

    # nomes: escolhe da lista do cadastro (ou digita)
    nomes_indiretos = DataValidation(
        type="list", formula1=f"=Indiretos!$B$2:$B${max(len(indiretos) + 1, 2)}", allow_blank=True,
        errorStyle="warning", errorTitle="Nome fora da lista",
        error="Esse nome não está entre os indiretos do cadastro. Confirme se está certo.",
    )
    nomes_pessoas = DataValidation(
        type="list", formula1=f"=Colaboradores!$B$2:$B${max(len(colaboradores) + 1, 2)}", allow_blank=True,
        errorStyle="warning", errorTitle="Nome fora da lista",
        error="Esse nome não está no cadastro. Confirme se está certo.",
    )
    aba.add_data_validation(nomes_indiretos)
    aba.add_data_validation(nomes_pessoas)
    nomes_indiretos.add(f"C2:C{ultima}")
    nomes_pessoas.add(f"G2:G{ultima}")
    nomes_pessoas.add(f"I2:I{ultima}")

    # vaga vazia (BID sem ninguém): azul. Extra (alguém sem BID, num setor
    # que tem BID): laranja. Como no BID da área.
    aba.conditional_formatting.add(
        f"A2:L{ultima}",
        FormulaRule(formula=['AND($A2<>"",$B2<>"",$C2="")'], fill=estilo.fundo_condicional("DCE6F0")),
    )
    aba.conditional_formatting.add(
        f"A2:L{ultima}",
        FormulaRule(
            formula=[f'AND($A2<>"",$B2="",$C2<>"",COUNTIFS($A$2:$A${ultima},$A2,$B$2:$B${ultima},"<>")>0)'],
            fill=estilo.fundo_condicional("FBE3C7"),
        ),
    )
    vermelho = estilo.fundo_condicional("FBE9E7")
    fonte_vermelha = Font(name=estilo.FONTE, size=10, bold=True, color="B3261E")
    for faixa, ref in ((f"D2:E{ultima}", "D2"), (f"H2:H{ultima}", "H2"), (f"J2:J{ultima}", "J2")):
        aba.conditional_formatting.add(
            faixa, FormulaRule(formula=[f'{ref}="NOME NÃO ENCONTRADO"'], fill=vermelho, font=fonte_vermelha)
        )
    aba.conditional_formatting.add(
        f"C2:C{ultima}",
        FormulaRule(
            formula=[f'AND(C2<>"",COUNTIF($C$2:$C${ultima},C2)>1)'],
            fill=estilo.fundo_condicional("FDF0CD"), font=estilo.FONTE_ALERTA,
        ),
    )

    # ---------- Indiretos (com quem já está na planilha)
    aba_ind = livro.create_sheet("Indiretos")
    cab = ["CHAPA", "NOME", "FUNÇÃO", "BASE (CADASTRO)", "SITUAÇÃO", "JÁ NA PLANILHA?"]
    for i, t in enumerate(cab, start=1):
        aba_ind.cell(row=1, column=i, value=t)
    for n, c in enumerate(indiretos, start=2):
        valores = [c.CHAPA, c.NOME or "", c.FUNÇÃO or "", base_do_cadastro(c), c.SITUAÇÃO or ""]
        for i, v in enumerate(valores, start=1):
            aba_ind.cell(row=n, column=i, value=v)
        aba_ind.cell(row=n, column=6, value=f'=IF(COUNTIF({ABA_ALOCACAO}!$C$2:$C${ultima},B{n}&"")>0,"SIM","FALTA")')
    estilo.estilizar_aba(aba_ind, consulta=True, colunas_com_formula=("JÁ NA PLANILHA?",))
    fim = max(len(indiretos) + 1, 2)
    aba_ind.conditional_formatting.add(f"F2:F{fim}", FormulaRule(
        formula=['F2="FALTA"'], fill=estilo.fundo_condicional("FDF0CD"), font=estilo.FONTE_ALERTA))
    aba_ind.conditional_formatting.add(f"F2:F{fim}", FormulaRule(
        formula=['F2="SIM"'], fill=estilo.fundo_condicional("E6F2EA"),
        font=Font(name=estilo.FONTE, size=10, bold=True, color="1B6B45")))
    aba_ind["H1"], aba_ind["H2"], aba_ind["H3"] = "Indiretos no cadastro", "Já na planilha", "Faltam"
    aba_ind["I1"] = f"=COUNTA(A2:A{fim})"
    aba_ind["I2"] = f'=COUNTIF(F2:F{fim},"SIM")'
    aba_ind["I3"] = "=I1-I2"
    for ref in ("H1", "H2", "H3"):
        aba_ind[ref].font = Font(name=estilo.FONTE, size=10, bold=True, color=estilo.BORDO)
    for ref in ("I1", "I2", "I3"):
        aba_ind[ref].font = Font(name=estilo.FONTE, size=10, bold=True)
    aba_ind.column_dimensions["H"].width = 22

    # ---------- Colaboradores (para achar o responsável) e Bases
    aba_col = livro.create_sheet("Colaboradores")
    for i, t in enumerate(["CHAPA", "NOME", "FUNÇÃO", "TIPO", "BASE (CADASTRO)", "SITUAÇÃO"], start=1):
        aba_col.cell(row=1, column=i, value=t)
    for n, c in enumerate(colaboradores, start=2):
        for i, v in enumerate([c.CHAPA, c.NOME or "", c.FUNÇÃO or "", c.TIPO_FUNÇÃO or "",
                               base_do_cadastro(c), c.SITUAÇÃO or ""], start=1):
            aba_col.cell(row=n, column=i, value=v)
    estilo.estilizar_aba(aba_col, consulta=True)

    aba_bases = livro.create_sheet("Bases")
    aba_bases.cell(row=1, column=1, value="BASE")
    for n, b in enumerate(bases, start=2):
        aba_bases.cell(row=n, column=1, value=b)
    estilo.estilizar_aba(aba_bases, consulta=True)

    estilo.adicionar_instrucoes(
        livro,
        "Planilha dos indiretos (BID e alocação)",
        [
            ("Para que serve", "Uma planilha só para o BID (as vagas previstas de cada setor) e para a alocação (quem ocupa, base e responsável). O arquivo já vem com tudo de hoje."),
            ("Como é organizada", "Como o BID da área: à esquerda o previsto (SETOR e FUNÇÃO (BID)), à direita o real (NOME INDIRETO, BASE, responsável e chefe imediato). Uma linha por vaga, na ordem do BID, e no fim de cada setor os extras."),
            ("Onde preencher", "Aba ALOCAÇÃO, nas colunas amarelas: SETOR, FUNÇÃO (BID), NOME INDIRETO, BASE, NOME RESPONSÁVEL, NOME CHEFE IMEDIATO (opcional), OBSERVAÇÃO (opcional) e SUBSETOR (opcional). Preencha pelo NOME (pode escolher na lista): as chapas se preenchem sozinhas."),
            ("RESPONSÁVEL", "É o topo do setor (quando o setor tem um responsável por base, o responsável daquela base). Não é o chefe imediato."),
            ("CHEFE IMEDIATO", "Quem fica logo acima da pessoa no organograma (ex.: a supervisora acima do analista, com a coordenadora no topo do setor). Em branco, o chefe imediato é o próprio responsável."),
            ("Vaga vazia", "SETOR e FUNÇÃO (BID) preenchidos e o resto em branco (fica azul)."),
            ("Extra", "Pessoa no setor sem vaga: FUNÇÃO (BID) em branco (fica laranja). Para pôr numa vaga, preencha a FUNÇÃO (BID) da linha dela ou leve a chapa para a linha de uma vaga vazia."),
            ("FUNÇÃO (BID)", "A função prevista para a vaga. Quem ocupa pode ter outra função real (ex.: vaga de SUPERVISOR OPERACIONAL ocupada por um SUPERVISOR DE CONSTRUÇÃO II). A ordem das linhas é a ordem do BID."),
            ("BID dos setores", "Cada setor que aparece na planilha fica exatamente com as vagas dela: linha a mais cria vaga, linha a menos apaga. Setor que não aparece fica como está."),
            ("Alocação", "Quem tem NOME INDIRETO precisa de SETOR, BASE e NOME RESPONSÁVEL. Cada indireto uma vez só (repetido fica laranja). Quem não estiver na planilha continua onde está; para tirar alguém do setor, use a tela."),
            ("Colunas automáticas", "CHAPA INDIRETO, FUNÇÃO INDIRETO, CHAPA RESPONSÁVEL e CHAPA CHEFE IMEDIATO (cinza) se preenchem pelo nome, só para conferir. \"NOME NÃO ENCONTRADO\" em vermelho = nome escrito diferente do cadastro."),
            ("BASE", "Escolha na lista. Você decide a base, independente da seção do cadastro da pessoa."),
            ("Antes de aplicar", "Envie o arquivo em Indiretos > Planilha: o sistema mostra uma prévia do que muda (pessoas e vagas) e só grava quando você confirmar."),
        ],
    )
    livro.active = 0
    return livro


@bp.route("/api/indiretos/planilha", methods=["GET"])
@auth.exige_administrador
def baixar_planilha_indiretos():
    session = SessionLocal()
    try:
        livro = montar_planilha_indiretos(session)
        buffer = io.BytesIO()
        livro.save(buffer)
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="alocacao-indiretos.xlsx",
        )
    except Exception as erro:
        print(f"[ERRO] baixar_planilha_indiretos: {erro}")
        return jsonify({"erro": "Não foi possível gerar a planilha."}), 500
    finally:
        session.close()


# ============================================================
# PLANILHA: ANALISAR / APLICAR
# ============================================================

def _ler_aba(arquivo, nome_aba=ABA_ALOCACAO, obrigatorias=COLUNAS_OBRIGATORIAS):
    """Aba pelo nome (o modelo antigo tinha Instruções primeiro); se não
    houver, a primeira aba que tenha as colunas."""
    try:
        abas = pd.read_excel(arquivo, sheet_name=None, dtype=object)
    except Exception as erro:
        raise ValueError(f"Não foi possível ler a planilha: {erro}")
    df = abas.get(nome_aba)
    if df is None:
        df = next(
            (d for d in abas.values() if set(obrigatorias) <= {str(c).strip() for c in d.columns}),
            None,
        )
    if df is None:
        raise ValueError(f"A planilha precisa da aba \"{nome_aba}\" com as colunas {', '.join(obrigatorias)}.")
    df.columns = [str(c).strip() for c in df.columns]
    faltando = [c for c in obrigatorias if c not in df.columns]
    if faltando:
        raise ValueError(f"A planilha precisa das colunas {', '.join(faltando)}.")
    return df


def _chave_do_nome(valor):
    return texto_padrao(valor)


def _pessoa_da_linha(linha, colunas, col_chapa, col_nome, colaboradores, por_nome, rotulo):
    """(chapa, erro) de uma pessoa da linha. A chapa digitada (ou a que a
    fórmula já calculou) vale; sem ela, o nome procura no cadastro. Vazio nas
    duas = ("", None)."""
    chapa = chapa_da_celula(linha.get(col_chapa)) if col_chapa in colunas else ""
    if chapa in SENTINELAS_DE_FORMULA:
        chapa = ""
    if chapa:
        return chapa, None
    nome = _chave_do_nome(linha.get(col_nome)) if col_nome in colunas else ""
    if not nome or nome in SENTINELAS_DE_FORMULA:
        return "", None
    achados = por_nome.get(nome, [])
    if not achados:
        return "", f"{rotulo}: o nome \"{nome}\" não está no cadastro."
    if len(achados) > 1:
        return "", f"{rotulo}: há mais de uma pessoa com o nome \"{nome}\"; use a chapa."
    return achados[0], None


def _analisar_gerentes_dos_setores(df, colunas, session, colaboradores, por_nome, atuais, mudancas, plano):
    """Gerente de cada setor pela planilha (colunas NOME GERENTE / CHAPA
    GERENTE, opcionais): o setor inteiro passa a ficar abaixo dele no
    organograma geral. Só entra no plano o que difere do que já está gravado;
    o gerente precisa estar na Gerência (hoje ou pela própria planilha)."""
    if not colunas & {COL_GERENTE, COL_NOME_GERENTE}:
        return
    setor_final = {c: a.SETOR for c, a in atuais.items()}
    setor_final.update({item["chapa"]: item["setor"] for item in mudancas})
    atuais_ligacoes = {
        v.SETOR: v.GERENTE_CHAPA
        for v in session.query(SetorGerencia).all() if not v.RESPONSAVEL_CHAPA
    }
    pedidos = {}
    for indice, linha in df.iterrows():
        numero = int(indice) + 2
        setor = texto_padrao(linha.get(COL_SETOR))
        gerente, problema = _pessoa_da_linha(
            linha, colunas, COL_GERENTE, COL_NOME_GERENTE, colaboradores, por_nome, "Gerente"
        )
        if problema:
            plano["erros"].append({"linha": numero, "chapa": "—", "erro": problema})
            continue
        if not setor or not gerente:
            continue
        if setor_final.get(gerente) != SETOR_GERENCIA:
            nome = colaboradores[gerente].NOME if gerente in colaboradores else gerente
            plano["erros"].append({
                "linha": numero, "chapa": gerente,
                "erro": f"Gerente: {nome} não está na Gerência. Aloque-o na Gerência antes.",
            })
            continue
        if pedidos.setdefault(setor, gerente) != gerente:
            plano["erros"].append({
                "linha": numero, "chapa": gerente,
                "erro": f"O setor {setor} aparece com mais de um gerente na planilha.",
            })
    for setor, gerente in sorted(pedidos.items()):
        if atuais_ligacoes.get(setor) == gerente:
            continue
        antigo = colaboradores.get(atuais_ligacoes.get(setor))
        plano["gerentes"].append({
            "setor": setor,
            "gerente_chapa": gerente,
            "gerente_nome": colaboradores[gerente].NOME if gerente in colaboradores else gerente,
            "antes": antigo.NOME if antigo else "",
        })


def analisar_planilha_indiretos(arquivo, session):
    """Monta o plano sem gravar nada: alocar (novos), mover (setor ou base
    mudou), atualizar (só responsável/observação/subsetor mudou), sem mudança e
    erros. Com a coluna FUNÇÃO (BID), também as vagas de cada setor da planilha
    em _vagas_por_setor {setor: [(linha, função, chapa)]}: linha só com setor e
    função = vaga vazia; pessoa sem função do BID = extra."""
    df = _ler_aba(arquivo)
    tem_bid = COL_FUNCAO_BID in df.columns
    colunas = set(df.columns)
    for rotulo, opcoes in (
        ("o indireto", (COL_INDIRETO, COL_NOME_INDIRETO)),
        ("o responsável", (COL_RESPONSAVEL, COL_NOME_RESPONSAVEL)),
    ):
        if not colunas & set(opcoes):
            raise ValueError(f"A planilha precisa de {' ou '.join(opcoes)} para dizer {rotulo}.")
    colaboradores = {c.CHAPA: c for c in session.query(Colaborador).all()}
    por_nome = {}
    for c in colaboradores.values():
        por_nome.setdefault(_chave_do_nome(c.NOME), []).append(c.CHAPA)
    atuais = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}

    plano = {"alocar": [], "mover": [], "atualizar": [], "gerentes": [], "sem_mudanca": 0, "erros": []}
    vagas_por_setor = {}
    if tem_bid:
        plano["_vagas_por_setor"] = vagas_por_setor
    vistos = {}

    for indice, linha in df.iterrows():
        numero = int(indice) + 2
        setor = texto_padrao(linha.get(COL_SETOR))
        base = texto_padrao(linha.get(COL_BASE))
        chapa, problema_indireto = _pessoa_da_linha(
            linha, colunas, COL_INDIRETO, COL_NOME_INDIRETO, colaboradores, por_nome, "Indireto"
        )
        responsavel, problema_responsavel = _pessoa_da_linha(
            linha, colunas, COL_RESPONSAVEL, COL_NOME_RESPONSAVEL, colaboradores, por_nome, "Responsável"
        )
        imediato, problema_imediato = _pessoa_da_linha(
            linha, colunas, COL_IMEDIATO, COL_NOME_IMEDIATO, colaboradores, por_nome, "Chefe imediato"
        )
        observacao = texto_livre(linha.get(COL_OBSERVACAO)) if COL_OBSERVACAO in df.columns else None
        # coluna opcional: planilha sem ela não mexe no subsetor de ninguém
        tem_subsetor = COL_SUBSETOR in df.columns
        subsetor = (texto_padrao(linha.get(COL_SUBSETOR)) or None) if tem_subsetor else None
        funcao_bid = texto_padrao(linha.get(COL_FUNCAO_BID)) if tem_bid else ""

        if not (base or responsavel or chapa or funcao_bid or imediato) and not (
            problema_indireto or problema_responsavel or problema_imediato
        ):
            continue  # linha preparada e não usada (ou só com o setor)

        def erro(mensagem):
            plano["erros"].append({"linha": numero, "chapa": chapa or "—", "erro": mensagem})

        # nome que não está no cadastro (ou repetido): o erro já diz qual
        if problema_indireto or problema_responsavel or problema_imediato:
            erro(problema_indireto or problema_responsavel or problema_imediato)
            continue

        # vaga vazia: só o previsto (setor e função do BID)
        if funcao_bid and not chapa:
            if not setor:
                erro("Falta preencher: SETOR.")
            elif base or responsavel:
                erro("Falta preencher: CHAPA INDIRETO (ou apague BASE e RESPONSÁVEL para deixar a vaga vazia).")
            else:
                vagas_por_setor.setdefault(setor, []).append((numero, funcao_bid, ""))
            continue

        faltam = [n for n, v in (("SETOR", setor), ("BASE", base),
                                 ("RESPONSÁVEL", responsavel), ("INDIRETO", chapa)) if not v]
        if faltam:
            erro(f"Falta preencher: {', '.join(faltam)}.")
            continue
        problema_base = problema_da_base(setor, base)
        if problema_base:
            erro(problema_base)
            continue
        pessoa = colaboradores.get(chapa)
        if not pessoa:
            erro("CHAPA INDIRETO não encontrada no cadastro.")
            continue
        if (pessoa.TIPO_FUNÇÃO or "").upper() != TIPO_INDIRETO:
            erro(f"{pessoa.NOME} está como {pessoa.TIPO_FUNÇÃO or 'sem tipo'} no cadastro, não INDIRETO.")
            continue
        if not colaboradores.get(responsavel):
            erro("CHAPA RESPONSÁVEL não encontrada no cadastro.")
            continue
        # CHEFE IMEDIATO em branco: o responsável também é o chefe imediato
        chefe_chapa = imediato or responsavel
        chefe = colaboradores.get(chefe_chapa)
        if not chefe:
            erro("CHEFE IMEDIATO não encontrado no cadastro.")
            continue
        if chapa in vistos:
            erro(f"Indireto repetido: já aparece na linha {vistos[chapa]}.")
            continue
        vistos[chapa] = numero
        if tem_bid:
            # sem função do BID: extra (o setor entra no BID da planilha do mesmo jeito)
            vagas_do_setor = vagas_por_setor.setdefault(setor, [])
            if funcao_bid:
                vagas_do_setor.append((numero, funcao_bid, chapa))

        item = {
            "linha": numero, "chapa": chapa, "nome": pessoa.NOME,
            "setor": setor, "base": base,
            # o que fica gravado como "responde a": o chefe imediato (a árvore
            # do organograma); o responsável do topo do setor é calculado
            "responsavel_chapa": chefe_chapa, "responsavel_nome": chefe.NOME,
            "observacao": observacao,
        }
        atual = atuais.get(chapa)
        if not tem_subsetor:
            subsetor = (atual.SUBSETOR if atual else None) or None
        item["subsetor"] = subsetor
        if not atual:
            plano["alocar"].append(item)
        elif (atual.SETOR, atual.BASE) != (setor, base):
            item["de"] = f"{atual.SETOR} · {atual.BASE}"
            plano["mover"].append(item)
        elif (
            atual.RESPONSAVEL_CHAPA != chefe_chapa
            or (atual.OBSERVACAO or None) != observacao
            or (atual.SUBSETOR or None) != subsetor
        ):
            mudou = []
            if atual.RESPONSAVEL_CHAPA != chefe_chapa:
                antigo = colaboradores.get(atual.RESPONSAVEL_CHAPA)
                mudou.append(f"chefe imediato: {antigo.NOME if antigo else atual.RESPONSAVEL_CHAPA or '—'} → {chefe.NOME}")
            if (atual.OBSERVACAO or None) != observacao:
                mudou.append("observação")
            if (atual.SUBSETOR or None) != subsetor:
                mudou.append(f"subsetor: {atual.SUBSETOR or '—'} → {subsetor or '—'}")
            item["mudancas"] = mudou
            plano["atualizar"].append(item)
        else:
            plano["sem_mudanca"] += 1

    # a cadeia só dá para conferir com todas as linhas aplicadas: A -> B numa
    # linha e B -> A em outra só formam ciclo juntas
    mudancas = plano["alocar"] + plano["mover"] + plano["atualizar"]
    cadeia_final = {
        **{c: a.RESPONSAVEL_CHAPA for c, a in atuais.items()},
        **{item["chapa"]: item["responsavel_chapa"] for item in mudancas},
    }
    for item in mudancas:
        try:
            validar_cadeia(cadeia_final, {item["chapa"]: item["responsavel_chapa"]}, aceita_topo=True)
        except OrganogramaInvalido as erro:
            plano["erros"].append({"linha": item["linha"], "chapa": item["chapa"], "erro": str(erro)})

    _analisar_gerentes_dos_setores(df, colunas, session, colaboradores, por_nome, atuais, mudancas, plano)
    return plano


def _arquivo_enviado():
    """Chamada fora do try das rotas de propósito: arquivo acima do limite de
    upload estoura aqui (413), e o except genérico da rota o transformaria em
    erro 500 sem explicação, em vez da mensagem do limite (ver app.py, MAX_CONTENT_LENGTH)."""
    arquivo = request.files.get("arquivo")
    if not arquivo:
        raise ValueError("Arquivo não enviado.")
    return arquivo


def gravar_plano(session, plano):
    """Grava na sessão (sem commit) o que a análise montou: primeiro as
    alocações, depois o BID dos setores da planilha. Devolve o resumo das
    vagas por setor; quem chama faz o commit (aplicar) ou o rollback
    (prévia)."""
    agora = datetime.now(timezone.utc)
    quem = quem_esta_logado()
    atuais = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
    for item in plano["alocar"] + plano["mover"] + plano["atualizar"]:
        alocacao = atuais.get(item["chapa"])
        if not alocacao:
            alocacao = AlocacaoIndireto(CHAPA=item["chapa"])
            session.add(alocacao)
        # mudou de setor: a vaga era do setor anterior
        alocacao.VAGA_ID = vaga_no_setor(session, alocacao.VAGA_ID, item["setor"])
        alocacao.SETOR = item["setor"]
        alocacao.BASE = item["base"]
        if alocacao.RESPONSAVEL_CHAPA != item["responsavel_chapa"]:
            alocacao.ASSESSORIA = False
            alocacao.ABAIXO_DE_FUNCAO = None
        alocacao.RESPONSAVEL_CHAPA = item["responsavel_chapa"]
        alocacao.OBSERVACAO = item["observacao"]
        alocacao.SUBSETOR = item["subsetor"]
        alocacao.ALOCADO_POR = quem
        alocacao.ALOCADO_EM = agora
    session.flush()

    for item in plano.get("gerentes") or []:
        ligacao = session.get(SetorGerencia, (item["setor"], ""))
        if not ligacao:
            ligacao = SetorGerencia(SETOR=item["setor"], RESPONSAVEL_CHAPA="")
            session.add(ligacao)
        ligacao.GERENTE_CHAPA = item["gerente_chapa"]
        ligacao.APOIO = False
        ligacao.ALOCADO_POR = quem
        ligacao.ALOCADO_EM = agora
    session.flush()

    vagas, sem_mudanca = [], 0
    for setor, linhas in sorted((plano.get("_vagas_por_setor") or {}).items()):
        resumo = aplicar_vagas_do_setor(session, setor, linhas, quem)
        if resumo["mudou"]:
            vagas.append(resumo)
        else:
            sem_mudanca += 1
    return vagas, sem_mudanca


def _resposta_do_plano(plano, vagas=None, vagas_sem_mudanca=0):
    publico = {k: v for k, v in plano.items() if not k.startswith("_")}
    publico["vagas"] = vagas or []
    publico["vagas_sem_mudanca"] = vagas_sem_mudanca
    publico["tem_bid"] = "_vagas_por_setor" in plano
    return publico


@bp.route("/api/indiretos/planilha/previa", methods=["POST"])
@auth.exige_administrador
def prever_planilha_indiretos():
    try:
        arquivo = _arquivo_enviado()
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 400
    session = SessionLocal()
    try:
        plano = analisar_planilha_indiretos(arquivo, session)
        if plano["erros"]:
            return jsonify(_resposta_do_plano(plano))
        # o BID só dá para resumir com as alocações da planilha aplicadas: aplica
        # na sessão e desfaz
        vagas, sem_mudanca = gravar_plano(session, plano)
        return jsonify(_resposta_do_plano(plano, vagas, sem_mudanca))
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        print(f"[ERRO] prever_planilha_indiretos: {erro}")
        return jsonify({"erro": "Não foi possível analisar a planilha."}), 500
    finally:
        # a prévia nunca grava
        session.rollback()
        session.close()


@bp.route("/api/indiretos/planilha/aplicar", methods=["POST"])
@auth.exige_administrador
def aplicar_planilha_indiretos():
    """Reanalisa (o banco pode ter mudado desde a prévia) e grava. Com
    qualquer erro na planilha, não grava nada."""
    try:
        arquivo = _arquivo_enviado()
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 400
    session = SessionLocal()
    try:
        plano = analisar_planilha_indiretos(arquivo, session)
        if plano["erros"]:
            return jsonify({"erro": "Corrija os erros da planilha antes de aplicar.", **_resposta_do_plano(plano)}), 400
        vagas, sem_mudanca = gravar_plano(session, plano)
        session.commit()
        return jsonify({
            "sucesso": True,
            "alocados": len(plano["alocar"]),
            "movidos": len(plano["mover"]),
            "atualizados": len(plano["atualizar"]),
            "gerentes": len(plano["gerentes"]),
            "sem_mudanca": plano["sem_mudanca"],
            "vagas": vagas,
            "vagas_sem_mudanca": sem_mudanca,
        })
    except ValueError as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] aplicar_planilha_indiretos: {erro}")
        return jsonify({"erro": "Não foi possível aplicar a planilha."}), 500
    finally:
        session.close()


# ============================================================
# VAGAS (BID)
# ============================================================

MAXIMO_VAGAS_POR_FUNCAO = 200


def _ocupantes(session, vaga_ids):
    """{vaga_id: AlocacaoIndireto} de quem ocupa estas vagas."""
    if not vaga_ids:
        return {}
    return {
        a.VAGA_ID: a
        for a in session.query(AlocacaoIndireto).filter(AlocacaoIndireto.VAGA_ID.in_(list(vaga_ids))).all()
    }


def _quantidade(valor):
    try:
        quantidade = int(valor)
    except (TypeError, ValueError):
        return None
    return quantidade if 0 <= quantidade <= MAXIMO_VAGAS_POR_FUNCAO else None


def ajustar_quantidade(session, setor, funcao, quantidade, quem, ordem=0):
    """Deixa o setor com `quantidade` vagas da função: cria vagas vazias ou
    apaga só vagas vazias (as mais novas primeiro)."""
    atuais = (
        session.query(VagaIndireto)
        .filter(VagaIndireto.SETOR == setor, VagaIndireto.FUNCAO == funcao)
        .order_by(VagaIndireto.id)
        .all()
    )
    if quantidade > len(atuais):
        for _ in range(quantidade - len(atuais)):
            session.add(VagaIndireto(SETOR=setor, FUNCAO=funcao, ORDEM=ordem, CRIADO_POR=quem))
    elif quantidade < len(atuais):
        ocupantes = _ocupantes(session, [v.id for v in atuais])
        vazias = [v for v in reversed(atuais) if v.id not in ocupantes]
        sobrando = len(atuais) - quantidade
        if sobrando > len(vazias):
            raise VagaInvalida(
                f"{funcao} tem {len(ocupantes)} vaga(s) ocupada(s): para ficar com menos que "
                "isso, tire as pessoas dessas vagas antes."
            )
        for vaga in vazias[:sobrando]:
            session.delete(vaga)


@bp.route("/api/indiretos/vagas/definir", methods=["POST"])
@auth.exige_administrador
def definir_vagas_do_setor():
    """BID de um setor pela tela, várias funções de uma vez. Cada linha:
    {"atual": nome de hoje (vazio = função nova), "funcao": nome do cargo,
    "quantidade": vagas}, na ordem do BID. Trocar o nome mantém quem ocupa;
    quantidade 0 apaga as vagas da função (só as vazias). A ordem das linhas
    vira a ordem do BID. Tudo ou nada."""
    dados = _corpo()
    setor = texto_padrao(dados.get("setor"))
    linhas = dados.get("linhas")
    if not setor or not isinstance(linhas, list) or not linhas:
        return jsonify({"erro": "Informe o setor e as vagas."}), 400

    pedidas = []
    for linha in linhas:
        linha = linha if isinstance(linha, dict) else {}
        atual = texto_padrao(linha.get("atual"))
        funcao = texto_padrao(linha.get("funcao"))
        quantidade = _quantidade(linha.get("quantidade"))
        if not funcao:
            return jsonify({"erro": "Preencha o nome do cargo de todas as linhas."}), 400
        if quantidade is None:
            return jsonify({"erro": f"{funcao}: a quantidade precisa ser de 0 a {MAXIMO_VAGAS_POR_FUNCAO}."}), 400
        pedidas.append((atual, funcao, quantidade))
    finais = [funcao for _, funcao, _ in pedidas]
    repetida = next((f for f in finais if finais.count(f) > 1), None)
    if repetida:
        return jsonify({"erro": f"{repetida} aparece em mais de uma linha: junte numa só."}), 400

    session = SessionLocal()
    try:
        existentes = {
            f for (f,) in session.query(VagaIndireto.FUNCAO).filter(VagaIndireto.SETOR == setor).distinct()
        }
        # nome trocado para um que já existe e não está sendo trocado também
        renomeadas = {atual for atual, funcao, _ in pedidas if atual and atual != funcao}
        for atual, funcao, _ in pedidas:
            if atual and atual not in existentes:
                return jsonify({"erro": f"{setor} não tem vagas de {atual}."}), 404
            if funcao != atual and funcao in existentes and funcao not in renomeadas:
                return jsonify({"erro": f"{setor} já tem vagas de {funcao}: ajuste a quantidade naquela linha."}), 400

        # nomes: primeiro para um provisório, para A->B e B->A funcionarem
        provisorio = {}
        for indice, (atual, funcao, _) in enumerate(pedidas):
            if atual and atual != funcao:
                provisorio[atual] = f"__RENOMEANDO_{indice}__"
                session.query(VagaIndireto).filter(
                    VagaIndireto.SETOR == setor, VagaIndireto.FUNCAO == atual
                ).update({VagaIndireto.FUNCAO: provisorio[atual]}, synchronize_session=False)
        for atual, funcao, _ in pedidas:
            if atual in provisorio:
                session.query(VagaIndireto).filter(
                    VagaIndireto.SETOR == setor, VagaIndireto.FUNCAO == provisorio[atual]
                ).update({VagaIndireto.FUNCAO: funcao}, synchronize_session=False)
        session.flush()

        quem = quem_esta_logado()
        for ordem, (_, funcao, quantidade) in enumerate(pedidas):
            ajustar_quantidade(session, setor, funcao, quantidade, quem, ordem)
        session.flush()
        for ordem, (_, funcao, _) in enumerate(pedidas):
            session.query(VagaIndireto).filter(
                VagaIndireto.SETOR == setor, VagaIndireto.FUNCAO == funcao
            ).update({VagaIndireto.ORDEM: ordem}, synchronize_session=False)
        session.commit()
        return jsonify({"sucesso": True})
    except VagaInvalida as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] definir_vagas_do_setor: {erro}")
        return jsonify({"erro": "Não foi possível salvar as vagas."}), 500
    finally:
        session.close()


@bp.route("/api/indiretos/vagas/posicao", methods=["POST"])
@auth.exige_administrador
def posicionar_vagas():
    """Arrastar vagas no organograma: em qual base e abaixo de quem elas
    ficam (os dois opcionais). Sem base e sem responsável, voltam para a caixa
    "Vagas vazias". Só mexe no desenho: quem ocupar a vaga continua com a base
    e o responsável que escolher."""
    dados = _corpo()
    pedidas = dados.get("vaga_ids")
    ids = [id_da_vaga(i) for i in pedidas] if isinstance(pedidas, list) else []
    if None in ids:
        ids = []
    base = texto_padrao(dados.get("base"))
    responsavel = chapa_da_celula(dados.get("responsavel_chapa"))
    if not ids:
        return jsonify({"erro": "Informe as vagas."}), 400
    if base and base not in BASES_PADRAO:
        return jsonify({"erro": problema_da_base("", base)}), 400

    session = SessionLocal()
    try:
        vagas = session.query(VagaIndireto).filter(VagaIndireto.id.in_(ids)).all()
        if len(vagas) != len(set(ids)):
            return jsonify({"erro": "Vaga não encontrada."}), 404
        if len({v.SETOR for v in vagas}) > 1:
            return jsonify({"erro": "As vagas precisam ser do mesmo setor."}), 400
        if responsavel and not _colaborador(session, responsavel):
            return jsonify({"erro": "Responsável não encontrado no cadastro."}), 404
        for vaga in vagas:
            vaga.BASE = base or None
            vaga.RESPONSAVEL_CHAPA = responsavel or None
        session.commit()
        return jsonify({"sucesso": True})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] posicionar_vagas: {erro}")
        return jsonify({"erro": "Não foi possível posicionar as vagas."}), 500
    finally:
        session.close()


@bp.route("/api/indiretos/vagas/ocupar", methods=["POST"])
@auth.exige_permissao(auth.VER_INDIRETOS)
def ocupar_vaga():
    """Põe na vaga uma pessoa já alocada no setor dela (quem estava na vaga
    vira extra; a vaga anterior da pessoa fica vazia). Sem chapa: esvazia a
    vaga."""
    dados = _corpo()
    chapa = chapa_da_celula(dados.get("chapa"))
    vaga_id = id_da_vaga(dados.get("vaga_id"))
    if not vaga_id:
        return jsonify({"erro": "Informe a vaga."}), 400

    session = SessionLocal()
    try:
        vaga = session.get(VagaIndireto, vaga_id)
        if not vaga:
            return jsonify({"erro": "Vaga não encontrada."}), 404
        if erro := erro_de_setor(vaga.SETOR, vaga.BASE):
            return erro
        pessoa = None
        if chapa:
            pessoa = session.query(AlocacaoIndireto).filter(AlocacaoIndireto.CHAPA == chapa).first()
            if not pessoa or pessoa.SETOR != vaga.SETOR:
                return jsonify({"erro": f"Aloque a pessoa em {vaga.SETOR} antes de pôr na vaga."}), 400
        atual = _ocupantes(session, [vaga.id]).get(vaga.id)
        if atual and atual is not pessoa:
            atual.VAGA_ID = None
            session.flush()
        if pessoa:
            pessoa.VAGA_ID = vaga.id
        session.commit()
        return jsonify({"sucesso": True})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] ocupar_vaga: {erro}")
        return jsonify({"erro": "Não foi possível ocupar a vaga."}), 500
    finally:
        session.close()


def aplicar_vagas_do_setor(session, setor, linhas, quem):
    """Deixa o setor exatamente com as vagas das linhas [(linha, funcao,
    chapa)] e devolve o resumo do que mudou. Reaproveita as vagas que já
    existem: a mesma pessoa na vaga da mesma função continua nela."""
    existentes = (
        session.query(VagaIndireto)
        .filter(VagaIndireto.SETOR == setor)
        .order_by(VagaIndireto.ORDEM, VagaIndireto.id)
        .all()
    )
    ocupantes = _ocupantes(session, [v.id for v in existentes])
    ocupante_de = {v.id: (ocupantes[v.id].CHAPA if v.id in ocupantes else "") for v in existentes}
    antes = sorted((v.FUNCAO, ocupante_de[v.id]) for v in existentes)
    ordem_antes = list(dict.fromkeys(v.FUNCAO for v in existentes))
    # a ordem do BID é a da planilha: a posição em que cada função aparece primeiro
    ordem_da_funcao = {f: i for i, f in enumerate(dict.fromkeys(funcao for _, funcao, _ in linhas))}

    sobrando = list(existentes)
    escolhida = {}
    # 1) mesma função e mesmo ocupante (vaga vazia que continua vazia também)
    for i, (_, funcao, chapa) in enumerate(linhas):
        vaga = next((v for v in sobrando if v.FUNCAO == funcao and ocupante_de[v.id] == chapa), None)
        if vaga:
            escolhida[i] = vaga
            sobrando.remove(vaga)
    # 2) mesma função, outro ocupante
    for i, (_, funcao, _) in enumerate(linhas):
        if i in escolhida:
            continue
        vaga = next((v for v in sobrando if v.FUNCAO == funcao), None)
        if vaga:
            escolhida[i] = vaga
            sobrando.remove(vaga)
    # 3) o resto é vaga nova
    criadas = 0
    for i, (_, funcao, _) in enumerate(linhas):
        if i not in escolhida:
            escolhida[i] = VagaIndireto(SETOR=setor, FUNCAO=funcao, CRIADO_POR=quem)
            session.add(escolhida[i])
            criadas += 1

    # em etapas: uma pessoa por vaga precisa valer a cada gravação
    alocacoes = {
        a.CHAPA: a
        for a in session.query(AlocacaoIndireto).filter(AlocacaoIndireto.SETOR == setor).all()
    }
    for alocacao in alocacoes.values():
        alocacao.VAGA_ID = None
    session.flush()
    for vaga in sobrando:
        session.delete(vaga)
    session.flush()
    for i, (_, funcao, chapa) in enumerate(linhas):
        escolhida[i].ORDEM = ordem_da_funcao[funcao]
        if chapa:
            alocacoes[chapa].VAGA_ID = escolhida[i].id
    session.flush()

    ocupadas = {chapa for _, _, chapa in linhas if chapa}
    return {
        "setor": setor,
        "mudou": (
            antes != sorted((funcao, chapa) for _, funcao, chapa in linhas)
            or ordem_antes != list(ordem_da_funcao)
        ),
        "antes": len(existentes),
        "depois": len(linhas),
        "criadas": criadas,
        "removidas": len(sobrando),
        "ocupadas": len(ocupadas),
        "vazias": len(linhas) - len(ocupadas),
        "extras": sum(1 for c in alocacoes if c not in ocupadas),
    }
