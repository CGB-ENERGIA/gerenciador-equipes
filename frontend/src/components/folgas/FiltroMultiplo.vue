<template>
  <q-select
    ref="campo"
    :model-value="modelValue"
    :options="visiveis"
    :label="rotulo"
    :title="modelValue.join(', ')"
    multiple
    dense
    outlined
    use-input
    input-debounce="0"
    class="filtro"
    :class="{ 'filtro--ativo': modelValue.length }"
    popup-content-class="filtro__lista"
    @filter="filtrar"
    @keydown.enter.prevent="marcarExibidos"
    @update:model-value="v => emit('update:modelValue', v || [])"
  >
    <template #selected>
      <span v-if="modelValue.length" class="filtro__texto">
        {{ modelValue.length === 1 ? modelValue[0] : `${modelValue.length} marcados` }}
      </span>
    </template>
    <template #option="{ itemProps, opt, selected, toggleOption }">
      <q-item v-bind="itemProps" dense>
        <q-item-section side>
          <q-checkbox dense :model-value="selected" @update:model-value="toggleOption(opt)" />
        </q-item-section>
        <q-item-section>{{ opt }}</q-item-section>
      </q-item>
    </template>
  </q-select>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  modelValue: { type: Array, required: true },
  opcoes: { type: Array, required: true },
  rotulo: { type: String, required: true }
})
const emit = defineEmits(['update:modelValue'])

const campo = ref(null)
const busca = ref('')
const semAcento = t => String(t).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
const visiveis = computed(() => props.opcoes.filter(o => semAcento(o).includes(semAcento(busca.value))))

function filtrar(texto, atualizar) {
  atualizar(() => {
    busca.value = texto
  })
}

// Enter marca todos os itens que estão na lista
function marcarExibidos() {
  emit('update:modelValue', [...new Set([...props.modelValue, ...visiveis.value])])
  campo.value.updateInputValue('')
  campo.value.hidePopup()
}
</script>

<style scoped>
.filtro {
  width: 172px;
}
.filtro__texto {
  max-width: 100px;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
</style>
