// Testes da lógica da tela de Horas Extras. Rodar: cd frontend && node --test tests/
import test from 'node:test'
import assert from 'node:assert/strict'
import * as F from '../src/utils/he/formato.js'
import * as A from '../src/utils/he/analise.js'
import * as P from '../src/utils/he/planilhas.js'
import { createRequire } from 'node:module'
const XLSX = createRequire(import.meta.url)('xlsx')

test('formatação de horas, percentuais e minutos', () => {
  const esperadoFmt = { 0: '00:00', 1: '00:01', 59: '00:59', 60: '01:00', 61: '01:01', 605: '10:05', 1439: '23:59', '-1': '−00:01', '-90': '−01:30', '-605': '−10:05' }
  for (const [m, e] of Object.entries(esperadoFmt)) assert.equal(F.fmt(Number(m)), e, `fmt ${m}`)
  assert.deepEqual(
    [
      [1, 3],
      [0, 0],
      [5, 0],
      [2, 3]
    ].map(([a, b]) => F.pc(a, b)),
    ['33,3%', '—', '—', '66,7%']
  )
  assert.deepEqual(
    [null, '', '07:55', '7:05', 0.5, 0.999, 1.25, 'x', ' 12:30 '].map(v => F.toMin(v)),
    [null, null, 475, 425, 720, 1439, 360, null, 750]
  )
  assert.equal(F.dbr('2026-03-31'), '31/03/2026')
})

test('mapa de blocos: ocupa toda a área e cada bloco é proporcional ao valor', () => {
  assert.deepEqual(F.quadrados([10], 800, 340), [[0, 0, 800, 340]])
  assert.deepEqual(F.quadrados([5, 3, 2], 800, 340), [
    [0, 0, 400, 340],
    [400, 0, 240, 340],
    [640, 0, 160, 340]
  ])
  for (const vals of [[40, 30, 20, 10, 5, 1], [1, 1, 1, 1, 1, 1, 1, 1, 1]]) {
    const q = F.quadrados(vals, 800, 340)
    assert.equal(q.length, vals.length)
    const area = q.reduce((t, [, , w, h]) => t + w * h, 0)
    assert.ok(Math.abs(area - 800 * 340) < 1, 'as áreas somam a do quadro')
  }
})

test('datas, horas do banco e dias de folga', () => {
  assert.equal(F.parseData('31/03/2026'), '2026-03-31')
  assert.equal(F.parseData('abc'), null)
  assert.equal(F.hmS('-02:30'), -150)
  assert.equal(F.hmS('24:49'), 1489)
  assert.equal(F.hmS(0.5), 720)
  assert.equal(F.hmS(null), 0)
  assert.equal(F.hmP('-01:00'), 0)
  assert.deepEqual(F.diasDe(480), { texto: '1,0 d de folga', tipo: 'ok' })
  assert.deepEqual(F.diasDe(-240), { texto: '0,5 d a compensar', tipo: 'bad' })
  assert.equal(F.diasDe(0), null)
  assert.equal(F.horas(125), '2 h')
  assert.equal(F.hm(125), '02:05')
  assert.equal(F.origemPrincipal({ ent: 5, alm: 1, sai: 9 }), 'Saída')
  assert.equal(F.origemPrincipal({ ent: 9, alm: 1, sai: 9 }), 'Saída')
  assert.equal(F.origemPrincipal({ ent: 0, alm: 0, sai: 0 }), '—')
})

test('nome na tela e base padronizada', () => {
  assert.equal(A.nome2('JOAO DA SILVA SOUZA'), 'JOAO SILVA')
  assert.equal(A.nome2('(sem cadastro)'), '(sem cadastro)')
  assert.equal(A.nome2(''), '—')
  assert.equal(A.baseOk('bcb'), 'BACABAL')
  assert.equal(A.baseOk('PDT'), 'PRESIDENTE DUTRA')
  assert.equal(A.baseOk('OUTRA'), 'OUTRA')
})

