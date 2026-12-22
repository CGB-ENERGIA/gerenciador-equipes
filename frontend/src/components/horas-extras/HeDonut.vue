<template>
  <div v-if="!soma" class="note">Sem HE positiva no recorte.</div>
  <div v-else class="gdon" :class="{ temsel: tem }">
    <svg viewBox="0 0 150 150" role="img">
      <circle :cx="cx" :cy="cy" :r="(R + r) / 2" fill="none" stroke="var(--line)" :stroke-width="R - r" opacity=".4" />
      <path
        v-for="a in arcos"
        :key="a.k"
        class="arc"
        :class="{ sel: a.sel, so: pos.length === 1 }"
        :fill="a.cor"
        :d="a.d"
        tabindex="0"
        :aria-label="a.rotulo"
        @click="$emit('escolher', a.k)"
        @keydown.enter.prevent="$emit('escolher', a.k)"
        @keydown.space.prevent="$emit('escolher', a.k)"
      >
        <title>{{ a.rotulo }}</title>
      </path>
      <text :x="cx" :y="cy - 2" text-anchor="middle" style="fill: var(--ink); font-weight: 700; font-size: 15px">{{ horas(centro ?? soma) }}</text>
      <text :x="cx" :y="cy + 13" text-anchor="middle" style="fill: var(--mut); font-size: 10px">{{ centro == null ? 'positiva' : rotuloCentro }}</text>
    </svg>
    <div class="gleg">
      <div
        v-for="i in pos"
        :key="i.k"
        class="it"
        :class="{ sel: marcado(i.k) }"
        :style="{ '--cc': i.cor }"
        tabindex="0"
        role="button"
        @click="$emit('escolher', i.k)"
        @keydown.enter.prevent="$emit('escolher', i.k)"
        @keydown.space.prevent="$emit('escolher', i.k)"
      >
        <i :style="{ background: i.cor }" />
        <span class="n">{{ i.nome }}</span>
        <span class="v">{{ pc(i.v, soma) }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { fmt, horas, pc } from '../../utils/he/formato'

const props = defineProps({
  itens: { type: Array, required: true },
  selecionado: { type: [Array, String], default: null },
  centro: { type: Number, default: null },
  rotuloCentro: { type: String, default: '' }
})
defineEmits(['escolher'])

const R = 62
const r = 38
const cx = 75
const cy = 75
const marcado = k => (Array.isArray(props.selecionado) ? props.selecionado.includes(k) : props.selecionado === k)
const pos = computed(() => props.itens.filter(i => i.v > 0))
const soma = computed(() => pos.value.reduce((a, i) => a + i.v, 0))
const tem = computed(() => pos.value.some(i => marcado(i.k)))
const arcos = computed(() => {
  let ang = -Math.PI / 2
  return pos.value.map(i => {
    const a = (i.v / soma.value) * Math.PI * 2
    const a0 = ang
    const a1 = ang + Math.min(a, Math.PI * 2 - 0.01)
    ang += a
    const P = (rad, t) => `${(cx + rad * Math.cos(t)).toFixed(2)},${(cy + rad * Math.sin(t)).toFixed(2)}`
    const gr = a1 - a0 > Math.PI ? 1 : 0
    return {
      k: i.k,
      cor: i.cor,
      sel: marcado(i.k),
      rotulo: `${i.nome}: ${fmt(i.v)} · ${pc(i.v, soma.value)}`,
      d: `M${P(R, a0)} A${R},${R} 0 ${gr} 1 ${P(R, a1)} L${P(r, a1)} A${r},${r} 0 ${gr} 0 ${P(r, a0)} Z`
    }
  })
})
</script>
