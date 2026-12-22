<template>
  <div class="gleg2">
    <span v-for="p in partes" :key="p.k"><i :style="{ background: p.cor }" />{{ p.nome }}</span>
  </div>
  <div v-if="!linhas.length" class="note">Sem dados no recorte.</div>
  <div v-else class="grola g100">
    <div
      v-for="l in linhas"
      :key="l.chave"
      class="ghb"
      :class="{ sel: marcado(l.chave) }"
      :title="l.nome"
      tabindex="0"
      role="button"
      @click="$emit('escolher', l.chave)"
      @keydown.enter.prevent="$emit('escolher', l.chave)"
      @keydown.space.prevent="$emit('escolher', l.chave)"
    >
      <span class="nm">{{ l.nome }}</span>
      <div class="tr">
        <i
          v-for="p in visiveis(l)"
          :key="p.k"
          :style="{ width: (l[p.k] / total(l)) * 100 + '%', background: p.cor }"
          :title="`${p.nome}: ${fmt(l[p.k])} · ${pc(l[p.k], total(l))}`"
        >{{ (l[p.k] / total(l)) * 100 >= 15 ? Math.round((l[p.k] / total(l)) * 100) + '%' : '' }}</i>
      </div>
      <span class="vv">{{ horas(l.total ?? total(l)) }}</span>
    </div>
  </div>
</template>

<script setup>
import { fmt, horas, pc } from '../../utils/he/formato'

const props = defineProps({
  linhas: { type: Array, required: true },
  partes: { type: Array, required: true },
  selecionado: { type: [Array, String], default: null }
})
defineEmits(['escolher'])
const marcado = k => (Array.isArray(props.selecionado) ? props.selecionado.includes(k) : props.selecionado === k)
const total = l => props.partes.reduce((a, p) => a + Math.max(0, l[p.k]), 0)
const visiveis = l => props.partes.filter(p => l[p.k] > 0)
</script>