/* ---------- dados de exemplo (fictícios) ---------- */
const linha = (chapa, ent, alm, sai, o = {}) => ({
  chapa,
  ent,
  alm,
  sai,
  tot: ent + alm + sai,
  dias_he: o.dias_he ?? 2,
  dias_trab: o.dias_trab ?? 20,
  gt2: o.gt2 ?? 0,
  imp: o.imp ?? 0,
  js: o.js ?? 4800,
  jn: o.jn ?? 10,
  as_: o.as_ ?? 600,
  an: o.an ?? 10,
  ger: o.ger ?? 0,
  comp: o.comp ?? 0,
  desc_: o.desc_ ?? 0,
  he_sem_j: o.he_sem_j ?? 0,
  dias_sem_j: o.dias_sem_j ?? 0,
})
const colabs = [
  ['1', 'ANA DE SOUZA LIMA', 'ELETRICISTA'],
  ['2', 'BRUNO PEREIRA', 'MOTORISTA'],
  ['3', 'CARLA DIAS', 'ELETRICISTA'],
  ['4', 'DIEGO ROCHA', 'AUXILIAR'],
]
const cad = A.montarCad([
  { chapa: '1', grupo: 'Alocado', base: 'BCB', setor: 'OP', ger: 'G', coord: 'MARIA DA PAZ', sup: 'JOSE DOS SANTOS', eq: 'E1', teq: 'LINHA VIVA', tf: 'DIRETO' },
  { chapa: '2', grupo: 'Alocado', base: 'PDT', setor: 'OP', ger: 'G', coord: 'MARIA DA PAZ', sup: 'JOSE DOS SANTOS', eq: 'E2', teq: 'LINHA MORTA', tf: 'DIRETO' },
  { chapa: '3', grupo: 'Alocado', base: 'BCB', setor: 'OP', ger: 'G', coord: 'PAULO LIMA', sup: 'PAULO LIMA', eq: 'E3', teq: 'LINHA VIVA', tf: 'DIRETO' },
  { chapa: '4', grupo: 'Indireto', base: 'BCB', setor: 'ADM', ger: 'G', coord: 'PAULO LIMA', sup: 'PAULO LIMA', eq: '—', teq: 'ADMINISTRATIVO', tf: 'INDIRETO' },
])
const tudo = {
  colabs: [linha('1', 600, 60, 300), linha('2', 0, 0, 120, { gt2: 1 }), linha('3', 60, 0, -120), linha('4', 0, 0, 0, { jn: 0, an: 0 })],
  // [chapa, semana, ent, alm, sai, tot, pessoas com HE]
  sem: [
    ['1', '2026-03-02', 300, 30, 150, 480, 1],
    ['1', '2026-03-09', 300, 30, 150, 480, 1],
    ['2', '2026-03-02', 0, 0, 120, 120, 1],
    ['3', '2026-03-09', 60, 0, -120, -60, 1],
  ],
  dow: [
    ['1', 1, 600, 60, 300, 960, 1],
    ['2', 3, 0, 0, 120, 120, 1],
  ],
  cdow: [],
  csem: [],
}

test('visão sem filtros soma tudo', () => {
  const v = A.montarView(tudo, colabs, cad, '', {})
  assert.equal(v.colabs.length, 4)
  assert.equal(v.T.ent, 660)
  assert.equal(v.T.alm, 60)
  assert.equal(v.T.sai, 300)
  assert.equal(v.T.total, 960 + 120 - 60)
  assert.equal(v.T.cols, 660 + 60 + 300)
  assert.equal(v.sem.size, 2)
  assert.equal(v.sem.get('2026-03-02').tot, 600)
  assert.equal(v.dow[1].tot, 960)
  assert.equal(v.dow[0].tot, 0)
  assert.equal(v.bases.get('BACABAL').ent, 660)
  assert.equal(v.colabs[0].nome, 'ANA DE SOUZA LIMA')
  assert.equal(v.colabs[0].ci.base, 'BACABAL')
  assert.equal(v.colabs[0].ci.sup, 'JOSE SANTOS')
})

