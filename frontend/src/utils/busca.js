// Busca por nome que entende nome composto.
//
// Digitar "RAIMUNDO CRUZ" mostra primeiro quem tem exatamente essa sequência e,
// logo abaixo, quem tem as duas palavras em outra ordem ou com algo no meio
// ("RAIMUNDO FERREIRA CRUZ"). Sem acento e sem diferença de maiúsculas.

export function normalizarBusca(texto) {
  return String(texto ?? '')
    .normalize('NFD')
    .replace(/\p{Diacritic}/gu, '')
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .trim()
}

// Posição de um texto na busca (menor é melhor; -1 = não casa):
//   0 = começa com a sequência digitada
//   1 = contém a sequência digitada
//   2 = tem todas as palavras digitadas, em qualquer ordem
// Busca vazia casa com tudo (0).
export function posicaoNaBusca(texto, consulta) {
  const consultaNormalizada = normalizarBusca(consulta)
  if (!consultaNormalizada) {
    return 0
  }

  const alvo = normalizarBusca(texto)
  if (alvo.startsWith(consultaNormalizada)) {
    return 0
  }
  if (alvo.includes(consultaNormalizada)) {
    return 1
  }
  return consultaNormalizada.split(' ').every(palavra => alvo.includes(palavra)) ? 2 : -1
}

// Para uma pessoa: o nome manda; a chapa casa por pedaço; os demais campos
// (função...) entram por último.
export function posicaoDaPessoaNaBusca(pessoa, consulta, camposExtras = []) {
  if (!normalizarBusca(consulta)) {
    return 0
  }

  const doNome = posicaoNaBusca(pessoa?.nome, consulta)
  if (doNome >= 0) {
    return doNome
  }

  if (normalizarBusca(pessoa?.chapa).includes(normalizarBusca(consulta))) {
    return 1
  }

  for (const campo of camposExtras) {
    if (posicaoNaBusca(pessoa?.[campo], consulta) >= 0) {
      return 3
    }
  }

  return -1
}

// Filtra e ordena pela posição; dentro da mesma posição mantém a ordem original.
export function filtrarEOrdenarPorBusca(lista, consulta, posicaoDe) {
  if (!normalizarBusca(consulta)) {
    return lista
  }

  return lista
    .map((item, indice) => ({ item, indice, posicao: posicaoDe(item) }))
    .filter(entrada => entrada.posicao >= 0)
    .sort((a, b) => a.posicao - b.posicao || a.indice - b.indice)
    .map(entrada => entrada.item)
}
