// As folgas do mês no Ponto Diário. As contas e os alertas vêm prontos do servidor (ponto/folgas_do_mes.py).
export const CODIGOS_DE_FOLGA = ['folga_abaixo', 'folga_acima', 'menos_folga']
// os códigos da Escala que valem como folga (FOLGAS em ponto/ponto_regras.py)
export const DIAS_DE_FOLGA = new Set(['F', 'FO', 'FC', 'FB', 'SA'])

// bateu ponto num dia que era de folga ou feriado: gera outro dia de folga (ponto/marcacao_folga.py)
export const trabalhouNaFolga = d => d.batidas.length > 0 && (d.cod === 'FE' || DIAS_DE_FOLGA.has(d.cod))
// as de uma pessoa: as do período na tela e as que as contas do mês trazem
export const folgasTrabalhadas = p =>
  [...new Set([...p.dias.filter(trabalhouNaFolga).map(d => d.data), ...p.folgas.flatMap(c => c.trabalhadas)])].sort()

// aparecem para quem procura, mas não pedem ação: não contam como problema nem marcam o dia
export const INFORMATIVOS = new Set(['desvio', 'folga_acima'])
export const ehProblema = a => a.nivel !== 'info' && !INFORMATIVOS.has(a.codigo)

// nos filtros de alerta; o nome inteiro, com o artigo da CLT, fica na dica e na caixa da pessoa
export const NOMES_CURTOS = {
  folga_abaixo: 'Folgas abaixo do mínimo', folga_acima: 'Folgas acima do mínimo', menos_folga: 'Folga sem reposição',
  jornada_longa: 'Jornada longa', sem_intervalo: 'Sem intervalo', intervalo_curto: 'Intervalo curto', interjornada: 'Menos de 11h de descanso',
  dias_seguidos: 'Mais de 6 dias seguidos', batida_impar: 'Batida sem par', sem_batida: 'Dia sem batida', folga_trabalhada: 'Trabalhou na folga',
  desvio: 'Fora do horário', almoco_curto: 'Almoço curto'
}

// os alertas na tela: sempre os mesmos quatro grupos, na mesma ordem, mesmo com zero. Assim cada um
// fica no mesmo lugar em todos os dias. O que o servidor mandar de novo cai em "Conferir o ponto"
const GRUPOS = [
  { titulo: 'Graves (CLT)', tom: 'grave', codigos: ['jornada_longa', 'sem_intervalo', 'interjornada', 'dias_seguidos'] },
  { titulo: 'Conferir o ponto', tom: 'atencao', codigos: ['sem_batida', 'batida_impar', 'almoco_curto', 'intervalo_curto'] },
  { titulo: 'Folgas', tom: 'atencao', codigos: ['folga_trabalhada', 'menos_folga', 'folga_abaixo'] },
  { titulo: 'Só para saber', tom: 'info', codigos: ['desvio', 'folga_acima'] }
]
export function gruposDeAlerta(codigos) {
  const n = new Map(codigos.map(c => [c.codigo, c.n]))
  const conhecidos = new Set(GRUPOS.flatMap(g => g.codigos))
  const novos = codigos.map(c => c.codigo).filter(c => !conhecidos.has(c))
  return GRUPOS.map((g, i) => ({
    ...g, itens: [...g.codigos, ...(i === 1 ? novos : [])].map(codigo => ({ codigo, n: n.get(codigo) || 0 }))
  }))
}

const MES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']

// uma conta do servidor em palavras curtas, para a coluna Folgas do calendário
export function resumoDoMes(c) {
  const falta = c.minimo - c.programadas
  const situacao = falta < 0 ? 'acima' : falta === 0 ? 'ok' : c.incompleta ? 'incompleta' : 'abaixo'
  return {
    mes: MES[Number(c.mes.slice(5)) - 1],
    programadas: c.programadas,
    minimo: c.minimo,
    tiradas: c.tiradas,
    ateAData: c.ate_a_data,
    situacao,
    semReposicao: c.deve > 0,
    titulo: [
      `${c.programadas} folga(s) na escala do mês; mínimo ${c.minimo}`,
      situacao === 'incompleta' ? 'Ainda há dia em branco na escala deste mês' : '',
      c.ate_a_data ? `Até a data: tirou ${c.tiradas} de ${c.ate_a_data}` : '',
      c.trabalhadas.length ? `Trabalhou na folga de ${c.trabalhadas.map(d => `${d.slice(8)}/${d.slice(5, 7)}`).join(', ')}` : '',
      c.deve ? `Falta programar a reposição de ${c.deve}` : '',
      c.trabalhadas.length && !c.deve ? (c.repostas ? 'Reposição já programada no mês seguinte' : 'As folgas programadas no mês cobrem o mínimo') : ''
    ].filter(Boolean).join('\n')
  }
}