test('filtros: dentro do filtro vale qualquer um, entre filtros todos; busca por nome e chapa', () => {
  let v = A.montarView(tudo, colabs, cad, '', { f_base: ['BACABAL'] })
  assert.deepEqual(v.colabs.map(c => c.chapa), ['1', '3', '4'])
  v = A.montarView(tudo, colabs, cad, '', { f_base: ['BACABAL', 'PRESIDENTE DUTRA'] })
  assert.equal(v.colabs.length, 4)
  v = A.montarView(tudo, colabs, cad, '', { f_base: ['BACABAL'], f_teq: ['LINHA VIVA'] })
  assert.deepEqual(v.colabs.map(c => c.chapa), ['1', '3'])
  v = A.montarView(tudo, colabs, cad, 'souza', {})
  assert.deepEqual(v.colabs.map(c => c.chapa), ['1'])
  v = A.montarView(tudo, colabs, cad, '2', {})
  assert.deepEqual(v.colabs.map(c => c.chapa), ['2'])
  // semana e dia da semana acompanham o recorte
  v = A.montarView(tudo, colabs, cad, '', { f_base: ['PRESIDENTE DUTRA'] })
  assert.equal(v.T.total, 120)
  assert.equal(v.sem.size, 1)
  assert.equal(v.dow[3].tot, 120)
  assert.equal(v.dow[1].tot, 0)
})

test('a rosca de tipo de equipe ignora o próprio filtro', () => {
  const v = A.montarView(tudo, colabs, cad, '', { f_teq: ['LINHA VIVA'] })
  assert.deepEqual(v.colabs.map(c => c.chapa), ['1', '3'])
  const nomes = v.rosca.f_teq.map(g => g.nome).sort()
  assert.deepEqual(nomes, ['ADMINISTRATIVO', 'LINHA MORTA', 'LINHA VIVA'])
  // um filtro de base continua valendo na rosca
  const w = A.montarView(tudo, colabs, cad, '', { f_teq: ['LINHA VIVA'], f_base: ['BACABAL'] })
  assert.deepEqual(w.rosca.f_teq.map(g => g.nome).sort(), ['ADMINISTRATIVO', 'LINHA VIVA'])
})

test('escolher só Entrada, Almoço ou Saída vale para a tela toda', () => {
  const v0 = A.montarView(tudo, colabs, cad, '', {})
  const v = A.aplicarSel(v0, 'ent')
  assert.equal(v.T.total, 660)
  assert.equal(v.T.alm, 0)
  assert.equal(v.T.sai, 0)
  assert.equal(v.colabs[0].total, 600)
  assert.equal(v.colabs[1].total, 0)
  assert.equal(v.sem.get('2026-03-02').tot, 300)
  assert.equal(v.dow[1].tot, 600)
  assert.equal(v.bases.get('BACABAL').alm, 0)
  assert.equal(A.aplicarSel(v0, null), v0)
  // o original não muda
  assert.equal(v0.T.alm, 60)
})

test('diagnóstico: grupos, ordem e destaques', () => {
  const v = A.montarView(tudo, colabs, cad, '', {})
  const g = A.grupos(v, 'base', 'total')
  assert.deepEqual(g.map(x => x.nome), ['BACABAL', 'PRESIDENTE DUTRA'])
  assert.equal(g[0].total, 960 - 60)
  assert.equal(g[0].pess, 3)
  assert.equal(g[0].comHE, 1)
  assert.equal(g[0].media, 300)
  const porNome = A.grupos(v, 'funcao', 'total')
  assert.equal(porNome[0].nome, 'ELETRICISTA')
  const d = A.destaques(v)
  assert.equal(d[0].rotulo, 'Concentração')
  assert.match(d[1].valor, /BACABAL/)
  assert.ok(d.some(x => x.rotulo === 'Tendência'))
})

test('fragilidades', () => {
  const v = A.montarView(tudo, colabs, cad, '', {})
  const F2 = A.fragilidades(v)
  assert.equal(F2.length, 5)
  assert.equal(F2[3].sev, 'alta') // há dia com mais de 2 h
  const vazio = A.montarView({ colabs: [], sem: [], dow: [], cdow: [], csem: [] }, colabs, cad, '', {})
  assert.equal(A.fragilidades(vazio)[0].t, 'Sem HE no recorte atual')
})

