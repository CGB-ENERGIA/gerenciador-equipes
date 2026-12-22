<template>
  <div v-if="!itens.length" class="note">Sem dados no recorte.</div>
  <template v-else>
    <div
      v-for="i in itens"
      :key="i.k"
      class="ghb"
      :class="{ sel: marcado(i.k), commeta: i.pct != null }"
      :style="{ '--cc': i.cor }"
      :title="`${i.nome}: ${formato(i.v)}`"
      tabindex="0"
      role="button"
      @click="$emit('escolher', i.k)"
      @keydown.enter.prevent="$emit('escolher', i.k)"
      @keydown.space.prevent="$emit('escolher', i.k)"
    >
      <span class="nm">{{ i.nome }}</span>
      <div class="tr"><i :style="{ width: (Math.abs(i.v) / mx) * 100 + '%', minWidth: (i.v ? 8 : 0) + 'px', background: i.cor }" /></div>
      <span class="vv">{{ formato(i.v) }}</span>
      <span v-if="i.pct != null" class="vv"><span class="tag" :class="situacaoDaMeta(i.pct)" title="Quanto usou da meta">{{ rotuloPct(i.pct) }}</span></span>
    </div>
  </template>
</template>

<script setup>
import { computed } from 'vue'
import { fmt } from '../../utils/he/formato'
import { rotuloPct, situacaoDaMeta } from '../../utils/he/metas'

const props = defineProps({
  itens: { type: Array, required: true },
  selecionado: { type: [Array, String], default: null },
  formato: { type: Function, default: v => fmt(v) }
})
defineEmits(['escolher'])
const marcado = k => (Array.isArray(props.selecionado) ? props.selecionado.includes(k) : props.selecionado === k)
const mx = computed(() => Math.max(1, ...props.itens.map(i => Math.abs(i.v))))
</script>
