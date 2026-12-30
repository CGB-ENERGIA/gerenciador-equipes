// Cálculos da análise de Horas Extras (sem DOM): filiação, recortes, diagnóstico, alertas e banco de horas.
// Porte fiel de frontend/public/modulos/horas-extras.html; o servidor entrega os totais por pessoa e aqui só se recorta e soma.
import { norm, dtD, fmt, N, pc, horas, hm, quadrados } from './formato.js'

export const LIM = { tol: 10, heDia: 120, reinc: 0.5, topShare: 0.6 }

/* ---------- cadastro / filiação ---------- */
export const SEM = {
  grupo: 'Sem cadastro',
  ger: '(sem cadastro)',
  base: '(sem cadastro)',
  setor: '(sem cadastro)',
  coord: '(sem cadastro)',
  sup: '(sem cadastro)',
  eq: '(sem cadastro)',
  teq: '(sem cadastro)',
  tf: '(sem cadastro)',
}

// nome padronizado da base (o mesmo das Premissas da planilha de controle)
export const BASE_ALIAS = {
  BCB: 'BACABAL',
  PDT: 'PRESIDENTE DUTRA',
  PDS: 'PEDREIRAS',
  'PRES DUTRA': 'PRESIDENTE DUTRA',
  STI: 'SANTA INES',
  ITM: 'ITAPECURU',
  BDC: 'BARRA DO CORDA',
}
export const baseOk = b => BASE_ALIAS[norm(b)] || b

export const V = v => {
  v = String(v ?? '').trim()
  return v || '—'
}

