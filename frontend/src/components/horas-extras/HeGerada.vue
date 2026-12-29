<template>
  <div id="s8" class="card">
    <h2>8. Horas geradas e compensadas</h2>
    <div class="note" style="margin-bottom: 8px">
      Pelo saldo de cada dia (HTRAB − HBASE, com o abono cobrindo o que faltou) acima de 10 minutos. <b>Gerada</b>: dias com mais horas que a base. <b>Compensada</b>: dias com menos horas que a base. O saldo de cada colaborador é gerada − compensada: <b>banco positivo</b> soma quem ficou com saldo a favor; <b>banco negativo</b>, quem ficou devendo horas.
    </div>
    <div id="ger" class="kpis">
      <HeKpi rotulo="Hora gerada" :valor="fmt(T.ger)" sub="dias acima da base" />
      <HeKpi rotulo="Hora compensada" :valor="fmt(T.comp)" sub="dias abaixo da base" />
      <HeKpi rotulo="Banco positivo" :valor="fmt(pos.reduce((a, v) => a + v, 0))" :sub="`${N(pos.length)} colaboradores com saldo a favor`" />
      <HeKpi rotulo="Banco negativo" :valor="fmt(-neg.reduce((a, v) => a + v, 0))" :sub="`${N(neg.length)} colaboradores devendo horas`" />
      <HeKpi rotulo="Saldo líquido" :valor="(T.ger - T.comp < 0 ? '−' : '') + fmt(Math.abs(T.ger - T.comp))" sub="gerada − compensada, todos juntos" />
    </div>
  </div>
</template>

<script setup>
import { computed, inject } from 'vue'
import HeKpi from './HeKpi.vue'
import { N, fmt } from '../../utils/he/formato'

const he = inject('he')
const T = computed(() => he.view.T)
const sd = computed(() => he.view.colabs.map(c => (c.ger || 0) - (c.comp || 0)))
const pos = computed(() => sd.value.filter(v => v > 0))
const neg = computed(() => sd.value.filter(v => v < 0))
</script>
