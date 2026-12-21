<template>
  <div id="s7" class="card">
    <h2>7. Alerta de banco de horas</h2>
    <div class="note">{{ bAviso }}</div>
    <div v-if="he.bancos.length">
      <div class="note" style="margin-bottom: 8px">
        Compara o saldo positivo do banco de horas do período com o do período anterior guardado no banco. Se o aumento passar das horas aceitas, é <b>ALERTA</b>; se aumentou menos, é <b>HORA EXTRA</b>; se não aumentou, <b>COMPENSOU</b>. Segue os filtros de filiação e a busca acima.
      </div>
      <div class="row">
        <label>Fechamento
          <select v-model="bPer" @change="carregarAlerta">
            <option v-for="b in he.bancos" :key="b.periodo" :value="b.periodo">{{ dbr(b.periodo) }} · {{ N(b.colaboradores) }} colaboradores</option>
          </select>
        </label>
        <label>HE aceitas por dia (h)<input v-model.number="bDia" type="number" min="0" step="0.5" style="width: 90px" /></label>
        <label>Dias úteis do período<input v-model.number="bDu" type="number" min="0" step="0.5" style="width: 90px" /></label>
        <label>Mostrar
          <select v-model="bSt"><option value="">Todos</option><option>ALERTA</option><option>HORA EXTRA</option><option>COMPENSOU</option></select>
        </label>
        <span v-if="al" class="note">HE aceitas no período: {{ fmt(al.lim) }} · saldo positivo do período atual contra o do período anterior da mesma posição do banco</span>
      </div>
      <template v-if="al">
        <div id="bCards" class="kpis" style="margin-top: 10px">
          <div v-for="s in ['ALERTA', 'HORA EXTRA', 'COMPENSOU']" :key="s" class="kpi" :style="{ '--k': `var(${COR[s]})` }">
            <div class="l"><b>{{ s }}</b></div><div class="v">{{ N(al.n[s]) }}</div>
            <div class="l">{{ pc(al.n[s], al.L.length) }} dos {{ N(al.L.length) }} colaboradores</div>
          </div>
          <HeKpi rotulo="Banco positivo atual" :valor="fmt(al.somaAtual)" :sub="'período anterior: ' + fmt(al.somaAnterior)" />
        </div>
        <div class="tbl" style="max-height: 480px; margin-top: 10px">
          <table>
            <thead><tr><th>Colaborador</th><th>Função</th><th>Processo</th><th>Base</th><th class="num">Atual</th><th class="num">Anterior</th><th class="num">Variação</th><th>Status</th></tr></thead>
            <tbody>
              <tr v-for="x in al.visiveis.slice(0, 300)" :key="x.chapa" tabindex="0" :data-ch="x.chapa" @click="modal.detalhe(x.chapa)" @keydown.enter.prevent="modal.detalhe(x.chapa)">
                <td>{{ x.nome }}</td><td>{{ x.funcao }}</td><td>{{ x.proc }}</td><td>{{ x.base }}</td>
                <td class="num">{{ fmt(x.at) }}</td><td class="num">{{ fmt(x.an) }}</td>
                <td class="num"><b>{{ x.d < 0 ? '−' + fmt(-x.d) : fmt(x.d) }}</b></td>
                <td><span class="dot" :style="{ background: `var(${COR[x.st]})` }" />{{ x.st }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="al.visiveis.length > 300" class="note" style="padding: 6px">Mostrando 300 de {{ N(al.visiveis.length) }}. Use os filtros para restringir.</div>
        </div>
      </template>
    </div>
  </div>

  <slot name="meio" />

  <div id="s9" class="card">
    <h2>9. Banco de horas (RM) e validação</h2>
    <div class="note">{{ dAviso }}</div>
    <div v-if="he.bancos.length">
      <div class="note" style="margin-bottom: 8px">
        Mesma estrutura da planilha <b>Banco Dinâmica</b>: por colaborador, horas realizadas (extras) e atrasos (faltas + atrasos) do período anterior e do atual, somados entre os centros de custo. <b>Saldo</b> = realizadas − atrasos (zero se negativo); <b>positivas</b> e <b>negativas</b> somam os dois períodos. <b>Abertura</b> = positivas − negativas na data de referência (o saldo negativo fica negativo e é pendência de compensação). <b>Movimento</b> = HE líquida das batidas depois da referência; <b>saldo atual</b> = abertura + movimento, também em dias (8 h = 1). Se houver batidas até a referência, as colunas <b>Sistema</b> e <b>Diferença</b> conferem com o RM. Segue os filtros e a busca acima.
      </div>
      <div class="row">
        <label>Posição do banco (data de referência)
          <select v-model="dRef" @change="carregarDin">
            <option v-for="b in he.bancos" :key="b.periodo" :value="b.periodo">{{ dbr(b.periodo) }} · {{ N(b.colaboradores) }} colaboradores</option>
          </select>
        </label>
        <label>Mostrar
          <select v-model="dSt">
            <option value="">Todos</option><option value="pos">Com saldo a favor</option>
            <option value="pend">Com pendência de compensação (saldo negativo)</option><option value="dif">Com diferença no sistema (acima de 1 h)</option>
          </select>
        </label>
        <span v-if="din" class="note">{{ din.ate ? `Batidas no sistema até ${dbr(din.ate)}. O movimento soma só os dias depois de ${dbr(din.ref)}.` : `Ainda não há batidas depois de ${dbr(din.ref)}.` }}</span>
      </div>
      <template v-if="dl">
        <div id="dCards" class="kpis" style="margin-top: 10px">
          <HeKpi rotulo="Colaboradores" :valor="N(dl.L.length)" />
          <HeKpi :rotulo="'Saldo de abertura'" :valor="fmt(dl.soma('abertura'))" :sub="`posição de ${dbr(din.ref)}: ${fmt(dl.soma('pos'))} positivas, ${fmt(dl.soma('neg'))} negativas`" />
          <HeKpi :rotulo="'Movimento desde ' + dbr(din.ref)" :valor="fmt(dl.soma('mov'))" sub="HE líquida pelas batidas após a referência" />
          <HeKpi rotulo="Saldo atual" :valor="fmt(dl.soma('saldo'))" sub="abertura + movimento" />
          <HeKpi rotulo="Pendência de compensação" :valor="fmt(-somaPend)" :sub="`${N(dl.pend.length)} colaboradores · ${(Math.round((-somaPend / 480) * 10) / 10).toFixed(1).replace('.', ',')} dias (8 h = 1)`" />
          <HeKpi rotulo="Com saldo a favor" :valor="fmt(dl.folga.reduce((a, x) => a + x.saldo, 0))" :sub="`${N(dl.folga.length)} colaboradores`" />
          <HeKpi v-if="dl.temVal" rotulo="Com diferença acima de 1 h" :valor="N(dl.comDif)" sub="batidas até a referência × RM" />
        </div>
        <div ref="lista" class="tbl" style="max-height: 520px; margin-top: 10px">
          <table>
            <thead>
              <tr>
                <th>Colaborador</th><th>Base</th><th class="num">Ant. realizadas</th><th class="num">Ant. atrasos</th><th class="num">Ant. saldo</th><th class="num">Atual realizadas</th><th class="num">Atual atrasos</th><th class="num">Atual saldo</th>
                <th class="num">Positivas</th><th class="num">Negativas</th><th class="num">Abertura</th><th class="num">Movimento</th><th class="num">Saldo atual</th><th>Dias (8 h = 1)</th>
                <template v-if="dl.temVal"><th class="num">Sistema até a ref.</th><th class="num">Diferença</th></template>
              </tr>
            </thead>
            <tbody>
              <tr v-for="x in dl.visiveis.slice(0, 400)" :key="x.chapa" :class="{ foco: x.chapa === he.focoBanco }" :data-foco="x.chapa === he.focoBanco ? '1' : null" tabindex="0" :data-ch="x.chapa" @click="modal.detalhe(x.chapa)" @keydown.enter.prevent="modal.detalhe(x.chapa)">
                <td>{{ x.nome }}<br /><span class="sub">{{ x.funcao }}</span></td><td>{{ x.ci.base }}</td>
                <td v-for="k in ['ea', 'aa', 'sA', 'ee', 'ae', 'sT', 'pos', 'neg', 'abertura', 'mov']" :key="k" class="num" :class="{ zero: !x[k] }">{{ fmt(x[k]) }}</td>
                <td class="num"><b :style="x.saldo < 0 ? 'color:var(--bad)' : ''">{{ fmt(x.saldo) }}</b></td>
                <td><span v-if="!x.saldo" class="zero">—</span><span v-else class="tag" :class="x.saldo > 0 ? 'ok' : 'bad'">{{ diasDe(x.saldo).texto }}</span></td>
                <template v-if="dl.temVal">
                  <td class="num">{{ x.heAte == null ? '—' : fmt(x.heAte) }}</td>
                  <td class="num" :class="{ zero: !(x.dif != null && Math.abs(x.dif) > 60) }">{{ x.dif == null ? '—' : fmt(x.dif) }}</td>
                </template>
              </tr>
            </tbody>
          </table>
          <div v-if="dl.visiveis.length > 400" class="note" style="padding: 6px">Mostrando 400 de {{ N(dl.visiveis.length) }}. Use os filtros para restringir.</div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, nextTick, ref, shallowRef, watch } from 'vue'
