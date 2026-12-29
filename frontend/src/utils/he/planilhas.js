// Leitura das planilhas da Carga da base e planilhas modelo. A biblioteca (SheetJS) vem de fora (X) para poder testar.
import { hmP, hmS, norm, parseData, toMin } from './formato.js'

export async function carregarXLSX() {
  return import('xlsx') // só baixa quando alguém abre uma planilha
}

const linhasDe = (X, ws, blank = true) => X.utils.sheet_to_json(ws, { header: 1, raw: true, defval: null, blankrows: blank })
const inicioDe = (X, ws) => X.utils.decode_range(ws['!ref'] || 'A1').s.r

/* ---------- batidas ---------- */
export function lerBatidas(X, wb) {
  const nome = wb.SheetNames.find(n => norm(n) === 'BATIDAS') || wb.SheetNames[0]
  const ws = wb.Sheets[nome]
  const rows = linhasDe(X, ws)
  const off = inicioDe(X, ws)
  const h = rows.findIndex(r => r.some(c => norm(c) === 'CHAPA'))
  if (h < 0) throw new Error('coluna CHAPA não encontrada na aba ' + nome)
  const hdr = rows[h].map(norm)
  const ix = k => hdr.indexOf(k)
  const punch = []
  hdr.forEach((c, i) => {
    const m = /^(\d+)[A-Z]?_BATIDA$/.exec(c)
    if (m) punch.push([+m[1], i])
  })
  punch.sort((a, b) => a[0] - b[0])
  const C = {
    chapa: ix('CHAPA'), nome: ix('NOME'), funcao: ix('FUNCAO'), data: ix('DATABATIDA'), htrab: ix('HTRAB'), hbase: ix('HBASE'),
    ent1: ix('ENT1'), sai1: ix('SAI1'), ent2: ix('ENT2'), sai2: ix('SAI2'),
    xent: ix('EXTRA ENTRADA'), xalm: ix('EXTRA ALMOCO'), xsai: ix('EXTRA SAIDA'), xent2: ix('EXTRA ENTRADA2'), xsai2: ix('EXTRA SAIDA2'),
    abono1: ix('HABONO1'), abono2: ix('HABONO2')
  }
  for (const k of ['chapa', 'nome', 'data', 'htrab', 'hbase', 'xent', 'xalm', 'xsai', 'xent2', 'xsai2']) {
    if (C[k] < 0) throw new Error('coluna não encontrada na aba ' + nome + ': ' + k.toUpperCase())
  }
  // abono (atestado, gestor, meta cumprida...): vem em até duas colunas e não entra no HTRAB
  const abono = r => [C.abono1, C.abono2].reduce((t, c) => t + (c >= 0 ? toMin(r[c]) || 0 : 0), 0)
  const out = []
  let ignoradas = 0
  for (let i = h + 1; i < rows.length; i++) {
    const r = rows[i]
    if (r[C.chapa] == null || r[C.chapa] === '') continue
    const d = parseData(r[C.data]) // data inválida vai para a prévia como erro da linha
    out.push({
      n: off + i + 1,
      chapa: String(r[C.chapa]).trim(),
      nome: r[C.nome],
      funcao: String(r[C.funcao] ?? '').trim(),
      data: d,
      p: punch.map(([, c]) => toMin(r[c])).filter(x => x != null),
      s: [C.ent1, C.sai1, C.ent2, C.sai2].map(c => (c >= 0 ? toMin(r[c]) || 0 : 0)),
      ht: toMin(r[C.htrab]),
      hb: toMin(r[C.hbase]),
      ab: abono(r),
      x: { ent: toMin(r[C.xent]) || 0, alm: toMin(r[C.xalm]) || 0, sai: toMin(r[C.xsai]) || 0, ent2: toMin(r[C.xent2]) || 0, sai2: toMin(r[C.xsai2]) || 0 }
    })
  }
  return { linhas: out, ignoradas, semAbono: C.abono1 < 0 }
}

