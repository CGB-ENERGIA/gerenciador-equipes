<template>
  <q-card class="cartao-painel">
    <q-card-section>
      <div class="cartao-painel__titulo">Saem de férias · {{ ano }}</div>
      <div class="text-caption">{{ total }} no ano. Passe o mouse num mês para ver por função; clique para ver quem sai.</div>

      <div class="area-do-grafico" @mouseleave="foco = null">
        <q-resize-observer @resize="t => (largura = t.width)" />
        <svg :width="largura" :height="ALTURA" role="img" :aria-label="`Saídas de férias por mês em ${ano}`">
          <g v-for="t in marcasDoEixo" :key="t">
            <line class="grade" :x1="ESQ" :x2="largura - DIR" :y1="y(t)" :y2="y(t)" />
            <text class="eixo" :x="ESQ - 8" :y="y(t) + 4" text-anchor="end">{{ t }}</text>
          </g>
          <defs>
            <linearGradient id="saidas-fundo" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" class="tom" stop-opacity="0.34" />
              <stop offset="1" class="tom" stop-opacity="0.02" />
            </linearGradient>
          </defs>
          <path class="area" :d="area" />
          <path class="linha" :d="linha" />
          <line v-if="foco !== null" class="guia" :x1="x(foco)" :x2="x(foco)" :y1="TOPO" :y2="y(0)" />
          <g v-for="(n, i) in valores" :key="i">
            <circle class="ponto" :cx="x(i)" :cy="y(n)" :r="foco === i ? 7 : 5" />
            <text class="valor" :x="x(i)" :y="y(n) - 11" text-anchor="middle">{{ n }}</text>
            <text class="eixo" :x="x(i)" :y="ALTURA - 6" text-anchor="middle">{{ MESES[i] }}</text>
            <rect
              class="alvo"
              :x="x(i) - passo / 2"
              :y="0"
              :width="passo"
              :height="ALTURA"
              tabindex="0"
              :aria-label="`${MESES[i]}: ${n} saem de férias`"
              @mouseenter="foco = i"
              @focus="foco = i"
              @blur="foco = null"
              @click="escolher(i)"
              @keydown.enter="escolher(i)"
            />
          </g>
        </svg>

        <div v-if="foco !== null" class="dica" :style="posicaoDaDica">
          <div class="text-weight-bold">{{ MESES[foco] }}/{{ ano }}: {{ valores[foco] }} saem</div>
          <div v-for="g in porFuncao" :key="g.nome" class="row justify-between q-gutter-x-md">
            <span>{{ g.nome }}</span><b>{{ g.n }}</b>
          </div>
          <div v-if="!porFuncao.length">Ninguém neste mês.</div>
        </div>
      </div>
    </q-card-section>
  </q-card>
</template>

<script setup>
import { computed, ref } from 'vue'
import { LINHAS, MESES } from '../../utils/horizonteFerias'

const props = defineProps({
  pessoas: { type: Array, required: true },
  grupos: { type: Array, required: true },
  ano: { type: Number, required: true }
})
const emit = defineEmits(['ver'])

const ALTURA = 230
const ESQ = 34
const DIR = 14
const TOPO = 24
const BASE = 24

const largura = ref(600)
const foco = ref(null)

const quemSai = computed(() => MESES.map((_, i) => props.pessoas.filter(p => LINHAS.saem(p, props.ano, i + 1))))
const valores = computed(() => quemSai.value.map(l => l.length))
const total = computed(() => valores.value.reduce((a, b) => a + b, 0))

const teto = computed(() => Math.max(4, Math.ceil(Math.max(...valores.value) / 4) * 4))
const marcasDoEixo = computed(() => [0, teto.value / 2, teto.value])

const passo = computed(() => Math.max(1, (largura.value - ESQ - DIR) / 12))
const x = i => ESQ + passo.value * (i + 0.5)
const y = n => ALTURA - BASE - (n / teto.value) * (ALTURA - BASE - TOPO)

const linha = computed(() => valores.value.map((n, i) => `${i ? 'L' : 'M'}${x(i)},${y(n)}`).join(' '))
const area = computed(() => `${linha.value} L${x(11)},${y(0)} L${x(0)},${y(0)} Z`)

const porFuncao = computed(() =>
  foco.value === null
    ? []
    : props.grupos
        .map(g => ({ nome: g, n: quemSai.value[foco.value].filter(p => p.grupo_funcao === g).length }))
        .filter(g => g.n)
)
// a dica fica do lado do mês, sem sair do cartão
const posicaoDaDica = computed(() => {
  const esquerda = foco.value < 6
  return esquerda ? { left: `${x(foco.value) + 12}px` } : { right: `${largura.value - x(foco.value) + 12}px` }
})

const escolher = i => {
  if (valores.value[i]) emit('ver', { linha: 'saem', mes: i + 1 })
}
</script>

<style scoped>.area-do-grafico {
  position: relative;
  --serie: var(--q-primary);
}
.body--dark .area-do-grafico {
  --serie: #e08595;
}
svg {
  display: block;
  overflow: visible;
}
.grade {
  stroke: rgba(128, 128, 128, 0.25);
}
.guia {
  stroke: rgba(128, 128, 128, 0.6);
  stroke-dasharray: 3 3;
}
.tom {
  stop-color: var(--serie);
}
.area {
  fill: url(#saidas-fundo);
}
.linha {
  fill: none;
  stroke: var(--serie);
  stroke-width: 2;
}
.ponto {
  fill: var(--serie);
  stroke: #fff;
  stroke-width: 2;
}
.body--dark .ponto {
  stroke: #1d1d1d;
}
.eixo {
  fill: currentColor;
  font-size: 11px;
  opacity: 0.7;
}
.valor {
  fill: currentColor;
  font-size: 12px;
  font-weight: 700;
}
.alvo {
  fill: transparent;
  cursor: pointer;
  outline: none;
}
.alvo:focus-visible {
  stroke: var(--serie);
}
.dica {
  position: absolute;
  top: 8px;
  z-index: 2;
  min-width: 210px;
  padding: 8px 10px;
  border: 1px solid rgba(128, 128, 128, 0.4);
  border-radius: 8px;
  background: #fff;
  color: #222;
  font-size: 12px;
  pointer-events: none;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.18);
}
</style>
