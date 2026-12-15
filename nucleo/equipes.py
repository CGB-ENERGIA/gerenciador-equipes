"""Regras de equipe e vaga: tipo, setor, escopo, gerente e o que acontece ao liberar."""

from sqlalchemy.orm import joinedload

import auth
from database.models import (
    AlocacaoIndireto,
    ComposicaoEquipe,
    Equipe,
    MembroEquipe,
    Usuario,
)
from nucleo.comum import DE_PARA_BASES, normalizar


# ============================================================
# GERENTE DA VAGA (derivado, nada gravado na vaga)
# ============================================================

def mapa_hierarquia_usuarios(session):
    """{id: (nome, nivel, responsavel_id)} de todas as contas, para achar o
    gerente de uma vaga sem uma consulta por vaga."""
    return {
        u.id: (u.NOME or "", u.NIVEL, u.RESPONSAVEL_ID)
        for u in session.query(Usuario.id, Usuario.NOME, Usuario.NIVEL, Usuario.RESPONSAVEL_ID).all()
    }


def gerente_da_vaga(composicao, hierarquia):
    """Gerente da vaga: o que foi gravado nela (tela ou planilha) e, sem isso,
    o que vem da hierarquia. Pela hierarquia, sobe de contas a partir do coordenador
    (ou, sem conta de coordenador, do supervisor) até uma conta de nível
    Gerente. Se o próprio coordenador é Gerente, ele é o gerente. Vazio quando
    o responsável da vaga não tem conta ou não há Gerente acima."""
    if (composicao.GERENTE or "").strip():
        return composicao.GERENTE.strip()
    for conta_id in (composicao.COORDENADOR_ID, composicao.SUPERVISOR_ID):
        vistos = set()
        while conta_id and conta_id in hierarquia and conta_id not in vistos:
            vistos.add(conta_id)
            nome, nivel, superior = hierarquia[conta_id]
            if nivel == auth.NIVEL_GERENTE:
                return nome
            conta_id = superior
    return ""


TIPO_EQUIPE_PADRAO = auth.TIPO_EQUIPE_PADRAO


tipo_equipe_da_vaga = auth.tipo_equipe_da_vaga


# Origem de uma vaga (ComposicaoEquipe.ORIGEM). PADRAO/None e a maioria das
# vagas, geridas pela planilha de equipes. EXTRA e o Folguista Extra: uma
# vaga criada a parte, que nao entra na contagem de vagas padrao da equipe.
ORIGEM_PADRAO = "PADRAO"


ORIGEM_EXTRA = "EXTRA"


# Setores de negocio disponiveis para filtro/cadastro (item novo, reaproveita
# ComposicaoEquipe.SETOR, mas com valores fixos em vez de texto livre).
SETORES_NEGOCIO = ("GSTC", "GOMAN")


def eh_folguista(prefixo):
    """Folguista continua sendo indicado pelo prefixo, nao pelo tipo."""
    return normalizar(prefixo) == "FOLGUISTA"


def eh_extra(composicao):
    """Vaga de Folguista Extra: nao conta como vaga padrao da equipe."""
    return normalizar(getattr(composicao, "ORIGEM", None) or "") == ORIGEM_EXTRA


def tipos_da_equipe(equipe):
    tipos = {tipo_equipe_da_vaga(c) for c in (equipe.composicoes or [])}
    return sorted(tipos) if tipos else [TIPO_EQUIPE_PADRAO]


def tipos_e_setores_da_equipe(equipe):
    """Pares (tipo, setor) de cada vaga, para auth.equipe_visivel: o SETOR e
    por vaga, entao nao da pra checar so com a lista de tipos_da_equipe."""
    composicoes = equipe.composicoes or []
    if not composicoes:
        return [(TIPO_EQUIPE_PADRAO, None)]
    return [
        (tipo_equipe_da_vaga(c), (c.SETOR or "").strip() or None)
        for c in composicoes
    ]


def vaga_no_escopo(usuario, equipe, composicao):
    """Diz se ESTA vaga (nao a equipe inteira) bate com o vinculo do usuario.

    auth.equipe_visivel libera a equipe INTEIRA quando PELO MENOS UMA vaga
    bate — pensado pro Folguista, que mistura disciplinas e setores numa
    unica equipe (ver o docstring de equipe_visivel). Mas isso nao filtra
    o que aparece DENTRO da equipe: sem esta funcao, um usuario vinculado
    so a SETOR=GSTC que enxerga o Folguista por causa de uma vaga GSTC
    tambem via as vagas GOMAN da mesma equipe Folguista — confirmado com
    dado real (toda equipe Folguista hoje mistura GOMAN e GSTC).

    Use isto para filtrar quais vagas de uma equipe JA visivel entram numa
    listagem/resumo/exportacao — nao para decidir se a equipe aparece
    (isso continua com auth.equipe_visivel).
    """
    if (usuario or {}).get("le_tudo"):
        return True

    return auth.pode_atuar_na_base_e_tipo(
        usuario,
        equipe.BASE,
        tipo_equipe_da_vaga(composicao),
        setor=composicao.SETOR,
        equipe_id=equipe.id,
    )


