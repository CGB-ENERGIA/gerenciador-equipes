"""Consultas das Horas Extras, vindas da Gestão Administrativa
(api/he-analise.js, he-carga.js, _lib/he-base-lib.js e _lib/jornada-saidas.js).
Parâmetros no formato do Postgres ($1, $2...), ver jornada_he.consulta_posicional.
Mudou em relação a ela a conta do dia (CONTAS, com os abonos) e SQL_RESUMO: semana e dia da semana saem por pessoa, e o recorte dos
filtros é feito no navegador (recorte(), em frontend/src/utils/he/analise.js).
"""

# Almoço previsto que não foi batido, num dia de duas batidas: a mesma regra do ponto tratado
# (ponto_regras.almoco_nao_batido).
_ALMOCO = """coalesce((
      select case when y.s3 > 0 and y.i <> y.f and ((y.a <= y.i and y.b >= y.f) or ((y.b <= y.i or y.a >= y.f) and y.b - y.a > 360)) then y.f - y.i end
      from (select x.a, x.b + case when x.b < x.a then 1440 else 0 end as b, x.s3,
              x.s1 + case when x.s1 < x.s0 then 1440 else 0 end as i, x.s2 + case when x.s2 < x.s0 then 1440 else 0 end as f
            from (select (h.batidas->>0)::int as a, (h.batidas->>1)::int as b,
                    case when e.c is not null then e.s0 else (h.previsto->>0)::int end as s0,
                    case when e.c is not null then e.s1 else (h.previsto->>1)::int end as s1,
                    case when e.c is not null then e.s2 else (h.previsto->>2)::int end as s2,
                    case when e.c is not null then e.s3 else (h.previsto->>3)::int end as s3) x) y), 0)"""

# Horas trabalhadas do dia. Dois casos saem das batidas, já sem o almoço não batido:
#     dia que veio só do relógio (origem 'bruto')   o gravado é saída menos entrada
#     planilha com zero hora e batidas completas    a exportação falhou (chapa inteira zerada): vale o que foi batido
HTRAB = f"""case when coalesce(h.htrab, 0) = 0 and jsonb_array_length(h.batidas) in (2, 4)
      then ((h.batidas->>1)::int - (h.batidas->>0)::int + 1440) % 1440
        + case when jsonb_array_length(h.batidas) = 4 then ((h.batidas->>3)::int - (h.batidas->>2)::int + 1440) % 1440 else 0 end
      else h.htrab end
      - case when jsonb_array_length(h.batidas) = 2 and (h.origem = 'bruto' or coalesce(h.htrab, 0) = 0) then {_ALMOCO} else 0 end"""

# Extra do almoço: o tempo previsto de almoço que a pessoa trabalhou (voltou antes, ou saiu depois).
# Com o previsto da Escala é refeita contra ele, pela mesma conta da planilha de batidas; só com as
# quatro batidas. O almoço maior que o previsto é abatido adiante, em "sa".
XALM = """case when e.c is null then h.x_alm
      when jsonb_array_length(h.batidas) = 4 and e.s1 > 0 and e.s2 > 0
      then greatest((e.s2 - e.s1 + 1440) % 1440 - ((h.batidas->>2)::int - (h.batidas->>1)::int + 1440) % 1440, 0) else 0 end"""


def _pontos(refeitos):
    """he_batidas com os dias refeitos (he/acionamentos.py) no lugar dos gravados: a saída depois da
    meia-noite na véspera, com a jornada da noite inteira, e os acionamentos. rse, rsa e rsz são a extra da entrada, do almoço e da
    saída já repartidas; rsl, a duração do almoço."""
    return f"""(
    select x.chapa, x.data, coalesce(r.p, x.batidas) as batidas, x.previsto, case when r.c is null then x.htrab else r.ht end as htrab,
      coalesce(r.hb, x.hbase) as hbase, x.x_ent, x.x_alm, x.x_sai, x.x_ent2, x.x_sai2, case when r.c is null then x.origem else 'refeito' end as origem,
      r.e as rse, r.a as rsa, r.z as rsz, r.l as rsl, x.abono
    from he_batidas x
    left join jsonb_to_recordset(coalesce({refeitos}::jsonb, '[]'::jsonb)) as r(c text, d date, p jsonb, ht int, e int, a int, z int, l int, hb int)
      on r.c = x.chapa and r.d = x.data
  )"""


def _sem_registro(escala):
    """Os dias da Escala que o ponto não tem: o relógio não cria linha para quem não bateu. Entram
    sem batida, para aparecer no detalhe e contar como falta quando havia jornada prevista.
    Só dias já encerrados (há batidas de um dia seguinte) e só para quem tem ponto: depois do
    primeiro registro da pessoa e até 15 dias do último. Mesma regra em ponto_diario.sem_registro."""
    return f"""union all
  select f.chapa, e.d, '[]'::jsonb, jsonb_build_array(e.s0, e.s1, e.s2, e.s3), null::int, e.hb, 0, 0, 0, 0, 0, null::int, null::int, null::int, null::int, 0
  from jsonb_to_recordset(coalesce({escala}::jsonb, '[]'::jsonb)) as e(c text, d date, s0 int, s1 int, s2 int, s3 int, hb int)
  join (select ltrim(chapa, '0') as c, max(chapa) as chapa, min(data) as primeiro, max(data) as ultimo from he_batidas group by 1) f
    on f.c = e.c and e.d between f.primeiro and f.ultimo + 15
  where e.d < (select max(data) from he_batidas where jsonb_array_length(batidas) > 0)
    and not exists (select 1 from he_batidas h where h.chapa = f.chapa and h.data = e.d)"""

