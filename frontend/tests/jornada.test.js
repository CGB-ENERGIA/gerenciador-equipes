import test from 'node:test'
import assert from 'node:assert/strict'
import { criarMotor } from '../src/utils/jornada/motor.js'

// motor com estado de teste; ANC (14/12/2026) é segunda-feira
function novo(extra = {}) {
  const G = { S: { emps: [], cic: [], fer: [], aus: {}, aj: {}, pt: {}, bh: {}, tp: {} }, mes: '2026-12', PER: null, PERUI: null, NH: 0, f: { base: [], setor: [], ger: [], coord: [], sup: [], func: [], tipo: [], eq: [], conf: '', busca: '', soAl: false }, ...extra }
  const M = criarMotor(G)
  G.S.cic = M.DEFC.map(c => ({ ...c }))
  G.NH = M.dn('2026-12-20')
  return { G, M }
}
const emp = (o = {}) => ({ mat: '100', nome: 'FULANO', base: 'Bacabal', equipe: 'BAC-01', ciclo: '5x2-SD', off: 0, h1: '08:00', h2: '12:00', h3: '14:00', h4: '18:00', regime: 'CC', sexo: 'M', dest: 'banco', ...o })

test('datas: dn/ds e dia da semana (segunda = 0)', () => {
  const { M } = novo()
  assert.equal(M.ds(M.dn('2026-12-14')), '2026-12-14')
  assert.equal(M.wd(M.dn('2026-12-14')), 0)
  assert.equal(M.wd(M.dn('2026-12-20')), 6)
  assert.equal(M.br('2026-12-20'), '20/12/2026')
  assert.equal(M.hm(8.5), '8h30')
  assert.equal(M.hm(-1.25), '−1h15')
})

test('período do mês: vigência começa em 16/12 e muda com o período escolhido', () => {
  const { G, M } = novo()
  const r = M.rng('2026-12')
  assert.equal(M.ds(r.a), '2026-12-16')
  assert.equal(M.ds(r.b), '2026-12-31')
  assert.equal(r.full, false)
  assert.equal(M.rng('2027-01').full, true)
  G.PER = { ini: '2026-12-20', fim: '2026-12-25' } // o motor lê o estado atual a cada chamada
  const p = M.rng('2026-12')
  assert.deepEqual([M.ds(p.a), M.ds(p.b)], ['2026-12-20', '2026-12-25'])
  assert.equal(M.rng('2027-01').full, true) // outro mês não é afetado
})

test('escala do ciclo 5x2: trabalho de segunda a sexta, repouso no fim de semana, feriado', () => {
  const { G, M } = novo()
  const e = emp()
  G.S.emps = [e]
  G.S.fer = [{ data: '2026-12-25', base: 'Todas' }]
  assert.equal(M.base(e, M.dn('2026-12-21')), 'T') // segunda
  assert.equal(M.base(e, M.dn('2026-12-19')), 'F') // sábado
  assert.equal(M.base(e, M.dn('2026-12-20')), 'F') // domingo
  assert.equal(M.base(e, M.dn('2026-12-25')), 'FE') // feriado em dia de trabalho
  e.saida = '2026-12-22'
  assert.equal(M.base(e, M.dn('2026-12-23')), 'DES')
})

test('feriado de uma base só vale, e só aparece, para as equipes dela', () => {
  const { G, M } = novo()
  G.S.fer = [{ data: '2027-01-20', base: 'Bacabal', desc: 'Padroeiro' }]
  const n = M.dn('2027-01-20')
  assert.deepEqual([M.isFer(n, 'Bacabal'), M.isFer(n, 'Itapecuru')], [true, false])
  assert.deepEqual([M.dhCls(n, 'Bacabal'), M.dhCls(n, 'Itapecuru'), M.dhCls(n)], ['fer', '', 'fer']) // sem base: o cabeçalho
  assert.equal(M.dhTit(n), 'Feriado só de Bacabal: Padroeiro')
  assert.equal(M.dhTit(n, 'Itapecuru'), '')
})

test('afastamento e férias valem no lugar do ciclo', () => {
  const { G, M } = novo()
  const e = emp()
  G.S.emps = [e]
  G.S.aus = { 100: [{ inicio: '2026-12-21', fim: '2026-12-22', tipo: 'FER' }] }
  assert.equal(M.base(e, M.dn('2026-12-21')), 'FER')
  assert.equal(M.base(e, M.dn('2026-12-23')), 'T')
})

test('7º dia consecutivo de trabalho é violação (Cl. 5ª III)', () => {
  const { G, M } = novo()
  const e = emp()
  G.S.emps = [e]
  G.S.aj = { 100: { '2026-12-19': { c: 'T', t: 1, em: true }, '2026-12-20': { c: 'T', t: 1, em: true } } }
  const o = M.evalEmp(e, '2026-12')
  const a = o.al.find(x => /7º dia consecutivo/.test(x.txt))
  assert.ok(a, 'alerta do 7º dia')
  assert.equal(a.sev, 'v')
  assert.equal(a.cl, 'Cl. 5ª III')
  assert.equal(o.sev, 'v')
  assert.ok(o.seq >= 7)
})

test('escala certinha não gera violação e conta trabalho e repouso do período', () => {
  const { G, M } = novo()
  const e = emp()
  G.S.emps = [e]
  const o = M.evalEmp(e, '2026-12')
  assert.equal(o.al.filter(x => x.sev === 'v').length, 0)
  assert.equal(o.trab, 12) // 16 a 31/12: quarta a sexta, 21 a 25 e 28 a 31
  assert.equal(o.rep, 4) // 19, 20, 26 e 27
  assert.equal(o.trab + o.rep, 16)
})

test('mudança com menos de 48h sem emergência é sinalizada; com emergência não', () => {
  const { G, M } = novo()
  const e = emp()
  G.S.emps = [e]
  const dia = '2026-12-22' // terça: trabalho trocado por falta justificada, lançada agora
  G.S.aj = { 100: { [dia]: { c: 'FJ', t: Date.now() } } }
  const sem = M.evalEmp(e, '2026-12')
  assert.ok(sem.al.some(x => /Escala alterada/.test(x.txt)))
  G.S.aj = { 100: { [dia]: { c: 'FJ', t: Date.now(), em: true } } }
  const com = M.evalEmp(e, '2026-12')
  assert.ok(!com.al.some(x => /Escala alterada/.test(x.txt)))
})

