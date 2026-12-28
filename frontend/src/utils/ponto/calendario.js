// O calendário do Ponto Diário chega enxuto (ponto/ponto_diario.py, enxugar): o que se repete vem uma vez só.
//   planejados: [[cod, turno, s, hb, sobreaviso], …]    alertas: [[codigo, nivel, detalhe], …]
//   dias de cada pessoa, a partir de 'inicio': n, ou [n, batidas, ht, [alertas]] quando há ponto ou alerta
// Aqui ele volta ao formato que a tela usa. As partes repetidas são o mesmo objeto: só leitura.
const VAZIO = Object.freeze([])

function datasDesde(inicio, quantos) {
  const t = Date.parse(`${inicio}T12:00:00Z`)
  return Array.from({ length: quantos }, (_, n) => new Date(t + n * 864e5).toISOString().slice(0, 10))
}

export function abrirCalendario({ planejados, alertas, pessoas }, inicio, quantos) {
  const datas = datasDesde(inicio, quantos)
  const avisos = alertas.map(([codigo, nivel, detalhe]) => ({ codigo, nivel, detalhe }))
  return pessoas.map(p => ({
    ...p,
    dias: p.dias.map((d, i) => {
      const [n, batidas = VAZIO, ht = null, quais = VAZIO] = Array.isArray(d) ? d : [d]
      const [cod, turno, s, hb, sobreaviso = false] = planejados[n]
      return { data: datas[i], cod, turno, s, hb, sobreaviso, batidas, ht, alertas: quais.length ? quais.map(a => avisos[a]) : VAZIO }
    })
  }))
}
