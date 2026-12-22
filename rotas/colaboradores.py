"""Colaboradores: lista, planilha, cadastro e ações em massa."""

import io
from datetime import datetime, timezone

import pandas as pd
from flask import jsonify, request, send_file
from openpyxl.formatting.rule import FormulaRule
from openpyxl.utils import get_column_letter
from sqlalchemy.exc import IntegrityError

import auth
from nucleo import planilhas_estilo
from auth import exige_permissao
from database.database import SessionLocal
from database.depara import secao_tratada, tipos_ccusto_dos_rateios
from database.importacao.importar_colaboradores import (
    COLUNAS_OBRIGATORIAS as COLUNAS_OBRIGATORIAS_COLABORADORES,
    TIPOS_FUNCAO_VALIDOS as TIPOS_FUNCAO_PLANILHA,
    codigo_grupo_ccusto,
    processar_planilha_colaboradores,
)
from database.models import (
    AlocacaoIndireto,
    Colaborador,
    MembroEquipe,
    Rateio,
    SetorGerencia,
    Usuario,
    VagaIndireto,
)
from nucleo.comum import (
    base_da_secao,
    chapas_alocadas_do_banco,
    corpo_json,
    dados_afastamento,
    dados_observacao,
    dados_tipo_funcao,
    justificativa_visivel,
    normalizar,
)
from nucleo.equipes import (
    apagar_alocacao_de_indireto,
    liberar_vagas,
    texto_vagas_liberadas,
)
from jornada.troca_de_chapa import mover_documentos
from web import app


# ============================================================
# API - COLABORADORES
# ============================================================

@app.route("/api/colaboradores", methods=["GET"])
@exige_permissao(auth.VER_EQUIPES)
def obter_colaboradores():
    """Traz DIRETO e INDIRETO: a tela tem um filtro pra alternar entre os
    dois (ver rota /api/colaboradores/tipo-funcao), então precisa dos dois
    pra poder reclassificar nos dois sentidos. Quem decide quem entra no
    conjunto disponível pra alocação continua sendo só "DIRETO" (ver
    obter_pessoas_nao_alocadas e alocar_colaborador)."""
    session = SessionLocal()
    try:
        colaboradores = (
            session.query(Colaborador)
            .order_by(Colaborador.NOME)
            .all()
        )
        chapas_alocadas = chapas_alocadas_do_banco(session)
        # página Indiretos: onde cada indireto está e quem é responsável por
        # alguém (conta como alocado lá, mesmo sem setor próprio)
        indiretos = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
        lideres_indiretos = {a.RESPONSAVEL_CHAPA for a in indiretos.values() if a.RESPONSAVEL_CHAPA}

        resultado = []
        for colaborador in colaboradores:
            chapa = str(colaborador.CHAPA).strip()
            dados_base = base_da_secao(colaborador.SEÇÃO)
            alocacao_indireto = indiretos.get(colaborador.CHAPA)

            resultado.append({
                "chapa": chapa,
                "nome": colaborador.NOME or "",
                "funcao": colaborador.FUNÇÃO or "",
                "secao": colaborador.SEÇÃO or "",
                "secao_tratada": colaborador.SEÇÃO_TRATADA or "",
                "tipo_ccusto": colaborador.TIPO_CCUSTO or "",
                "tipo_funcao": colaborador.TIPO_FUNÇÃO or "",
                "base": dados_base["nome"],
                "codigo_base": dados_base["codigo"],
                "alocado": chapa in chapas_alocadas,
                "afastado": bool(colaborador.AFASTADO),
                "justificativa_afastamento": justificativa_visivel(colaborador),
                **dados_afastamento(colaborador),
                **dados_tipo_funcao(colaborador),
                **dados_observacao(colaborador),
                "setor_indireto": (
                    f"{alocacao_indireto.SETOR} · {alocacao_indireto.BASE}"
                    if alocacao_indireto else ""
                ),
                "lidera_indiretos": colaborador.CHAPA in lideres_indiretos,
            })

        return jsonify(resultado)
    except Exception as erro:
        print(f"[ERRO] obter_colaboradores: {erro}")
        return jsonify({"erro": "Não foi possível carregar os colaboradores."}), 500
    finally:
        session.close()


# ============================================================
# API - PLANILHA DE COLABORADORES (ATUALIZAÇÃO DE CADASTRO)
# ============================================================
#
# Reaproveita database/importacao/importar_colaboradores.py (mesmo padrao de
# planilha, mesmas validações) por trás de um endpoint web, exclusivo do
# Administrador (GERENCIAR_COLABORADORES). A "previa" roda a MESMA lógica de
# upsert dentro de uma transação e dá rollback no final, em vez de manter um
# segundo caminho de código só para simular o resultado.

