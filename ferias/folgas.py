"""Folgas e Férias: baixada e prazos de férias.

    GET  /api/folgas             pessoas do escopo, baixadas, férias
                                 lançadas e a situação
    POST /api/folgas {acao}      baixada, sem_baixada, programar,
                                 saiu, limite                (editar_escala)
    POST /api/folgas/importar    planilha do DP              (configurar_jornada)
    GET  /api/folgas/modelo      planilha para preencher
    POST /api/folgas/excel       exporta o que a tela está mostrando

Não tem relação com as regras de repouso da Jornada. O que liga as duas é o
lançamento de férias (jornada/cadastros.py): ele já vem marcado na escala.

Baixada: a contagem começa no último retorno e vence T dias corridos depois
(60, e 7 de folga, se o superior não disser outra coisa). Pode ter uma saída
programada; lançada a saída, o ciclo recomeça na volta. Só entra quem o
superior marcar. Status, prazos e ação são calculados a cada leitura (mesma
regra do Controle de Folgas da Gestão).

Férias: a data limite é a do cadastro de colaboradores (DATA_LIMITE_FERIAS);
o período aquisitivo terminou 12 meses antes dela. A programação tem de estar
feita 30 dias antes do limite ('programar').

Este módulo também guarda o que jornada/cadastros.py usa (pessoas, escopo, documentos).
"""

import json
import unicodedata
from datetime import date, datetime, timedelta, timezone
from io import BytesIO

from flask import Blueprint, request, send_file
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy import text

import auth
from he import he_regras as regras
from jornada import jornada_escopo as escopos
from jornada import jornada_he as nucleo
from jornada import registro_escala
from database.database import SessionLocal
from database.models import Colaborador
from integracoes.integracao import montar_linhas
from nucleo.gerentes import gerentes_por_chapa
from ferias import programar_ferias as programacao

bp = Blueprint("folgas", __name__)

erro = nucleo.erro
responder = nucleo.responder

TIPOS_DE_AUSENCIA = ("FER", "AF", "FJ")
DIAS_DE_TRABALHO, DIAS_DE_BAIXADA = 60, 7
# dias até o vencimento: crítico, atenção e planejar (num ciclo de 60)
LIMITES_DA_BAIXADA = (15, 30, 45)
CRITICO, PROXIMO = 90, 180  # dias para acabar o prazo das férias
DIAS_DE_FERIAS = 30
DIAS_DE_ABONO = 10  # abono pecuniário: um terço vendido, sobram 20 para gozar (art. 143 da CLT)
PROGRAMAR_ANTES = 30  # dias antes da data limite em que a programação vence
MAX_PESSOAS = 2000
GRUPOS_DE_FUNCAO = (
    "Motoristas", "Encarregado de poda", "Encarregado de construção", "Encarregado linha viva",
    "Eletricista GSTC", "Eletricista GERE", "Eletricista GOMAN", "Eletricista linha viva",
    "Podador", "Administrativo", "Liderança", "Apoio técnico", "Sem vínculo",
)
SETORES_DE_CAMPO = ("GSTC", "GERE", "GOMAN")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# ------------------------------------------------------------
# Contas
# ------------------------------------------------------------

def mais_anos(dia, anos):
    try:
        return dia.replace(year=dia.year + anos)
    except ValueError:  # 29 de fevereiro
        return dia.replace(year=dia.year + anos, day=28)


def grupo_de_funcao(funcao, setor, tipo_equipe=None):
    """O tipo de função dos indicadores de férias. Quem é de campo segue o
    vínculo: o eletricista do plantão é GSTC porque a equipe dele é do setor."""
    nome = sem_acento(funcao)
    setor = sem_acento(setor)
    equipe = sem_acento(tipo_equipe)
    encarregado = nome.startswith("ENCARREGADO")
    campo = encarregado and ("OPERACIONAL" in nome or "PODA" in nome or "LINHA VIVA" in nome)

    if "MOTORISTA" in nome:
        return "Motoristas"
    if campo and ("PODA" in nome or equipe == "PODA"):
        return "Encarregado de poda"
    if "LINHA VIVA" in nome or (campo and equipe == "LINHA VIVA"):
        return "Encarregado linha viva" if encarregado else "Eletricista linha viva"
    # os demais encarregados de campo são os de construção, em qualquer setor
    if campo:
        return "Encarregado de construção"
    if "PODADOR" in nome:
        return "Podador"
    if "ADMINISTRATIV" in nome or setor == "ADMINISTRATIVO":
        return "Administrativo"
    if setor in SETORES_DE_CAMPO and nome.startswith(("ELETRICISTA", "AUXILIAR DE ELETRICISTA")):
        return f"Eletricista {setor}"
    if encarregado or nome.startswith(("COORDENADOR", "SUPERVISOR", "SUP ", "GERENTE", "LIDER")):
        return "Liderança"
    return "Apoio técnico" if setor else "Sem vínculo"


