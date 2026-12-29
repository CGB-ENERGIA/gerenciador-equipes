// Estado e gravações da Escala (Jornada). O cálculo vem de utils/jornada/motor.js (testado); aqui ficam
// o carregamento das coleções, a fila de gravação, os filtros e as ações que mudam a escala.
// Os dados ficam em objetos comuns (como no motor) e a tela é redesenhada por `tick` a cada mudança.
import { computed, markRaw, ref, shallowRef } from 'vue'
import { criarMotor } from '../utils/jornada/motor.js'
import { criarBanco, lerCadastro } from '../utils/jornada/banco.js'

const FILTROS_VAZIOS = () => ({
  base: [], setor: [], ger: [], coord: [], sup: [], func: [], tipo: [], eq: [], conf: '', busca: '', soAl: false
})

export function criarJornada(opcoes = {}) {
  const X = {
    S: { emps: [], cic: [], fer: [], aus: {}, aj: {}, pt: {}, bh: {}, tp: {} },
    mes: '', PER: null, PERUI: null, NH: 0,
    f: FILTROS_VAZIOS(),
    CAD: null, SEMV: [], EMPS_BD: null, TP_OK: false, CIC_OK: false, AJ_OK: false, faltantesGravados: false,
    db: null, gravaLote: null
  }
  const M = criarMotor(X)
  markRaw(X)
  X.S.cic = M.DEFC.map(c => ({ ...c }))
  X.NH = M.dn(M.HOJE)
  X.mes = M.HOJE.slice(0, 7) < '2026-12' ? '2026-12' : M.HOJE.slice(0, 7) > '2028-01' ? '2028-01' : M.HOJE.slice(0, 7)

  // ---- o que a tela observa ----
  const tick = ref(0)
  const EV = shallowRef([])
  const VIS = shallowRef([]) // quem aparece na grade: as mudanças de grupo valem só para estes
  const E = shallowRef([])
  const aviso = ref('')
  const cadErro = ref('')
  const pendentes = ref(0)
  const carregou = ref(false)
  const mes = ref(X.mes)
  const per = ref(null) // { ini, fim } do período escolhido (ou o do mês completo na tela)
  const dataRef = ref(M.HOJE)
  const so = opcoes.so || ''
  // janela aberta por cima da tela (dia, equipe, pessoa, alerta, justificativa...): { tipo, ... }
  const popup = shallowRef(null)
  const abrirPop = p => {
    popup.value = p
  }
  const fecharPop = () => {
    popup.value = null
  }

  // ---- gravação: fila por caminho, avisa enquanto há algo a caminho ----
  const Q = {}
  let banco = null
  const banner = t => {
    aviso.value = t
  }
  const pend = d => {
    pendentes.value += d
    opcoes.aoPendente?.(pendentes.value)
  }
  const w = (path, fn) => {
    pend(1)
    return (Q[path] = (Q[path] || Promise.resolve())
      .then(fn)
      .catch(err => {
        const c = err && err.code
        banner(
          c === 'invalid_argument'
            ? 'Você tem acesso só de leitura: a alteração não foi salva.'
            : c === 'quota_exceeded'
              ? 'Limite de armazenamento atingido. Exclua registros antigos.'
              : 'Não foi possível salvar agora. Tente de novo.'
        )
      })
      .finally(() => pend(-1)))
  }
  const up = async (path, data) => {
    if (!X.db) return
    const r = X.db.doc(path)
    try {
      await r.update(data)
    } catch (e) {
      if (e && e.code === 'invalid_argument') await r.set(data)
      else throw e
    }
  }

  // ---- desenhar de novo ----
  let EU_NOME = null
  async function nomeUsuario() {
    if (EU_NOME) return EU_NOME
    try {
      const r = await fetch('/api/eu', { cache: 'no-store' })
      if (r.ok) {
        const d = await r.json()
        EU_NOME = d.nome || d.usuario || ''
      }
    } catch {
      /* sem nome: usa o padrão */
    }
    return EU_NOME || 'Usuário'
  }
  function render() {
    X.mes = mes.value
    M.resetCFS()
    M.setSOB(M.sobBuild())
    M.syncCad()
    M.gsigNovo()
    E.value = M.filtered()
    EV.value = E.value.map(e => M.evalEmp(e, X.mes))
    VIS.value = M.naTela(EV.value)
    tick.value++
  }

  // ---- período (De / Até) ----
  const perLim = () => {
    const [y, m] = X.mes.split('-').map(Number)
    return [Math.max(Date.UTC(y, m - 2, 1) / 864e5, M.dn(M.VIG)), Math.min(Date.UTC(y, m + 1, 0) / 864e5, M.dn(M.FIM))]
  }
  function periodo() {
    const [a, b] = perLim()
    return { min: M.ds(a), max: M.ds(b), de: X.PER ? X.PER.ini : X.PERUI ? X.PERUI.i : '', ate: X.PER ? X.PER.fim : X.PERUI ? X.PERUI.f : '' }
  }
  function perSet(i, f) {
    const [y, m] = X.mes.split('-').map(Number)
    const ma = M.ds(Math.max(Date.UTC(y, m - 1, 1) / 864e5, M.dn(M.VIG)))
    const mb = M.ds(Math.min(Date.UTC(y, m, 0) / 864e5, M.dn(M.FIM)))
    const [la, lb] = perLim()
    const a = M.ds(la)
    const b = M.ds(lb)
    X.PERUI = null
    if (!i && !f) X.PER = null
    else {
      i = i || ma
      f = f || mb
      if (i < a) i = a
      if (i > b) i = b
      if (f > b) f = b
      if (f < a) f = a
      if (f < i) f = i
      X.PER = i === ma && f === mb ? null : { ini: i, fim: f }
      if (!X.PER) X.PERUI = { i, f }
    }
    per.value = X.PER
    render()
  }
  function mesCompleto() {
    X.PER = null
    X.PERUI = null
    per.value = null
    render()
  }
  function trocaMes(v) {
    mes.value = v
    X.mes = v
    X.PER = null
    X.PERUI = null
    per.value = null
    render()
  }
  function dataReferencia(v) {
    dataRef.value = v || M.HOJE
    X.NH = M.dn(v || M.HOJE)
    render()
  }

  // ---- gravações da escala ----
  const AJQ = new Set()
  let ajTm = null
  function ajGrava() {
    if (!X.db || !AJQ.size) return
    const L = [...AJQ].map(mat => {
      const m = {}
      for (const [k, v] of Object.entries(X.S.aj[mat] || {})) if (v) m[k] = v
      return { id: String(mat), data: { m } }
    })
    AJQ.clear()
    for (let i = 0; i < L.length; i += 150) {
      const p = L.slice(i, i + 150)
      w('aj/lote', () => X.db.lote('aj', p))
    }
  }
  function ajFila(mat) {
    AJQ.add(mat)
    clearTimeout(ajTm)
    ajTm = setTimeout(ajGrava, 60)
  }
  function ajLote(mats, s, fn) {
    for (const m of mats) {
      const v = fn(m)
      ;(X.S.aj[m] = X.S.aj[m] || {})[s] = v
      ajFila(m)
    }
    render()
  }
  function saveAj(mat, s, v) {
    ;(X.S.aj[mat] = X.S.aj[mat] || {})[s] = v
    render()
    w('aj/' + mat, () => up('aj/' + mat, { m: { [s]: M.ajEnvia(v) } }))
  }
  // auto = a tela regravando sozinha o que mudou no cadastro: o servidor salva só quem a conta pode editar, sem aviso na tela
  const gravaLote = async (L, auto = false) => {
    if (!X.db || !L.length) return
    const docs = L.map(e => ({ id: M.sid(e.mat), data: e }))
    await w('emps/lote', () => (auto ? X.db.lote('emps', docs, true).catch(() => {}) : X.db.lote('emps', docs)))
  }
  X.gravaLote = gravaLote
  function saveLocal(e) {
    const i = X.S.emps.findIndex(x => x.mat === e.mat)
    if (i >= 0) X.S.emps[i] = e
    else X.S.emps.push(e)
  }
  function saveEmp(e) {
    e.man = true
    e.equipe = String(e.equipe || '').toUpperCase()
    saveLocal(e)
    if (X.db) w('emps/' + e.mat, () => X.db.doc('emps/' + M.sid(e.mat)).set(e))
  }
  function delEmp(m) {
    X.S.emps = X.S.emps.filter(e => e.mat !== m)
    if (X.db) w('emps/' + m, () => X.db.doc('emps/' + M.sid(m)).delete())
  }
  function saveCic(c) {
    const i = X.S.cic.findIndex(x => x.id === c.id)
    if (i >= 0) X.S.cic[i] = c
    else X.S.cic.push(c)
    render()
    if (X.db) w('cic/' + c.id, () => X.db.doc('cic/' + c.id).set(c))
  }
  function gravaCic(id, padrao) {
    if (!X.db) return
    w('cic/' + id, () => (padrao ? X.db.doc('cic/' + id).set({ id, excl: true }) : X.db.doc('cic/' + id).delete()))
  }
  // grava chaves de tp/cfg (confirmação, início da equipe, horário, regime, folga, sobreaviso...)
  function gravaTp(nome, o) {
    if (X.db) w(nome, () => up('tp/cfg', { t: o }))
  }
  function cfSalva(k, v) {
    const key = M.cfKey(k)
    X.S.tp[key] = v
    gravaTp('tp/cf/' + key, { [key]: v })
  }

  // ---- confirmação da escala (com justificativa na reconfirmação) ----
  const JUS_MIN = 10
  function confirmarEquipe(k) {
    const r = X.S.tp[M.cfKey(k)]
    const st = M.cfEstado(k).s
    if (st === 'c') {
      cfSalva(k, { ...r, sig: '', des: M.HOJE }) // desfazer guarda o histórico: confirmar de novo pede justificativa
      render()
      return 'desfeita'
    }
    if (r) return 'justificar'
    cfSalva(k, M.cfNovo(k))
    render()
    return 'confirmada'
  }
  async function reconfirmar(k, texto) {
    const r = X.S.tp[M.cfKey(k)] || {}
    const txt = String(texto || '').trim()
    if (txt.length < JUS_MIN) return false
    const alt = M.cfDiff(k, r.snap, r.des)
    const por = await nomeUsuario()
    const jus = [...(r.jus || []), { em: M.HOJE, t: Date.now(), por, txt, alt: (alt || []).slice(0, 500), sf: !r.snap }]
    cfSalva(k, { ...M.cfNovo(k), jus })
    render()
    return true
  }
  function confirmarVarias(chaves) {
    const o = {}
    let n = 0
    let j = 0
    for (const k of chaves) {
      if (M.cfEstado(k).s === 'c') continue
      if (X.S.tp[M.cfKey(k)]) {
        j++
        continue
      }
      const key = M.cfKey(k)
      const v = M.cfNovo(k)
      X.S.tp[key] = v
      o[key] = v
      n++
    }
    if (n) gravaTp('tp/cf', o)
    render()
    return { n, j }
  }

  // ---- início da equipe, horário, regime, folga e sobreaviso ----
  async function eqGrava(chaves, ini) {
    if (!X.CAD) return 0
    const o = {}
    for (const k0 of chaves) {
      const k = 'ini|' + k0
      const v = { ini: ini || '' }
      X.S.tp[k] = v
      o[k] = v
    }
    if (!Object.keys(o).length) return 0
    await w('tp/ini', () => up('tp/cfg', { t: o }))
    const L = []
    for (const e of X.S.emps) {
      const c = X.CAD.get(M.chp(e.mat))
      if (c && o['ini|' + M.grupoDe(c)]) {
        const n = M.montaEmp(c, e)
        L.push(n)
        saveLocal(n)
      }
    }
    // equipe deixada em branco ("Limpar escala") + início informado: tira o branco do mês para o ciclo preencher sozinho
    if (ini) {
      const R = M.rng(X.mes)
      for (const n of L) {
        const A = X.S.aj[n.mat] || {}
        let t = 0
        for (let d = R.ma; d <= R.mb; d++) {
          const s0 = M.ds(d)
          const x = A[s0]
          if (x && x.c === 'BR') {
            A[s0] = x.em ? { em: true } : null
            t++
          }
        }
        if (t) ajFila(n.mat)
      }
    }
    await gravaLote(L)
    render()
    return L.length
  }
  // dias de trabalho e horário das pessoas, de uma vez só. itens: [{ e, s, dias }]: s = estado de M.pesEstado (null = não mudou),
  // que passa a valer em 'desde'; dias = datas em branco que passam a seguir a escala. O que valia antes fica em hist
  async function pesGrava(itens, desde) {
    const o = {}
    const nb = []
    for (const { e, s: novo, dias = [] } of itens) {
      const s = novo || M.pesEstado(e)
      const ch = M.pesChaves(s)
      const muda = !!novo && JSON.stringify(ch) !== JSON.stringify(M.pesChaves(M.pesEstado(e)))
      for (const d of dias) {
        const a = X.S.aj[e.mat]
        a[d] = a[d] && a[d].em ? { em: true } : null
      }
      if (dias.length) ajFila(e.mat)
      if (!muda) {
        if (e.hist && dias.length) {
          const n = M.pesHist(e, e, null, dias)
          saveLocal(n)
          nb.push(n)
        }
        continue
      }
      const c = X.CAD && X.CAD.get(M.chp(e.mat))
      const q = ch.hq && M.HQL().find(x => x.id === ch.hq.q)
      for (const x of M.CHAVES_PES) {
        const k = x + '|' + M.chp(e.mat)
        if (ch[x]) X.S.tp[k] = Object.fromEntries(Object.entries(ch[x]).filter(([, v]) => v != null))
        else if (X.S.tp[k]) delete X.S.tp[k]
        else continue
        o[k] = ch[x]
      }
      if (e.man || !c) {
        const n = { ...e }
        if (q) M.hqAplica(n, q)
        if (ch.rg) Object.assign(n, { ciclo: ch.rg.c, off: ch.rg.ini ? M.offIni(ch.rg.c, ch.rg.ini) : 0 })
        if (ch.hq && ch.hq.h) [n.h1, n.h2, n.h3, n.h4] = ch.hq.h
        saveEmp(M.pesHist(e, M.turFixa(n, s.tu), desde, dias))
      } else {
        const n = M.pesHist(e, M.montaEmp(c, e), desde, dias)
        saveLocal(n)
        nb.push(n)
      }
    }
    if (Object.keys(o).length) gravaTp('tp/pessoa', o)
    if (nb.length) await gravaLote(nb)
    render()
  }
  function setFora(chapas, v, motivo) {
    const o = {}
    for (const c of chapas) {
      const k = 'fora|' + M.chp(c)
      if (v) {
        X.S.tp[k] = { m: motivo || '' }
        o[k] = X.S.tp[k]
      } else {
        delete X.S.tp[k]
        o[k] = null
      }
    }
    if (!Object.keys(o).length) return
    gravaTp('tp/fora', o)
    render()
  }
  function fgSet(mat, n, on) {
    const s0 = M.ds(n)
    const a = X.S.aj[mat]?.[s0]
    const v = on ? { c: 'F', t: Date.now(), em: !!(a && a.em) } : a && a.em ? { em: true } : null
    ;(X.S.aj[mat] = X.S.aj[mat] || {})[s0] = v
    w('aj/' + mat, () => up('aj/' + mat, { m: { [s0]: v } }))
  }
  function sobSet(chapas, datas, on) {
    const o = {}
    for (const c of chapas)
      for (const d of datas) {
        const k = 'sob|' + M.chp(c) + '|' + d
        if (on) {
          X.S.tp[k] = { em: M.HOJE }
          o[k] = X.S.tp[k]
        } else {
          delete X.S.tp[k]
          o[k] = null
        }
      }
    if (!Object.keys(o).length) return
    gravaTp('tp/sob', o)
    render()
  }
  function hqSalva(L) {
    X.S.tp.hq = { L, v: M.HQV }
    gravaTp('tp/hq', { hq: { L, v: M.HQV } })
    render()
  }
  function limpaAj(Mem) {
    const R = M.rng(X.mes)
    let n = 0
    for (const e of Mem) {
      const m = {}
      for (let d = R.ma; d <= R.mb; d++) {
        const s0 = M.ds(d)
        const a = X.S.aj[e.mat]?.[s0]
        const v = { c: 'BR', em: !!(a && a.em) }
        ;(X.S.aj[e.mat] = X.S.aj[e.mat] || {})[s0] = v
        m[s0] = v
        n++
      }
      if (Object.keys(m).length) ajFila(e.mat)
    }
    render()
    return n
  }
  function ajBlocos(Mem, ini, fim, c) {
    for (const e of Mem) {
      for (let n = M.dn(ini); n <= M.dn(fim); n++) {
        const s = M.ds(n)
        const a = X.S.aj[e.mat]?.[s]
        if (c === 'ST' && M.perguntaT(e, n, c)) continue // o sinal vai só nos dias de trabalho
        const v = c === 'ST' ? M.ajVal(e, n, c, a) : c == null || c === M.base(e, n) ? (a && a.em ? { em: true } : null) : { c, t: Date.now(), em: !!(a && a.em) }
        ;(X.S.aj[e.mat] = X.S.aj[e.mat] || {})[s] = v
      }
      ajFila(e.mat)
    }
    render()
  }

  // ---- carregamento ----
  async function carregaCad() {
    try {
      const d = await lerCadastro()
      X.CAD = new Map(d.colab.map(c => [M.chp(c.chapa), c]))
      X.SEMV = d.semv || []
      cadErro.value = ''
      render()
    } catch (e) {
      X.CAD = null
      cadErro.value = 'Não foi possível ler o cadastro de colaboradores (' + (e.message || 'erro') + ').'
    }
  }
  async function conectar() {
    carregaCad()
    banco = criarBanco({ gravando: () => pendentes.value > 0 })
    X.db = banco.db
    const tm = setTimeout(() => banner('Ainda conectando à base de dados; os números podem estar incompletos.'), 10000)
    let n = 0
    const done = () => {
      if (++n >= 6) {
        clearTimeout(tm)
        if (aviso.value.startsWith('Ainda')) banner('')
        carregou.value = true
      }
    }
    const sub = (col, fn) => {
      let f = 0
      X.db.collection(col).onSnapshot(
        s => {
          fn(s.docs.map(d => ({ id: d.id, v: d.data() })), s.metadata.fromCache)
          if (!s.metadata.fromCache && !f++) done()
          render()
        },
        err => {
          done()
          banner('Falha ao ler ' + col + ': ' + ((err && (err.code || err.message)) || ''))
        }
      )
    }
    sub('emps', (L, cache) => {
      if (!cache) X.EMPS_BD = new Map(L.map(x => [M.chp((x.v && x.v.mat) || x.id), M.sigCopia(x.v)]))
      X.S.emps = L.map(x => x.v).filter(v => v && v.mat).map(v => ({ ...v, regime: 'CC', equipe: String(v.equipe || '').toUpperCase() }))
    })
    sub('tp', (L, cache) => {
      X.S.tp = L.find(x => x.id === 'cfg')?.v?.t || {}
      if (!cache) X.TP_OK = true
    })
    sub('cic', (L, cache) => {
      if (!cache) X.CIC_OK = true
      const v = L.map(x => x.v).filter(v => v && v.id && v.p && v.p.length >= 1 && v.p.length <= 56)
      const dos = new Set(v.map(c => c.id))
      const ex = new Set(L.map(x => x.v).filter(c => c && c.excl).map(c => c.id))
      X.S.cic = M.DEFC.filter(c => !dos.has(c.id) && !ex.has(c.id)).map(c => ({ ...c })).concat(v.filter(c => !c.excl))
    })
    sub('fer', L => {
      X.S.fer = L.map(x => x.v).filter(v => v && v.data).map(f => ({ ...f, base: f.base === 'Todas' ? f.base : M.baseDe({ base_nome: f.base }) }))
    })
    sub('aus', L => {
      const o = {}
      for (const x of L) {
        const v = x.v
        if (v && v.chapa) (o[M.chp(v.chapa)] || (o[M.chp(v.chapa)] = [])).push(v)
      }
      X.S.aus = o
    })
    sub('aj', (L, cache) => {
      if (!cache) X.AJ_OK = true // o lado do vigia 12x36 depende dos dias marcados: sem eles a cópia sairia trocada
      X.S.aj = {}
      for (const x of L) {
        const m = {}
        for (const [k, v] of Object.entries(x.v?.m || {})) if (v) m[k] = v
        X.S.aj[x.id] = m
      }
    })
    sub('bh', L => {
      X.S.bh = {}
      for (const x of L) {
        const o = {}
        for (const [k, v] of Object.entries(x.v?.items || {})) if (v && v.mat) o[k] = v
        X.S.bh[x.id] = o
      }
    })
    banco.iniciar()
  }
  function pausar() {
    banco?.pausar()
  }
  function reativar() {
    banco?.reativar()
    carregaCad()
  }
  function encerrar() {
    banco?.parar()
    clearTimeout(ajTm)
    ajGrava()
  }

  // ---- filtros ----
  const filtrosAtivos = computed(() => {
    tick.value // eslint-disable-line no-unused-expressions
    const f = X.f
    return ['base', 'setor', 'ger', 'coord', 'sup', 'func', 'tipo', 'eq'].reduce((n, k) => n + (f[k].length ? 1 : 0), 0) + (f.conf ? 1 : 0) + (f.busca ? 1 : 0) + (f.soAl ? 1 : 0)
  })
  const ID_FILTRO = { base: 'fBase', setor: 'fSetor', ger: 'fGer', coord: 'fCoord', sup: 'fSup', func: 'fFunc', tipo: 'fTipo', eq: 'fEq' }
  const EXTRAI = {
    fBase: e => e.base,
    fSetor: M.setorOf,
    fGer: e => e.ger || '',
    fCoord: M.respOf,
    fSup: e => (M.ehAdm(e) ? '' : e.sup),
    fFunc: e => e.funcao || '',
    fTipo: e => e.tpe,
    fEq: e => (M.ehAdm(e) ? '' : e.equipe)
  }
  // opções de cada filtro: só o que existe dado o resto dos filtros (como a lista cascata do original)
  function opcoesFiltro(campo) {
    tick.value // eslint-disable-line no-unused-expressions
    const id = ID_FILTRO[campo]
    const L = X.S.emps.filter(e => Object.entries(EXTRAI).every(([i, g]) => i === id || M.fOk(i, g(e))))
    const m = new Map()
    for (const e of L) {
      const v = EXTRAI[id](e)
      if (v) m.set(v, (m.get(v) || 0) + 1)
    }
    const ks = [...m.keys()].sort((a, b) =>
      id === 'fBase'
        ? (M.BASES.indexOf(a) < 0 ? 99 : M.BASES.indexOf(a)) - (M.BASES.indexOf(b) < 0 ? 99 : M.BASES.indexOf(b)) || a.localeCompare(b, 'pt')
        : a.localeCompare(b, 'pt')
    )
    const nomeC = id === 'fGer' || id === 'fCoord' || id === 'fSup'
    return [
      { v: '', t: id === 'fBase' || id === 'fEq' ? 'Todas' : 'Todos' },
      ...ks.map(k => ({ v: k, t: (id === 'fTipo' ? String(k).toUpperCase() : nomeC ? M.nomeCurto(k) : k) + ' (' + m.get(k) + ')' }))
    ]
  }
  function setFiltro(campo, valores) {
    X.f[campo] = valores
    // tira o que deixou de existir depois da mudança (mesma passada dupla do original)
    for (let volta = 0; volta < 2; volta++)
      for (const c of Object.keys(ID_FILTRO)) {
        const ok = new Set(opcoesFiltro(c).map(o => o.v))
        X.f[c] = X.f[c].filter(v => ok.has(v))
      }
    render()
  }
  function setSimples(campo, v) {
    X.f[campo] = v
    render()
  }
  function limparFiltros() {
    X.f = FILTROS_VAZIOS()
    render()
  }

  const viewModel = {
    X, M, so, popup, abrirPop, fecharPop, tick, EV, VIS, E, aviso, cadErro, pendentes, carregou, mes, per, dataRef,
    render, periodo, perSet, mesCompleto, trocaMes, dataReferencia,
    ajFila, ajLote, saveAj, saveEmp, delEmp, saveCic, gravaCic, saveLocal, gravaTp, cfSalva,
    confirmarEquipe, reconfirmar, confirmarVarias, JUS_MIN, eqGrava, pesGrava, setFora, fgSet, sobSet, hqSalva,
    limpaAj, ajBlocos, conectar, carregaCad, pausar, reativar, encerrar, nomeUsuario, banner,
    filtrosAtivos, opcoesFiltro, setFiltro, setSimples, limparFiltros
  }
  return viewModel
}
