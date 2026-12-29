// Janela da pessoa por semana (telas Escala e Mudanças da Escala): nomes curtos dos códigos, montagem das
// semanas e o ajuste de um ou vários dias. O motor da Escala (M) vem de quem chama.

export const CODS = ['T', 'ST', 'F', 'SA', 'FC', 'FB', 'FE', 'FER', 'AF', 'FJ', 'FI']
const NOMES = {
  BR: 'Em branco', T: 'Trabalho', ST: 'Sobreaviso trabalhado', F: 'Folga', SA: 'Sobreaviso na folga', AR: 'Trabalho na folga',
  FO: 'Folga obrigatória', FC: 'Folga compensatória', FB: 'Folga baixada', FE: 'Feriado', TF: 'Trabalho em feriado', SB: 'Sem batida',
  FER: 'Férias', AF: 'Afastamento', FJ: 'Falta justificada', FI: 'Falta injustificada', DES: 'Desligado'
}
export const nomeCod = c => NOMES[c] || c || 'Sem escala'
// no cartão do dia, que é estreito
export const nomeCurto = c => (c === 'FC' ? 'Folga comp.' : c === 'FO' ? 'Folga obrig.' : c === 'FI' ? 'Falta injust.' : nomeCod(c))

const diaSem = s => (new Date(s + 'T00:00:00Z').getUTCDay() + 6) % 7 // 0 = segunda
// dias seguidos → semanas de segunda a domingo; o que falta na primeira e na última vem null
export function semanasDe(dias) {
  if (!dias.length) return []
  const L = [...Array(diaSem(dias[0].s)).fill(null), ...dias]
  while (L.length % 7) L.push(null)
  return Array.from({ length: L.length / 7 }, (_, i) => L.slice(i * 7, i * 7 + 7))
}
// do dia a ao dia b, em qualquer ordem, só os que podem ser escolhidos
export function trecho(dias, a, b) {
  const [i, f] = a < b ? [a, b] : [b, a]
  return dias.filter(d => d && !d.fora && d.s >= i && d.s <= f).map(d => d.s)
}

// ---- turnos e horários que se escolhem ao marcar trabalho ----
export function turnosDe(M, e) {
  const h = M.turHs(e)
  return ['A', 'B'].filter(k => h[k]).map(k => {
    const [i, f] = [h[k][0], h[k][h[k].length - 1]]
    return { k, rotulo: (k === 'A' ? 'Manhã' : 'Tarde') + ' ' + i.slice(0, 2) + '–' + f.slice(0, 2), titulo: 'Trabalho no turno da ' + (k === 'A' ? 'manhã' : 'tarde') + ' (' + i + '–' + f + ')' }
  })
}
export function opcoesHorario(M) {
  const f = (a, b) => a + ' – ' + b
  const pri = ['gstc_16h', 'gstc_8h', 'gstc_8h_t', 'campo']
  const ord = q => (i => (i < 0 ? 9 : i))(pri.indexOf(q.id))
  return [...M.HQL()].sort((a, b) => ord(a) - ord(b)).flatMap(q => (q.tu
    ? [[q.id + '@A', M.hqNome(q, 'A'), f(q.h[0], q.h[1])], [q.id + '@B', M.hqNome(q, 'B'), f(q.h[2], q.h[3])]]
    : [[q.id, q.nome, f(q.h[0], q.h[3])]]))
}
export function turnosDaLista(M, L) {
  const h = M.turHs(L.find(M.turAsk) || L[0])
  const f = t => (t ? t[0] + ' – ' + t[t.length - 1] : '')
  return { A: f(h.A), B: f(h.B), vg: !L.some(M.turObrig) }
}

// ---- ajuste dos dias escolhidos de uma pessoa ----
// o que ainda falta perguntar antes de marcar o código: 'horario' (folguista), 'turno' (plantão e vigia) ou ''
export function perguntaDoAjuste(M, pessoa, dias, k) {
  const P = dias.map(s => [M.noDia(pessoa, M.dn(s)), M.dn(s)]).filter(([e, n]) => M.perguntaT(e, n, k))
  return P.some(([e]) => M.horAsk(e)) ? 'horario' : P.some(([e]) => M.turAsk(e)) ? 'turno' : ''
}
// { dia: valor gravado }; k é o código, 'T@A' (turno), 'BR' (em branco) ou '_ciclo' (volta à escala)
export function valoresDoAjuste(M, pessoa, dias, k, escolha, aj = {}) {
  const out = {}
  for (const s of dias) {
    const n = M.dn(s)
    const e = M.noDia(pessoa, n)
    const a = aj[s]
    if (k === '_ciclo') {
      out[s] = a && a.em ? { em: true } : null
      continue
    }
    const pede = escolha && M.perguntaT(e, n, k)
    out[s] = M.ajVal(e, n, pede && M.horAsk(e) ? k + '#' + escolha : pede && M.turAsk(e) ? k + '@' + escolha : k, a)
  }
  return out
}
// a regra do Termo Aditivo por trás de um alerta: [teste, regra, como corrigir]
export const regraDe = (M, x) => M.REGRAS.find(r => r[0].test && r[0].test(x.txt)) || [null, x.cl ? 'Base legal: ' + x.cl + '.' : 'Sem regra cadastrada para este alerta.', 'Confira o dia e a escala da pessoa.']