# A conta de cada dia (vai no lugar de {contas} nas consultas). Com o horário completo, entrada, almoço e
# saída são medidas pelas batidas contra o horário previsto, e a soma fecha com as horas da jornada:
#     só a manhã ou só a tarde   o almoço previsto não é cobrado de quem não passou por ele
#     horário diferente da base  07:30-12:00 e 14:00-18:00 dá 8h30; se a jornada é 8h, vale a jornada
#     abono (atestado, gestor)   cobre a falta ou o atraso do dia e nunca vira hora extra
CONTAS = """c2 as (
  select c1.*,
    (par and coalesce(hbase, -1) = 0 and coalesce(htrab, 0) > 0) as semj,
    (par and coalesce(hbase, 0) > 0 and coalesce(s0, 0) = 0) as semprev,
    (par and coalesce(hbase, 0) > 0 and s0 > 0 and s3 = 0 and ultima > s0) as parcial,
    (par and coalesce(hbase, 0) > 0 and s0 > 0 and s3 > 0) as completa,
    least(abono, greatest(coalesce(hbase, 0) - coalesce(htrab, 0), 0)) as ab,
    -- na mesma linha do tempo: o que passa da meia-noite soma 1440
    pl + case when pl < p0 then 1440 else 0 end as saiu,
    s3 + case when s3 < s0 then 1440 else 0 end as fim,
    s1 + case when s1 < s0 then 1440 else 0 end as alm_de,
    s2 + case when s2 < s0 then 1440 else 0 end as alm_ate,
    case when s1 > 0 and s2 > 0 then (s2 - s1 + 1440) % 1440 else 0 end as alm_prev
  from c1
), c3 as (
  select c2.*,
    case when semj or semprev then 0 when rse is not null then rse when parcial or completa then s0 - p0 else e0 end as se,
    case when semj or semprev then 0 when rse is not null then rsa when parcial then 0
         when completa and n = 4 and alm_prev > 0 then alm_prev - (p2 - p1 + 1440) % 1440
         -- duas batidas sem passar pelo almoço: ele sai da conta, menos o que o ponto já descontou nas horas
         when completa and n = 2 and htrab > 0 and not (p0 <= alm_de and saiu >= alm_ate) then greatest(alm_prev - greatest(saiu - p0 - htrab, 0), 0)
         when completa then 0 else a0 end as sa,
    case when semj then htrab when semprev then coalesce(htrab, hbase) - hbase when rse is not null then rsz
         when parcial then saiu - ultima + (ultima - s0 - hbase)
         when completa then saiu - fim + (fim - s0 - alm_prev - hbase) else z0 end as sz0
  from c2
), c4 as (
  select c3.*, sz0 + least(ab, greatest(-(se + sa + sz0), 0)) as sz,
    se + sa + sz0 + least(ab, greatest(-(se + sa + sz0), 0)) as bruto,
    case when htrab is not null and hbase is not null then htrab - hbase + ab end as net
  from c3
), c5 as (
  select c4.*, (net is not null and abs(net) <= $3::int) as ader from c4
"""

SQL_RESUMO = r"""
with 
he_prev as (
  -- a partir de 16/12/2026 o previsto é o da jornada (Escala do mês), enviado em $5; antes, o da planilha de batidas
  select h.chapa, h.data, h.batidas,
    case when e.c is not null then jsonb_build_array(e.s0, e.s1, e.s2, e.s3) else h.previsto end as previsto,
    {htrab} as htrab,
    case when e.c is not null then e.hb else h.hbase end as hbase,
    -- com o previsto da Escala, as extras são refeitas contra ele (as da planilha são contra o previsto dela)
    case when e.c is not null then greatest(e.s0 - (h.batidas->>0)::int, 0) else h.x_ent end as x_ent,
    {xalm} as x_alm,
    case when e.c is not null then greatest(((h.batidas->>(jsonb_array_length(h.batidas) - 1))::int + case when (h.batidas->>(jsonb_array_length(h.batidas) - 1))::int < (h.batidas->>0)::int then 1440 else 0 end) - (e.s3 + case when e.s3 < e.s0 then 1440 else 0 end), 0) else h.x_sai end as x_sai,
    case when e.c is not null then greatest(e.s0 - (h.batidas->>0)::int, 0) else h.x_ent2 end as x_ent2,
    case when e.c is not null then greatest(((h.batidas->>(jsonb_array_length(h.batidas) - 1))::int + case when (h.batidas->>(jsonb_array_length(h.batidas) - 1))::int < (h.batidas->>0)::int then 1440 else 0 end) - (e.s3 + case when e.s3 < e.s0 then 1440 else 0 end), 0) else h.x_sai2 end as x_sai2, h.rse, h.rsa, h.rsz, h.rsl, h.abono
  from {pontos} h
  left join jsonb_to_recordset(coalesce($5::jsonb, '[]'::jsonb)) as e(c text, d date, s0 int, s1 int, s2 int, s3 int, hb int)
    on e.c = ltrim(h.chapa, '0') and e.d = h.data
  {sem_registro}
), 
b as (
  select chapa, data, batidas, previsto, htrab, hbase, x_ent, x_alm, x_sai, x_ent2, x_sai2, rse, rsa, rsz, rsl, abono,
    jsonb_array_length(batidas) as n,
    (batidas->>0)::int as p0, (batidas->>1)::int as p1, (batidas->>2)::int as p2,
    (previsto->>0)::int as s0, (previsto->>1)::int as s1, (previsto->>2)::int as s2, (previsto->>3)::int as s3
  from he_prev
  where ($1::date is null or data >= $1::date) and ($2::date is null or data <= $2::date) and ($4::text[] is null or chapa = any($4::text[]))
), c1 as (
  select b.*, (n in (2, 4) or rse is not null) as par,
    case when n in (2, 4) then (batidas->>(n - 1))::int end as pl,
    coalesce(nullif(s3, 0), nullif(s2, 0), nullif(s1, 0), nullif(s0, 0), 0) as ultima,
    case n when 4 then x_ent when 2 then x_ent2 else 0 end as e0,
    case n when 4 then x_alm else 0 end as a0,
    case n when 4 then x_sai when 2 then x_sai2 else 0 end as z0
  from b
), {contas}), d as (
  select c5.chapa, c5.data, c5.batidas, c5.previsto, c5.htrab, c5.hbase, c5.n, c5.par, c5.semj, c5.net, c5.ader, c5.abono,
    c5.se, c5.sa, c5.sz, (n > 0 and not par) as fora,
    case when parcial then ultima end as parc,
    case when ader and bruto <> 0 then 0 else se end as ent,
    case when ader and bruto <> 0 then 0 else sa end as alm,
    case when ader and bruto <> 0 then 0 else sz end as sai,
    case when ader and bruto <> 0 then abs(bruto) else 0 end as descartada,
    -- falta: dia já encerrado, com horas de jornada, nenhuma batida e sem abono que cubra. Sem horário previsto também
    -- conta, menos depois de véspera com batida faltando: pode ser o resto da noite dela
    case when c5.n = 0 and c5.data < current_date and coalesce(c5.hbase, 0) - coalesce(c5.htrab, 0) - c5.ab > $3::int
          and (c5.ultima > 0 or not exists (select 1 from he_batidas v where v.chapa = c5.chapa and v.data = c5.data - 1 and jsonb_array_length(v.batidas) % 2 = 1))
         then coalesce(c5.htrab, 0) + c5.ab - c5.hbase else 0 end as fal,
    jj.j, case when rse is not null then rsl when jj.j > 0 and n >= 4 then (case when p2 - p1 < 0 then p2 - p1 + 1440 else p2 - p1 end) end as alm_dur
  from c5
  left join lateral (
    -- com duas batidas vale a hora trabalhada quando ela é menor: já vem sem o almoço não batido
    select case when c5.n = 2 and c5.htrab > 0 then least(sum(case when q.v < 0 then q.v + 1440 else q.v end), c5.htrab)
      else sum(case when q.v < 0 then q.v + 1440 else q.v end) end::int as j
    from (select (batidas->>(i + 1))::int - (batidas->>i)::int as v from generate_series(0, n - 2, 2) i) q
    where c5.n >= 2 and c5.n % 2 = 0
  ) jj on true
), dd as (
  select d.*, ent + alm + sai + fal as tot from d
),
col as (
  select chapa, sum(ent)::int as ent, sum(alm)::int as alm, sum(sai)::int as sai, sum(fal)::int as fal, sum(tot)::int as tot,
    count(*) filter (where tot > 0)::int as dias_he, count(*) filter (where par)::int as dias_trab,
    count(*) filter (where tot > 120)::int as gt2, count(*) filter (where n % 2 = 1)::int as imp,
    coalesce(sum(j) filter (where j > 0), 0)::int as js, count(*) filter (where j > 0)::int as jn,
    coalesce(sum(alm_dur) filter (where j > 0 and n >= 4), 0)::int as as_, count(*) filter (where j > 0 and n >= 4 and alm_dur is not null)::int as an,
    -- dias já encerrados com número ímpar de batidas em que o ponto apurou horas: a completar no RM
    count(*) filter (where n % 2 = 1 and htrab > 0 and data < current_date and abs(net) > $3::int)::int as imp_d,
    coalesce(sum(net) filter (where n % 2 = 1 and htrab > 0 and data < current_date and abs(net) > $3::int), 0)::int as imp_m,
    sum(descartada)::int as desc_, coalesce(sum(tot) filter (where hbase = 0 and tot > 0), 0)::int as he_sem_j,
    count(*) filter (where hbase = 0 and tot > 0)::int as dias_sem_j
  from dd group by chapa
), rm as (
  -- gerada e compensada como no banco de horas do RM: cada hora no próprio dia, sem levar a madrugada para a véspera.
  -- No dia que a virada mudou, vale a jornada da planilha, que já vem repartida; nos demais, a da Escala, se houver
  select chapa, coalesce(sum(net) filter (where net > $3::int), 0)::int as ger, coalesce(sum(-net) filter (where net < -$3::int), 0)::int as comp
  from (
    select x.chapa, x.ht - x.hb + least(x.abono, greatest(x.hb - x.ht, 0)) as net
    from (
      select h.chapa, h.abono, {htrab} as ht,
        case when r.c is null and e.c is not null then e.hb else h.hbase end as hb
      from he_batidas h
      left join jsonb_to_recordset(coalesce($5::jsonb, '[]'::jsonb)) as e(c text, d date, s0 int, s1 int, s2 int, s3 int, hb int)
        on e.c = ltrim(h.chapa, '0') and e.d = h.data
      left join jsonb_to_recordset(coalesce($6::jsonb, '[]'::jsonb)) as r(c text, d date, p jsonb, hb int)
        on r.c = h.chapa and r.d = h.data and (r.p is distinct from h.batidas or r.hb is not null)
      where ($1::date is null or h.data >= $1::date) and ($2::date is null or h.data <= $2::date) and ($4::text[] is null or h.chapa = any($4::text[]))
        and not (r.c is not null and h.origem = 'bruto')
    ) x
    union all
    -- o relógio não reparte a noite: fica o dia refeito
    select dd.chapa, dd.net from dd
    join jsonb_to_recordset(coalesce($6::jsonb, '[]'::jsonb)) as r(c text, d date, p jsonb, hb int) on r.c = dd.chapa and r.d = dd.data
    join he_batidas h on h.chapa = dd.chapa and h.data = dd.data and h.origem = 'bruto' and (r.p is distinct from h.batidas or r.hb is not null)
  ) y group by chapa
), wk as (
  select chapa, date_trunc('week', data)::date::text as w, sum(ent)::int as ent, sum(alm)::int as alm, sum(sai)::int as sai, sum(tot)::int as tot,
    (bool_or(tot > 0))::int as pos
  from dd group by 1, 2
), dw as (
  select chapa, extract(dow from data)::int as w, sum(ent)::int as ent, sum(alm)::int as alm, sum(sai)::int as sai, sum(tot)::int as tot,
    (bool_or(tot > 0))::int as pos
  from dd group by 1, 2
)
select (select coalesce(json_agg(z), '[]'::json) from (select col.*, coalesce(rm.ger, 0) as ger, coalesce(rm.comp, 0) as comp from col left join rm using (chapa)) z) as colabs,
       (select coalesce(json_agg(json_build_array(chapa, w, ent, alm, sai, tot, pos)), '[]'::json) from wk) as sem,
       (select coalesce(json_agg(json_build_array(chapa, w, ent, alm, sai, tot, pos)), '[]'::json) from dw) as dow""".replace("{htrab}", HTRAB).replace("{xalm}", XALM).replace("{sem_registro}", _sem_registro("$5")).replace("{contas}", CONTAS).replace("{pontos}", _pontos("$6"))

