<template>
  <div class="grola g100">
    <div
      v-for="g in grupos"
      :key="g.nome"
      class="ghb"
      :class="{ sel: marcados.includes(g.nome) }"
      :title="`${g.nome}: ${fmt(g.real)} de ${fmt(g.meta)} · ${N(g.pessoas)} pessoa(s)`"
      tabindex="0"
      role="button"
      @click="$emit('escolher', g.nome)"
      @keydown.enter.prevent="$emit('escolher', g.nome)"
      @keydown.space.prevent="$emit('escolher', g.nome)"
    >
      <span class="nm">{{ g.nome }}</span>
      <div class="tr"><i :style="{ width: Math.max(0, Math.min(100, g.pct)) + '%', background: COR[situacaoDaMeta(g.pct)] }" /></div>
      <span class="vv"><span class="tag" :class="situacaoDaMeta(g.pct)">{{ rotuloPct(g.pct) }}</span></span>
    </div>
  </div>
</template>

<script setup>
import { N, fmt } from '../../utils/he/formato'
import { rotuloPct, situacaoDaMeta } from '../../utils/he/metas'

defineProps({
  grupos: { type: Array, required: true },
  marcados: { type: Array, default: () => [] }
})
defineEmits(['escolher'])
const COR = { ok: 'var(--pos)', alm: 'var(--alm)', bad: 'var(--bad)' }
</script>
