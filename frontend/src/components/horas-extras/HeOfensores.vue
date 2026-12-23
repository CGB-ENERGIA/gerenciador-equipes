<template>
  <div id="s4">
    <div class="he-ranks">
      <HeRanking titulo="4. Maiores saldos de HE" :nota="nota" :colabs="base" :valor="vs" :parte="parte" :pct="pct" />
      <HeRanking titulo="Mais horas negativas" :nota="nota" :colabs="base" :valor="vs" :parte="parte" :pct="pct" negativas />
    </div>
    <details id="tblWrap">
      <summary style="cursor: pointer; font-weight: 600; margin: 6px 0">Tabela detalhada, com filiação e dias com HE</summary>
      <div class="row" style="margin-bottom: 8px">
        <label style="flex-direction: row; align-items: center; gap: 6px"><input v-model="semHE" type="checkbox" /> incluir quem não teve HE</label>
      </div>
      <div class="tbl" style="max-height: 640px">
        <table>
          <thead>
            <tr>
              <th v-for="[k, n, c] in COLS" :key="k" :class="c || ''" style="cursor: pointer" @click="ordenar(k)">{{ n }}{{ k === he.sortK ? (he.sortDir < 0 ? ' ▼' : ' ▲') : '' }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(c, i) in linhas.slice(0, 3000)" :key="c.chapa" tabindex="0" :data-ch="c.chapa" @click="modal.detalhe(c.chapa)" @keydown.enter.prevent="modal.detalhe(c.chapa)">
              <td>{{ i + 1 }}</td><td>{{ c.chapa }}</td><td>{{ c.nome }}</td><td>{{ c.funcao }}</td><td>{{ c.ci.base }}</td><td>{{ c.ci.setor }}</td><td>{{ c.ci.sup }}</td><td>{{ c.ci.coord }}</td><td>{{ c.ci.eq }}</td>
              <td v-for="k in ['ent', 'alm', 'sai']" :key="k" class="num" :class="{ zero: !c[k] }"><HeHora :m="c[k]" /></td>
              <td class="num" :class="{ zero: !c.fal }"><HeHora :m="c.fal" /></td>
              <td class="num"><b><HeHora :m="c.total" /></b></td>
              <td class="num"><HeHora v-if="parte(c) != null" :m="parte(c)" /><span v-else class="zero">—</span></td>
              <td class="num"><span v-if="pct(c) == null" class="zero">—</span><span v-else class="tag" :class="situacaoDaMeta(pct(c))">{{ rotuloPct(pct(c)) }}</span></td>
              <td class="num"><span v-if="!c.total" class="zero">—</span><span v-else class="tag" :class="c.total > 0 ? 'ok' : 'bad'">{{ diasDe(c.total).texto }}</span></td>
              <td><span class="dot" :style="{ background: `var(${CORES[origemPrincipal(c)]})` }" />{{ origemPrincipal(c) }}</td>
              <td class="num">{{ c.diasHE }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="note">
        {{ linhas.length }} colaboradores{{ semHE ? '' : ' com HE ou saldo a compensar' }}{{ he.periodo ? ' em ' + NOMES_ORIGEM[he.periodo].toLowerCase() : '' }}. Clique no cabeçalho para ordenar e na linha para ver o detalhe dia a dia.
      </div>
    </details>
  </div>
</template>

<script setup>
import { computed, inject, ref } from 'vue'
import HeHora from './HeHora.vue'
import HeRanking from './HeRanking.vue'
import { NOMES_ORIGEM, diasDe, fmt, origemPrincipal } from '../../utils/he/formato'
import { pctDaMeta, rotuloPct, situacaoDaMeta } from '../../utils/he/metas'

const he = inject('he')
const modal = inject('modalHE')
const semHE = ref(false)

const COLS = [['_rank', '#'], ['chapa', 'Chapa'], ['nome', 'Colaborador'], ['funcao', 'Função'], ['_base', 'Base'], ['_setor', 'Setor'], ['_sup', 'Supervisor / responsável'], ['_coord', 'Coordenador'], ['_eq', 'Equipe'], ['ent', 'Entrada', 'num'], ['alm', 'Almoço', 'num'], ['sai', 'Saída', 'num'], ['fal', 'Falta', 'num'], ['total', 'Total HE', 'num'], ['_meta', 'Meta', 'num'], ['_pct', '% da meta', 'num'], ['_dias', 'Dias (8 h = 1)', 'num'], ['_orig', 'Origem principal'], ['diasHE', 'Dias c/ HE', 'num']]
const TEXTO = ['_rank', 'nome', 'chapa', 'funcao', '_orig', '_base', '_setor', '_sup', '_coord', '_eq']
const CORES = { Saída: '--sai', Entrada: '--ent', Almoço: '--alm' }

const vs = c => (he.periodo ? c[he.periodo] : c.total)
const parte = c => (he.partesMeta.has(c.chapa) ? Math.round(he.partesMeta.get(c.chapa)) : null)
const pct = c => (parte(c) == null ? null : pctDaMeta(c.total, parte(c)))
const daBase = c => !he.periodoBase || c.ci.base === he.periodoBase
const colabs = computed(() => he.view.colabs)
const base = computed(() => colabs.value.filter(daBase))
const lista = computed(() => (semHE.value ? base.value : base.value.filter(c => vs(c) !== 0)))
const nota = computed(() => (he.periodo ? `· só ${NOMES_ORIGEM[he.periodo]}` : '· geral') + (he.periodoBase ? ` · base ${he.periodoBase}` : ''))

const val = c => ({ _rank: -c.total, _dias: c.total, _orig: origemPrincipal(c), _base: c.ci.base, _setor: c.ci.setor, _sup: c.ci.sup, _coord: c.ci.coord, _eq: c.ci.eq, _meta: parte(c) ?? -1, _pct: Math.min(pct(c) ?? -1e12, 1e12) })[he.sortK] ?? c[he.sortK]
const linhas = computed(() =>
  lista.value.slice().sort((a, b) => {
    const x = val(a), y = val(b)
    return (typeof x === 'string' ? String(x).localeCompare(y, 'pt-BR') : x - y) * he.sortDir
  })
)
function ordenar(k) {
  if (he.sortK === k) he.sortDir *= -1
  else {
    he.sortK = k
    he.sortDir = TEXTO.includes(k) ? 1 : -1
  }
}
</script>
