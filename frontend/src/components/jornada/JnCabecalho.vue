<template>
  <JnFiltros
    :aba="vista"
    :barra="vista !== 'regras'"
    :opcoes-mes="opcoesMes"
    :mes="J.mes.value"
    v-bind="per"
    :parcial="parcial"
    :info="perInfo"
    :busca="J.X.f.busca"
    :filtros="filtros"
    :opcoes-de="J.opcoesFiltro"
    @mes="J.trocaMes"
    @periodo="J.perSet"
    @completo="J.mesCompleto()"
    @busca="busca"
    @filtro="filtra"
    @limpar="J.limparFiltros()"
  >
    <template #acoes>
      <button id="bCsv" type="button" @click="$emit('exportar', 'xlsx')">Exportar Excel</button>
      <span class="exp-cx">
        <button id="bExp" type="button" aria-haspopup="menu" :aria-expanded="menuPdf" title="Escolher o relatório: escalas gerais ou justificativas" @click.stop="menuPdf = !menuPdf">Relatório (PDF) <JnSeta lado="baixo" /></button>
        <div v-if="menuPdf" class="exp-menu" role="menu" @click.stop>
          <button type="button" role="menuitem" @click="exporta('pdf')">Escalas gerais</button>
          <button type="button" role="menuitem" @click="exporta('justificativas')">Relatório de justificativas</button>
        </div>
      </span>
    </template>
    <template v-if="vista === 'grade'" #numeros>
      <template v-for="k in kpis" :key="k.l">
        <button v-if="k.vio" type="button" class="kpi" :class="{ bad: k.bad }" :aria-expanded="vioAberto" @click="vioAberto = !vioAberto"><b>{{ k.v }}</b><span>{{ k.l }} · <u>{{ vioAberto ? 'ocultar' : 'ver quais' }}</u></span></button>
        <div v-else class="kpi" :class="{ bad: k.bad }"><b>{{ k.v }}</b><span>{{ k.l }}</span></div>
      </template>
    </template>
  </JnFiltros>

  <main v-if="vioAberto && vista === 'grade'" class="band" style="padding-bottom:0">
    <div id="vioBox" class="sec">
      <h3 style="margin:0 0 8px">Empregados com violação no mês ({{ violacoes.length }})</h3>
      <div v-if="violacoes.length" class="scroll">
        <table class="stack">
          <thead><tr><th>Empregado</th><th>Base · Equipe</th><th>Tipo</th><th>Supervisor</th><th>Coordenador</th><th>Violações</th></tr></thead>
          <tbody>
            <tr v-for="o in violacoes" :key="o.e.mat">
              <td>{{ o.e.mat }} · {{ o.e.nome }}</td>
              <td>{{ o.e.base }} · {{ o.e.equipe }}</td>
              <td>{{ String(o.e.tpe || '').toUpperCase() }}</td>
              <td>{{ o.e.sup || '' }}</td>
              <td>{{ o.e.coord || '' }}</td>
              <td><template v-for="(x, i) in o.al.filter(a => a.sev === 'v')" :key="i">{{ (x.quando ? x.quando + ' ' : '') + x.txt }}<br></template></td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="note">Nenhuma violação no filtro atual.</p>
    </div>
  </main>
</template>

<script setup>
import { computed, inject, onBeforeUnmount, onMounted, ref } from 'vue'
import JnFiltros from './JnFiltros.vue'
import JnSeta from './JnSeta.vue'

defineProps({ vista: { type: String, default: 'grade' } })
const emit = defineEmits(['exportar'])
const J = inject('jornada')
const { M } = J