test('alertas de jornada', () => {
  const v = A.montarView(tudo, colabs, cad, '', {})
  const a = A.alertasJornada(v, 8, 10, 60)
  // jornada média = 4800 / 10 = 480 min (8 h): não passa de 8 h
  assert.equal(a.n.Normal, 3)
  assert.equal(a.longas.length, 0)
  const b = A.alertasJornada(v, 7, 10, 90)
  assert.equal(b.n.Excessiva, 3)
  assert.equal(b.longas[0].texto, '08:00')
  assert.equal(b.almocos.length, 3) // almoço médio 60 min < 90
})

test('alerta de banco de horas', () => {
  const banco = { linhas: A.linhasDoBanco({ linhas: [['1', 'ANA', 'X', 0, 0, 600, 0], ['2', 'BRUNO', 'X', 100, 0, 100, 50], ['3', 'CARLA', 'X', 200, 0, 100, 0]] }) }
  const r = A.alertaBanco(banco, cad, '', {}, 2, 5.5, '')
  assert.equal(r.lim, 660)
  assert.equal(r.n['HORA EXTRA'], 1) // chapa 1: 600 <= 660
  assert.equal(r.n.COMPENSOU, 2)
  assert.equal(r.somaAtual, 600 + 50 + 100)
  const r2 = A.alertaBanco(banco, cad, '', {}, 1, 5.5, '')
  assert.equal(r2.n.ALERTA, 1) // limite 330
  const so = A.alertaBanco(banco, cad, '', {}, 1, 5.5, 'ALERTA')
  assert.deepEqual(so.visiveis.map(x => x.chapa), ['1'])
  const filtrado = A.alertaBanco(banco, cad, '', { f_base: ['PRESIDENTE DUTRA'] }, 2, 5.5, '')
  assert.equal(filtrado.L.length, 1)
})

test('banco dinâmica: abertura, movimento e saldo', () => {
  const din = { linhas: [['1', 'ANA', 'X', 600, 100, 0, 0, null, 60], ['2', 'BRUNO', 'X', 0, 300, 0, 0, 0, 0], ['3', 'CARLA', 'X', 100, 0, 50, 0, 200, 0]] }
  const r = A.linhasDinamica(din, cad, '', {}, '', null)
  const ana = r.L.find(x => x.chapa === '1')
  assert.equal(ana.abertura, 500)
  assert.equal(ana.saldo, 560)
  const bruno = r.L.find(x => x.chapa === '2')
  assert.equal(bruno.neg, 300)
  assert.equal(bruno.saldo, -300)
  assert.equal(r.pend.length, 1)
  assert.equal(r.folga.length, 2)
  assert.equal(r.temVal, true)
  const carla = r.L.find(x => x.chapa === '3')
  assert.equal(carla.dif, 150) // 200 pelas batidas - 50 do RM
  assert.equal(r.comDif, 1)
  assert.deepEqual(A.linhasDinamica(din, cad, '', {}, 'pend', null).visiveis.map(x => x.chapa), ['2'])
  assert.deepEqual(A.linhasDinamica(din, cad, '', {}, 'dif', null).visiveis.map(x => x.chapa), ['3'])
})

test('mapa de tipos: agrupa as pequenas e dispõe os blocos', () => {
  const itens = [
    { k: 'a', nome: 'A', v: 1000 },
    { k: 'b', nome: 'B', v: 500 },
    { k: 'c', nome: 'C', v: 20 },
    { k: 'd', nome: 'D', v: 10 },
    { k: 'e', nome: 'E', v: 5 },
  ]
  const g = A.blocosDoMapa(itens, false, false)
  assert.equal(g.junta, true)
  assert.equal(g.blocos.at(-1).demais, true)
  assert.equal(g.blocos.at(-1).v, 35)
  const filtrado = A.blocosDoMapa(itens, true, false)
  assert.equal(filtrado.blocos.length, 5)
  const lay = A.layoutDoMapa(g.blocos, 800, 340)
  const area = lay.reduce((a, b) => a + (b.w * b.h) / 100 / 100, 0)
  assert.ok(Math.abs(area - 1) < 1e-9, 'os blocos cobrem a área inteira')
})