SQL_DIAS = r"""
with 
he_prev as (
  -- a partir de 16/12/2026 o previsto é o da jornada (Escala do mês), enviado em $5; antes, o da planilha de batidas
  select h.chapa, h.data, h.batidas,
    case when e.c is not null then jsonb_build_array(e.s0, e.s1, e.s2, e.s3) else h.previsto end as previsto,
    {htrab} as htrab,
    case when e.c is not null then e.hb else h.hbase end as hbase,
    -- com o previsto da Escala, as extras são refeitas contra ele (as da planilha são contra o previsto dela)
    case when e.c is not null then greatest(e.s0 - (h.batidas->>0)::int, 0) else h.x_ent end as x_ent,
    {xalm} as x_alm,
    case when e.c is not null then greatest(((h.batidas->>(jsonb_array_length(h.batidas) - 1))::int + case when (h.batidas->>(jsonb_array_length(h.batidas) - 1))::int < (h.batidas->>0)::int then 1440 else 0 end) - (e.s3 + case when e.s3 < e.s0 then 1440 else 0 end), 0) else h.x_sai end as x_sai,
    case when e.c is not null then greatest(e.s0 - (h.batidas->>0)::int, 0) else h.x_ent2 end as x_ent2,
    case when e.c is not null then greatest(((h.batidas->>(jsonb_array_length(h.batidas) - 1))::int + case when (h.batidas->>(jsonb_array_length(h.batidas) - 1))::int < (h.batidas->>0)::int then 1440 else 0 end) - (e.s3 + case when e.s3 < e.s0 then 1440 else 0 end), 0) else h.x_sai2 end as x_sai2, h.rse, h.rsa, h.rsz, h.rsl, h.abono
  from {pontos} h
  left join jsonb_to_recordset(coalesce($5::jsonb, '[]'::jsonb)) as e(c text, d date, s0 int, s1 int, s2 int, s3 int, hb int)
    on e.c = ltrim(h.chapa, '0') and e.d = h.data
  {sem_registro}
), 
b as (
  select chapa, data, batidas, previsto, htrab, hbase, x_ent, x_alm, x_sai, x_ent2, x_sai2, rse, rsa, rsz, rsl, abono,
    jsonb_array_length(batidas) as n,
    (batidas->>0)::int as p0, (batidas->>1)::int as p1, (batidas->>2)::int as p2,
    (previsto->>0)::int as s0, (previsto->>1)::int as s1, (previsto->>2)::int as s2, (previsto->>3)::int as s3
  from he_prev
  where ($1::date is null or data >= $1::date) and ($2::date is null or data <= $2::date) and ($4::text[] is null or chapa = any($4::text[]))
), c1 as (
  select b.*, (n in (2, 4) or rse is not null) as par,
    case when n in (2, 4) then (batidas->>(n - 1))::int end as pl,
    coalesce(nullif(s3, 0), nullif(s2, 0), nullif(s1, 0), nullif(s0, 0), 0) as ultima,
    case n when 4 then x_ent when 2 then x_ent2 else 0 end as e0,
    case n when 4 then x_alm else 0 end as a0,
    case n when 4 then x_sai when 2 then x_sai2 else 0 end as z0
  from b
), {contas}), d as (
  select c5.chapa, c5.data, c5.batidas, c5.previsto, c5.htrab, c5.hbase, c5.n, c5.par, c5.semj, c5.net, c5.ader, c5.abono,
    c5.se, c5.sa, c5.sz, (n > 0 and not par) as fora,
    case when parcial then ultima end as parc,
    case when ader and bruto <> 0 then 0 else se end as ent,
    case when ader and bruto <> 0 then 0 else sa end as alm,
    case when ader and bruto <> 0 then 0 else sz end as sai,
    case when ader and bruto <> 0 then abs(bruto) else 0 end as descartada,
    -- falta: dia já encerrado, com horas de jornada, nenhuma batida e sem abono que cubra. Sem horário previsto também
    -- conta, menos depois de véspera com batida faltando: pode ser o resto da noite dela
    case when c5.n = 0 and c5.data < current_date and coalesce(c5.hbase, 0) - coalesce(c5.htrab, 0) - c5.ab > $3::int
          and (c5.ultima > 0 or not exists (select 1 from he_batidas v where v.chapa = c5.chapa and v.data = c5.data - 1 and jsonb_array_length(v.batidas) % 2 = 1))
         then coalesce(c5.htrab, 0) + c5.ab - c5.hbase else 0 end as fal,
    jj.j, case when rse is not null then rsl when jj.j > 0 and n >= 4 then (case when p2 - p1 < 0 then p2 - p1 + 1440 else p2 - p1 end) end as alm_dur
  from c5
  left join lateral (
    -- com duas batidas vale a hora trabalhada quando ela é menor: já vem sem o almoço não batido
    select case when c5.n = 2 and c5.htrab > 0 then least(sum(case when q.v < 0 then q.v + 1440 else q.v end), c5.htrab)
      else sum(case when q.v < 0 then q.v + 1440 else q.v end) end::int as j
    from (select (batidas->>(i + 1))::int - (batidas->>i)::int as v from generate_series(0, n - 2, 2) i) q
    where c5.n >= 2 and c5.n % 2 = 0
  ) jj on true
), dd as (
  select d.*, ent + alm + sai + fal as tot from d
)
select data::text as data, batidas as p, previsto as s, htrab as ht, hbase as hb, abono as ab, net, ader, fora, semj as sem_j, parc,
  se as s_ent, sa as s_alm, sz as s_sai, fal, tot, descartada as desc_, greatest(-tot, 0) as neg
from dd order by data""".replace("{htrab}", HTRAB).replace("{xalm}", XALM).replace("{sem_registro}", _sem_registro("$5")).replace("{contas}", CONTAS).replace("{pontos}", _pontos("$6"))