def sem_acento(texto_):
    return "".join(
        c for c in unicodedata.normalize("NFD", str(texto_ or "")) if not unicodedata.combining(c)
    ).strip().upper()


def situacao_da_baixada(hoje, marcacao):
    """A situação de quem foi marcado, na data de hoje. 'retorno' é o primeiro
    dia de trabalho do ciclo (no futuro: a pessoa está de folga até ele)."""
    trabalho, fora = marcacao["trabalho"], marcacao["folga"]
    retorno = _dia(marcacao.get("retorno"))
    programada = _dia(marcacao.get("programada"))
    base = {
        "situacao": "sem_dados", "inicio": None, "vencimento": None, "dias": None,
        "trabalhados": None, "progresso": None, "prog_sit": None, "volta": None,
        "saida": programada.isoformat() if programada else None,
        "acao": "Informar o último retorno",
    }
    if not retorno:
        return base

    vencimento = retorno + timedelta(days=trabalho)
    dias = (vencimento - hoje).days
    trabalhados = max((hoje - retorno).days, 0)
    critico, atencao, planejar = (int(x * trabalho / DIAS_DE_TRABALHO + 0.5) for x in LIMITES_DA_BAIXADA)
    base.update(inicio=retorno.isoformat(), vencimento=vencimento.isoformat(), dias=dias,
                trabalhados=trabalhados, progresso=round(trabalhados / trabalho, 3))

    if retorno > hoje:
        base.update(situacao="em_folga", volta=retorno.isoformat(),
                    saida=(retorno - timedelta(days=fora)).isoformat(),
                    acao=f"Em folga, retorno em {retorno:%d/%m/%Y}")
        return base

    situacao = ("vencido" if dias < 0 else "critico" if dias <= critico
                else "atencao" if dias <= atencao else "planejar" if dias <= planejar else "em_dia")
    sit = ("sem" if not programada else "vencida" if programada < hoje
           else "no_prazo" if programada <= vencimento else "apos")

    if situacao == "vencido" and sit == "no_prazo":
        acao = "Vencido: confirmar saída programada"
    elif situacao == "vencido":
        acao = f"Vencido há {-dias} dia(s): liberar folga imediatamente"
    elif sit == "apos":
        acao = f"Antecipar a programação para até {vencimento:%d/%m/%Y}"
    elif sit == "vencida":
        acao = "Data programada passou: lançar a saída ou reprogramar"
    elif situacao == "critico":
        acao = f"Programar com urgência (vence em {dias} dia(s))" if sit == "sem" else "Confirmar saída programada"
    elif situacao == "atencao":
        acao = "Programar a folga" if sit == "sem" else "Acompanhar programação"
    elif situacao == "planejar":
        acao = "Incluir no planejamento"
    else:
        acao = "Sem ação"

    base.update(situacao=situacao, prog_sit=sit, acao=acao)
    return base


def situacao_das_ferias(hoje, admissao, aquisitivo, lancamentos):
    """'aquisitivo' é o fim do período em aberto informado (ou None) e
    'lancamentos' as férias da pessoa, como (início, último dia[, abono])."""
    fim = aquisitivo
    if not fim and admissao and mais_anos(admissao, 1) > hoje:
        fim = mais_anos(admissao, 1) - timedelta(days=1)  # primeiro período: dá para saber
    lancamentos = sorted((x[0], x[1], len(x) > 2 and bool(x[2])) for x in lancamentos)

    # cada 30 dias já gozados (os vendidos no abono contam) depois do fim de um período quitam esse período
    gozados = 0
    for inicio, ultimo, abono in lancamentos:
        if fim and inicio > fim and ultimo < hoje:
            gozados += (ultimo - inicio).days + 1 + (DIAS_DE_ABONO if abono else 0)
            while gozados >= DIAS_DE_FERIAS:
                gozados -= DIAS_DE_FERIAS
                fim = mais_anos(fim, 1)

    atual = next((x for x in lancamentos if x[0] <= hoje <= x[1]), None)
    seguinte = next((x for x in lancamentos if x[0] > hoje), None)
    limite = mais_anos(fim, 1) if fim else None
    dias = (limite - hoje).days if limite else None

    if atual:
        situacao = "em_ferias"
    elif seguinte and (not limite or seguinte[0] <= limite):
        situacao = "programada"
    elif limite is None:
        situacao = "sem_informacao"
    elif dias < 0:
        situacao = "vencida"
    elif dias < CRITICO:
        situacao = "critico"
    elif dias <= PROXIMO:
        situacao = "proximo"
    else:
        situacao = "em_dia"

    programar = limite - timedelta(days=PROGRAMAR_ANTES) if limite else None
    if atual:
        prog_sit = None
    elif seguinte:
        prog_sit = "apos" if limite and seguinte[0] > limite else "no_prazo"
    elif programar:
        prog_sit = "vencida" if hoje > programar else "sem"
    else:
        prog_sit = None

    periodo = atual or seguinte
    return {
        "prog_sit": prog_sit,
        "situacao": situacao,
        "aquisitivo": fim.isoformat() if fim else None,
        "limite": limite.isoformat() if limite else None,
        "programar": programar.isoformat() if programar else None,
        "dias": dias,
        "gozados": gozados,
        "inicio": periodo[0].isoformat() if periodo else None,
        "volta": (periodo[1] + timedelta(days=1)).isoformat() if periodo else None,
        "abono": bool(periodo and periodo[2]),
    }


