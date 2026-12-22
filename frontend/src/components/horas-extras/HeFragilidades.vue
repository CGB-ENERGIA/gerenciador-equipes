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
import { N, fmt } from '../../utils/he/formato'

const he = inject('he')
const itens = computed(() => {
  const lista = fragilidades(he.view)
  if (he.periodo) return lista
  const com = he.view.colabs.filter(c => he.partesMeta.has(c.chapa))
  if (!com.length) return lista
  const acima = com.filter(c => c.total > he.partesMeta.get(c.chapa))
  const excedente = acima.reduce((a, c) => a + c.total - he.partesMeta.get(c.chapa), 0)
  return [
    {
      sev: acima.length > com.length * 0.1 ? 'alta' : 'info',
      t: `Meta: ${N(acima.length)} de ${N(com.length)} pessoas passaram da meta do período`,
      d: `Juntas, excederam ${fmt(Math.round(excedente))}. Meta de cada pessoa = meta do coordenador ÷ pessoas dele.`
    },
    ...lista
  ]
})
</script>