/* ---------- banco de horas (exportação do RM) ---------- */
export function lerBancoAba(X, ws) {
  const rows = linhasDe(X, ws)
  const off = inicioDe(X, ws)
  const h = rows.findIndex(r => r.some(c => norm(c) === 'CHAPA') && r.some(c => norm(c) === 'SALDO') && r.some(c => norm(c) === 'PERC_RAT'))
  if (h < 0) return null
  const hd = rows[h].map(norm)
  const ix = k => hd.indexOf(k)
  const C = { chapa: ix('CHAPA'), cod: ix('CODCCUSTO'), cc: ix('CCUSTO'), nome: ix('NOME'), sec: ix('SECAO'), fun: ix('FUNCAO'), perc: ix('PERC_RAT'), ea: ix('EXTRA_ANT'), fa: ix('FALTA_ANT'), aa: ix('ATRASO_ANT'), sa: ix('SALDOANT'), ee: ix('EXTRA_ATU'), fe: ix('FALTA_ATU'), ae: ix('ATRASO_ATU'), s: ix('SALDO') }
  const g = (r, k) => (C[k] >= 0 ? r[C[k]] : null)
  const out = []
  for (let i = h + 1; i < rows.length; i++) {
    const r = rows[i]
    const ch = g(r, 'chapa')
    if (ch == null || ch === '') continue
    out.push({
      n: off + i + 1, chapa: String(ch).trim(), codccusto: String(g(r, 'cod') ?? '').trim(), ccusto: String(g(r, 'cc') ?? '').trim(), nome: String(g(r, 'nome') ?? '').trim(),
      secao: String(g(r, 'sec') ?? '').trim(), funcao: String(g(r, 'fun') ?? '').trim(), perc: Number(g(r, 'perc')),
      ea: hmS(g(r, 'ea')), fa: hmS(g(r, 'fa')), aa: hmS(g(r, 'aa')), sa: hmS(g(r, 'sa')), ee: hmS(g(r, 'ee')), fe: hmS(g(r, 'fe')), ae: hmS(g(r, 'ae')), s: hmS(g(r, 's'))
    })
  }
  return out
}

/* ---------- aba "Banco Dinâmica" ---------- */
export function lerDinAba(X, ws) {
  const rows = linhasDe(X, ws)
  const off = inicioDe(X, ws)
  const h = rows.findIndex(r => r.some(c => norm(c) === 'CHAPA') && r.some(c => norm(c) === 'NOME'))
  if (h < 0) return null
  const ic = rows[h].findIndex(c => norm(c) === 'CHAPA')
  const out = []
  for (let i = h + 1; i < rows.length; i++) {
    const r = rows[i]
    const ch = r[ic]
    if (ch == null || ch === '') continue
    out.push({
      n: off + i + 1, chapa: String(ch).trim(), nome: String(r[ic + 1] ?? '').trim(), funcao: String(r[ic + 2] ?? '').trim(),
      ar: hmP(r[ic + 3]), aa: hmP(r[ic + 4]), as: hmP(r[ic + 5]), tr: hmP(r[ic + 6]), ta: hmP(r[ic + 7]), ts: hmP(r[ic + 8]), pos: hmP(r[ic + 9]), neg: hmP(r[ic + 10])
    })
  }
  return out
}

export function lerPremissas(X, wb) {
  const n = wb.SheetNames.find(x => norm(x) === 'PREMISSAS')
  if (!n) return null
  const rows = linhasDe(X, wb.Sheets[n], false)
  const h = rows.findIndex(r => r.some(c => norm(c) === 'CCUSTO'))
  if (h < 0) return null
  const ic = rows[h].findIndex(c => norm(c) === 'CCUSTO')
  const is = rows[h].findIndex(c => norm(c) === 'SECAO')
  const out = []
  for (const r of rows.slice(h + 1)) {
    if (r[ic] && r[ic + 1]) out.push({ tipo: 'processo', chave: String(r[ic]), valor: String(r[ic + 1]) })
    if (is >= 0 && r[is] && r[is + 1]) out.push({ tipo: 'base', chave: String(r[is]), valor: String(r[is + 1]) })
  }
  return out
}

