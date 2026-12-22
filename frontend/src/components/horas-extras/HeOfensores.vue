<template>
  <div id="s4" class="card">
    <h2>4. Maiores ofensores <span class="note">{{ nomeSel }}</span></h2>
    <div id="top10" style="margin-bottom: 14px" :style="exp ? { maxHeight: '640px', overflowY: 'auto' } : {}">
      <table v-if="top.length">
        <tbody>
          <tr v-for="(c, i) in top" :key="c.chapa" tabindex="0" :data-ch="c.chapa" @click="modal.detalhe(c.chapa)" @keydown.enter.prevent="modal.detalhe(c.chapa)">
            <td style="width: 30px">{{ i + 1 }}</td>
            <td>{{ c.nome }}<br /><span class="sub">{{ c.funcao }} · {{ c.ci.sup }}</span></td>
            <td class="num" style="width: 80px">
              <b><HeHora :m="vs(c)" /></b>
              <template v-if="!he.periodo && pct(c) != null"><br /><span class="tag" :class="situacaoDaMeta(pct(c))" :title="'Meta no período: ' + fmt(parte(c))">{{ rotuloPct(pct(c)) }} da meta</span></template>
            </td>
            <td class="num" style="width: 130px">
              <span v-if="!vs(c)" class="zero">—</span>
              <span v-else class="tag" :class="vs(c) > 0 ? 'ok' : 'bad'">{{ diasDe(vs(c)).texto }}</span>
            </td>
            <td style="width: 45%">
              <div v-if="vs(c) < 0" class="bar" :style="{ width: (-vs(c) / mx) * 100 + '%' }"><i style="width: 100%; background: var(--bad)" /></div>
              <div v-else-if="he.periodo" class="bar" :style="{ width: (vs(c) / mx) * 100 + '%' }"><i style="width: 100%" :style="{ background: `var(--${he.periodo})` }" /></div>
              <div v-else class="bar" :style="{ width: (c.total / mx) * 100 + '%' }">
                <i v-for="p in partes(c)" :key="p.k" :style="{ width: p.w + '%', background: p.cor }" />
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-else class="note">Ninguém com HE neste período no recorte atual.</div>
      <div class="note" style="margin-top: 4px">
        <span class="dot" style="background: var(--ent)" />Entrada &nbsp; <span class="dot" style="background: var(--alm)" />Almoço &nbsp; <span class="dot" style="background: var(--sai)" />Saída
      </div>
    </div>
    <div class="row" style="margin-bottom: 8px">
      <button class="pri" type="button" @click="exp = !exp">{{ exp ? 'Voltar ao Top 10' : 'Ver todos os colaboradores' }}</button>
      <label v-if="exp" style="flex-direction: row; align-items: center; gap: 6px"><input v-model="semHE" type="checkbox" /> incluir quem não teve HE</label>
    </div>
    <details id="tblWrap">
      <summary style="cursor: pointer; font-weight: 600; margin: 6px 0">Tabela detalhada, com filiação e dias com HE</summary>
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
        {{ linhas.length }} colaboradores{{ exp && semHE ? '' : ' com HE ou saldo a compensar' }}{{ he.periodo ? ' em ' + NOMES_ORIGEM[he.periodo].toLowerCase() : '' }}. Clique no cabeçalho para ordenar e na linha para ver o detalhe dia a dia.
      </div>
    </details>
  </div>
</template>

<script setup>
import { computed, inject, ref } from 'vue'
import HeHora from './HeHora.vue'
import { NOMES_ORIGEM, diasDe, fmt, origemPrincipal } from '../../utils/he/formato'
import { pctDaMeta, rotuloPct, situacaoDaMeta } from '../../utils/he/metas'

const he = inject('he')
const modal = inject('modalHE')
const exp = ref(false)
const semHE = ref(false)

const COLS = [['_rank', '#'], ['chapa', 'Chapa'], ['nome', 'Colaborador'], ['funcao', 'Função'], ['_base', 'Base'], ['_setor', 'Setor'], ['_sup', 'Supervisor / responsável'], ['_coord', 'Coordenador'], ['_eq', 'Equipe'], ['ent', 'Entrada', 'num'], ['alm', 'Almoço', 'num'], ['sai', 'Saída', 'num'], ['fal', 'Falta', 'num'], ['total', 'Total HE', 'num'], ['_meta', 'Meta', 'num'], ['_pct', '% da meta', 'num'], ['_dias', 'Dias (8 h = 1)', 'num'], ['_orig', 'Origem principal'], ['diasHE', 'Dias c/ HE', 'num']]
const TEXTO = ['_rank', 'nome', 'chapa', 'funcao', '_orig', '_base', '_setor', '_sup', '_coord', '_eq']
const CORES = { Saída: '--sai', Entrada: '--ent', Almoço: '--alm' }

const vs = c => (he.periodo ? c[he.periodo] : c.total)
const parte = c => (he.partesMeta.has(c.chapa) ? Math.round(he.partesMeta.get(c.chapa)) : null)
const pct = c => (parte(c) == null ? null : pctDaMeta(c.total, parte(c)))
const daBase = c => !he.periodoBase || c.ci.base === he.periodoBase
const colabs = computed(() => he.view.colabs)
const rk = computed(() => colabs.value.filter(c => vs(c) !== 0 && daBase(c)))
const lista = computed(() => (exp.value && semHE.value ? colabs.value.filter(daBase) : rk.value))
const top = computed(() => [...lista.value].sort((a, b) => vs(b) - vs(a)).slice(0, exp.value ? 3000 : 10))
const mx = computed(() => Math.max(1, ...top.value.map(c => Math.abs(vs(c)))))
const nomeSel = computed(() => (he.periodo ? `· só ${NOMES_ORIGEM[he.periodo]}` : '· geral') + (he.periodoBase ? ` · base ${he.periodoBase}` : '') + (exp.value ? ' · todos' : ' · top 10'))

function partes(c) {
  const e = Math.max(0, c.ent), a = Math.max(0, c.alm), i = Math.max(0, c.sai), s = e + a + i || 1
  return [{ k: 'e', w: (e / s) * 100, cor: 'var(--ent)' }, { k: 'a', w: (a / s) * 100, cor: 'var(--alm)' }, { k: 's', w: (i / s) * 100, cor: 'var(--sai)' }]
}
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