# exportação da base de batidas: as mesmas contas do detalhe, para várias chapas de uma vez
SQL_EXPORTAR = SQL_DIAS[:SQL_DIAS.rindex("select data::text")] + """
select dd.chapa, dd.data::text as data, dd.batidas as p, dd.previsto as s, dd.htrab as ht, dd.hbase as hb, dd.abono as ab, dd.ader, dd.fora,
  dd.semj as sem_j, dd.parc, dd.ent, dd.alm, dd.sai, dd.fal, dd.tot, dd.descartada as desc_, greatest(-dd.tot, 0) as neg, coalesce(h.origem, 'sem registro') as origem
from dd left join he_batidas h on h.chapa = dd.chapa and h.data = dd.data order by dd.chapa, dd.data"""

SQL_QUANDO = r"""
with 
he_prev as (
  -- a partir de 16/12/2026 o previsto é o da jornada (Escala do mês), enviado em $7; antes, o da planilha de batidas
  select h.chapa, h.data, h.batidas,
    case when e.c is not null then jsonb_build_array(e.s0, e.s1, e.s2, e.s3) else h.previsto end as previsto,
    {htrab} as htrab,
    case when e.c is not null then e.hb else h.hbase end as hbase,
    -- com o previsto da Escala, as extras são refeitas contra ele (as da planilha são contra o previsto dela)
    case when e.c is not null then greatest(e.s0 - (h.batidas->>0)::int, 0) else h.x_ent end as x_ent,
    {xalm} as x_alm,
    case when e.c is not null then greatest(((h.batidas->>(jsonb_array_length(h.batidas) - 1))::int + case when (h.batidas->>(jsonb_array_length(h.batidas) - 1))::int < (h.batidas->>0)::int then 1440 else 0 end) - (e.s3 + case when e.s3 < e.s0 then 1440 else 0 end), 0) else h.x_sai end as x_sai,
    case when e.c is not null then greatest(e.s0 - (h.batidas->>0)::int, 0) else h.x_ent2 end as x_ent2,
    case when e.c is not null then greatest(((h.batidas->>(jsonb_array_length(h.batidas) - 1))::int + case when (h.batidas->>(jsonb_array_length(h.batidas) - 1))::int < (h.batidas->>0)::int then 1440 else 0 end) - (e.s3 + case when e.s3 < e.s0 then 1440 else 0 end), 0) else h.x_sai2 end as x_sai2, h.rse, h.rsa, h.rsz, h.rsl, h.abono
  from {pontos} h
  left join jsonb_to_recordset(coalesce($7::jsonb, '[]'::jsonb)) as e(c text, d date, s0 int, s1 int, s2 int, s3 int, hb int)
    on e.c = ltrim(h.chapa, '0') and e.d = h.data
  {sem_registro}
), 
b as (
  select chapa, data, batidas, previsto, htrab, hbase, x_ent, x_alm, x_sai, x_ent2, x_sai2, rse, rsa, rsz, rsl, abono,
    jsonb_array_length(batidas) as n,
    (batidas->>0)::int as p0, (batidas->>1)::int as p1, (batidas->>2)::int as p2,
    (previsto->>0)::int as s0, (previsto->>1)::int as s1, (previsto->>2)::int as s2, (previsto->>3)::int as s3
  from he_prev
  where ($1::date is null or data >= $1::date) and ($2::date is null or data <= $2::date) and ($4::text[] is null or chapa = any($4::text[]))
), c1 as (
  select b.*, (n in (2, 4) or rse is not null) as par,
    case when n in (2, 4) then (batidas->>(n - 1))::int end as pl,
    coalesce(nullif(s3, 0), nullif(s2, 0), nullif(s1, 0), nullif(s0, 0), 0) as ultima,
    case n when 4 then x_ent when 2 then x_ent2 else 0 end as e0,
    case n when 4 then x_alm else 0 end as a0,
    case n when 4 then x_sai when 2 then x_sai2 else 0 end as z0
  from b
), {contas}), d as (
  select c5.chapa, c5.data, c5.batidas, c5.previsto, c5.htrab, c5.hbase, c5.n, c5.par, c5.semj, c5.net, c5.ader, c5.abono,
    c5.se, c5.sa, c5.sz, (n > 0 and not par) as fora,
    case when parcial then ultima end as parc,
    case when ader and bruto <> 0 then 0 else se end as ent,
    case when ader and bruto <> 0 then 0 else sa end as alm,
    case when ader and bruto <> 0 then 0 else sz end as sai,
    case when ader and bruto <> 0 then abs(bruto) else 0 end as descartada,
    -- falta: dia já encerrado, com horas de jornada, nenhuma batida e sem abono que cubra. Sem horário previsto também
    -- conta, menos depois de véspera com batida faltando: pode ser o resto da noite dela
    case when c5.n = 0 and c5.data < current_date and coalesce(c5.hbase, 0) - coalesce(c5.htrab, 0) - c5.ab > $3::int
          and (c5.ultima > 0 or not exists (select 1 from he_batidas v where v.chapa = c5.chapa and v.data = c5.data - 1 and jsonb_array_length(v.batidas) % 2 = 1))
         then coalesce(c5.htrab, 0) + c5.ab - c5.hbase else 0 end as fal,
    jj.j, case when rse is not null then rsl when jj.j > 0 and n >= 4 then (case when p2 - p1 < 0 then p2 - p1 + 1440 else p2 - p1 end) end as alm_dur
  from c5
  left join lateral (
    -- com duas batidas vale a hora trabalhada quando ela é menor: já vem sem o almoço não batido
    select case when c5.n = 2 and c5.htrab > 0 then least(sum(case when q.v < 0 then q.v + 1440 else q.v end), c5.htrab)
      else sum(case when q.v < 0 then q.v + 1440 else q.v end) end::int as j
    from (select (batidas->>(i + 1))::int - (batidas->>i)::int as v from generate_series(0, n - 2, 2) i) q
    where c5.n >= 2 and c5.n % 2 = 0
  ) jj on true
), dd as (
  select d.*, ent + alm + sai + fal as tot from d
)
select chapa, sum(ent)::int as ent, sum(alm)::int as alm, sum(sai)::int as sai, sum(tot)::int as tot, count(*) filter (where tot <> 0)::int as dias,
  string_agg(to_char(data, 'DD/MM') || ' ' || case when tot < 0 then '-' else '' end || lpad((abs(tot) / 60)::text, 2, '0') || ':' || lpad((abs(tot) % 60)::text, 2, '0'), ', ' order by data) filter (where tot <> 0) as datas
from dd
where case when $6::text = 'semana' then date_trunc('week', data)::date::text = $5::text else extract(dow from data)::int = $5::int end
group by chapa having sum(tot) <> 0 order by sum(tot) desc""".replace("{htrab}", HTRAB).replace("{xalm}", XALM).replace("{sem_registro}", _sem_registro("$7")).replace("{contas}", CONTAS).replace("{pontos}", _pontos("$8"))

