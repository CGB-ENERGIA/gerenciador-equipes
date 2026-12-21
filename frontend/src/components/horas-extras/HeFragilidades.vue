<template>
  <div id="s5" class="card">
    <h2>5. Pontos de fragilidade</h2>
    <div class="frag">
      <div v-for="f in itens" :key="f.t" class="fi" :class="f.sev"><b>{{ f.t }}</b><div class="d">{{ f.d }}</div></div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject } from 'vue'
import { fragilidades } from '../../utils/he/analise'

const he = inject('he')
const itens = computed(() => fragilidades(he.view))
</script>
