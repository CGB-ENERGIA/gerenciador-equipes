<template>
  <div v-if="!soma" class="note">Sem HE positiva no recorte.</div>
  <template v-else>
    <div class="note" style="margin-bottom: 8px">
      <b>{{ horas(soma) }}</b> positivas · {{ pos.length }} categorias<template v-if="junta">
        (as menores agrupadas; clique no bloco para abrir)</template
      ><template v-if="tudo && !filtrado">
        · <button type="button" @click="tudo = false">Agrupar as pequenas</button></template
      >
    </div>
    <div ref="mapa" class="tmap" :class="{ temsel: tem }">
      <div
        v-for="b in tiles"
        :key="chave(b)"
        class="tm"
        :class="{ dm: b.demais, sel: !b.demais && marcado(b.k) }"
        :title="`${b.nome}: ${fmt(b.v)} · ${pc(b.v, soma)}`"
        :style="{ left: b.x + '%', top: b.y + '%', width: b.w + '%', height: b.h + '%', ...(b.demais ? {} : { '--c': b.cor }) }"
        tabindex="0"
        role="button"
        @click="clicar(b)"
        @keydown.enter.prevent="clicar(b)"
        @keydown.space.prevent="clicar(b)"
      >
        <template v-if="b.cabeNome"><b>{{ b.nome }}</b><span>{{ horas(b.v) }} · {{ pc(b.v, soma) }}</span></template>
      </div>
    </div>
    <div v-if="semNome.length" class="tmleg">
      <button
        v-for="b in semNome"
        :key="chave(b)"
        type="button"
        :style="{ '--c': b.cor }"
        @click="clicar(b)"
      >
        {{ b.nome }} <span>{{ pc(b.v, soma) }}</span>
      </button>
    </div>
  </template>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { blocosDoMapa, layoutDoMapa } from '../../utils/he/analise'
import { fmt, horas, pc } from '../../utils/he/formato'

const props = defineProps({
  itens: { type: Array, required: true },
  selecionado: { type: [Array, String], default: null },
  filtrado: { type: Boolean, default: false }
})
const emit = defineEmits(['escolher'])

const tudo = ref(false)
const mapa = ref(null)
const medida = ref({ W: 800, H: 340 })
const marcado = k => (Array.isArray(props.selecionado) ? props.selecionado.includes(k) : props.selecionado === k)

const base = computed(() => blocosDoMapa(props.itens, props.filtrado, tudo.value))
const pos = computed(() => base.value.pos)
const soma = computed(() => base.value.soma)
const junta = computed(() => base.value.junta)
const tem = computed(() => pos.value.some(i => marcado(i.k)))
const chave = b => (b.demais ? 'demais' : b.k)
// Quem não coube no mapa vai para a legenda e fica nela. A legenda tira altura do mapa: se o nome
// pudesse voltar ao bloco, a legenda sumiria, o mapa cresceria e os dois trocariam sem parar.
const naLegenda = ref(new Set())
const tiles = computed(() =>
  (soma.value ? layoutDoMapa(base.value.blocos, medida.value.W, medida.value.H) : [])
    .map(b => (naLegenda.value.has(chave(b)) ? { ...b, cabeNome: false } : b))
)
const semNome = computed(() => tiles.value.filter(b => !b.cabeNome))
watch(semNome, l => {
  if (l.some(b => !naLegenda.value.has(chave(b)))) naLegenda.value = new Set([...naLegenda.value, ...l.map(chave)])
}, { immediate: true })
// outros blocos ou outra largura: tudo é medido de novo (até 20px é só a barra de rolagem da página)
let larguraMedida = 0
watch([() => base.value.blocos.map(b => `${chave(b)}:${b.v}`).join('|'), () => medida.value.W], ([blocos, W], [antes]) => {
  if (blocos === antes && Math.abs(W - larguraMedida) <= 20) return
  larguraMedida = W
  naLegenda.value = new Set()
})

function clicar(b) {
  if (b.demais) {
    tudo.value = true
    return
  }
  emit('escolher', b.k)
}

function medir() {
  const el = mapa.value
  if (el) medida.value = { W: el.clientWidth || 800, H: el.clientHeight || 340 }
}
let obs = null
onMounted(() => {
  medir()
  if (typeof ResizeObserver !== 'undefined' && mapa.value) {
    obs = new ResizeObserver(medir)
    obs.observe(mapa.value)
  }
})
watch(mapa, el => {
  if (el && obs) {
    obs.disconnect()
    obs.observe(el)
  }
  nextTick(medir)
})
onBeforeUnmount(() => obs?.disconnect())
</script>
