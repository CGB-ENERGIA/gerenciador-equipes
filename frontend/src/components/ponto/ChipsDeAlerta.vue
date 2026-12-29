<template>
  <!-- os alertas com quantas pessoas têm cada um: clicar filtra. As folgas do mês ficam à parte e aparecem sempre -->
  <div class="grupos">
    <div v-for="g in grupos" :key="g.titulo" class="grupo">
      <span class="grupo__titulo">{{ g.titulo }}</span>
      <q-chip
        v-for="c in g.itens"
        :key="c.codigo"
        :clickable="c.n > 0"
        :class="{ apagado: c.n === 0 || (escolhido && !combina(c.codigo)) }"
        :color="escolhido === c.codigo ? 'primary' : `${cor(c.codigo)}-2`"
        :text-color="escolhido === c.codigo ? 'white' : `${cor(c.codigo)}-10`"
        @click="c.n && $emit('escolher', escolhido === c.codigo ? '' : c.codigo)"
      >
        {{ artigos?.[c.codigo] || c.codigo }}: <b class="q-ml-xs">{{ c.n }}</b>
      </q-chip>
      <span v-if="!g.itens.length" class="text-caption">{{ vazio }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { CODIGOS_DE_FOLGA } from '../../utils/ponto/folga'

const props = defineProps({
  codigos: { type: Array, required: true }, // [{ codigo, n }]
  escolhido: { type: String, default: '' },
  artigos: { type: Object, default: () => ({}) },
  graves: { type: Set, required: true },
  vazio: { type: String, default: 'Nenhum alerta.' }
})
defineEmits(['escolher'])

const combina = c => (props.escolhido === 'graves' ? props.graves.has(c) : c === props.escolhido)
const cor = c => (props.graves.has(c) ? 'red' : c === 'folga_acima' ? 'blue' : 'orange')
const grupos = computed(() => [
  { titulo: 'Folgas do mês', itens: CODIGOS_DE_FOLGA.map(codigo => props.codigos.find(c => c.codigo === codigo) || { codigo, n: 0 }) },
  { titulo: 'Ponto', itens: props.codigos.filter(c => !CODIGOS_DE_FOLGA.includes(c.codigo)) }
])
</script>

<style scoped>
.grupos {
  display: grid;
  gap: 6px;
}
.grupo {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 2px 4px;
}
.grupo__titulo {
  min-width: 104px;
  font-size: 12.5px;
  font-weight: 700;
  opacity: 0.75;
}
.apagado {
  opacity: 0.45;
}
</style>
