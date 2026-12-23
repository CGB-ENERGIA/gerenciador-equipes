<template>
  <div class="evolucao">
    <div class="grafico" role="group" aria-label="Ocorrências por dia. Use as setas para percorrer os dias e Enter para abrir o dia." @mouseleave="foco = -1">
      <div v-for="v in linhas" :key="v" class="apoio" :style="{ bottom: (100 * v) / topo + '%' }"><span>{{ v.toLocaleString('pt-BR') }}</span></div>
      <div ref="colunas" class="colunas" :style="{ gap: dias.length > 45 ? '1px' : '3px' }" @keydown="andar">
        <button
          v-for="(d, i) in pontos"
          :key="d.data"
          type="button"
          class="coluna"
          :class="{ apagada: foco >= 0 && foco !== i }"
          :tabindex="i === parada ? 0 : -1"
          :aria-label="`${d.titulo}: ${d.n} ocorrência(s), ${d.graves} grave(s)`"
          @mouseenter="foco = i"
          @focus="foco = parada = i"
          @blur="foco = -1"
          @click="$emit('dia', d.data)"
        >
          <span v-if="d.outros" class="parte parte--outros ponta" :style="{ height: (100 * d.outros) / topo + '%' }" />
          <span v-if="d.graves" class="parte parte--graves" :class="{ ponta: !d.outros }" :style="{ height: (100 * d.graves) / topo + '%' }" />
        </button>
      </div>
      <div v-if="pontos[foco]" class="dica" :style="{ left: `clamp(84px, ${(100 * (foco + 0.5)) / pontos.length}%, calc(100% - 84px))` }">
        <div class="dica__data">{{ pontos[foco].titulo }}</div>
        <div class="dica__total">{{ pontos[foco].n.toLocaleString('pt-BR') }} <small>ocorrência(s)</small></div>
        <div><i class="risco risco--graves" /><b>{{ pontos[foco].graves.toLocaleString('pt-BR') }}</b> graves</div>
        <div><i class="risco risco--outros" /><b>{{ pontos[foco].outros.toLocaleString('pt-BR') }}</b> outras</div>
      </div>
    </div>
    <div class="datas" aria-hidden="true">
      <span v-for="(d, i) in pontos" :key="d.data" :class="{ domingo: d.domingo }"><template v-if="(pontos.length - 1 - i) % salto === 0">{{ d.curto }}</template></span>
    </div>
  </div>
</template>

<script setup>
// Colunas de cada dia do período: graves embaixo, as outras em cima. Clicar abre o dia.
import { computed, ref, watch } from 'vue'
import { escalaRedonda } from '../../utils/ponto/ranking'

const props = defineProps({
  inicio: { type: String, required: true },
  dias: { type: Array, required: true } // [{ n, graves, outros }]
})
defineEmits(['dia'])

const SEMANA = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado']
const foco = ref(-1)
const parada = ref(0)
const colunas = ref(null)
watch(() => props.dias.length, n => { parada.value = Math.max(0, n - 1); foco.value = -1 }, { immediate: true })

const pontos = computed(() => props.dias.map((x, i) => {
  const d = new Date(`${props.inicio}T12:00:00Z`)
  d.setUTCDate(d.getUTCDate() + i)
  const data = d.toISOString().slice(0, 10)
  const [, mes, dia] = data.split('-')
  return { ...x, data, curto: `${dia}/${mes}`, titulo: `${SEMANA[d.getUTCDay()]}, ${dia}/${mes}`, domingo: d.getUTCDay() === 0 }
}))
const linhas = computed(() => escalaRedonda(Math.max(...props.dias.map(d => d.n), 1)))
const topo = computed(() => linhas.value.at(-1))
const salto = computed(() => Math.ceil(props.dias.length / 9))

function andar(e) {
  const passo = { ArrowLeft: -1, ArrowRight: 1 }[e.key]
  if (!passo) return
  e.preventDefault()
  const i = Math.min(props.dias.length - 1, Math.max(0, parada.value + passo))
  colunas.value.children[i]?.focus()
}
</script>

<style scoped>
.grafico {
  position: relative;
  height: 190px;
  margin: 14px 0 0 38px;
  border-bottom: 1px solid var(--eixo);
}
.apoio {
  position: absolute;
  left: 0;
  right: 0;
  border-top: 1px solid var(--apoio);
}
.apoio span {
  position: absolute;
  right: calc(100% + 8px);
  top: -9px;
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
  color: var(--tinta-fraca);
}
.colunas {
  position: absolute;
  inset: 0;
  display: flex;
}
.coluna {
  display: flex;
  flex: 1 1 0;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  gap: 2px;
  min-width: 0;
  padding: 0;
  border: 0;
  background: transparent;
  cursor: pointer;
  transition: opacity 150ms ease-out;
}
.coluna.apagada {
  opacity: 0.45;
}
.coluna:focus-visible {
  outline: 3px solid #1e6fd9;
  outline-offset: 1px;
}
.parte {
  flex: none;
  width: 100%;
  max-width: 24px;
  transition: height 400ms cubic-bezier(0.22, 1, 0.36, 1);
}
.parte--graves {
  background: var(--grave);
}
.parte--outros {
  background: var(--outro);
}
.ponta {
  border-radius: 4px 4px 0 0;
}
.datas {
  display: flex;
  margin: 6px 0 0 38px;
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
  color: var(--tinta-fraca);
}
.datas span {
  display: flex;
  flex: 1 1 0;
  justify-content: center;
  min-width: 0;
  white-space: nowrap;
}
.datas .domingo {
  font-weight: 700;
}
.dica {
  position: absolute;
  z-index: 2;
  bottom: calc(100% - 46px);
  width: 160px;
  padding: 10px 12px;
  border-radius: 12px;
  background: #2d2527;
  color: #fff;
  font-size: 12.5px;
  line-height: 1.5;
  pointer-events: none;
  transform: translateX(-50%);
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.28);
}
.dica__data {
  opacity: 0.8;
}
.dica__total {
  font-size: 18px;
  font-weight: 700;
}
.dica__total small {
  font-size: 12px;
  font-weight: 400;
}
.risco {
  display: inline-block;
  width: 12px;
  height: 3px;
  margin-right: 6px;
  border-radius: 2px;
  vertical-align: middle;
}
.risco--graves {
  background: #e0607b;
}
.risco--outros {
  background: #dba13a;
}
@media (prefers-reduced-motion: reduce) {
  .coluna,
  .parte {
    transition: none;
  }
}
</style>