test('o cache do cálculo acompanha mudanças no cadastro e nos ajustes', () => {
  const { G, M } = novo()
  const e = emp()
  G.S.emps = [e]
  M.gsigNovo()
  const a = M.evalEmp(e, '2026-12')
  assert.strictEqual(M.evalEmp(e, '2026-12'), a) // igual: reaproveita
  G.S.aj = { 100: { '2026-12-22': { c: 'FJ', t: 1, em: true } } }
  const b = M.evalEmp(e, '2026-12')
  assert.notStrictEqual(b, a)
  assert.equal(b.codes[M.dn('2026-12-22')], 'FJ')
})

test('ciclo 12x36 e plantão: turno e horário do dia', () => {
  const { G, M } = novo()
  const p = emp({ ciclo: 'PL16-4x2', off: 0 })
  G.S.emps = [p]
  // AABBFF: dia 1 (ancora) manhã, dia 3 tarde
  assert.equal(M.slot(p, M.dn('2026-12-14')), 'A')
  assert.equal(M.slot(p, M.dn('2026-12-16')), 'B')
  assert.equal(M.slot(p, M.dn('2026-12-18')), 'F')
  assert.equal(M.turObrig(p), true)
  const t = M.turDia(p, M.dn('2026-12-16'), 'T')
  assert.equal(t.m, 'tarde')
  assert.equal(t.ab, '15')
  const h = M.horDia(p, M.dn('2026-12-14'))
  assert.equal(h.ent, 7 * 60)
  assert.equal(h.sai, 15 * 60)
})

test('valor do ajuste: igual à escala do ciclo não vira ajuste', () => {
  const { G, M } = novo()
  const e = emp()
  G.S.emps = [e]
  const seg = M.dn('2026-12-21')
  assert.equal(M.ajVal(e, seg, 'T', null), null) // já é trabalho no ciclo
  const v = M.ajVal(e, seg, 'FJ', null)
  assert.equal(v.c, 'FJ')
  assert.deepEqual(M.ajVal(e, seg, 'BR', { em: true }), { c: 'BR', em: true })
})

test('quadro de horários: administrativo recebe o horário pelo setor e função', () => {
  const { M } = novo()
  assert.equal(M.hqSug({ tipo: 'ADMINISTRATIVO', setor: 'FROTA', funcao: 'MECÂNICO' }), 'oficina') // setor + função vence
  assert.equal(M.hqSug({ tipo: 'ADMINISTRATIVO', setor: 'FROTA', funcao: 'ANALISTA' }), 'adm_frota')
  assert.equal(M.hqSug({ tipo: 'ADMINISTRATIVO', setor: 'OUTRO', funcao: 'X' }), 'adm') // padrão
  assert.equal(M.hqSug({ tipo: 'CAMPO', setor: 'FROTA', funcao: 'X' }), null)
})

test('banco de horas: compensação usa o crédito mais antigo e vence em 6 meses', () => {
  const { G, M } = novo()
  const e = emp()
  G.S.bh = { a: { x: { mat: '100', data: '2026-06-01', h: 4 }, y: { mat: '100', data: '2026-12-01', h: 2 }, z: { mat: '100', data: '2026-12-10', h: -1 } } }
  const b = M.banco(e)
  assert.equal(b.saldo, 5)
  assert.equal(b.venc, 3) // 4h de junho (vencem em dezembro) menos 1h compensada; 20/12 já passou do vencimento
  assert.equal(b.prox.data, '2026-12-01')
  G.NH = M.dn('2026-12-01')
  assert.equal(M.banco(e).venc, 0) // em 01/12 o crédito de 01/06 ainda não venceu
})

test('ciclos: conferência de um ciclo novo', () => {
  const { G, M } = novo()
  const c = G.S.cic.find(x => x.id === '5x2-SD')
  const k = M.cicCheck(c)
  assert.equal(k.okB, true)
  assert.ok(k.med >= 2)
  const ruim = M.cicCheck({ p: 'TTTTTTTTF' })
  assert.equal(ruim.okB, false) // mais de 6 dias seguidos
})

/* ---------- escala montada a partir do cadastro de colaboradores ---------- */
const colab = (o = {}) => ({ chapa: '00100', nome: 'ANA', tipo: 'Construção', equipe: 'bac-01', base_nome: 'Bacabal', sexo: 'F', funcao: 'ELETRICISTA', setor: 'OPERACAO', ativo: true, ...o })

test('cadastro: a escala nasce do cadastro e só entra quem tem equipe e está ativo', () => {
  const { G, M } = novo()
  G.CAD = new Map([
    ['100', colab()],
    ['200', colab({ chapa: '200', nome: 'BIA', tipo: '' })], // sem tipo de equipe: fora da escala
    ['300', colab({ chapa: '300', nome: 'CAIO', ativo: false })] // inativo
  ])
  M.syncCad()
  assert.deepEqual(G.S.emps.map(e => e.mat), ['00100'])
  const e = G.S.emps[0]
  assert.equal(e.base, 'Bacabal')
  assert.equal(e.equipe, 'BAC-01') // equipe em maiúsculas
  assert.equal(e.ciclo, '5x2-SD') // construção: comercial com acionamento
  assert.equal(e.sexo, 'F')
  assert.equal(e.h4, '18:00') // horário do quadro "Equipes de campo", que vale sobre o padrão do tipo
  assert.equal(e.hq, 'campo')
})

test('cadastro: quem foi tirado da escala não volta e as bases novas são criadas', () => {
  const { G, M } = novo()
  G.CAD = new Map([['100', colab()], ['400', colab({ chapa: '400', nome: 'DAN', base_nome: 'Base Nova' })]])
  G.S.tp['fora|100'] = { motivo: 'teste' }
  M.syncCad()
  assert.deepEqual(G.S.emps.map(e => e.mat), ['400'])
  assert.equal(G.S.emps[0].base, 'Base Nova')
  assert.ok(M.BASES.includes('Base Nova'))
  assert.equal(M.baseDe({ base_nome: 'BCB' }), 'Bacabal') // sigla
})

