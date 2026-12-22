// Leitura do arquivo AFD do relógio de ponto (Portaria 671).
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

// ---- achar o AFD no arquivo escolhido: o .txt extraído ou o .zip como sai do Genyos

// número do registro (9 dígitos) e o tipo; o BOM do começo, se houver, não conta
const ehAFD = bytes => /^(\xEF\xBB\xBF)?\d{9}[1-7]/.test(String.fromCharCode(...bytes.subarray(0, 13)))
const ehZip = bytes => bytes[0] === 0x50 && bytes[1] === 0x4b

function decodificar(bytes) {
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes)
  } catch {
    return new TextDecoder('windows-1252').decode(bytes)
  }
}

// lista do final do zip (diretório central): nome, método, tamanho e onde começa cada arquivo
function itensDoZip(bytes) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  let fim = bytes.length - 22
  while (fim >= 0 && v.getUint32(fim, true) !== 0x06054b50) fim--
  if (fim < 0) throw new Error('o .zip está incompleto ou danificado. Baixe de novo do Genyos.')
  const itens = []
  let p = v.getUint32(fim + 16, true)
  for (let i = v.getUint16(fim + 10, true); i > 0 && v.getUint32(p, true) === 0x02014b50; i--) {
    const nome = v.getUint16(p + 28, true)
    itens.push({
      nome: decodificar(bytes.subarray(p + 46, p + 46 + nome)),
      cifrado: (v.getUint16(p + 8, true) & 1) === 1,
      metodo: v.getUint16(p + 10, true),
      tamanho: v.getUint32(p + 20, true),
      local: v.getUint32(p + 42, true)
    })
    p += 46 + nome + v.getUint16(p + 30, true) + v.getUint16(p + 32, true)
  }
  return itens
}

async function extrair(bytes, item) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const ini = item.local + 30 + v.getUint16(item.local + 26, true) + v.getUint16(item.local + 28, true)
  const dados = bytes.subarray(ini, ini + item.tamanho)
  if (item.metodo === 0) return dados
  const fluxo = new Blob([dados]).stream().pipeThrough(new DecompressionStream('deflate-raw'))
  return new Uint8Array(await new Response(fluxo).arrayBuffer())
}

// O texto do AFD, ou null quando o arquivo é outra coisa (uma planilha, por exemplo).
export async function textoAFD(bytes, nome = '') {
  if (ehAFD(bytes)) return decodificar(bytes)
  if (/\.p7s$/i.test(nome)) throw new Error('esta é só a assinatura digital (.p7s). Escolha o arquivo .txt ou o .zip.')
  if (!ehZip(bytes)) return null
  const itens = itensDoZip(bytes)
  if (itens.some(x => x.nome === '[Content_Types].xml')) return null // .xlsx também é um zip
  for (const item of itens) {
    if (/(\.p7s|\/)$/i.test(item.nome)) continue
    if (item.cifrado) throw new Error('o .zip tem senha. Extraia e envie o .txt.')
    const dentro = await extrair(bytes, item)
    if (ehAFD(dentro)) return decodificar(dentro)
  }
  throw new Error('não há arquivo AFD do relógio dentro deste .zip.')
}