SQL_BANCO_DIN = r"""
with 
he_prev as (
  -- a partir de 16/12/2026 o previsto é o da jornada (Escala do mês), enviado em $6; antes, o da planilha de batidas
  select h.chapa, h.data, h.batidas,
    case when e.c is not null then jsonb_build_array(e.s0, e.s1, e.s2, e.s3) else h.previsto end as previsto,
    {htrab} as htrab,
    case when e.c is not null then e.hb else h.hbase end as hbase,
    -- com o previsto da Escala, as extras são refeitas contra ele (as da planilha são contra o previsto dela)
    case when e.c is not null then greatest(e.s0 - (h.batidas->>0)::int, 0) else h.x_ent end as x_ent,
    {xalm} as x_alm,
    case when e.c is not null then greatest(((h.batidas->>(jsonb_array_length(h.batidas) - 1))::int + case when (h.batidas->>(jsonb_array_length(h.batidas) - 1))::int < (h.batidas->>0)::int then 1440 else 0 end) - (e.s3 + case when e.s3 < e.s0 then 1440 else 0 end), 0) else h.x_sai end as x_sai,
    case when e.c is not null then greatest(e.s0 - (h.batidas->>0)::int, 0) else h.x_ent2 end as x_ent2,
    case when e.c is not null then greatest(((h.batidas->>(jsonb_array_length(h.batidas) - 1))::int + case when (h.batidas->>(jsonb_array_length(h.batidas) - 1))::int < (h.batidas->>0)::int then 1440 else 0 end) - (e.s3 + case when e.s3 < e.s0 then 1440 else 0 end), 0) else h.x_sai2 end as x_sai2, h.rse, h.rsa, h.rsz, h.rsl, h.abono
  from {pontos} h
  left join jsonb_to_recordset(coalesce($6::jsonb, '[]'::jsonb)) as e(c text, d date, s0 int, s1 int, s2 int, s3 int, hb int)
    on e.c = ltrim(h.chapa, '0') and e.d = h.data
  {sem_registro}
), 
b as (
  select chapa, data, batidas, previsto, htrab, hbase, x_ent, x_alm, x_sai, x_ent2, x_sai2, rse, rsa, rsz, rsl, abono,
    jsonb_array_length(batidas) as n,
    (batidas->>0)::int as p0, (batidas->>1)::int as p1, (batidas->>2)::int as p2,
    (previsto->>0)::int as s0, (previsto->>1)::int as s1, (previsto->>2)::int as s2, (previsto->>3)::int as s3
  from he_prev
  where ($1::date is null or data >= $1::date) and ($2::date is null or data <= $2::date) and ($4::text[] is null or chapa = any($4::text[]))
), c1 as (
  select b.*, (n in (2, 4) or rse is not null) as par,
    case when n in (2, 4) then (batidas->>(n - 1))::int end as pl,
    coalesce(nullif(s3, 0), nullif(s2, 0), nullif(s1, 0), nullif(s0, 0), 0) as ultima,
    case n when 4 then x_ent when 2 then x_ent2 else 0 end as e0,
    case n when 4 then x_alm else 0 end as a0,
    case n when 4 then x_sai when 2 then x_sai2 else 0 end as z0
  from b
), {contas}), d as (
  select c5.chapa, c5.data, c5.batidas, c5.previsto, c5.htrab, c5.hbase, c5.n, c5.par, c5.semj, c5.net, c5.ader, c5.abono,
    c5.se, c5.sa, c5.sz, (n > 0 and not par) as fora,
    case when parcial then ultima end as parc,
    case when ader and bruto <> 0 then 0 else se end as ent,
    case when ader and bruto <> 0 then 0 else sa end as alm,
    case when ader and bruto <> 0 then 0 else sz end as sai,
    case when ader and bruto <> 0 then abs(bruto) else 0 end as descartada,
    -- falta: dia já encerrado, com horas de jornada, nenhuma batida e sem abono que cubra. Sem horário previsto também
    -- conta, menos depois de véspera com batida faltando: pode ser o resto da noite dela
    case when c5.n = 0 and c5.data < current_date and coalesce(c5.hbase, 0) - coalesce(c5.htrab, 0) - c5.ab > $3::int
          and (c5.ultima > 0 or not exists (select 1 from he_batidas v where v.chapa = c5.chapa and v.data = c5.data - 1 and jsonb_array_length(v.batidas) % 2 = 1))
         then coalesce(c5.htrab, 0) + c5.ab - c5.hbase else 0 end as fal,
    jj.j, case when rse is not null then rsl when jj.j > 0 and n >= 4 then (case when p2 - p1 < 0 then p2 - p1 + 1440 else p2 - p1 end) end as alm_dur
  from c5
  left join lateral (
    -- com duas batidas vale a hora trabalhada quando ela é menor: já vem sem o almoço não batido
    select case when c5.n = 2 and c5.htrab > 0 then least(sum(case when q.v < 0 then q.v + 1440 else q.v end), c5.htrab)
      else sum(case when q.v < 0 then q.v + 1440 else q.v end) end::int as j
    from (select (batidas->>(i + 1))::int - (batidas->>i)::int as v from generate_series(0, n - 2, 2) i) q
    where c5.n >= 2 and c5.n % 2 = 0
  ) jj on true
), dd as (
  select d.*, ent + alm + sai + fal as tot from d
),
sis as (select chapa, sum(tot) filter (where data <= $5::date)::int as he_ate, sum(tot) filter (where data > $5::date)::int as he_apos from dd group by chapa),
bk as (
  select chapa, nome, funcao, ant_real as ea, ant_atr as aa, atu_real as ee, atu_atr as ae from he_banco_din where referencia = $5::date
)
select bk.chapa, bk.nome, bk.funcao, bk.ea, bk.aa, bk.ee, bk.ae, sis.he_ate, sis.he_apos from bk left join sis on sis.chapa = bk.chapa order by bk.nome""".replace("{htrab}", HTRAB).replace("{xalm}", XALM).replace("{sem_registro}", _sem_registro("$6")).replace("{contas}", CONTAS).replace("{pontos}", _pontos("$7"))

