import test from 'node:test'
import assert from 'node:assert/strict'
import { faixaDe, lerAFD } from '../src/utils/he/afd.js'

const q = t => t + ':00-0300'
const marc = (nsr, cpf, m, g = m) => String(nsr).padStart(9, '0') + '7' + q(g) + '0' + cpf + q(m) + '01' + '1' + 'a'.repeat(64)
const emp = (nsr, cpf, nome) => String(nsr).padStart(9, '0') + '5' + q('2026-01-01T08:00') + 'I' + '0' + cpf + nome.padEnd(52) + '0000' + 'b'.repeat(64)
const cab = '000000000' + '1' + ' '.repeat(240) + '2026-11-16' + '2026-12-15' + '2026-12-21T17:10:00-0300'

test('lê funcionários e marcações, tirando o zero do CPF', () => {
  const r = lerAFD([cab, emp(2, '11122233344', 'ANA SOUZA'), marc(3, '11122233344', '2026-12-14T07:00'), marc(4, '11122233344', '2026-12-14T17:00', '2026-12-14T17:01'), '999999999'].join('\r\n'))
  assert.deepEqual(r.periodo, ['2026-11-16', '2026-12-15'])
  assert.deepEqual(r.funcionarios, [{ cpf: '11122233344', nome: 'ANA SOUZA' }])
  assert.deepEqual(r.marcacoes.map(x => x.m), ['2026-12-14T07:00', '2026-12-14T17:00'])
  assert.equal(r.marcacoes[1].g, '2026-12-14T17:01')
  assert.equal(r.marcacoes[0].o, true)
  assert.deepEqual(faixaDe(r.marcacoes), ['2026-12-14', '2026-12-14'])
})

test('data impossível conta como inválida e não entra', () => {
  const r = lerAFD(marc(3, '11122233344', '2026-13-14T07:00'))
  assert.equal(r.marcacoes.length, 0)
  assert.equal(r.invalidas, 1)
})