test('cadastro: plantão 16h escalona as pessoas da equipe no ciclo', () => {
  const { G, M } = novo()
  const L = ['1', '2', '3', '4'].map(n => colab({ chapa: n, nome: 'P' + n, tipo: 'Emerg 16h', equipe: 'EQ-9' }))
  G.CAD = new Map(L.map(c => [c.chapa, c]))
  M.syncCad()
  const offs = G.S.emps.map(e => e.off)
  assert.equal(G.S.emps[0].ciclo, 'PL16-4x2')
  assert.deepEqual(offs, [0, 0, 2, 2]) // posições 0,0,2,2 do ciclo AABBFF
})

test('cadastro: edição manual mantém os dados de escala mas o vínculo é do cadastro', () => {
  const { G, M } = novo()
  G.CAD = new Map([['100', colab({ nome: 'ANA NOVA' })]])
  G.S.emps = [{ mat: '100', man: true, ciclo: 'DS-SEG', off: 3, h1: '06:00', h2: '10:00', h3: '11:00', h4: '15:00', nome: 'ANA ANTIGA' }]
  M.syncCad()
  const e = G.S.emps[0]
  assert.equal(e.nome, 'ANA NOVA') // vínculo do cadastro
  assert.equal(e.ciclo, 'DS-SEG') // escala da edição manual
  assert.equal(e.h1, '06:00')
})

test('cadastro: início da escala da equipe muda a posição no ciclo', () => {
  const { G, M } = novo()
  const c = colab()
  G.CAD = new Map([['100', c]])
  assert.equal(M.offIni('5x2-SD', ''), 0)
  assert.equal(M.offIni('5x2-SD', '2026-12-21'), 21) // 28 dias, começa 7 dias depois da âncora
  G.S.tp[M.iniKey(c)] = { ini: '2026-12-21' }
  M.syncCad()
  assert.equal(G.S.emps[0].off, 21)
})

test('cadastro: grava no banco quem ainda não tem escala gravada (uma vez só)', async () => {
  const { G, M } = novo()
  const gravados = []
  G.gravaLote = async L => gravados.push(L.map(e => e.mat))
  G.db = {}
  G.EMPS_BD = new Map()
  G.TP_OK = true
  G.CIC_OK = true
  G.CAD = new Map([['100', colab()]])
  M.syncCad()
  await new Promise(r => setTimeout(r, 10))
  assert.deepEqual(gravados, []) // espera os dias marcados: a posição do vigia 12x36 depende deles
  G.AJ_OK = true
  M.syncCad()
  await new Promise(r => setTimeout(r, 10))
  assert.deepEqual(gravados, [['00100']])
  M.syncCad()
  await new Promise(r => setTimeout(r, 10))
  assert.equal(gravados.length, 1)
})

test('cadastro: a cópia que as outras telas leem é regravada quando muda a equipe, o ciclo ou a posição no rodízio', async () => {
  const abre = async (gravado, tp = {}) => {
    const { G, M } = novo()
    const L = []
    G.gravaLote = async (x, auto) => L.push(...x.map(e => [e.mat, e.equipe, e.ciclo, e.off, auto]))
    Object.assign(G, { db: {}, TP_OK: true, CIC_OK: true, AJ_OK: true, CAD: new Map([['1', colab({ chapa: '1', tipo: 'Emerg 8h', equipe: 'EQ-1' })]]) })
    G.S.tp = { 'of|1': { i: 1 }, ...tp }
    G.S.emps = [{ ...gravado }]
    G.EMPS_BD = new Map([['1', M.sigCopia(gravado)]])
    M.syncCad()
    await new Promise(r => setTimeout(r, 5))
    return { L, e: G.S.emps[0] }
  }
  const { e } = await abre({ mat: '1' })
  const banco = JSON.parse(JSON.stringify(e), (k, v) => (v === null ? undefined : v)) // o banco não guarda campo vazio
  assert.equal(e.off, 1)
  assert.deepEqual((await abre(banco)).L, []) // nada mudou: não grava
  const certa = [['1', 'EQ-1', 'PL8-2x1', 1, true]]
  assert.deepEqual((await abre({ ...banco, off: 2 })).L, certa)
  assert.deepEqual((await abre({ ...banco, ciclo: 'PL16-4x2' })).L, certa)
  assert.deepEqual((await abre({ ...banco, equipe: 'FOLGUISTA' })).L, certa)
})

/* ---------- acesso à API ---------- */
import { criarBanco } from '../src/utils/jornada/banco.js'

function servidor(docs, versao = 1) {
  const chamadas = []
  const fetchFn = async (url, o) => {
    chamadas.push([o.method, url, o.body])
    const ok = (corpo, status = 200) => ({ ok: status < 400, status, json: async () => corpo })
    if (o.method === 'POST') return servidor.resposta ? servidor.resposta : ok({})
    if (url.includes('&ver=1')) return ok({ v: versao })
    return ok({ v: versao, docs })
  }
  return { chamadas, fetchFn }
}

test('api: lê a coleção, só baixa de novo quando a versão muda', async () => {
  const s = servidor([{ id: 'a', data: { x: 1 } }], 5)
  const b = criarBanco({ fetchFn: s.fetchFn })
  const lidos = []
  b.db.collection('emps').onSnapshot(snap => lidos.push(snap.docs.map(d => [d.id, d.data()])), () => {})
  await new Promise(r => setTimeout(r, 20))
  assert.deepEqual(lidos, [[['a', { x: 1 }]]])
  b.recarregar(false) // pergunta a versão: igual, não baixa
  await new Promise(r => setTimeout(r, 20))
  assert.equal(lidos.length, 1)
  assert.ok(s.chamadas.some(c => c[1].endsWith('&ver=1')))
  b.parar()
})

test('api: gravação manda a operação certa e depois relê tudo', async () => {
  const s = servidor([], 1)
  const b = criarBanco({ fetchFn: s.fetchFn })
  await b.db.doc('aj/123').update({ m: { '2026-12-20': { c: 'T' } } })
  await b.db.lote('emps', [{ id: '1', data: { mat: '1' } }])
  const posts = s.chamadas.filter(c => c[0] === 'POST').map(c => JSON.parse(c[2]))
  assert.deepEqual(posts[0], { op: 'update', col: 'aj', id: '123', data: { m: { '2026-12-20': { c: 'T' } } } })
  assert.equal(posts[1].op, 'setmany')
  assert.equal(posts[1].col, 'emps')
  b.parar()
})

