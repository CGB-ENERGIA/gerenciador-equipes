// O que as telas que abrem um módulo (Jornada e Horas Extras) têm em comum.
import { onBeforeUnmount, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessao } from './useSessao'

// a página ocupa o que sobra abaixo do cabeçalho; quem rola é o módulo
export function alturaDaPagina(cabecalho) {
  return { height: `calc(100vh - ${cabecalho}px)`, minHeight: '0' }
}

// o módulo tem tema próprio (he-tema.css): segue o claro/escuro do sistema
export function temaNoQuadro(quadro, escuro) {
  const raiz = quadro?.contentDocument?.documentElement
  if (!raiz) return
  if (escuro) raiz.setAttribute('data-tema', 'escuro')
  else raiz.removeAttribute('data-tema')
}

// recados do módulo para a página de fora; uma chamada que volta 401 leva ao login
export function useRecadosDoModulo(aoReceberOutro) {
  const route = useRoute()
  const router = useRouter()
  const { marcarSessaoExpirada } = useSessao()

  function aoReceber(evento) {
    if (evento.origin !== window.location.origin) return
    if (evento.data?.tipo !== 'sessao') return aoReceberOutro?.(evento.data)
    marcarSessaoExpirada()
    router.replace({ path: '/login', query: { destino: route.fullPath } })
  }

  onMounted(() => window.addEventListener('message', aoReceber))
  onBeforeUnmount(() => window.removeEventListener('message', aoReceber))
}