/* ---------- planilhas ---------- */
function planilhaBatidas() {
  const cab = P.montarModelo(XLSX, 'batidas').wb.Sheets.Batidas
  const rows = XLSX.utils.sheet_to_json(cab, { header: 1, raw: true, defval: null })
  const h = rows[0]
  const lin = (chapa, data, p, o = {}) => {
    const r = h.map(() => null)
    const set = (k, v) => (r[h.indexOf(k)] = v)
    set('CHAPA', chapa); set('NOME', 'FULANO ' + chapa); set('FUNCAO', 'ELETRICISTA'); set('DATABATIDA', data)
    p.forEach((v, i) => set(`${i + 1}º_BATIDA`, v))
    set('HTRAB', o.ht ?? '08:40'); set('HBASE', '08:30'); set('ENT1', '08:00'); set('SAI1', '12:00'); set('ENT2', '13:30'); set('SAI2', '18:00')
    for (const k of ['EXTRA ENTRADA', 'EXTRA ALMOÇO', 'EXTRA SAIDA', 'EXTRA ENTRADA2', 'EXTRA SAIDA2']) set(k, '00:00')
    return r
  }
  const aoa = [['Relatório de ponto'], [], h, lin('100', '01/09/2026', ['07:55', '12:00', '13:30', '18:05']), lin('101', '02/09/2026', ['08:00', '12:00']), lin('102', 'data ruim', ['08:00']), lin(' ', '01/09/2026', [])]
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(aoa), 'Batidas')
  return wb
}

test('planilha de batidas: leitura das linhas', () => {
  const wb = planilhaBatidas()
  const nova = P.lerBatidas(XLSX, wb)
  assert.equal(nova.linhas.length, 4) // chapa só com espaço também entra (vai para a prévia como erro)
  assert.deepEqual(nova.linhas[0].p, [475, 720, 810, 1085])
  assert.equal(nova.linhas[2].data, null) // data inválida segue para a prévia como erro
  assert.equal(nova.linhas[0].n, 4) // número da linha na planilha (1-based)
})

test('planilha de batidas: soma os abonos do dia e avisa quando a coluna não vem', () => {
  const extras = ['EXTRA ENTRADA', 'EXTRA ALMOÇO', 'EXTRA SAIDA', 'EXTRA ENTRADA2', 'EXTRA SAIDA2']
  const ler = (cab, linha) => {
    const wb = XLSX.utils.book_new()
    XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([[...cab, ...extras], linha]), 'Batidas')
    return P.lerWorkbook(XLSX, wb)
  }
  const cab = ['CHAPA', 'NOME', 'DATABATIDA', 'HTRAB', 'HBASE']
  const com = ler([...cab, 'TIPO ABONO1', 'HABONO1', 'TIPO ABONO2', 'HABONO2'], ['1', 'A', '16/11/2026', '00:00', '08:00', 'ATESTADO MÉDICO', '06:00', 'DECLARAÇÃO', '02:00'])
  assert.equal(com.linhas[0].ab, 480)
  assert.equal(com.semAbono, false)
  const sem = ler(cab, ['1', 'A', '16/11/2026', '00:00', '08:00'])
  assert.equal(sem.linhas[0].ab, 0)
  assert.equal(sem.semAbono, true)
})

test('planilha de batidas: coluna que falta dá erro claro', () => {
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([['CHAPA', 'NOME', 'DATABATIDA'], ['1', 'A', '01/09/2026']]), 'Batidas')
  assert.throws(() => P.lerBatidas(XLSX, wb), /coluna não encontrada na aba Batidas: HTRAB/)
  const sem = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(sem, XLSX.utils.aoa_to_sheet([['A', 'B']]), 'Batidas')
  assert.throws(() => P.lerBatidas(XLSX, sem), /coluna CHAPA não encontrada/)
})

