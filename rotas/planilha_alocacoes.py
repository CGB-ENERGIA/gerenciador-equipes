"""Planilha de alocações: baixar, conferir e aplicar."""

import io

import pandas as pd
from flask import jsonify, request, send_file
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

import auth
from nucleo import planilhas_estilo
from auth import exige_permissao
from database.database import SessionLocal
from database.models import Colaborador, ComposicaoEquipe, Equipe, MembroEquipe, Rateio
from nucleo.comum import chapa_da_celula
from nucleo.equipes import (
    retirar_afastamento,
    tipo_equipe_da_vaga,
    tipos_e_setores_da_equipe,
    vaga_no_escopo,
)
from web import app


# ============================================================
# API - PLANILHA DE ALOCAÇÕES (ALOCAR/REMOVER EM MASSA)
# ============================================================
#
# Reaproveita o mesmo padrao previa -> erros -> aplicar da planilha de
# equipes (montar_planilha_equipes/analisar_planilha_equipes), mas cada
# linha aqui e uma VAGA (ComposicaoEquipe) existente, nao uma quantidade
# agregada — porque alocar e remover atuam sobre vagas ja cadastradas, sem
# criar ou apagar nenhuma.

COLUNA_ALOC_COMPOSICAO_ID = "COMPOSICAO_ID"


COLUNA_ALOC_CHAPA = "CHAPA"


COLUNAS_FIXAS_PLANILHA_ALOCACOES = (
    COLUNA_ALOC_COMPOSICAO_ID,
    "BASE",
    "PREFIXO",
    "TIPO EQUIPE",
    "FUNÇÃO",
    "SETOR",
    "NOME_ATUAL",
    COLUNA_ALOC_CHAPA,
)


COLUNAS_PLANILHA_ATIVOS = (
    "CHAPA",
    "NOME",
    "FUNÇÃO",
    "SEÇÃO",
    "SITUAÇÃO",
    "ADMISSÃO",
    "RATEIO",
    "GRPCCUSTO",
    "TIPO_CCUSTO",
)


OPERACAO_POR_ACAO_ALOCACAO = {
    "alocar": auth.OPERACAO_ALOCAR,
    "remover": auth.OPERACAO_REMOVER,
    "editar": auth.OPERACAO_EDITAR,
}


def montar_planilha_alocacoes(session, usuario=None):
    """1 linha por vaga (ComposicaoEquipe), com quem ocupa hoje (se alguem) e
    a coluna CHAPA para o usuario preencher quem deve ocupar a vaga (em
    branco = vaga deve ficar livre).

    Nao ha coluna de AÇÃO nem uma segunda coluna de CHAPA "atual": a propria
    diferenca entre o que esta no banco (recalculado no momento da analise,
    nao o que foi exportado) e o que veio na planilha decide o que fazer —
    ver analisar_planilha_alocacoes.

    So traz as equipes dentro do escopo do usuario (ver auth.equipe_visivel)
    — um Supervisor/Coordenador/Gerente nao baixa vagas fora do que ele
    enxerga nas telas.
    """
    equipes = (
        session.query(Equipe)
        .options(
            joinedload(Equipe.composicoes)
            .joinedload(ComposicaoEquipe.membro)
            .joinedload(MembroEquipe.colaborador)
        )
        .order_by(Equipe.BASE, Equipe.PREFIXO)
        .all()
    )

    linhas = []
    for equipe in equipes:
        if usuario and not auth.equipe_visivel(
                usuario, equipe.BASE, tipos_e_setores_da_equipe(equipe), equipe_id=equipe.id,
            ):
            continue
        composicoes = equipe.composicoes or []
        if usuario:
            composicoes = [c for c in composicoes if vaga_no_escopo(usuario, equipe, c)]
        for composicao in sorted(composicoes, key=lambda c: c.id):
            colaborador = composicao.membro.colaborador if composicao.membro else None
            linhas.append({
                COLUNA_ALOC_COMPOSICAO_ID: composicao.id,
                "BASE": equipe.BASE,
                "PREFIXO": equipe.PREFIXO,
                "TIPO EQUIPE": tipo_equipe_da_vaga(composicao),
                "FUNÇÃO": composicao.FUNÇÃO_ER,
                "SETOR": composicao.SETOR or "",
                "NOME_ATUAL": colaborador.NOME if colaborador else "",
                COLUNA_ALOC_CHAPA: colaborador.CHAPA if colaborador else "",
            })

    return pd.DataFrame(linhas, columns=list(COLUNAS_FIXAS_PLANILHA_ALOCACOES))