def vaga_extra_no_escopo_de_escrita(usuario, equipe, composicao):
    """Escopo para ALTERAR (excluir a vaga extra ou tirar o ocupante dela) —
    diferente de vaga_no_escopo, que é para LER. Quem lê tudo (Visualizador sem vínculo)
    mas nunca altera a operação."""
    if (usuario or {}).get("le_tudo"):
        return False
    return auth.pode_atuar_na_base_e_tipo(
        usuario,
        equipe.BASE,
        tipo_equipe_da_vaga(composicao),
        setor=composicao.SETOR,
        equipe_id=equipe.id,
    )


def setores_da_equipe(equipe):
    """Setores presentes nas vagas. Como o setor e por disciplina, uma equipe
    com vagas de construcao e de poda pode responder a dois setores."""
    setores = {
        str(c.SETOR).strip()
        for c in (equipe.composicoes or [])
        if c.SETOR and str(c.SETOR).strip()
    }
    return sorted(setores)


def bases_visiveis_do_usuario(session, usuario):
    """Códigos das bases das equipes que a conta enxerga, ou None quando ela
    enxerga todas (Administrador e Visualizador sem vínculo). É o escopo dos "não
    alocados" no Resumo: quem está sem vaga é visto pela base do cadastro."""
    if not usuario or usuario.get("ignora_vinculos") or usuario.get("le_tudo"):
        return None
    codigos = set()
    for equipe in (
        session.query(Equipe)
        .options(joinedload(Equipe.composicoes))
        .all()
    ):
        if auth.equipe_visivel(
            usuario, equipe.BASE, tipos_e_setores_da_equipe(equipe), equipe_id=equipe.id
        ):
            codigos.add(DE_PARA_BASES.get(normalizar(equipe.BASE or ""), equipe.BASE))
    return codigos


# ============================================================
# ALOCAR COLABORADOR
# ============================================================

def liberar_vagas(session, chapas):
    """Tira estas chapas das vagas que ocupam e devolve onde cada uma estava
    ({chapa, nome, equipe, base}), para avisar quem fez a mudança. Usada quando
    alguém vira INDIRETO: indireto não ocupa vaga, então a vaga fica livre e a
    pessoa fica livre para ser alocada no setor dela, na página Indiretos."""
    membros = (
        session.query(MembroEquipe)
        .options(
            joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe),
            joinedload(MembroEquipe.colaborador),
        )
        .filter(MembroEquipe.CHAPA.in_(list(chapas)))
        .all()
    )
    liberadas = []
    for membro in membros:
        equipe = membro.composicao.equipe if membro.composicao else None
        liberadas.append({
            "chapa": membro.CHAPA,
            "nome": membro.colaborador.NOME if membro.colaborador else "",
            "equipe": equipe.PREFIXO if equipe else "",
            "base": equipe.BASE if equipe else "",
        })
        session.delete(membro)
    session.flush()
    return liberadas


def apagar_alocacao_de_indireto(session, chapas):
    """Quem vira DIRETO deixa de ter setor nos Indiretos. Guardar a alocação
    fazia a pessoa voltar ao setor antigo se um dia voltasse a ser indireta;
    assim ela volta como "sem setor", com a base do cadastro, para ser alocada
    de novo. Quem respondia a ela nos Indiretos continua respondendo."""
    session.query(AlocacaoIndireto).filter(
        AlocacaoIndireto.CHAPA.in_(list(chapas))
    ).delete(synchronize_session=False)


def texto_vagas_liberadas(liberadas):
    if not liberadas:
        return ""
    if len(liberadas) == 1:
        vaga = liberadas[0]
        return f" A vaga na equipe {vaga['equipe']} ({vaga['base']}) foi liberada."
    return f" {len(liberadas)} vagas foram liberadas."


def retirar_afastamento(colaborador):
    """Quem ocupa uma vaga volta a estar ativo: vale para qualquer caminho que
    coloque alguém numa vaga (alocar, trocar, folguista extra, planilha)."""
    colaborador.AFASTADO = False
    colaborador.JUSTIFICATIVA_AFASTAMENTO = None
    colaborador.AFASTADO_POR = None
    colaborador.AFASTADO_EM = None
    colaborador.DATA_DESLIGAMENTO = None


def erro_de_acesso_ao_colaborador(session, chapa, operacao):
    """Confere se quem está logado pode mudar afastamento, observação ou tipo
    de função deste colaborador. Devolve a mensagem de erro, ou None se pode.

    Alocado: a permissão e o vínculo valem para a vaga dele (operacao diz qual
    permissão). Livre ou afastado: ver auth.pode_alterar_colaborador_sem_vaga.
    """
    usuario = auth.usuario_logado()
    membro = (
        session.query(MembroEquipe)
        .options(joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe))
        .filter(MembroEquipe.CHAPA == chapa)
        .first()
    )

    if not membro:
        if auth.pode_alterar_colaborador_sem_vaga(usuario):
            return None
        return "Seu acesso não permite alterar este colaborador."

    composicao = membro.composicao
    equipe = composicao.equipe
    if auth.pode_realizar_operacao(
        usuario,
        operacao,
        equipe.BASE,
        tipo_equipe_da_vaga(composicao),
        equipe_id=equipe.id,
        setor=composicao.SETOR,
    ):
        return None

    return (
        f"Seu acesso não permite alterar este colaborador, "
        f"que está na equipe {equipe.PREFIXO} ({equipe.BASE})."
    )
