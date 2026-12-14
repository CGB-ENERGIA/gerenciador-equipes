import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessao } from './useSessao'

// feriados, ausências e início das equipes (/api/cadastros): usado pela
// configuração da Jornada e pelos afastamentos em Folgas e Férias
export function useCadastros() {
  const route = useRoute()
  const router = useRouter()
  const { marcarSessaoExpirada } = useSessao()

  const carregando = ref(false)
  const erro = ref('')
  const dados = ref({
    feriados: [],
    ausencias: [],
    pessoas: [],
    bases: [],
    equipes: [],
    pode: { ausencias: false, feriados: false, inicio: false }
  })

  async function chamar(opcoes) {
    const resposta = await fetch('/api/cadastros', opcoes)
    if (resposta.status === 401) {
      marcarSessaoExpirada()
      router.replace({ path: '/login', query: { destino: route.fullPath } })
    }
    if (!resposta.ok) {
      const corpo = await resposta.json().catch(() => null)
      throw new Error(corpo?.error || corpo?.erro || `O servidor respondeu com erro ${resposta.status}.`)
    }
    return resposta.json()
  }

  async function carregar() {
    carregando.value = true
    try {
      dados.value = await chamar()
      erro.value = ''
    } catch (e) {
      erro.value = e.message
    } finally {
      carregando.value = false
    }
  }
  onMounted(carregar)

  async function gravar(corpo) {
    let falha = ''
    try {
      await chamar({
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(corpo)
      })
    } catch (e) {
      falha = `Não foi salvo: ${e.message}`
    }
    await carregar()
    if (falha) erro.value = falha
    return !falha
  }

  return { dados, erro, carregando, carregar, gravar }
}