# ------------------------------------------------------------
# Documentos
# ------------------------------------------------------------

def _doc(valor):
    return json.loads(valor) if isinstance(valor, str) else valor


def ler_colecao(session, col):
    linhas = session.execute(text("select id, data from folgas_docs where col = :col"), {"col": col})
    return {identificador: _doc(dados) for identificador, dados in linhas}


def ler_um(session, col, identificador):
    linha = session.execute(
        text("select data from folgas_docs where col = :col and id = :id"), {"col": col, "id": identificador}
    ).first()
    return _doc(linha[0]) if linha else None


def gravar_varios(session, col, documentos, autor):
    """{id: data} numa ida só ao banco (o banco é remoto: cada ida custa caro)."""
    if not documentos:
        return
    session.execute(text(
        """insert into folgas_docs (col, id, data, atualizado_por) values (:col, :id, :data, :por)
           on conflict (col, id) do update set data = excluded.data,
               atualizado_por = excluded.atualizado_por, atualizado_em = CURRENT_TIMESTAMP"""),
        [{"col": col, "id": i, "data": json.dumps(d, ensure_ascii=False), "por": autor}
         for i, d in documentos.items()])


def gravar(session, col, identificador, dados, autor):
    gravar_varios(session, col, {identificador: dados}, autor)


def apagar(session, col, identificador):
    session.execute(text("delete from folgas_docs where col = :col and id = :id"), {"col": col, "id": identificador})


# ------------------------------------------------------------
# Quem aparece
# ------------------------------------------------------------

def chave_da_equipe(linha):
    if linha.get("grupo") == "Indireto":
        return "|".join(("IND", linha.get("base") or "", linha.get("setor") or "", linha.get("subsetor") or ""))
    return "|".join((linha.get("base") or "", linha.get("equipe") or ""))


def roster(session, com_livres=False):
    """Quem tem equipe (direto) ou alocação (indireto); com_livres inclui quem
    ainda não foi alocado, porque férias são de todos."""
    saidas = {
        chapa: dia.isoformat()
        for chapa, dia in session.query(Colaborador.CHAPA, Colaborador.DATA_DESLIGAMENTO)
        if dia
    }
    gerentes = gerentes_por_chapa(session)
    pessoas, vistas = [], set()
    for x in montar_linhas(session):
        alocado = x.get("grupo") in ("Alocado", "Indireto")
        if not x.get("chapa") or x["chapa"] in vistas or not (alocado or com_livres):
            continue
        vistas.add(x["chapa"])
        indireto = x.get("grupo") == "Indireto"
        sem_gestor = "" if alocado else "Não alocado"
        pessoas.append({
            "chapa": x["chapa"],
            "nome": x.get("nome") or "",
            "funcao": x.get("funcao") or "",
            # indiretos vêm com a sigla (BCB) e equipes com o nome: um só nas telas
            "base": regras.padronizar_base(x.get("base")),
            "base_origem": x.get("base") or "",  # a Jornada agrupa por este
            "setor": x.get("setor") or "",
            "gerente": gerentes.get(x["chapa"], ""),
            # indireto não tem coordenador: o responsável ocupa o lugar (igual à Escala), senão o card "por coordenador" fica vazio
            "coordenador": (x.get("coordenador") or x.get("responsavel") if indireto else x.get("coordenador")) or sem_gestor,
            "supervisor": (x.get("responsavel") if indireto else x.get("supervisor")) or sem_gestor,
            "equipe": (x.get("subsetor") or x.get("setor") or "") if indireto else x.get("equipe") or "",
            "tipo_equipe": "INDIRETO" if indireto else x.get("tipo_equipe") or "",
            "chave": chave_da_equipe(x),
            "indireto": indireto,
            "admissao": x.get("admissao") or None,
            "saida": saidas.get(x["chapa"]),
        })
    return pessoas


