import test from 'node:test'
import assert from 'node:assert/strict'
import { abrirCalendario } from '../src/utils/ponto/calendario.js'

test('calendário enxuto volta ao formato da tela', () => {
  const enxuto = {
    planejados: [['T', 'M', [420, 720, 780, 1020], 480], ['', null, [0, 0, 0, 0], null]],
    alertas: [['sem_batida', 'atencao', 'Não bateu']],
    pessoas: [{ chapa: '1', nome: 'ANA', dias: [[0, [420, 1020], 540], [0, [], null, [0]], 1] }]
  }
  const [p] = abrirCalendario(enxuto, '2026-12-31', 3)
  assert.equal(p.nome, 'ANA')
  assert.deepEqual(p.dias, [
    { data: '2026-12-31', cod: 'T', turno: 'M', s: [420, 720, 780, 1020], hb: 480, batidas: [420, 1020], ht: 540, alertas: [] },
    { data: '2027-01-01', cod: 'T', turno: 'M', s: [420, 720, 780, 1020], hb: 480, batidas: [], ht: null, alertas: [{ codigo: 'sem_batida', nivel: 'atencao', detalhe: 'Não bateu' }] },
    { data: '2027-01-02', cod: '', turno: null, s: [0, 0, 0, 0], hb: null, batidas: [], ht: null, alertas: [] }
  ])
})
