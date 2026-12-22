<template>
  <div id="graf" class="card">
    <h2>Resumo em gráficos</h2>
    <div class="note" style="margin-bottom: 10px">
      Clique numa fatia, barra ou bolha para filtrar a tela inteira; clique de novo para voltar. Só entram valores
      positivos de HE líquida.
    </div>
    <div class="gg">
      <div class="gc g-origem">
        <div class="gt" role="heading" aria-level="3">Origem da HE</div>
        <div class="gs">Entrada, almoço e saída</div>
        <div id="gOrigem"><HeDonut :itens="origem" :centro="liquidaOrigem" rotulo-centro="líquida" :selecionado="he.periodo" @escolher="he.escolherPeriodo" /></div>
      </div>
      <div class="gc g-tf">
        <div class="gt" role="heading" aria-level="3">Direto e indireto</div>
        <div class="gs">Quem gera a HE</div>
        <div id="gTf"><HeDonut :itens="tf" :selecionado="he.sel.f_tf" @escolher="v => he.fSet('f_tf', v)" /></div>
      </div>
      <div class="gc g-tipo">
        <div class="gt" role="heading" aria-level="3">HE por tipo de equipe</div>
        <div class="gs">A área de cada bloco é a parte do tipo no total de horas</div>
        <div id="gTeqPart"><HeMapaTipos :itens="tipoPart" :selecionado="he.sel.f_teq" :filtrado="filtrado" @escolher="v => he.fSet('f_teq', v)" /></div>
      </div>
      <div class="gc">
        <div class="gt" role="heading" aria-level="3">Média de HE por colaborador</div>
        <div class="gs">HE líquida do tipo ÷ todas as pessoas do tipo (inclui quem não fez HE). À direita, quanto o tipo usou da meta</div>
        <div id="gTeqMedia"><HeBarras :itens="tipoMedia" :selecionado="he.sel.f_teq" @escolher="v => he.fSet('f_teq', v)" /></div>
      </div>
      <div class="gc">
        <div class="gt" role="heading" aria-level="3">Tipo de equipe por origem</div>
        <div class="gs">Proporção de entrada, almoço e saída; à direita, a HE líquida do tipo</div>
        <div id="gTeqOrigem"><HeEmpilhadas :linhas="tipoOrigem" :partes="PARTES_ORIGEM" :selecionado="he.sel.f_teq" @escolher="v => he.fSet('f_teq', v)" /></div>
      </div>
      <div class="gc gmap">
        <div class="gt" role="heading" aria-level="3">Mapa de geração por base</div>
        <div class="gs">Cor mais forte, mais HE por colaborador. Clique numa base para filtrar a tela.</div>
        <div id="gMapa">
        <div v-if="!bases.length" class="note">Sem dados no recorte.</div>
        <div v-else class="mapa">
          <div
            v-for="g in bases"
            :key="g.nome"
            class="mt"
            :class="{ sel: he.sel.f_base.includes(g.nome) }"
            :style="g.fundo ? { background: g.fundo } : {}"
            :title="`${g.nome}\nEntrada ${fmt(g.ent)} · Almoço ${fmt(g.alm)} · Saída ${fmt(g.sai)}`"
            tabindex="0"
            role="button"
            @click="he.fSet('f_base', g.nome)"
            @keydown.enter.prevent="he.fSet('f_base', g.nome)"
            @keydown.space.prevent="he.fSet('f_base', g.nome)"
          >
            <div class="mn">{{ g.nome }}</div>
            <div class="mv">{{ fmt(Math.round(g.media)) }}</div>
            <div class="ml">de HE por colaborador</div>
            <div v-if="pctBase.has(g.nome)" class="ml"><span class="tag" :class="situacaoDaMeta(pctBase.get(g.nome))">{{ rotuloPct(pctBase.get(g.nome)) }} da meta</span></div>
            <div class="ml">{{ horas(g.total) }} no total · {{ pc(Math.max(0, g.total), somaBases) }} do geral</div>
            <div class="ml">{{ N(g.pess) }} colaboradores · {{ N(g.comHE) }} com HE</div>
          </div>
        </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject } from 'vue'
