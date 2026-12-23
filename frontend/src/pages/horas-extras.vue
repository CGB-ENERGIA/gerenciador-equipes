<template>
  <q-layout view="hHh Lpr lFf">
    <CabecalhoApp titulo="Horas Extras" :carregando="he.carregando" @atualizar="recarregar" />

    <q-page-container>
      <q-page class="he-pagina">
        <q-tabs v-model="vista" dense no-caps align="left" active-color="primary" class="abas">
          <q-tab name="analise" label="Análise" />
          <q-tab v-if="podeCarregar" name="carga" label="Carga da base" />
        </q-tabs>
        <q-separator />

        <div ref="raiz" class="he-raiz" :class="larguras">
          <div class="wrap" role="main">
            <div v-if="he.aviso" id="aviso" class="card">{{ he.aviso }}</div>

            <section v-show="vista === 'analise' && he.pronta" id="vAnalise">
              <template v-if="he.pronta && he.view">
                <div id="navhe" role="navigation" aria-label="Seções da análise">
                  <div id="navdd" class="fdd">
                    <button type="button" class="fbtn" aria-haspopup="listbox" :aria-expanded="navAberto" aria-label="Ir para a seção" @click.stop="navAberto = !navAberto">
                      <span class="fv">{{ secaoAtual[1] }}</span>
                    </button>
                    <div v-if="navAberto" class="fmenu" role="listbox">
                      <div v-for="s in SECOES" :key="s[0]" class="fopt" :class="{ sel: s[0] === secaoAtual[0] }" role="option" tabindex="0" @click="irPara(s[0])" @keydown.enter.prevent="irPara(s[0])">{{ s[1] }}</div>
                    </div>
                  </div>
                  <span class="navsp" />
                  <button v-if="he.filtrosAtivos" id="navflt" type="button" class="fclear" @click="he.limparTudo()">Limpar filtros ({{ he.filtrosAtivos }})</button>
                </div>

                <HeFiltros />
                <HeResumo />
                <HeGraficos />
                <HeDiagnostico />
                <HeOfensores />
                <HeFragilidades />
                <HeJornada />
                <HeBanco><template #meio><HeGerada /></template></HeBanco>
              </template>
            </section>

            <HeCarga v-if="vista === 'carga'" @aplicada="velha = true" />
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
import CabecalhoApp from '../components/CabecalhoApp.vue'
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
import { PODE_GERENCIAR_HORAS_EXTRAS, PODE_VER_HORAS_EXTRAS, useSessao } from '../composables/useSessao'

definePage({ meta: { permissao: PODE_VER_HORAS_EXTRAS } })

const $q = useQuasar()
const { temPermissao } = useSessao()
const podeCarregar = computed(() => temPermissao(PODE_GERENCIAR_HORAS_EXTRAS))
const vista = ref('analise')
// depois de uma carga, a análise busca os dados de novo ao voltar a ela
const velha = ref(false)
watch(vista, v => {
  if (v === 'analise' && velha.value) {
    velha.value = false
    he.carregar(podeCarregar.value)
  }
})

const he = reactive(useAnaliseHE())
const modalCtl = useModalHE(he)
provide('he', he)
provide('modalHE', modalCtl)
provide('escuro', computed(() => $q.dark.isActive))

const SECOES = [
  ['s1', '1. Resumo'], ['graf', 'Resumo em gráficos'], ['diag', '2. Onde está a geração de horas'], ['quando', '3. Quando a HE é gerada'],
  ['s4', '4. Maiores saldos e horas negativas'], ['s5', '5. Pontos de fragilidade'], ['s6', '6. Alertas de jornada'], ['s7', '7. Alerta de banco de horas'],
  ['s8', '8. Horas geradas e compensadas'], ['s9', '9. Banco de horas (RM) e validação']
]
const navAberto = ref(false)
const atual = ref(0)
const secaoAtual = computed(() => SECOES[atual.value])
function irPara(id) {
  navAberto.value = false
  document.getElementById(id)?.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion:reduce)').matches ? 'auto' : 'smooth', block: 'start' })
}
let tk = 0
function aoRolar() {
  if (tk) return
  tk = setTimeout(() => {
    tk = 0
    let cur = 0
    SECOES.forEach(([id], i) => {
      const el = document.getElementById(id)
      if (el && el.offsetHeight && el.getBoundingClientRect().top <= 140) cur = i
    })
    atual.value = cur
  }, 60)
}
const fecharNav = () => (navAberto.value = false)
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
  document.addEventListener('scroll', aoRolar, true)
  document.addEventListener('click', fecharNav)
  he.carregar(podeCarregar.value)
})
onBeforeUnmount(() => {
  observador?.disconnect()
  document.removeEventListener('scroll', aoRolar, true)
  document.removeEventListener('click', fecharNav)
})

function recarregar() {
  he.carregar(podeCarregar.value)
}
function irParaBanco(ch) {
  he.focoBanco = null
  setTimeout(() => {
    he.focoBanco = ch
    irPara('s9')
  }, 0)
}
</script>

<style src="../css/paginas/horas-extras.css"></style>
<style scoped>
.he-pagina {
  min-height: 100%;
}
</style>
