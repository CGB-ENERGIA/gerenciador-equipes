<template>
  <q-layout view="hHh Lpr lFf">
    <CabecalhoApp titulo="Horas Extras" :carregando="he.carregando" @atualizar="recarregar" />

    <q-page-container>
      <q-page class="he-pagina">
        <div ref="raiz" class="he-raiz" :class="larguras">
          <div class="wrap" role="main">
            <div class="he-topo">
              <div class="he-topo__linha">
                <div class="he-abas" role="group" aria-label="Partes da análise">
                  <button v-for="[id, nome] in abas" :key="id" type="button" :aria-pressed="aba === id" @click="irParaAba(id)">{{ nome }}</button>
                </div>
                <HeAcoes v-if="he.pronta && he.view && aba !== 'carga'" />
              </div>
              <HeFiltros v-if="he.pronta && he.view" v-show="aba !== 'carga'" />
            </div>
            <div v-if="he.aviso" id="aviso" class="card">{{ he.aviso }}</div>

            <!-- todas as partes ficam montadas, para guardar o que foi escolhido em cada uma; o estilo mostra só as da aba -->
            <section v-show="aba !== 'carga' && he.pronta" id="vAnalise" class="he-secoes" :data-aba="aba">
              <template v-if="he.pronta && he.view">
                <HeResumo />
                <HeGraficos />
                <HeDiagnostico />
                <HeOfensores />
                <HeFragilidades />
                <HeJornada />
                <HeBanco><template #meio><HeGerada /></template></HeBanco>
              </template>
            </section>
            <div v-if="he.fonte && aba !== 'carga'" class="note">
              Banco: {{ N(he.fonte.res.linhas) }} registros de {{ N(he.fonte.res.colaboradores) }} colaboradores, de {{ dbr(he.fonte.res.de) }} a
              {{ dbr(he.fonte.res.ate) }}. Cadastro: {{ N(he.fonte.res.cadastro) }} chapas.{{ he.fonte.fora }}
            </div>

            <HeCarga v-if="aba === 'carga'" @aplicada="velha = true" />
          </div>
          <!-- dentro de .he-raiz: o estilo e as cores da janela dependem dela -->
          <HeModal @detalhe="modalCtl.detalhe" @banco="irParaBanco" />
        </div>
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, provide, reactive, ref, watch } from 'vue'
import { useQuasar } from 'quasar'
import { useRoute, useRouter } from 'vue-router'
import CabecalhoApp from '../components/CabecalhoApp.vue'
import HeAcoes from '../components/horas-extras/HeAcoes.vue'
import HeCarga from '../components/horas-extras/HeCarga.vue'
import HeBanco from '../components/horas-extras/HeBanco.vue'
import HeDiagnostico from '../components/horas-extras/HeDiagnostico.vue'
import HeFiltros from '../components/horas-extras/HeFiltros.vue'
import HeGerada from '../components/horas-extras/HeGerada.vue'
import HeFragilidades from '../components/horas-extras/HeFragilidades.vue'
import HeGraficos from '../components/horas-extras/HeGraficos.vue'
import HeJornada from '../components/horas-extras/HeJornada.vue'
import HeModal from '../components/horas-extras/HeModal.vue'
import HeOfensores from '../components/horas-extras/HeOfensores.vue'
import HeResumo from '../components/horas-extras/HeResumo.vue'
import { useAnaliseHE } from '../composables/useAnaliseHE'
import { useModalHE } from '../composables/useModalHE'
import { N, dbr } from '../utils/he/formato'
import { PODE_GERENCIAR_HORAS_EXTRAS, PODE_VER_HORAS_EXTRAS, useSessao } from '../composables/useSessao'

definePage({ meta: { permissao: PODE_VER_HORAS_EXTRAS } })

