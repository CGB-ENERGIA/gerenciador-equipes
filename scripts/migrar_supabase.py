"""Copia o banco atual (Neon) para um projeto novo do Supabase.

Origem: DATABASE_URL do .env, aberta em SOMENTE LEITURA.
Destino: SUPABASE_URL do .env.supabase (conexão "Session pooler", porta 5432).

    python scripts/migrar_supabase.py --mostrar-esquema   só mostra o que seria criado
    python scripts/migrar_supabase.py --ensaio            faz tudo e DESFAZ no fim
    python scripts/migrar_supabase.py                     copia de verdade
    python scripts/migrar_supabase.py --substituir        apaga as tabelas do destino e copia de novo

Tudo no destino acontece numa transação só: se algo falhar, nada fica pela metade.
Os dados passam direto de um banco para o outro, sem arquivo no computador.
"""

import sys
import time
from pathlib import Path

import psycopg
from dotenv import dotenv_values

RAIZ = Path(__file__).resolve().parent.parent


def endereco(arquivo, chave):
    url = dotenv_values(RAIZ / arquivo).get(chave)
    if not url:
        sys.exit(f"Falta {chave} no arquivo {arquivo}.")
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def ident(nome):
    return '"' + nome.replace('"', '""') + '"'


def todos(c, sql, *parametros):
    return c.execute(sql, parametros or None).fetchall()


def ler_esquema(o):
    """O esquema public da origem, em comandos SQL separados por etapa."""
    estranhos = todos(o, """select 'tipo ' || typname from pg_type
            where typnamespace = 'public'::regnamespace and typtype in ('e', 'd')
        union all select 'visão ' || relname from pg_class
            where relnamespace = 'public'::regnamespace and relkind in ('v', 'm', 'p', 'f')""")
    if estranhos:
        sys.exit(f"Há objetos que este script não copia: {[x[0] for x in estranhos]}")

    sequencias = todos(o, """select s.sequencename, s.data_type::text, s.increment_by, s.start_value, s.last_value,
            exists (select 1 from pg_depend d where d.deptype = 'i'
                    and d.objid = format('public.%I', s.sequencename)::regclass) as de_identidade
        from pg_sequences s where s.schemaname = 'public'""")
    funcoes = [r[0] for r in todos(o, """select pg_get_functiondef(p.oid) from pg_proc p
        where p.pronamespace = 'public'::regnamespace and p.prokind in ('f', 'p')
          and not exists (select 1 from pg_depend d where d.objid = p.oid and d.deptype = 'e')""")]

    tabelas, criar = [], []
    for (tabela,) in todos(o, "select tablename from pg_tables where schemaname = 'public' order by 1"):
        colunas, copiaveis = [], []
        for nome, tipo, obrigatoria, padrao, identidade, gerada in todos(o, """
                select a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
                       pg_get_expr(d.adbin, d.adrelid), a.attidentity::text, a.attgenerated::text
                from pg_attribute a
                left join pg_attrdef d on d.adrelid = a.attrelid and d.adnum = a.attnum
                where a.attrelid = format('public.%%I', %s::text)::regclass and a.attnum > 0 and not a.attisdropped
                order by a.attnum""", tabela):
            texto = f"{ident(nome)} {tipo}"
            if gerada:
                texto += f" generated always as ({padrao}) " + ("stored" if gerada == "s" else "virtual")
            elif identidade:
                texto += " generated " + ("always" if identidade == "a" else "by default") + " as identity"
            elif padrao:
                texto += f" default {padrao}"
            if obrigatoria:
                texto += " not null"
            colunas.append(texto)
            if not gerada:
                copiaveis.append(ident(nome))
        tabelas.append((tabela, ", ".join(copiaveis)))
        criar.append(f"create table {ident(tabela)} (\n  " + ",\n  ".join(colunas) + "\n)")

    antes = [f"create sequence {ident(n)} as {t} increment by {i} start with {s}"
             for n, t, i, s, _, de_identidade in sequencias if not de_identidade]
    antes += funcoes + criar

    # chaves estrangeiras por último: dependem das chaves primárias
    depois = [f"alter table {ident(t)} add constraint {ident(n)} {d}" for t, n, d in todos(o, """
        select c.relname, k.conname, pg_get_constraintdef(k.oid) from pg_constraint k
        join pg_class c on c.oid = k.conrelid
        where c.relnamespace = 'public'::regnamespace and k.contype in ('p', 'u', 'c', 'x', 'f')
        order by k.contype = 'f', 1, 2""")]
    depois += [r[0] for r in todos(o, """select pg_get_indexdef(i.indexrelid) from pg_index i
        join pg_class c on c.oid = i.indrelid
        where c.relnamespace = 'public'::regnamespace
          and not exists (select 1 from pg_constraint k where k.conindid = i.indexrelid)""")]
    for n, _, _, _, ultimo, _ in sequencias:
        if ultimo is not None:
            depois.append(f"select setval('public.{ident(n)}', {ultimo}, true)")
    depois += [f"alter sequence {ident(s)} owned by {ident(t)}.{ident(a)}" for s, t, a in todos(o, """
        select s.relname, t.relname, a.attname from pg_depend d
        join pg_class s on s.oid = d.objid and s.relkind = 'S'
        join pg_class t on t.oid = d.refobjid
        join pg_attribute a on a.attrelid = t.oid and a.attnum = d.refobjsubid
        where d.deptype = 'a' and s.relnamespace = 'public'::regnamespace""")]
    # gatilhos depois dos dados, para não dispararem durante a cópia
    depois += [r[0] for r in todos(o, """select pg_get_triggerdef(g.oid) from pg_trigger g
        join pg_class c on c.oid = g.tgrelid
        where c.relnamespace = 'public'::regnamespace and not g.tgisinternal""")]

    # a API pública do Supabase não pode ler nada: o sistema conecta direto no Postgres
    fechar = [f"alter table {ident(t)} enable row level security" for t, _ in tabelas]
    fechar += [f"revoke all on all {o_que} in schema public from anon, authenticated"
               for o_que in ("tables", "sequences", "functions")]
    return tabelas, antes, depois, fechar


