<template>
  <div class="card he-rank">
    <h2>{{ titulo }} <span class="note">{{ nota }} · {{ exp ? 'todos' : 'top 10' }}</span></h2>
    <div class="he-rank__lista" :class="{ aberta: exp }">
      <table v-if="top.length">
        <tbody>
          <tr v-for="(c, i) in top" :key="c.chapa" tabindex="0" :data-ch="c.chapa" @click="modal.detalhe(c.chapa)" @keydown.enter.prevent="modal.detalhe(c.chapa)">
            <td style="width: 30px">{{ i + 1 }}</td>
            <td>
              {{ c.nome }}<br /><span class="sub">{{ c.funcao }} · {{ c.ci.sup }}</span>
              <div class="bar" :style="{ width: (Math.abs(valor(c)) / maior) * 100 + '%' }">
                <i v-if="negativas || he.periodo" style="width: 100%" :style="{ background: negativas ? 'var(--bad)' : `var(--${he.periodo})` }" />
                <template v-else><i v-for="p in partes(c)" :key="p.k" :style="{ width: p.w + '%', background: `var(--${p.k})` }" /></template>
              </div>
            </td>
            <td class="num" style="width: 104px">
              <b><HeHora :m="valor(c)" /></b>
              <template v-if="negativas"><template v-if="!he.periodo && c.fal"><br /><span class="sub">faltas <HeHora :m="c.fal" /></span></template></template>
              <template v-else-if="!he.periodo && pct(c) != null"><br /><span class="tag" :class="situacaoDaMeta(pct(c))" :title="'Meta no período: ' + fmt(parte(c))">{{ rotuloPct(pct(c)) }} da meta</span></template>
            </td>
            <td class="num" style="width: 152px"><span class="tag" :class="negativas ? 'bad' : 'ok'">{{ diasDe(valor(c)).texto }}</span></td>
          </tr>
        </tbody>
      </table>
      <div v-else class="note">{{ negativas ? 'Ninguém com saldo negativo' : 'Ninguém com saldo de HE' }} neste período no recorte atual.</div>
    </div>
    <div v-if="!negativas" class="note" style="margin: 4px 0 10px">
      <span class="dot" style="background: var(--ent)" />Entrada &nbsp; <span class="dot" style="background: var(--alm)" />Almoço &nbsp; <span class="dot" style="background: var(--sai)" />Saída
    </div>
    <div v-else class="note" style="margin: 4px 0 10px">Saldo do período: horas extras menos atrasos, saídas antecipadas e faltas.</div>
    <button v-if="ordenados.length > 10" class="pri" type="button" @click="exp = !exp">{{ exp ? 'Voltar ao Top 10' : `Ver todos (${ordenados.length})` }}</button>
  </div>
</template>

<script setup>
// Ranking de colaboradores pelo saldo de HE do período: os maiores saldos ou os mais negativos
import { computed, inject, ref } from 'vue'
import HeHora from './HeHora.vue'
import { diasDe, fmt } from '../../utils/he/formato'
import { rotuloPct, situacaoDaMeta } from '../../utils/he/metas'

const props = defineProps({
  titulo: { type: String, required: true },
  nota: { type: String, required: true },
  colabs: { type: Array, required: true },
  valor: { type: Function, required: true },
  parte: { type: Function, required: true },
  pct: { type: Function, required: true },
  negativas: Boolean
})
const he = inject('he')
const modal = inject('modalHE')
const exp = ref(false)

const ordenados = computed(() => {
  const sinal = props.negativas ? -1 : 1
  return props.colabs.filter(c => props.valor(c) * sinal > 0).sort((a, b) => (props.valor(b) - props.valor(a)) * sinal)
})
const top = computed(() => ordenados.value.slice(0, exp.value ? 3000 : 10))
const maior = computed(() => Math.abs(props.valor(top.value[0])) || 1)

function partes(c) {
  const soma = ['ent', 'alm', 'sai'].reduce((s, k) => s + Math.max(0, c[k]), 0) || 1
  return ['ent', 'alm', 'sai'].map(k => ({ k, w: (Math.max(0, c[k]) / soma) * 100 }))
}
</script>

<style scoped>
/* aqui quase todos passam da meta: o vermelho cheio em toda linha não destacaria ninguém */
.he-rank .tag.bad {
  color: color-mix(in srgb, var(--bad) 80%, var(--ink));
  background: color-mix(in srgb, var(--bad) 11%, var(--card));
}
</style>