const $q = useQuasar()
const { temPermissao } = useSessao()
const podeCarregar = computed(() => temPermissao(PODE_GERENCIAR_HORAS_EXTRAS))
// a parte aberta fica no endereço: atualizar a página ou mandar o link abre a mesma
const route = useRoute()
const router = useRouter()
const abas = computed(() => [
  ['resumo', 'Resumo'], ['onde', 'Onde e quando'], ['pessoas', 'Pessoas'], ['alertas', 'Alertas'], ['banco', 'Banco de horas'],
  ...(podeCarregar.value ? [['carga', 'Carga da base']] : [])
])
const aba = computed(() => (abas.value.some(([id]) => id === route.query.aba) ? route.query.aba : 'resumo'))
async function irParaAba(id) {
  if (id !== aba.value) await router.replace({ query: { ...route.query, aba: id === 'resumo' ? undefined : id } })
  window.scrollTo({ top: 0 })
}
// depois de uma carga, a análise busca os dados de novo ao voltar a ela
const velha = ref(false)
watch(aba, v => {
  if (v !== 'carga' && velha.value) {
    velha.value = false
    he.carregar(podeCarregar.value)
  }
})

const he = reactive(useAnaliseHE())
const modalCtl = useModalHE(he)
provide('he', he)
provide('modalHE', modalCtl)
provide('escuro', computed(() => $q.dark.isActive))

// As regras de largura do estilo eram da janela do quadro antigo (iframe); aqui valem para o espaço da tela,
// que é menor que a janela por causa do menu lateral
const raiz = ref(null)
const largura = ref(0)
const larguras = computed(() => {
  const w = largura.value
  return [760, 900, 980, 1200].filter(n => w >= n).map(n => `he-min-${n}`).concat(w <= 640 ? ['he-max-640'] : [])
})
let observador = null
onMounted(() => {
  if (raiz.value && typeof ResizeObserver !== 'undefined') {
    observador = new ResizeObserver(([e]) => (largura.value = Math.round(e.contentRect.width)))
    observador.observe(raiz.value.parentElement) // o espaço onde o quadro antigo ficava
  }
  he.carregar(podeCarregar.value)
})
onBeforeUnmount(() => observador?.disconnect())

function recarregar() {
  he.carregar(podeCarregar.value)
}
// "ver no banco de horas" na janela da pessoa: abre a aba e a lista rola até a linha dela
async function irParaBanco(ch) {
  he.focoBanco = null
  await irParaAba('banco')
  he.focoBanco = ch
}
</script>

<style src="../css/paginas/horas-extras.css"></style>
<style scoped>
.he-pagina {
  min-height: 100%;
}
/* os zeros apagados (com transparência) passavam por cima do título da coluna ao rolar */
.he-pagina :deep(.tbl thead th) {
  z-index: 2;
}
.he-topo {
  position: sticky;
  top: 64px;
  z-index: 10;
  display: grid;
  gap: 8px;
  margin-bottom: 14px;
  padding: 8px 12px 10px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  box-shadow: var(--sombra);
}
.he-topo__linha {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
}
.he-abas {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
  padding: 3px;
  border-radius: 999px;
  background: rgba(128, 128, 128, 0.14);
}
.he-abas button {
  min-height: 34px !important;
  padding: 0 14px !important;
  border: 0 !important;
  border-radius: 999px !important;
  background: transparent !important;
  white-space: nowrap;
}
.he-abas button:hover {
  background: rgba(128, 128, 128, 0.16) !important;
}
.he-abas button[aria-pressed='true'] {
  color: #fff !important;
  background: linear-gradient(135deg, #4e0b17, #a8304a) !important;
}
.he-secoes[data-aba='resumo'] > :deep(:not(#s1, #graf)),
.he-secoes[data-aba='onde'] > :deep(:not(#diag, #quando, .dgdica)),
.he-secoes[data-aba='pessoas'] > :deep(:not(#s4)),
.he-secoes[data-aba='alertas'] > :deep(:not(#s5, #s6)),
.he-secoes[data-aba='banco'] > :deep(:not(#s7, #s8, #s9)) {
  display: none;
}
@media (max-width: 599px) {
  .he-topo {
    position: static;
  }
  .he-abas {
    border-radius: 14px;
  }
}
</style>