import HeBarras from './HeBarras.vue'
import HeDonut from './HeDonut.vue'
import HeEmpilhadas from './HeEmpilhadas.vue'
import HeMapaTipos from './HeMapaTipos.vue'
import { metaPorGrupo, rotuloPct, situacaoDaMeta } from '../../utils/he/metas'
import { FIL, agrupar, corDe } from '../../utils/he/analise'
import { N, fmt, horas, pc } from '../../utils/he/formato'

const he = inject('he')
const escuro = inject('escuro', { value: false })

const PARTES_ORIGEM = [
  { k: 'ent', nome: 'Entrada', cor: 'var(--ent)' },
  { k: 'alm', nome: 'Almoço', cor: 'var(--alm)' },
  { k: 'sai', nome: 'Saída', cor: 'var(--sai)' }
]

const view = computed(() => he.view)
const filtrado = computed(() => !!he.texto.trim() || FIL.some(([id]) => he.sel[id].length))

const origem = computed(() =>
  PARTES_ORIGEM.map(p => ({ k: p.k, nome: p.nome, v: he.view0.T[p.k], cor: p.cor }))
)

// a rosca ignora o próprio filtro: o resto da tela filtra, ela só realça
function roscaDe(filtro, doRecorte) {
  const todos = he.view0.rosca?.[filtro]
  const L = todos
    ? todos.map(g => ({ nome: g.nome, total: he.periodo ? g[he.periodo] : g.total })).sort((a, b) => b.total - a.total)
    : doRecorte
  const nomes = L.map(g => g.nome)
  return L.map(g => ({ k: g.nome, nome: g.nome, v: g.total, cor: corDe(nomes, g.nome) }))
}

// no centro da rosca vai a HE líquida (com faltas); as fatias são a proporção de cada período no que foi gerado
const liquidaOrigem = computed(() => (he.periodo ? null : he.view0.T.total))

const tf = computed(() => roscaDe('f_tf', agrupar(view.value, c => c.ci.tf).sort((a, b) => b.total - a.total)))
const teq = computed(() =>
  agrupar(view.value, c => c.ci.teq)
    .filter(g => !/^[—(]/.test(g.nome) || g.total !== 0)
    .sort((a, b) => b.total - a.total)
)
const nomesTeq = computed(() => teq.value.map(g => g.nome))
const tipoPart = computed(() => roscaDe('f_teq', teq.value))
const tipoMedia = computed(() =>
  [...teq.value]
    .sort((a, b) => b.media - a.media)
    .map(g => ({ k: g.nome, nome: g.nome, v: Math.round(g.media), cor: corDe(nomesTeq.value, g.nome), pct: pctTeq.value.get(g.nome) }))
)
const tipoOrigem = computed(() => teq.value.map(g => ({ ...g, chave: g.nome })))
// a meta é do total de horas: com Entrada, Almoço ou Saída escolhido a comparação some
const metaDe = campo => (he.periodo ? [] : metaPorGrupo(view.value.colabs, he.partesMeta, ch => he.info(ch)[campo]))
const pctDe = campo => new Map(metaDe(campo).map(g => [g.nome, g.pct]))
const pctBase = computed(() => pctDe('base'))
const pctTeq = computed(() => pctDe('teq'))

const basesBrutas = computed(() =>
  agrupar(view.value, c => c.ci.base)
    .filter(g => g.pess > 0)
    .sort((a, b) => b.media - a.media)
)
const somaBases = computed(() => basesBrutas.value.reduce((a, g) => a + Math.max(0, g.total), 0))
const bases = computed(() => {
  const mx = Math.max(1, ...basesBrutas.value.map(g => g.media))
  return basesBrutas.value.map(g => {
    const p = g.media > 0 ? Math.round(6 + (g.media / mx) * (escuro.value ? 24 : 44)) : 0
    return { ...g, fundo: p ? `color-mix(in srgb,var(--acc) ${p}%,var(--card))` : '' }
  })
})
</script>
