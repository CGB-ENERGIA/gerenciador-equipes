import { useRoute, useRouter } from 'vue-router'
import { useSessao } from './useSessao'

// Pedido à API: com corpo é POST em JSON, sem corpo é GET. Sessão expirada volta para o login;
// resposta de erro vira exceção com a mensagem do servidor (e 'erros', quando ele diz o motivo de cada um).
export function useEnviar() {
  const route = useRoute()
  const router = useRouter()
  const { marcarSessaoExpirada } = useSessao()
  return async function enviar(rota, corpo) {
    const resposta = await fetch(rota, corpo && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })
    if (resposta.status === 401) {
      marcarSessaoExpirada()
      router.replace({ path: '/login', query: { destino: route.fullPath } })
    }
    const dados = await resposta.json().catch(() => null)
    if (!resposta.ok) throw Object.assign(new Error(dados?.erro || `O servidor respondeu com erro ${resposta.status}.`), { erros: dados?.erros })
    return dados
  }
}
