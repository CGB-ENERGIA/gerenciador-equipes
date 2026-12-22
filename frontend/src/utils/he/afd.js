// Leitura do arquivo AFD do relógio de ponto (Portaria 671). Espelha he_bruto.ler_afd do servidor.
// Tipo 5 = empregado (NSR 9, tipo 1, data 24, operação 1, CPF 12, nome 52);
// tipo 7 = marcação REP-P (NSR 9, tipo 1, gravação 24, CPF 12, marcação 24, coletor 2, online 1).
const ISO = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[-+]\d{4}$/

const cpfDe = campo => {
  const c = campo.trim()
  return /^\d{11,}$/.test(c) ? c.slice(-11) : null
}

// data e hora locais (o fuso do relógio é ignorado): 'AAAA-MM-DDTHH:MM' ou null
function quando(texto) {
  const t = texto.trim()
  if (!ISO.test(t)) return null
  const d = new Date(t.slice(0, 19) + 'Z')
  return Number.isNaN(d.getTime()) || d.toISOString().slice(0, 19) !== t.slice(0, 19) ? null : t.slice(0, 16)
}

export function lerAFD(texto) {
  const funcionarios = new Map()
  const marcacoes = []
  let invalidas = 0
  let periodo = [null, null]
  for (const linha of texto.split(/\r?\n/)) {
    if (linha.length < 10 || !/^\d{9}/.test(linha)) continue
    const tipo = linha[9]
    if (tipo === '1' && linha.length >= 250) {
      const datas = linha.match(/\d{4}-\d{2}-\d{2}/g)
      if (datas && datas.length >= 2) periodo = [datas[0], datas[1]]
    } else if (tipo === '5') {
      const cpf = cpfDe(linha.slice(35, 47))
      if (cpf && 'IAE'.includes(linha[34])) funcionarios.set(cpf, linha.slice(47, 99).trim().replace(/\s+/g, ' '))
    } else if (tipo === '7') {
      const cpf = cpfDe(linha.slice(34, 46))
      const g = quando(linha.slice(10, 34))
      const m = quando(linha.slice(46, 70))
      if (!cpf || !g || !m) {
        invalidas++
        continue
      }
      marcacoes.push({ n: Number(linha.slice(0, 9)), cpf, m, g, c: linha.slice(70, 72).trim(), o: linha[72] === '1' })
    }
  }
  return { periodo, funcionarios: [...funcionarios].map(([cpf, nome]) => ({ cpf, nome })), marcacoes, invalidas }
}

// primeiro e último dia (da marcação) que o arquivo cobre
export function faixaDe(marcacoes) {
  let de = null
  let ate = null
  for (const x of marcacoes) {
    const d = x.m.slice(0, 10)
    if (!de || d < de) de = d
    if (!ate || d > ate) ate = d
  }
  return [de, ate]
}