test('api: 403 vira "acesso só de leitura" (código invalid_argument)', async () => {
  const fetchFn = async () => ({ ok: false, status: 403, json: async () => ({ erro: 'sem permissão' }) })
  const b = criarBanco({ fetchFn })
  await assert.rejects(() => b.db.doc('aj/1').set({}), e => e.code === 'invalid_argument' && e.message === 'sem permissão')
  const f413 = async () => ({ ok: false, status: 413, json: async () => ({}) })
  await assert.rejects(() => criarBanco({ fetchFn: f413 }).db.doc('aj/1').set({}), e => e.code === 'quota_exceeded')
})

test('api: com gravação a caminho, a leitura não troca o que está na tela', async () => {
  const s = servidor([{ id: 'a', data: { x: 1 } }], 1)
  let gravando = false
  const b = criarBanco({ fetchFn: s.fetchFn, gravando: () => gravando })
  const lidos = []
  b.db.collection('emps').onSnapshot(snap => lidos.push(snap.docs.length), () => {})
  await new Promise(r => setTimeout(r, 20))
  gravando = true
  s.chamadas.length = 0
  b.recarregar(true)
  await new Promise(r => setTimeout(r, 20))
  assert.equal(lidos.length, 1) // a segunda leitura foi descartada
  b.parar()
})

/* ---------- filtros, grupos e confirmação da escala ---------- */
const trio = () => [
  emp({ mat: '1', nome: 'ANA', equipe: 'BAC-01', tpe: 'Construção', ger: 'G1', sup: 'S1', coord: 'C1', setor: 'OPER', funcao: 'ELETRICISTA' }),
  emp({ mat: '2', nome: 'BIA', equipe: 'BAC-01', tpe: 'Construção', ger: 'G1', sup: 'S1', coord: 'C1', setor: 'OPER', funcao: 'AUXILIAR' }),
  emp({ mat: '3', nome: 'CAIO', base: 'Itapecuru', equipe: 'ITA-07', tpe: 'Poda', ger: 'G2', sup: 'S2', coord: 'C2', setor: 'OPER', funcao: 'ELETRICISTA' })
]

test('filtros: base, tipo, busca por nome ou matrícula, desligados antes do mês saem', () => {
  const { G, M } = novo()
  G.S.emps = [...trio(), emp({ mat: '4', nome: 'DAN', saida: '2026-11-30', equipe: 'BAC-01' })]
  assert.deepEqual(M.filtered().map(e => e.mat).sort(), ['1', '2', '3'])
  G.f.base = ['Itapecuru']
  assert.deepEqual(M.filtered().map(e => e.mat), ['3'])
  G.f.base = []
  G.f.tipo = ['Construção']
  assert.equal(M.filtered().length, 2)
  G.f.tipo = []
  G.f.busca = ' bia '
  assert.deepEqual(M.filtered().map(e => e.mat), ['2'])
  G.f.busca = '3'
  assert.deepEqual(M.filtered().map(e => e.mat), ['3'])
})

test('filtro "só com alertas": quem está sem alerta fica fora da lista da tela', () => {
  const { G, M } = novo()
  const EV = [{ mat: '1', sev: 'o' }, { mat: '2', sev: 'a' }, { mat: '3', sev: 'v' }]
  assert.deepEqual(M.naTela(EV).map(o => o.mat), ['1', '2', '3'])
  G.f.soAl = true
  assert.deepEqual(M.naTela(EV).map(o => o.mat), ['2', '3'])
})

test('grupos: nome da equipe, plantão 16h junto (M/T) e folguista por tipo', () => {
  const { M } = novo()
  assert.equal(M.gk(emp({ equipe: 'BAC-01' })), 'Bacabal · BAC-01')
  assert.equal(M.gk(emp({ equipe: 'MA-BCB-E001M', tpe: 'Emerg 16h' })), 'Bacabal · MA-BCB-E001M/T')
  assert.equal(M.gk(emp({ equipe: 'MA-BCB-E001T', tpe: 'Emerg 16h' })), 'Bacabal · MA-BCB-E001M/T')
  assert.equal(M.gk(emp({ equipe: 'FOLGUISTA 1', tpe: 'Poda' })), 'Bacabal · FOLGUISTA PODA')
  assert.equal(M.nomeCurto('JOSÉ DA SILVA SANTOS'), 'JOSÉ DA SILVA')
})

test('confirmação: pendente → confirmada → alterada depois (precisa justificar)', () => {
  const { G, M } = novo()
  G.S.emps = trio().slice(0, 2)
  M.resetCFS()
  const k = 'Bacabal · BAC-01'
  assert.equal(M.cfEstado(k).s, 'p')
  G.S.tp[M.cfKey(k)] = M.cfNovo(k)
  assert.equal(M.cfEstado(k).s, 'c')
  assert.equal(G.S.tp[M.cfKey(k)].em.length, 10)
  // altera um dia da escala depois de confirmar
  const d = M.dn('2026-12-22')
  G.S.aj['1'] = { [M.ds(d)]: { c: 'FER', t: 1 } }
  M.gsigNovo()
  M.resetCFS()
  assert.equal(M.cfEstado(k).s, 'x')
  const alt = M.cfDiff(k, G.S.tp[M.cfKey(k)].snap)
  assert.deepEqual(alt.map(a => [a[0], a[1], a[3]]), [['1', '2026-12-22', 'FER']])
})

test('confirmação: a troca de folga não desconfirma a equipe; mexer no dia depois, sim', () => {
  const { G, M } = novo()
  G.S.emps = trio().slice(0, 2)
  G.S.aj['1'] = { '2026-12-22': { c: 'T', hq: 'adm', t: 1 } }
  M.gsigNovo()
  M.resetCFS()
  const k = 'Bacabal · BAC-01'
  G.S.tp[M.cfKey(k)] = M.cfNovo(k)
  G.S.aj['1'] = {
    '2026-12-20': { c: 'T', t: 9, tf: 9, par: '2026-12-22' },
    '2026-12-22': { c: 'F', t: 9, tf: 9, par: '2026-12-20', ant: { c: 'T', hq: 'adm' } }
  }
  M.gsigNovo()
  M.resetCFS()
  assert.equal(M.cfEstado(k).s, 'c')
  const o = M.evalEmp(G.S.emps[0], '2026-12')
  assert.deepEqual([o.codes[M.dn('2026-12-20')], o.codes[M.dn('2026-12-22')]], ['T', 'F'])
  // a gravação da Escala junta os campos: o 't' novo é que diz que mexeram no dia depois
  G.S.aj['1']['2026-12-22'] = { c: 'FER', t: 10, tf: 9, ant: { c: 'T' } }
  M.gsigNovo()
  M.resetCFS()
  assert.equal(M.cfEstado(k).s, 'x')
})

