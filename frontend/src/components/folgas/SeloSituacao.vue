<template>
  <span class="selo" :style="{ background: status.cor, color: status.texto }">{{ status.rotulo }}</span>
</template>

<script setup>
import { computed } from 'vue'
import { statusDe } from '../../utils/alertas'

const props = defineProps({
  painel: { type: String, required: true },
  situacao: { type: String, required: true }
})
const status = computed(() => statusDe(props.painel, props.situacao))
</script>

<style scoped>
.selo {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}
</style>
