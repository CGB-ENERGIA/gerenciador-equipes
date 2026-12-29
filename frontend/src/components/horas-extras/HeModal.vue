<template>
  <div v-if="modal.aberto" id="modal" style="display: flex" @click.self="fechar" @keydown.esc="fechar">
    <div class="card">
      <div class="row" style="justify-content: space-between">
        <b v-if="modal.tipo === 'detalhe' && modal.colab">
          {{ modal.colab.chapa }} —
          <a href="#" class="lnk" title="Ver no banco de horas" @click.prevent="irParaBanco(modal.colab.chapa)">{{ modal.colab.nome }}</a>
          · HE {{ fmt(modal.colab.total) }} · entrada {{ fmt(modal.colab.ent) }} · almoço {{ fmt(modal.colab.alm) }} · saída
          {{ fmt(modal.colab.sai) }} · falta {{ fmt(modal.colab.fal) }} · {{ modal.colab.ci.base }} · {{ modal.colab.ci.setor }} · sup. {{ modal.colab.ci.sup }} · coord.
          {{ modal.colab.ci.coord }} · equipe {{ modal.colab.ci.eq }}
          <span v-if="metaPessoa" class="tag" :class="situacaoDaMeta(metaPessoa.pct)">meta {{ fmt(metaPessoa.meta) }} · {{ rotuloPct(metaPessoa.pct) }} usada</span>
        </b>
        <b v-else>{{ modal.titulo }}</b>
        <button ref="botaoFechar" type="button" @click="fechar">Fechar</button>
      </div>
      <div class="tbl" style="margin-top: 10px; max-height: 70vh">
        <table id="dt">
          <tbody v-if="modal.carregando">
            <tr><td>{{ modal.tipo === 'detalhe' ? 'Carregando o detalhe…' : 'Carregando…' }}</td></tr>
          </tbody>
          <tbody v-else-if="modal.erro">
            <tr><td>{{ modal.erro }}</td></tr>
          </tbody>

          <template v-else-if="modal.tipo === 'detalhe'">
            <thead>
              <tr>
                <th>Data</th><th>Dia</th><th>Previstas</th><th>Batidas</th>
                <th class="num">HTRAB</th><th class="num">HBASE</th><th class="num">Abono</th><th class="num">Entrada</th><th class="num">Almoço</th><th class="num">Saída</th><th class="num">Falta</th>
                <th class="num">HE considerada</th><th>Situação</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in modal.dias" :key="r.data">
                <td>{{ dbr(r.data) }}</td>
                <td>{{ DIAS[dtD(r.data).getDay()] }}</td>
                <td class="zero">{{ previstas(r.s) }}</td>
                <td>{{ realizadas(r.p) }}</td>
                <td class="num">{{ r.ht == null ? '—' : fmt(r.ht) }}</td>
                <td class="num">{{ r.hb == null ? '—' : fmt(r.hb) }}</td>
                <td class="num" :class="{ zero: !r.ab }">{{ r.ab ? fmt(r.ab) : '—' }}</td>
                <td class="num" :class="{ zero: !r.s_ent }"><HeHora :m="r.s_ent || 0" /></td>
                <td class="num" :class="{ zero: !r.s_alm }"><HeHora :m="r.s_alm || 0" /></td>
                <td class="num" :class="{ zero: !r.s_sai }"><HeHora :m="r.s_sai || 0" /></td>
                <td class="num" :class="{ zero: !r.fal }"><HeHora :m="r.fal || 0" /></td>
                <td class="num"><b><HeHora :m="r.tot" /></b></td>
                <td>
                  <span v-if="situacao(r)" class="tag" :class="situacao(r).ruim ? 'bad' : ''">{{ situacao(r).texto }}</span>
                </td>
              </tr>
            </tbody>
            <tfoot v-if="modal.dias.length">
              <tr class="total">
                <td colspan="11" class="num"><b>Total de HE considerada</b></td>
                <td class="num"><b><HeHora :m="totalConsiderada" /></b></td>
                <td></td>
              </tr>
            </tfoot>
          </template>

          <template v-else>
            <thead>
              <tr><th v-for="(h, i) in modal.cab" :key="h" :class="{ num: i > 2 && i < 8 }">{{ h }}</th></tr>
            </thead>
            <tbody>
              <tr v-if="!modal.linhas.length"><td colspan="9">Nada neste recorte.</td></tr>
              <tr v-for="(l, n) in modal.linhas" :key="n" class="cl" tabindex="0" @click="$emit('detalhe', l.chapa)" @keydown.enter.prevent="$emit('detalhe', l.chapa)">
                <td v-for="(c, i) in l.celulas" :key="i" :class="{ num: i > 2 && i < 8 }">
                  <template v-if="c !== null && typeof c === 'object'">
                    <span v-if="c.dot" class="dot" :style="{ background: `var(${c.dot})` }" />
                    <span :class="{ neg: c.neg, sub: c.sub }"><b v-if="c.b">{{ c.t }}</b><template v-else>{{ c.t }}</template></span>
                  </template>
                  <template v-else>{{ c }}</template>
                </td>
              </tr>
            </tbody>
            <tfoot v-if="modal.nota"><tr><td colspan="9" class="note">{{ modal.nota }}</td></tr></tfoot>
          </template>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, nextTick, ref, watch } from 'vue'
import HeHora from './HeHora.vue'
import { situacaoDoDia as situacao } from '../../utils/he/analise'
import { DIAS, dbr, dtD, fmt } from '../../utils/he/formato'
import { pctDaMeta, rotuloPct, situacaoDaMeta } from '../../utils/he/metas'

const modalCtl = inject('modalHE')
const modal = modalCtl.modal
const fechar = modalCtl.fechar
const he = inject('he')
const emit = defineEmits(['detalhe', 'banco'])
const botaoFechar = ref(null)
// soma da coluna HE considerada (dia negativo abate), igual à HE do título
const totalConsiderada = computed(() => modal.dias.reduce((t, r) => t + (r.tot || 0), 0))
const metaPessoa = computed(() => {
  const c = modal.colab
  if (!c || he.periodo || !he.partesMeta.has(c.chapa)) return null
  const meta = Math.round(he.partesMeta.get(c.chapa))
  return { meta, pct: pctDaMeta(c.total, meta) }
})

watch(
  () => modal.aberto,
  a => {
    if (a) nextTick(() => botaoFechar.value?.focus())
  }
)

function irParaBanco(ch) {
  fechar()
  emit('banco', ch)
}

// batidas do dia; a que passou da meia-noite leva (+1)
const realizadas = p => {
  const virada = p.findIndex((x, i) => i > 0 && x < p[i - 1])
  return p.map((x, i) => (virada > 0 && i >= virada ? `${fmt(x)} (+1)` : fmt(x))).join(' · ') || '—'
}

// batidas previstas do dia (ENT1 · SAI1 · ENT2 · SAI2); sábado costuma ter só as duas primeiras
const previstas = s => {
  const a = [...(s || [])]
  while (a.length && !a[a.length - 1]) a.pop()
  return a.length ? a.map(fmt).join(' · ') : '—'
}
</script>

<style scoped>
/* o total fica sempre à vista, mesmo com a lista de dias rolando */
.total td {
  position: sticky;
  bottom: 0;
  z-index: 1;
  background: var(--card);
  box-shadow: inset 0 2px 0 var(--accent);
}
</style>
