-- Folgas e Férias e Cadastros: uma tabela de documentos. O histórico de quem
-- mudou o quê vai para jornada_auditoria (migration 031, que precisa ter rodado antes).
--
-- Só cria a tabela e acerta a lista de coleções aceitas; não apaga dado. Pode rodar de novo.
--
-- CONFERIR ANTES:  select current_database();
-- DEPOIS:          select to_regclass('folgas_docs');   -- deve trazer o nome

CREATE TABLE IF NOT EXISTS folgas_docs (
    col            text NOT NULL,
    id             text NOT NULL,
    data           jsonb NOT NULL DEFAULT '{}'::jsonb,
    atualizado_por text,
    atualizado_em  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (col, id)
);

ALTER TABLE folgas_docs DROP CONSTRAINT IF EXISTS folgas_docs_col_check;
ALTER TABLE folgas_docs ADD CONSTRAINT folgas_docs_col_check
    CHECK (col IN ('feriado', 'ausencia', 'baixada', 'aquisitivo',
                   'ciclo', 'tipo', 'equipe', 'pos', 'mulher', 'ajuste', 'confirmacao'));
