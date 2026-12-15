-- Controle de Jornada e Horas Extras dentro do Gerenciador (fase 1 da unificacao,
-- ver PLANO_UNIFICACAO_JORNADA_HE.md). So estrutura: nenhum dado e copiado aqui e
-- nenhuma tabela ja existente e alterada.
--
-- Cria as tabelas he_*, jornada_docs e jornada_auditoria, a funcao jornada_merge
-- e os gatilhos "somente insercao" dos historicos. Os valores iniciais de
-- he_config (2 h extras por dia, 5,5 dias por periodo) sao os da Gestao.
--
-- Diferencas em relacao ao banco da Gestao Administrativa:
--   he_cargas.usuario_id e o id inteiro do usuario do Gerenciador (la era uuid);
--   excluir o usuario mantem a carga, com usuario_nome.
--   "auditoria" vira jornada_auditoria, com ator_id inteiro.
--
-- ANTES DE RODAR, conferir que as tabelas ainda nao existem com outro formato
-- (o IF NOT EXISTS manteria a antiga sem avisar). O esperado e nenhuma linha:
--   SELECT table_name FROM information_schema.tables
--    WHERE table_schema = 'public'
--      AND (table_name LIKE 'he\_%' OR table_name LIKE 'jornada\_%');
--
-- DEPOIS DE RODAR, a mesma consulta deve trazer 13 tabelas.
--
-- Pode rodar de novo.

CREATE TABLE IF NOT EXISTS jornada_docs (
    col            text NOT NULL,
    id             text NOT NULL,
    ym             text,
    data           jsonb NOT NULL DEFAULT '{}'::jsonb,
    atualizado_por text,
    atualizado_em  timestamptz NOT NULL DEFAULT now(),
    CHECK (col IN ('emps', 'cic', 'fer', 'aj', 'bh', 'pt', 'tp')),
    PRIMARY KEY (col, id)
);
CREATE INDEX IF NOT EXISTS jornada_docs_ym_idx ON jornada_docs (col, ym);
CREATE INDEX IF NOT EXISTS jornada_docs_atual_idx ON jornada_docs (col, atualizado_em DESC);

CREATE TABLE IF NOT EXISTS he_cargas (
    id           bigserial PRIMARY KEY,
    tipo         text NOT NULL CHECK (tipo IN ('batidas', 'cadastro', 'banco', 'premissas', 'bancodin')),
    arquivo      text,
    usuario_id   integer REFERENCES usuarios (id) ON DELETE SET NULL,
    usuario_nome text,
    iniciada_em  timestamptz NOT NULL DEFAULT now(),
    concluida_em timestamptz,
    linhas       integer NOT NULL DEFAULT 0,
    novas        integer NOT NULL DEFAULT 0,
    alteradas    integer NOT NULL DEFAULT 0,
    iguais       integer NOT NULL DEFAULT 0,
    periodo_ini  date,
    periodo_fim  date
);

