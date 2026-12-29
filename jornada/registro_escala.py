"""O previsto congelado da Escala e o registro do que mudou depois dele.

O Administrador congela o mês na data de corte: a escala de cada pessoa vira o "previsto"
(escala_congelada.previsto, que não muda mais) e dali em diante toda alteração é mudança.

O registro não depende de por onde a escala mudou. Quem grava algo que a Escala lê chama
registrar() antes do commit; aqui a escala é calculada de novo (a mesma conta do Ponto Diário,
ponto_diario.ler_escala), comparada com a última registrada (escala_congelada.atual) e cada dia
diferente vira uma linha em escala_mudancas, com quem, quando e por onde. A tela Mudanças da
Escala faz a mesma comparação ao abrir (conferir): o que tiver mudado por fora aparece lá como
"origem não identificada", em vez de sumir.

Cada dia é um texto: o código ("F", "FER"...) ou, no dia de trabalho, "código|turno|e,si,vo,sa",
com as horas em minutos como no Ponto Diário (ex.: "T|A|420,0,0,900"). Mudar só o turno ou o
horário também é mudança. Vazio é dia sem escala.
"""

import calendar
import json
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import text

from jornada import catalogo
from jornada import escala_prevista as escala
from jornada import jornada_escopo as escopos

# meses encerrados há mais tempo que isto não são recalculados a cada gravação; se algo mudar
# neles, a conferência da tela acha
RECENTE = timedelta(days=62)

ORIGENS = {
    "grade": "Escala (grade)",
    "pessoa": "Escala (pessoa ou equipe)",
    "cadastro": "Cadastro (automático)",
    "ciclo": "Configuração dos ciclos",
    "folga": "Marcação de folga",
    "ferias": "Férias e afastamentos",
    "feriado": "Feriados",
    "externa": "Origem não identificada",
}
AUSENCIAS = {"FER": "Férias", "AF": "Afastamento", "FJ": "Falta justificada"}


def _doc(valor):
    return json.loads(valor) if isinstance(valor, str) else valor


def _json(valor):
    return json.dumps(valor, ensure_ascii=False, separators=(",", ":"))


def _linhas(session, sql, **parametros):
    return [dict(x._mapping) for x in session.execute(text(sql), parametros)]


def _varios(session, sql, lista):
    if lista:
        session.execute(text(sql), lista)


def dias_do_mes(mes):
    ano, numero = int(mes[:4]), int(mes[5:])
    return [date(ano, numero, d) for d in range(1, calendar.monthrange(ano, numero)[1] + 1)]


def texto_do_dia(d):
    """O dia previsto (escala_prevista.dia_previsto) como fica guardado."""
    if not d or d["data"] < escala.INICIO_PREVISTO_ESCALA:
        return ""
    if not d["trabalha"]:
        return d["cod"]
    cod = "ST" if d["sobreaviso"] else d["cod"]
    return f"{cod}|{d['turno'] or ''}|{','.join(str(x) for x in d['s'])}"


def codigo(dia):
    return dia.split("|")[0]


def conta_como_mudanca(previsto, atual):
    """Depois da saída o dia vira DES: é desligamento, não mudança de escala."""
    return previsto != atual and codigo(atual) != "DES"


def escalas_do_mes(session, chapas, mes):
    """{chapa: [texto de cada dia]} de quem tem escala."""
    from ponto import ponto_diario  # tardio: ele importa a jornada

    dias = dias_do_mes(mes)
    previstos = ponto_diario.ler_escala(session, [{"chapa": c} for c in chapas], dias[0], dias[-1])["previstos"]
    return {chapa: [texto_do_dia(do_dia.get(d)) for d in dias] for chapa, do_dia in previstos.items()}


def _pessoas(session):
    """{chapa: quem é e onde está} de todo o cadastro, com a equipe como a tela da Escala agrupa."""
    from ferias import folgas

    saida = {}
    for p in folgas.roster(session, com_livres=True):
        tipo, grupo = catalogo.grupo_de(p)
        base, equipe = p.get("base") or "", grupo.split("|", 1)[1]
        saida[escopos.chp(p["chapa"])] = {
            **{k: p.get(k) or "" for k in ("chapa", "nome", "funcao", "base", "equipe", "setor", "gerente", "coordenador", "supervisor")},
            "tipo": tipo, "grupo": f"{base} · {equipe or 'SEM EQUIPE'}",
        }
    return saida


def congelamentos(session, mes=None):
    """A versão que vale de cada mês congelado: {mês: {id, mes, versao, em, por_nome, justificativa}}."""
    linhas = _linhas(
        session,
        "select id, mes, versao, em, por_nome, justificativa from escala_congelamentos"
        + (" where mes = :mes" if mes else "") + " order by versao", **({"mes": mes} if mes else {}))
    return {x["mes"]: x for x in linhas}