# Situações que contam como "na empresa" para a aba de consulta. FÉRIAS entra
# porque quem está de férias continua no quadro e é alocado normalmente no
# planejamento — deixar de fora só escondia a CHAPA de quem o Igor precisava
# procurar. A coluna SITUAÇÃO vai na planilha, então dá pra ver quem está em
# quê antes de usar a chapa.
SITUACOES_PLANILHA_ATIVOS = ("ATIVO", "FÉRIAS")


def montar_planilha_ativos(session):
    """Aba de consulta com os colaboradores que estão no quadro (ver
    SITUACOES_PLANILHA_ATIVOS) — facilita preencher a coluna CHAPA da aba
    Alocações, mas nao e lida pela analise (a aba de alocacoes sozinha e quem
    manda)."""
    colaboradores = (
        session.query(Colaborador)
        .filter(
            func.upper(func.trim(Colaborador.SITUAÇÃO)).in_(SITUACOES_PLANILHA_ATIVOS)
        )
        .order_by(Colaborador.NOME)
        .all()
    )

    # Rateio fica em tabela propria, com 1 linha por rateio — quem e rateado
    # entre centros de custo tem 2 ou 3. Aqui tudo vira UMA linha por pessoa
    # (com os codigos juntos na mesma celula) pra aba continuar servindo de
    # consulta por CHAPA, sem a mesma pessoa aparecer repetida. Uma consulta
    # so, nao uma por colaborador (o Postgres e remoto — ver a memoria do
    # projeto sobre o banco remoto).
    rateios_por_chapa = {}
    for chapa, rateio, grupo in session.query(
        Rateio.CHAPA, Rateio.RATEIO_FUNCIONARIO, Rateio.GRPCCUSTO
    ).all():
        dados = rateios_por_chapa.setdefault(chapa, {"rateios": [], "grupos": []})
        if rateio and rateio not in dados["rateios"]:
            dados["rateios"].append(rateio)
        if grupo and grupo not in dados["grupos"]:
            dados["grupos"].append(grupo)

    linhas = []
    for colaborador in colaboradores:
        rateio = rateios_por_chapa.get(colaborador.CHAPA, {})
        linhas.append({
            "CHAPA": colaborador.CHAPA,
            "NOME": colaborador.NOME,
            "FUNÇÃO": colaborador.FUNÇÃO or "",
            # texto tratado (ver database/depara.py), no lugar do texto cru
            # que vinha antes — cai pro texto cru so se a SEÇÃO nao tiver
            # tradução cadastrada
            "SEÇÃO": colaborador.SEÇÃO_TRATADA or colaborador.SEÇÃO or "",
            "SITUAÇÃO": colaborador.SITUAÇÃO or "",
            "ADMISSÃO": colaborador.ADMISSÃO,
            "RATEIO": " / ".join(rateio.get("rateios", [])),
            "GRPCCUSTO": " / ".join(rateio.get("grupos", [])),
            "TIPO_CCUSTO": colaborador.TIPO_CCUSTO or "",
        })

    return pd.DataFrame(linhas, columns=list(COLUNAS_PLANILHA_ATIVOS))


