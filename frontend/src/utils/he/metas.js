// Meta de horas extras: uma por coordenador e por mês, dividida igualmente entre as pessoas dele.
// metas = [[mes 'AAAA-MM', coordenador, horas]]; vale a do mês pedido ou, na falta, a mais recente antes dele.
import { infoDe } from './analise.js'

export const mesDe = data => (data ? String(data).slice(0, 7) : '')

// meta (em horas) de um coordenador no mês; `de` é o mês em que ela foi cadastrada
export function metaDoMes(metas, mes, coord) {
  let achada = null
  for (const [m, c, h] of metas) {
    if (c !== coord || m > mes) continue
    if (!achada || m > achada.de) achada = { horas: h, de: m }
  }
  return achada
}

// pessoas de cada coordenador entre as que entram na análise
export function pessoasPorCoord(colabs, cad) {
  const n = new Map()
  for (const c of colabs) {
    const coord = infoDe(cad, c[0]).coord
    if (!coord || coord === '—') continue
    n.set(coord, (n.get(coord) || 0) + 1)
  }
  return n
}

const ymd = t => new Date(t).toISOString().slice(0, 10)
const DIA = 864e5

// períodos (dia 16 ao dia 15, com o nome do mês em que terminam) cobertos de d1 a d2,
// com a fração de cada um: a meta mensal vale proporcionalmente aos dias analisados
export function periodosDaMeta(d1, d2) {
  const ini = Date.parse(d1)
  const fim = Date.parse(d2)
  if (!ini || !fim || fim < ini) return []
  const lista = []
  const d = new Date(ini)
  // primeiro período: o que contém d1
  let ano = d.getUTCFullYear()
  let mes = d.getUTCMonth() + (d.getUTCDate() >= 16 ? 1 : 0)
  for (;;) {
    const de = Date.UTC(ano, mes - 1, 16)
    const ate = Date.UTC(ano, mes, 15)
    if (de > fim) break
    const dias = (Math.min(ate, fim) - Math.max(de, ini)) / DIA + 1
    lista.push({ mes: ymd(ate).slice(0, 7), fracao: dias / ((ate - de) / DIA + 1) })
    mes++
  }
  return lista
}

// meta de um coordenador (em horas) somando os períodos. Período anterior à primeira meta
// cadastrada usa a primeira; se nenhum período tem meta, devolve null
export function metaDosPeriodos(metas, periodos, coord) {
  const achadas = periodos.map(p => metaDoMes(metas, p.mes, coord))
  const primeira = achadas.find(Boolean)
  if (!primeira) return null
  return periodos.reduce((soma, p, i) => soma + (achadas[i] || primeira).horas * p.fracao, 0)
}

// parte de cada pessoa, em minutos: meta do coordenador ÷ pessoas dele.
// quando = mês 'AAAA-MM' ou a lista de periodosDaMeta
export function partesPorChapa(colabs, cad, metas, quando) {
  const periodos = Array.isArray(quando) ? quando : [{ mes: quando, fracao: 1 }]
  const n = pessoasPorCoord(colabs, cad)
  const partes = new Map()
  const cache = new Map()
  for (const c of colabs) {
    const coord = infoDe(cad, c[0]).coord
    if (!n.has(coord)) continue
    if (!cache.has(coord)) cache.set(coord, metaDosPeriodos(metas, periodos, coord))
    const horas = cache.get(coord)
    if (horas != null) partes.set(c[0], (horas * 60) / n.get(coord))
  }
  return partes
}

// O realizado é o saldo do banco de horas (gerada − compensada), a mesma conta do RM.

// realizado × meta de cada grupo (coordenador, base, tipo de equipe...) no recorte, do maior % para o menor
export function metaPorGrupo(pessoas, partes, grupoDe) {
  const grupos = new Map()
  for (const p of pessoas) {
    const parte = partes.get(p.chapa)
    if (parte == null) continue
    const nome = grupoDe(p.chapa) || '—'
    let g = grupos.get(nome)
    if (!g) grupos.set(nome, (g = { nome, meta: 0, real: 0, pessoas: 0 }))
    g.meta += parte
    g.real += p.saldo
    g.pessoas++
  }
  return [...grupos.values()]
    .map(g => ({ ...g, meta: Math.round(g.meta), pct: pctDaMeta(g.real, g.meta) }))
    .sort((a, b) => b.pct - a.pct || b.real - a.real)
}

