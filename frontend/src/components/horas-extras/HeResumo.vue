<template>
  <div id="s1" class="card">
    <h2>1. Resumo</h2>
    <div id="kpis" class="kpis">
      <HeKpi anima rotulo="HE considerada (líquida)" sub="soma dos dias, com os negativos abatidos">
        <template #valor><HeHora :m="v.T.total" /></template>
      </HeKpi>
      <HeKpi
        anima
        rotulo="Colaboradores com HE"
        :valor="`${comHE.length} de ${v.colabs.length}`"
        :sub="pc(comHE.length, v.colabs.length) + ' do efetivo'"
      />
      <HeKpi
        anima
        rotulo="Com saldo a compensar"
        :valor="N(negativos.length)"
        :sub="'HE líquida negativa: ' + fmt(somaNeg)"
        :data-st="negativos.length > 0 ? 'bad' : 'ok'"
        :data-sttxt="negativos.length > 0 ? 'atenção' : 'em dia'"
      />
      <HeKpi
        anima
        rotulo="Média por colaborador com HE"
        :valor="fmt(comHE.length ? Math.round(comHE.reduce((a, c) => a + c.total, 0) / comHE.length) : 0)"
      />
      <HeKpi anima rotulo="Dias com HE" :valor="N(v.T.diasHE)" />
    </div>
  </div>
</template>

<script setup>
import { computed, inject } from 'vue'
import HeHora from './HeHora.vue'
import HeKpi from './HeKpi.vue'
import { N, fmt, pc } from '../../utils/he/formato'

const he = inject('he')
const v = computed(() => he.view)
const comHE = computed(() => v.value.colabs.filter(c => c.total > 0))
const negativos = computed(() => v.value.colabs.filter(c => c.total < 0))
const somaNeg = computed(() => negativos.value.reduce((a, c) => a + c.total, 0))
</script>
