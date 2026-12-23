// Ranking dos motivos de alerta do dia: mais pessoas primeiro; no empate, ordem do código.
//   motivos: [{ codigo, n }]    comAlerta: quantas pessoas têm ao menos um alerta
// 'parte' é a % de quem teve alerta (somadas passam de 100: uma pessoa pode ter vários motivos);
// 'largura' é o tamanho da barra em relação ao primeiro colocado.
export function rankingDeAlertas(motivos, comAlerta) {
  const lista = [...motivos].sort((a, b) => b.n - a.n || a.codigo.localeCompare(b.codigo))
  const maior = lista[0]?.n || 1
  return lista.map(m => ({
    ...m,
    parte: comAlerta ? Math.round((100 * m.n) / comAlerta) : 0,
    largura: Math.round((1000 * m.n) / maior) / 10
  }))
}
