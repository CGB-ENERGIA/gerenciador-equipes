// Exportação da base de batidas (Horas Extras): uma linha por colaborador e dia, com o que a tela está filtrando.
import { infoDe, situacaoDoDia } from './analise.js'
import { DIAS_LONGOS, dtD } from './formato.js'

const LINHAS_POR_PEDIDO = 12000 // a resposta do servidor na Vercel não pode passar de 4,5 MB
export const LIMITE_LINHAS = 300000 // acima disso o navegador não dá conta de montar a planilha

export const diasEntre = (de, ate) => Math.round((dtD(ate) - dtD(de)) / 864e5) + 1

// divide as chapas para cada pedido trazer um tanto parecido de linhas
export function lotesDeChapas(chapas, dias) {
  const n = Math.max(1, Math.floor(LINHAS_POR_PEDIDO / Math.max(1, dias)))
  const lotes = []
  for (let i = 0; i < chapas.length; i += n) lotes.push(chapas.slice(i, i + n))
  return lotes
}

const texto = v => (v ? { t: 's', v: String(v) } : null)
const numero = (v, z) => (v == null ? null : { t: 'n', v, ...(z && { z }) })
const relogio = m => numero(m == null ? null : m / 1440, 'hh:mm')
const duracao = m => numero(m == null ? null : m / 1440, '[hh]:mm')
// extras podem ser negativas, e o Excel não mostra hora negativa: vão em horas decimais, que dá para somar
const decimal = m => numero(m == null ? null : m / 60, '0.00')
// dia -> número de série do Excel (não depende do fuso)
const data = d => numero(Date.parse(d + 'T00:00:00Z') / 864e5 + 25569, 'dd/mm/yyyy')

const PREVISTAS = ['Prevista: entrada', 'Prevista: saída almoço', 'Prevista: volta almoço', 'Prevista: saída']

/**
 * Cabeçalho, linhas (células do SheetJS) e larguras da planilha.
 * dias = linhas do servidor ({ chapa, data, p, s, ht, hb, ... }); colabs = [[chapa, nome, função]]; cad = Map da filiação.
 */
export function montarBase(dias, colabs, cad) {
  const pessoas = new Map(colabs.map(c => [c[0], c]))
  const maxBatidas = dias.reduce((m, r) => Math.max(m, r.p.length), 4)
  const colunas = [
    ['Chapa', 10, r => texto(r.chapa)],
    ['Nome', 34, r => texto(r.pes[1])],
    ['Função', 28, r => texto(r.pes[2])],
    ['Responsável', 30, r => texto(r.ci.supNome || r.ci.sup)],
    ['Coordenador', 30, r => texto(r.ci.coordNome || r.ci.coord)],
    ['Gerente', 30, r => texto(r.ci.gerNome || r.ci.ger)],
    ['Base', 20, r => texto(r.ci.base)],
    ['Setor', 20, r => texto(r.ci.setor)],
    ['Equipe', 20, r => texto(r.ci.eq)],
    ['Tipo de equipe', 20, r => texto(r.ci.teq)],
    ['Direto / Indireto', 16, r => texto(r.ci.tf)],
    ['Data', 12, r => data(r.data)],
    ['Dia da semana', 14, r => texto(DIAS_LONGOS[dtD(r.data).getDay()])],
    ...PREVISTAS.map((nome, i) => [nome, 13, r => (r.prev[i] == null ? null : relogio(r.prev[i]))]),
    ['Horas previstas', 14, r => duracao(r.hb)],
    ...Array.from({ length: maxBatidas }, (_, i) => [`Batida ${i + 1}`, 9, r => relogio(r.p[i])]),
    ['Qtd. de batidas', 13, r => numero(r.p.length)],
    ['Horas trabalhadas', 15, r => duracao(r.ht)],
    ['Abono', 10, r => (r.ab ? duracao(r.ab) : null)],
    ['HE entrada (h)', 13, r => decimal(r.ent)],
    ['HE almoço (h)', 13, r => decimal(r.alm)],
    ['HE saída (h)', 13, r => decimal(r.sai)],
    ['Falta (h)', 10, r => decimal(r.fal)],
    ['HE líquida (h)', 13, r => decimal(r.tot)],
    ['Situação', 38, r => texto(situacaoDoDia(r)?.texto)],
    ['Origem da batida', 22, r => texto(r.origem === 'bruto' ? 'Relógio (provisório)' : r.origem === 'sem registro' ? 'Sem registro no ponto' : 'Ponto tratado')],
  ]
  const ordem = [...dias].sort(
    (a, b) => (pessoas.get(a.chapa)?.[1] || '').localeCompare(pessoas.get(b.chapa)?.[1] || '', 'pt-BR') ||
      a.chapa.localeCompare(b.chapa) || (a.data < b.data ? -1 : 1),
  )
  const linhas = ordem.map(d => {
    const prev = [...(d.s || [])]
    while (prev.length && !prev[prev.length - 1]) prev.pop() // folga e sábado: sem horário no fim
    const r = { ...d, prev, pes: pessoas.get(d.chapa) || [], ci: infoDe(cad, d.chapa) }
    return colunas.map(c => c[2](r))
  })
  return { cabecalho: colunas.map(c => c[0]), larguras: colunas.map(c => c[1]), linhas }
}

export function montarPlanilha(X, { cabecalho, larguras, linhas }) {
  const ws = X.utils.aoa_to_sheet([cabecalho, ...linhas], { dense: true })
  ws['!cols'] = larguras.map(wch => ({ wch }))
  ws['!autofilter'] = { ref: ws['!ref'] }
  const wb = X.utils.book_new()
  X.utils.book_append_sheet(wb, ws, 'Batidas')
  return wb
}