const FILTROS = [
  { campo: 'base', rotulo: 'Base' },
  { campo: 'setor', rotulo: 'Setor' },
  { campo: 'ger', rotulo: 'Gerente' },
  { campo: 'coord', rotulo: 'Coordenador / Responsável', dica: 'Coordenador das equipes de campo e responsável dos administrativos' },
  { campo: 'sup', rotulo: 'Supervisor' },
  { campo: 'func', rotulo: 'Função' },
  { campo: 'tipo', rotulo: 'Tipo de equipe' },
  { campo: 'eq', rotulo: 'Equipe' }
]
const OPC_CONF = [
  { v: '', t: 'Todas' },
  { v: 'p', t: 'Pendentes de confirmação' },
  { v: 'c', t: 'Confirmadas' }
]
const opcoesMes = M.MESES.map(m => {
  const [y, mm] = m.split('-')
  return { v: m, t: M.MN[+mm - 1] + '/' + y + (m === '2026-12' ? ' (a partir de 16)' : m === '2028-01' ? ' (até 15)' : '') }
})
const filtros = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  const f = J.X.f
  return [
    ...FILTROS.map(x => ({ ...x, modelo: f[x.campo] })),
    { campo: 'conf', rotulo: 'Confirmação', opcoes: OPC_CONF, modelo: f.conf },
    { campo: 'soAl', rotulo: 'Só com alertas', marca: true, modelo: f.soAl }
  ]
})
const filtra = (campo, v) => (Array.isArray(v) ? J.setFiltro(campo, v) : J.setSimples(campo, v))
// sem período escolhido, as datas mostram o mês inteiro
const inteiro = computed(() => {
  const [y, m] = J.mes.value.split('-').map(Number)
  return { de: M.ds(Math.max(Date.UTC(y, m - 1, 1) / 864e5, M.dn(M.VIG))), ate: M.ds(Math.min(Date.UTC(y, m, 0) / 864e5, M.dn(M.FIM))) }
})
const per = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  const { min, max, de, ate } = J.periodo()
  return { min, max, de: de || inteiro.value.de, ate: ate || inteiro.value.ate }
})
const parcial = computed(() => per.value.de !== inteiro.value.de || per.value.ate !== inteiro.value.ate)
const vioAberto = ref(false)
const menuPdf = ref(false)

const perInfo = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  const R = M.rng(J.X.mes)
  return J.X.PER && !R.full ? 'Período de ' + M.br(M.ds(R.a)) + ' a ' + M.br(M.ds(R.b)) + ' (' + (R.b - R.a + 1) + ' dias): conferência proporcional ao período.' : ''
})
const violacoes = computed(() => (J.tick.value, J.EV.value.filter(o => o.sev === 'v')))
const kpis = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  const EV = J.EV.value
  const E = J.E.value
  const nv = EV.filter(o => o.sev === 'v').length
  const fo = EV.reduce((s, o) => s + o.fo, 0)
  const g = new Set(E.map(M.gk))
  let c = 0
  for (const k of g) if (M.cfEstado(k).s === 'c') c++
  return [
    { v: E.length, l: 'empregados no filtro' },
    { v: nv, l: 'com violação no mês', bad: nv > 0, vio: true },
    { v: fo, l: 'folgas obrigatórias agendadas', bad: fo > 0 },
    { v: c + ' de ' + g.size, l: 'equipes confirmadas', bad: c < g.size }
  ]
})

let tb
function busca(v) {
  clearTimeout(tb)
  tb = setTimeout(() => J.setSimples('busca', v), 200)
}
function exporta(t) {
  menuPdf.value = false
  emit('exportar', t)
}
const fecha = () => (menuPdf.value = false)
onMounted(() => document.addEventListener('click', fecha))
onBeforeUnmount(() => document.removeEventListener('click', fecha))
</script>

<style scoped>
.exp-cx {
  position: relative;
  display: inline-block;
}
.exp-menu {
  position: absolute;
  right: 0;
  top: calc(100% + 4px);
  z-index: 70;
  min-width: 240px;
  display: grid;
  background: var(--bg);
  color: var(--ink);
  border: 1px solid var(--line);
  border-radius: 8px;
  box-shadow: 0 8px 22px rgba(0, 0, 0, 0.25);
  padding: 4px;
}
.exp-menu button {
  text-align: left;
  background: none;
  border: 0;
  color: inherit;
}
.exp-menu button:hover {
  background: var(--panel);
}
</style>
