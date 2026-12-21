<template>
  <div class="kpi">
    <div ref="el" class="v" :class="{ 'he-troca': animando }">
      <slot name="valor">{{ valor }}</slot>
      <span v-if="animando" class="t-subtle-number is-animating he-troca-cima" :style="{ '--subtle-dir': sentido, color: cor }" aria-hidden="true">
        <template v-for="(c, i) in letras" :key="i">
          <template v-if="c.igual">{{ c.novo }}</template>
          <span v-else class="t-subtle-slot">
            <span v-if="c.velho != null" class="t-subtle-old">{{ c.velho }}</span>
            <span class="t-subtle-new">{{ c.novo }}</span>
          </span>
        </template>
      </span>
    </div>
    <div class="l">
      {{ rotulo }}<template v-if="sub || $slots.sub"><br /><slot name="sub">{{ sub }}</slot></template>
    </div>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({
  anima: { type: Boolean, default: false }, // troca sutil do número (indicadores do Resumo)
  rotulo: { type: String, default: '' },
  valor: { type: [String, Number], default: '' },
  sub: { type: String, default: '' }
})

const el = ref(null)
const animando = ref(false)
const letras = ref([])
const sentido = ref('1')
const cor = ref('')
let anterior = null
let observador = null
let timer = 0

const num = s => parseFloat(String(s).replace(/\./g, '').replace(',', '.')) || 0
const semAnimacao = () => typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches

// texto do valor sem a cópia animada (que fica por cima e some quando a troca termina) nem comentários
function texto() {
  if (!el.value) return ''
  let t = ''
  for (const n of el.value.childNodes) {
    if (n.nodeType === 8 || (n.classList && n.classList.contains('he-troca-cima'))) continue
    t += n.textContent
  }
  return t.trim()
}

function confere() {
  const novo = texto()
  const velho = anterior
  anterior = novo
  if (velho == null || velho === novo || semAnimacao()) return
  const mesmo = velho.length === novo.length
  sentido.value = num(novo) >= num(velho) ? '1' : '-1'
  letras.value = [...novo].map((c, i) => ({ novo: c, igual: mesmo && velho[i] === c, velho: mesmo ? velho[i] : null }))
  cor.value = getComputedStyle(el.value).color
  animando.value = true
  clearTimeout(timer)
  timer = setTimeout(() => (animando.value = false), 480)
}

onMounted(() => {
  anterior = texto()
  if (!props.anima || typeof MutationObserver === 'undefined') return
  observador = new MutationObserver(confere)
  observador.observe(el.value, { childList: true, subtree: true, characterData: true })
})
onBeforeUnmount(() => {
  observador?.disconnect()
  clearTimeout(timer)
})
</script>

<style>
.he-raiz .kpi .v{position:relative}
.he-raiz .kpi .v.he-troca{color:transparent}
.he-raiz .kpi .v.he-troca>:not(.he-troca-cima){visibility:hidden}
.he-raiz .kpi .v .he-troca-cima{position:absolute;left:0;top:0}
</style>
