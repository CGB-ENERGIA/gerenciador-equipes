import test from 'node:test'
import assert from 'node:assert/strict'
import { deflateRawSync } from 'node:zlib'
import { faixaDe, lerAFD, textoAFD } from '../src/utils/he/afd.js'

const q = t => t + ':00-0300'
const marc = (nsr, cpf, m, g = m) => String(nsr).padStart(9, '0') + '7' + q(m) + '0' + cpf + q(g) + '01' + '1' + 'a'.repeat(64)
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

test('batida registrada dias depois vale na hora da batida, não na do registro', () => {
  const r = lerAFD(marc(3, '11122233344', '2026-12-15T07:00', '2026-12-17T09:30'))
  assert.equal(r.marcacoes[0].m, '2026-12-15T07:00')
  assert.equal(r.marcacoes[0].g, '2026-12-17T09:30')
})

test('data impossível conta como inválida e não entra', () => {
  const r = lerAFD(marc(3, '11122233344', '2026-13-14T07:00'))
  assert.equal(r.marcacoes.length, 0)
  assert.equal(r.invalidas, 1)
})

// zip mínimo: cabeçalho local + dados de cada arquivo, diretório central e o fim
function zip(arquivos, metodo = 8) {
  const partes = []
  const central = []
  let pos = 0
  for (const [nome, conteudo] of arquivos) {
    const n = Buffer.from(nome)
    const d = metodo ? deflateRawSync(Buffer.from(conteudo)) : Buffer.from(conteudo)
    const l = Buffer.alloc(30)
    l.writeUInt32LE(0x04034b50, 0)
    l.writeUInt16LE(metodo, 8)
    l.writeUInt16LE(n.length, 26)
    const c = Buffer.alloc(46)
    c.writeUInt32LE(0x02014b50, 0)
    c.writeUInt16LE(metodo, 10)
    c.writeUInt32LE(d.length, 20)
    c.writeUInt16LE(n.length, 28)
    c.writeUInt32LE(pos, 42)
    partes.push(l, n, d)
    central.push(c, n)
    pos += 30 + n.length + d.length
  }
  const fim = Buffer.alloc(22)
  fim.writeUInt32LE(0x06054b50, 0)
  fim.writeUInt16LE(arquivos.length, 10)
  fim.writeUInt32LE(pos, 16)
  return new Uint8Array(Buffer.concat([...partes, ...central, fim]))
}
const AFD = [cab, emp(2, '11122233344', 'JOSÉ'), marc(3, '11122233344', '2026-12-14T07:00')].join('\r\n')

test('reconhece o AFD extraído e dentro do zip, com a assinatura junto', async () => {
  assert.equal(await textoAFD(new Uint8Array(Buffer.from(AFD)), 'AFD.txt'), AFD)
  for (const metodo of [8, 0]) {
    assert.equal(await textoAFD(zip([['AFD.txt.p7s', 'assinatura'], ['AFD.txt', AFD]], metodo), 'AFD.zip'), AFD)
  }
})

test('arquivo que não é do relógio: planilha segue o caminho dela, o resto explica o motivo', async () => {
  assert.equal(await textoAFD(zip([['[Content_Types].xml', '<x/>']]), 'a.xlsx'), null)
  assert.equal(await textoAFD(new Uint8Array(Buffer.from('qualquer texto')), 'a.txt'), null)
  await assert.rejects(textoAFD(zip([['foto.txt', 'oi']]), 'a.zip'), /não há arquivo AFD/)
  await assert.rejects(textoAFD(new Uint8Array([0x30, 0x82]), 'AFD.txt.p7s'), /assinatura/)
  await assert.rejects(textoAFD(new Uint8Array([0x50, 0x4b, 3, 4]), 'a.zip'), /incompleto/)
})
