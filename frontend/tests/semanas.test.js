import assert from 'node:assert/strict'
import test from 'node:test'
import { criarMotor } from '../src/utils/jornada/motor.js'
import { perguntaDoAjuste, semanasDe, trecho, valoresDoAjuste } from '../src/utils/jornada/semanas.js'

const dia = s => ({ s })
const mes = Array.from({ length: 31 }, (_, i) => dia('2027-01-' + String(i + 1).padStart(2, '0')))

test('semanas: vão de segunda a domingo e completam as pontas', () => {
  const S = semanasDe(mes) // 01/01/2027 é sexta
  assert.equal(S.length, 5)
  assert.ok(S.every(w => w.length === 7))
  assert.deepEqual(S[0].map(d => d && d.s.slice(8)), [null, null, null, null, '01', '02', '03'])
  assert.equal(S[4][6].s, '2027-01-31')
  assert.deepEqual(semanasDe([]), [])
})

test('trecho: do dia a ao dia b em qualquer ordem, sem os dias de outro mês', () => {
  const L = [{ s: '2026-12-31', fora: true }, ...mes]
  assert.deepEqual(trecho(L, '2027-01-02', '2026-12-31'), ['2027-01-01', '2027-01-02'])
  assert.deepEqual(trecho(L, '2027-01-30', '2027-01-31'), ['2027-01-30', '2027-01-31'])
})

function motor() {
  const X = { S: { emps: [], cic: [], fer: [], aus: {}, aj: {}, pt: {}, bh: {}, tp: {} }, mes: '2027-01', f: {} }
  const M = criarMotor(X)
  X.S.cic = M.DEFC.map(c => ({ ...c }))
  return { X, M }
}
const pessoa = o => ({ mat: '1', nome: 'Teste', base: 'Bacabal', equipe: 'EQUIPE 1', ciclo: '5x2-SD', off: 0, h1: '08:00', h2: '12:00', h3: '14:00', h4: '18:00', ...o })

test('ajuste de vários dias: grava o que muda e volta à escala onde o código já é o do ciclo', () => {
  const { M } = motor()
  const e = pessoa()
  const dias = ['2027-01-08', '2027-01-09'] // sexta de trabalho e sábado de folga
  assert.equal(perguntaDoAjuste(M, e, dias, 'F'), '')
  const V = valoresDoAjuste(M, e, dias, 'F')
  assert.equal(V['2027-01-08'].c, 'F')
  assert.equal(V['2027-01-09'], null)
  assert.equal(valoresDoAjuste(M, e, dias, 'BR')['2027-01-09'].c, 'BR')
  assert.deepEqual(valoresDoAjuste(M, e, dias, '_ciclo', '', { '2027-01-08': { c: 'F', em: true }, '2027-01-09': { c: 'T' } }), { '2027-01-08': { em: true }, '2027-01-09': null })
})

test('ajuste: folguista escolhe o horário e o plantão escolhe o turno', () => {
  const { M } = motor()
  const f = pessoa({ equipe: 'FOLGUISTA' })
  assert.equal(perguntaDoAjuste(M, f, ['2027-01-08'], 'T'), 'horario')
  assert.equal(perguntaDoAjuste(M, f, ['2027-01-08'], 'F'), '')
  const v = valoresDoAjuste(M, f, ['2027-01-09'], 'T', 'gstc_16h@B')['2027-01-09']
  assert.equal(v.tu, 'B')
  assert.equal(v.h[0], '15:00')

  const p = pessoa({ ciclo: 'PL16-4x2', tA: ['07:00', '15:00'], tB: ['15:00', '23:00'] })
  assert.equal(perguntaDoAjuste(M, p, ['2027-01-08'], 'T'), 'turno')
  assert.equal(valoresDoAjuste(M, p, ['2027-01-08', '2027-01-09'], 'T', 'B')['2027-01-08']?.tu ?? 'B', 'B')
})