def analisar_planilha_alocacoes(arquivo, session):
    """Le a aba "Alocações" da planilha e devolve o plano, sem gravar nada.

    Cada linha vale por si (nao ha agrupamento por equipe, ao contrario da
    planilha de vagas): a unidade e a vaga (COMPOSICAO_ID), que e uma chave
    estavel — a comparacao nunca depende da posicao fisica da linha.

    A acao (alocar/remover/editar) nao vem de uma coluna: e deduzida
    comparando a CHAPA da planilha com quem ocupa a vaga NO BANCO agora
    (nao com o que foi exportado antes, que pode estar desatualizado):
      - CHAPA em branco e vaga ocupada -> remover
      - CHAPA preenchida e vaga livre -> alocar
      - CHAPA preenchida e diferente de quem ja ocupa -> editar (troca)
      - CHAPA igual a quem ja ocupa (ou ambas em branco) -> sem mudanca
    """
    try:
        df = pd.read_excel(arquivo, sheet_name="Alocações")
    except Exception:
        try:
            arquivo.seek(0)
        except Exception:
            pass
        try:
            df = pd.read_excel(arquivo)
        except Exception as erro:
            raise ValueError(f"Não foi possível ler a planilha: {erro}")

    colunas = {str(c).strip(): c for c in df.columns}
    faltando = [
        c for c in (COLUNA_ALOC_COMPOSICAO_ID, COLUNA_ALOC_CHAPA) if c not in colunas
    ]
    if faltando:
        raise ValueError(f"A planilha precisa das colunas {', '.join(faltando)}.")

    usuario = auth.usuario_logado()
    plano = {"alocar": [], "remover": [], "erros": [], "ignoradas": 0}

    def registrar_erro(numero, rotulo, mensagem):
        plano["erros"].append({"linha": numero, "equipe": rotulo, "erro": mensagem})

    chapas_ja_planejadas = set()

    # Tudo o que as linhas vão pedir vem antes, em três consultas: com uma por
    # linha, a planilha inteira passava de 700 idas ao banco.
    vagas_por_id = {
        vaga.id: vaga
        for vaga in session.query(ComposicaoEquipe)
        .options(
            joinedload(ComposicaoEquipe.equipe),
            joinedload(ComposicaoEquipe.membro).joinedload(MembroEquipe.colaborador),
        )
        .all()
    }
    chapas_da_planilha = {
        chapa for chapa in map(chapa_da_celula, df[colunas[COLUNA_ALOC_CHAPA]]) if chapa
    }
    colaboradores_por_chapa = {
        c.CHAPA: c
        for c in session.query(Colaborador)
        .filter(Colaborador.CHAPA.in_(chapas_da_planilha))
        .all()
    }
    alocacoes_por_chapa = {}
    for membro in (
        session.query(MembroEquipe)
        .options(joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe))
        .filter(MembroEquipe.CHAPA.in_(chapas_da_planilha))
        .all()
    ):
        alocacoes_por_chapa.setdefault(membro.CHAPA, membro)

    for indice, linha in df.iterrows():
        numero = int(indice) + 2

        composicao_id_bruto = linha[colunas[COLUNA_ALOC_COMPOSICAO_ID]]
        chapa_planilha = chapa_da_celula(linha[colunas[COLUNA_ALOC_CHAPA]])

        if pd.isna(composicao_id_bruto):
            continue

        try:
            composicao_id = int(composicao_id_bruto)
        except (TypeError, ValueError):
            registrar_erro(numero, "(linha inválida)", "COMPOSICAO_ID inválido.")
            continue

        rotulo = f"vaga #{composicao_id}"

        composicao = vagas_por_id.get(composicao_id)
        if not composicao:
            registrar_erro(numero, rotulo, "Vaga não encontrada.")
            continue

        equipe = composicao.equipe
        tipo = tipo_equipe_da_vaga(composicao)
        rotulo = f"{equipe.PREFIXO if equipe else '?'} / {composicao.FUNÇÃO_ER}"

        chapa_atual = str(composicao.membro.CHAPA).strip() if composicao.membro else ""

        if chapa_planilha == chapa_atual:
            plano["ignoradas"] += 1
            continue

        acao = "remover" if not chapa_planilha else ("editar" if chapa_atual else "alocar")

        if not auth.pode_realizar_operacao(
            usuario,
            OPERACAO_POR_ACAO_ALOCACAO[acao],
            equipe.BASE if equipe else None,
            tipo,
            equipe_id=equipe.id if equipe else None,
            setor=composicao.SETOR,
        ):
            registrar_erro(numero, rotulo, "Seu acesso não cobre esta vaga.")
            continue

        if acao == "remover":
            plano["remover"].append({
                "linha": numero,
                "equipe": rotulo,
                "composicao_id": composicao.id,
                "chapa": chapa_atual,
            })
            continue

        # acao in ("alocar", "editar")
        # mesma regra da tela (alocar e trocar): equipe inativa não recebe ninguém;
        # remover continua permitido, para esvaziar a equipe
        if equipe is not None and not equipe.ATIVA:
            registrar_erro(numero, rotulo, "Esta equipe está inativa.")
            continue

        colaborador = colaboradores_por_chapa.get(chapa_planilha)
        if not colaborador:
            registrar_erro(numero, rotulo, f"Colaborador de CHAPA {chapa_planilha} não encontrado.")
            continue

        if (colaborador.TIPO_FUNÇÃO or "").strip().upper() != "DIRETO":
            registrar_erro(numero, rotulo, f"A CHAPA {chapa_planilha} está marcada como indireto e não pode ser alocada.")
            continue

        if chapa_planilha in chapas_ja_planejadas:
            registrar_erro(numero, rotulo, f"A CHAPA {chapa_planilha} já aparece em outra linha de alocação.")
            continue
        chapas_ja_planejadas.add(chapa_planilha)

        alocacao_existente = alocacoes_por_chapa.get(chapa_planilha)
        item = {
            "linha": numero,
            "equipe": rotulo,
            "composicao_id": composicao.id,
            "chapa": chapa_planilha,
            "nome": colaborador.NOME or "",
            "conflito": False,
            "chapa_antiga": chapa_atual or None,
            "afastado": bool(colaborador.AFASTADO),
        }
        if alocacao_existente:
            comp_atual = alocacao_existente.composicao
            equipe_atual = comp_atual.equipe if comp_atual else None
            item["conflito"] = True
            item["alocacao_atual"] = {
                "composicao_id": comp_atual.id if comp_atual else None,
                "equipe": equipe_atual.PREFIXO if equipe_atual else "",
                "base": equipe_atual.BASE if equipe_atual else "",
                "tipo_equipe": tipo_equipe_da_vaga(comp_atual) if comp_atual else "",
                "funcao_er": comp_atual.FUNÇÃO_ER if comp_atual else "",
            }
        plano["alocar"].append(item)

    return plano