test('confirmação: a chave vale por mês e por período escolhido', () => {
  const { G, M } = novo()
  assert.equal(M.cfKey('X'), 'cf|2026-12|X')
  G.PER = { ini: '2026-12-20', fim: '2026-12-25' }
  assert.equal(M.cfKey('X'), 'cf|2026-12@2026-12-20..2026-12-25|X')
})

test('confirmação: refazer sem mudar nada registra “desfeita e refeita”', () => {
  const { G, M } = novo()
  G.S.emps = trio().slice(0, 1)
  M.resetCFS()
  const k = 'Bacabal · BAC-01'
  const r = M.cfNovo(k)
  assert.deepEqual(M.cfDiff(k, r.snap, '2026-12-20').map(a => a[3]), ['confirmação desfeita e refeita, sem alteração nos dias'])
  assert.deepEqual(M.cfDiff(k, r.snap).map(a => a[3]), ['horário, ciclo ou início da equipe alterado'])
  assert.equal(M.cfDiff(k, null), null)
})

test('sobreaviso: lê as datas guardadas e junta em faixas', () => {
  const { G, M } = novo()
  G.S.tp['sob|100|2026-12-20'] = { em: 'x' }
  G.S.tp['sob|100|2026-12-21'] = { em: 'x' }
  G.S.tp['sob|100|2026-12-25'] = { em: 'x' }
  const m = M.sobBuild()
  M.setSOB(m)
  assert.equal(M.sobHas('0100', '2026-12-21'), true)
  assert.equal(M.sobHas('100', '2026-12-22'), false)
  assert.deepEqual(M.sbFaixas(m.get('100')), [{ ini: '2026-12-20', fim: '2026-12-21' }, { ini: '2026-12-25', fim: '2026-12-25' }])
})

test('definir folga: mínimo de 2 repousos por semana e no período', () => {
  const { G, M } = novo()
  const R = M.rng('2026-12')
  assert.equal(M.fgStat('9', R).min, Math.ceil((2 * 16) / 7))
  for (const s of ['2026-12-18', '2026-12-19', '2026-12-20', '2026-12-26', '2026-12-27']) G.S.aj['9'] = Object.assign(G.S.aj['9'] || {}, { [s]: { c: 'F' } })
  const st = M.fgStat('9', R)
  assert.equal(st.rep, 5)
  assert.equal(st.ok, true) // 16/12..31/12: semanas completas 21–27 têm 2; 14–20 começa antes do período
})

test('conferência: falta, atraso e trabalho na folga contra as batidas', () => {
  const { G, M } = novo()
  const e = emp({ h1: '08:00', h2: '12:00', h3: '14:00', h4: '18:00' })
  G.S.emps = [e]
  const seg = M.dn('2026-12-21') // segunda: trabalho
  assert.equal(M.previsto(e, seg), 'T')
  assert.equal(M.cpDia(e, seg, [])[0].k, 'falta')
  const at = M.cpDia(e, seg, [M.mins('08:30'), M.mins('12:00'), M.mins('14:00'), M.mins('18:00')])
  assert.equal(at[0].k, 'atraso')
  assert.deepEqual(M.cpDia(e, seg, [M.mins('08:05'), M.mins('12:00'), M.mins('14:00'), M.mins('18:00')]), [])
  const dom = M.dn('2026-12-20')
  assert.equal(M.cpDia(e, dom, [M.mins('08:00'), M.mins('12:00')])[0].k, 'folga')
})

test('exportação: Excel sai como zip e o relatório de justificativas avisa quando não há nenhuma', async () => {
  const { criarExporta } = await import('../src/utils/jornada/exporta.js')
  const { G, M } = novo()
  G.S.emps = [emp(), emp({ mat: '101', nome: 'CICLANO' })]
  const EV = G.S.emps.map(e => M.evalEmp(e, G.mes))
  const avisos = []
  const ex = criarExporta(G, M, EV, t => avisos.push(t))
  const blob = ex.xlsxMes()
  const bytes = new Uint8Array(await blob.arrayBuffer())
  assert.equal(String.fromCharCode(bytes[0], bytes[1]), 'PK')
  const texto = new TextDecoder().decode(bytes)
  assert.ok(texto.includes('xl/worksheets/sheet1.xml') && texto.includes('CICLANO') && texto.includes('Confirmação'))
  ex.relatorioJust()
  assert.match(avisos[0], /Nenhuma justificativa/)
})

test('folguista: marcar T sem exibir horário', () => {
  const { G, M } = novo()
  const e = emp({ equipe: 'Folguista' })
  G.S.emps = [e]
  const dom = M.dn('2026-12-27')
  const com = M.ajVal(e, dom, 'T#' + M.HQL().find(q => !q.tu).id, null)
  G.S.aj = { 100: { '2026-12-27': com } }
  assert.ok(M.turDia(e, dom, 'T'))
  const sem = M.ajVal(e, dom, 'T#-', com)
  assert.deepEqual([sem.c, sem.hq, sem.h, sem.tu], ['T', undefined, undefined, undefined])
  G.S.aj = { 100: { '2026-12-27': sem } }
  // a gravação de um dia junta com o que havia no banco: o horário antigo vai como null para sair de lá
  assert.deepEqual(M.ajEnvia(sem), { c: null, t: null, st: null, tf: null, par: null, ant: null, antes: null, tu: null, hq: null, hn: null, h: null, sx: null, sh: null, ...sem })
  assert.equal(M.ajEnvia(com).hq, com.hq)
  assert.equal(M.ajEnvia(null), null)
  assert.equal(M.turDia(e, dom, 'T'), null)
  assert.equal(M.horDia(e, dom).ent, M.hor(e).ent) // vale o horário do cadastro
  assert.equal(M.ajVal(e, M.dn('2026-12-21'), 'T#-', null), null) // já é trabalho no ciclo
  // folguista de plantão: o turno do dia continua valendo nas contas, só não aparece
  const p = emp({ equipe: 'Folguista', ciclo: 'PL16-4x2', off: 0 })
  G.S.emps = [p]
  const tarde = M.dn('2026-12-16')
  const v = M.ajVal(p, tarde, 'T#-', { em: true, c: 'F' })
  assert.deepEqual([v.c, v.sh, v.em], ['T', true, true])
  G.S.aj = { 100: { '2026-12-16': v } }
  assert.equal(M.turDia(p, tarde, 'T'), null)
  assert.equal(M.horDia(p, tarde).ent, 15 * 60)
})