test('modelos: a planilha de modelo é lida de volta sem erro e tem instruções', () => {
  const m = P.montarModelo(XLSX, 'batidas')
  assert.equal(m.arquivo, 'modelo-batidas.xlsx')
  assert.deepEqual(m.wb.SheetNames, ['Batidas', 'Instruções'])
  const r = P.lerWorkbook(XLSX, m.wb)
  assert.equal(r.tipo, 'batidas')
  assert.equal(r.linhas.length, 1)
  assert.equal(r.linhas[0].chapa, '12345')
  const d = P.montarModelo(XLSX, 'bancodin')
  assert.equal(d.arquivo, 'modelo-banco-dinamica.xlsx')
  const rd = P.lerWorkbook(XLSX, d.wb)
  assert.equal(rd.tipo, 'banco')
  assert.equal(rd.abas.length, 1)
  assert.equal(rd.abas[0].tipo, 'bancodin')
  const l = rd.abas[0].linhas[0]
  assert.equal(l.ar, 0)
  assert.equal(l.tr, 24 * 60 + 49)
  assert.equal(l.pos, 23 * 60 + 45)
})

test('banco de horas do RM e premissas', () => {
  const wb = XLSX.utils.book_new()
  const cab = ['CHAPA', 'CODCCUSTO', 'CCUSTO', 'NOME', 'SECAO', 'FUNCAO', 'PERC_RAT', 'EXTRA_ANT', 'FALTA_ANT', 'ATRASO_ANT', 'SALDOANT', 'EXTRA_ATU', 'FALTA_ATU', 'ATRASO_ATU', 'SALDO']
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([cab, ['7', '1', 'CC', 'ANA', 'S1', 'F', 100, '10:00', '00:00', '01:00', '09:00', '05:00', '00:00', '00:30', '-02:30']]), 'Banco 11')
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([['CCUSTO', 'PROCESSO', 'SECAO', 'BASE'], ['1', 'OPERAÇÃO', 'S1', 'BACABAL']]), 'Premissas')
  const r = P.lerWorkbook(XLSX, wb)
  assert.equal(r.tipo, 'banco')
  assert.equal(r.abas.length, 1)
  assert.equal(r.abas[0].tipo, 'banco')
  assert.equal(r.abas[0].linhas[0].ea, 600)
  assert.equal(r.abas[0].linhas[0].s, -150)
  assert.deepEqual(r.premissas, [{ tipo: 'processo', chave: '1', valor: 'OPERAÇÃO' }, { tipo: 'base', chave: 'S1', valor: 'BACABAL' }])
})

test('cadastro (base-resumo) é reconhecido e recusado', () => {
  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet([['CHAPA']]), 'Pessoas Alocadas')
  assert.equal(P.lerWorkbook(XLSX, wb).tipo, 'cadastro')
})

test('a meta usa o saldo do banco; com Entrada, Almoço ou Saída, só aquele período', () => {
  const r = { ...tudo, colabs: [linha('1', 600, 60, 300, { ger: 1000, comp: 300, imp: 3 })] }
  Object.assign(r.colabs[0], { imp_d: 2, imp_m: 500 })
  const v = A.montarView(r, colabs, cad, '', {})
  assert.equal(v.colabs[0].saldo, 700)
  assert.deepEqual(A.batidasFaltando(v.colabs), { dias: 2, minutos: 500 })
  assert.equal(A.aplicarSel(v, 'ent').colabs[0].saldo, 600)
})

test('saldos: gerada, compensada, positivo e negativo como no banco do RM', () => {
  const r = A.saldos([{ ger: 2400, comp: 600 }, { ger: 300, comp: 780 }, { ger: 60, comp: 60 }, {}])
  assert.deepEqual(r, { gerada: 2760, compensada: 1440, positivo: 1800, negativo: 480, nPositivo: 1, nNegativo: 1, saldo: 1320 })
  assert.equal(r.gerada - r.compensada, r.positivo - r.negativo)
})
