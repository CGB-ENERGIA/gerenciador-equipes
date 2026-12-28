// Cada publicação troca os nomes dos arquivos das telas. Quem estava com o sistema aberto ainda
// pede os antigos, que não existem mais: o clique no menu falhava sem mostrar nada.

const FALHAS = /dynamically imported module|importing a module script failed|unable to preload css|valid javascript mime type/i
const CHAVE = 'recarregouPorVersao'
const INTERVALO = 20000 // ms: falhar de novo logo depois de recarregar não é versão antiga

/** O erro da navegação é um arquivo de tela que não carregou? (a mensagem muda com o navegador) */
export function telaNaoCarregou(erro) {
  return FALHAS.test(String(erro?.message || erro || ''))
}

/** Recarregar resolve? Uma vez só em seguida, para não ficar em círculo quando o problema é outro. */
export function deveRecarregar(guarda, agora, comInternet = true) {
  if (!comInternet) return false
  try {
    if (agora - Number(guarda.getItem(CHAVE) || 0) < INTERVALO) return false
    guarda.setItem(CHAVE, String(agora))
    return true
  } catch {
    return false // sem armazenamento não há como saber se já recarregou
  }
}