def _escopo(session, usuario):
    """Ver e editar usam o mesmo escopo: só as próprias equipes. O Visualizador
    vê o que o vínculo dele cobre (e tudo, se não tiver vínculo)."""
    if usuario.get("ignora_vinculos") or (usuario.get("somente_leitura") and usuario.get("le_tudo")):
        return None
    return escopos.chapas_no_escopo(session, {**usuario, "somente_leitura": False}, True, saidas=[])


def _hoje():
    """O dia no Maranhão (UTC-3); o servidor roda em UTC."""
    return (datetime.now(timezone.utc) - timedelta(hours=3)).date()


def _dia(valor):
    return date.fromisoformat(str(valor)[:10]) if valor and regras.data_real(str(valor)[:10]) else None


def _pessoas_com_ferias(session, usuario, hoje):
    """Quem aparece na tela de Folgas e Férias, com a situação das férias de cada um."""
    escopo = _escopo(session, usuario)
    baixadas = ler_colecao(session, "baixada")
    limites = dict(session.query(Colaborador.CHAPA, Colaborador.DATA_LIMITE_FERIAS))
    ferias = {}
    for a in ler_colecao(session, "ausencia").values():
        if a["tipo"] == "FER":
            ferias.setdefault(a["chapa"], []).append((_dia(a["inicio"]), _dia(a["fim"]), bool(a.get("abono"))))

    pessoas = []
    for p in roster(session, com_livres=True):
        chapa, saida = p["chapa"], p.pop("saida")
        if (saida and saida < hoje.isoformat()) or not escopos.no_escopo(escopo, chapa):
            continue
        marcacao = baixadas.get(chapa)
        p["baixada"] = {**marcacao, **situacao_da_baixada(hoje, marcacao)} if marcacao else None
        p["grupo_funcao"] = grupo_de_funcao(p["funcao"], p["setor"], p["tipo_equipe"])
        limite = limites.get(chapa)
        marcadas = sorted(ferias.get(chapa, []))
        p["ferias"] = situacao_das_ferias(
            hoje, _dia(p["admissao"]), mais_anos(limite, -1) if limite else None, marcadas)
        # todas as férias lançadas, para o horizonte do ano: [saída, volta]
        p["lancamentos"] = [[i.isoformat(), (u + timedelta(days=1)).isoformat()] for i, u, _ in marcadas]
        pessoas.append(p)
    return pessoas


@bp.route("/api/folgas", methods=["GET"])
@auth.exige_permissao(auth.VER_JORNADA)
def dados():
    usuario = auth.usuario_logado()
    session = SessionLocal()
    try:
        hoje = _hoje()
        pessoas = _pessoas_com_ferias(session, usuario, hoje)

        permissoes = set(usuario.get("permissoes") or ())
        return responder({
            "hoje": hoje.isoformat(),
            "pessoas": sorted(pessoas, key=lambda p: p["nome"]),
            "padrao": {"trabalho": DIAS_DE_TRABALHO, "folga": DIAS_DE_BAIXADA},
            "grupos_de_funcao": GRUPOS_DE_FUNCAO,
            "pode": {
                "editar": auth.EDITAR_ESCALA in permissoes,
                "automatica": _e_administrador(usuario),
                "importar": auth.CONFIGURAR_JORNADA in permissoes,
            },
        })
    finally:
        session.close()


# ------------------------------------------------------------
# Gravações
# ------------------------------------------------------------

class Recusa(Exception):
    def __init__(self, mensagem, status=400):
        super().__init__(mensagem)
        self.status = status


def _registrar(usuario, acao, identificador, antes=None, depois=None):
    return (usuario, f"folgas.{acao}", "folgas", identificador, antes, depois)


def _exigir_pessoas(session, usuario, chapas):
    escopo = _escopo(session, usuario)
    if not chapas or not all(escopos.no_escopo(escopo, c) for c in chapas):
        raise Recusa(f"{nucleo.FORA_DO_ESCOPO}.", 403)


def _data(c, campo):
    dia = regras.data_real(c.get(campo))
    if not dia:
        raise Recusa("Data inválida.")
    return dia


