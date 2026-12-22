"""Gerente de cada pessoa, para o filtro "Gerente" das telas de acompanhamento.

Na operação é o gerente da vaga, o mesmo do Resumo e do Banco de Dados. Nos
indiretos segue o organograma geral: ligação do responsável, depois a ligação do
setor, depois a base marcada e, por fim, quem está na Gerência sem base. A
Gerência também tem coordenadores e supervisores: deles sobe-se a cadeia até um
gerente (função de gerente ou conta de nível Gerente).
"""

import auth
from database.models import (
    AlocacaoIndireto,
    Colaborador,
    ComposicaoEquipe,
    MembroEquipe,
    SetorGerencia,
)


def gerentes_por_chapa(session):
    """{chapa: NOME DO GERENTE}. Quem não tem gerente fica de fora."""
    # import tardio: indiretos e nucleo importam módulos que passam por este
    from rotas.indiretos import SETOR_GERENCIA, bases_da_coluna, topo_do_setor
    from nucleo.equipes import gerente_da_vaga, mapa_hierarquia_usuarios

    hierarquia = mapa_hierarquia_usuarios(session)
    mapa = {}

    alocacoes = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
    if alocacoes:
        da_gerencia = {c for c, a in alocacoes.items() if a.SETOR == SETOR_GERENCIA}
        pessoas = session.query(Colaborador.CHAPA, Colaborador.NOME, Colaborador.FUNÇÃO).filter(
            Colaborador.CHAPA.in_(da_gerencia)
        ).all() if da_gerencia else []
        nomes = {c: nome for c, nome, _ in pessoas}
        contas = {
            nome.strip().upper()
            for nome, nivel, _ in hierarquia.values()
            if nivel == auth.NIVEL_GERENTE and nome
        }
        sao_gerentes = {
            c for c, nome, funcao in pessoas
            if (funcao or "").strip().upper().startswith("GERENTE") or (nome or "").strip().upper() in contas
        }

        def ate_o_gerente(chapa):
            vistos = set()
            while chapa not in sao_gerentes and chapa not in vistos:
                vistos.add(chapa)
                acima = alocacoes[chapa].RESPONSAVEL_CHAPA
                if acima not in da_gerencia or acima == chapa:
                    break
                chapa = acima
            return chapa

        # ligação para quem saiu da Gerência não vale
        ligacoes = {
            (v.SETOR, v.RESPONSAVEL_CHAPA or ""): v.GERENTE_CHAPA
            for v in session.query(SetorGerencia).all()
            if v.GERENTE_CHAPA in da_gerencia
        }
        por_base, sem_base = {}, []
        for chapa in sorted(da_gerencia):
            bases = bases_da_coluna(alocacoes[chapa].BASES_RESPONSAVEL)
            for base in bases:
                por_base.setdefault(base, chapa)
            acima = alocacoes[chapa].RESPONSAVEL_CHAPA
            if not bases and (not acima or acima == chapa):
                sem_base.append(chapa)

        for chapa, alocacao in alocacoes.items():
            if chapa in da_gerencia:
                gerente = chapa
            elif (topo := topo_do_setor(alocacoes, chapa)) in da_gerencia:
                # o responsável da equipe está na Gerência: é o gerente dele, como
                # no organograma geral (a equipe fica abaixo do nome dele)
                gerente = topo
            else:
                gerente = (
                    ligacoes.get((alocacao.SETOR, topo))
                    or ligacoes.get((alocacao.SETOR, ""))
                    or por_base.get(alocacao.BASE)
                    or (sem_base[0] if sem_base else None)
                )
            if gerente:
                mapa[chapa] = nomes.get(ate_o_gerente(gerente)) or ""

    # quem ocupa vaga de equipe vence a alocação de indireto (igual à base)
    vagas = session.query(
        MembroEquipe.CHAPA,
        ComposicaoEquipe.GERENTE,
        ComposicaoEquipe.COORDENADOR_ID,
        ComposicaoEquipe.SUPERVISOR_ID,
    ).join(ComposicaoEquipe, MembroEquipe.composicao_id == ComposicaoEquipe.id)
    for linha in vagas:
        mapa[linha.CHAPA] = gerente_da_vaga(linha, hierarquia)

    return {chapa: nome.strip().upper() for chapa, nome in mapa.items() if nome and nome.strip()}