import HeKpi from './HeKpi.vue'
import { apiHE } from '../../composables/useAnaliseHE'
import { LIM, alertaBanco, linhasDinamica, linhasDoBanco } from '../../utils/he/analise'
import { N, dbr, diasDe, fmt, pc } from '../../utils/he/formato'

const he = inject('he')
const modal = inject('modalHE')
const COR = { ALERTA: '--bad', 'HORA EXTRA': '--alm', COMPENSOU: '--sai' }

const bPer = ref('')
const bDia = ref(2)
const bDu = ref(5.5)
const bSt = ref('')
const banco = shallowRef(null)
const bAviso = ref('')
const dRef = ref('')
const dSt = ref('')
const din = shallowRef(null)
const dAviso = ref('')
const lista = ref(null)

const semBanco = 'Ainda não há banco de horas no sistema. Envie a planilha pela aba Carga da base.'
// uma resposta por posição do banco (as duas seções podem pedir a mesma)
const cacheBanco = new Map()
function pedir(ref_) {
  if (!cacheBanco.has(ref_)) {
    const p = apiHE('/api/he-analise', 'POST', { acao: 'banco', ref: ref_, tol: LIM.tol })
    cacheBanco.set(ref_, p)
    p.catch(() => cacheBanco.delete(ref_))
  }
  return cacheBanco.get(ref_)
}

