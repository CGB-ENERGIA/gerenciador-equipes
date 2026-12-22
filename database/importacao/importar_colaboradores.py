import re
from pathlib import Path

import pandas as pd

from database.database import SessionLocal
from database.depara import secao_tratada, tipos_ccusto_dos_rateios
from sqlalchemy.orm import joinedload

from database.models import (
    AlocacaoIndireto,
    Colaborador,
    ComposicaoEquipe,
    MembroEquipe,
    Rateio,
)


ARQUIVO_EXCEL = Path(__file__).resolve().parent / "cadastro.xlsx"

COLUNAS_OBRIGATORIAS = (
    "CHAPA", "NOME", "FUNÇÃO", "ADMISSÃO", "SEÇÃO", "SITUAÇÃO", "TIPO_FUNÇÃO",
)

TIPOS_FUNCAO_VALIDOS = ("DIRETO", "INDIRETO")


def codigo_grupo_ccusto(valor):
    """GRPCCUSTO como texto, sempre com 3 casas depois do ponto ("2.170").

    No Excel o código costuma estar gravado como NÚMERO e só aparece com três
    casas por causa da formatação da célula: 2.170 e 2.17 são o mesmo número,
    então a leitura devolvia "2.17" (e "2.100" viraria "2.1"). Os códigos de
    grupo têm sempre 3 dígitos depois do ponto (2.127, 2.169, 2.170...), então
    completar com zeros à direita devolve o código original. Vale para o que
    vem da planilha e para o que vem das telas.
    """
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return None
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return f"{float(valor):.3f}"
    texto = str(valor).strip()
    if not texto:
        return None
    if re.fullmatch(r"\d+\.\d{1,2}", texto):
        inteiro, decimais = texto.split(".")
        return f"{inteiro}.{decimais.ljust(3, '0')}"
    return texto


def normalizar_linha_colaborador(linha):
    """Le e valida uma linha do Excel de cadastro. Devolve (dados, erro).

    Reaproveitada tanto pelo script standalone quanto pelos endpoints web
    (previa/aplicar), para as duas vias terem exatamente a mesma regra.
    """
    chapa_bruta = linha.get("CHAPA")
    if chapa_bruta is None or (isinstance(chapa_bruta, float) and pd.isna(chapa_bruta)):
        return None, "CHAPA não informada."

    chapa = str(chapa_bruta).strip()
    if chapa.endswith(".0"):
        chapa = chapa[:-2]
    if not chapa:
        return None, "CHAPA não informada."

    nome_bruto = linha.get("NOME")
    if nome_bruto is None or (isinstance(nome_bruto, float) and pd.isna(nome_bruto)) or not str(nome_bruto).strip():
        return None, "NOME não informado."

    tipo_funcao_bruto = linha.get("TIPO_FUNÇÃO")
    if (
        tipo_funcao_bruto is None
        or (isinstance(tipo_funcao_bruto, float) and pd.isna(tipo_funcao_bruto))
        or not str(tipo_funcao_bruto).strip()
    ):
        return None, "TIPO_FUNÇÃO não informado."
    tipo_funcao = str(tipo_funcao_bruto).strip().upper()
    if tipo_funcao == "VERIFICAR":
        return None, "TIPO_FUNÇÃO está como VERIFICAR: escolha DIRETO ou INDIRETO."
    if tipo_funcao not in TIPOS_FUNCAO_VALIDOS:
        return None, f"TIPO_FUNÇÃO deve ser {' ou '.join(TIPOS_FUNCAO_VALIDOS)}."

    bruto = linha.get("ADMISSÃO")
    admissao = pd.to_datetime(bruto, dayfirst=True, errors="coerce")
    if pd.isna(admissao):
        # em branco apaga a data; escrita errada é erro, e não "sem data"
        if bruto is not None and not pd.isna(bruto) and str(bruto).strip():
            return None, "ADMISSÃO inválida. Use o formato DD/MM/AAAA."
        admissao = None
    else:
        admissao = admissao.date()

    rateio_funcionario = linha.get("RATEIO_FUNCIONARIO")
    rateio_funcionario = (
        None if pd.isna(rateio_funcionario) else str(rateio_funcionario).strip()
    )
    if rateio_funcionario == "":
        rateio_funcionario = None

    grpccusto = codigo_grupo_ccusto(linha.get("GRPCCUSTO"))

    def texto(valor):
        if valor is None or (isinstance(valor, float) and pd.isna(valor)):
            return None
        return str(valor).strip()

    # opcionais: coluna ausente ou célula em branco não mexe no que já existe
    opcionais = {}
    sexo = (texto(linha.get("SEXO")) or "").upper()
    if sexo:
        if sexo not in ("F", "M"):
            return None, "SEXO deve ser F ou M."
        opcionais["SEXO"] = sexo
    bruto = linha.get("DATA LIMITE FÉRIAS")
    if texto(bruto):
        limite = pd.to_datetime(bruto, dayfirst=True, errors="coerce")
        if pd.isna(limite):
            return None, "DATA LIMITE FÉRIAS inválida. Use o formato DD/MM/AAAA."
        opcionais["DATA_LIMITE_FERIAS"] = limite.date()

    return {
        **opcionais,
        "chapa": chapa,
        "NOME": texto(linha.get("NOME")),
        "FUNÇÃO": texto(linha.get("FUNÇÃO")),
        "ADMISSÃO": admissao,
        "SEÇÃO": texto(linha.get("SEÇÃO")),
        "SITUAÇÃO": texto(linha.get("SITUAÇÃO")),
        "TIPO_FUNÇÃO": tipo_funcao,
        "rateio_funcionario": rateio_funcionario,
        "grpccusto": grpccusto,
    }, None