SQL_PESSOA = """insert into escala_congelada (congelamento_id, chapa, pessoa, previsto, atual, entrou_em)
    values (:id, :chapa, :pessoa, :dias, :dias, :entrou) on conflict (congelamento_id, chapa) do nothing"""


def congelar(session, usuario, mes, justificativa=""):
    """Guarda a escala de todos como o previsto do mês, numa versão nova. Sem commit."""
    anterior = congelamentos(session, mes).get(mes)
    versao = anterior["versao"] + 1 if anterior else 1
    pessoas = _pessoas(session)
    escalas = {c: dias for c, dias in escalas_do_mes(session, pessoas, mes).items() if not _fora(dias)}
    novo = session.execute(
        text("""insert into escala_congelamentos (mes, versao, por_id, por_nome, justificativa)
                values (:mes, :versao, :por, :nome, :justificativa) returning id"""),
        {"mes": mes, "versao": versao, "por": usuario.get("id"), "nome": usuario.get("nome"),
         "justificativa": justificativa or None},
    ).scalar()
    _varios(session, SQL_PESSOA, [
        {"id": novo, "chapa": c, "pessoa": _json(pessoas[c]), "dias": _json(dias), "entrou": None}
        for c, dias in sorted(escalas.items())])
    return {"id": novo, "versao": versao, "pessoas": len(escalas)}


def _fora(dias):
    """Já desligado antes do mês: não entra no congelamento."""
    return {codigo(d) for d in dias if d} <= {"DES"}


def _br(dia):
    return f"{dia:%d/%m}"


def motivo_automatico(origem, de, para):
    """O motivo que a própria origem já diz; None quando alguém precisa informar."""
    de, para = codigo(de), codigo(para)
    if para == "DES":
        return "Desligamento"
    if origem == "ferias":
        return AUSENCIAS.get(para) or f"{AUSENCIAS.get(de, 'Ausência')}: período alterado ou excluído"
    return {
        "cadastro": "Mudança no cadastro (equipe, ciclo ou horário)",
        "ciclo": "Ciclo alterado na Configuração",
        "feriado": "Feriado incluído, alterado ou excluído",
    }.get(origem)


def registrar(session, usuario, origem, chapas=None, motivos=None, meses=None):
    """Anota o que mudou na escala destas pessoas (None = todas) desde o último registro.

    Chamar antes do commit de quem gravou: entra junto ou não entra. 'motivos' é {chapa: texto},
    para a origem que já sabe o motivo. Uma falha aqui não derruba a gravação: a conferência da
    tela recupera a mudança depois. Devolve quantos dias mudaram.
    """
    try:
        with session.begin_nested():
            valem = congelamentos(session)
            if meses is None:
                desde = (date.today() - RECENTE).isoformat()[:7]
                alvo = [m for m in valem if m >= desde]
            else:
                alvo = [m for m in meses if m in valem]
            if not alvo:
                return 0
            quem = None if chapas is None else {c for c in map(escopos.chp, chapas) if c}
            if quem is not None and not quem:
                return 0
            return sum(_registrar_mes(session, usuario, origem, quem, motivos or {}, valem[m]) for m in alvo)
    except Exception as falha:  # noqa: BLE001
        print(f"[mudancas da escala] registro falhou: {type(falha).__name__}: {falha}"[:600])
        return 0


def _congelados(session, identificador, chapas, travar=False):
    sql = "select chapa, atual from escala_congelada where congelamento_id = :id"
    parametros = {"id": identificador}
    if chapas is not None and len(chapas) <= 200:
        nomes = {f"c{i}": c for i, c in enumerate(sorted(chapas))}
        sql += f" and chapa in ({', '.join(':' + n for n in nomes)})"
        parametros.update(nomes)
    sql += " order by chapa"
    if travar and session.get_bind().dialect.name == "postgresql":
        sql += " for update"
    return {x["chapa"]: _doc(x["atual"]) for x in _linhas(session, sql, **parametros)
            if chapas is None or x["chapa"] in chapas}


