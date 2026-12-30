import test from 'node:test'
import assert from 'node:assert/strict'
import { metaDoMes, partesPorChapa, resumoDaMeta, pessoasPorCoord, periodosDaMeta, metaDosPeriodos, metaPorGrupo, pctDaMeta, metaDaSemana, situacaoDaMeta, mesMais, faixaDoMes, periodoPadrao, subtotalDaMeta } from '../src/utils/he/metas.js'

const cad = new Map([
  ['1', { coord: 'ANA' }], ['2', { coord: 'ANA' }], ['3', { coord: 'ANA' }], ['4', { coord: 'ANA' }],
  ['5', { coord: 'JOSE' }], ['6', { coord: '—' }]
])
const colabs = ['1', '2', '3', '4', '5', '6'].map(c => [c, 'N' + c, 'F'])
const metas = [['2026-10', 'ANA', 80], ['2026-12', 'ANA', 120], ['2026-12', 'JOSE', 10]]

test('meta do mês ou a mais recente antes dele', () => {
  assert.deepEqual(metaDoMes(metas, '2026-12', 'ANA'), { horas: 120, de: '2026-12' })
  assert.deepEqual(metaDoMes(metas, '2026-11', 'ANA'), { horas: 80, de: '2026-10' })
  assert.equal(metaDoMes(metas, '2026-09', 'ANA'), null)
  assert.equal(metaDoMes(metas, '2026-12', 'MARIA'), null)
})

test('meta dividida igualmente entre as pessoas do coordenador', () => {
  assert.equal(pessoasPorCoord(colabs, cad).get('ANA'), 4)
  const p = partesPorChapa(colabs, cad, metas, '2026-12')
  assert.equal(p.get('1'), 1800) // 120 h × 60 ÷ 4
  assert.equal(p.get('5'), 600)
  assert.equal(p.has('6'), false) // sem coordenador
})

test('resumo soma só quem tem meta', () => {
  const p = partesPorChapa(colabs, cad, metas, '2026-12')
  const r = resumoDaMeta([{ chapa: '1', total: 7, saldo: 100 }, { chapa: '5', total: 7, saldo: 50 }, { chapa: '6', saldo: 999 }], p)
  assert.deepEqual(r, { meta: 2400, real: 150, pessoas: 2 })
})

test('a meta é proporcional aos dias analisados de cada período', () => {
  assert.deepEqual(periodosDaMeta('2026-11-16', '2026-12-15'), [{ mes: '2026-12', fracao: 1 }])
  const p = periodosDaMeta('2026-10-16', '2026-12-16')
  assert.deepEqual(p.map(x => x.mes), ['2026-11', '2026-12', '2027-01'])
  assert.equal(p[2].fracao, 1 / 31)
  assert.deepEqual(periodosDaMeta('2026-12-01', '2026-12-15'), [{ mes: '2026-12', fracao: 0.5 }])
  assert.deepEqual(periodosDaMeta('', ''), [])
})

test('período sem meta anterior usa a primeira cadastrada', () => {
  const p = [{ mes: '2026-09', fracao: 1 }, { mes: '2026-10', fracao: 0.5 }]
  assert.equal(metaDosPeriodos(metas, p, 'ANA'), 120) // 80 + 80 × 0,5
  assert.equal(metaDosPeriodos(metas, [p[0]], 'ANA'), null)
})

test('coordenadores ordenados pelo quanto usaram da meta', () => {
  const partes = partesPorChapa(colabs, cad, metas, '2026-12')
  const r = metaPorGrupo([{ chapa: '1', saldo: 900 }, { chapa: '5', saldo: 900 }], partes, ch => cad.get(ch).coord)
  assert.deepEqual(r.map(g => [g.nome, Math.round(g.pct)]), [['JOSE', 150], ['ANA', 50]])
  assert.equal(situacaoDaMeta(pctDaMeta(1, 0)), 'bad')
  assert.equal(situacaoDaMeta(85), 'alm')
})

test('a meta da semana segue os dias dela dentro do período', () => {
  assert.equal(metaDaSemana(300, '2026-11-16', '2026-12-15', '2026-11-16'), 70)
  assert.equal(metaDaSemana(300, '2026-11-16', '2026-12-15', '2026-12-14'), 20)
  assert.equal(metaDaSemana(300, '2026-11-16', '2026-12-15', '2026-12-21'), 0)
})

test('mês da meta: soma de meses e faixa de 16 a 15', () => {
  assert.equal(mesMais('2026-12', 1), '2027-01')
  assert.equal(mesMais('2026-01', -1), '2025-12')
  assert.deepEqual(faixaDoMes('2027-01'), ['2026-12-16', '2027-01-15'])
})

test('subtotal: meta inteira do coordenador e a parte das pessoas filtradas', () => {
  const s = subtotalDaMeta([
    { horas: '100', pessoas: 10, noFiltro: 4 },
    { horas: '20,5', pessoas: 2, noFiltro: 2 },
    { horas: '', pessoas: 5, noFiltro: 1 }
  ])
  assert.deepEqual(s, { pessoas: 7, meta: 7230, parte: 2400 + 1230, comMeta: 6, semMeta: 1 })
})

test('a análise abre do dia 16 do mês anterior até hoje', () => {
  const em = (a, m, d) => new Date(a, m - 1, d, 22, 30)
  assert.deepEqual(periodoPadrao('2026-12-22', em(2026, 12, 22)), ['2026-11-16', '2026-12-22'])
  assert.deepEqual(periodoPadrao('2026-12-04', em(2026, 12, 5)), ['2026-11-16', '2026-12-05'])
  assert.deepEqual(periodoPadrao('2027-01-01', em(2027, 1, 2)), ['2026-12-16', '2027-01-02'])
  assert.deepEqual(periodoPadrao(undefined, em(2026, 12, 22)), ['2026-11-16', '2026-12-22'])
})

test('base parada antes do período abre no último que ela tem', () => {
  assert.deepEqual(periodoPadrao('2026-09-20', new Date(2026, 11, 22)), ['2026-08-16', '2026-09-20'])
})