def _chapas(c):
    lista = c.get("chapas")
    if not isinstance(lista, list) or not lista or len(lista) > MAX_PESSOAS:
        raise Recusa("Escolha ao menos uma pessoa.")
    return sorted({regras.texto(x, 20) for x in lista})


def _dias(c, campo, padrao):
    valor = c.get(campo, padrao)
    if type(valor) is not int or not 1 <= valor <= 365:
        raise Recusa("Número de dias inválido.")
    return valor


def baixada(session, c, usuario):
    """Marca (ou corrige) quem segue a baixada. Sem o último retorno, fica
    'sem dados' até alguém informar."""
    chapas = _chapas(c)
    retorno = _data(c, "retorno") if c.get("retorno") else None
    marcacao = {"retorno": retorno, "trabalho": _dias(c, "trabalho", DIAS_DE_TRABALHO),
                "folga": _dias(c, "folga", DIAS_DE_BAIXADA)}
    # data futura só de quem está fora agora e já tem a volta marcada
    if retorno and _dia(retorno) > _hoje() + timedelta(days=marcacao["folga"]):
        raise Recusa("A data do retorno está além da próxima volta possível.")
    _exigir_pessoas(session, usuario, chapas)
    antes = ler_colecao(session, "baixada")
    novas = {}
    for x in chapas:
        programada = (antes.get(x) or {}).get("programada")
        # uma saída programada depois do novo retorno continua valendo
        novas[x] = {**marcacao, "programada": programada} if programada and retorno and programada > retorno else marcacao
    gravar_varios(session, "baixada", novas, usuario["nome"])
    return [_registrar(usuario, "baixada", x, depois=novas[x]) for x in chapas]


def _marcadas(session, usuario, chapas):
    _exigir_pessoas(session, usuario, chapas)
    todas = ler_colecao(session, "baixada")
    if any(x not in todas for x in chapas):
        raise Recusa("Marque a pessoa na baixada primeiro.")
    return {x: todas[x] for x in chapas}


def programar(session, c, usuario):
    """Saída programada; vazio apaga a programação."""
    marcadas = _marcadas(session, usuario, _chapas(c))
    saida = _data(c, "saida") if c.get("saida") else None
    novas = {x: {**m, "programada": saida} for x, m in marcadas.items()}
    gravar_varios(session, "baixada", novas, usuario["nome"])
    return [_registrar(usuario, "programar_baixada", x, depois={"programada": saida}) for x in novas]


def saiu(session, c, usuario):
    """A pessoa saiu de folga: o ciclo recomeça na volta."""
    marcadas = _marcadas(session, usuario, _chapas(c))
    saida = _dia(_data(c, "saida"))
    if saida > _hoje():
        raise Recusa("A saída realizada não pode ser uma data futura.")
    novas = {
        x: {"retorno": (saida + timedelta(days=m["folga"])).isoformat(),
            "trabalho": m["trabalho"], "folga": m["folga"]}
        for x, m in marcadas.items()
    }
    gravar_varios(session, "baixada", novas, usuario["nome"])
    return [_registrar(usuario, "saida_de_baixada", x, depois={"saida": saida.isoformat(), **novas[x]}) for x in novas]


def sem_baixada(session, c, usuario):
    chapas = _chapas(c)
    _exigir_pessoas(session, usuario, chapas)
    for chapa in chapas:
        apagar(session, "baixada", chapa)
    return [_registrar(usuario, "sem_baixada", x) for x in chapas]


def gravar_limites(session, limites):
    """{chapa: data ou None} no cadastro de colaboradores."""
    for colaborador in session.query(Colaborador).filter(Colaborador.CHAPA.in_(list(limites))):
        colaborador.DATA_LIMITE_FERIAS = limites[colaborador.CHAPA]


def limite_de_ferias(session, c, usuario):
    """Data limite para gozar as férias em aberto; vazio apaga."""
    chapa = regras.texto(c.get("chapa"), 20)
    _exigir_pessoas(session, usuario, [chapa])
    dia = date.fromisoformat(_data(c, "limite")) if c.get("limite") else None
    antes = session.query(Colaborador.DATA_LIMITE_FERIAS).filter(Colaborador.CHAPA == chapa).scalar()
    gravar_limites(session, {chapa: dia})
    return [_registrar(usuario, "limite_ferias", chapa,
                       {"limite": antes.isoformat() if antes else None},
                       {"limite": dia.isoformat() if dia else None})]


