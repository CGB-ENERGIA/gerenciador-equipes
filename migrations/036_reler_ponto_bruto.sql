-- Ponto bruto: limpa as marcações lidas com os horários trocados.
--
-- Até 22/12/2026 a leitura do AFD guardava a hora do registro no lugar da hora da
-- batida. Isto APAGA as marcações do relógio e os dias provisórios; o ponto tratado
-- e a ligação CPF -> chapa ficam. Rodar UMA vez, DEPOIS de publicar a correção, e em
-- seguida importar de novo o arquivo do relógio em Horas Extras > Carga da base.
--
-- DEPOIS:  select count(*) from he_marcacoes;                       -- 0
--          select count(*) from he_batidas where origem = 'bruto';  -- 0
BEGIN;
DELETE FROM he_batidas WHERE origem = 'bruto';
DELETE FROM he_marcacoes;
COMMIT;
