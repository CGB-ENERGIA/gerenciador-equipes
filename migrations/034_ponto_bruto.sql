-- Ponto bruto (arquivo AFD do relógio) nas Horas Extras.
--
-- Só ACRESCENTA: duas tabelas novas e uma coluna em he_batidas (todo dia que já
-- existe fica 'tratado'). Não altera nem apaga dado. Pode rodar de novo.
-- Rodar ANTES de publicar o código que as usa.
--
-- CONFERIR ANTES:  select current_database();
-- DEPOIS:          select count(*) from he_marcacoes;   -- 0
--                  select origem, count(*) from he_batidas group by 1;   -- só 'tratado'

-- cada marcação como veio do relógio (nunca se altera nem se apaga)
CREATE TABLE IF NOT EXISTS he_marcacoes (
    cpf         text NOT NULL,
    marcada_em  timestamp NOT NULL,
    gravada_em  timestamp NOT NULL,
    nsr         bigint,
    coletor     text,
    online      boolean,
    criada_em   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (cpf, marcada_em)
);
CREATE INDEX IF NOT EXISTS he_marcacoes_data_idx ON he_marcacoes (marcada_em);

-- ligação CPF -> chapa (o arquivo do relógio não traz a chapa)
CREATE TABLE IF NOT EXISTS he_cpf (
    cpf           text PRIMARY KEY,
    nome          text,
    chapa         text,
    origem        text NOT NULL DEFAULT 'nome' CHECK (origem IN ('nome', 'manual')),
    atualizado_em timestamptz NOT NULL DEFAULT now()
);

-- de onde veio o dia: 'tratado' (planilha de batidas) ou 'bruto' (provisório, do relógio)
ALTER TABLE he_batidas ADD COLUMN IF NOT EXISTS origem text NOT NULL DEFAULT 'tratado'
    CHECK (origem IN ('tratado', 'bruto'));

-- fecha as tabelas novas para a API do Supabase, como as demais (há CPF nelas):
-- RLS ligada e sem política; o sistema conecta como dono e continua acessando
ALTER TABLE he_marcacoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE he_cpf ENABLE ROW LEVEL SECURITY;
