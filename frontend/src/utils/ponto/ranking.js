// Ranking dos motivos de alerta do período e dos principais ofensores de cada motivo.
//   pessoas: [{ chapa, nome, base, ..., alertas: { codigo: [dias] } }], cada dia contado a partir do início do período
//   periodo: { dias: quantos dias o período tem, graves: Set com os códigos graves }
// 'n' é a quantidade de ocorrências (uma por pessoa e dia), 'graves' quantas delas são graves,
// 'pessoas' quantas pessoas são, 'serie' as ocorrências de cada dia e 'motivos' as de cada motivo;
// 'parte' é a % do total de ocorrências e 'largura' o tamanho da barra em relação ao primeiro.
const SEM_PERIODO = { dias: 0, graves: new Set() }

function novo(chave, nome, dias) {
  return { chave, nome, n: 0, graves: 0, pessoas: 0, serie: Array(dias).fill(0), motivos: {} }
}
function somar(grupo, codigo, dias, graves) {
  grupo.n += dias.length
  if (graves.has(codigo)) grupo.graves += dias.length
  grupo.motivos[codigo] = (grupo.motivos[codigo] || 0) + dias.length
  for (const d of dias) if (d < grupo.serie.length) grupo.serie[d] += 1
}
function ordenar(grupos) {
  const lista = [...grupos.values()].sort((a, b) => b.n - a.n || b.pessoas - a.pessoas || String(a.nome).localeCompare(String(b.nome), 'pt-BR'))
  const total = lista.reduce((t, x) => t + x.n, 0)
  const maior = lista[0]?.n || 1
  return lista.map(x => ({ ...x, parte: Math.round((100 * x.n) / total), largura: Math.round((1000 * x.n) / maior) / 10 }))
}
const doMotivo = (pessoa, codigo) => Object.entries(pessoa.alertas).filter(([c, dias]) => dias.length && (!codigo || c === codigo))

export function rankingDeAlertas(pessoas, { dias, graves } = SEM_PERIODO) {
  const grupos = new Map()
  for (const p of pessoas) {
    for (const [codigo, quais] of doMotivo(p)) {
      const g = grupos.get(codigo) || { ...novo(codigo, codigo, dias), codigo }
      grupos.set(codigo, g)
      somar(g, codigo, quais, graves)
      g.pessoas += 1
    }
  }
  return ordenar(grupos)
}

// campo: base, coordenador, funcao, supervisor, tipo_equipe... ou 'chapa', para ver pessoa por pessoa.
// Sem 'codigo', somam-se todos os motivos.
export function principaisOfensores(pessoas, codigo, campo, { dias, graves } = SEM_PERIODO) {
  const grupos = new Map()
  for (const p of pessoas) {
    const alertas = doMotivo(p, codigo)
    if (!alertas.length) continue
    const chave = p[campo] || ''
    const g = grupos.get(chave) || novo(chave, campo === 'chapa' ? p.nome : p[campo] || 'Sem informação', dias)
    grupos.set(chave, g)
    for (const [c, quais] of alertas) somar(g, c, quais, graves)
    g.pessoas += 1
  }
  return ordenar(grupos)
}

// O período inteiro: totais e, para cada dia, quantas ocorrências graves e quantas das outras.
export function evolucaoDosAlertas(pessoas, codigo, { dias, graves } = SEM_PERIODO) {
  const total = novo('', '', dias)
  const pesadas = novo('', '', dias)
  for (const p of pessoas) {
    const alertas = doMotivo(p, codigo)
    if (alertas.length) total.pessoas += 1
    for (const [c, quais] of alertas) {
      somar(total, c, quais, graves)
      if (graves.has(c)) somar(pesadas, c, quais, graves)
    }
  }
  return { n: total.n, graves: total.graves, pessoas: total.pessoas, dias: total.serie.map((n, i) => ({ n, graves: pesadas.serie[i], outros: n - pesadas.serie[i] })) }
}

// O topo do eixo e as linhas de apoio, em números redondos: 4 → [2, 4]; 1.180 → [500, 1000, 1500]
export function escalaRedonda(maior) {
  const alvo = Math.max(1, maior) / 3
  const base = 10 ** Math.floor(Math.log10(alvo))
  const passo = Math.max(1, [1, 2, 2.5, 5, 10].map(m => m * base).find(p => p >= alvo && Number.isInteger(Math.max(1, p))) || 1)
  const linhas = []
  for (let v = passo; v < maior + passo; v += passo) linhas.push(v)
  return linhas
}