def _registrar_mes(session, usuario, origem, chapas, motivos, congelamento):
    # a trava vem antes da leitura: duas gravações ao mesmo tempo na mesma pessoa anotam cada uma a sua
    guardados = _congelados(session, congelamento["id"], chapas, travar=True)
    pessoas = None
    if chapas is None:
        pessoas = _pessoas(session)
        chapas = set(guardados) | set(pessoas)
    escalas = escalas_do_mes(session, chapas, congelamento["mes"])
    novas = {c for c in escalas if c not in guardados and not _fora(escalas[c])}
    if novas:
        pessoas = pessoas or _pessoas(session)
        agora = datetime.now(timezone.utc)
        _varios(session, SQL_PESSOA, [
            {"id": congelamento["id"], "chapa": c, "pessoa": _json(pessoas[c]), "dias": _json(escalas[c]), "entrou": agora}
            for c in sorted(novas) if c in pessoas])

    dias = dias_do_mes(congelamento["mes"])
    mudancas, atuais = [], []
    for chapa, antes in guardados.items():
        depois = escalas.get(chapa) or [""] * len(dias)
        if depois == antes:
            continue
        atuais.append({"id": congelamento["id"], "chapa": chapa, "atual": _json(depois)})
        for dia, de, para in zip(dias, antes, depois):
            if de != para:
                mudancas.append({
                    "id": congelamento["id"], "chapa": chapa, "data": dia, "de": de, "para": para, "origem": origem,
                    "ator": (usuario or {}).get("id"), "nome": (usuario or {}).get("nome"),
                    "motivo": motivos.get(chapa) or motivo_automatico(origem, de, para)})
    _varios(session, "update escala_congelada set atual = :atual where congelamento_id = :id and chapa = :chapa", atuais)
    _varios(session, """insert into escala_mudancas (congelamento_id, chapa, data, de, para, origem, ator_id, ator_nome, motivo)
                        values (:id, :chapa, :data, :de, :para, :origem, :ator, :nome, :motivo)""", mudancas)
    return len(mudancas)


def conferir(session, mes):
    """Compara o mês com o último registro, sem travar ninguém, e só anota se algo mudou por fora."""
    vale = congelamentos(session, mes).get(mes)
    if not vale:
        return 0
    guardados = _congelados(session, vale["id"], None)
    pessoas = _pessoas(session)
    escalas = escalas_do_mes(session, set(guardados) | set(pessoas), mes)
    vazio = [""] * len(dias_do_mes(mes))
    mudou = {c for c, antes in guardados.items() if (escalas.get(c) or vazio) != antes}
    mudou |= {c for c, dias in escalas.items() if c not in guardados and c in pessoas and not _fora(dias)}
    return registrar(session, None, "externa", mudou, meses=[mes]) if mudou else 0


def registrar_folgas(session, usuario, registros):
    """Para ferias.folgas.executar: 'registros' são os do histórico (usuário, ação, tipo, id, antes, depois)."""
    chapas, meses = set(), set()
    for _usuario, acao, _tipo, _id, antes, depois in registros:
        doc = depois or antes or {}
        if acao in ("folgas.ausencia", "folgas.excluir_ausencia"):
            chapas.add(doc.get("chapa"))
        elif acao in ("folgas.feriado", "folgas.excluir_feriado"):
            meses.add(str(doc.get("data") or _id)[:7])
    if chapas:
        registrar(session, usuario, "ferias", {c for c in chapas if c})
    if meses:
        registrar(session, usuario, "feriado", meses=sorted(meses))


def motivos_da_troca(trocas):
    """{chapa: motivo} das trocas de folga: [(chapa, dia trabalhado, nova folga)]."""
    return {escopos.chp(c): f"Troca de folga: trabalhou em {_br(de)}, folga em {_br(para)}" for c, de, para in trocas}


def trocar_chapa(session, antiga, nova):
    """A pessoa mudou de matrícula: o previsto e as mudanças seguem com ela. Sem commit."""
    como_no_cadastro = nova
    antiga, nova = escopos.chp(antiga), escopos.chp(nova)
    try:
        with session.begin_nested():
            for x in _linhas(session, "select congelamento_id, pessoa from escala_congelada where chapa = :c", c=antiga):
                parametros = {"id": x["congelamento_id"], "nova": nova, "antiga": antiga}
                if _linhas(session, "select chapa from escala_congelada where congelamento_id = :id and chapa = :nova",
                           id=parametros["id"], nova=nova):
                    continue
                session.execute(text("update escala_congelada set chapa = :nova, pessoa = :pessoa"
                                     " where congelamento_id = :id and chapa = :antiga"),
                                {**parametros, "pessoa": _json({**_doc(x["pessoa"]), "chapa": como_no_cadastro})})
                session.execute(text("update escala_mudancas set chapa = :nova"
                                     " where congelamento_id = :id and chapa = :antiga"), parametros)
    except Exception as falha:  # noqa: BLE001
        print(f"[mudancas da escala] troca de chapa falhou: {type(falha).__name__}: {falha}"[:600])
