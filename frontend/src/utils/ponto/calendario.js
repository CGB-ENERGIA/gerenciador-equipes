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

const DIA = 864e5
const meioDia = iso => Date.parse(`${iso}T12:00:00Z`)
export const somarDias = (iso, n) => new Date(meioDia(iso) + n * DIA).toISOString().slice(0, 10)
// quantos dias vão de 'de' a 'ate', contando os dois
export const quantosDias = (de, ate) => Math.round((meioDia(ate) - meioDia(de)) / DIA) + 1

// O servidor responde até 45 dias por pedido (HORIZONTE_MAX em ponto/ponto_diario.py): o período maior vai em partes.
export function emPartes(inicio, quantos, tamanho = 45) {
  const partes = []
  for (let n = 0; n < quantos; n += tamanho) partes.push({ inicio: somarDias(inicio, n), horizonte: Math.min(tamanho, quantos - n) })
  return partes
}

// As partes, já abertas e em ordem, viram um calendário só. Quem não aparece numa delas fica com os dias vazios.
export function juntarPartes(partes) {
  if (partes.length === 1) return partes[0].calendario
  const pessoas = new Map()
  partes.forEach((parte, i) => {
    for (const p of parte.calendario) {
      if (!pessoas.has(p.chapa)) pessoas.set(p.chapa, { ...p, porParte: [], meses: new Map() })
      const junto = pessoas.get(p.chapa)
      junto.porParte[i] = p.dias
      // o mês cortado entre duas partes vem nas duas: vale a última, que confere as folgas até mais tarde
      p.folgas.forEach(c => junto.meses.set(c.mes, { conta: c, alertas: p.alertas_folga.filter(a => a.mes === c.mes) }))
    }
  })
  const vazios = partes.map(({ inicio, horizonte }) =>
    datasDesde(inicio, horizonte).map(data => ({ data, cod: '', turno: null, s: [0, 0, 0, 0], hb: null, sobreaviso: false, batidas: VAZIO, ht: null, alertas: VAZIO })))
  const ordem = p => [p.base || '', p.equipe || '', p.nome]
  const antes = (a, b) => (a < b ? -1 : a > b ? 1 : 0)
  return [...pessoas.values()]
    .map(({ porParte, meses, ...p }) => ({
      ...p,
      dias: partes.flatMap((_, i) => porParte[i] || vazios[i]),
      folgas: [...meses.values()].map(m => m.conta),
      alertas_folga: [...meses.values()].flatMap(m => m.alertas)
    }))
    .sort((a, b) => ordem(a).reduce((r, x, i) => r || antes(x, ordem(b)[i]), 0))
}
