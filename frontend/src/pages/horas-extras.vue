<template>
  <q-layout view="hHh Lpr lFf">
    <CabecalhoApp titulo="Horas Extras" :carregando="carregando" @atualizar="recarregar" />

    <q-page-container>
      <!-- a tela é a horas-extras.html que veio da Gestão Administrativa; o
           servidor confere permissão e escopo em cada chamada -->
      <q-page class="column no-wrap" :style-fn="alturaDaPagina">
        <q-tabs
          v-model="vista"
          dense
          no-caps
          align="left"
          active-color="primary"
          class="abas"
        >
          <q-tab name="analise" label="Análise" />
          <q-tab v-if="podeCarregar" name="carga" label="Carga da base" />
        </q-tabs>
        <q-separator />

        <iframe
          ref="quadro"
          class="col modulo"
          :src="`/modulos/horas-extras.html#${vistaInicial}`"
          title="Horas Extras"
          @load="aoCarregar"
        />
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useQuasar } from 'quasar'
import { useRoute, useRouter } from 'vue-router'
import CabecalhoApp from '../components/CabecalhoApp.vue'
import {
  PODE_GERENCIAR_HORAS_EXTRAS,
  PODE_VER_HORAS_EXTRAS,
  useSessao
} from '../composables/useSessao'

definePage({ meta: { permissao: PODE_VER_HORAS_EXTRAS } })

const $q = useQuasar()
const route = useRoute()
const router = useRouter()
const { temPermissao, marcarSessaoExpirada } = useSessao()

const quadro = ref(null)
const carregando = ref(true)
const podeCarregar = computed(() => temPermissao(PODE_GERENCIAR_HORAS_EXTRAS))
const vista = ref('analise')
// o endereço do quadro não muda: trocar de aba é um recado para o módulo
let vistaInicial = 'analise'

function alturaDaPagina(cabecalho) {
  return { height: `calc(100vh - ${cabecalho}px)`, minHeight: '0' }
}

function enviar(mensagem) {
  quadro.value?.contentWindow?.postMessage(mensagem, window.location.origin)
}

function aplicarTema() {
  enviar({ tipo: 'tema', tema: $q.dark.isActive ? 'escuro' : 'claro' })
}

function aoCarregar() {
  carregando.value = false
  aplicarTema()
}

function recarregar() {
  carregando.value = true
  vistaInicial = vista.value
  const janela = quadro.value?.contentWindow
  if (!janela) return
  janela.location.replace(`/modulos/horas-extras.html#${vista.value}`)
  janela.location.reload()
}

function aoReceber(evento) {
  if (evento.origin !== window.location.origin || evento.data?.tipo !== 'sessao') return
  marcarSessaoExpirada()
  router.replace({ path: '/login', query: { destino: route.fullPath } })
}

watch(vista, v => enviar({ tipo: 'ir', view: v }))
watch(() => $q.dark.isActive, aplicarTema)
onMounted(() => window.addEventListener('message', aoReceber))
onBeforeUnmount(() => window.removeEventListener('message', aoReceber))
</script>

<style scoped>
.modulo {
  display: block;
  width: 100%;
  min-height: 0;
  border: 0;
}
</style>