def marcar_duplicados_alocacoes(planilha, df_alocacoes):
    """Pinta de vermelho, na aba Alocações, o NOME_ATUAL e a CHAPA que
    aparecerem em mais de uma linha.

    CHAPA repetida é justamente o que a análise recusa ("a CHAPA já aparece em
    outra linha de alocação"), então o Excel avisa antes do upload; NOME_ATUAL
    repetido mostra quem já ocupa duas vagas hoje.

    A regra é por FÓRMULA e não pelo "duplicateValues" nativo do Excel porque
    aquele marcaria também as várias linhas de vaga vazia como duplicadas
    entre si — aqui o teste de célula não-vazia vem junto.
    """
    ultima_linha = len(df_alocacoes) + 1  # +1 do cabeçalho
    if ultima_linha < 2:
        return

    vermelho = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    fonte_vermelha = Font(name="Arial", size=10, color="9C0006", bold=True)

    colunas = list(df_alocacoes.columns)
    for nome_coluna in ("NOME_ATUAL", COLUNA_ALOC_CHAPA):
        letra = get_column_letter(colunas.index(nome_coluna) + 1)
        intervalo = f"{letra}2:{letra}{ultima_linha}"
        planilha.conditional_formatting.add(
            intervalo,
            FormulaRule(
                formula=[
                    f'AND({letra}2<>"",'
                    f"COUNTIF(${letra}$2:${letra}${ultima_linha},{letra}2)>1)"
                ],
                fill=vermelho,
                font=fonte_vermelha,
                stopIfTrue=False,
            ),
        )


