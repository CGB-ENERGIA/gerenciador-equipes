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
        :key="b.demais ? 'demais' : b.k"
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
        :key="b.demais ? 'demais' : b.k"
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
const tiles = computed(() => (soma.value ? layoutDoMapa(base.value.blocos, medida.value.W, medida.value.H) : []))
const semNome = computed(() => tiles.value.filter(b => !b.cabeNome))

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
