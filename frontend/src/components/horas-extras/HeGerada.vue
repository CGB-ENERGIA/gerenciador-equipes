<template>
  <div id="s8" class="card">
    <h2>8. Horas geradas e compensadas</h2>
    <div class="note" style="margin-bottom: 8px">
      Pelo saldo de cada dia (HTRAB − HBASE, com o abono cobrindo o que faltou) acima de 10 minutos. Cada hora conta no próprio dia, como no RM: a madrugada não vai para a véspera. <b>Gerada</b>: dias com mais horas que a base. <b>Compensada</b>: dias com menos horas que a base. O saldo de cada colaborador é gerada − compensada: <b>banco positivo</b> soma quem ficou com saldo a favor; <b>banco negativo</b>, quem ficou devendo horas.
    </div>
    <div id="ger" class="kpis">
      <HeKpi rotulo="Hora gerada" :valor="fmt(s.gerada)" sub="dias acima da base" />
      <HeKpi rotulo="Hora compensada" :valor="fmt(s.compensada)" sub="dias abaixo da base" />
      <HeKpi rotulo="Banco positivo" :valor="fmt(s.positivo)" :sub="`${N(s.nPositivo)} colaboradores com saldo a favor`" />
      <HeKpi rotulo="Banco negativo" :valor="fmt(s.negativo)" :sub="`${N(s.nNegativo)} colaboradores devendo horas`" />
      <HeKpi rotulo="Saldo líquido" :valor="fmt(s.saldo)" sub="gerada − compensada, todos juntos" />
    </div>
  </div>
</template>

<script setup>
import { computed, inject } from 'vue'
import HeKpi from './HeKpi.vue'
import { saldos } from '../../utils/he/analise'
import { N, fmt } from '../../utils/he/formato'

const he = inject('he')
const s = computed(() => saldos(he.view.colabs))
</script>