@app.route("/api/alocacoes/planilha", methods=["GET"])
@exige_permissao(auth.VER_EQUIPES)
def baixar_planilha_alocacoes():
    session = SessionLocal()
    try:
        usuario = auth.usuario_logado()
        df_alocacoes = montar_planilha_alocacoes(session, usuario)
        df_ativos = montar_planilha_ativos(session)

        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            for nome_aba, df in (("Alocações", df_alocacoes), ("Ativos", df_ativos)):
                df.to_excel(writer, index=False, sheet_name=nome_aba)
                planilha = writer.sheets[nome_aba]

                if nome_aba == "Alocações":
                    # a marcação de duplicados entra ANTES do estilo: a
                    # formatação condicional adicionada primeiro tem
                    # prioridade sobre o amarelo das linhas extras
                    marcar_duplicados_alocacoes(planilha, df_alocacoes)
                    planilhas_estilo.estilizar_aba(planilha, editaveis=[COLUNA_ALOC_CHAPA])
                else:
                    planilhas_estilo.estilizar_aba(planilha, consulta=True)

            planilhas_estilo.adicionar_instrucoes(
                writer.book,
                "Planilha de alocações",
                [
                    ("Para que serve", "Alocar, trocar ou tirar colaboradores das vagas de uma vez. Uma linha por vaga."),
                    ("O que editar", "Só a coluna CHAPA (amarela). As demais identificam a vaga e servem de referência."),
                    ("Como funciona", "CHAPA preenchida em vaga livre = alocar · CHAPA diferente de quem ocupa = trocar · CHAPA em branco em vaga ocupada = tirar a pessoa · igual ao que já está = nada muda."),
                    ("Não mexa", "Na coluna COMPOSICAO_ID: é o código da vaga, e o sistema usa ele para saber qual vaga é cada linha. Também não acrescente linhas: vaga nova é criada na tela de Vagas."),
                    ("Repetidos", "Uma chapa em duas linhas aparece em vermelho, porque a mesma pessoa não pode ocupar duas vagas. NOME_ATUAL em vermelho mostra quem já ocupa duas vagas hoje."),
                    ("Aba Ativos", "Lista de quem está no quadro (ativo ou de férias), para achar a chapa. Não é lida pelo sistema."),
                    ("Antes de aplicar", "Envie o arquivo no Banco de Dados: o sistema mostra uma prévia e pede confirmação nas transferências."),
                ],
            )

        buffer.seek(0)
        return send_file(
            buffer,
            mimetype=(
                "application/vnd.openxmlformats-officedocument"
                ".spreadsheetml.sheet"
            ),
            as_attachment=True,
            download_name="alocacoes.xlsx",
        )
    except Exception as erro:
        print(f"[ERRO] baixar_planilha_alocacoes: {erro}")
        return jsonify({"erro": "Não foi possível gerar a planilha."}), 500
    finally:
        session.close()


@app.route("/api/alocacoes/planilha/previa", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def prever_planilha_alocacoes():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    session = SessionLocal()
    try:
        return jsonify(analisar_planilha_alocacoes(arquivo, session))
    except ValueError as erro:
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        print(f"[ERRO] prever_planilha_alocacoes: {erro}")
        return jsonify({"erro": "Não foi possível analisar a planilha."}), 500
    finally:
        session.close()


@app.route("/api/alocacoes/planilha/aplicar", methods=["POST"])
@exige_permissao(auth.VER_EQUIPES)
def aplicar_planilha_alocacoes():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    confirmar_conflitos = set(request.form.getlist("confirmar_conflitos"))

    session = SessionLocal()
    try:
        plano = analisar_planilha_alocacoes(arquivo, session)

        if plano["erros"]:
            return jsonify({
                "erro": "A planilha tem linhas com problema. Corrija antes de aplicar.",
                "plano": plano,
            }), 400

        pendentes = [
            item for item in plano["alocar"]
            if item["conflito"] and item["chapa"] not in confirmar_conflitos
        ]
        if pendentes:
            return jsonify({
                "erro": "Há conflitos de colaborador em outra equipe sem confirmação.",
                "plano": plano,
            }), 409

        for item in plano["remover"]:
            membro = (
                session.query(MembroEquipe)
                .filter(MembroEquipe.composicao_id == item["composicao_id"])
                .first()
            )
            if membro:
                session.delete(membro)
        session.flush()

        for item in plano["alocar"]:
            # "editar": troca o ocupante desta MESMA vaga antes de alocar o novo
            if item.get("chapa_antiga"):
                atual = (
                    session.query(MembroEquipe)
                    .filter(MembroEquipe.composicao_id == item["composicao_id"])
                    .first()
                )
                if atual:
                    session.delete(atual)
                session.flush()

            if item["conflito"]:
                antigo = (
                    session.query(MembroEquipe)
                    .filter(MembroEquipe.CHAPA == item["chapa"])
                    .first()
                )
                if antigo:
                    session.delete(antigo)
                session.flush()

            session.add(MembroEquipe(
                composicao_id=item["composicao_id"], CHAPA=item["chapa"]
            ))
            retirar_afastamento(
                session.query(Colaborador).filter(Colaborador.CHAPA == item["chapa"]).first()
            )

        session.commit()

        return jsonify({
            "sucesso": True,
            "alocados": len(plano["alocar"]),
            "removidos": len(plano["remover"]),
            "ignoradas": plano["ignoradas"],
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Alguma vaga ou colaborador ficou em conflito ao aplicar. Tente novamente."}), 400
    except ValueError as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] aplicar_planilha_alocacoes: {erro}")
        return jsonify({"erro": "Não foi possível aplicar a planilha."}), 500
    finally:
        session.close()