// o base-resumo (cadastro) não é mais importado: o vínculo vem do Gerenciador de Equipes
export const ehCadastro = wb => wb.SheetNames.some(n => ['PESSOAS ALOCADAS', 'COLABORADORES', 'INDIRETOS'].includes(norm(n)))
// planilha de banco de horas / premissas (e não de batidas)
export const ehBanco = wb => wb.SheetNames.some(n => /BANCO|PREMISSAS/.test(norm(n))) && !wb.SheetNames.every(n => norm(n) === 'BATIDAS')

/**
 * Lê um arquivo já aberto (workbook) e devolve o que ele traz:
 * { tipo: 'cadastro' } | { tipo: 'banco', abas, premissas } | { tipo: 'batidas', linhas, ignoradas, semAbono }
 */
export function lerWorkbook(X, wb) {
  if (ehCadastro(wb)) return { tipo: 'cadastro' }
  if (ehBanco(wb)) {
    const abas = []
    for (const sn of wb.SheetNames) {
      if (norm(sn) === 'PREMISSAS') continue
      const din = /DINAMICA/.test(norm(sn))
      const l = din ? lerDinAba(X, wb.Sheets[sn]) : lerBancoAba(X, wb.Sheets[sn])
      if (l && l.length) abas.push({ aba: sn.trim(), linhas: l, tipo: din ? 'bancodin' : 'banco' })
    }
    const pr = lerPremissas(X, wb)
    return { tipo: 'banco', abas, premissas: pr && pr.length ? pr : null }
  }
  return { tipo: 'batidas', ...lerBatidas(X, wb) }
}