RÓTULOS_CAMPOS = {
    "NOME": "Nome",
    "FUNÇÃO": "Função",
    "ADMISSÃO": "Admissão",
    "SEÇÃO": "Seção",
    "SITUAÇÃO": "Situação",
    "TIPO_FUNÇÃO": "Tipo de Função",
    "SEXO": "Sexo",
    "DATA_LIMITE_FERIAS": "Data Limite Férias",
}


def _texto_exibicao(valor):
    """Formata um valor de campo (string, date ou None) pro 'de-para' que a
    tela de Usuários mostra — sempre texto, nunca objeto date/None cru."""
    if valor is None:
        return "—"
    if hasattr(valor, "strftime"):
        return valor.strftime("%d/%m/%Y")
    return str(valor)


def processar_planilha_colaboradores(arquivo, session, aplicar):
    """Le a planilha inteira e faz o upsert de todos os colaboradores/rateios
    na sessao dada, em lote — nao linha a linha.

    A planilha real (cadastro.xlsx) tem uma linha por CHAPA+rateio, entao um
    cadastro de ~1200 colaboradores facilmente passa de 1200 linhas. A versao
    anterior fazia 1 SELECT + 1 flush por linha (contra o Postgres remoto, sem
    banco local de desenvolvimento), o que estourava o timeout do navegador antes de
    terminar. Aqui a busca dos colaboradores/rateios existentes e feita uma
    unica vez (2 SELECTs com IN, nao N), e o flush por linha foi removido —
    ele so existia para o Rateio enxergar o id do Colaborador recem-criado,
    mas Rateio.CHAPA referencia Colaborador.CHAPA (a chave de negocio, nao o
    id serial), entao o flush nunca foi necessario.

    aplicar=False roda a mesma lógica de upsert mas o chamador é quem decide
    se comita ou dá rollback (usado para gerar uma prévia sem gravar nada).
    Devolve um resumo com contagens (por CHAPA unica, nao por linha — uma
    chapa com 3 linhas de rateio conta 1 vez em criados/atualizados) e erros
    por linha.
    """
    try:
        df = pd.read_excel(arquivo)
    except Exception as erro:
        raise ValueError(f"Não foi possível ler a planilha: {erro}")

    colunas = {str(c).strip() for c in df.columns}
    faltando = [c for c in COLUNAS_OBRIGATORIAS if c not in colunas]
    if faltando:
        raise ValueError(f"A planilha precisa das colunas {', '.join(faltando)}.")

    resumo = {
        "criados": 0,
        "atualizados": 0,
        "rateios_novos": 0,
        "rateios_removidos": 0,
        "erros": [],
        # "de-para" pra tela de Usuários: 1 entrada por CHAPA (nao por linha
        # de rateio), pra clicar no chip "novos"/"atualizados" e ver o que
        # mudou de fato
        "detalhes_criados": [],
        "detalhes_atualizados": [],
        "detalhes_rateios": [],
        "detalhes_rateios_removidos": [],
        # quem virou INDIRETO ocupando uma vaga: a vaga é liberada, como na
        # edição pela tela (ver liberar_vagas em nucleo/equipes.py)
        "vagas_liberadas": 0,
        "detalhes_vagas_liberadas": [],
    }

    def _celula(linha, coluna):
        """Valor cru de uma célula, já como texto — usado só pra IDENTIFICAR a
        linha com erro na tela (a linha nem passou pela normalização)."""
        valor = linha.get(coluna)
        if valor is None or (isinstance(valor, float) and pd.isna(valor)):
            return ""
        texto = str(valor).strip()
        return texto[:-2] if texto.endswith(".0") else texto

    linhas_validas = []
    for indice, linha in df.iterrows():
        numero = int(indice) + 2
        # o modelo traz o PROCX pronto nas linhas ainda em branco
        if not any(_celula(linha, c) for c in ("CHAPA", "NOME", "FUNÇÃO")):
            continue
        dados, erro = normalizar_linha_colaborador(linha)
        if erro:
            resumo["erros"].append({
                "linha": numero,
                "erro": erro,
                "chapa": _celula(linha, "CHAPA"),
                "nome": _celula(linha, "NOME"),
                "secao": _celula(linha, "SEÇÃO"),
            })
            continue
        linhas_validas.append(dados)

    if not linhas_validas:
        return resumo

    chapas = {dados["chapa"] for dados in linhas_validas}

    colaboradores_existentes = {
        c.CHAPA: c
        for c in session.query(Colaborador).filter(Colaborador.CHAPA.in_(chapas)).all()
    }

    # Rateio informado na planilha SUBSTITUI o que o colaborador tinha: quem era
    # rateado em 2.169.04 e 2.127.01 e agora vem só com 2.127.01 fica só com
    # esse. Chapa sem nenhum rateio na planilha (célula em branco) não mexe
    # nos rateios que já existem — só o que é informado atualiza.
    rateios_da_planilha = {}
    for dados in linhas_validas:
        if dados["rateio_funcionario"]:
            rateios_da_planilha.setdefault(dados["chapa"], set()).add(
                (dados["rateio_funcionario"], dados["grpccusto"])
            )

    rateios_existentes = set()
    codigos_rateio_por_chapa = {}
    for r in session.query(Rateio).filter(Rateio.CHAPA.in_(chapas)).all():
        informados = rateios_da_planilha.get(r.CHAPA)
        if informados is not None and (r.RATEIO_FUNCIONARIO, r.GRPCCUSTO) not in informados:
            session.delete(r)
            resumo["rateios_removidos"] += 1
            resumo["detalhes_rateios_removidos"].append({
                "chapa": r.CHAPA,
                "nome": getattr(colaboradores_existentes.get(r.CHAPA), "NOME", "") or "",
                "rateio": r.RATEIO_FUNCIONARIO or "—",
                "grpccusto": r.GRPCCUSTO or "—",
            })
            continue
        rateios_existentes.add((r.CHAPA, r.RATEIO_FUNCIONARIO, r.GRPCCUSTO))
        # CHAPA -> códigos de rateio (existentes que ficam + os que essa
        # planilha for adicionar), pra calcular TIPO_CCUSTO com TODOS os
        # rateios do colaborador no final — não só o primeiro.
        if r.RATEIO_FUNCIONARIO:
            codigos_rateio_por_chapa.setdefault(r.CHAPA, []).append(r.RATEIO_FUNCIONARIO)

    chapas_ja_contadas = set()
    rateios_ja_adicionados = set()

    for dados in linhas_validas:
        chapa = dados["chapa"]
        campos = {
            campo: dados[campo]
            for campo in (
                "NOME", "FUNÇÃO", "ADMISSÃO", "SEÇÃO", "SITUAÇÃO", "TIPO_FUNÇÃO", "SEXO", "DATA_LIMITE_FERIAS",
            )
            if campo in dados
        }

        primeira_vez = chapa not in chapas_ja_contadas
        colaborador = colaboradores_existentes.get(chapa)
        if colaborador:
            if primeira_vez:
                mudancas = [
                    {
                        "campo": RÓTULOS_CAMPOS[campo],
                        "de": _texto_exibicao(getattr(colaborador, campo)),
                        "para": _texto_exibicao(valor),
                    }
                    for campo, valor in campos.items()
                    if getattr(colaborador, campo) != valor
                ]
                resumo["detalhes_atualizados"].append({
                    "chapa": chapa,
                    "nome": campos["NOME"] or colaborador.NOME or "",
                    "mudancas": mudancas,
                })

            for campo, valor in campos.items():
                setattr(colaborador, campo, valor)
            if primeira_vez:
                resumo["atualizados"] += 1
        else:
            colaborador = Colaborador(CHAPA=chapa, **campos)
            session.add(colaborador)
            colaboradores_existentes[chapa] = colaborador
            if primeira_vez:
                resumo["criados"] += 1
                resumo["detalhes_criados"].append({
                    "chapa": chapa,
                    "nome": campos["NOME"] or "",
                    "funcao": campos["FUNÇÃO"] or "",
                    "secao": campos["SEÇÃO"] or "",
                    "situacao": campos["SITUAÇÃO"] or "",
                    "tipo_funcao": campos["TIPO_FUNÇÃO"] or "",
                    "admissao": _texto_exibicao(campos["ADMISSÃO"]),
                })

        chapas_ja_contadas.add(chapa)

        if dados["rateio_funcionario"]:
            chave = (chapa, dados["rateio_funcionario"], dados["grpccusto"])
            if chave not in rateios_existentes and chave not in rateios_ja_adicionados:
                session.add(Rateio(
                    CHAPA=chapa,
                    RATEIO_FUNCIONARIO=dados["rateio_funcionario"],
                    GRPCCUSTO=dados["grpccusto"],
                ))
                rateios_ja_adicionados.add(chave)
                codigos_rateio_por_chapa.setdefault(chapa, []).append(
                    dados["rateio_funcionario"]
                )
                resumo["rateios_novos"] += 1
                resumo["detalhes_rateios"].append({
                    "chapa": chapa,
                    "nome": campos["NOME"] or "",
                    "rateio": dados["rateio_funcionario"],
                    "grpccusto": dados["grpccusto"] or "—",
                })

    indiretos = [
        chapa for chapa in chapas_ja_contadas
        if colaboradores_existentes[chapa].TIPO_FUNÇÃO == "INDIRETO"
    ]
    if indiretos:
        membros = (
            session.query(MembroEquipe)
            .options(joinedload(MembroEquipe.composicao).joinedload(ComposicaoEquipe.equipe))
            .filter(MembroEquipe.CHAPA.in_(indiretos))
            .all()
        )
        for membro in membros:
            equipe = membro.composicao.equipe if membro.composicao else None
            resumo["detalhes_vagas_liberadas"].append({
                "chapa": membro.CHAPA,
                "nome": colaboradores_existentes[membro.CHAPA].NOME or "",
                "equipe": equipe.PREFIXO if equipe else "",
                "base": equipe.BASE if equipe else "",
            })
            session.delete(membro)
        resumo["vagas_liberadas"] = len(membros)

    # quem virou DIRETO perde a alocação de indireto (ver
    # apagar_alocacao_de_indireto em nucleo/equipes.py)
    diretos = [
        chapa for chapa in chapas_ja_contadas
        if colaboradores_existentes[chapa].TIPO_FUNÇÃO == "DIRETO"
    ]
    if diretos:
        session.query(AlocacaoIndireto).filter(
            AlocacaoIndireto.CHAPA.in_(diretos)
        ).delete(synchronize_session=False)

    # SEÇÃO_TRATADA e TIPO_CCUSTO por último, com TODOS os rateios de cada
    # colaborador já resolvidos (os que a planilha trouxe + os que já
    # existiam) — ver database/depara.py.
    for chapa in chapas_ja_contadas:
        colaborador = colaboradores_existentes[chapa]
        colaborador.SEÇÃO_TRATADA = secao_tratada(colaborador.SEÇÃO)
        colaborador.TIPO_CCUSTO = tipos_ccusto_dos_rateios(
            codigos_rateio_por_chapa.get(chapa, [])
        )

    return resumo


def importar_colaboradores():
    session = SessionLocal()

    try:
        resumo = processar_planilha_colaboradores(ARQUIVO_EXCEL, session, aplicar=True)
        session.commit()

        print("Importação concluída!")
        print(f"Novos colaboradores: {resumo['criados']}")
        print(f"Colaboradores atualizados: {resumo['atualizados']}")
        print(f"Novos rateios: {resumo['rateios_novos']}")
        if resumo["erros"]:
            print(f"Linhas com erro: {len(resumo['erros'])}")
            for erro in resumo["erros"]:
                print(f"  linha {erro['linha']}: {erro['erro']}")

    except Exception as erro:
        session.rollback()
        print(f"Erro durante a importação: {erro}")

    finally:
        session.close()


if __name__ == "__main__":
    importar_colaboradores()