test('sobreaviso trabalhado: sinaliza o dia sem mudar nenhuma conta', () => {
  const { G, M } = novo()
  const e = emp({ equipe: 'Folguista' })
  G.S.emps = [e]
  const seg = M.dn('2026-12-21')
  const dom = M.dn('2026-12-27')
  M.gsigNovo()
  const antes = M.evalEmp(e, '2026-12')
  const sig = M.cfSig(M.gk(e))
  const v = M.ajVal(e, seg, 'ST', null)
  assert.deepEqual(v, { st: true }) // já trabalha: só o sinal
  assert.equal(M.perguntaT(e, seg, 'ST'), false)
  assert.equal(M.perguntaT(e, dom, 'ST'), true)
  G.S.aj = { 100: { '2026-12-21': v } }
  M.gsigNovo()
  M.resetCFS()
  const depois = M.evalEmp(e, '2026-12')
  assert.deepEqual(depois.codes, antes.codes)
  assert.deepEqual([depois.trab, depois.rep, depois.al.length], [antes.trab, antes.rep, antes.al.length])
  assert.equal(M.cfSig(M.gk(e)), sig) // não pede para confirmar a escala de novo
  assert.equal(M.codVis(e, seg, 'T'), 'ST')
  assert.equal(M.codVis(e, seg, 'FER'), 'FER')
  assert.equal(M.tiraST(v), null)
  // dia com horário escolhido: o horário fica, e sai só o sinal
  const h = M.ajVal(e, seg, 'T#' + M.HQL().find(q => !q.tu).id, null)
  const hs = M.ajVal(e, seg, 'ST', h)
  assert.deepEqual(hs, { ...h, st: true })
  assert.deepEqual(M.tiraST(hs), h)
  // em dia de folga vira trabalho com o sinal
  const f = M.ajVal(e, dom, 'ST#-', { c: 'F' })
  assert.deepEqual([f.c, f.st], ['T', true])
  assert.equal(M.ajEnvia(v).c, null) // a gravação de um dia apaga o código antigo
  assert.equal(M.ajVal(e, seg, 'T', v), null) // voltar para T tira o sinal
})

test('turno fixo do 12x36: dia ou noite na pessoa, com o dia marcado vencendo', () => {
  const { G, M } = novo()
  const v = { ...emp({ ciclo: '12x36' }) }
  M.hqAplica(v, M.HQL().find(q => q.id === 'vigia'))
  const seg = M.dn('2026-12-14')
  assert.equal(M.turDia(v, seg, 'T'), null) // sem turno definido continua T, no horário de dia
  assert.equal(M.horDia(v, seg).ent, 7 * 60)
  const n = M.turFixa({ ...v }, 'B')
  assert.deepEqual([M.turDia(n, seg, 'T').txt, M.turDia(n, seg, 'T').m], ['19:00–07:00', 'noite'])
  assert.deepEqual([M.horDia(n, seg).ent, M.horDia(n, seg).pm], [19 * 60, 720])
  assert.equal(M.turDia(n, seg + 1, 'F'), null)
  assert.match(M.horPdf(n), /Noite 19:00–07:00/)
  assert.equal(M.ajVal(n, seg, 'T@B', null), null) // já é o turno dela
  const a = M.ajVal(n, seg, 'T@A', null)
  assert.equal(a.tu, 'A')
  G.S.aj = { 100: { '2026-12-14': a } }
  assert.equal(M.horDia(n, seg).ent, 7 * 60)
  assert.notEqual(M.sigCopia(n), M.sigCopia(v)) // as outras telas recebem a mudança
  assert.equal(M.turFixa({ ...n }, '').tu, undefined)
  assert.equal(M.turFixa({ ...emp() }, 'B').tu, undefined) // fora do 12x36 não vale
})

test('montaEmp: o turno gravado na pessoa vale também para o 12x36 dado pelo regime', () => {
  const { G, M } = novo()
  const c = { chapa: '0200', nome: 'BELTRANO', base: 'BCB', equipe: 'E1', funcao: 'AUXILIAR', tipo_equipe: 'CONSTRUÇÃO', tipo: 'CONSTRUÇÃO', ativo: true }
  G.CAD = new Map([['200', c]])
  G.S.tp = { 'rg|200': { c: '12x36', ini: '2026-12-16' }, 'tv|200': { tu: 'B' } }
  const e = M.montaEmp(c)
  assert.equal(e.tu, 'B')
  assert.equal(M.horDia(e, M.dn('2026-12-16')).ent, 19 * 60)
  delete G.S.tp['tv|200']
  assert.equal(M.montaEmp(c, e).tu, undefined)
  G.S.tp = { 'tv|200': { tu: 'B' } }
  assert.equal(M.montaEmp(c, e).tu, undefined) // voltou ao ciclo da equipe
})

test('plantão: 9 folgas no mês inteiro de 30/31 dias, 8 em fevereiro, e proporcional no mês incompleto', () => {
  const { G, M } = novo()
  for (const ciclo of ['PL16-4x2', 'PL8-2x1', '5x2-SD']) {
    const e = emp({ ciclo, off: 0 })
    G.S.emps = [e]
    M.gsigNovo()
    assert.deepEqual(['2027-01', '2027-02', '2027-03'].map(mes => M.evalEmp(e, mes).min), [9, 8, 9], ciclo)
  }
  const p = emp({ ciclo: 'PL8-2x1', off: 0 })
  G.S.emps = [p]
  M.gsigNovo()
  assert.equal(M.evalEmp(p, '2026-12').minP, 4) // 16 a 31/12: 4,57 arredonda para baixo no plantão
})

