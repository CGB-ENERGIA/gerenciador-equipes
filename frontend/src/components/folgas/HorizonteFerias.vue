<template>
  <q-card class="cartao-painel">
    <q-card-section>
      <div class="row items-center q-mb-xs">
        <div class="cartao-painel__titulo">Programação e vencimento por tipo de função · {{ ano }}</div>
        <q-space />
        <q-select
          :model-value="ano"
          dense
          outlined
          label="Ano analisado"
          :options="anos"
          style="min-width: 150px"
          @update:model-value="v => emit('update:ano', v)"
        />
      </div>
      <div class="text-caption q-mb-sm">
        Clique na função ou num número para ver as pessoas. Programação: quantas pessoas do grupo precisam sair por mês (total ÷ 12). Vencimento: data limite no mês;
        clique para ver quem são.
      </div>
      <div class="rolagem">
        <table class="horizonte">
          <thead>
            <tr>
              <th scope="col" class="funcao">Função</th>
              <th scope="col" class="linha">Linha</th>
              <th v-for="m in MESES" :key="m" scope="col">{{ m }}</th>
              <th scope="col">Ano</th>
            </tr>
          </thead>
          <tbody v-for="g in blocos" :key="g.nome" :class="{ totalGeral: !g.grupo }">
            <tr v-for="(l, j) in PRAZOS" :key="l.id">
              <th v-if="!j" rowspan="2" scope="rowgroup" class="funcao">
                <button type="button" class="nome" :title="`Ver as pessoas: ${g.nome}`" @click="emit('ver', { grupo: g.grupo })">
                  {{ g.nome }}
                </button>
              </th>
              <th scope="row" class="linha">
                <i class="marca" :style="{ background: l.cor }" />{{ l.rotulo }}
              </th>
              <td v-for="(n, i) in g.totais[l.id]" :key="i" :style="fundo(n, l, g)">
                <button
                  type="button"
                  :disabled="!n"
                  :title="dica(l.id, g, i)"
                  :aria-label="`${g.nome}, ${l.rotulo} em ${MESES[i]} de ${ano}: ${n}`"
                  @click="emit('ver', { linha: l.id, mes: i + 1, grupo: g.grupo, meta: n })"
                >
                  {{ n || '·' }}
                </button>
              </td>
              <td class="soma">{{ soma(g.totais[l.id]) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="text-caption q-pt-xs">
        <span v-if="vencidasAntes">{{ vencidasAntes }} com prazo vencido antes de {{ ano }}. </span>
        <span v-if="semData">{{ semData }} sem data limite não entram nas linhas.</span>
      </div>
    </q-card-section>
  </q-card>
</template>

<script setup>
import { computed } from 'vue'
import { LINHAS, MESES, cotaDoMes, marcada } from '../../utils/horizonteFerias'

const props = defineProps({
  pessoas: { type: Array, required: true },
  grupos: { type: Array, required: true },
  ano: { type: Number, required: true },
  anos: { type: Array, required: true }
})
const emit = defineEmits(['update:ano', 'ver'])

const PRAZOS = [
  { id: 'programacao', rotulo: 'Programação', cor: '#FFC000', tom: '255, 192, 0' },
  { id: 'vencimento', rotulo: 'Vencimento', cor: '#C00000', tom: '210, 30, 30' }
]

const vencem = (lista, filtro = () => true) =>
  MESES.map((_, i) => lista.filter(p => filtro(p) && LINHAS.vencimento(p, props.ano, i + 1)).length)

function bloco(nome, grupo, lista, programacao) {
  return {
    nome,
    grupo,
    totais: { programacao, vencimento: vencem(lista) },
    semMarcar: vencem(lista, p => !marcada(p))
  }
}

// um bloco por tipo de função com gente, e o total no fim
const blocos = computed(() => {
  const porGrupo = props.grupos
    .map(g => [g, props.pessoas.filter(p => p.grupo_funcao === g)])
    .filter(([, lista]) => lista.length)
    .map(([g, lista]) =>
      bloco(
        g,
        g,
        lista,
        MESES.map((_, i) => cotaDoMes(lista.length, i + 1))
      )
    )
  // o total soma as cotas dos grupos, para a coluna fechar
  const cotas = MESES.map((_, i) => porGrupo.reduce((a, g) => a + g.totais.programacao[i], 0))
  return [...porGrupo, bloco('Total', '', props.pessoas, cotas)]
})

// quanto mais gente no mês, mais forte a cor da linha
const maximos = computed(() => {
  const semTotal = blocos.value.filter(g => g.grupo)
  return Object.fromEntries(
    PRAZOS.map(l => [l.id, Math.max(1, ...semTotal.flatMap(g => g.totais[l.id]))])
  )
})
const fundo = (n, l, g) =>
  n && g.grupo ? { background: `rgba(${l.tom}, ${0.12 + (n / maximos.value[l.id]) * 0.43})` } : null

const soma = lista => lista.reduce((a, b) => a + b, 0)
const vencidasAntes = computed(
  () => props.pessoas.filter(p => p.ferias.situacao === 'vencida' && p.ferias.limite < `${props.ano}-01-01`).length
)
const semData = computed(() => props.pessoas.filter(p => !p.ferias.limite).length)

const dica = (linha, g, i) =>
  linha === 'programacao' ? 'Ver quem programar primeiro' : `${g.semMarcar[i]} sem férias marcadas`
</script>

<style scoped>.rolagem {
  overflow-x: auto;
}
.horizonte {
  width: 100%;
  min-width: 900px;
  border-collapse: separate;
  border-spacing: 0;
  table-layout: fixed;
  text-align: center;
  font-variant-numeric: tabular-nums;
}
.horizonte th,
.horizonte td {
  border: 0;
  border-bottom: 1px solid rgba(128, 128, 128, 0.12);
  padding: 2px;
}
.horizonte td {
  border: 2px solid var(--superficie);
  border-radius: 9px;
}
.horizonte thead th {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--tinta-fraca);
}
.funcao {
  width: 140px;
  padding: 4px 8px !important;
  text-align: left;
  vertical-align: middle;
}
.linha {
  width: 112px;
  padding: 2px 6px !important;
  text-align: left;
  font-weight: 500;
  font-size: 12px;
}
.marca {
  display: inline-block;
  width: 8px;
  height: 8px;
  margin-right: 6px;
  border-radius: 2px;
}
.horizonte tbody tr:last-child > * {
  border-bottom: 1px solid rgba(128, 128, 128, 0.4);
}
.horizonte .nome {
  text-align: left;
  text-decoration: underline;
  text-underline-offset: 3px;
}
.horizonte button {
  width: 100%;
  min-height: 26px;
  border: 2px solid transparent;
  border-radius: 4px;
  background: none;
  color: inherit;
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}
.horizonte button:hover:not(:disabled) {
  border-color: currentColor;
}
.horizonte button:disabled {
  cursor: default;
  font-weight: 400;
  opacity: 0.35;
}
.soma,
.totalGeral {
  font-weight: 700;
}
</style>
