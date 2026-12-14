// Contas do horizonte de férias: em que mês do ano cada pessoa entra em cada linha.

export const MESES = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez']

const noMes = (dia, ano, mes) => Boolean(dia) && dia.startsWith(`${ano}-${String(mes).padStart(2, '0')}`)

export const LINHAS = {
  saem: (p, ano, mes) => p.lancamentos.some(([saida]) => noMes(saida, ano, mes)),
  vencimento: (p, ano, mes) => noMes(p.ferias.limite, ano, mes)
}

// programação do mês: o total do grupo dividido pelos 12 meses (os doze somam o total)
export const cotaDoMes = (total, mes) => Math.round((total * mes) / 12) - Math.round((total * (mes - 1)) / 12)

// já tem férias marcadas dentro do prazo em aberto
export const marcada = p => p.ferias.situacao === 'programada' || p.ferias.situacao === 'em_ferias'