# O tratado tem prioridade, menos no dia que ainda não fechou nele: sem nenhuma batida, ou com
# batidas em número ímpar e nenhuma hora apurada (falta a saída). Ímpar COM horas é dia fechado:
# no turno da noite o tratado guarda a saída no dia seguinte. Mesma regra em
# he_bruto.tratado_incompleto.
def _incompleto(batidas, htrab):
    return (f"(jsonb_array_length({batidas}) = 0 or"
            f" (jsonb_array_length({batidas}) % 2 = 1 and coalesce({htrab}, 0) = 0))")


# o dia incompleto fica com as batidas do relógio quando ele tem mais (o previsto e a jornada
# base são sempre os do tratado)
def _relogio_fica(atual, novo_p, novo_ht):
    return (f"({atual}.origem = 'bruto' and jsonb_array_length({atual}.batidas) > jsonb_array_length({novo_p})"
            f" and {_incompleto(novo_p, novo_ht)})")


RELOGIO_FICA = _relogio_fica("he_batidas", "excluded.batidas", "excluded.htrab")

SQL_BATIDAS = r"""
with novos as (
  select * from jsonb_to_recordset($1::jsonb) as r(chapa text, data date, nome text, funcao text, p jsonb, s jsonb,
    ht int, hb int, xe int, xa int, xs int, xe2 int, xs2 int, ab int, hash text)
), antigos as (
  select b.* from he_batidas b join novos n on n.chapa = b.chapa and n.data = b.data where b.hash <> n.hash
    and not {antigo_fica}
), aj as (
  insert into he_ajustes (carga_id, chapa, data, antes, depois, campos)
  select $2::bigint, a.chapa, a.data,
    jsonb_build_object('p', a.batidas, 's', a.previsto, 'ht', a.htrab, 'hb', a.hbase, 'xe', a.x_ent, 'xa', a.x_alm, 'xs', a.x_sai, 'xe2', a.x_ent2, 'xs2', a.x_sai2, 'ab', a.abono),
    jsonb_build_object('p', n.p, 's', n.s, 'ht', n.ht, 'hb', n.hb, 'xe', n.xe, 'xa', n.xa, 'xs', n.xs, 'xe2', n.xe2, 'xs2', n.xs2, 'ab', coalesce(n.ab, 0)),
    array_remove(array[
      case when a.batidas  is distinct from n.p   then 'batidas' end,
      case when a.previsto is distinct from n.s   then 'previsto' end,
      case when a.htrab    is distinct from n.ht  then 'HTRAB' end,
      case when a.hbase    is distinct from n.hb  then 'HBASE' end,
      case when a.x_ent    is distinct from n.xe  then 'EXTRA ENTRADA' end,
      case when a.x_alm    is distinct from n.xa  then 'EXTRA ALMOÇO' end,
      case when a.x_sai    is distinct from n.xs  then 'EXTRA SAIDA' end,
      case when a.x_ent2   is distinct from n.xe2 then 'EXTRA ENTRADA2' end,
      case when a.x_sai2   is distinct from n.xs2 then 'EXTRA SAIDA2' end,
      case when a.abono    is distinct from coalesce(n.ab, 0) then 'ABONO' end
    ], null)
  from antigos a join novos n on n.chapa = a.chapa and n.data = a.data
  returning 1
), up as (
  insert into he_batidas (chapa, data, nome, funcao, batidas, previsto, htrab, hbase, x_ent, x_alm, x_sai, x_ent2, x_sai2, abono, hash, carga_id)
  select chapa, data, nome, funcao, p, s, ht, hb, xe, xa, xs, xe2, xs2, coalesce(ab, 0), hash, $2::bigint from novos
  on conflict (chapa, data) do update set nome = excluded.nome, funcao = excluded.funcao,
    batidas = case when {fica} then he_batidas.batidas else excluded.batidas end, previsto = excluded.previsto,
    htrab = case when {fica} then he_batidas.htrab else excluded.htrab end, hbase = excluded.hbase, x_ent = excluded.x_ent, x_alm = excluded.x_alm, x_sai = excluded.x_sai,
    x_ent2 = excluded.x_ent2, x_sai2 = excluded.x_sai2, abono = excluded.abono, hash = case when {fica} then he_batidas.hash else excluded.hash end,
    carga_id = excluded.carga_id, atualizado_em = now(), origem = case when {fica} then 'bruto' else 'tratado' end
  where case when {fica}
    then he_batidas.carga_id is null or (he_batidas.previsto, he_batidas.hbase, he_batidas.abono) is distinct from (excluded.previsto, excluded.hbase, excluded.abono)
    else he_batidas.hash <> excluded.hash or he_batidas.origem <> 'tratado' end
  returning (xmax = 0) as inserido
)
select count(*) filter (where inserido)::int as novas, count(*) filter (where not inserido)::int as alteradas from up""".replace("{fica}", RELOGIO_FICA).replace(
    "{antigo_fica}", _relogio_fica("b", "n.p", "n.ht"))

