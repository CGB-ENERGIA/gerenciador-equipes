// As folgas do mês no Ponto Diário. As contas e os alertas vêm prontos do servidor (ponto/folgas_do_mes.py).
export const CODIGOS_DE_FOLGA = ['folga_abaixo', 'folga_acima', 'menos_folga']
// os códigos da Escala que valem como folga (FOLGAS em ponto/ponto_regras.py)
export const DIAS_DE_FOLGA = new Set(['F', 'FO', 'FC', 'FB', 'SA'])

// "info" (folgas acima do mínimo) aparece para quem procura, mas não conta como problema
export const ehProblema = a => a.nivel !== 'info'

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
