import test from 'node:test'
import assert from 'node:assert/strict'
import { abrirCalendario, emPartes, juntarPartes, quantosDias, somarDias } from '../src/utils/ponto/calendario.js'
import { escalaRedonda, evolucaoDosAlertas, principaisOfensores, rankingDeAlertas } from '../src/utils/ponto/ranking.js'
import { ehProblema, folgasTrabalhadas, gruposDeAlerta, NOMES_CURTOS, resumoDoMes } from '../src/utils/ponto/folga.js'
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

test('folgas trabalhadas da pessoa: folga ou feriado com batida, sem repetir as das contas do mês', () => {
  const dia = (data, cod, batidas = [420]) => ({ data, cod, batidas })
  const dias = [dia('2026-12-20', 'F'), dia('2026-12-21', 'T'), dia('2026-12-25', 'FE'), dia('2026-12-26', 'SA'), dia('2026-12-27', 'F', [])]
  assert.deepEqual(folgasTrabalhadas({ dias, folgas: [{ trabalhadas: ['2026-12-06', '2026-12-20'] }] }), ['2026-12-06', '2026-12-20', '2026-12-25', '2026-12-26'])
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

test('folgas do mês: abaixo, no mínimo, acima e folga trabalhada com ou sem reposição', () => {
  const conta = (programadas, minimo, trabalhadas = [], extra = {}) =>
    resumoDoMes({ mes: '2026-12', programadas, minimo, tiradas: 4 - trabalhadas.length, ate_a_data: 4, trabalhadas, deve: 0, repostas: 0, incompleta: false, ...extra })
  assert.deepEqual([conta(4, 5), conta(5, 5), conta(6, 5), conta(4, 5, [], { incompleta: true })].map(c => c.situacao), ['abaixo', 'ok', 'acima', 'incompleta'])
  const reposta = conta(6, 5, ['2026-12-25'])
  assert.equal(reposta.semReposicao, false)
  assert.match(reposta.titulo, /tirou 3 de 4\nTrabalhou na folga de 25\/12\nAs folgas programadas no mês cobrem o mínimo/)
  const deve = conta(5, 5, ['2026-12-25'], { deve: 1 })
  assert.equal(deve.semReposicao, true)
  assert.match(deve.titulo, /Falta programar a reposição de 1/)
  assert.match(conta(5, 5, ['2026-12-25'], { repostas: 1 }).titulo, /Reposição já programada no mês seguinte/)
  assert.deepEqual([conta(5, 5).mes, conta(5, 5).semReposicao], ['dez', false])
  assert.deepEqual(['grave', 'atencao', 'info'].map(nivel => ehProblema({ nivel })), [true, true, false])
})

test('calendário: qualquer intervalo de datas, em partes que o servidor aceita', () => {
  assert.equal(quantosDias('2026-12-20', '2027-01-06'), 18)
  assert.equal(somarDias('2026-12-20', 17), '2027-01-06')
  assert.deepEqual(emPartes('2026-12-20', 18), [{ inicio: '2026-12-20', horizonte: 18 }])
  assert.deepEqual(emPartes('2026-12-16', 92), [
    { inicio: '2026-12-16', horizonte: 45 }, { inicio: '2027-01-30', horizonte: 45 }, { inicio: '2027-03-16', horizonte: 2 }])
})

test('calendário em partes: junta os dias, fica com a conta mais nova do mês e preenche quem falta numa parte', () => {
  const pessoa = (chapa, nome, dias, mes, tiradas) => ({
    chapa, nome, base: 'B', equipe: 'E', dias: dias.map(data => ({ data })), folgas: [{ mes, tiradas }], alertas_folga: [{ mes, codigo: `t${tiradas}` }] })
  const juntos = juntarPartes([
    { inicio: '2027-01-30', horizonte: 2, calendario: [pessoa('2', 'BIA', ['2027-01-30', '2027-01-31'], '2027-01', 1)] },
    { inicio: '2027-02-01', horizonte: 1, calendario: [pessoa('2', 'BIA', ['2027-02-01'], '2027-01', 3), pessoa('1', 'ANA', ['2027-02-01'], '2027-02', 0)] }
  ])
  assert.deepEqual(juntos.map(p => p.nome), ['ANA', 'BIA'])
  for (const p of juntos) assert.deepEqual(p.dias.map(d => d.data), ['2027-01-30', '2027-01-31', '2027-02-01'])
  assert.deepEqual([juntos[1].folgas, juntos[1].alertas_folga.map(a => a.codigo)], [[{ mes: '2027-01', tiradas: 3 }], ['t3']])
  assert.deepEqual([juntos[0].dias[0].batidas, juntos[0].dias[0].cod], [[], ''])
})

test('fora do horário e folgas acima do mínimo só informam; o resto pede ação', () => {
  const pede = ['jornada_longa', 'sem_batida', 'folga_abaixo', 'menos_folga', 'almoco_curto']
  for (const codigo of pede) assert.equal(ehProblema({ codigo, nivel: 'atencao' }), true, codigo)
  assert.equal(ehProblema({ codigo: 'desvio', nivel: 'atencao' }), false)
  assert.equal(ehProblema({ codigo: 'folga_acima', nivel: 'info' }), false)
})

test('alertas na tela: todos têm lugar fixo, zerados ou não, e um código novo não some', () => {
  const vazios = gruposDeAlerta([])
  assert.deepEqual(vazios.flatMap(g => g.itens.map(c => c.codigo)).sort(), Object.keys(NOMES_CURTOS).sort())
  const grupos = gruposDeAlerta([{ codigo: 'sem_batida', n: 4 }, { codigo: 'novidade', n: 2 }])
  assert.deepEqual(grupos.map(g => g.titulo), vazios.map(g => g.titulo))
  assert.deepEqual(grupos[1].itens.filter(c => c.n), [{ codigo: 'sem_batida', n: 4 }, { codigo: 'novidade', n: 2 }])
  // o grupo informativo é o mesmo que a conta de "precisa de ação" deixa de fora
  for (const g of grupos) for (const c of g.itens) assert.equal(ehProblema({ codigo: c.codigo }), g.tom !== 'info', c.codigo)
})