def executar(acoes, c):
    """Grava uma ação de {nome: (função, permissão)}; serve a Folgas e Cadastros."""
    usuario = auth.usuario_logado()
    if not isinstance(c, dict):
        return erro("Envie os dados em JSON.", 400)
    if not isinstance(c.get("acao"), str) or c["acao"] not in acoes:
        return erro("Ação inválida.", 400)
    funcao, permissao = acoes[c["acao"]]
    if permissao not in set(usuario.get("permissoes") or ()):
        return erro("Seu nível de acesso não permite esta alteração.", 403)

    session = SessionLocal()
    try:
        registros = funcao(session, c, usuario)
        registro_escala.registrar_folgas(session, usuario, registros)
        session.commit()
    except Recusa as recusa:
        return erro(str(recusa), recusa.status)
    finally:
        session.close()
    # o histórico (quem, quando, o quê) só depois de a gravação entrar
    for registro in registros:
        nucleo.auditar(*registro)
    return responder({"ok": True, "alterados": len(registros)})


ACOES = {
    "baixada": (baixada, auth.EDITAR_ESCALA),
    "sem_baixada": (sem_baixada, auth.EDITAR_ESCALA),
    "programar": (programar, auth.EDITAR_ESCALA),
    "saiu": (saiu, auth.EDITAR_ESCALA),
    "limite": (limite_de_ferias, auth.EDITAR_ESCALA),
}


@bp.route("/api/folgas", methods=["POST"])
@auth.exige_permissao(auth.VER_JORNADA)
def gravacoes():
    return executar(ACOES, request.get_json(silent=True))


# ------------------------------------------------------------
# Planilhas
# ------------------------------------------------------------

COLUNAS_DA_PLANILHA = (
    "CHAPA", "NOME", "DATA LIMITE FÉRIAS", "INÍCIO DAS FÉRIAS", "VOLTA DAS FÉRIAS",
)


def _celula(valor):
    """Texto que começa com = + - @ não pode virar fórmula; número segue número."""
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return valor
    texto_ = regras.texto(valor, 160)
    return f"'{texto_}" if texto_[:1] in ("=", "+", "-", "@") else texto_


LARGURAS = {"NOME": 40, "FUNÇÃO": 34, "AÇÃO SUGERIDA": 44, "PROGRAMAÇÃO": 28}


def _planilha(titulo, colunas, linhas):
    livro = Workbook()
    aba = livro.active
    aba.title = titulo[:31]
    aba.append(colunas)
    for c in aba[1]:
        c.fill, c.font = PatternFill("solid", fgColor="711424"), Font(bold=True, color="FFFFFF")
        c.alignment = Alignment(horizontal="center")
    for linha in linhas:
        aba.append(linha)
        for c in aba[aba.max_row]:
            if isinstance(c.value, date):
                c.number_format = "DD/MM/YYYY"
    for i, nome in enumerate(colunas, 1):
        aba.column_dimensions[aba.cell(1, i).column_letter].width = LARGURAS.get(str(nome).upper(), max(len(str(nome)) + 4, 14))
    aba.freeze_panes = "A2"
    saida = BytesIO()
    livro.save(saida)
    saida.seek(0)
    return saida


def _data_da_planilha(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    texto_ = str(valor or "").strip()
    if not texto_:
        return None
    for formato in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto_, formato).date()
        except ValueError:
            pass
    raise ValueError(texto_)


def ler_planilha(arquivo, chapas):
    """(limites {chapa: data}, férias [(chapa, início, último dia)], recusadas).
    'chapas' é {chapa normalizada: chapa do cadastro}."""
    linhas = load_workbook(arquivo, read_only=True, data_only=True).active.iter_rows(values_only=True)
    cabecalho = [regras.texto(x, 60).upper() for x in (next(linhas, None) or ())]
    posicao = {nome: cabecalho.index(nome) for nome in COLUNAS_DA_PLANILHA if nome in cabecalho}
    if "CHAPA" not in posicao or len(posicao.keys() - {"CHAPA", "NOME"}) == 0:
        raise Recusa("A planilha precisa das colunas do modelo (baixe o modelo).")

    limites, ferias, recusadas = {}, [], []
    for numero, linha in enumerate(linhas, 2):
        def valor(nome):
            i = posicao.get(nome)
            return linha[i] if i is not None and i < len(linha) else None

        bruta = valor("CHAPA")
        if bruta in (None, ""):
            continue
        chapa = chapas.get(escopos.chp(str(int(bruta)) if isinstance(bruta, float) else str(bruta)))
        if not chapa:
            recusadas.append(f"linha {numero}: chapa {regras.texto(bruta, 20)} não está no seu cadastro")
            continue
        try:
            limite, inicio, volta = (_data_da_planilha(valor(n)) for n in COLUNAS_DA_PLANILHA[2:])
        except ValueError as e:
            recusadas.append(f"linha {numero}: data não reconhecida ({e})")
            continue
        if bool(inicio) != bool(volta) or (inicio and volta <= inicio):
            recusadas.append(f"linha {numero}: informe início e volta, com a volta depois do início")
            continue
        if limite:
            limites[chapa] = limite
        if inicio:
            ferias.append((chapa, inicio.isoformat(), (volta - timedelta(days=1)).isoformat()))
    return limites, ferias, recusadas


