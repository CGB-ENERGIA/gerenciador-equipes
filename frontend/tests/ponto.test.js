import test from 'node:test'
import assert from 'node:assert/strict'
import { abrirCalendario } from '../src/utils/ponto/calendario.js'
import { escalaRedonda, evolucaoDosAlertas, principaisOfensores, rankingDeAlertas } from '../src/utils/ponto/ranking.js'
import { contarPeriodo } from '../src/utils/ponto/folga.js'
import { htmlDasFolgas } from '../src/utils/ponto/relatorioFolgas.js'

test('relatório de folgas marcadas mostra o antes e o depois dos dois dias', () => {
  const m = { chapa: '1', nome: 'ANA <b>', funcao: 'ELETRICISTA', de: '2026-12-25', para: '2026-12-28', feriado: false, motivo: '' }
  const html = htmlDasFolgas({ mes: '2026-12', marcadas: [m, { ...m, de: '2026-12-20', feriado: true, motivo: 'mudou' }], filtros: 'Base: SLZ & BCB', gerado: '28/12/2026' })
  const texto = html.replace(/<style>.*<\/style>/s, '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ')
  assert.match(texto, /25\/12\/2026 sex Folga → Trabalho 28\/12\/2026 seg Trabalho → Folga/)
  assert.match(texto, /20\/12\/2026 dom Feriado → Trabalho/)
  assert.match(texto, /Base: SLZ &amp; BCB · 2 folga\(s\) de 1 colaborador\(es\)/)
  assert.match(html, /ANA &lt;b&gt;/)
  assert.equal(html.match(/alterado na Escala/g).length, 1)
})

test('calendário enxuto volta ao formato da tela', () => {
  const enxuto = {
    planejados: [['T', 'M', [420, 720, 780, 1020], 480, true], ['', null, [0, 0, 0, 0], null]],
    alertas: [['sem_batida', 'atencao', 'Não bateu']],
    pessoas: [{ chapa: '1', nome: 'ANA', dias: [[0, [420, 1020], 540], [0, [], null, [0]], 1] }]
  }
  const [p] = abrirCalendario(enxuto, '2026-12-31', 3)
  assert.equal(p.nome, 'ANA')
  assert.deepEqual(p.dias, [
    { data: '2026-12-31', cod: 'T', turno: 'M', s: [420, 720, 780, 1020], hb: 480, sobreaviso: true, batidas: [420, 1020], ht: 540, alertas: [] },
    { data: '2027-01-01', cod: 'T', turno: 'M', s: [420, 720, 780, 1020], hb: 480, sobreaviso: true, batidas: [], ht: null, alertas: [{ codigo: 'sem_batida', nivel: 'atencao', detalhe: 'Não bateu' }] },
    { data: '2027-01-02', cod: '', turno: null, s: [0, 0, 0, 0], hb: null, sobreaviso: false, batidas: [], ht: null, alertas: [] }
  ])
})

const COM_ALERTA = [
  { chapa: '1', nome: 'ANA', base: 'BACABAL', supervisor: 'RUI', alertas: { desvio: [0, 1, 2, 3], interjornada: [1] } },
  { chapa: '2', nome: 'BIA', base: 'PEDREIRAS', supervisor: '', alertas: { desvio: [0, 1, 2] } },
  { chapa: '3', nome: 'CAIO', base: 'PEDREIRAS', supervisor: 'RUI', alertas: { desvio: [1, 2, 3] } }
]

test('ranking dos motivos: soma as ocorrências do período', () => {
  assert.deepEqual(rankingDeAlertas(COM_ALERTA).map(m => [m.codigo, m.n, m.pessoas, m.parte, m.largura]), [['desvio', 10, 3, 91, 100], ['interjornada', 1, 1, 9, 10]])
  assert.deepEqual(rankingDeAlertas([]), [])
})

test('principais ofensores de um motivo, por grupo ou por pessoa', () => {
  const por = campo => principaisOfensores(COM_ALERTA, 'desvio', campo).map(o => [o.chave, o.nome, o.n, o.pessoas, o.parte])
  assert.deepEqual(por('base'), [['PEDREIRAS', 'PEDREIRAS', 6, 2, 60], ['BACABAL', 'BACABAL', 4, 1, 40]])
  assert.deepEqual(por('supervisor'), [['RUI', 'RUI', 7, 2, 70], ['', 'Sem informação', 3, 1, 30]])
  assert.deepEqual(por('chapa').map(x => x[1]), ['ANA', 'BIA', 'CAIO'])
  assert.deepEqual(principaisOfensores(COM_ALERTA, 'interjornada', 'base').map(o => o.nome), ['BACABAL'])
  assert.deepEqual(principaisOfensores(COM_ALERTA, '', 'base').map(o => [o.nome, o.n]), [['PEDREIRAS', 6], ['BACABAL', 5]])
})

test('evolução por dia separa as graves e segue o motivo escolhido', () => {
  const periodo = { dias: 4, graves: new Set(['interjornada']) }
  const e = evolucaoDosAlertas(COM_ALERTA, '', periodo)
  assert.deepEqual([e.n, e.graves, e.pessoas], [11, 1, 3])
  assert.deepEqual(e.dias.map(d => [d.graves, d.outros]), [[0, 2], [1, 3], [0, 3], [0, 2]])
  assert.deepEqual(evolucaoDosAlertas(COM_ALERTA, 'interjornada', periodo).dias.map(d => d.n), [0, 1, 0, 0])
  const [pedreiras, bacabal] = principaisOfensores(COM_ALERTA, '', 'base', periodo)
  assert.deepEqual([pedreiras.serie, pedreiras.graves], [[1, 2, 2, 1], 0])
  assert.deepEqual([bacabal.graves, bacabal.motivos], [1, { desvio: 4, interjornada: 1 }])
  assert.deepEqual(rankingDeAlertas(COM_ALERTA, periodo)[1].serie, [0, 1, 0, 0])
})

test('eixo da evolução em números redondos', () => {
  assert.deepEqual(escalaRedonda(1180), [500, 1000, 1500])
  assert.deepEqual(escalaRedonda(1), [1])
  for (const n of [2, 7, 24, 133, 999, 21341]) {
    const l = escalaRedonda(n)
    assert.ok(l.at(-1) >= n && l.length <= 4 && l.every(Number.isInteger), `${n}: ${l}`)
  }
})

test('calendário: dias trabalhados e folgas contam até a data escolhida', () => {
  const bateu = [1, 1, 0, 1, 0] // folgas previstas nos dias 16, 18 e 19; trabalhou na do dia 16 e na do dia 19
  const p = {
    dias: bateu.map((b, i) => ({ data: `2026-12-${16 + i}`, batidas: b ? [420, 960] : [] })),
    folgas_previstas: [0, 2, 3]
  }
  const tudo = contarPeriodo(p)
  assert.deepEqual([tudo.trabalhados, tudo.teve, tudo.previstas], [3, 1, 3])
  assert.equal(tudo.alertas[0].codigo, 'menos_folga')
  const ate18 = contarPeriodo(p, '2026-12-18')
  assert.deepEqual([ate18.trabalhados, ate18.teve, ate18.previstas], [2, 1, 2])
  assert.deepEqual(contarPeriodo({ ...p, folgas_previstas: [2] }).alertas, [])
})
