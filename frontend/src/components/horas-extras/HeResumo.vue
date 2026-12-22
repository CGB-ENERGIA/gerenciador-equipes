<template>
  <div id="s1" class="card">
    <h2>1. Resumo</h2>
    <div id="kpis" class="kpis">
      <HeKpi anima rotulo="HE considerada (líquida)" :sub="meta.pessoas ? rotuloPct(pctGeral) + ' da meta do período' : 'soma dos dias, com faltas e atrasos abatidos'">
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
      <HeKpi
        anima
        :rotulo="'Meta de HE · ' + mesRotulo"
        :valor="meta.pessoas ? fmt(meta.real) + ' de ' + fmt(meta.meta) : 'Sem meta'"
        :sub="subMeta"
        :data-st="meta.pessoas ? (meta.real > meta.meta ? 'bad' : 'ok') : null"
        :data-sttxt="meta.pessoas ? (meta.real > meta.meta ? 'acima da meta' : 'dentro da meta') : null"
      />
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
import HeHora from './HeHora.vue'
import HeKpi from './HeKpi.vue'
import { N, dbr, fmt, pc } from '../../utils/he/formato'
import { metaPorGrupo, pctDaMeta, resumoDaMeta, rotuloPct } from '../../utils/he/metas'

const he = inject('he')
const v = computed(() => he.view)
const comHE = computed(() => v.value.colabs.filter(c => c.total > 0))
const negativos = computed(() => v.value.colabs.filter(c => c.total < 0))
const somaNeg = computed(() => negativos.value.reduce((a, c) => a + c.total, 0))
const meta = computed(() => resumoDaMeta(v.value.colabs, he.partesMeta))
const pctGeral = computed(() => pctDaMeta(meta.value.real, meta.value.meta))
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
