-- Mudanças da Escala: o previsto congelado de cada mês e o que mudou depois dele.
--
-- Só CRIA três tabelas (precisa da 031). Não altera nem apaga dado. Pode rodar de novo.
-- Rodar ANTES de publicar o código que as usa.
--
-- CONFERIR ANTES:  select current_database();
-- DEPOIS:          select to_regclass('escala_congelamentos'), to_regclass('escala_congelada'),
--                         to_regclass('escala_mudancas');   -- deve trazer os três nomes

-- cada congelamento de um mês; congelar de novo cria outra versão e a anterior fica guardada
CREATE TABLE IF NOT EXISTS escala_congelamentos (
    id            bigserial PRIMARY KEY,
    mes           text NOT NULL CHECK (mes ~ '^\d{4}-(0[1-9]|1[0-2])$'),
    versao        integer NOT NULL,
    em            timestamptz NOT NULL DEFAULT now(),
    por_id        integer,
    por_nome      text,
    justificativa text,
    UNIQUE (mes, versao)
);

-- a escala de cada pessoa no congelamento: 'previsto' não muda mais; 'atual' é a última que o
-- sistema registrou. São listas com um texto por dia do mês (ver jornada/registro_escala.py)
CREATE TABLE IF NOT EXISTS escala_congelada (
    congelamento_id bigint NOT NULL REFERENCES escala_congelamentos (id) ON DELETE CASCADE,
    chapa           text NOT NULL,
    pessoa          jsonb NOT NULL,
    previsto        jsonb NOT NULL,
    atual           jsonb NOT NULL,
    entrou_em       timestamptz,          -- só de quem entrou na escala depois do congelamento
    PRIMARY KEY (congelamento_id, chapa)
);

CREATE TABLE IF NOT EXISTS escala_mudancas (
    id              bigserial PRIMARY KEY,
    congelamento_id bigint NOT NULL REFERENCES escala_congelamentos (id) ON DELETE CASCADE,
    chapa           text NOT NULL,
    data            date NOT NULL,
    de              text NOT NULL,
    para            text NOT NULL,
    origem          text NOT NULL,
    em              timestamptz NOT NULL DEFAULT now(),
    ator_id         integer,
    ator_nome       text,
    motivo          text,
    motivo_por      text,
    motivo_em       timestamptz
);
CREATE INDEX IF NOT EXISTS escala_mudancas_dia_idx ON escala_mudancas (congelamento_id, chapa, data);

-- como nas demais tabelas: a API pública do Supabase não lê nem grava aqui, só o sistema
ALTER TABLE escala_congelamentos ENABLE ROW LEVEL SECURITY;
ALTER TABLE escala_congelada ENABLE ROW LEVEL SECURITY;
ALTER TABLE escala_mudancas ENABLE ROW LEVEL SECURITY;