# TIPO_FUNÇÃO fica sempre por último
COLUNAS_DA_PLANILHA_DE_COLABORADORES = [
    "CHAPA", "NOME", "FUNÇÃO", "SEÇÃO", "SITUAÇÃO", "ADMISSÃO", "RATEIO_FUNCIONARIO", "GRPCCUSTO",
    "SEXO", "DATA LIMITE FÉRIAS", "TIPO_FUNÇÃO",
]


def montar_consulta_colaboradores(session, colaboradores):
    """Aba de consulta com TODOS os colaboradores cadastrados (DIRETO e
    INDIRETO, qualquer SITUAÇÃO) — só pra leitura, não é lida de volta na
    hora de aplicar planilha.

    RATEIO_FUNCIONARIO/GRPCCUSTO vêm da tabela Rateio (1 linha por rateio),
    não das colunas de mesmo nome em Colaborador — a importação (ver
    processar_planilha_colaboradores) só grava rateio ali, nunca no
    colaborador, então ler do colaborador deixava essas colunas sempre em
    branco aqui. Quem tem mais de um rateio aparece com os códigos juntos
    (" / "), igual a montar_planilha_ativos."""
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
    for c in colaboradores:
        rateio = rateios_por_chapa.get(c.CHAPA, {})
        linhas.append({
            "CHAPA": c.CHAPA,
            "NOME": c.NOME,
            "FUNÇÃO": c.FUNÇÃO or "",
            "TIPO_FUNÇÃO": c.TIPO_FUNÇÃO or "",
            "SEÇÃO": c.SEÇÃO_TRATADA or c.SEÇÃO or "",
            "SITUAÇÃO": c.SITUAÇÃO or "",
            "ADMISSÃO": c.ADMISSÃO,
            "RATEIO_FUNCIONARIO": " / ".join(rateio.get("rateios", [])),
            "GRPCCUSTO": " / ".join(rateio.get("grupos", [])),
            "SEXO": c.SEXO or "",
            "DATA LIMITE FÉRIAS": c.DATA_LIMITE_FERIAS,
        })
    return pd.DataFrame(linhas, columns=COLUNAS_DA_PLANILHA_DE_COLABORADORES)


# linhas do modelo que já vêm com o PROCX
LINHAS_COM_PROCX = 2000


def preencher_procx_de_tipo(aba, colunas, consultas):
    """TIPO_FUNÇÃO: o que o colaborador (pela CHAPA) já tem no cadastro; quem
    não for encontrado, VERIFICAR."""
    letra = {nome: get_column_letter(i) for i, nome in enumerate(colunas, 1)}
    chapa, tipo = letra["CHAPA"], letra["TIPO_FUNÇÃO"]
    consulta = "'Consulta Colaboradores'!"
    ultima = consultas + 1
    for n in range(2, LINHAS_COM_PROCX + 2):
        # &"" porque a chapa digitada vira número e a da consulta é texto
        aba[f"{tipo}{n}"] = (
            f'=IF({chapa}{n}="","",'
            f'_xlfn.XLOOKUP({chapa}{n}&"",{consulta}${chapa}$2:${chapa}${ultima},'
            f'{consulta}${tipo}$2:${tipo}${ultima},"VERIFICAR"))'
        )
    aba.conditional_formatting.add(
        f"{tipo}2:{tipo}{LINHAS_COM_PROCX + 1}",
        FormulaRule(
            formula=[f'{tipo}2="VERIFICAR"'],
            fill=planilhas_estilo.fundo_condicional("FDF0CD"), font=planilhas_estilo.FONTE_ALERTA,
        ),
    )