// quanto da meta foi usado; meta zero com hora extra conta como estourada
export function pctDaMeta(real, meta) {
  if (meta > 0) return (real / meta) * 100
  return real > 0 ? Infinity : 0
}

// 'ok' até 80% da meta, 'alm' (perto) até 100%, 'bad' acima
export const situacaoDaMeta = pct => (pct > 100 ? 'bad' : pct >= 80 ? 'alm' : 'ok')

export const rotuloPct = pct => (Number.isFinite(pct) ? Math.round(pct).toLocaleString('pt-BR') + '%' : 'meta zero')

// soma da meta e do realizado das pessoas que têm meta (as demais ficam de fora da comparação)
export function resumoDaMeta(pessoas, partes) {
  let meta = 0
  let real = 0
  let n = 0
  for (const p of pessoas) {
    const parte = partes.get(p.chapa)
    if (parte == null) continue
    meta += parte
    real += p.saldo
    n++
  }
  return { meta: Math.round(meta), real, pessoas: n }
}

// parte da meta do período que cabe à semana que começa em `segunda`, pelos dias dela entre d1 e d2
export function metaDaSemana(metaTotal, d1, d2, segunda) {
  const ini = Date.parse(d1)
  const fim = Date.parse(d2)
  const s = Date.parse(segunda)
  if (!ini || !fim || !s || fim < ini) return 0
  const dias = Math.max(0, (Math.min(fim, s + 6 * DIA) - Math.max(ini, s)) / DIA + 1)
  return Math.round((metaTotal * dias) / ((fim - ini) / DIA + 1))
}

// 'AAAA-MM' somado de n meses
export function mesMais(mes, n) {
  const [a, m] = mes.split('-').map(Number)
  return new Date(Date.UTC(a, m - 1 + n, 1)).toISOString().slice(0, 7)
}

// primeiro e último dia do mês da meta (16 do anterior a 15 dele)
export const faixaDoMes = mes => (mes ? [mesMais(mes, -1) + '-16', mes + '-15'] : ['', ''])

// 'AAAA-MM-DD' no fuso de quem usa a tela
const diaLocal = d => [d.getFullYear(), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-')

// período com que a análise abre: do dia 16 do mês anterior até hoje. Se a base parou antes disso,
// a conta parte do último dia que ela tem, para a tela não abrir vazia
export function periodoPadrao(ultimoDia, agora = new Date()) {
  const hoje = diaLocal(agora)
  const inicio = ate => mesMais(mesDe(ate), -1) + '-16'
  const ate = ultimoDia && ultimoDia < inicio(hoje) ? ultimoDia : hoje
  return [inicio(ate), ate]
}

// horas digitadas no card de metas, em minutos; null quando está em branco
export function minutosDaMeta(linha) {
  const h = parseFloat(String(linha.horas).replace(',', '.'))
  return Number.isFinite(h) ? Math.round(h * 60) : null
}

// soma das linhas {horas, pessoas, noFiltro}, em minutos. meta = a do coordenador inteiro;
// parte = o que cabe às pessoas do filtro; comMeta = pessoas do filtro com meta
export function subtotalDaMeta(linhas) {
  const s = { pessoas: 0, meta: 0, parte: 0, comMeta: 0, semMeta: 0 }
  for (const l of linhas) {
    const m = minutosDaMeta(l)
    s.pessoas += l.noFiltro
    if (m == null) {
      s.semMeta++
      continue
    }
    s.meta += m
    s.parte += (m * l.noFiltro) / l.pessoas
    s.comMeta += l.noFiltro
  }
  s.parte = Math.round(s.parte)
  return s
}
