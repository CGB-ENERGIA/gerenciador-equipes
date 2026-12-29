// Mudanças da Escala: abre o que vem de /api/mudancas-escala e faz as contas da tela (filtros, totais, planilha).
// Cada dia vem como texto: o código ("F") ou, no dia de trabalho, "código|turno|entrada,saída p/ intervalo,volta,saída"
// em minutos. Quem monta é jornada/registro_escala.py.

const p2 = n => String(n).padStart(2, '0')
const hora = m => p2(Math.floor(m / 60) % 24) + ':' + p2(m % 60)
const DIA = 864e5

export const somaDias = (s, n) => new Date(Date.parse(s + 'T00:00:00Z') + n * DIA).toISOString().slice(0, 10)
export const br = s => (s ? s.slice(8, 10) + '/' + s.slice(5, 7) + '/' + s.slice(0, 4) : '')
export const brHora = s => (s ? br(s) + ' às ' + s.slice(11, 16) : '')

export function abrirDia(texto) {
  const [cod = '', turno = '', horas = ''] = String(texto || '').split('|')
  const [e, si, vo, sa] = horas ? horas.split(',').map(Number) : []
  const trabalha = sa != null
  return {
    texto: texto || '',
    cod,
    turno,
    entrada: trabalha ? hora(e) : '',
    saida: trabalha ? hora(sa) : '',
    horario: trabalha ? hora(e) + ' às ' + hora(sa) + (si || vo ? ' (intervalo ' + hora(si) + ' às ' + hora(vo) + ')' : '') : ''
  }
}

// depois da saída o dia vira DES: é desligamento, não mudança (a mesma regra do servidor)
const ehMudanca = (previsto, atual) => previsto.texto !== atual.texto && atual.cod !== 'DES'

// nomeBase escreve a base como a Escala escreve ("Bacabal"); o grupo é "BASE · EQUIPE"
export function abrir(dados, nomeBase = b => b) {
  const nomeGrupo = g => {
    const [b, ...resto] = g.split(' · ')
    return [b && nomeBase(b), ...resto].join(' · ')
  }
  const T = dados.textos.map(abrirDia)
  const n = Math.round((Date.parse(dados.ate) - Date.parse(dados.de)) / DIA) + 1
  const congelado = new Set(dados.meses.filter(m => m.versao).map(m => m.mes))
  const dias = Array.from({ length: n }, (_, i) => {
    const s = somaDias(dados.de, i)
    const sem = new Date(s + 'T00:00:00Z').getUTCDay()
    const fer = dados.feriados.find(f => f.data === s && f.base === 'Todas')
    return {
      s, sem: ['Dom', 'Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb'][sem], rotulo: +s.slice(8) + '/' + s.slice(5, 7),
      classe: fer ? 'fer' : sem === 0 ? 'dom' : sem === 6 ? 'sab' : '',
      titulo: fer ? 'Feriado' + (fer.desc ? ': ' + fer.desc : '') : sem === 0 ? 'Domingo' : sem === 6 ? 'Sábado' : '',
      congelado: congelado.has(s.slice(0, 7))
    }
  })
  const pessoas = dados.pessoas.map(p => {
    const hist = {}
    for (const h of p.historico) (hist[h.dia] = hist[h.dia] || []).push({ ...h, de: T[h.de], para: T[h.para] })
    let mudados = 0
    let semMotivo = 0
    const celulas = dias.map((d, i) => {
      if (p.previsto[i] == null) return null
      const previsto = T[p.previsto[i]]
      const atual = p.atual[i] == null ? previsto : T[p.atual[i]]
      const h = hist[d.s] || []
      const mudou = ehMudanca(previsto, atual)
      const pendente = mudou && !h.at(-1)?.motivo
      if (mudou) mudados++
      if (pendente) semMotivo++
      return { previsto, atual, mudou, pendente, voltou: !mudou && h.length > 0 && atual.cod !== 'DES', historico: h }
    })
    const modelo = celulas.find(c => c && c.previsto.horario)
    return { ...p, base: p.base && nomeBase(p.base), grupo: nomeGrupo(p.grupo), agora: p.agora && nomeGrupo(p.agora), celulas, mudados, semMotivo, horario: modelo ? modelo.previsto.entrada + '–' + modelo.previsto.saida : '' }
  })
  return { dias, pessoas }
}

