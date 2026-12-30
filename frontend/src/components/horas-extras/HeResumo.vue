<template>
  <div id="s1" class="card">
    <h2>1. Resumo</h2>
    <div id="kpis" class="kpis">
      <HeKpi anima rotulo="Gerada" :valor="fmt(s.gerada)" :sub="'horas a mais que a jornada · ' + N(v.T.diasHE) + ' dias com HE'" />
      <HeKpi anima rotulo="Compensada" :valor="fmt(s.compensada)" sub="faltas e atrasos sem abono" />
      <HeKpi anima rotulo="Positivo" :valor="fmt(s.positivo)" :sub="N(s.nPositivo) + ' colaboradores com saldo a favor'" />
      <HeKpi anima rotulo="Negativo" :valor="fmt(s.negativo)" :sub="N(s.nNegativo) + ' colaboradores devendo horas'" />
      <HeKpi
        anima
        rotulo="Média por colaborador com HE"
        :valor="fmt(comHE.length ? Math.round(comHE.reduce((a, c) => a + c.total, 0) / comHE.length) : 0)"
        :sub="`${N(comHE.length)} de ${N(v.colabs.length)} colaboradores com HE (${pc(comHE.length, v.colabs.length)})`"
      />
      <HeKpi
        anima
        :rotulo="'Meta de HE · ' + mesRotulo"
        :valor="meta.pessoas ? fmt(meta.real) + ' de ' + fmt(meta.meta) : 'Sem meta'"
        :sub="subMeta"
        :data-st="meta.pessoas ? (meta.real > meta.meta ? 'bad' : 'ok') : null"
        :data-sttxt="meta.pessoas ? (meta.real > meta.meta ? 'acima da meta' : 'dentro da meta') : null"
      />
    </div>
    <div class="note" style="margin-top: 8px">
      As mesmas contas do banco de horas do RM. Gerada − compensada = positivo − negativo = <b>saldo de {{ fmt(s.saldo) }}</b>.<template v-if="he.periodo"> Estes quatro valores são sempre do dia inteiro: o filtro de entrada, almoço ou saída só muda a média e a meta.</template>
      <template v-if="!he.periodo && meta.pessoas"> A meta usa esse saldo<template v-if="semMeta.n">, menos {{ fmt(semMeta.saldo) }} de {{ N(semMeta.n) }} pessoa(s) sem meta</template>.</template>
      <template v-if="faltando.dias">{{ ' ' }}<b>{{ fmt(faltando.minutos) }}</b> do saldo vêm de {{ N(faltando.dias) }} dias com batida faltando: o RM fecha o dia à meia-noite, então confira e lance a batida lá.</template>
    </div>
    <div v-if="porCoord.length" id="metaCoord" style="margin-top: 14px">
      <h3 style="margin: 0 0 4px">Meta por coordenador <span class="note">· {{ acima }} de {{ porCoord.length }} acima da meta · clique para filtrar</span></h3>
      <HeMetaBarras :grupos="porCoord" :marcados="he.sel.f_coord" @escolher="n => he.fSet('f_coord', n)" />
    </div>
    <div v-if="he.bruto" class="note" style="margin-top: 8px">
      <b>Dias provisórios:</b> de {{ dbr(he.bruto.bruto_de) }} a {{ dbr(he.bruto.bruto_ate) }} vêm do ponto bruto do relógio ({{ N(he.bruto.dias_bruto) }} dias de pessoa) e mudam quando o ponto tratado chegar. O ponto tratado vai até {{ he.bruto.tratado_ate ? dbr(he.bruto.tratado_ate) : '—' }}.
    </div>
  </div>
</template>

<script setup>
import HeMetaBarras from './HeMetaBarras.vue'
import { computed, inject } from 'vue'
import HeKpi from './HeKpi.vue'
import { batidasFaltando, saldos } from '../../utils/he/analise'
import { N, dbr, fmt, pc } from '../../utils/he/formato'
import { metaPorGrupo, resumoDaMeta } from '../../utils/he/metas'

const he = inject('he')
const v = computed(() => he.view)
const comHE = computed(() => v.value.colabs.filter(c => c.total > 0))
const s = computed(() => saldos(v.value.colabs))
const meta = computed(() => resumoDaMeta(v.value.colabs, he.partesMeta))
const semMeta = computed(() => {
  const fora = v.value.colabs.filter(c => !he.partesMeta.has(c.chapa))
  return { n: fora.length, saldo: fora.reduce((a, c) => a + c.saldo, 0) }
})
const faltando = computed(() => batidasFaltando(v.value.colabs))
const porCoord = computed(() => metaPorGrupo(v.value.colabs, he.partesMeta, ch => he.info(ch).coord))
const acima = computed(() => porCoord.value.filter(g => g.pct > 100).length)
const mesRotulo = computed(() => {
  const m = he.periodosMeta.map(p => p.mes.slice(5) + '/' + p.mes.slice(0, 4))
  return m.length > 1 ? m[0] + ' a ' + m[m.length - 1] : m[0] || ''
})
const subMeta = computed(() => {
  if (!meta.value.pessoas) return 'cadastre na aba Carga da base'
  return pc(meta.value.real, meta.value.meta) + ' da meta · ' + N(meta.value.pessoas) + ' pessoa(s) com meta'
})
</script>