test('plantões: nomes novos, tarde das 13h às 23h e quadro salvo antes da mudança', () => {
  const { M, G } = novo()
  const ant = G.S.tp.hq
  const nomes = () => M.HQL().filter(q => /^gstc_(8|16)h/.test(q.id)).map(q => q.nome)
  delete G.S.tp.hq
  assert.deepEqual(nomes(), ['PLANTÃO 8H (MANHÃ)', 'PLANTÃO 8H (TARDE)', 'PLANTÃO 16H'])
  const velho = [
    { id: 'gstc_16h', nome: 'GSTC 16 HORAS (PLANTÃO)', k: 'c', tu: true, h: ['07:00', '15:00', '15:00', '23:00'] },
    { id: 'gstc_8h', nome: 'MEU NOME', k: 'c', h: ['08:00', '12:00', '14:00', '18:00'] },
    { id: 'x', nome: 'OUTRO', k: 's', h: ['08:00', '12:00', '14:00', '18:00'] }
  ]
  G.S.tp.hq = { L: velho }
  assert.deepEqual(M.HQL().map(q => q.nome), ['PLANTÃO 16H', 'MEU NOME', 'PLANTÃO 8H (TARDE)', 'OUTRO'])
  assert.deepEqual(M.HQL()[2].h, ['13:00', '17:00', '19:00', '23:00'])
  assert.equal(M.hqNome(M.HQL()[0], 'B'), 'PLANTÃO 16H (TARDE)')
  // quem salvou depois da mudança manda: nada volta
  G.S.tp.hq = { L: velho, v: M.HQV }
  assert.equal(M.HQL().length, 3)
  if (ant) G.S.tp.hq = ant
  else delete G.S.tp.hq
})

// ---- caixa do nome: dias de trabalho e horário ----
const caixa = tp => {
  const { G, M } = novo()
  const c = { chapa: '0200', nome: 'BELTRANO', base: 'BCB', equipe: 'E1', funcao: 'AUXILIAR', tipo: 'CONSTRUÇÃO', ativo: true }
  G.CAD = new Map([['200', c]])
  G.S.tp = tp || {}
  return { G, M, c, e: M.montaEmp(c) }
}
const nada = { dias: '', ini: '', hq: '', h: ['', '', '', ''], sx: '', tu: '' }

test('caixa do nome: outro horário vale sozinho, sem precisar escolher um ciclo', () => {
  const { G, M, c, e } = caixa()
  const s = { ...nada, hq: '*', h: ['09:00', '12:00', '13:00', '18:00'], sx: '17:00' }
  const antes = JSON.stringify(G.S.tp)
  const n = M.pesSimula(e, s)
  assert.equal(JSON.stringify(G.S.tp), antes) // a prévia não grava
  assert.deepEqual([n.ciclo, n.h1, n.h4, n.hsx], ['5x2-SD', '09:00', '18:00', '17:00'])
  assert.equal(M.pesHoras(n), '09:00 às 18:00, almoço 12:00 às 13:00, sexta até 17:00')
  const ch = M.pesChaves(s)
  assert.deepEqual([ch.rg, ch.tv], [null, null])
  G.S.tp = { 'hq|200': ch.hq }
  const g = M.montaEmp(c)
  assert.equal(g.h1, '09:00')
  assert.deepEqual(M.pesEstado(g), s) // reabre com o que foi gravado
})

test('caixa do nome: regime antigo com horas próprias abre e volta a gravar igual', () => {
  const { G, M, c, e } = caixa({ 'rg|200': { c: '5x2-SD', ini: '2026-12-16', h1: '08:00', h2: '12:00', h3: '14:00', h4: '18:30' } })
  const s = M.pesEstado(e)
  assert.deepEqual([s.dias, s.ini, s.hq, s.h[3]], ['5x2-SD', '2026-12-16', '*', '18:30'])
  const ch = M.pesChaves(s)
  G.S.tp = { 'hq|200': ch.hq, 'rg|200': { c: ch.rg.c, ini: ch.rg.ini } }
  const n = M.montaEmp(c)
  assert.deepEqual([n.ciclo, n.off, n.h1, n.h2, n.h3, n.h4, n.hsx], [e.ciclo, e.off, e.h1, e.h2, e.h3, e.h4, e.hsx])
})

test('caixa do nome: os dias em palavras seguem a folga de verdade', () => {
  const { M } = novo()
  const d = ini => M.pesDias({ ciclo: '5x2-SD', off: M.offIni('5x2-SD', ini) })
  assert.equal(d(''), 'Seg a sex, folga sáb e dom')
  assert.equal(d('2026-12-16'), 'Qua a dom, folga seg e ter') // equipe que começou numa quarta
  assert.equal(d('2026-12-19'), 'Sáb a qua, folga qui e sex')
  assert.equal(M.pesDias({ ciclo: 'DS-SEG', off: 0 }), 'Ter a sáb, folga dom e seg')
  assert.equal(M.pesDias({ ciclo: '12x36', off: 0 }), '12x36, um dia sim, outro não')
  assert.deepEqual(['', '5x2-SD', 'SS-ROD', '12x36', 'PL8-2x1'].map(M.pesInicio), ['', 'folga', 'semana', 'dia', 'dia'])
})

test('caixa do nome: 12x36 com turno e o caminho de volta ao padrão', () => {
  const { G, M, c, e } = caixa()
  const s = { ...nada, dias: '12x36', ini: '2026-12-16', tu: 'B' }
  const n = M.pesSimula(e, s)
  assert.equal(M.pesHoras(n), '19:00 às 07:00 (noite)')
  assert.equal(M.base(n, M.dn('2026-12-16')), 'T')
  assert.equal(M.base(n, M.dn('2026-12-17')), 'F')
  assert.deepEqual(M.pesChaves({ ...s, dias: '@vigia', ini: '' }), { hq: { q: 'vigia', h: null, sx: null }, rg: null, tv: { tu: 'B' } })
  assert.deepEqual(M.pesChaves(nada), { hq: null, rg: null, tv: null })
  assert.deepEqual(M.pesSimula(n, nada), M.montaEmp(c))
  assert.deepEqual(G.S.tp, {})
})