@app.route("/api/colaboradores/planilha/modelo", methods=["GET"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def baixar_modelo_planilha_colaboradores():
    """Planilha modelo (cabeçalho + 1 linha de exemplo) com as colunas que
    processar_planilha_colaboradores espera, mais a aba de apoio calculada
    a partir do cadastro real: "Consulta Colaboradores" (lista completa do
    cadastro atual)."""
    session = SessionLocal()
    try:
        colunas = COLUNAS_DA_PLANILHA_DE_COLABORADORES
        assert set(COLUNAS_OBRIGATORIAS_COLABORADORES) <= set(colunas)
        linha_exemplo = {
            "CHAPA": "12345",
            "NOME": "FULANO DE TAL",
            "FUNÇÃO": "ELETRICISTA",
            "ADMISSÃO": "01/01/2024",
            "SEÇÃO": "MA-BCB-O007M",
            "SITUAÇÃO": "ATIVO",
            "RATEIO_FUNCIONARIO": "",
            "GRPCCUSTO": "",
            "SEXO": "M",
            "DATA LIMITE FÉRIAS": "31/12/2027",
            "TIPO_FUNÇÃO": "DIRETO",
        }
        df = pd.DataFrame([linha_exemplo], columns=colunas)

        colaboradores = session.query(Colaborador).order_by(Colaborador.NOME).all()
        df_consulta = montar_consulta_colaboradores(session, colaboradores)

        buffer = io.BytesIO()
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Colaboradores")
            planilhas_estilo.estilizar_aba(
                writer.sheets["Colaboradores"],
                editaveis=colunas,
                validacoes={"TIPO_FUNÇÃO": list(TIPOS_FUNCAO_PLANILHA), "SEXO": ["F", "M"]},
                linhas_exemplo=(2,),
                largura_minima=14,
            )

            df_consulta.to_excel(writer, index=False, sheet_name="Consulta Colaboradores")
            planilhas_estilo.estilizar_aba(
                writer.sheets["Consulta Colaboradores"], consulta=True
            )

            preencher_procx_de_tipo(writer.sheets["Colaboradores"], colunas, max(len(df_consulta), 1))
            # data com cara de data nas duas abas
            for nome_aba in ("Colaboradores", "Consulta Colaboradores"):
                aba = writer.sheets[nome_aba]
                for nome_coluna in ("ADMISSÃO", "DATA LIMITE FÉRIAS"):
                    letra = get_column_letter(colunas.index(nome_coluna) + 1)
                    for celula in aba[letra][1:]:
                        celula.number_format = "DD/MM/YYYY"

            planilhas_estilo.adicionar_instrucoes(
                writer.book,
                "Cadastro de colaboradores",
                [
                    ("Para que serve", "Cadastrar colaboradores novos e atualizar os que já existem, de uma vez. Uma linha por CHAPA e rateio (quem tem mais de um rateio aparece em mais de uma linha, com a mesma CHAPA)."),
                    ("Linha de exemplo", "A linha 2 (cinza, em itálico) é só um exemplo do formato: APAGUE antes de enviar, ou o FULANO DE TAL será cadastrado."),
                    ("Obrigatórias", "CHAPA, NOME, FUNÇÃO, ADMISSÃO, SEÇÃO, SITUAÇÃO e TIPO_FUNÇÃO."),
                    ("TIPO_FUNÇÃO", "Última coluna. DIRETO (entra nas equipes e vagas) ou INDIRETO (fica fora delas). Já vem com um PROCX que busca o colaborador pela CHAPA no cadastro. Se não encontrar (pessoa nova), aparece VERIFICAR: escolha na lista."),
                    ("SEXO", "F ou M. Em branco não altera o que já está cadastrado."),
                    ("DATA LIMITE FÉRIAS", "Último dia para gozar as férias em aberto (dia/mês/ano). Em branco não altera."),
                    ("ADMISSÃO", "Data no formato dia/mês/ano (01/01/2024)."),
                    ("RATEIO e GRPCCUSTO", "Código do rateio (ex.: 2.170.05) e do grupo de centro de custo (ex.: 2.170). O sistema completa o zero final se o Excel tiver cortado (2.17 vira 2.170)."),
                    ("Aba Consulta Colaboradores", "Todo o cadastro de hoje, para consulta. Não é lida pelo sistema."),
                    ("Antes de aplicar", "Envie o arquivo na tela de Colaboradores: o sistema mostra uma prévia de quem será criado ou atualizado antes de gravar."),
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
            download_name="cadastro-colaboradores.xlsx",
        )
    except Exception as erro:
        print(f"[ERRO] baixar_modelo_planilha_colaboradores: {erro}")
        return jsonify({"erro": "Não foi possível gerar o modelo."}), 500
    finally:
        session.close()


@app.route("/api/colaboradores/planilha/previa", methods=["POST"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def prever_planilha_colaboradores():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    session = SessionLocal()
    try:
        resumo = processar_planilha_colaboradores(arquivo, session, aplicar=False)
        session.rollback()
        return jsonify(resumo)
    except ValueError as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] prever_planilha_colaboradores: {erro}")
        return jsonify({"erro": "Não foi possível analisar a planilha."}), 500
    finally:
        session.close()


@app.route("/api/colaboradores/planilha/aplicar", methods=["POST"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def aplicar_planilha_colaboradores():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return jsonify({"erro": "Arquivo não enviado."}), 400

    session = SessionLocal()
    try:
        resumo = processar_planilha_colaboradores(arquivo, session, aplicar=True)
        if resumo["erros"]:
            session.rollback()
            return jsonify({
                "erro": "A planilha tem linhas com problema. Corrija antes de aplicar.",
                "resumo": resumo,
            }), 400

        session.commit()
        return jsonify({"sucesso": True, **resumo})
    except ValueError as erro:
        session.rollback()
        return jsonify({"erro": str(erro)}), 400
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] aplicar_planilha_colaboradores: {erro}")
        return jsonify({"erro": "Não foi possível aplicar a planilha."}), 500
    finally:
        session.close()


# ============================================================
# API - CADASTRO DE COLABORADORES (inserir / editar / remover um a um)
# ============================================================
#
# Exclusivo do Administrador (GERENCIAR_COLABORADORES), igual a planilha. Usa
# as mesmas regras de normalizar_linha_colaborador: CHAPA, NOME e TIPO_FUNÇÃO
# obrigatórios. SEÇÃO_TRATADA e TIPO_CCUSTO são recalculados a cada gravação,
# com os rateios que o colaborador ficou. Afastamento continua sendo marcado
# na tela Banco de Dados (exige justificativa).

def _data_do_cadastro(valor):
    """Aceita AAAA-MM-DD (campo de data da tela) ou DD/MM/AAAA; vazio = None."""
    texto = str(valor or "").strip()
    if not texto:
        return None

    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue

    raise ValueError("ADMISSÃO inválida. Use o formato DD/MM/AAAA.")


def validar_cadastro_colaborador(dados):
    """Valida o corpo do cadastro. Devolve (campos, rateios, erro).

    `campos` traz a chave "chapa" mais as colunas de Colaborador; `rateios`
    é uma lista de (RATEIO_FUNCIONARIO, GRPCCUSTO) sem repetições, com ao
    menos um item (o rateio é obrigatório, como CHAPA, NOME e TIPO_FUNÇÃO).
    """
    def texto(chave):
        valor = str(dados.get(chave) or "").strip()
        return valor or None

    chapa = texto("chapa")
    if not chapa:
        return None, None, "CHAPA não informada."
    if chapa.endswith(".0"):
        chapa = chapa[:-2]

    nome = texto("nome")
    if not nome:
        return None, None, "NOME não informado."

    tipo_funcao = (texto("tipo_funcao") or "").upper()
    if not tipo_funcao:
        return None, None, "TIPO_FUNÇÃO não informado."
    if tipo_funcao not in ("DIRETO", "INDIRETO"):
        return None, None, "TIPO_FUNÇÃO deve ser DIRETO ou INDIRETO."

    try:
        admissao = _data_do_cadastro(dados.get("admissao"))
    except ValueError as erro:
        return None, None, str(erro)

    # quem não manda o campo (chamada antiga) não apaga o que está gravado
    extras = {}
    if "data_limite_ferias" in dados:
        try:
            extras["DATA_LIMITE_FERIAS"] = _data_do_cadastro(dados.get("data_limite_ferias"))
        except ValueError:
            return None, None, "DATA LIMITE FÉRIAS inválida. Use o formato DD/MM/AAAA."

    rateios = []
    for item in dados.get("rateios") or []:
        if not isinstance(item, dict):
            continue
        rateio = str(item.get("rateio") or "").strip()
        grupo = codigo_grupo_ccusto(item.get("grpccusto"))
        if rateio and (rateio, grupo) not in rateios:
            rateios.append((rateio, grupo))

    if not rateios:
        return None, None, "RATEIO não informado. Informe ao menos um rateio."

    campos = {
        **extras,
        "chapa": chapa,
        "NOME": nome,
        "FUNÇÃO": texto("funcao"),
        "ADMISSÃO": admissao,
        "SEÇÃO": texto("secao"),
        "SITUAÇÃO": texto("situacao"),
        "TIPO_FUNÇÃO": tipo_funcao,
    }
    return campos, rateios, None


def _json_cadastro_colaborador(colaborador, rateios, alocado, vinculo_indireto=None):
    """vinculo_indireto: (setor_indireto, lidera_indiretos) da página Indiretos."""
    setor_indireto, lidera_indiretos = vinculo_indireto or ("", False)
    return {
        "chapa": str(colaborador.CHAPA).strip(),
        "nome": colaborador.NOME or "",
        "funcao": colaborador.FUNÇÃO or "",
        "secao": colaborador.SEÇÃO or "",
        "situacao": colaborador.SITUAÇÃO or "",
        "admissao": colaborador.ADMISSÃO.isoformat() if colaborador.ADMISSÃO else "",
        "data_limite_ferias": (
            colaborador.DATA_LIMITE_FERIAS.isoformat() if colaborador.DATA_LIMITE_FERIAS else ""
        ),
        "tipo_funcao": colaborador.TIPO_FUNÇÃO or "",
        "secao_tratada": colaborador.SEÇÃO_TRATADA or "",
        "tipo_ccusto": colaborador.TIPO_CCUSTO or "",
        "afastado": bool(colaborador.AFASTADO),
        "alocado": alocado,
        "setor_indireto": setor_indireto,
        "lidera_indiretos": lidera_indiretos,
        "rateios": [{"rateio": r or "", "grpccusto": g or ""} for r, g in rateios],
    }


def _gravar_rateios_colaborador(session, colaborador, rateios):
    """Troca os rateios do colaborador pelos informados e recalcula
    SEÇÃO_TRATADA e TIPO_CCUSTO."""
    session.query(Rateio).filter(Rateio.CHAPA == colaborador.CHAPA).delete(
        synchronize_session=False
    )
    for rateio, grupo in rateios:
        session.add(Rateio(
            CHAPA=colaborador.CHAPA,
            RATEIO_FUNCIONARIO=rateio,
            GRPCCUSTO=grupo,
        ))

    colaborador.SEÇÃO_TRATADA = secao_tratada(colaborador.SEÇÃO)
    colaborador.TIPO_CCUSTO = tipos_ccusto_dos_rateios([r for r, _ in rateios])


@app.route("/api/colaboradores/cadastro", methods=["GET"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def listar_cadastro_colaboradores():
    session = SessionLocal()
    try:
        rateios_por_chapa = {}
        for r in session.query(Rateio).order_by(Rateio.id).all():
            rateios_por_chapa.setdefault(r.CHAPA, []).append(
                (r.RATEIO_FUNCIONARIO, r.GRPCCUSTO)
            )

        chapas_alocadas = chapas_alocadas_do_banco(session)
        # vínculo com a página Indiretos (setor onde está / responsável por alguém)
        indiretos = {a.CHAPA: a for a in session.query(AlocacaoIndireto).all()}
        lideres_indiretos = {a.RESPONSAVEL_CHAPA for a in indiretos.values() if a.RESPONSAVEL_CHAPA}

        def vinculo_indireto(c):
            a = indiretos.get(c.CHAPA)
            return (f"{a.SETOR} · {a.BASE}" if a else "", c.CHAPA in lideres_indiretos)

        return jsonify([
            _json_cadastro_colaborador(
                c,
                rateios_por_chapa.get(c.CHAPA, []),
                str(c.CHAPA).strip() in chapas_alocadas,
                vinculo_indireto(c),
            )
            for c in session.query(Colaborador).order_by(Colaborador.NOME).all()
        ])
    except Exception as erro:
        print(f"[ERRO] listar_cadastro_colaboradores: {erro}")
        return jsonify({"erro": "Não foi possível carregar o cadastro."}), 500
    finally:
        session.close()


@app.route("/api/colaboradores/cadastro", methods=["POST"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def criar_colaborador_cadastro():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    campos, rateios, erro_validacao = validar_cadastro_colaborador(dados)
    if erro_validacao:
        return jsonify({"erro": erro_validacao}), 400

    session = SessionLocal()
    try:
        chapa = campos.pop("chapa")
        if session.query(Colaborador).filter(Colaborador.CHAPA == chapa).first():
            return jsonify({"erro": f"Já existe um colaborador com a CHAPA {chapa}."}), 409

        colaborador = Colaborador(CHAPA=chapa, **campos)
        session.add(colaborador)
        _gravar_rateios_colaborador(session, colaborador, rateios)
        session.commit()

        return jsonify({
            "sucesso": True,
            "mensagem": "Colaborador cadastrado.",
            "colaborador": _json_cadastro_colaborador(colaborador, rateios, False),
        }), 201
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Já existe um colaborador com essa CHAPA."}), 409
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] criar_colaborador_cadastro: {erro}")
        return jsonify({"erro": "Não foi possível cadastrar o colaborador."}), 500
    finally:
        session.close()


@app.route("/api/colaboradores/cadastro/<chapa>", methods=["PUT"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def editar_colaborador_cadastro(chapa):
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    campos, rateios, erro_validacao = validar_cadastro_colaborador(dados)
    if erro_validacao:
        return jsonify({"erro": erro_validacao}), 400

    session = SessionLocal()
    try:
        colaborador = session.query(Colaborador).filter(Colaborador.CHAPA == chapa).first()
        if not colaborador:
            return jsonify({"erro": "Colaborador não encontrado."}), 404

        nova_chapa = campos.pop("chapa")
        alocacao = session.query(MembroEquipe).filter(MembroEquipe.CHAPA == chapa).first()

        # virou indireto: sai da vaga e fica livre para o setor (ver liberar_vagas)
        liberadas = []
        if campos["TIPO_FUNÇÃO"] == "INDIRETO" and alocacao:
            liberadas = liberar_vagas(session, [chapa])
            alocacao = None
        if campos["TIPO_FUNÇÃO"] == "DIRETO":
            apagar_alocacao_de_indireto(session, [chapa])

        if nova_chapa != chapa:
            if session.query(Colaborador).filter(Colaborador.CHAPA == nova_chapa).first():
                return jsonify({"erro": f"Já existe um colaborador com a CHAPA {nova_chapa}."}), 409

            # Trocar a matrícula mantém os vínculos porque é a mesma pessoa.
            # Com o nome trocado junto, poderia ser outra pessoa herdando a
            # equipe, o setor e os subordinados da anterior.
            if normalizar(campos["NOME"]) != normalizar(colaborador.NOME or ""):
                return jsonify({
                    "erro": "Não é possível trocar a CHAPA e o NOME ao mesmo tempo. "
                            "Se for a mesma pessoa, troque um de cada vez; "
                            "se for outra pessoa, faça um novo cadastro."
                }), 409

            # Membro, rateio e indiretos apontam para Colaborador.CHAPA sem ON
            # UPDATE CASCADE, então a chapa não pode ser trocada no lugar: cria
            # o registro novo com os mesmos dados, move as referências e só
            # então apaga o antigo.
            novo = Colaborador(CHAPA=nova_chapa, **{
                coluna.key: getattr(colaborador, coluna.key)
                for coluna in Colaborador.__table__.columns
                if coluna.key not in ("id", "CHAPA")
            })
            session.add(novo)
            session.flush()
            session.query(MembroEquipe).filter(MembroEquipe.CHAPA == chapa).update(
                {MembroEquipe.CHAPA: nova_chapa}, synchronize_session=False
            )
            session.query(Rateio).filter(Rateio.CHAPA == chapa).update(
                {Rateio.CHAPA: nova_chapa}, synchronize_session=False
            )
            for coluna in (
                AlocacaoIndireto.CHAPA,
                AlocacaoIndireto.RESPONSAVEL_CHAPA,
                SetorGerencia.RESPONSAVEL_CHAPA,
                SetorGerencia.GERENTE_CHAPA,
                VagaIndireto.RESPONSAVEL_CHAPA,
                Usuario.CHAPA,
            ):
                session.query(coluna.class_).filter(coluna == chapa).update(
                    {coluna: nova_chapa}, synchronize_session=False
                )
            mover_documentos(session, chapa, nova_chapa)
            session.expire(colaborador, ["rateios"])
            session.delete(colaborador)
            colaborador = novo

        if (colaborador.TIPO_FUNÇÃO or "").strip().upper() != campos["TIPO_FUNÇÃO"]:
            colaborador.TIPO_FUNÇÃO_ALTERADO_POR = (auth.usuario_logado() or {}).get("usuario")
            colaborador.TIPO_FUNÇÃO_ALTERADO_EM = datetime.now(timezone.utc)

        for campo, valor in campos.items():
            setattr(colaborador, campo, valor)
        _gravar_rateios_colaborador(session, colaborador, rateios)
        session.commit()

        return jsonify({
            "sucesso": True,
            "mensagem": "Colaborador atualizado." + texto_vagas_liberadas(liberadas),
            "vagas_liberadas": liberadas,
            "colaborador": _json_cadastro_colaborador(colaborador, rateios, bool(alocacao)),
        })
    except IntegrityError:
        session.rollback()
        return jsonify({"erro": "Já existe um colaborador com essa CHAPA."}), 409
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] editar_colaborador_cadastro: {erro}")
        return jsonify({"erro": "Não foi possível atualizar o colaborador."}), 500
    finally:
        session.close()


def dependentes_nos_indiretos(session, chapas):
    """Quantas pessoas (fora as próprias chapas) respondem a estas chapas na
    página Indiretos, e quantas ligações de setor no organograma geral elas têm."""
    subordinados = (
        session.query(AlocacaoIndireto)
        .filter(
            AlocacaoIndireto.RESPONSAVEL_CHAPA.in_(chapas),
            AlocacaoIndireto.CHAPA.notin_(chapas),
        )
        .count()
    )
    setores = (
        session.query(SetorGerencia)
        .filter(
            SetorGerencia.GERENTE_CHAPA.in_(chapas)
            | SetorGerencia.RESPONSAVEL_CHAPA.in_(chapas)
        )
        .count()
    )
    return subordinados, setores


def desligar_dos_indiretos(session, chapas):
    """Quem some do cadastro não pode continuar como chefe de ninguém: os
    subordinados ficam sem responsável, em vez de apontar para chapa inexistente."""
    session.query(AlocacaoIndireto).filter(
        AlocacaoIndireto.RESPONSAVEL_CHAPA.in_(chapas),
        AlocacaoIndireto.CHAPA.notin_(chapas),
    ).update({AlocacaoIndireto.RESPONSAVEL_CHAPA: None}, synchronize_session=False)
    session.query(SetorGerencia).filter(
        SetorGerencia.GERENTE_CHAPA.in_(chapas)
        | SetorGerencia.RESPONSAVEL_CHAPA.in_(chapas)
    ).delete(synchronize_session=False)
    # a vaga vazia desenhada abaixo dele volta para a caixa "Vagas vazias"
    session.query(VagaIndireto).filter(VagaIndireto.RESPONSAVEL_CHAPA.in_(chapas)).update(
        {VagaIndireto.RESPONSAVEL_CHAPA: None}, synchronize_session=False
    )


@app.route("/api/colaboradores/cadastro/<chapa>", methods=["DELETE"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def remover_colaborador_cadastro(chapa):
    # ?desalocar=1: confirma que a vaga ocupada por ele deve ser liberada
    desalocar = request.args.get("desalocar") == "1"
    # ?confirmar_subordinados=1: confirma que quem responde a ele fica sem chefe
    confirmar_subordinados = request.args.get("confirmar_subordinados") == "1"

    session = SessionLocal()
    try:
        colaborador = session.query(Colaborador).filter(Colaborador.CHAPA == chapa).first()
        if not colaborador:
            return jsonify({"erro": "Colaborador não encontrado."}), 404

        alocacao = session.query(MembroEquipe).filter(MembroEquipe.CHAPA == chapa).first()
        if alocacao and not desalocar:
            return jsonify({
                "erro": "Este colaborador está alocado em uma equipe.",
                "alocado": True,
            }), 409

        subordinados, setores = dependentes_nos_indiretos(session, [chapa])
        if (subordinados or setores) and not confirmar_subordinados:
            return jsonify({
                "erro": "Este colaborador tem pessoas ou setores ligados a ele na página Indiretos.",
                "subordinados": subordinados,
                "setores": setores,
            }), 409

        if alocacao:
            session.delete(alocacao)
            session.flush()

        desligar_dos_indiretos(session, [chapa])

        # os rateios saem junto (cascade em Colaborador.rateios)
        session.delete(colaborador)
        session.commit()

        return jsonify({"sucesso": True, "mensagem": "Colaborador removido."})
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] remover_colaborador_cadastro: {erro}")
        return jsonify({"erro": "Não foi possível remover o colaborador."}), 500
    finally:
        session.close()


# ------------------------------------------------------------
# Em massa: editar / excluir vários colaboradores de uma vez
# ------------------------------------------------------------

LIMITE_MASSA_COLABORADORES = 2000


def _chapas_da_massa(dados):
    """Lista de chapas (sem repetição, na ordem) do corpo, ou None."""
    bruto = dados.get("chapas")
    if not isinstance(bruto, list):
        return None

    chapas = []
    for item in bruto:
        chapa = str(item or "").strip()
        if chapa and chapa not in chapas:
            chapas.append(chapa)
    return chapas


def validar_edicao_massa(dados):
    """Só o que foi preenchido é alterado; vazio = não mexe. Devolve
    (alteracoes, rateios, erro): `alteracoes` com as colunas de Colaborador a
    trocar e `rateios` None (não mexe) ou a lista que substitui os atuais."""
    def texto(chave):
        return str(dados.get(chave) or "").strip() or None

    alteracoes = {}

    for chave, coluna in (("funcao", "FUNÇÃO"), ("secao", "SEÇÃO"), ("situacao", "SITUAÇÃO")):
        valor = texto(chave)
        if valor:
            alteracoes[coluna] = valor

    tipo_funcao = (texto("tipo_funcao") or "").upper()
    if tipo_funcao:
        if tipo_funcao not in ("DIRETO", "INDIRETO"):
            return None, None, "TIPO_FUNÇÃO deve ser DIRETO ou INDIRETO."
        alteracoes["TIPO_FUNÇÃO"] = tipo_funcao

    try:
        admissao = _data_do_cadastro(dados.get("admissao"))
    except ValueError as erro:
        return None, None, str(erro)
    if admissao:
        alteracoes["ADMISSÃO"] = admissao

    rateios = None
    if dados.get("rateios") is not None:
        rateios = []
        for item in dados.get("rateios") or []:
            if not isinstance(item, dict):
                continue
            rateio = str(item.get("rateio") or "").strip()
            grupo = codigo_grupo_ccusto(item.get("grpccusto"))
            if rateio and (rateio, grupo) not in rateios:
                rateios.append((rateio, grupo))
        if not rateios:
            return None, None, "RATEIO não informado. Informe ao menos um rateio."

    if not alteracoes and rateios is None:
        return None, None, "Preencha ao menos um campo para alterar."

    return alteracoes, rateios, None


@app.route("/api/colaboradores/cadastro/editar-massa", methods=["POST"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def editar_colaboradores_massa():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    chapas = _chapas_da_massa(dados)
    if not chapas:
        return jsonify({"erro": "Selecione ao menos um colaborador."}), 400
    if len(chapas) > LIMITE_MASSA_COLABORADORES:
        return jsonify({"erro": f"Selecione no máximo {LIMITE_MASSA_COLABORADORES} colaboradores por vez."}), 400

    alteracoes, rateios, erro_validacao = validar_edicao_massa(dados)
    if erro_validacao:
        return jsonify({"erro": erro_validacao}), 400

    session = SessionLocal()
    try:
        colaboradores = (
            session.query(Colaborador).filter(Colaborador.CHAPA.in_(chapas)).all()
        )
        if len(colaboradores) != len(chapas):
            return jsonify({"erro": "Algum colaborador selecionado não existe mais. Atualize a lista."}), 404

        # mesma regra da edição individual: quem vira indireto sai da vaga
        liberadas = []
        if alteracoes.get("TIPO_FUNÇÃO") == "INDIRETO":
            liberadas = liberar_vagas(session, chapas)
        elif alteracoes.get("TIPO_FUNÇÃO") == "DIRETO":
            apagar_alocacao_de_indireto(session, chapas)

        # só a seção mudou: o TIPO_CCUSTO continua vindo dos rateios atuais
        rateios_atuais = {}
        if rateios is None and "SEÇÃO" in alteracoes:
            for r in session.query(Rateio).filter(Rateio.CHAPA.in_(chapas)).all():
                if r.RATEIO_FUNCIONARIO:
                    rateios_atuais.setdefault(r.CHAPA, []).append(r.RATEIO_FUNCIONARIO)

        usuario = (auth.usuario_logado() or {}).get("usuario")
        agora = datetime.now(timezone.utc)

        for colaborador in colaboradores:
            mudou_tipo = (
                "TIPO_FUNÇÃO" in alteracoes
                and (colaborador.TIPO_FUNÇÃO or "").strip().upper() != alteracoes["TIPO_FUNÇÃO"]
            )
            for coluna, valor in alteracoes.items():
                setattr(colaborador, coluna, valor)
            if mudou_tipo:
                colaborador.TIPO_FUNÇÃO_ALTERADO_POR = usuario
                colaborador.TIPO_FUNÇÃO_ALTERADO_EM = agora

            if rateios is not None:
                _gravar_rateios_colaborador(session, colaborador, rateios)
            elif "SEÇÃO" in alteracoes:
                colaborador.SEÇÃO_TRATADA = secao_tratada(colaborador.SEÇÃO)
                colaborador.TIPO_CCUSTO = tipos_ccusto_dos_rateios(
                    rateios_atuais.get(colaborador.CHAPA, [])
                )

        session.commit()
        return jsonify({
            "sucesso": True,
            "mensagem": f"{len(colaboradores)} colaborador(es) atualizado(s)."
                        + texto_vagas_liberadas(liberadas),
            "vagas_liberadas": liberadas,
            "total": len(colaboradores),
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] editar_colaboradores_massa: {erro}")
        return jsonify({"erro": "Não foi possível atualizar os colaboradores."}), 500
    finally:
        session.close()


@app.route("/api/colaboradores/cadastro/excluir-massa", methods=["POST"])
@exige_permissao(auth.GERENCIAR_COLABORADORES)
def excluir_colaboradores_massa():
    dados = corpo_json()
    if not dados:
        return jsonify({"erro": "Dados não enviados."}), 400

    chapas = _chapas_da_massa(dados)
    if not chapas:
        return jsonify({"erro": "Selecione ao menos um colaborador."}), 400
    if len(chapas) > LIMITE_MASSA_COLABORADORES:
        return jsonify({"erro": f"Selecione no máximo {LIMITE_MASSA_COLABORADORES} colaboradores por vez."}), 400

    desalocar = dados.get("desalocar") is True

    session = SessionLocal()
    try:
        alocadas = sorted(set(chapas) & chapas_alocadas_do_banco(session))

        if alocadas and not desalocar:
            return jsonify({
                "erro": f"{len(alocadas)} colaborador(es) selecionado(s) estão alocados em equipes.",
                "alocados": len(alocadas),
            }), 409

        subordinados, setores = dependentes_nos_indiretos(session, chapas)
        if (subordinados or setores) and dados.get("confirmar_subordinados") is not True:
            return jsonify({
                "erro": "Os colaboradores selecionados têm pessoas ou setores ligados a eles na página Indiretos.",
                "subordinados": subordinados,
                "setores": setores,
            }), 409

        if alocadas:
            session.query(MembroEquipe).filter(MembroEquipe.CHAPA.in_(alocadas)).delete(
                synchronize_session=False
            )

        desligar_dos_indiretos(session, chapas)

        session.query(Rateio).filter(Rateio.CHAPA.in_(chapas)).delete(synchronize_session=False)
        removidos = session.query(Colaborador).filter(Colaborador.CHAPA.in_(chapas)).delete(
            synchronize_session=False
        )
        session.commit()

        return jsonify({
            "sucesso": True,
            "mensagem": f"{removidos} colaborador(es) removido(s).",
            "total": removidos,
        })
    except Exception as erro:
        session.rollback()
        print(f"[ERRO] excluir_colaboradores_massa: {erro}")
        return jsonify({"erro": "Não foi possível remover os colaboradores."}), 500
    finally:
        session.close()
