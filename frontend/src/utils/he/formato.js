// Formatação e leitura de valores da tela de Horas Extras.
// Porte fiel das funções de frontend/public/modulos/horas-extras.html (sem DOM, para poder testar).

export const norm = s =>
  String(s ?? '')
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^A-Za-z0-9_ ]/g, '')
    .toUpperCase()
    .trim()

export const pad = n => String(n).padStart(2, '0')

// minutos -> hh:mm (negativo vem com sinal de menos tipográfico)
export const fmt = m => (m < 0 ? '−' + fmt(-m) : m ? `${pad(Math.floor(m / 60))}:${pad(m % 60)}` : '00:00')

export const N = x => x.toLocaleString('pt-BR')

export const pc = (a, b) => (b ? ((a / b) * 100).toFixed(1).replace('.', ',') + '%' : '—')

// minutos inteiros em horas cheias: "12 h"
export const horas = m => (m < 0 ? '−' : '') + N(Math.round(Math.abs(m) / 60)) + ' h'

// minutos -> hh:mm para jornada média (sempre positivo)
export const hm = m => `${pad(Math.floor(m / 60))}:${pad(Math.round(m % 60))}`

export const toMin = v => {
  if (v == null || v === '') return null
  if (typeof v === 'number') return Math.round(v * 1440) % 1440
  const m = /^(\d{1,2}):(\d{2})/.exec(String(v).trim())
  return m ? +m[1] * 60 + +m[2] : null
}

export const DIAS = ['DOM', 'SEG', 'TER', 'QUA', 'QUI', 'SEX', 'SAB']
export const DIAS_LONGOS = ['Domingo', 'Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado']

export const parseData = v => {
  if (v instanceof Date) return v.toISOString().slice(0, 10)
  const m = /^(\d{2})\/(\d{2})\/(\d{4})/.exec(String(v || ''))
  return m ? `${m[3]}-${m[2]}-${m[1]}` : null
}

// 2026-03-31 -> 31/03/2026
export const dbr = d => d.split('-').reverse().join('/')
export const dtD = d => new Date(d + 'T12:00:00')

// data e hora curtas para listas de cargas e ajustes
export const quando = t => (t ? new Date(t).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—')

// hh:mm ou fração de dia, com sinal, para banco de horas e premissas
export const hmS = v => {
  if (v == null || v === '') return 0
  if (typeof v === 'number') return Math.round(v * 1440)
  const m = /^(-?)\s*(\d+):(\d{2})/.exec(String(v).trim())
  return m ? (m[1] ? -1 : 1) * (+m[2] * 60 + +m[3]) : 0
}
export const hmP = v => Math.max(0, hmS(v))

// 8 h = 1 dia: dias a folgar (HE positiva) ou a compensar (negativa)
export const diasDe = m => {
  if (!m) return null
  const t = (Math.round((Math.abs(m) / 480) * 10) / 10).toFixed(1).replace('.', ',')
  return { texto: m > 0 ? `${t} d de folga` : `${t} d a compensar`, tipo: m > 0 ? 'ok' : 'bad' }
}

// de onde veio a maior parte da HE do colaborador
export const origemPrincipal = c => {
  const m = Math.max(c.ent, c.alm, c.sai)
  return !m ? '—' : m === c.sai ? 'Saída' : m === c.ent ? 'Entrada' : 'Almoço'
}

export const NOMES_ORIGEM = { ent: 'Entrada', alm: 'Almoço', sai: 'Saída' }

// Mapa de blocos "squarified": cada valor vira um retângulo [x, y, largura, altura] quase quadrado.
export function quadrados(vals, W, H) {
  const soma = vals.reduce((a, b) => a + b, 0)
  const A = vals.map(v => (v / soma) * W * H)
  const R = []
  let x = 0
  let y = 0
  let w = W
  let h = H
  let i = 0
  const pior = (l, t, lado) => Math.max((lado * lado * Math.max(...l)) / (t * t), (t * t) / (lado * lado * Math.min(...l)))
  while (i < A.length) {
    const lado = Math.min(w, h)
    const l = [A[i]]
    let t = A[i++]
    while (i < A.length && pior([...l, A[i]], t + A[i], lado) <= pior(l, t, lado)) {
      l.push(A[i])
      t += A[i++]
    }
    const esp = t / lado
    let o = 0
    for (const a of l) {
      const c = a / esp
      R.push(w >= h ? [x, y + o, esp, c] : [x + o, y, c, esp])
      o += c
    }
    if (w >= h) {
      x += esp
      w -= esp
    } else {
      y += esp
      h -= esp
    }
  }
  return R
}
