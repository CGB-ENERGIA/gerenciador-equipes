import test from 'node:test'
import assert from 'node:assert/strict'
import { abrir, abrirDia, filtrar, FILTROS_VAZIOS, linhasDaPlanilha, mesSugerido, mudancas, opcoes, totais } from '../src/utils/jornada/mudancas.js'

// textos: 0 trabalho 8-18, 1 folga, 2 desligado, 3 em branco, 4 trabalho 7-17
const TEXTOS = ['T||480,720,840,1080', 'F', 'DES', 'BR', 'T||420,660,780,1020']
const pessoa = (chapa, previsto, atual = {}, historico = [], mais = {}) =>
  ({ chapa, nome: 'JOSÉ ' + chapa, base: 'Bacabal', grupo: 'Bacabal · E1', tipo: 'LM', funcao: 'ELETRICISTA', previsto, atual, historico, agora: '', entrou: '', ...mais })
const h = (dia, de, para, mais = {}) => ({ dia, de, para, em: '2026-12-29T10:30', por: 'ANA', onde: 'Escala (grade)', auto: false, motivo: '', motivo_por: '', ...mais })
const dados = (pessoas, mais = {}) => ({
  de: '2027-01-08', ate: '2027-01-10', textos: TEXTOS, pessoas, feriados: [],
  meses: [{ mes: '2027-01', versao: 1, versoes: [{ id: 1 }] }], ...mais
})

test('abre o texto do dia', () => {
  assert.deepEqual({ ...abrirDia('T|A|420,0,0,1500') }, { texto: 'T|A|420,0,0,1500', cod: 'T', turno: 'A', entrada: '07:00', saida: '01:00', horario: '07:00 às 01:00' })
  assert.equal(abrirDia(TEXTOS[0]).horario, '08:00 às 18:00 (intervalo 12:00 às 14:00)')
  assert.equal(abrirDia('F').horario, '')
  assert.equal(abrirDia('').cod, '')
})

test('dia mudado, sem motivo, que voltou e desligado', () => {
  const { dias, pessoas: [p, q] } = abrir(dados([
    pessoa('1', [0, 0, 1], { 0: 1 }, [h('2027-01-08', 0, 1), h('2027-01-09', 0, 1), h('2027-01-09', 1, 0)]),
    pessoa('2', [0, 0, 1], { 0: 4, 1: 2, 2: 2 }, [h('2027-01-08', 0, 4, { motivo: 'curso' })])
  ]))
  assert.deepEqual(dias.map(d => [d.rotulo, d.sem, d.classe]), [['8/01', 'Sex', ''], ['9/01', 'Sáb', 'sab'], ['10/01', 'Dom', 'dom']])
  assert.deepEqual(p.celulas.map(c => [c.mudou, c.pendente, c.voltou]), [[true, true, false], [false, false, true], [false, false, false]])
  // mudar só o horário conta; os dias depois da saída não
  assert.deepEqual([q.mudados, q.semMotivo], [1, 0])
  assert.deepEqual(totais([p, q]), { pessoas: 2, dias: 6, mudados: 2, semMotivo: 1, comMudanca: 2, pct: 66.6 })
})

test('a base e a equipe saem escritas como na Escala', () => {
  const { pessoas: [p] } = abrir(dados([pessoa('1', [0, 0, 1], {}, [], { base: 'BACABAL', grupo: 'BACABAL · E1', agora: 'PEDREIRAS · E2 · X' })]), b => b[0] + b.slice(1).toLowerCase())
  assert.deepEqual([p.base, p.grupo, p.agora], ['Bacabal', 'Bacabal · E1', 'Pedreiras · E2 · X'])
})

test('dia de mês não congelado não tem previsto nem entra na conta', () => {
  const { pessoas } = abrir(dados([pessoa('1', [0, null, null])]))
  assert.equal(pessoas[0].celulas[1], null)
  assert.equal(totais(pessoas).dias, 1)
  assert.equal(totais([]).pct, null)
})

test('cem por cento só sem nenhum dia mudado', () => {
  const L = Array.from({ length: 1000 }, (_, i) => pessoa(String(i), [0, 0, 0]))
  L[0].atual = { 0: 1 }
  assert.equal(totais(abrir(dados(L)).pessoas).pct, 99.9)
})

test('filtros: situação, busca sem acento e opções que respeitam os outros filtros', () => {
  const { pessoas } = abrir(dados([
    pessoa('1', [0, 0, 1], { 0: 1 }, [h('2027-01-08', 0, 1)]),
    pessoa('2', [0, 0, 1], { 0: 1 }, [h('2027-01-08', 0, 1, { motivo: 'x' })]),
    pessoa('3', [0, 0, 1], {}, [], { base: 'Pedreiras', grupo: 'Pedreiras · E2' })
  ]))
  const ids = f => filtrar(pessoas, { ...FILTROS_VAZIOS(), ...f }).map(p => p.chapa).join()
  assert.equal(ids({}), '1,2,3')
  assert.equal(ids({ sit: 'mudou' }), '1,2')
  assert.equal(ids({ sit: 'motivo' }), '1')
  assert.equal(ids({ busca: 'jose 3' }), '3')
  assert.equal(ids({ base: ['Pedreiras'] }), '3')
  assert.deepEqual(opcoes(pessoas, { ...FILTROS_VAZIOS(), base: ['Pedreiras'] }, 'eq').map(o => o.v), ['', 'Pedreiras · E2'])
  assert.equal(opcoes(pessoas, { ...FILTROS_VAZIOS(), base: ['Pedreiras'] }, 'base').length, 3)
})

test('congelar sugere o mês seguinte, ou o próximo em aberto', () => {
  const meses = ['2026-12', '2027-01', '2027-02', '2027-03']
  assert.equal(mesSugerido('2026-12-25', meses, {}), '2027-01')
  assert.equal(mesSugerido('2026-12-29', meses, { '2027-01': 'x' }), '2027-02')
  assert.equal(mesSugerido('2027-01-25', meses, { '2026-12': 'x' }), '2027-02')
  assert.equal(mesSugerido('2027-03-25', meses, {}), '2027-03')
})

test('lista e planilha: uma linha por dia mudado, com o motivo da última mudança', () => {
  const { dias, pessoas } = abrir(dados([
    pessoa('1', [3, 0, 1], { 0: 1, 1: 1 }, [h('2027-01-08', 3, 1, { motivo: 'a' }), h('2027-01-09', 0, 1, { auto: true, motivo: 'cadastro' })])
  ]))
  const L = mudancas(pessoas, dias)
  assert.deepEqual(L.map(x => x.dia), ['2027-01-08', '2027-01-09'])
  const [a, b] = linhasDaPlanilha(L)
  assert.deepEqual(a.slice(8, 16), ['08/01/2027', 'BR', 'F', 'ANA', '29/12/2026 às 10:30', 'Escala (grade)', 'a', ''])
  assert.deepEqual(b.slice(9, 12), ['T 08:00–18:00', 'F', 'Automático'])
})
