-- Troca de chapa no ponto bruto das Horas Extras.
--
-- Só ACRESCENTA duas colunas em he_cpf (precisa da 034). Não altera nem apaga
-- dado. Pode rodar de novo. Rodar ANTES de publicar o código que as usa.
--
-- CONFERIR ANTES:  select count(*) from he_cpf;
-- DEPOIS:          select count(*) from he_cpf where anteriores <> '[]';   -- 0

-- chapas que a pessoa já teve: [{"chapa": "...", "ate": "AAAA-MM-DD"}], 'ate' é o último
-- dia dela; he_cpf.chapa vale depois da última
ALTER TABLE he_cpf ADD COLUMN IF NOT EXISTS anteriores jsonb NOT NULL DEFAULT '[]';

-- chapas com o mesmo nome que alguém já disse serem de outra pessoa: ["..."]
ALTER TABLE he_cpf ADD COLUMN IF NOT EXISTS recusadas jsonb NOT NULL DEFAULT '[]';
