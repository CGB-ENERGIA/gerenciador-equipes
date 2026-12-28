// As contas do período no Calendário, até o dia 'ate' (vazio: até o último ponto carregado):
// dias trabalhados são os com batida; das folgas previstas, a pessoa teve as que ficaram sem batida.
// 'folgas_previstas' vem do servidor com as posições dos dias de folga (ponto/ponto_diario.py, montar_calendario).
export function contarPeriodo({ dias, folgas_previstas: previstas }, ate = '') {
  const vale = d => !ate || d.data <= ate
  const folgas = previstas.map(n => dias[n]).filter(vale)
  const teve = folgas.filter(d => !d.batidas.length).length
  return {
    trabalhados: dias.filter(d => d.batidas.length && vale(d)).length,
    teve,
    previstas: folgas.length,
    alertas: teve < folgas.length
      ? [{ codigo: 'menos_folga', nivel: 'atencao', detalhe: `Folgou ${teve} de ${folgas.length} dia(s) de folga previstos no período.` }]
      : []
  }
}