# dia do ponto bruto (provisório): entra onde não há dia ou onde o tratado está incompleto e o
# relógio tem mais batidas, e atualiza outro dia bruto. Nunca toca num dia tratado já fechado.
TRATADO_FECHADO = "not " + _incompleto("batidas", "htrab")

SQL_BRUTO = r"""
with novos as (
  select * from jsonb_to_recordset($1::jsonb) as r(chapa text, data date, nome text, funcao text, p jsonb, s jsonb,
    ht int, hb int, xe int, xa int, xs int, xe2 int, xs2 int, hash text)
), up as (
  insert into he_batidas (chapa, data, nome, funcao, batidas, previsto, htrab, hbase, x_ent, x_alm, x_sai, x_ent2, x_sai2, hash, origem)
  select chapa, data, nome, funcao, p, s, ht, hb, xe, xa, xs, xe2, xs2, hash, 'bruto' from novos
  on conflict (chapa, data) do update set batidas = excluded.batidas, htrab = excluded.htrab, hash = excluded.hash, atualizado_em = now(), origem = 'bruto'
  where case when he_batidas.origem = 'bruto' then he_batidas.hash <> excluded.hash else {incompleto} and jsonb_array_length(excluded.batidas) > jsonb_array_length(he_batidas.batidas) end
  returning (xmax = 0) as inserido
)
select count(*) filter (where inserido)::int as novas, count(*) filter (where not inserido)::int as alteradas from up""".replace(
    "{incompleto}", _incompleto("he_batidas.batidas", "he_batidas.htrab"))

SQL_CADASTRO = r"""
with novos as (
  select * from jsonb_to_recordset($1::jsonb) as r(chapa text, grupo text, base text, setor text, coord text, sup text, eq text, teq text, tf text)
), up as (
  insert into he_cadastro (chapa, grupo, base, setor, coord, sup, eq, teq, tf, carga_id)
  select chapa, grupo, base, setor, coord, sup, eq, teq, tf, $2::bigint from novos
  on conflict (chapa) do update set grupo = excluded.grupo, base = excluded.base, setor = excluded.setor, coord = excluded.coord,
    sup = excluded.sup, eq = excluded.eq, teq = excluded.teq, tf = excluded.tf, carga_id = excluded.carga_id, atualizado_em = now()
  where he_cadastro.manual is not true and (he_cadastro.grupo, he_cadastro.base, he_cadastro.setor, he_cadastro.coord, he_cadastro.sup, he_cadastro.eq, he_cadastro.teq, he_cadastro.tf)
    is distinct from (excluded.grupo, excluded.base, excluded.setor, excluded.coord, excluded.sup, excluded.eq, excluded.teq, excluded.tf)
  returning (xmax = 0) as inserido
)
select count(*) filter (where inserido)::int as novas, count(*) filter (where not inserido)::int as alteradas from up"""

SQL_BANCO = r"""
with novos as (
  select * from jsonb_to_recordset($1::jsonb) as r(chapa text, codccusto text, ccusto text, nome text, secao text, funcao text, perc numeric,
    ea int, fa int, aa int, sa int, ee int, fe int, ae int, s int, hash text)
), antigos as (
  select b.* from he_banco b join novos n on n.chapa = b.chapa and n.codccusto = b.codccusto and b.periodo = $3::date where b.hash <> n.hash
), aj as (
  insert into he_banco_ajustes (carga_id, periodo, chapa, codccusto, antes, depois, campos)
  select $2::bigint, $3::date, a.chapa, a.codccusto,
    jsonb_build_object('ccusto', a.ccusto, 'secao', a.secao, 'perc', a.perc_rat, 'ea', a.extra_ant, 'fa', a.falta_ant, 'aa', a.atraso_ant, 'sa', a.saldo_ant, 'ee', a.extra_atu, 'fe', a.falta_atu, 'ae', a.atraso_atu, 's', a.saldo),
    jsonb_build_object('ccusto', n.ccusto, 'secao', n.secao, 'perc', n.perc, 'ea', n.ea, 'fa', n.fa, 'aa', n.aa, 'sa', n.sa, 'ee', n.ee, 'fe', n.fe, 'ae', n.ae, 's', n.s),
    array_remove(array[
      case when a.ccusto     is distinct from n.ccusto then 'CCUSTO' end,
      case when a.secao      is distinct from n.secao  then 'SECAO' end,
      case when a.perc_rat   is distinct from n.perc   then 'PERC_RAT' end,
      case when a.extra_ant  is distinct from n.ea then 'EXTRA_ANT' end,
      case when a.falta_ant  is distinct from n.fa then 'FALTA_ANT' end,
      case when a.atraso_ant is distinct from n.aa then 'ATRASO_ANT' end,
      case when a.saldo_ant  is distinct from n.sa then 'SALDOANT' end,
      case when a.extra_atu  is distinct from n.ee then 'EXTRA_ATU' end,
      case when a.falta_atu  is distinct from n.fe then 'FALTA_ATU' end,
      case when a.atraso_atu is distinct from n.ae then 'ATRASO_ATU' end,
      case when a.saldo      is distinct from n.s  then 'SALDO' end
    ], null)
  from antigos a join novos n on n.chapa = a.chapa and n.codccusto = a.codccusto
  returning 1
), up as (
  insert into he_banco (periodo, chapa, codccusto, ccusto, nome, secao, funcao, perc_rat, extra_ant, falta_ant, atraso_ant, saldo_ant,
      extra_atu, falta_atu, atraso_atu, saldo, hash, carga_id)
  select $3::date, chapa, codccusto, ccusto, nome, secao, funcao, perc, ea, fa, aa, sa, ee, fe, ae, s, hash, $2::bigint from novos
  on conflict (periodo, chapa, codccusto) do update set ccusto = excluded.ccusto, nome = excluded.nome, secao = excluded.secao, funcao = excluded.funcao,
    perc_rat = excluded.perc_rat, extra_ant = excluded.extra_ant, falta_ant = excluded.falta_ant, atraso_ant = excluded.atraso_ant, saldo_ant = excluded.saldo_ant,
    extra_atu = excluded.extra_atu, falta_atu = excluded.falta_atu, atraso_atu = excluded.atraso_atu, saldo = excluded.saldo,
    hash = excluded.hash, carga_id = excluded.carga_id, atualizado_em = now()
  where he_banco.hash <> excluded.hash
  returning (xmax = 0) as inserido
)
select count(*) filter (where inserido)::int as novas, count(*) filter (where not inserido)::int as alteradas from up"""

