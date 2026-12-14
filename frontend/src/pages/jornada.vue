<template>
  <q-layout view="hHh Lpr lFf">
    <CabecalhoApp :titulo="configurando ? 'Configuração da Jornada' : 'Controle de Jornada'"
      :carregando="!configurando && carregando"
      @atualizar="recarregar" />

    <q-page-container>
      <!-- a tela é a jornada.html que veio da Gestão Administrativa, com as
           mesmas funções e regras; o servidor confere acesso em cada chamada -->
      <q-page v-if="configurando">
        <ConfiguracaoJornada :key="versao" :inicial="route.query.aba === 'pessoas' ? 'pessoas' : 'feriados'" />
      </q-page>

      <q-page v-else :style-fn="alturaDaPagina" class="column no-wrap">
        <q-banner v-if="usuario?.somente_leitura" dense class="bg-amber-2 text-black col-auto">
          Acesso somente de consulta: o que for mudado nesta tela não é salvo.
        </q-banner>
        <iframe
          ref="quadro"
          class="modulo"
          src="/modulos/jornada.html"
          title="Controle de Jornada"
          @load="aoCarregar"
        />
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useQuasar } from 'quasar'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import CabecalhoApp from '../components/CabecalhoApp.vue'
import ConfiguracaoJornada from '../components/jornada/ConfiguracaoJornada.vue'
import { PODE_VER_JORNADA, useSessao } from '../composables/useSessao'

definePage({ meta: { permissao: PODE_VER_JORNADA } })

const $q = useQuasar()
const route = useRoute()
const router = useRouter()
const { usuario, marcarSessaoExpirada } = useSessao()

const quadro = ref(null)
const carregando = ref(true)
// a escala e a configuração são as duas subpáginas da Jornada no menu
const configurando = computed(() => ['configuracao', 'pessoas'].includes(route.query.aba))
const versao = ref(0)

// a página ocupa o que sobra abaixo do cabeçalho; quem rola é o módulo
function alturaDaPagina(cabecalho) {
  return { height: `calc(100vh - ${cabecalho}px)`, minHeight: '0' }
}

// o módulo tem tema próprio (he-tema.css): segue o claro/escuro do sistema
function aplicarTema() {
  const raiz = quadro.value?.contentDocument?.documentElement
  if (!raiz) return
  if ($q.dark.isActive) raiz.setAttribute('data-tema', 'escuro')
  else raiz.removeAttribute('data-tema')
}

function aoCarregar() {
  carregando.value = false
  aplicarTema()
}

function recarregar() {
  if (configurando.value) {
    versao.value += 1
    return
  }
  carregando.value = true
  quadro.value?.contentWindow?.location.reload()
}

// quantas gravações o módulo ainda não terminou de enviar
let pendentes = 0

// trocar de tela destrói o quadro e, com ele, o que ainda está na fila
function segurarSaida(destino) {
  if (!pendentes || destino.path === '/login') return true
  return new Promise(resolve => {
    $q.dialog({
      title: 'Ainda salvando',
      message: 'Há alterações da Jornada sendo gravadas. Se sair agora, elas podem se perder.',
      ok: 'Sair mesmo assim',
      cancel: 'Continuar na tela'
    })
      .onOk(() => {
        pendentes = 0
        resolve(true)
      })
      .onCancel(() => resolve(false))
  })
}
onBeforeRouteLeave(segurarSaida)
onBeforeRouteUpdate(segurarSaida)

// o módulo avisa a página de fora: gravações pendentes e sessão expirada (401)
function aoReceber(evento) {
  if (evento.origin !== window.location.origin) return
  if (evento.data?.tipo === 'pendente') pendentes = evento.data.n
  if (evento.data?.tipo !== 'sessao') return
  marcarSessaoExpirada()
  router.replace({ path: '/login', query: { destino: route.fullPath } })
}

watch(() => $q.dark.isActive, aplicarTema)
onMounted(() => window.addEventListener('message', aoReceber))
onBeforeUnmount(() => window.removeEventListener('message', aoReceber))
</script>

<style scoped>
.modulo {
  display: block;
  width: 100%;
  flex: 1 1 0;
  min-height: 0;
  border: 0;
}
</style>