CREATE TABLE IF NOT EXISTS he_base (
    chapa              text PRIMARY KEY,
    grupo              text NOT NULL DEFAULT 'Sem vínculo',
    nome               text,
    funcao             text,
    tipo_funcao        text,
    secao              text,
    situacao           text,
    admissao           date,
    rateio             text,
    grpccusto          text,
    tipo_ccusto        text,
    observacao         text,
    afastado           text,
    desligamento       text,
    base               text,
    equipe             text,
    tipo_equipe        text,
    funcao_vaga        text,
    vaga               text,
    setor              text,
    supervisor         text,
    coordenador        text,
    subsetor           text,
    funcao_setor       text,
    chapa_responsavel  text,
    responsavel        text,
    chapa_chefe        text,
    chefe_imediato     text,
    alocado_por        text,
    alocado_em         text,
    fora_operacao      text,
    justificativa      text,
    justificado_por    text,
    data_justificativa text,
    bruto              jsonb NOT NULL DEFAULT '{}'::jsonb,
    manual             boolean NOT NULL DEFAULT false,
    editado_por        text,
    editado_em         timestamptz,
    carga_id           bigint REFERENCES he_cargas (id),
    atualizado_em      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS he_base_grupo_idx ON he_base (grupo);

CREATE TABLE IF NOT EXISTS he_cadastro (
    chapa         text PRIMARY KEY,
    grupo         text,
    base          text,
    setor         text,
    coord         text,
    sup           text,
    eq            text,
    teq           text,
    tf            text,
    carga_id      bigint REFERENCES he_cargas (id),
    atualizado_em timestamptz NOT NULL DEFAULT now(),
    manual        boolean NOT NULL DEFAULT false,
    editado_em    timestamptz,
    editado_por   text
);

CREATE TABLE IF NOT EXISTS he_cadastro_log (
    id      bigserial PRIMARY KEY,
    chapa   text NOT NULL,
    usuario text,
    campos  text[] NOT NULL DEFAULT '{}',
    antes   jsonb NOT NULL,
    depois  jsonb NOT NULL,
    em      timestamptz NOT NULL DEFAULT now()
);

-- Uma linha por colaborador e dia. Minutos desde 00:00.
CREATE TABLE IF NOT EXISTS he_batidas (
    chapa         text NOT NULL,
    data          date NOT NULL,
    nome          text,
    funcao        text,
    batidas       jsonb NOT NULL DEFAULT '[]'::jsonb,
    previsto      jsonb NOT NULL DEFAULT '[0, 0, 0, 0]'::jsonb,
    htrab         integer,
    hbase         integer,
    x_ent         integer NOT NULL DEFAULT 0,
    x_alm         integer NOT NULL DEFAULT 0,
    x_sai         integer NOT NULL DEFAULT 0,
    x_ent2        integer NOT NULL DEFAULT 0,
    x_sai2        integer NOT NULL DEFAULT 0,
    hash          text NOT NULL,
    carga_id      bigint REFERENCES he_cargas (id),
    criado_em     timestamptz NOT NULL DEFAULT now(),
    atualizado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (chapa, data)
);
CREATE INDEX IF NOT EXISTS he_batidas_data_idx ON he_batidas (data);

CREATE TABLE IF NOT EXISTS he_ajustes (
    id       bigserial PRIMARY KEY,
    carga_id bigint REFERENCES he_cargas (id),
    chapa    text NOT NULL,
    data     date NOT NULL,
    campos   text[] NOT NULL DEFAULT '{}',
    antes    jsonb NOT NULL,
    depois   jsonb NOT NULL,
    em       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS he_ajustes_chave_idx ON he_ajustes (chapa, data);
CREATE INDEX IF NOT EXISTS he_ajustes_carga_idx ON he_ajustes (carga_id);

-- periodo = data de fechamento. Tempos em minutos (o saldo pode ser negativo).
CREATE TABLE IF NOT EXISTS he_banco (
    periodo       date NOT NULL,
    chapa         text NOT NULL,
    codccusto     text NOT NULL DEFAULT '',
    ccusto        text,
    nome          text,
    secao         text,
    funcao        text,
    perc_rat      numeric(6, 2),
    extra_ant     integer,
    falta_ant     integer,
    atraso_ant    integer,
    saldo_ant     integer,
    extra_atu     integer,
    falta_atu     integer,
    atraso_atu    integer,
    saldo         integer,
    hash          text NOT NULL,
    carga_id      bigint REFERENCES he_cargas (id),
    criado_em     timestamptz NOT NULL DEFAULT now(),
    atualizado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (periodo, chapa, codccusto)
);
CREATE INDEX IF NOT EXISTS he_banco_chapa_idx ON he_banco (chapa);

CREATE TABLE IF NOT EXISTS he_banco_ajustes (
    id        bigserial PRIMARY KEY,
    carga_id  bigint REFERENCES he_cargas (id),
    periodo   date NOT NULL,
    chapa     text NOT NULL,
    codccusto text NOT NULL DEFAULT '',
    campos    text[] NOT NULL DEFAULT '{}',
    antes     jsonb NOT NULL,
    depois    jsonb NOT NULL,
    em        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS he_banco_ajustes_chapa_idx ON he_banco_ajustes (chapa, periodo);

CREATE TABLE IF NOT EXISTS he_banco_din (
    referencia    date NOT NULL,
    chapa         text NOT NULL,
    nome          text,
    funcao        text,
    ant_real      integer NOT NULL DEFAULT 0,
    ant_atr       integer NOT NULL DEFAULT 0,
    ant_saldo     integer NOT NULL DEFAULT 0,
    atu_real      integer NOT NULL DEFAULT 0,
    atu_atr       integer NOT NULL DEFAULT 0,
    atu_saldo     integer NOT NULL DEFAULT 0,
    positivas     integer NOT NULL DEFAULT 0,
    negativas     integer NOT NULL DEFAULT 0,
    hash          text NOT NULL,
    carga_id      bigint REFERENCES he_cargas (id),
    criado_em     timestamptz NOT NULL DEFAULT now(),
    atualizado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (referencia, chapa)
);

CREATE TABLE IF NOT EXISTS he_premissas (
    tipo          text NOT NULL CHECK (tipo IN ('processo', 'base')),
    chave         text NOT NULL,
    valor         text NOT NULL,
    carga_id      bigint REFERENCES he_cargas (id),
    atualizado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tipo, chave)
);

CREATE TABLE IF NOT EXISTS he_config (
    chave text PRIMARY KEY,
    valor text NOT NULL
);
INSERT INTO he_config (chave, valor)
VALUES ('he_dia_horas', '2'), ('dias_periodo', '5.5')
ON CONFLICT (chave) DO NOTHING;

CREATE TABLE IF NOT EXISTS jornada_auditoria (
    id           bigserial PRIMARY KEY,
    em           timestamptz NOT NULL DEFAULT now(),
    ator_id      integer,
    ator_nome    text,
    ator_usuario text,
    acao         text NOT NULL,
    alvo_tipo    text,
    alvo_id      text,
    alvo_nome    text,
    antes        jsonb,
    depois       jsonb,
    detalhe      text,
    ip           text,
    agente       text
);
CREATE INDEX IF NOT EXISTS jornada_auditoria_em_idx ON jornada_auditoria (em DESC);
CREATE INDEX IF NOT EXISTS jornada_auditoria_alvo_idx ON jornada_auditoria (alvo_id, em DESC);

-- Mescla b em a: objetos se fundem, o resto e substituido, chave com null e removida.
CREATE OR REPLACE FUNCTION jornada_merge(a jsonb, b jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE r jsonb := a; k text; v jsonb;
BEGIN
    IF jsonb_typeof(b) IS DISTINCT FROM 'object' THEN RETURN b; END IF;
    IF jsonb_typeof(r) IS DISTINCT FROM 'object' THEN r := '{}'::jsonb; END IF;
    FOR k, v IN SELECT * FROM jsonb_each(b) LOOP
        IF jsonb_typeof(v) = 'null' THEN r := r - k;
        ELSIF jsonb_typeof(v) = 'object' AND jsonb_typeof(r -> k) = 'object' THEN r := jsonb_set(r, array[k], jornada_merge(r -> k, v));
        ELSE r := jsonb_set(r, array[k], jsonb_strip_nulls(v), true);
        END IF;
    END LOOP;
    RETURN r;
END $$;

CREATE OR REPLACE FUNCTION bloquear_alteracao_he_ajustes() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'O histórico de ajustes de Horas Extras não pode ser alterado nem apagado.';
END $$;

CREATE OR REPLACE FUNCTION bloquear_alteracao_auditoria() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'O registro de auditoria não pode ser alterado nem apagado.';
END $$;

DROP TRIGGER IF EXISTS he_ajustes_somente_insercao ON he_ajustes;
CREATE TRIGGER he_ajustes_somente_insercao BEFORE UPDATE OR DELETE ON he_ajustes
    FOR EACH ROW EXECUTE FUNCTION bloquear_alteracao_he_ajustes();

DROP TRIGGER IF EXISTS he_banco_ajustes_somente_insercao ON he_banco_ajustes;
CREATE TRIGGER he_banco_ajustes_somente_insercao BEFORE UPDATE OR DELETE ON he_banco_ajustes
    FOR EACH ROW EXECUTE FUNCTION bloquear_alteracao_he_ajustes();

DROP TRIGGER IF EXISTS he_cadastro_log_somente_insercao ON he_cadastro_log;
CREATE TRIGGER he_cadastro_log_somente_insercao BEFORE UPDATE OR DELETE ON he_cadastro_log
    FOR EACH ROW EXECUTE FUNCTION bloquear_alteracao_he_ajustes();

DROP TRIGGER IF EXISTS jornada_auditoria_somente_insercao ON jornada_auditoria;
CREATE TRIGGER jornada_auditoria_somente_insercao BEFORE UPDATE OR DELETE ON jornada_auditoria
    FOR EACH ROW EXECUTE FUNCTION bloquear_alteracao_auditoria();

-- Retrato do cadastro do Gerenciador já copiado para a he_base (vinculo.py)
CREATE TABLE IF NOT EXISTS he_vinculo (
    id            integer PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    assinatura    text NOT NULL,
    atualizado_em timestamptz NOT NULL DEFAULT now()
);