/* ---------- planilhas modelo ---------- */
const CAB_BAT = 'CODCOLIGADA|CODFILIAL|CHAPA|NOME|CODSECAO|FUNCAO|DATABATIDA|EQUIPE|1º_BATIDA|2º_BATIDA|3º_BATIDA|4º_BATIDA|5º_BATIDA|6º_BATIDA|7º_BATIDA|8º_BATIDA|9º_BATIDA|10º_BATIDA|TIPO OCORRÊNCIA|NUMERO DE HORAS|ATITUDE|HTRAB|HBASE|TIPO ABONO1|HABONO1|TIPO ABONO2|HABONO2|CODHORARIO|JORNADA|EXTRA ENTRADA|EXTRA ALMOÇO|EXTRA SAIDA|SIT 2ª BATIDA x SAI1|DIF 2ª BATIDA x SAI1|DIA_JORNADA_BUSCADA|DIA_REAL_DA_BATIDA|DIVERGE_DIA|ENT1|SAI1|ENT2|SAI2|SIT 1ª BATIDA x ENT1|DIF 1ª BATIDA x ENT1|SIT 3ª BATIDA x ENT2|DIF 3ª BATIDA x ENT2|SIT 4ª BATIDA x SAI2|DIF 4ª BATIDA x SAI2|EXTRA ENTRADA2|EXTRA SAIDA2'.split('|')
const EXB = { CODCOLIGADA: '1', CODFILIAL: '1', CHAPA: '12345', NOME: 'FULANO DE TAL', CODSECAO: '01.01', FUNCAO: 'ELETRICISTA', DATABATIDA: '01/09/2026', EQUIPE: 'EQUIPE 01', '1º_BATIDA': '07:55', '2º_BATIDA': '12:00', '3º_BATIDA': '13:30', '4º_BATIDA': '18:05', HTRAB: '08:40', HBASE: '08:30', CODHORARIO: '001', ENT1: '08:00', SAI1: '12:00', ENT2: '13:30', SAI2: '18:00', 'EXTRA ENTRADA': '00:05', 'EXTRA ALMOÇO': '00:00', 'EXTRA SAIDA': '00:05', 'EXTRA ENTRADA2': '00:00', 'EXTRA SAIDA2': '00:00' }
const CAB_DIN = ['CHAPA', 'NOME', 'FUNCAO', 'ANT_REALIZADAS', 'ANT_ATRASOS', 'ANT_SALDO', 'ATUAL_REALIZADAS', 'ATUAL_ATRASOS', 'ATUAL_SALDO', 'POSITIVAS', 'NEGATIVAS']
const EX_DIN = ['12345', 'FULANO DE TAL', 'ELETRICISTA', '00:00', '00:00', '00:00', '24:49', '01:04', '23:45', '23:45', '00:00']
const INS_BAT = [
  ['Para que serve', 'Enviar as batidas de ponto para o banco de Horas Extras. Uma linha por colaborador (CHAPA) e dia (DATABATIDA).'],
  ['Linha de exemplo', 'A linha 2 é só um exemplo do formato: APAGUE antes de enviar, ou o FULANO DE TAL será cadastrado.'],
  ['Colunas', 'A planilha segue a ordem das colunas do banco (as mesmas da exportação do ponto). Só são lidas: CHAPA, NOME, FUNCAO, DATABATIDA, 1º a 10º_BATIDA, HTRAB, HBASE, HABONO1, HABONO2, ENT1, SAI1, ENT2, SAI2 e as colunas EXTRA. As demais podem ficar em branco.'],
  ['Obrigatórias', 'CHAPA, NOME, DATABATIDA, HTRAB, HBASE, EXTRA ENTRADA, EXTRA ALMOÇO, EXTRA SAIDA, EXTRA ENTRADA2 e EXTRA SAIDA2.'],
  ['Abonos', 'HABONO1 e HABONO2 são as horas abonadas do dia. Elas cobrem a falta ou o atraso e não viram hora extra. Sem essas colunas, o dia abonado aparece como falta.'],
  ['Datas e horários', 'DATABATIDA no formato dia/mês/ano (01/09/2026). Batidas e demais horários em hh:mm (07:55), entre 00:00 e 23:59, até 10 batidas por dia.'],
  ['Dia que já existe', 'Se a chapa e a data já estão no banco, o sistema compara: o que mudou é substituído (o antes e o depois ficam registrados) e o que não mudou fica como está.'],
  ['Linha que não vem', 'O que não vier no arquivo é mantido no banco.'],
  ['Antes de aplicar', 'Envie o arquivo na aba Carga da base: o sistema mostra uma prévia (novos, atualizados de → para e linhas com erro) e só grava quando você confirmar.']
]
const INS_DIN = [
  ['Para que serve', 'Enviar a posição do banco de horas por colaborador (estrutura da aba Banco Dinâmica da planilha de controle). Uma linha por CHAPA.'],
  ['Linha de exemplo', 'A linha 2 é só um exemplo do formato: APAGUE antes de enviar.'],
  ['Colunas', 'Realizadas, atrasos e saldo do período anterior e do atual, mais horas positivas e negativas, nessa ordem, depois de CHAPA, NOME e FUNCAO. Tempos em hh:mm.'],
  ['Data de referência', 'Ao enviar, informe a data até a qual o banco foi atualizado (por exemplo 01/11). Cada data guarda uma posição do banco.'],
  ['Conferência', 'Saldo, positivas e negativas seguem as fórmulas (realizadas − atrasos). Se um valor da planilha estiver fora da fórmula por mais de 1 minuto, vale a fórmula e a correção fica registrada.'],
  ['Antes de aplicar', 'Envie o arquivo na aba Carga da base: o sistema mostra uma prévia e só grava quando você confirmar.']
]

// workbook do modelo (cabeçalho certo, uma linha de exemplo e a aba de instruções)
export function montarModelo(X, tipo) {
  const bat = tipo === 'batidas'
  const wb = X.utils.book_new()
  const cab = bat ? CAB_BAT : CAB_DIN
  const ex = bat ? CAB_BAT.map(c => EXB[c] ?? '') : EX_DIN
  X.utils.book_append_sheet(wb, X.utils.aoa_to_sheet([cab, ex]), bat ? 'Batidas' : 'Banco Dinâmica')
  X.utils.book_append_sheet(wb, X.utils.aoa_to_sheet([['Instruções'], ...(bat ? INS_BAT : INS_DIN)]), 'Instruções')
  return { wb, arquivo: bat ? 'modelo-batidas.xlsx' : 'modelo-banco-dinamica.xlsx' }
}