export const CAMPOS = { base: 'base', setor: 'setor', ger: 'gerente', coord: 'coordenador', sup: 'supervisor', func: 'funcao', tipo: 'tipo', eq: 'grupo' }
export const FILTROS_VAZIOS = () => ({ base: [], setor: [], ger: [], coord: [], sup: [], func: [], tipo: [], eq: [], sit: '', busca: '' })

const semAcento = s => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
function passa(p, f, menos) {
  for (const [k, campo] of Object.entries(CAMPOS)) if (k !== menos && f[k].length && !f[k].includes(p[campo] || '')) return false
  if (f.sit === 'mudou' && !p.mudados) return false
  if (f.sit === 'motivo' && !p.semMotivo) return false
  const t = semAcento(f.busca).trim()
  return !t || semAcento(p.nome + ' ' + p.chapa).includes(t)
}
export const filtrar = (pessoas, f) => pessoas.filter(p => passa(p, f))
// só o que existe com os outros filtros ligados, como na Escala
export function opcoes(pessoas, f, campo) {
  const m = new Map()
  for (const p of pessoas) {
    const v = p[CAMPOS[campo]] || ''
    if (v && passa(p, f, campo)) m.set(v, (m.get(v) || 0) + 1)
  }
  return [{ v: '', t: campo === 'base' || campo === 'eq' ? 'Todas' : 'Todos' },
    ...[...m].sort((a, b) => a[0].localeCompare(b[0], 'pt')).map(([v, n]) => ({ v, t: v + ' (' + n + ')' }))]
}

export function totais(pessoas) {
  let dias = 0
  let mudados = 0
  let semMotivo = 0
  let comMudanca = 0
  for (const p of pessoas) {
    for (const c of p.celulas) if (c && c.previsto.texto) dias++
    mudados += p.mudados
    semMotivo += p.semMotivo
    if (p.mudados) comMudanca++
  }
  // não arredonda para 100% enquanto houver um dia mudado
  const pct = dias ? Math.floor(((dias - mudados) / dias) * 1000) / 10 : null
  return { pessoas: pessoas.length, dias, mudados, semMotivo, comMudanca, pct }
}

// uma linha por dia mudado, na ordem do dia
export function mudancas(pessoas, dias) {
  const out = []
  for (const p of pessoas) p.celulas.forEach((c, i) => c?.mudou && out.push({ p, c, dia: dias[i].s, ultima: c.historico.at(-1) }))
  return out.sort((a, b) => a.dia.localeCompare(b.dia) || a.p.nome.localeCompare(b.p.nome, 'pt'))
}
// o mês que a caixa de congelar sugere: o seguinte ao de hoje; se já foi congelado, o primeiro em aberto depois dele
export function mesSugerido(hoje, meses, congelados) {
  const seguintes = meses.filter(m => m > hoje.slice(0, 7))
  return seguintes.find(m => !congelados[m]) || seguintes[0] || meses.at(-1)
}
export async function salvarMotivo(motivo, itens) {
  const r = await fetch('/api/mudancas-escala/motivo', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ motivo, itens }) })
  const d = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(d.erro || 'Não foi possível salvar o motivo. Tente de novo.')
}
export const descreve = d => (d.cod ? d.cod + (d.horario ? ' ' + d.entrada + '–' + d.saida : '') : 'sem escala')
export const autor = h => (!h ? '' : h.auto ? 'Automático' : h.por || 'Não identificado')
export const linhasDaPlanilha = lista => lista.map(({ p, c, dia, ultima: h }) => [
  p.chapa, p.nome, p.funcao, p.base, p.grupo, p.supervisor, p.coordenador, p.gerente, br(dia), descreve(c.previsto), descreve(c.atual),
  autor(h), brHora(h?.em), h?.onde || '', h?.motivo || 'Sem motivo', h?.motivo_por || ''
])
