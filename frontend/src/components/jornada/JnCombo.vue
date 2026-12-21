<template>
  <span class="cb" :class="{ open: aberto, on: ligado }">
    <input
      ref="campo"
      type="text"
      autocomplete="off"
      spellcheck="false"
      :value="texto"
      :title="dica"
      :aria-label="rotulo"
      @focus="aoFocar"
      @input="aoDigitar"
      @blur="aoSair"
      @keydown="aoTecla"
    >
    <div class="cbl" @mousedown.prevent="aoEscolher">
      <template v-if="itens.length">
        <div
          v-for="(o, i) in itens"
          :key="o.v"
          :data-v="o.v"
          :title="o.v || o.t"
          :class="{ sel: marcado(o.v), hl: i === realce }"
        >
          <i v-if="multi && o.v !== ''" class="ck">{{ marcado(o.v) ? '✔' : '' }}</i>{{ o.t }}
        </div>
        <div v-if="multi && digitado && termo && itens.some(o => o.v !== '')" class="dica">
          Enter marca os {{ itens.filter(o => o.v !== '').length }} exibidos
        </div>
      </template>
      <div v-else class="vz">nada encontrado</div>
    </div>
  </span>
</template>

<script setup>
import { computed, ref } from 'vue'

// Campo que parece a lista suspensa de sempre mas deixa digitar para filtrar; com `multi` marca várias opções.
const props = defineProps({
  opcoes: { type: Array, default: () => [] }, // [{ v, t }]; v '' = "todos"
  modelo: { type: [Array, String], default: '' },
  multi: { type: Boolean, default: false },
  rotulo: { type: String, default: '' },
  neutro: { type: String, default: '' } // valor que não conta como filtro ligado (ex.: o mês)
})
const emit = defineEmits(['update:modelo'])

const campo = ref(null)
const aberto = ref(false)
const digitado = ref(false)
const entrada = ref('')
const realce = ref(-1)

const nrm = s =>
  String(s || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9 ]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()

const valores = computed(() => (props.multi ? props.modelo : []))
const marcado = v => (props.multi ? (v === '' ? !valores.value.length : valores.value.includes(v)) : v === props.modelo)
const rot = () => {
  if (!props.multi) return props.opcoes.find(o => o.v === props.modelo)?.t || ''
  const v = valores.value
  if (!v.length) return props.opcoes[0]?.t || ''
  if (v.length === 1) return props.opcoes.find(o => o.v === v[0])?.t || v[0]
  return v.length + ' selecionados'
}
const texto = computed(() => (aberto.value && digitado.value ? entrada.value : rot()))
const dica = computed(() => (props.multi && valores.value.length ? valores.value.join('\n') : rot()))
const ligado = computed(() => (props.multi ? valores.value.length > 0 : props.modelo !== props.neutro && !!props.modelo))
const termo = computed(() => (digitado.value ? nrm(entrada.value) : ''))
const itens = computed(() => props.opcoes.filter(o => !termo.value || nrm(o.t).includes(termo.value)))

function abrir() {
  aberto.value = true
  realce.value = itens.value.findIndex(o => marcado(o.v))
}
function fechar() {
  aberto.value = false
  digitado.value = false
  entrada.value = ''
}
function aoFocar() {
  digitado.value = false
  abrir()
  campo.value?.select()
}
function aoDigitar(ev) {
  digitado.value = true
  entrada.value = ev.target.value
  abrir()
}
function aoSair() {
  setTimeout(() => {
    if (document.activeElement !== campo.value) fechar()
  }, 120)
}
function escolhe(v) {
  if (props.multi) {
    let a = [...valores.value]
    if (v === '') a = []
    else a = a.includes(v) ? a.filter(x => x !== v) : [...a, v]
    emit('update:modelo', a)
    if (v === '') {
      fechar()
      campo.value?.blur()
    } else {
      digitado.value = false
      entrada.value = ''
      abrir()
    }
    return
  }
  if (props.modelo !== v) emit('update:modelo', v)
  fechar()
  campo.value?.blur()
}
function aoEscolher(ev) {
  const x = ev.target.closest('div[data-v]')
  if (x) escolhe(x.dataset.v)
}
function aoTecla(ev) {
  const d = itens.value
  if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
    ev.preventDefault()
    if (!aberto.value) abrir()
    realce.value = Math.max(0, Math.min(d.length - 1, realce.value + (ev.key === 'ArrowDown' ? 1 : -1)))
  } else if (ev.key === 'Enter') {
    ev.preventDefault()
    if (props.multi && digitado.value && entrada.value.trim()) {
      const vs = d.map(o => o.v).filter(v => v !== '')
      if (vs.length) {
        emit('update:modelo', [...new Set([...valores.value, ...vs])])
        fechar()
        campo.value?.blur()
      }
      return
    }
    const x = d[realce.value >= 0 ? realce.value : 0]
    if (x) escolhe(x.v)
  } else if (ev.key === 'Escape') {
    fechar()
    campo.value?.blur()
  }
}
</script>