def resumo_da_tabela(c, tabela):
    """(linhas, assinatura do conteúdo): igual nos dois lados se nada mudou na cópia."""
    return c.execute(
        f"select count(*), md5(coalesce(string_agg(md5(t::text), '' order by md5(t::text)), '')) from {ident(tabela)} t"
    ).fetchone()


def preparar(c):
    for comando in ("set search_path to public", "set timezone to 'UTC'", "set datestyle to 'ISO, YMD'",
                    "set statement_timeout to 0"):
        c.execute(comando)


def main():
    ensaio = "--ensaio" in sys.argv
    substituir = "--substituir" in sys.argv
    with psycopg.connect(endereco(".env", "DATABASE_URL")) as origem:
        origem.read_only = True
        origem.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ  # uma foto só do banco
        preparar(origem)
        tabelas, antes, depois, fechar = ler_esquema(origem)
        if "--mostrar-esquema" in sys.argv:
            print(";\n\n".join(antes + depois + fechar) + ";")
            return

        url = endereco(".env.supabase", "SUPABASE_URL")
        if "supabase" not in url.split("@")[-1]:
            sys.exit("O destino não é um endereço do Supabase. Nada foi feito.")
        if ":6543" in url.split("@")[-1]:
            sys.exit('Use a conexão "Session pooler" (porta 5432) para migrar.')

        with psycopg.connect(url, autocommit=False) as destino:
            preparar(destino)
            existentes = [r[0] for r in todos(destino, "select tablename from pg_tables where schemaname = 'public'")]
            if existentes and not substituir:
                sys.exit(f"O destino já tem {len(existentes)} tabela(s). Para refazer, use --substituir.")
            for t in existentes:
                destino.execute(f"drop table {ident(t)} cascade")
            for (nome,) in todos(destino, "select sequencename from pg_sequences where schemaname = 'public'"):
                destino.execute(f"drop sequence {ident(nome)} cascade")
            destino.execute("set check_function_bodies = off")

            for comando in antes:
                destino.execute(comando)
            print(f"Esquema: {len(tabelas)} tabelas criadas.")

            for tabela, colunas in tabelas:
                inicio = time.time()
                with origem.cursor().copy(f"copy (select {colunas} from {ident(tabela)}) to stdout") as saida:
                    with destino.cursor().copy(f"copy {ident(tabela)} ({colunas}) from stdin") as entrada:
                        for pedaco in saida:
                            entrada.write(pedaco)
                print(f"  {tabela}: copiada em {time.time() - inicio:.1f}s")

            for comando in depois + fechar:
                destino.execute(comando)
            print("Chaves, índices, gatilhos e proteção (RLS) criados.")

            diferentes = []
            for tabela, _ in tabelas:
                a, b = resumo_da_tabela(origem, tabela), resumo_da_tabela(destino, tabela)
                print(f"  {tabela}: origem {a[0]} | destino {b[0]} | {'igual' if a == b else 'DIFERENTE'}")
                if a != b:
                    diferentes.append(tabela)

            if diferentes:
                destino.rollback()
                sys.exit(f"Conteúdo diferente em {diferentes}. Desfeito: o destino ficou como estava.")
            if ensaio:
                destino.rollback()
                print("\nENSAIO concluído sem erros. Desfeito: o destino continua como estava.")
            else:
                destino.commit()
                print("\nMIGRAÇÃO concluída e gravada no Supabase.")


if __name__ == "__main__":
    main()
