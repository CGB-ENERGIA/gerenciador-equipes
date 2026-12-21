<template>
  <header class="band top">
    <h1>Controle de jornada · escalas 42h</h1>
    <p>Registro por empregado e apuração automática das regras do Termo Aditivo à CCT 2026 (EC 141/2026), por mês-calendário.</p>
    <div v-show="mostraBarra" class="bar">
      <label>Mês de apuração
        <JnCombo :opcoes="opcoesMes" :modelo="J.mes.value" rotulo="Mês de apuração" :neutro="J.mes.value" @update:modelo="J.trocaMes" />
      </label>
      <label>De<input id="fDe" type="date" title="Início do período (vazio = mês completo)" :min="per.min" :max="per.max" :value="per.de" @change="mudaPeriodo($event.target.value, per.ate)"></label>
      <label>Até<input id="fAte" type="date" title="Fim do período (vazio = mês completo)" :min="per.min" :max="per.max" :value="per.ate" @change="mudaPeriodo(per.de, $event.target.value)"></label>
      <button id="bMesCompleto" type="button" title="Volta ao mês inteiro" @click="J.mesCompleto()">Mês completo</button>
      <span id="perInfo" style="align-self:center;font-size:12px;max-width:220px">{{ perInfo }}</span>
      <label v-for="f in FILTROS" :key="f.campo" :title="f.dica">{{ f.rotulo }}
        <JnCombo :opcoes="opcoes(f.campo)" :modelo="J.X.f[f.campo]" :rotulo="f.rotulo" multi @update:modelo="v => J.setFiltro(f.campo, v)" />
      </label>
      <label>Confirmação
        <JnCombo :opcoes="OPC_CONF" :modelo="J.X.f.conf" rotulo="Confirmação" @update:modelo="v => J.setSimples('conf', v)" />
      </label>
      <label>Buscar<input id="fBusca" :value="J.X.f.busca" placeholder="Nome ou matrícula" @input="busca($event.target.value)"></label>
      <label class="ckl" style="display:flex;gap:6px;align-items:center;min-height:44px;color:#fff"><input id="fAl" type="checkbox" style="min-height:0;width:20px;height:20px" :checked="J.X.f.soAl" @change="J.setSimples('soAl', $event.target.checked)"> Só com alertas</label>
      <button id="bLimpa" type="button" @click="J.limparFiltros()">Limpar filtros</button>
      <button id="bCsv" type="button" @click="$emit('exportar', 'xlsx')">Exportar Excel</button>
      <span class="exp-cx">
        <button id="bExp" type="button" aria-haspopup="menu" :aria-expanded="menuPdf" title="Escolher o relatório: escalas gerais ou justificativas" @click.stop="menuPdf = !menuPdf">Relatório (PDF) ▾</button>
        <div v-if="menuPdf" class="exp-menu" role="menu" @click.stop>
          <button type="button" role="menuitem" @click="exporta('pdf')">Escalas gerais</button>
          <button type="button" role="menuitem" @click="exporta('justificativas')">Relatório de justificativas</button>
        </div>
      </span>
    </div>
    <div v-show="mostraKpis" id="kpis" class="kpis">
      <template v-for="k in kpis" :key="k.l">
        <button v-if="k.vio" type="button" class="kpi" :class="{ bad: k.bad }" style="text-align:left;cursor:pointer;font:inherit;color:inherit" :aria-expanded="vioAberto" @click="vioAberto = !vioAberto"><b>{{ k.v }}</b><span>{{ k.l }} · {{ vioAberto ? 'ocultar' : 'ver quais' }}</span></button>
        <div v-else class="kpi" :class="{ bad: k.bad }"><b>{{ k.v }}</b><span>{{ k.l }}</span></div>
      </template>
    </div>
    <nav id="tabs" class="tabs">
      <span class="amb">Escala</span>
      <a href="#" :class="{ on: vista === 'grade' }" @click.prevent="$emit('vista', 'grade')">Escala do mês</a>
      <a href="#" :class="{ on: vista === 'sobreaviso' }" @click.prevent="$emit('vista', 'sobreaviso')">Sobreaviso</a>
      <span class="amb">Consulta</span>
      <a href="#" :class="{ on: vista === 'regras' }" @click.prevent="$emit('vista', 'regras')">Regras aplicadas</a>
    </nav>
  </header>

  <main v-if="vioAberto && mostraKpis" class="band" style="padding-bottom:0">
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
import JnCombo from './JnCombo.vue'

const props = defineProps({ vista: { type: String, default: 'grade' } })
const emit = defineEmits(['vista', 'exportar'])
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
const opcoes = campo => J.opcoesFiltro(campo)
const per = computed(() => (J.tick.value, J.periodo()))
const mostraBarra = computed(() => !['tipos', 'cadastro', 'regras'].includes(props.vista))
const mostraKpis = computed(() => !['tipos', 'cadastro', 'regras', 'conf', 'sobreaviso'].includes(props.vista))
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

function mudaPeriodo(de, ate) {
  J.perSet(de, ate)
}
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
