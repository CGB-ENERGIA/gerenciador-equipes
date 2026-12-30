<template>
  <div id="diag" class="card">
    <h2>2. Onde está a geração de horas</h2>
    <div id="dgDestaques" class="kpis">
      <div v-for="c in cartoes" :key="c.rotulo" class="kpi">
        <div class="l">{{ c.rotulo }}</div>
        <div class="v txt">{{ c.valor }}</div>
        <div class="l">{{ c.sub }}</div>
      </div>
    </div>
    <div class="note" style="margin: 14px 0 8px">
      Entrada, almoço e saída: clique num período, ou numa base dele, para filtrar a tela inteira por ele; clique de novo para voltar.
    </div>

    <div id="origem">
      <div class="cols3 cols4">
        <div
          v-for="o in ORIGENS"
          :key="o.k"
          class="kpi opc"
          :class="{ sel: he.periodo === o.k }"
          :style="{ '--k': `var(${o.cor})` }"
          tabindex="0"
          role="button"
          @click="he.escolherPeriodo(o.k)"
          @keydown.enter.prevent="he.escolherPeriodo(o.k)"
          @keydown.space.prevent="he.escolherPeriodo(o.k)"
        >
          <div class="l" style="font-size: 13px">
            <span class="dot" :style="{ background: `var(${o.cor})` }" /><b>{{ o.nome }}</b
            ><template v-if="he.periodo === o.k"> · selecionado (clique de novo para limpar)</template>
          </div>
          <div class="v">{{ fmt(T0[o.k]) }}</div>
          <div class="l">{{ pc(T0[o.k], T0.cols) }} das horas geradas</div>
          <div class="bar" style="margin-top: 8px; height: 8px">
            <i :style="{ width: (he.view.T.cols > 0 ? Math.max(0, (T0[o.k] / he.view.T.cols) * 100) : 0) + '%', background: `var(${o.cor})` }" />
          </div>
        </div>
        <div class="kpi" style="--k: var(--bad)">
          <div class="l" style="font-size: 13px"><span class="dot" style="background: var(--bad)" /><b>Faltas</b></div>
          <div class="v">{{ fmt(T0.fal) }}</div>
          <div class="l">dias com jornada prevista e sem batida</div>
        </div>
      </div>
      <div class="note" style="margin-top: 10px">
        <b>HE líquida: {{ fmt(liquida) }}</b> = entrada + almoço + saída ({{ fmt(T0.cols) }}) com as faltas abatidas.
      </div>
      <div v-if="BL.length" class="gbase">
        <div class="gs" style="margin: 12px 0 6px">
          HE líquida por base, com a proporção de cada período. Clique num trecho da barra para filtrar a tela inteira por aquele período e aquela base; clique de novo para voltar.
        </div>
        <div class="gleg2" style="margin-bottom: 4px">
          <span v-for="o in ORIGENS" :key="o.k"><i :style="{ background: `var(${o.cor})` }" />{{ o.nome }}</span>
        </div>
        <div v-for="[b, x] in BL" :key="b" class="gbl">
          <div class="gbn" :title="b">{{ b }}</div>
          <div class="gbb">
            <div class="gtr" :style="{ width: (Math.max(0, x.total) / mxT) * 100 + '%', minWidth: '2px' }">
              <i
                v-for="o in ORIGENS"
                :key="o.k"
                class="opc"
                :class="{ sel: he.periodo === o.k && he.sel.f_base.length === 1 && he.sel.f_base[0] === b }"
                :style="{ width: (totBase(x) ? (Math.max(0, x[o.k]) / totBase(x)) * 100 : 0) + '%', background: `var(${o.cor})` }"
                :title="`${b} · ${o.nome}: ${fmt(x[o.k])} (${pc(x[o.k], T0[o.k])} do período)`"
                tabindex="0"
                role="button"
                @click="he.escolherPeriodoBase(o.k, b)"
                @keydown.enter.prevent="he.escolherPeriodoBase(o.k, b)"
              />
            </div>
            <div class="gbv">
              <span v-for="o in ORIGENS" :key="o.k"><i :style="{ background: `var(${o.cor})` }" />{{ fmt(x[o.k]) }}</span>
              <span v-if="x.fal"><i style="background: var(--bad)" />faltas {{ fmt(x.fal) }}</span>
            </div>
          </div>
          <div class="gbt">
            {{ horas(x.total) }}
            <span v-if="pctBase.has(b)" class="tag" :class="situacaoDaMeta(pctBase.get(b))" title="Saldo do banco de horas (gerada − compensada) ÷ meta das pessoas da base">{{ rotuloPct(pctBase.get(b)) }} da meta</span>
          </div>
        </div>
        <div class="note bsoma">Soma das bases — <span v-for="(s, i) in somas" :key="s.nome">{{ i ? ' · ' : '' }}{{ s.nome }}: <b>{{ fmt(s.v) }}</b>{{ s.dif ? ' (dif. ' + fmt(s.dif) + ')' : '' }}</span> · Faltas: <b>{{ fmt(T0.fal) }}</b> · HE líquida: <b>{{ fmt(liquida) }}</b></div>
      </div>
      <div v-else class="note">Sem HE no recorte atual.</div>
    </div>

    <div class="row" style="margin-top: 14px; align-items: center">
      <div class="seg" role="group" aria-label="Recorte">
        <button v-for="[k, n] in DIMS" :key="k" type="button" :class="{ on: k === dim }" @click="trocarDim(k)">{{ n }}</button>
      </div>
      <label style="flex-direction: row; align-items: center; gap: 6px">
        Ordenar por
        <select v-model="ordem">
          <option value="total">Total de horas</option>
          <option value="media">Média por pessoa</option>
          <option v-if="temMeta" value="pct">% da meta</option>
        </select>
      </label>
      <button v-if="L.length > 12" type="button" @click="todos = !todos">{{ todos ? 'Ver só os 12 maiores' : `Ver todos (${L.length})` }}</button>
    </div>
    <div class="note" style="margin: 8px 0 4px">
      {{ def[2] ? 'Clique numa linha para filtrar a tela inteira por ela; clique de novo para voltar.' : 'Clique numa função para ver os colaboradores.' }}
      <span class="dot" style="background: var(--ent)" />Entrada &nbsp;<span class="dot" style="background: var(--alm)" />Almoço &nbsp;<span class="dot" style="background: var(--sai)" />Saída
    </div>
    <div id="dgRank" class="tbl" style="max-height: 460px">
      <table>
        <thead>
          <tr>
            <th>{{ def[1] }}</th><th style="width: 38%">Horas por origem</th><th class="num">HE líquida</th><th class="num">% do total</th><th class="num">Média/pessoa</th><th class="num">Com HE</th><th v-if="temMeta" class="num">Meta</th><th v-if="temMeta" class="num">% da meta</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="g in vis" :key="g.nome" :data-v="g.nome" :class="{ on: selDim === g.nome }" tabindex="0" @click="clicarGrupo(g)" @keydown.enter.prevent="clicarGrupo(g)">
            <td class="nm">{{ g.nome }}</td>
            <td><div v-if="g[medida] > 0" class="bar" :style="{ width: (g[medida] / mxG) * 100 + '%' }"><i v-for="p in partes(g)" :key="p.k" :style="{ width: p.w + '%', background: p.cor }" /></div></td>
            <td class="num"><b><HeHora :m="g.total" /></b></td>
            <td class="num">{{ pc(g.total, he.view.T.total) }}</td>
            <td class="num"><HeHora :m="g.media" /></td>
            <td class="num">{{ N(g.comHE) }} de {{ N(g.pess) }}</td>
            <td v-if="temMeta" class="num"><HeHora v-if="g.meta != null" :m="g.meta" /><span v-else class="zero">—</span></td>
            <td v-if="temMeta" class="num"><span v-if="g.pct == null" class="zero">—</span><span v-else class="tag" :class="situacaoDaMeta(g.pct)">{{ rotuloPct(g.pct) }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>

  <div id="quando" class="card">
    <h2>3. Quando a HE é gerada</h2>
    <div class="note" style="font-weight: 600">Evolução por semana</div>
    <div class="note">HE líquida de cada semana<template v-if="temMeta"> contra a meta (linha tracejada, proporcional aos dias da semana no período)</template>. Passe o mouse para ver a origem; clique para ver quem gerou.</div>
    <div id="dgEvol" ref="evolEl" style="margin-top: 6px">
      <div v-if="!sem.length" class="note">Sem dados no recorte.</div>
      <svg v-else :height="ev.H" :viewBox="`0 0 ${ev.W} ${ev.H}`" role="img" aria-label="HE líquida por semana" @mouseleave="dica = null">
        <template v-for="t in ev.grade" :key="t.y">
          <line class="g" :x1="ev.E" :x2="ev.W - ev.D" :y1="t.y" :y2="t.y" />
          <text :x="ev.E - 6" :y="t.y + 4" text-anchor="end">{{ horas(t.v) }}</text>
        </template>
        <path class="a" :d="`${ev.linha} L${ev.pts.at(-1).x},${ev.y0} L${ev.pts[0].x},${ev.y0} Z`" />
        <path class="l" :d="ev.linha" />
        <path v-if="ev.meta" class="meta" :d="ev.meta" fill="none" stroke="var(--bad)" stroke-width="2" stroke-dasharray="6 5" />
        <template v-for="(p, i) in ev.pts" :key="p.k">
          <circle class="p" :cx="p.x" :cy="p.y" r="5" />
          <template v-if="i % ev.cada === 0">
            <text class="v" :x="p.x" :y="p.y - 10" text-anchor="middle">{{ horas(p.tot) }}</text>
            <text :x="p.x" :y="ev.H - 6" text-anchor="middle">{{ dbr(p.k).slice(0, 5) }}</text>
          </template>
          <rect :x="p.x - ev.passo / 2" y="0" :width="ev.passo" :height="ev.H" @click="modal.quando('semana', p.k)" @mousemove="mover($event, p.k)" />
        </template>
      </svg>
    </div>
    <div v-if="dica" id="dgDica" class="dgdica" :style="{ left: dica.x + 'px', top: dica.y + 'px' }">
      <b>Semana de {{ dbr(dica.k) }}</b><br />HE líquida: <b>{{ fmt(dica.w.tot) }}</b><br />Entrada {{ fmt(dica.w.ent) }} · Almoço {{ fmt(dica.w.alm) }} · Saída {{ fmt(dica.w.sai) }}<br />{{ N(dica.w.pess.size) }} colaboradores com HE
      <template v-if="temMeta"><br />Meta da semana: <b>{{ fmt(metaSem.get(dica.k)) }}</b> · {{ rotuloPct(pctDaMeta(dica.w.tot, metaSem.get(dica.k))) }} usada</template>
    </div>

    <div class="row" style="margin-top: 18px; align-items: center">
      <div class="note" style="margin: 0; font-weight: 600">Mapa de calor</div>
      <div class="seg" role="group" aria-label="Colunas do mapa">
        <button type="button" :class="{ on: eixo === 'dow' }" @click="eixo = 'dow'">Dia da semana</button>
        <button type="button" :class="{ on: eixo === 'sem' }" @click="eixo = 'sem'">Semana</button>
      </div>
    </div>
    <div class="note">Mesmo recorte e ordem do ranking da seção 2. Valores em horas; quanto mais forte a cor, mais horas. Clique numa célula para ver os colaboradores.</div>
    <div id="dgCalor" class="tbl" style="max-height: 460px; margin-top: 6px">
      <table>
        <thead><tr><th>{{ def[1] }}</th><th v-for="c in calor.cols" :key="c[0]" class="c">{{ c[1] }}</th></tr></thead>
        <tbody>
          <tr v-for="l in calor.linhas" :key="l.g.nome">
            <td class="nm">{{ l.g.nome }}</td>
            <td
              v-for="(v, j) in l.v"
              :key="j"
              class="c"
              :title="horas(v)"
              :style="estiloCelula(v)"
              tabindex="0"
              @click="abrirCelula(l, j)"
              @keydown.enter.prevent="abrirCelula(l, j)"
            >
              <template v-if="v"><span :class="{ neg: v < 0 }">{{ v < 0 ? '−' : '' }}{{ N(Math.round(Math.abs(v) / 60)) }}</span></template><template v-else>·</template>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <details style="margin-top: 12px">
      <summary style="cursor: pointer; font-weight: 600">Tabelas por semana e por dia da semana, com entrada, almoço, saída e colaboradores</summary>
      <div class="two" style="margin-top: 8px">
        <div>
          <div class="note" style="margin-bottom: 4px">Por semana</div>
          <div id="semana" class="tbl" style="max-height: none">
            <table>
              <thead><tr><th>Semana de</th><th class="num">Entrada</th><th class="num">Almoço</th><th class="num">Saída</th><th class="num">Total</th><th class="num">Colab.</th><th v-if="temMeta" class="num">% da meta</th></tr></thead>
              <tbody>
                <tr v-for="[k, w] in sem" :key="k" class="cl" tabindex="0" @click="modal.quando('semana', k)" @keydown.enter.prevent="modal.quando('semana', k)">
                  <td class="num" style="text-align: left">{{ dbr(k).slice(0, 5) }}</td>
                  <td class="num"><HeHora :m="w.ent" /></td><td class="num"><HeHora :m="w.alm" /></td><td class="num"><HeHora :m="w.sai" /></td>
                  <td class="num"><b><HeHora :m="w.tot" /></b></td><td class="num">{{ w.pess.size }}</td>
                  <td v-if="temMeta" class="num"><span class="tag" :class="situacaoDaMeta(pctDaMeta(w.tot, metaSem.get(k)))">{{ rotuloPct(pctDaMeta(w.tot, metaSem.get(k))) }}</span></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        <div>
          <div class="note" style="margin-bottom: 4px">Por dia da semana</div>
          <div id="dow" class="tbl" style="max-height: none">
            <table>
              <thead><tr><th>Dia</th><th class="num">Entrada</th><th class="num">Almoço</th><th class="num">Saída</th><th class="num">Total</th><th class="num">Colab.</th></tr></thead>
              <tbody>
                <tr v-for="w in [1, 2, 3, 4, 5, 6, 0]" :key="w" class="cl" tabindex="0" @click="modal.quando('dow', w)" @keydown.enter.prevent="modal.quando('dow', w)">
                  <td class="num" style="text-align: left">{{ DIAS_LONGOS[w] }}</td>
                  <td class="num"><HeHora :m="he.view.dow[w].ent" /></td><td class="num"><HeHora :m="he.view.dow[w].alm" /></td><td class="num"><HeHora :m="he.view.dow[w].sai" /></td>
                  <td class="num"><b><HeHora :m="he.view.dow[w].tot" /></b></td><td class="num">{{ he.view.dow[w].pess.size }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </details>
  </div>
</template>

<script setup>
import { computed, inject, onBeforeUnmount, onMounted, ref } from 'vue'
import HeHora from './HeHora.vue'
import { DIMS, destaques, dimDe, grupos } from '../../utils/he/analise'
import { metaDaSemana, metaPorGrupo, pctDaMeta, resumoDaMeta, rotuloPct, situacaoDaMeta } from '../../utils/he/metas'
import { DIAS_LONGOS, N, dbr, fmt, horas, pc } from '../../utils/he/formato'

const he = inject('he')
const modal = inject('modalHE')
const emit = defineEmits(['lista'])

const ORIGENS = [
  { k: 'ent', nome: 'Entrada', cor: '--ent' },
  { k: 'alm', nome: 'Almoço', cor: '--alm' },
  { k: 'sai', nome: 'Saída', cor: '--sai' }
]
const dim = ref('base')
const eixo = ref('dow')
const ordem = ref('total')
const todos = ref(false)
const def = computed(() => DIMS.find(d => d[0] === dim.value))
const selDim = computed(() => (def.value[2] ? he.sel[def.value[2]][0] || '' : ''))
function trocarDim(k) {
  dim.value = k
  todos.value = false
}

const cartoes = computed(() => destaques(he.view, ordem.value === 'media' ? 'media' : 'total'))
const T0 = computed(() => he.view0.T)
const BL = computed(() =>
  [...he.view0.bases.entries()]
    .filter(([, x]) => ORIGENS.some(o => x[o.k] !== 0))
    .sort((a, b) => b[1].total - a[1].total)
)
const pctBase = computed(() =>
  new Map(he.periodo ? [] : metaPorGrupo(he.view.colabs, he.partesMeta, ch => he.info(ch).base).map(g => [g.nome, g.pct]))
)
const totBase = x => ORIGENS.reduce((a, o) => a + Math.max(0, x[o.k]), 0)
const mxT = computed(() => Math.max(1, ...BL.value.map(([, x]) => x.total)))
const liquida = computed(() => T0.value.ent + T0.value.alm + T0.value.sai + (T0.value.fal || 0))
const somas = computed(() =>
  ORIGENS.map(o => {
    const v = T0.value[o.k]
    const s = BL.value.reduce((a, [, x]) => a + x[o.k], 0)
    return { nome: o.nome, v: s, dif: s === v ? 0 : Math.abs(v - s) }
  })
)

const temMeta = computed(() => !he.periodo && he.partesMeta.size > 0)
// a ordem por % da meta é feita aqui; o restante usa o total ou a média
const medida = computed(() => (ordem.value === 'media' ? 'media' : 'total'))
const L = computed(() => {
  const lista = grupos(he.view, dim.value, medida.value)
  if (!temMeta.value) return lista
  const metas = new Map(metaPorGrupo(he.view.colabs, he.partesMeta, ch => chaveDe.value.get(ch)).map(g => [g.nome, g]))
  const com = lista.map(g => ({ ...g, meta: metas.get(g.nome)?.meta ?? null, pct: metas.get(g.nome)?.pct ?? null }))
  return ordem.value === 'pct' ? com.sort((a, b) => (b.pct ?? -Infinity) - (a.pct ?? -Infinity)) : com
})
const chaveDe = computed(() => new Map(he.view.colabs.map(c => [c.chapa, dimDe(c, dim.value)])))
const vis = computed(() => (todos.value ? L.value : L.value.slice(0, 12)))
const mxG = computed(() => Math.max(1, ...L.value.map(g => g[medida.value])))
function partes(g) {
  const e = Math.max(0, g.ent), a = Math.max(0, g.alm), i = Math.max(0, g.sai), s = e + a + i || 1
  return [
    { k: 'ent', w: (e / s) * 100, cor: 'var(--ent)' },
    { k: 'alm', w: (a / s) * 100, cor: 'var(--alm)' },
    { k: 'sai', w: (i / s) * 100, cor: 'var(--sai)' }
  ]
}
function clicarGrupo(g) {
  const d = def.value
  if (d[2]) return he.fSet(d[2], g.nome)
  const quem = he.view.colabs.filter(c => dimDe(c, dim.value) === g.nome && c.total !== 0).map(c => [c.chapa, c.total])
  abrirListaHE(`${d[1]}: ${g.nome}`, quem)
}

// lista de colaboradores com a HE de cada um
function abrirListaHE(titulo, quem) {
  const por = new Map(he.view.colabs.map(c => [c.chapa, c]))
  const l = [...quem].sort((a, b) => b[1] - a[1])
  const tot = l.reduce((a, x) => a + x[1], 0)
  modal.lista(
    `${titulo} · ${N(l.length)} colaboradores · HE ${fmt(tot)}`,
    ['Chapa', 'Colaborador', 'Base', 'HE'],
    l.map(([ch, v]) => {
      const c = por.get(ch) || { nome: '—', ci: he.info(ch) }
      return { chapa: ch, celulas: [ch, c.nome, c.ci.base, { t: fmt(v), b: true, neg: v < 0 }] }
    }),
    'Clique num colaborador para ver o dia a dia.'
  )
}

// ---- evolução por semana
const sem = computed(() => [...he.view.sem.entries()].sort((a, b) => (a[0] < b[0] ? -1 : 1)))
const metaSem = computed(() => {
  const total = resumoDaMeta(he.view.colabs, he.partesMeta).meta
  return new Map(sem.value.map(([k]) => [k, metaDaSemana(total, he.d1, he.d2, k)]))
})
const evolEl = ref(null)
const larg = ref(900)
const medir = () => (larg.value = Math.max(320, evolEl.value?.clientWidth || 900))
let obs = null
onMounted(() => {
  medir()
  if (typeof ResizeObserver !== 'undefined' && evolEl.value) (obs = new ResizeObserver(medir)).observe(evolEl.value)
})
onBeforeUnmount(() => obs?.disconnect())
const ev = computed(() => {
  const W = larg.value, H = 180, E = 46, D = 14, T = 22, B = 22, n = sem.value.length
  if (!n) return {}
  const vals = sem.value.map(([, w]) => w.tot)
  const alvos = temMeta.value ? sem.value.map(([k]) => metaSem.value.get(k)) : []
  const teto = Math.max(60, ...vals, ...alvos), piso = Math.min(0, ...vals)
  const x = i => (n === 1 ? E + (W - E - D) / 2 : E + (i * (W - E - D)) / (n - 1))
  const y = v => T + ((teto - v) / (teto - piso)) * (H - T - B)
  const pts = sem.value.map(([k, w], i) => ({ k, tot: w.tot, x: x(i), y: y(w.tot) }))
  return {
    W, H, E, D, y0: y(0), pts, passo: (W - E - D) / Math.max(1, n - 1), cada: Math.ceil(n / (W / 58)),
    linha: pts.map((p, i) => `${i ? 'L' : 'M'}${p.x},${p.y}`).join(' '),
    meta: alvos.map((v, i) => `${i ? 'L' : 'M'}${x(i)},${y(v)}`).join(' '),
    grade: [0, teto / 2, teto].map(v => ({ v, y: y(v) }))
  }
})
const dica = ref(null)
function mover(e, k) {
  dica.value = { k, w: he.view.sem.get(k), x: Math.min(e.clientX + 12, innerWidth - 260), y: e.clientY + 12 }
}

// ---- mapa de calor
const calor = computed(() => {
  const cols = eixo.value === 'dow'
    ? [['1', 'Seg'], ['2', 'Ter'], ['3', 'Qua'], ['4', 'Qui'], ['5', 'Sex'], ['6', 'Sáb'], ['0', 'Dom']]
    : [...he.view.sem.keys()].sort().slice(-16).map(k => [k, dbr(k).slice(0, 5)])
  const fonte = eixo.value === 'dow' ? he.view.cdow : he.view.csem
  const linhas = vis.value.map(g => {
    const v = cols.map(() => 0), quem = cols.map(() => [])
    for (const ch of g.chapas) {
      const m = fonte.get(ch)
      if (!m) continue
      cols.forEach(([k], i) => { if (m[k]) { v[i] += m[k]; quem[i].push([ch, m[k]]) } })
    }
    return { g, v, quem }
  })
  const mx = Math.max(1, ...linhas.flatMap(l => l.v))
  return { cols, linhas, mx }
})
function estiloCelula(v) {
  if (!v) return {}
  const p = Math.round(8 + (v / calor.value.mx) * 77)
  return { background: `color-mix(in srgb,var(--marca-clara) ${p}%,var(--card))`, ...(p > 50 ? { color: '#fff' } : {}) }
}
function abrirCelula(l, j) {
  const q = l.quem[j]
  if (!q.length) return
  const c = calor.value.cols[j]
  abrirListaHE(`${l.g.nome} · ${eixo.value === 'dow' ? c[1] : 'semana de ' + c[1]}`, q)
}
void emit
</script>
