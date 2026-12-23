<template>
  <svg v-if="valores.length > 1" class="mini" viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true">
    <path :d="`${linha} L100,28 L0,28 Z`" class="mini__area" />
    <path :d="linha" class="mini__linha" />
  </svg>
</template>

<script setup>
// Tendência no período, um ponto por dia. É só o desenho: os números ficam ao lado.
import { computed } from 'vue'

const props = defineProps({ valores: { type: Array, required: true } })
const linha = computed(() => {
  const maior = Math.max(...props.valores, 1)
  const passo = 100 / (props.valores.length - 1)
  return props.valores.map((v, i) => `${i ? 'L' : 'M'}${(i * passo).toFixed(1)},${(26 - (24 * v) / maior).toFixed(1)}`).join(' ')
})
</script>

<style scoped>
.mini {
  display: block;
  width: 100%;
  height: 28px;
}
.mini__area {
  fill: var(--cor-mini, var(--grave));
  opacity: 0.12;
}
.mini__linha {
  fill: none;
  stroke: var(--cor-mini, var(--grave));
  stroke-width: 2;
  stroke-linejoin: round;
  stroke-linecap: round;
  vector-effect: non-scaling-stroke;
}
</style>
