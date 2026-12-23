import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createRequire } from 'node:module'
import { montarCad } from '../src/utils/he/analise.js'
import { diasEntre, lotesDeChapas, montarBase, montarPlanilha } from '../src/utils/he/exportar.js'

const X = createRequire(import.meta.url)('xlsx')
const cad = montarCad([{ chapa: '01', grupo: 'Alocado', base: 'BCB', setor: 'OP', ger: 'G', coord: 'C', sup: 'JOSE DOS SANTOS LIMA', eq: 'E1', teq: 'T', tf: 'DIRETO' }])
const colabs = [['01', 'BIA', 'ELETRICISTA'], ['02', 'ANA', 'AJUDANTE']]
const dia = o => ({ chapa: '01', data: '2026-12-01', p: [], s: [0, 0, 0, 0], ht: 0, hb: 0, ader: false, fora: false, sem_j: false, parc: null, ent: 0, alm: 0, sai: 0, fal: 0, tot: 0, desc_: 0, neg: 0, origem: 'tratado', ...o })

test('a planilha sai com valores do Excel: data, hora e horas decimais', () => {
  const base = montarBase(
    [
      dia({ data: '2026-12-02', s: [480, 720, 810, 1080], hb: 510, fal: -510, tot: -510, neg: 510 }),
      dia({ p: [0, 720, 810, 1090, 1100], s: [480, 720, 0, 0], ht: 520, hb: 240, fora: true }),
      dia({ chapa: '02', p: [480, 720], origem: 'bruto' }),
    ],
    colabs,
    cad,
  )
  const wb = X.read(X.write(montarPlanilha(X, base), { type: 'buffer', bookType: 'xlsx' }))
  const ws = wb.Sheets.Batidas
  const l = X.utils.sheet_to_json(ws, { raw: true })
  assert.deepEqual(l.map(x => x.Nome), ['ANA', 'BIA', 'BIA']) // por nome e data
  assert.equal(l[0]['Origem da batida'], 'Relógio (provisório)')
  assert.equal(l[0]['Responsável'], '(sem cadastro)')
  assert.equal(l[1].Chapa, '01')
  assert.equal(l[1]['Responsável'], 'JOSE DOS SANTOS LIMA')
  assert.equal(l[1].Base, 'BACABAL')
  assert.equal(l[1]['Batida 1'], 0) // meia-noite não é célula vazia
  assert.ok('Batida 5' in l[1])
  assert.equal(l[1]['Prevista: volta almoço'], undefined)
  assert.equal(l[2]['HE líquida (h)'], -8.5)
  assert.match(l[2]['Situação'], /^falta/)
  const t = X.utils.sheet_to_json(ws, { raw: false })
  assert.equal(t[2]['Prevista: entrada'], '08:00')
  assert.equal(t[2]['Horas previstas'], '08:30')
  assert.equal(t[2]['Dia da semana'], 'Quarta')
  assert.equal(l[2].Data, 46358) // 02/12/2026 no Excel
})

test('os pedidos são divididos sem perder ninguém', () => {
  assert.equal(diasEntre('2026-11-16', '2026-12-15'), 30)
  const chapas = Array.from({ length: 1000 }, (_, i) => String(i))
  const lotes = lotesDeChapas(chapas, 30)
  assert.equal(lotes.length, 3)
  assert.deepEqual(lotes.flat(), chapas)
  assert.equal(lotesDeChapas(['1', '2'], 99999).length, 2)
})