SQL_PREMISSAS = r"""
with novos as (select * from jsonb_to_recordset($1::jsonb) as r(tipo text, chave text, valor text)),
up as (
  insert into he_premissas (tipo, chave, valor, carga_id) select tipo, chave, valor, $2::bigint from novos
  on conflict (tipo, chave) do update set valor = excluded.valor, carga_id = excluded.carga_id, atualizado_em = now()
  where he_premissas.valor <> excluded.valor
  returning (xmax = 0) as inserido
)
select count(*) filter (where inserido)::int as novas, count(*) filter (where not inserido)::int as alteradas from up"""

SQL_DIN = r"""
with novos as (
  select * from jsonb_to_recordset($1::jsonb) as r(chapa text, nome text, funcao text, ar int, aa int, "as" int, tr int, ta int, ts int, pos int, neg int, hash text)
), antigos as (
  select b.* from he_banco_din b join novos n on n.chapa = b.chapa and b.referencia = $3::date where b.hash <> n.hash
), aj as (
  insert into he_banco_ajustes (carga_id, periodo, chapa, codccusto, antes, depois, campos)
  select $2::bigint, $3::date, a.chapa, 'DIN',
    jsonb_build_object('ea', a.ant_real, 'aa', a.ant_atr, 'sa', a.ant_saldo, 'ee', a.atu_real, 'ae', a.atu_atr, 's', a.atu_saldo, 'pos', a.positivas, 'neg', a.negativas),
    jsonb_build_object('ea', n.ar, 'aa', n.aa, 'sa', n."as", 'ee', n.tr, 'ae', n.ta, 's', n.ts, 'pos', n.pos, 'neg', n.neg),
    array_remove(array[
      case when a.ant_real  is distinct from n.ar  then 'ANT_REALIZADAS' end,
      case when a.ant_atr   is distinct from n.aa  then 'ANT_ATRASOS' end,
      case when a.ant_saldo is distinct from n."as" then 'ANT_SALDO' end,
      case when a.atu_real  is distinct from n.tr  then 'ATUAL_REALIZADAS' end,
      case when a.atu_atr   is distinct from n.ta  then 'ATUAL_ATRASOS' end,
      case when a.atu_saldo is distinct from n.ts  then 'ATUAL_SALDO' end,
      case when a.positivas is distinct from n.pos then 'POSITIVAS' end,
      case when a.negativas is distinct from n.neg then 'NEGATIVAS' end
    ], null)
  from antigos a join novos n on n.chapa = a.chapa
  returning 1
), up as (
  insert into he_banco_din (referencia, chapa, nome, funcao, ant_real, ant_atr, ant_saldo, atu_real, atu_atr, atu_saldo, positivas, negativas, hash, carga_id)
  select $3::date, chapa, nome, funcao, ar, aa, "as", tr, ta, ts, pos, neg, hash, $2::bigint from novos
  on conflict (referencia, chapa) do update set nome = excluded.nome, funcao = excluded.funcao, ant_real = excluded.ant_real, ant_atr = excluded.ant_atr,
    ant_saldo = excluded.ant_saldo, atu_real = excluded.atu_real, atu_atr = excluded.atu_atr, atu_saldo = excluded.atu_saldo, positivas = excluded.positivas,
    negativas = excluded.negativas, hash = excluded.hash, carga_id = excluded.carga_id, atualizado_em = now()
  where he_banco_din.hash <> excluded.hash
  returning (xmax = 0) as inserido
)
select count(*) filter (where inserido)::int as novas, count(*) filter (where not inserido)::int as alteradas from up"""

SINCRONIZAR_FORCADO = r"""
  insert into he_cadastro (chapa, grupo, base, setor, coord, sup, eq, teq, tf)
  select b.chapa, case b.grupo when 'Sem vínculo' then 'Só no cadastro geral' else b.grupo end,
         coalesce(nullif(b.base, ''), '—'), coalesce(nullif(b.setor, ''), '—'),
         case when b.grupo = 'Indireto' then '—' else coalesce(nullif(b.coordenador, ''), '—') end,
         case when b.grupo = 'Indireto' then coalesce(nullif(b.responsavel, ''), '—') else coalesce(nullif(b.supervisor, ''), '—') end,
         coalesce(nullif(b.equipe, ''), '—'), coalesce(nullif(b.tipo_equipe, ''), '—'), coalesce(nullif(b.tipo_funcao, ''), '—')
    from he_base b where b.chapa = any($1::text[])
  on conflict (chapa) do update set grupo = excluded.grupo, base = excluded.base, setor = excluded.setor, coord = excluded.coord,
    sup = excluded.sup, eq = excluded.eq, teq = excluded.teq, tf = excluded.tf, manual = false, atualizado_em = now()
  """

GUARDAR_SAIDAS = r"""insert into jornada_docs (col, id, data, atualizado_por)
      select 'tp', 'sai', jsonb_build_object('t', jsonb_object_agg(b.chapa, jsonb_build_object(
        'chapa', b.chapa, 'nome', b.nome, 'funcao', b.funcao, 'base', b.base, 'grupo', b.grupo, 'setor', b.setor,
        'equipe', b.equipe, 'tipo_equipe', b.tipo_equipe, 'supervisor', b.supervisor, 'coordenador', b.coordenador, 'responsavel', b.responsavel,
        'saida', to_char(coalesce(
          case when b.desligamento ~ '^\d{2}/\d{2}/\d{4}$' then to_date(b.desligamento, 'DD/MM/YYYY')
               when b.desligamento ~ '^\d{4}-\d{2}-\d{2}' then to_date(left(b.desligamento, 10), 'YYYY-MM-DD') end,
          (now() at time zone 'America/Sao_Paulo')::date - 1), 'YYYY-MM-DD')))), $2
      from he_base b where b.chapa = any($1::text[]) and b.grupo in ('Alocado', 'Indireto')
      having count(*) > 0
      on conflict (col, id) do update set data = jornada_merge(jornada_docs.data, excluded.data), atualizado_por = excluded.atualizado_por, atualizado_em = now()"""
