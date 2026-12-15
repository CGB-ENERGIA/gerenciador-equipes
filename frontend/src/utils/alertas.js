import { dataBR } from './texto'

// Status, cores e textos dos painéis de Baixada e de Férias.

export const data = iso => dataBR(iso) || '—'

export const STATUS = {
  baixada: [
    { id: 'vencido', rotulo: 'Vencido', cor: '#C00000', texto: '#fff' },
    { id: 'critico', rotulo: 'Crítico', cor: '#FF6B6B', texto: '#000' },
    { id: 'atencao', rotulo: 'Atenção', cor: '#FFC000', texto: '#000' },
    { id: 'planejar', rotulo: 'Planejar', cor: '#FFE699', texto: '#000' },
    { id: 'em_dia', rotulo: 'Em dia', cor: '#A9D99C', texto: '#000' },
    { id: 'em_folga', rotulo: 'Em folga', cor: '#9CC3E6', texto: '#000' },
    { id: 'sem_dados', rotulo: 'Sem dados', cor: '#BDB3B6', texto: '#000' }
  ],
  ferias: [
    { id: 'vencida', rotulo: 'Vencida', cor: '#C00000', texto: '#fff' },
    { id: 'critico', rotulo: 'Prazo crítico', cor: '#FF6B6B', texto: '#000' },
    { id: 'proximo', rotulo: 'Próximo do vencimento', cor: '#FFC000', texto: '#000' },
    { id: 'em_ferias', rotulo: 'Em férias', cor: '#9CC3E6', texto: '#000' },
    { id: 'programada', rotulo: 'Programada', cor: '#5FB58A', texto: '#000' },
    { id: 'em_dia', rotulo: 'Em dia', cor: '#A9D99C', texto: '#000' },
    { id: 'sem_informacao', rotulo: 'Sem informação', cor: '#BDB3B6', texto: '#000' }
  ]
}

export const PROGRAMACAO = [
  { id: 'sem', rotulo: 'Sem programação', cor: '#9A8F92' },
  { id: 'vencida', rotulo: 'Programação vencida', cor: '#C00000' },
  { id: 'no_prazo', rotulo: 'Programada no prazo', cor: '#1B6B45' },
  { id: 'apos', rotulo: 'Programada após o vencimento', cor: '#FFC000' }
]

export const statusDe = (painel, id) => STATUS[painel].find(s => s.id === id) || { rotulo: id, cor: '#BDB3B6' }
export const rotuloDaProgramacao = id => PROGRAMACAO.find(s => s.id === id)?.rotulo || '—'

const ALERTAM = { baixada: ['vencido', 'critico'], ferias: ['vencida', 'critico'] }
const SEM_PROGRAMA = ['sem', 'vencida']

// vencidos ou críticos que ainda não têm saída marcada
export function emAlerta(p, painel) {
  const s = p[painel]
  const sem = painel === 'baixada' ? s.prog_sit === 'sem' : SEM_PROGRAMA.includes(s.prog_sit)
  return ALERTAM[painel].includes(s.situacao) && sem
}

export function acaoDe(p, painel) {
  const s = p[painel]
  if (painel === 'baixada') return s.acao
  if (s.situacao === 'em_ferias') return `Em férias, volta em ${data(s.volta)}`
  if (s.situacao === 'vencida') return `Vencida há ${-s.dias} dia(s): marcar imediatamente`
  if (s.prog_sit === 'apos') return `Antecipar as férias para até ${data(s.limite)}`
  if (s.prog_sit === 'no_prazo') return 'Acompanhar as férias marcadas'
  if (s.prog_sit === 'vencida') return 'Programação atrasada: marcar as férias'
  if (s.prog_sit === 'sem') return `Programar até ${data(s.programar)}`
  return 'Informar a data limite'
}

// quem vence primeiro, fora quem já está de folga ou de férias
export function maisUrgentes(pessoas, painel, quantos = 20) {
  const fora = painel === 'baixada' ? ['em_folga'] : ['em_ferias', 'programada']
  return pessoas
    .filter(p => p[painel].dias !== null && !fora.includes(p[painel].situacao))
    .sort((a, b) => a[painel].dias - b[painel].dias || a.nome.localeCompare(b.nome, 'pt-BR'))
    .slice(0, quantos)
}

export function resumoPor(pessoas, painel, campo) {
  const [vencido, critico] = ALERTAM[painel]
  const atencao = painel === 'baixada' ? 'atencao' : 'proximo'
  const grupos = new Map()
  for (const p of pessoas) {
    const nome = p[campo] || ''
    if (!grupos.has(nome)) grupos.set(nome, { nome, vencidos: 0, criticos: 0, atencao: 0, sem: 0, total: 0 })
    const g = grupos.get(nome)
    const s = p[painel]
    g.total += 1
    if (s.situacao === vencido) g.vencidos += 1
    if (s.situacao === critico) g.criticos += 1
    if (s.situacao === atencao) g.atencao += 1
    if ([vencido, critico, atencao].includes(s.situacao) && SEM_PROGRAMA.includes(s.prog_sit)) g.sem += 1
  }
  return [...grupos.values()].sort(
    (a, b) => b.vencidos - a.vencidos || b.criticos - a.criticos || b.atencao - a.atencao || a.nome.localeCompare(b.nome, 'pt-BR')
  )
}