async function carregarAlerta() {
  try {
    banco.value = { anterior: null, linhas: linhasDoBanco(await pedir(bPer.value)) }
    bAviso.value = ''
  } catch (e) {
    bAviso.value = 'Não foi possível carregar o banco de horas: ' + e.message
  }
}
async function carregarDin() {
  try {
    din.value = await pedir(dRef.value)
    dAviso.value = ''
  } catch (e) {
    dAviso.value = 'Não foi possível carregar o banco dinâmica: ' + e.message
  }
}

watch(
  () => he.bancos,
  b => {
    cacheBanco.clear()
    banco.value = din.value = null
    if (!b.length) {
      bAviso.value = 'Ainda não há banco de horas no sistema. ' + (he.nivelGestor ? 'Use a aba Carga da base e envie a planilha com as abas do banco de horas, informando a data de fechamento de cada período.' : 'Peça a quem alimenta a base para enviar o banco de horas.')
      dAviso.value = semBanco
      return
    }
    bAviso.value = dAviso.value = ''
    bPer.value = dRef.value = b[0].periodo
    carregarAlerta()
    carregarDin()
  },
  { immediate: true }
)

const al = computed(() => (banco.value ? alertaBanco(banco.value, he.cad, he.texto, he.sel, bDia.value, bDu.value, bSt.value) : null))
const dl = computed(() => (din.value ? linhasDinamica(din.value, he.cad, he.texto, he.sel, dSt.value, he.focoBanco) : null))
const somaPend = computed(() => dl.value.pend.reduce((a, x) => a + x.saldo, 0))

// "ver no banco de horas" no detalhe do colaborador: tira o filtro de situação e leva até a linha
watch(
  () => he.focoBanco,
  async ch => {
    if (!ch) return
    if (dSt.value && din.value && din.value.linhas.find(r => r[0] === ch)) dSt.value = ''
    await nextTick()
    const el = lista.value?.querySelector('[data-foco="1"]')
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    else dAviso.value = 'Esse colaborador não está na posição do banco dinâmica selecionada, ou o filtro da página o esconde.'
  }
)
void modal
</script>