// nome na tela: os 2 primeiros nomes, pulando de, da, do, dos, das, e
const LIGA = new Set(['DE', 'DA', 'DO', 'DAS', 'DOS', 'E', 'DI', 'DU'])
export const nome2 = s => {
  s = String(s ?? '').trim()
  if (!s || /^[—(]/.test(s)) return s || '—'
  const p = s.split(/\s+/).filter(t => !LIGA.has(norm(t)))
  return (p.length ? p : s.split(/\s+/)).slice(0, 2).join(' ')
}

// resposta de /api/he-dados?tipo=cadastro -> Map chapa -> filiação
export const montarCad = linhas =>
  new Map(
    linhas.map(r => [
      r.chapa,
      {
        grupo: r.grupo || '—',
        baseOrig: V(r.base),
        base: baseOk(V(r.base)),
        setor: V(r.setor),
        ger: nome2(V(r.ger)),
        coord: nome2(V(r.coord)),
        sup: nome2(V(r.sup)),
        // nomes completos, para a exportação
        gerNome: V(r.ger),
        coordNome: V(r.coord),
        supNome: V(r.sup),
        eq: V(r.eq),
        teq: V(r.teq),
        tf: V(r.tf),
      },
    ]),
  )

export const infoDe = (cad, ch) => cad.get(ch) || SEM

/* ---------- filtros ---------- */
// definição dos filtros de filiação: [id, campo]
export const FIL = [
  ['f_ger', 'ger'],
  ['f_coord', 'coord'],
  ['f_sup', 'sup'],
  ['f_base', 'base'],
  ['f_setor', 'setor'],
  ['f_eq', 'eq'],
  ['f_teq', 'teq'],
  ['f_tf', 'tf'],
]
export const FNOME = {
  f_ger: 'Gerente',
  f_coord: 'Coordenador',
  f_sup: 'Supervisor / responsável',
  f_base: 'Base',
  f_setor: 'Setor',
  f_eq: 'Equipe',
  f_teq: 'Tipo de equipe',
  f_tf: 'Direto / Indireto',
}

// filtros com valor escolhido: [[campo, [valores]]]; sel = { f_base: [...] }
export const ativosDe = sel => FIL.map(([id, campo]) => [campo, sel[id] || []]).filter(x => x[1].length)

// dentro do mesmo filtro vale qualquer valor; entre filtros, todos
export const passa = (ci, fsel) => fsel.every(([campo, v]) => v.includes(ci[campo]))

export const casaBusca = (nome, chapa, texto) => {
  const q = norm(texto)
  const qs = String(texto || '').trim()
  return !q || norm(nome).includes(q) || String(chapa).includes(qs)
}

// valores possíveis de cada filtro, a partir dos colaboradores com batida
export function opcoesDosFiltros(colabs, cad) {
  const out = {}
  for (const [id, campo] of FIL) {
    out[id] = [...new Set(colabs.map(c => infoDe(cad, c[0])[campo]))].sort((a, b) => a.localeCompare(b, 'pt-BR'))
  }
  return out
}

// chapas que passam na busca e nos filtros; null quando não há restrição
export function chapasFiltradas(colabs, cad, texto, sel, ignorarCampo = null) {
  const q = norm(texto)
  const fsel = ativosDe(sel).filter(([c]) => c !== ignorarCampo)
  if (!q && !fsel.length) return null
  return colabs.filter(c => casaBusca(c[1], c[0], texto) && passa(infoDe(cad, c[0]), fsel)).map(c => c[0])
}

/* ---------- situação do dia ---------- */
// o que aconteceu no dia, em palavras (detalhe do colaborador e exportação da base); null = nada a dizer
export function situacaoDoDia(r) {
  const n = r.p.length
  const ht = r.ht
  if (r.fal < 0) return { texto: 'falta: nenhuma batida no dia', ruim: true }
  if (r.fora) return { texto: `${n} batidas: fora do indicador`, ruim: true }
  if (r.ader && r.desc_ > 0) return { texto: `jornada normal: ${fmt(r.desc_)} descartadas` }
  if (r.neg > 0) return { texto: `abaixo da base: ${fmt(r.neg)} a compensar`, ruim: true }
  if (r.ab > 0 && r.tot === 0) return { texto: `abonado: ${fmt(r.ab)}` }
  if (r.sem_j) return { texto: `sem jornada prevista: HE = HTRAB (${fmt(ht)})` }
  if (r.parc) return { texto: `jornada prevista parcial: saída medida contra ${fmt(r.parc)}` }
  return null
}

/* ---------- agregação ---------- */
// Escolher Entrada, Almoço ou Saída vale para a tela toda: o total de cada pessoa passa a ser só aquele período.
export function aplicarSel(V0, SEL) {
  if (!V0 || !SEL) return V0
  const k = SEL
  const z = o => ({ ...o, ent: k === 'ent' ? o.ent : 0, alm: k === 'alm' ? o.alm : 0, sai: k === 'sai' ? o.sai : 0, fal: 0 })
  const colabs = V0.colabs.map(c => ({ ...z(c), total: c[k], saldo: c[k] }))
  const T = { ...V0.T, ent: 0, alm: 0, sai: 0, fal: 0 }
  T[k] = V0.T[k]
  T.cols = T[k]
  T.total = T[k]
  T.diasHE = colabs.reduce((a, c) => a + (c[k] > 0 ? c.diasHE : 0), 0)
  const sem = new Map([...V0.sem].map(([d, w]) => [d, { ...z(w), tot: w[k] }]))
  const dow = V0.dow.map(w => ({ ...z(w), tot: w[k] }))
  const bases = new Map([...V0.bases].map(([b, x]) => [b, { ...z(x), total: x[k] }]))
  return { ...V0, colabs, T, sem, dow, bases }
}

// as quatro colunas do banco de horas do RM: gerada (horas a mais), compensada (faltas e atrasos) e o saldo de
// cada pessoa, que vai para positivo (a favor) ou negativo (devendo)
export function saldos(colabs) {
  const r = { gerada: 0, compensada: 0, positivo: 0, negativo: 0, nPositivo: 0, nNegativo: 0, saldo: 0 }
  for (const c of colabs) {
    const d = (c.ger || 0) - (c.comp || 0)
    r.gerada += c.ger || 0
    r.compensada += c.comp || 0
    if (d > 0) {
      r.positivo += d
      r.nPositivo++
    } else if (d < 0) {
      r.negativo -= d
      r.nNegativo++
    }
  }
  r.saldo = r.gerada - r.compensada
  return r
}

// dias com batida faltando em que o ponto apurou horas (contam no saldo, como no RM)
export const batidasFaltando = colabs => ({
  dias: colabs.reduce((a, c) => a + (c.impD || 0), 0),
  minutos: colabs.reduce((a, c) => a + (c.impM || 0), 0),
})

export const segunda = d => {
  const x = dtD(d)
  x.setDate(x.getDate() - ((x.getDay() + 6) % 7))
  return x.toISOString().slice(0, 10)
}

// recorta a resposta do servidor (por pessoa) às chapas escolhidas e soma por semana e dia da semana
export function recorte(r, conjunto) {
  const dentro = l => (conjunto ? l.filter(x => conjunto.has(x[0])) : l)
  const somar = linhas => {
    const M = new Map()
    for (const [, w, ent, alm, sai, tot, pos] of linhas) {
      let g = M.get(w)
      if (!g) M.set(w, (g = { w, ent: 0, alm: 0, sai: 0, tot: 0, pess: 0 }))
      g.ent += ent
      g.alm += alm
      g.sai += sai
      g.tot += tot
      g.pess += pos
    }
    return [...M.values()].sort((a, b) => (a.w < b.w ? -1 : a.w > b.w ? 1 : 0))
  }
  const sem = dentro(r.sem)
  const dow = dentro(r.dow)
  const porPessoa = l => l.filter(x => x[5] !== 0).map(x => [x[0], x[1], x[5]])
  return {
    colabs: conjunto ? r.colabs.filter(x => conjunto.has(x.chapa)) : r.colabs,
    sem: somar(sem),
    dow: somar(dow),
    cdow: porPessoa(dow),
    csem: porPessoa(sem),
  }
}

const porChapa = l => {
  const M = new Map()
  for (const [ch, k, v] of l || []) {
    let m = M.get(ch)
    if (!m) M.set(ch, (m = {}))
    m[k] = v
  }
  return M
}

/**
 * Monta a visão (VIEW0) da análise: tudo que a tela mostra, antes de escolher Entrada/Almoço/Saída.
 * tudo = resposta do servidor ('resumo'); colabs = lista [chapa, nome, função]; cad = Map da filiação;
 * texto/sel = busca e filtros atuais.
 */
export function montarView(tudo, colabs, cad, texto, sel) {
  const fsel = ativosDe(sel)
  const chapas = chapasFiltradas(colabs, cad, texto, sel)
  const r = recorte(tudo, chapas && new Set(chapas))
  // a rosca de tipo de equipe e de direto/indireto ignora o próprio filtro: o resto da tela filtra, ela só realça
  const rosca = {}
  for (const [filtro, campo] of [
    ['f_teq', 'teq'],
    ['f_tf', 'tf'],
  ]) {
    if (!(sel[filtro] || []).length) continue
    const lista = chapasFiltradas(colabs, cad, texto, sel, campo)
    const r2 = recorte(tudo, lista && new Set(lista))
    const M = new Map()
    for (const x of r2.colabs) {
      const k = infoDe(cad, x.chapa)[campo] || '—'
      let g = M.get(k)
      if (!g) M.set(k, (g = { nome: k, ent: 0, alm: 0, sai: 0, total: 0 }))
      g.ent += x.ent
      g.alm += x.alm
      g.sai += x.sai
      g.total += x.tot
    }
    rosca[filtro] = [...M.values()]
  }
  void fsel
  const nomes = new Map(colabs.map(c => [c[0], c]))
  const T = { ent: 0, alm: 0, sai: 0, fal: 0, cols: 0, lim: 0, ger: 0, comp: 0, total: 0, desc: 0, diasHE: 0, heSemJornada: 0, diasSemJornada: 0 }
  const bases = new Map()
  const lista = r.colabs.map(x => {
    const c0 = nomes.get(x.chapa) || [x.chapa, '', '']
    const ci = infoDe(cad, x.chapa)
    const c = {
      chapa: x.chapa,
      nome: c0[1],
      funcao: c0[2],
      ci,
      ent: x.ent,
      alm: x.alm,
      sai: x.sai,
      fal: x.fal,
      total: x.tot,
      diasHE: x.dias_he,
      diasTrab: x.dias_trab,
      gt2: x.gt2,
      imp: x.imp,
      jS: x.js,
      jN: x.jn,
      aS: x.as_,
      aN: x.an,
      ger: x.ger,
      comp: x.comp,
      saldo: x.ger - x.comp, // o do banco de horas do RM: é ele que se compara com a meta
      impD: x.imp_d || 0,
      impM: x.imp_m || 0,
    }
    T.ent += c.ent
    T.alm += c.alm
    T.sai += c.sai
    T.fal += c.fal || 0
    T.total += c.total
    T.desc += x.desc_
    T.diasHE += c.diasHE
    T.heSemJornada += x.he_sem_j
    T.diasSemJornada += x.dias_sem_j
    T.ger += c.ger
    T.comp += c.comp
    let B = bases.get(ci.base)
    if (!B) bases.set(ci.base, (B = { ent: 0, alm: 0, sai: 0, fal: 0, total: 0, pess: { size: 0 } }))
    B.ent += c.ent
    B.alm += c.alm
    B.sai += c.sai
    B.fal += c.fal || 0
    B.total += c.total
    if (c.diasHE > 0) B.pess.size++
    return c
  })
  T.cols = T.ent + T.alm + T.sai
  const sem = new Map(r.sem.map(w => [w.w, { ent: w.ent, alm: w.alm, sai: w.sai, tot: w.tot, pess: { size: w.pess } }]))
  const dow = Array.from({ length: 7 }, () => ({ ent: 0, alm: 0, sai: 0, tot: 0, pess: { size: 0 } }))
  for (const w of r.dow) dow[w.w] = { ent: w.ent, alm: w.alm, sai: w.sai, tot: w.tot, pess: { size: w.pess } }
  return { rosca, colabs: lista, sem, dow, T, bases, cdow: porChapa(r.cdow), csem: porChapa(r.csem) }
}

/* ---------- diagnóstico: onde está a geração de horas ---------- */
export const DIMS = [
  ['base', 'Base', 'f_base'],
  ['setor', 'Setor', 'f_setor'],
  ['teq', 'Tipo de equipe', 'f_teq'],
  ['eq', 'Equipe', 'f_eq'],
  ['sup', 'Supervisor', 'f_sup'],
  ['coord', 'Coordenador', 'f_coord'],
  ['funcao', 'Função', null],
]

export const dimDe = (c, dim) => (dim === 'funcao' ? c.funcao : c.ci[dim]) || '—'

export function grupos(view, dim, ordem) {
  const M = new Map()
  for (const c of view.colabs) {
    const k = dimDe(c, dim)
    let g = M.get(k)
    if (!g) M.set(k, (g = { nome: k, ent: 0, alm: 0, sai: 0, total: 0, pess: 0, comHE: 0, chapas: [] }))
    g.ent += c.ent
    g.alm += c.alm
    g.sai += c.sai
    g.total += c.total
    g.pess++
    if (c.total > 0) g.comHE++
    g.chapas.push(c.chapa)
  }
  const L = [...M.values()]
  L.forEach(g => (g.media = g.pess ? Math.round(g.total / g.pess) : 0))
  return L.sort((a, b) => b[ordem] - a[ordem] || a.nome.localeCompare(b.nome, 'pt-BR'))
}

// cartões de destaque (concentração, quem mais gera, tendência)
export function destaques(view, ordem = 'total') {
  const pos = view.colabs.filter(c => c.total > 0).sort((a, b) => b.total - a.total)
  const soma = pos.reduce((a, c) => a + c.total, 0)
  const quantos = parte => {
    let ac = 0
    let i = 0
    while (i < pos.length && ac < soma * parte) {
      ac += pos[i].total
      i++
    }
    return i
  }
  const lider = (dim, chave) => {
    const L = grupos(view, dim, ordem).filter(g => g.total > 0 && !/^[—(]/.test(g.nome) && (chave !== 'media' || g.pess >= 5))
    return L.sort((a, b) => b[chave] - a[chave])[0]
  }
  const cartoes = []
  if (pos.length) {
    cartoes.push({ rotulo: 'Concentração', valor: `${N(quantos(0.5))} pessoas`, sub: `geram metade da HE; ${N(quantos(0.8))} geram 80% (de ${N(view.colabs.length)})` })
  }
  for (const [rot, dim] of [
    ['Base que mais gera', 'base'],
    ['Supervisor que mais gera', 'sup'],
  ]) {
    const g = lider(dim, 'total')
    if (g) cartoes.push({ rotulo: rot, valor: g.nome, sub: `${horas(g.total)} · ${pc(g.total, view.T.total)} do total` })
  }
  const med = lider('teq', 'media')
  if (med) cartoes.push({ rotulo: 'Maior média por pessoa (tipo de equipe)', valor: med.nome, sub: `${fmt(med.media)} por pessoa · ${N(med.pess)} pessoas` })
  const sem = [...view.sem.entries()].sort((a, b) => (a[0] < b[0] ? -1 : 1))
  const k = Math.min(4, Math.floor(sem.length / 2))
  if (k) {
    const media = l => l.reduce((a, [, w]) => a + w.tot, 0) / l.length
    const ult = media(sem.slice(-k))
    const ant = media(sem.slice(-2 * k, -k))
    const d = ant ? ((ult - ant) / Math.abs(ant)) * 100 : 0
    cartoes.push({
      rotulo: 'Tendência',
      valor: `${d > 0 ? '▲ +' : d < 0 ? '▼ −' : ''}${Math.abs(d).toFixed(0)}%`,
      sub: `média das ${k} últimas semanas (${horas(ult)}) contra as ${k} anteriores (${horas(ant)}); a última pode estar incompleta`,
    })
  }
  // a ordem na tela é: concentração, base, supervisor, maior média, tendência
  return cartoes
}

/* ---------- gráficos ---------- */
export const CAT = ['--c1', '--c2', '--c3', '--c4', '--c5', '--c6', '--c7', '--c8']
export const corDe = (nomes, k) => `var(${CAT[Math.max(0, nomes.indexOf(k)) % CAT.length]})`

export function agrupar(view, fn) {
  const M = new Map()
  for (const c of view.colabs) {
    const k = fn(c) || '—'
    let g = M.get(k)
    if (!g) M.set(k, (g = { nome: k, ent: 0, alm: 0, sai: 0, total: 0, pess: 0, comHE: 0 }))
    g.ent += c.ent
    g.alm += c.alm
    g.sai += c.sai
    g.total += c.total
    g.pess++
    if (c.total > 0) g.comHE++
  }
  const L = [...M.values()]
  L.forEach(g => (g.media = g.pess ? g.total / g.pess : 0))
  return L
}

export const DEMAIS_MAX = 0.05 // o bloco das categorias agrupadas nunca passa disto

// blocos do mapa de tipos de equipe; sem filtro, as muito pequenas viram "Demais categorias"
export function blocosDoMapa(itens, filtrado, tudo) {
  const pos = itens.filter(i => i.v > 0)
  const soma = pos.reduce((a, i) => a + i.v, 0)
  let acum = 0
  const pequenas = [...pos].reverse().filter(i => (acum += i.v) <= soma * DEMAIS_MAX)
  const junta = !filtrado && !tudo && pequenas.length > 1
  const blocos = junta
    ? [...pos.filter(i => !pequenas.includes(i)), { demais: true, nome: `Demais categorias (${pequenas.length})`, v: pequenas.reduce((a, i) => a + i.v, 0) }]
    : pos
  return { pos, soma, blocos, junta, pequenas }
}

export function layoutDoMapa(blocos, W, H) {
  const R = quadrados(
    blocos.map(b => b.v),
    W,
    H,
  )
  return blocos.map((b, n) => {
    const [x, y, w, h] = R[n]
    return { ...b, x: (x / W) * 100, y: (y / H) * 100, w: (w / W) * 100, h: (h / H) * 100, cabeNome: w >= 64 && h >= 34 }
  })
}

/* ---------- pontos de fragilidade ---------- */
export function fragilidades(view) {
  const { colabs, T } = view
  const F = []
  const comHE = colabs.filter(c => c.total > 0).sort((a, b) => b.total - a.total)
  if (!comHE.length) return [{ sev: 'info', t: 'Sem HE no recorte atual', d: 'Ajuste os filtros.' }]
  const posT = comHE.reduce((a, c) => a + c.total, 0)
  const o = [
    ['entrada', T.ent],
    ['almoço', T.alm],
    ['saída', T.sai],
  ].sort((a, b) => b[1] - a[1])[0]
  F.push({
    sev: o[1] / (T.cols || 1) >= 0.5 ? 'alta' : 'info',
    t: `Origem dominante: ${o[0]} (${pc(o[1], T.cols)} das horas geradas)`,
    d: `${fmt(o[1])} de ${fmt(T.cols)} são geradas na ${o[0]}, pelas colunas da planilha.`,
  })
  const t10 = comHE.slice(0, 10).reduce((a, c) => a + c.total, 0)
  F.push({
    sev: t10 / posT >= LIM.topShare ? 'alta' : 'info',
    t: `Concentração: os 10 maiores geram ${pc(t10, posT)} da HE`,
    d: `${fmt(t10)} de ${fmt(posT)} (soma de quem tem HE líquida positiva). ${comHE.length} colaboradores tiveram HE.`,
  })
  const reinc = comHE.filter(c => c.diasTrab >= 10 && c.diasHE / c.diasTrab >= LIM.reinc).length
  F.push({
    sev: reinc > comHE.length * 0.1 ? 'alta' : 'info',
    t: `Reincidência: ${N(reinc)} colaboradores com HE em 50% ou mais dos dias trabalhados`,
    d: `${pc(reinc, comHE.length)} de quem teve HE. Considera dias de 2 ou 4 batidas, em colaboradores com 10 ou mais dias.`,
  })
  const g2 = colabs.reduce((a, c) => a + c.gt2, 0)
  F.push({
    sev: g2 ? 'alta' : 'info',
    t: `${N(g2)} dias com mais de 2 h de HE`,
    d: `${N(colabs.filter(c => c.gt2).length)} colaboradores. Referência: limite de 2 h extras por dia (CLT art. 59).`,
  })
  F.push({
    sev: T.heSemJornada ? 'alta' : 'info',
    t: `${fmt(T.heSemJornada)} de HE em ${N(T.diasSemJornada)} dias com HBASE = 00:00`,
    d: 'Dias sem jornada prevista (folga, domingo, feriado) com HE lançada na planilha.',
  })
  return F
}

/* ---------- alertas de jornada ---------- */
export function alertasJornada(view, jx, ja, jl) {
  const lx = (+jx || 8) * 60
  const la = (+ja || 10) * 60
  const ll = +jl || 0
  const J = view.colabs.filter(c => c.jN).map(c => ({ c, m: c.jS / c.jN }))
  const st = m => (m > la ? 'Alarmante' : m > lx ? 'Excessiva' : 'Normal')
  const n = { Alarmante: 0, Excessiva: 0, Normal: 0 }
  J.forEach(x => n[st(x.m)]++)
  const imp = view.colabs.reduce((a, c) => a + (c.imp || 0), 0)
  const longas = J.filter(x => x.m > lx)
    .sort((a, b) => b.m - a.m)
    .slice(0, 40)
    .map(x => ({ c: x.c, m: x.m, texto: hm(x.m), st: st(x.m) }))
  const almocos = view.colabs
    .filter(c => c.aN && c.aS / c.aN < ll)
    .map(c => ({ c, m: c.aS / c.aN }))
    .sort((a, b) => a.m - b.m)
  return { J, st, n, imp, longas, almocos: almocos.slice(0, 40), totalAlmocos: almocos.length }
}

/* ---------- banco de horas ---------- */
// alerta: a resposta do servidor ('banco') vira linhas [chapa, nome, função, '', null, atual, anterior]
export const linhasDoBanco = r =>
  r.linhas.map(([chapa, nome, funcao, ea, aa, ee, ae]) => [chapa, nome, funcao, '', null, Math.max(ee - ae, 0), Math.max(ea - aa, 0)])

export function alertaBanco(banco, cad, texto, sel, dia, du, filtroSt) {
  const lim = (+dia || 0) * (+du || 0) * 60
  const fsel = ativosDe(sel)
  const L = banco.linhas
    .map(([chapa, nome, funcao, proc, base, at, an]) => {
      const ci = infoDe(cad, chapa)
      const d = at - an
      return { chapa, nome, funcao, proc: proc || '—', base: base || ci.base, ci, at, an, d, st: d > lim ? 'ALERTA' : d > 0 ? 'HORA EXTRA' : 'COMPENSOU' }
    })
    .filter(x => casaBusca(x.nome, x.chapa, texto) && passa(x.ci, fsel))
  const n = { ALERTA: 0, 'HORA EXTRA': 0, COMPENSOU: 0 }
  L.forEach(x => n[x.st]++)
  const visiveis = L.filter(x => !filtroSt || x.st === filtroSt).sort((a, b) => b.d - a.d)
  return {
    lim,
    L,
    n,
    visiveis,
    somaAtual: L.reduce((a, x) => a + x.at, 0),
    somaAnterior: L.reduce((a, x) => a + x.an, 0),
  }
}

// banco dinâmica: posição do banco (RM) por colaborador, com a conferência pelas batidas
export function linhasDinamica(din, cad, texto, sel, filtroSt, foco) {
  const fsel = ativosDe(sel)
  const L = din.linhas
    .map(([chapa, nome, funcao, ea, aa, ee, ae, heAte, heApos]) => {
      const ci = infoDe(cad, chapa)
      const sA = Math.max(ea - aa, 0)
      const sT = Math.max(ee - ae, 0)
      const abertura = ea - aa + ee - ae
      const mov = heApos || 0
      const saldo = abertura + mov
      const dif = heAte == null ? null : heAte - (ee - ae)
      return { chapa, nome, funcao, ci, ea, aa, sA, ee, ae, sT, pos: Math.max(abertura, 0), neg: Math.max(-abertura, 0), abertura, mov, saldo, heAte, dif }
    })
    .filter(x => casaBusca(x.nome, x.chapa, texto) && passa(x.ci, fsel))
  const V1 = L.filter(
    x => !filtroSt || (filtroSt === 'pos' && x.saldo > 0) || (filtroSt === 'pend' && x.saldo < 0) || (filtroSt === 'dif' && x.dif != null && Math.abs(x.dif) > 60),
  ).sort((a, b) => b.saldo - a.saldo)
  // linha pedida fora das 400 primeiras sobe para o topo
  if (foco) {
    const i = V1.findIndex(x => x.chapa === foco)
    if (i >= 400) {
      const [x] = V1.splice(i, 1)
      V1.unshift(x)
    }
  }
  const soma = k => L.reduce((a, x) => a + x[k], 0)
  const pend = L.filter(x => x.saldo < 0)
  const folga = L.filter(x => x.saldo > 0)
  return {
    L,
    visiveis: V1,
    soma,
    pend,
    folga,
    comDif: L.filter(x => x.dif != null && Math.abs(x.dif) > 60).length,
    temVal: L.some(x => x.heAte != null),
  }
}