def cabe_abono(inicio, fim):
    """Quem vende um terço goza no máximo 20 dias."""
    return (date.fromisoformat(fim) - date.fromisoformat(inicio)).days + 1 <= DIAS_DE_FERIAS - DIAS_DE_ABONO


def ferias_da_planilha(gravadas, novas, trocadas):
    """{id: documento} das férias da planilha. Ela não traz o abono: o que já estava
    marcado no período (ou no que ele substituiu) continua."""
    documentos = {}
    for chapa, inicio, fim in novas:
        identificador = f"{chapa}|{inicio}|FER"
        doc = {"chapa": chapa, "tipo": "FER", "inicio": inicio, "fim": fim}
        antigos = [gravadas.get(identificador) or {}] + [
            gravadas[i] for i in trocadas
            if escopos.chp(str(gravadas[i].get("chapa"))) == escopos.chp(chapa)
            and inicio <= (gravadas[i].get("fim") or "") and (gravadas[i].get("inicio") or "9999") <= fim]
        if any(a.get("abono") for a in antigos) and cabe_abono(inicio, fim):
            doc["abono"] = True
        documentos[identificador] = doc
    return documentos


def ferias_trocadas(gravadas, novas):
    """Ids das férias já gravadas que a planilha remarcou: mesma pessoa, com dias
    em comum com um período novo. Sem isto a pessoa ficava com as duas. Período
    em outra época continua: férias podem ser divididas."""
    por_chapa = {}
    for chapa, inicio, fim in novas:
        por_chapa.setdefault(escopos.chp(chapa), []).append((inicio, fim))
    mantidas = {f"{chapa}|{inicio}|FER" for chapa, inicio, _ in novas}
    return [
        identificador for identificador, doc in gravadas.items()
        if doc.get("tipo") == "FER" and identificador not in mantidas and any(
            inicio <= (doc.get("fim") or "") and (doc.get("inicio") or "9999") <= fim
            for inicio, fim in por_chapa.get(escopos.chp(str(doc.get("chapa"))), ())
        )
    ]


@bp.route("/api/folgas/importar", methods=["POST"])
@auth.exige_permissao(auth.CONFIGURAR_JORNADA)
def importar():
    arquivo = request.files.get("arquivo")
    if not arquivo:
        return erro("Escolha a planilha.", 400)
    usuario = auth.usuario_logado()
    session = SessionLocal()
    try:
        escopo = _escopo(session, usuario)
        chapas = {
            escopos.chp(p["chapa"]): p["chapa"]
            for p in roster(session, com_livres=True) if escopos.no_escopo(escopo, p["chapa"])
        }
        try:
            limites, ferias, recusadas = ler_planilha(arquivo, chapas)
        except Recusa as recusa:
            return erro(str(recusa), recusa.status)
        except Exception:
            return erro("Não consegui abrir o arquivo. Envie um .xlsx.", 400)
        autor = usuario["nome"]
        gravar_limites(session, limites)
        gravadas = ler_colecao(session, "ausencia")
        trocadas = ferias_trocadas(gravadas, ferias)
        for identificador in trocadas:
            apagar(session, "ausencia", identificador)
        gravar_varios(session, "ausencia", ferias_da_planilha(gravadas, ferias, trocadas), autor)
        registro_escala.registrar(session, usuario, "ferias", [chapa for chapa, _, _ in ferias])
        session.commit()
    finally:
        session.close()
    resumo = {"limites": len(limites), "ferias": len(ferias)}
    nucleo.auditar(usuario, "folgas.importar", "folgas", "planilha", None, resumo)
    return responder({**resumo, "recusadas": recusadas[:100], "total_recusadas": len(recusadas)})


def _e_administrador(usuario):
    return usuario.get("nivel") == auth.NIVEL_ADMINISTRADOR