test('caixa do nome: a mudança vale da data em diante e os dias em branco já seguem a escala nova', () => {
  const { G, M, e } = caixa()
  const dias = (x, de, n) => Array.from({ length: n }, (_, i) => [M.base(x, M.dn(de) + i), M.horDia(x, M.dn(de) + i)])
  const s = { ...nada, dias: '5x2-SD', ini: '2026-12-16', hq: '*', h: ['09:00', '12:00', '13:00', '18:00'] }
  const novoJeito = M.pesSimula(e, s)
  G.S.emps = [e]
  const n = M.pesHist(e, novoJeito, '2027-02-01', ['2027-01-20', '2027-02-10'])
  assert.deepEqual(dias(n, '2026-12-16', 35), dias(e, '2026-12-16', 35)) // até 19/01 nada muda
  assert.deepEqual(dias(n, '2027-01-21', 11), dias(e, '2027-01-21', 11))
  assert.deepEqual(dias(n, '2027-01-20', 1), dias(novoJeito, '2027-01-20', 1)) // estava em branco
  assert.deepEqual(dias(n, '2027-02-01', 60), dias(novoJeito, '2027-02-01', 60))
  assert.deepEqual([M.noMes(n, '2027-01').h1, M.noMes(n, '2027-02').h1], [e.h1, '09:00'])
  // voltar ao que era apaga a mudança (o dia preenchido fica como foi preenchido); mudar de novo mais à frente guarda as duas
  assert.equal(M.pesHist(M.pesHist(e, novoJeito, '2027-02-01', []), e, '2027-02-01', []).hist, undefined)
  assert.equal(M.noDia(M.pesHist(n, e, '2027-02-01', []), M.dn('2027-01-20')).h1, '09:00')
  const outra = M.pesHist(n, { ...novoJeito, h1: '10:00' }, '2027-04-01', [])
  assert.deepEqual(outra.hist.map(v => [v.ate, v.st.h1]), [['2027-01-31', e.h1], ['2027-03-31', '09:00']])
  assert.deepEqual(['2027-01-31', '2027-02-01', '2027-04-01'].map(d => M.noDia(outra, M.dn(d)).h1), [e.h1, '09:00', '10:00'])
  // mudança antes da última: a de abril deixa de existir
  assert.deepEqual(M.pesHist(outra, novoJeito, '2027-03-01', []).hist.map(v => v.ate), ['2027-01-31'])
})

test('caixa do nome: dia em branco já preenchido não muda quando a pessoa troca de escala outra vez', () => {
  const { G, M, e } = caixa()
  G.S.emps = [e]
  const jan = Array.from({ length: 31 }, (_, i) => M.ds(M.dn('2027-01-01') + i))
  const h1 = (x, d) => M.noDia(x, M.dn(d)).h1
  const nove = M.pesHist(e, { ...e, h1: '09:00' }, '2027-02-01', jan) // janeiro limpo e redefinido
  assert.ok(jan.every(d => h1(nove, d) === '09:00'))
  assert.equal(h1(nove, '2026-12-31'), e.h1)
  const dez = M.pesHist(nove, { ...nove, h1: '10:00' }, '2027-02-01', [])
  assert.ok(jan.every(d => h1(dez, d) === '09:00'))
  assert.deepEqual([h1(dez, '2026-12-31'), h1(dez, '2027-02-01')], [e.h1, '10:00'])
  // janeiro limpo de novo: recebe a mais nova, e dezembro continua como era
  const onze = M.pesHist(dez, { ...dez, h1: '11:00' }, '2027-02-01', jan)
  assert.ok(jan.every(d => h1(onze, d) === '11:00'))
  assert.equal(h1(onze, '2026-12-31'), e.h1)
  const doze = M.pesHist(dez, { ...dez, h1: '12:00' }, '2027-04-01', [])
  assert.deepEqual(['2026-12-31', '2027-01-10', '2027-03-31', '2027-04-01'].map(d => h1(doze, d)), [e.h1, '09:00', '10:00', '12:00'])
})

test('caixa do nome: mudança de fevereiro não pede nova confirmação de janeiro', () => {
  const { G, M, e } = caixa()
  const muda = desde => M.pesHist(e, { ...e, h1: '09:00' }, desde, [])
  const sig = (x, mes) => {
    G.mes = mes
    G.S.emps = [x]
    M.resetCFS()
    return M.cfSig(M.gk(x))
  }
  assert.equal(sig(muda('2027-02-01'), '2027-01'), sig(e, '2027-01'))
  assert.notEqual(sig(muda('2027-02-01'), '2027-02'), sig(e, '2027-02'))
  assert.notEqual(sig(muda('2027-02-15'), '2027-02'), sig(e, '2027-02'))
  assert.equal(M.pesDesde(), M.addM(M.HOJE.slice(0, 7) + '-01', 1)) // sugere o mês seguinte
})

test('caixa do nome: a mudança também pode começar em dezembro ou janeiro', () => {
  const { M, e } = caixa()
  const h1 = (x, d) => M.noDia(x, M.dn(d)).h1
  const jan = M.pesHist(e, { ...e, h1: '09:00' }, '2027-01-10', [])
  assert.deepEqual(['2027-01-09', '2027-01-10', '2027-02-01'].map(d => h1(jan, d)), [e.h1, '09:00', '09:00'])
  // desde o primeiro dia da escala, vale para tudo
  const tudo = M.pesHist(e, { ...e, h1: '09:00' }, M.VIG, [])
  assert.deepEqual([M.VIG, '2027-01-01', '2027-06-01'].map(d => h1(tudo, d)), ['09:00', '09:00', '09:00'])
  // começando antes de uma mudança já marcada para fevereiro, a de fevereiro sai e vale a nova
  const fev = M.pesHist(e, { ...e, h1: '08:00' }, '2027-02-01', [])
  const antes = M.pesHist(fev, { ...fev, h1: '09:00' }, '2027-01-10', [])
  assert.deepEqual(['2027-01-09', '2027-01-10', '2027-02-01'].map(d => h1(antes, d)), [e.h1, '09:00', '09:00'])
})
