-- Cadastro de colaboradores: sexo (F ou M) e data limite para gozar as férias.
--
-- Só acrescenta duas colunas vazias; não altera nem apaga dado. Pode rodar de novo.
-- Rodar ANTES de publicar o código que as usa.
--
-- CONFERIR ANTES:  select current_database();
-- DEPOIS:          select column_name from information_schema.columns
--                  where table_name = 'colaboradores' and column_name in ('SEXO', 'DATA_LIMITE_FERIAS');

ALTER TABLE colaboradores ADD COLUMN IF NOT EXISTS "SEXO" text;
ALTER TABLE colaboradores ADD COLUMN IF NOT EXISTS "DATA_LIMITE_FERIAS" date;