@bp.route("/api/folgas/programar-ferias", methods=["POST"])
@auth.exige_permissao(auth.EDITAR_ESCALA)
def programar_ferias():
    """Distribui as férias de quem ainda não tem, dentro da cota de cada mês.
    Sem 'aplicar' só mostra a proposta; com 'aplicar' recalcula na hora e grava.
    Só o Administrador usa. Férias já marcadas à mão nunca são trocadas."""
    usuario = auth.usuario_logado()
    if not _e_administrador(usuario):
        return erro("A programação automática de férias é só do Administrador.", 403)
    corpo = request.get_json(silent=True)
    aplicar = isinstance(corpo, dict) and bool(corpo.get("aplicar"))
    session = SessionLocal()
    try:
        hoje = _hoje()
        propostas, sem_limite = programacao.programar(_pessoas_com_ferias(session, usuario, hoje), hoje)
        if aplicar and propostas:
            existentes = ler_colecao(session, "ausencia")
            novas = {}
            for p in propostas:
                chave = f"{p['chapa']}|{p['inicio']}|FER"
                if chave in existentes and existentes[chave].get("origem") != "automatica":
                    continue  # marcação manual no mesmo dia: fica como está
                novas[chave] = {"chapa": p["chapa"], "tipo": "FER", "inicio": p["inicio"], "fim": p["fim"], "origem": "automatica"}
            if novas:
                gravar_varios(session, "ausencia", novas, usuario["nome"])
                registro_escala.registrar(session, usuario, "ferias", [x["chapa"] for x in novas.values()])
                session.commit()
    finally:
        session.close()
    por_mes = {}
    for p in propostas:
        por_mes[p["inicio"][:7]] = por_mes.get(p["inicio"][:7], 0) + 1
    resumo = {
        "total": len(propostas), "por_mes": por_mes, "sem_limite": len(sem_limite),
        "acima_da_cota": sum(p["acima_da_cota"] for p in propostas),
        "atrasadas": sum(p["atrasada"] for p in propostas),
    }
    if aplicar:
        nucleo.auditar(usuario, "folgas.programar_ferias", "folgas", "automatica", None, resumo)
    return responder({"aplicado": aplicar and bool(propostas), "resumo": resumo, "propostas": propostas[:500]})


@bp.route("/api/folgas/modelo", methods=["GET"])
@auth.exige_permissao(auth.VER_JORNADA)
def modelo():
    usuario = auth.usuario_logado()
    session = SessionLocal()
    try:
        escopo = _escopo(session, usuario)
        # a data limite e as férias já informadas vêm preenchidas; quem não tem fica em branco.
        # Uma linha por período de férias (a planilha traz a volta, que é o dia seguinte ao último dia)
        limites = dict(session.query(Colaborador.CHAPA, Colaborador.DATA_LIMITE_FERIAS))
        ferias = {}
        for doc in ler_colecao(session, "ausencia").values():
            if doc.get("tipo") != "FER" or not doc.get("inicio") or not doc.get("fim"):
                continue
            try:
                inicio, volta = date.fromisoformat(doc["inicio"]), date.fromisoformat(doc["fim"]) + timedelta(days=1)
            except ValueError:
                continue
            ferias.setdefault(escopos.chp(str(doc.get("chapa"))), []).append((inicio, volta))
        linhas = []
        for p in roster(session, com_livres=True):
            if not escopos.no_escopo(escopo, p["chapa"]):
                continue
            base = [_celula(p["chapa"]), _celula(p["nome"]), limites.get(p["chapa"])]
            periodos = sorted(ferias.get(escopos.chp(p["chapa"]), [])) or [(None, None)]
            linhas.extend(base + [i, v] for i, v in periodos)
        linhas.sort(key=lambda x: (x[1], x[3] or date.min))
    finally:
        session.close()
    return send_file(_planilha("Férias", list(COLUNAS_DA_PLANILHA), linhas), as_attachment=True,
                     download_name="modelo-ferias.xlsx", mimetype=XLSX)


@bp.route("/api/folgas/excel", methods=["POST"])
@auth.exige_permissao(auth.VER_JORNADA)
def excel():
    c = request.get_json(silent=True)
    c = c if isinstance(c, dict) else {}
    colunas, linhas = (c.get(k) if isinstance(c.get(k), list) else [] for k in ("colunas", "linhas"))
    colunas = [_celula(x) for x in colunas[:20]]
    linhas = [[_celula(v) for v in x[: len(colunas)]] for x in linhas[:5000] if isinstance(x, list)]
    if not colunas or not linhas:
        return erro("Nada para exportar.", 400)
    titulo = "Baixada" if c.get("painel") == "baixada" else "Férias"
    return send_file(_planilha(titulo, colunas, linhas), as_attachment=True,
                     download_name=f"{'baixada' if titulo == 'Baixada' else 'ferias'}.xlsx", mimetype=XLSX)
