<template>
  <q-layout view="hHh Lpr lFf">
    <CabecalhoApp titulo="Mudanças da Escala" :carregando="carregando" @atualizar="carregar" />

    <q-page-container>
      <q-page class="me-pagina">
        <div ref="raiz" class="jn-raiz" :class="larguras">
          <JnFiltros
            aba="mudancas"
            :opcoes-mes="opcoesMes"
            :mes="mes"
            :de="de"
            :ate="ate"
            :min="MIN"
            :max="MAX"
            :parcial="de !== mes + '-01' || ate !== fimDoMes(mes)"
            :busca="f.busca"
            :filtros="filtros"
            :opcoes-de="campo => opcoes(aberto.pessoas, f, campo)"
            @mes="trocaMes"
            @periodo="periodo"
            @completo="trocaMes(mes)"
            @busca="busca"
            @filtro="(campo, v) => (f[campo] = v)"
            @limpar="limparFiltros"
          >
            <template #acoes>
              <button type="button" :disabled="exportando" @click="exportar">Exportar Excel</button>
              <button v-if="pode.congelar" id="bCongela" type="button" class="forte" @click="caixa = { tipo: 'congelar' }">Congelar escala</button>
            </template>
            <template #numeros>
              <div v-for="k in kpis" :key="k.l" class="kpi" :class="{ bad: k.bad }"><b>{{ k.v }}</b><span>{{ k.l }}</span></div>
            </template>
          </JnFiltros>

          <main class="band">
            <div v-if="erro" class="me-aviso ruim" role="alert">{{ erro }}</div>
            <div v-if="aviso" class="me-aviso" role="status">{{ aviso }}</div>
            <section class="sec">
              <div>
                <div v-for="m in meses" :key="m.mes" class="me-corte" :class="{ falta: !m.versao }">
                  <template v-if="m.versao">
                    <span><b>{{ nomeMes(m.mes) }}</b>: previsto congelado em {{ brHora(versaoDe(m).em) }}<template v-if="versaoDe(m).por"> por {{ versaoDe(m).por }}</template>.</span>
                    <label v-if="m.versoes.length > 1">Versão
                      <select :value="m.versao" @change="trocaVersao($event.target.value)">
                        <option v-for="(v, i) in m.versoes" :key="v.id" :value="v.id">{{ v.versao }}{{ i ? ' (substituída)' : ' (atual)' }} · {{ br(v.em) }}</option>
                      </select>
                    </label>
                    <span v-if="versaoDe(m).justificativa" class="note">Justificativa: {{ versaoDe(m).justificativa }}</span>
                    <span v-if="antiga(m)" class="note"><b>Você está vendo uma versão substituída.</b> Ela não recebe mais mudanças.</span>
                  </template>
                  <span v-else><b>{{ nomeMes(m.mes) }}</b> ainda não foi congelado. {{ pode.congelar ? 'Na data de corte, use Congelar escala: a partir daí toda alteração aparece aqui.' : 'As mudanças aparecem aqui depois que o Administrador congelar a escala.' }}</span>
                </div>

                <template v-if="aberto.pessoas.length">
                  <div class="gbarra">
                    <div>
                      <button type="button" @click="abertas = new Set(grupos.map(g => g.k))">Abrir todas as equipes</button>
                      <button type="button" @click="abertas = new Set(); maximo = 300">Recolher todas</button>
                    </div>
                    <details class="gleg">
                      <summary>Legenda</summary>
                      <div class="leg">
                        <span><i class="cell c-F mud">F</i>Dia que mudou</span>
                        <span><i class="cell c-F mud pend">F</i>Mudou e falta o motivo</span>
                        <span><i class="cell c-T calmo">T</i>Dia sem mudança</span>
                        <span><i class="cell c-T volt">T</i>Mudou e voltou ao previsto</span>
                        <span v-for="c in codigosDaTela" :key="c"><i class="cell" :class="'c-' + c">{{ c }}</i>{{ M.COD[c] || c }}</span>
                      </div>
                      <p class="note">Quem mudou aparece em duas linhas: em cima o <b>Previsto</b> (a escala congelada), embaixo o <b>Atual</b>. Quem não mudou aparece numa linha só. Clique na linha para ver a escala da pessoa por semana, com quem mudou, quando, por onde e o motivo. Clique no nome da equipe para abrir a mesma janela com a lista das pessoas; a seta ao lado mostra a equipe na grade. No cabeçalho da equipe, o número é quantas pessoas mudaram naquele dia. Mudança só de turno ou de horário também conta.</p>
                    </details>
                  </div>

                  <!-- num bloco só dela: a barra de rolagem espelhada entra logo antes -->
                  <div><div class="scroll gridbox">
                    <table class="grid" @click="clique">
                      <thead>
                        <tr>
                          <th class="nm">Empregado</th>
                          <th class="hrc">Horário</th>
                          <th v-for="d in aberto.dias" :key="d.s" :class="d.classe" :title="d.titulo" data-dh>{{ d.sem }}<br>{{ d.rotulo }}</th>
                          <th style="padding:0 8px">Mudou</th>
                          <th style="padding:0 8px">Sem motivo</th>
                        </tr>
                      </thead>
                      <tbody>
                        <template v-for="l in linhas.out" :key="l.g ? 'g' + l.g.k : l.p.chapa">
                          <tr v-if="l.g" class="grp" style="cursor:pointer" :data-g="l.g.k">
                            <td class="nm">
                              <b :title="l.g.k + ' · clique para ver a escala de cada pessoa'">
                                <input v-if="podeMotivo" type="checkbox" data-gs :aria-label="'Selecionar ' + l.g.k" :checked="l.g.L.every(p => sel.has(p.chapa))" @click.stop @change="marca(l.g.L, $event.target.checked)"><button type="button" class="abre" :aria-expanded="l.aberta" :aria-label="(l.aberta ? 'Recolher ' : 'Mostrar na grade as pessoas de ') + l.g.k" :title="l.aberta ? 'Recolher a equipe' : 'Mostrar as pessoas na grade'" @click.stop="alterna(l.g.k)"><JnSeta :lado="l.aberta ? 'baixo' : 'dir'" /></button><span role="button" tabindex="0" @keydown.enter.prevent="abrirEquipe(l.g)">{{ l.g.titulo }}</span>
                              </b>
                              <small>{{ l.g.tipo }}{{ l.g.tipo ? ' · ' : '' }}{{ l.g.L.length }} pessoa(s)</small>
                            </td>
                            <td class="hrc" />
                            <td v-for="(n, i) in l.g.porDia" :key="i"><span v-if="n" class="cell conta" :title="n + (n === 1 ? ' pessoa mudou' : ' pessoas mudaram')">{{ n }}</span></td>
                            <td class="sum n">{{ l.g.mudados || '–' }}</td>
                            <td class="sum n" :class="{ falta: l.g.semMotivo }">{{ l.g.semMotivo || '–' }}</td>
                          </tr>
                          <!-- quem mudou tem duas linhas, o previsto e o atual; os outros, uma -->
                          <template v-else>
                          <tr v-for="q in l.p.mudados ? ['previsto', 'atual'] : ['atual']" :key="q" :class="['pessoa', l.p.mudados ? 'dupla ' + q : 'igual']" :data-p="l.p.chapa">
                            <td v-if="q === 'previsto' || !l.p.mudados" class="nm" :rowspan="l.p.mudados ? 2 : 1">
                              <input v-if="podeMotivo" type="checkbox" class="psk" :aria-label="'Selecionar ' + l.p.nome" :checked="sel.has(l.p.chapa)" @click.stop @change="marca([l.p], $event.target.checked)">
                              <b :title="l.p.nome + ' · clique para ver a escala por semana'" role="button" tabindex="0" @keydown.enter.prevent="abrirPessoa(l.p)"><span class="mt">{{ l.p.chapa }}</span> {{ l.p.nome }}</b>
                              <small :title="nota(l.p)">{{ nota(l.p) || l.p.funcao }}</small>
                            </td>
                            <td class="hrc"><b v-if="l.p.mudados">{{ q === 'previsto' ? 'Previsto' : 'Atual' }}</b><template v-if="q === 'previsto' || !l.p.mudados">{{ l.p.horario }}</template></td>
                            <td v-for="(c, i) in l.p.celulas" :key="i" :class="{ dm: c?.mudou }">
                              <span v-if="!c" class="cell vazio" :title="aberto.dias[i].congelado ? 'Sem escala congelada' : 'Mês ainda não congelado'" />
                              <button v-else-if="c.mudou || c.voltou" type="button" class="cell" :class="classe(c, q)" :data-c="l.p.chapa" :data-i="i" :title="titulo(c, i)" :aria-label="l.p.nome + ', ' + titulo(c, i)" :tabindex="q === 'previsto' ? -1 : 0">{{ c.mudou ? novo(c, q) : curto(c[q]) }}</button>
                              <span v-else class="cell" :class="classe(c, q)" :title="titulo(c, i)"><i v-if="c.atual.turno" class="hh">{{ c.atual.entrada }}<b>{{ c.atual.saida }}</b></i><template v-else>{{ curto(c.atual) }}</template></span>
                            </td>
                            <template v-if="q === 'previsto' || !l.p.mudados">
                              <td class="sum n" :rowspan="l.p.mudados ? 2 : 1">{{ l.p.mudados || '–' }}</td>
                              <td class="sum n" :rowspan="l.p.mudados ? 2 : 1" :class="{ falta: l.p.semMotivo }">{{ l.p.semMotivo || '–' }}</td>
                            </template>
                          </tr>
                          </template>
                        </template>
                        <tr v-if="linhas.oculto">
                          <td :colspan="aberto.dias.length + 4" style="padding:14px;text-align:center">
                            Mostrando {{ linhas.total - linhas.oculto }} de {{ linhas.total }} pessoas das equipes abertas.
                            <button type="button" class="pri" @click="maximo += 300">Mostrar mais {{ Math.min(300, linhas.oculto) }}</button>
                          </td>
                        </tr>
                        <tr v-if="!visiveis.length"><td :colspan="aberto.dias.length + 4" style="padding:24px">Ninguém neste filtro.</td></tr>
                      </tbody>
                    </table>
                  </div></div>

                  <!-- presa no pé da tela enquanto há seleção: a grade não sai do lugar -->
                  <div v-if="sel.size" class="barras">
                    <div v-if="sel.size" class="barra-sel">
                      <b>{{ sel.size }}{{ sel.size === 1 ? ' pessoa selecionada' : ' pessoas selecionadas' }}</b>
                      <button v-if="pendentesSel.length" type="button" class="pri" @click="caixa = { tipo: 'motivo', itens: pendentesSel }">Informar motivo de {{ pendentesSel.length }}{{ pendentesSel.length === 1 ? ' dia' : ' dias' }}</button>
                      <span v-else class="note">Nenhum dia sem motivo.</span>
                      <button type="button" class="lnk" @click="sel = new Set()">Limpar seleção</button>
                    </div>
                  </div>
                </template>
              </div>

              <div v-if="aberto.pessoas.length">
                <h2>Mudanças do período ({{ lista.length }})</h2>
                <div class="scroll">
                  <table class="stack">
                    <thead><tr><th>Dia</th><th>Empregado</th><th>Previsto</th><th>Atual</th><th>Quem mudou</th><th>Quando</th><th>Onde</th><th>Motivo</th></tr></thead>
                    <tbody>
                      <tr v-for="x in lista.slice(0, maxLista)" :key="x.p.chapa + x.dia" tabindex="0" style="cursor:pointer" title="Clique para ver a escala da pessoa neste dia" @click="abrirPessoa(x.p, x.dia)" @keydown.enter.prevent="abrirPessoa(x.p, x.dia)">
                        <td data-l="Dia" style="white-space:nowrap">{{ br(x.dia) }}</td>
                        <td data-l="Empregado">{{ x.p.nome }}<br><small class="note">{{ x.p.grupo }}</small></td>
                        <td data-l="Previsto">{{ descreve(x.c.previsto) }}</td>
                        <td data-l="Atual">{{ descreve(x.c.atual) }}</td>
                        <td data-l="Quem mudou">{{ autor(x.ultima) }}</td>
                        <td data-l="Quando" style="white-space:nowrap">{{ brHora(x.ultima?.em) }}</td>
                        <td data-l="Onde">{{ x.ultima?.onde }}</td>
                        <td data-l="Motivo" class="me-motivo"><span v-if="x.c.pendente" class="pill a">Sem motivo</span><template v-else>{{ x.ultima?.motivo }}</template></td>
                      </tr>
                      <tr v-if="!lista.length"><td colspan="8">Nenhuma mudança desde o congelamento, neste filtro.</td></tr>
                      <tr v-if="lista.length > maxLista"><td colspan="8" style="padding:14px;text-align:center"><button type="button" class="pri" @click="maxLista += 200">Mostrar mais {{ Math.min(200, lista.length - maxLista) }} de {{ lista.length }}</button></td></tr>
                    </tbody>
                  </table>
                </div>
              </div>
            </section>
          </main>

          <MudancaCaixa v-if="caixa" :key="caixa.tipo" :caixa="caixa" :meses="opcoesMes" :hoje="M.HOJE" @fechar="caixa = null" @salvo="aoSalvar" />
          <MudancaPessoa
            v-if="janela"
            :nome="janela.nome"
            :dia="janela.dia"
            :com-lista="janela.lista"
            :titulo-equipe="janela.grupo"
            :p="pessoaDaJanela"
            :dias="aberto.dias"
            :equipe="equipeDaJanela"
            :periodo="nomeDoPeriodo"
            :antes="mes !== opcoesMes[0].v"
            :depois="mes !== opcoesMes.at(-1).v"
            :hoje="M.HOJE"
            :pode-motivo="podeMotivo"
            :meses="M.MN"
            @fechar="janela = null"
            @mes="d => trocaMes(opcoesMes[opcoesMes.findIndex(o => o.v === mes) + d].v)"
            @pessoa="p => abrirPessoa(p)"
            @salvo="carregar"
            @escala="p => router.push({ path: '/jornada', query: { mes }, state: { pessoa: p.chapa } })"
          />
        </div>
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup>
// Mudanças da Escala: o previsto congelado na data de corte e o que mudou depois, dia a dia. O desenho é o da
// tela Escala (mesmo estilo .jn-raiz); as contas ficam em utils/jornada/mudancas.js.
import { computed, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CabecalhoApp from '../components/CabecalhoApp.vue'
import JnFiltros from '../components/jornada/JnFiltros.vue'
import JnSeta from '../components/jornada/JnSeta.vue'
import MudancaCaixa from '../components/jornada/MudancaCaixa.vue'
import MudancaPessoa from '../components/jornada/MudancaPessoa.vue'
import { useEspelhoRolagem } from '../composables/useEspelhoRolagem'
import { useLarguraRaiz } from '../composables/useLarguraRaiz'
import { PODE_VER_JORNADA } from '../composables/useSessao'
import { criarMotor } from '../utils/jornada/motor.js'
import { abrir, autor, br, brHora, descreve, filtrar, FILTROS_VAZIOS, linhasDaPlanilha, mudancas, opcoes, totais } from '../utils/jornada/mudancas.js'

definePage({ meta: { permissao: PODE_VER_JORNADA } })

const route = useRoute()
const router = useRouter()
// do motor da Escala só vêm os nomes (códigos, meses e a data de hoje)
const M = criarMotor({ S: { emps: [], cic: [], fer: [], aus: {}, aj: {}, pt: {}, bh: {}, tp: {} }, mes: '2026-12', f: {} })
const MIN = '2026-12-01'
const MAX = '2028-01-31'
const DIAS_MAX = 92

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
const SITUACOES = [{ v: '', t: 'Todos' }, { v: 'mudou', t: 'Só quem mudou' }, { v: 'motivo', t: 'Só com dia sem motivo' }]
const nomeMes = m => M.MN[+m.slice(5) - 1] + '/' + m.slice(0, 4)
const opcoesMes = M.MESES.map(m => ({ v: m, t: nomeMes(m) }))
const fimDoMes = m => new Date(Date.UTC(+m.slice(0, 4), +m.slice(5), 0)).toISOString().slice(0, 10)

// ---- período e leitura ----
const mesInicial = () => {
  const m = opcoesMes.some(o => o.v === route.query.mes) ? route.query.mes : M.HOJE.slice(0, 7)
  return opcoesMes.some(o => o.v === m) ? m : opcoesMes[0].v
}
const mes = ref(mesInicial())
const de = ref(mes.value + '-01')
const ate = ref(fimDoMes(mes.value))
const versao = ref('')
const carregando = ref(false)
const erro = ref('')
const aviso = ref('') // fica no canto da tela por alguns segundos
let ta
function avisar(t) {
  aviso.value = t
  clearTimeout(ta)
  ta = setTimeout(() => (aviso.value = ''), 6000)
}
const meses = ref([])
const pode = ref({})
const aberto = shallowRef({ dias: [], pessoas: [] })
let pedido = 0

async function carregar() {
  const meu = ++pedido
  carregando.value = true
  try {
    const q = new URLSearchParams({ de: de.value, ate: ate.value, ...(versao.value ? { versao: versao.value } : {}) })
    const r = await fetch('/api/mudancas-escala?' + q, { cache: 'no-store' })
    const d = await r.json().catch(() => ({}))
    if (meu !== pedido) return // já pediram outro período
    if (!r.ok) throw new Error(d.erro || 'Não foi possível ler as mudanças da escala.')
    aberto.value = abrir(d, b => M.baseDe({ base_nome: b }))
    meses.value = d.meses
    pode.value = d.pode
    erro.value = ''
  } catch (e) {
    if (meu !== pedido) return
    erro.value = e.message
    aberto.value = { dias: [], pessoas: [] }
    meses.value = []
  } finally {
    if (meu === pedido) carregando.value = false
  }
}
function trocaMes(m) {
  mes.value = m
  router.replace({ query: { ...route.query, mes: m } })
  periodo(m + '-01', fimDoMes(m))
}
function periodo(i, f) {
  if (!i || !f || f < i) return
  if ((Date.parse(f) - Date.parse(i)) / 864e5 >= DIAS_MAX) {
    avisar('Escolha um período de até ' + DIAS_MAX + ' dias.')
    return
  }
  de.value = i
  ate.value = f
  versao.value = ''
  sel.value = new Set()
  carregar()
}
function trocaVersao(id) {
  versao.value = String(id)
  sel.value = new Set()
  carregar()
}
onMounted(carregar)
watch(() => route.query.mes, m => m && m !== mes.value && opcoesMes.some(o => o.v === m) && trocaMes(m))

const versaoDe = m => m.versoes.find(v => v.id === m.versao)
const antiga = m => m.versao !== m.versoes[0].id
const podeMotivo = computed(() => !!pode.value.motivo && !meses.value.some(m => m.versao && antiga(m)))

// ---- filtros ----
const f = reactive(FILTROS_VAZIOS())
let tb
function busca(v) {
  clearTimeout(tb)
  tb = setTimeout(() => (f.busca = v), 200)
}
const limparFiltros = () => Object.assign(f, FILTROS_VAZIOS())
const filtros = computed(() => [...FILTROS.map(x => ({ ...x, modelo: f[x.campo] })), { campo: 'sit', rotulo: 'Situação', opcoes: SITUACOES, modelo: f.sit }])
const visiveis = computed(() => filtrar(aberto.value.pessoas, f))
const lista = computed(() => mudancas(visiveis.value, aberto.value.dias))
const maxLista = ref(200)
const kpis = computed(() => {
  const t = totais(visiveis.value)
  return [
    { v: t.pessoas, l: 'empregados no filtro' },
    { v: t.pct == null ? '–' : String(t.pct).replace('.', ',') + '%', l: 'dos dias como previsto' },
    { v: t.mudados, l: 'dias mudados' },
    { v: t.comMudanca, l: 'pessoas com mudança' },
    { v: t.semMotivo, l: 'dias sem motivo', bad: t.semMotivo > 0 }
  ]
})

// ---- grade ----
const abertas = ref(new Set())
const maximo = ref(300)
const sel = ref(new Set())
const forcadas = computed(() => !!f.busca.trim() || !!f.sit)
// administrativo agrupa pelo responsável: nome curto, como na Escala
const tituloGrupo = p => {
  const [base, ...resto] = p.grupo.split(' · ')
  return /^administrativo$/i.test(p.tipo || '') ? base + ' · ' + M.nomeCurto(resto.join(' · ')) : p.grupo
}
const grupos = computed(() => {
  const m = new Map()
  for (const p of visiveis.value) {
    let g = m.get(p.grupo)
    if (!g) m.set(p.grupo, (g = { k: p.grupo, titulo: tituloGrupo(p), tipo: String(p.tipo || '').toUpperCase(), L: [], porDia: aberto.value.dias.map(() => 0), mudados: 0, semMotivo: 0 }))
    g.L.push(p)
    g.mudados += p.mudados
    g.semMotivo += p.semMotivo
    p.celulas.forEach((c, i) => c?.mudou && g.porDia[i]++)
  }
  return [...m.values()]
})
const linhas = computed(() => {
  const out = []
  let total = 0
  let oculto = 0
  for (const g of grupos.value) {
    const aberta = forcadas.value || abertas.value.has(g.k)
    out.push({ g, aberta })
    if (!aberta) continue
    for (const p of g.L) {
      if (++total > maximo.value) oculto++
      else out.push({ p })
    }
  }
  return { out, total, oculto }
})
const codigosDaTela = computed(() => {
  const s = new Set()
  for (const p of aberto.value.pessoas) for (const c of p.celulas) if (c) s.add(c.previsto.cod).add(c.atual.cod)
  return Object.keys(M.COD).filter(c => s.has(c) && c !== 'BR')
})
const curto = d => (d.cod === 'BR' || !d.cod ? '–' : d.cod)
// quando só o turno ou o horário mudou o código é o mesmo: mostra a entrada de cada um
const novo = (c, q) => (c.previsto.cod === c.atual.cod && c[q].entrada ? c[q].entrada : curto(c[q]))
const classe = (c, q) => ['c-' + (c[q].cod || 'BR'), {
  calmo: !c.mudou, volt: c.voltou && q === 'atual', hora: c.mudou && c.previsto.cod === c.atual.cod,
  era: c.mudou && q === 'previsto', mud: c.mudou && q === 'atual', pend: c.pendente && q === 'atual'
}]
const nomeDia = d => (d.cod ? (M.COD[d.cod] || d.cod) + (d.horario ? ' ' + d.horario : '') : 'sem escala')
const titulo = (c, i) => {
  const d = aberto.value.dias[i]
  return br(d.s) + (c.mudou ? ' · previsto: ' + nomeDia(c.previsto) + ' · atual: ' + nomeDia(c.atual) + (c.pendente ? ' · falta o motivo' : '') : ' · ' + nomeDia(c.atual) + (c.voltou ? ' · mudou e voltou ao previsto' : ''))
}
const nota = p => [p.agora && 'Agora em ' + p.agora, p.entrou && 'Entrou na escala em ' + br(p.entrou)].filter(Boolean).join(' · ')
function clique(ev) {
  const l = ev.target.closest('tr[data-p]')
  if (l) {
    // num dia que mudou, a janela já abre nele
    const i = ev.target.closest('[data-c]')?.dataset.i
    abrirPessoa(aberto.value.pessoas.find(p => p.chapa === l.dataset.p), i && aberto.value.dias[+i].s)
    return
  }
  const g = ev.target.closest('tr[data-g]')
  if (g) abrirEquipe(grupos.value.find(x => x.k === g.dataset.g))
}
function alterna(k) {
  if (forcadas.value) return
  const s = new Set(abertas.value)
  if (!s.delete(k)) s.add(k)
  abertas.value = s
}
function marca(L, on) {
  const s = new Set(sel.value)
  for (const p of L) s[on ? 'add' : 'delete'](p.chapa)
  sel.value = s
}
const pendentesSel = computed(() => lista.value.filter(x => x.c.pendente && sel.value.has(x.p.chapa)).map(x => ({ chapa: x.p.chapa, data: x.dia })))

// ---- a janela da pessoa, por semana ----
const janela = shallowRef(null)
const abrirPessoa = (p, dia, lista = false) => (janela.value = { chapa: p.chapa, nome: p.nome, grupo: p.grupo, dia, lista })
// pelo cabeçalho da equipe: a mesma janela, com a lista das pessoas, já em quem mudou
const abrirEquipe = g => abrirPessoa(g.L.find(p => p.semMotivo) || g.L.find(p => p.mudados) || g.L[0], '', true)
const pessoaDaJanela = computed(() => aberto.value.pessoas.find(p => p.chapa === janela.value?.chapa) || null)
const equipeDaJanela = computed(() => {
  const p = pessoaDaJanela.value
  const L = grupos.value.find(g => g.k === (p || janela.value)?.grupo)?.L || []
  return !p || L.includes(p) ? L : [p]
})
const nomeDoPeriodo = computed(() => (de.value === mes.value + '-01' && ate.value === fimDoMes(mes.value) ? nomeMes(mes.value) : br(de.value).slice(0, 5) + ' a ' + br(ate.value).slice(0, 5)))

// ---- caixas: o motivo de vários dias e o congelamento ----
const caixa = shallowRef(null)
function aoSalvar(texto, mesCongelado) {
  if (caixa.value?.tipo === 'motivo') sel.value = new Set()
  caixa.value = null
  avisar(texto)
  if (mesCongelado) trocaMes(mesCongelado) // mostra o mês que acabou de ser congelado
  else carregar()
}

const exportando = ref(false)
async function exportar() {
  if (!lista.value.length) {
    avisar('Nenhuma mudança para exportar neste filtro.')
    return
  }
  exportando.value = true
  try {
    const r = await fetch('/api/mudancas-escala/excel', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ linhas: linhasDaPlanilha(lista.value) }) })
    if (!r.ok) throw new Error()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(await r.blob())
    a.download = 'mudancas-da-escala-' + de.value + '-a-' + ate.value + '.xlsx'
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 1500)
  } catch {
    avisar('Não foi possível gerar a planilha. Tente de novo.')
  } finally {
    exportando.value = false
  }
}

const raiz = ref(null)
useEspelhoRolagem(raiz)
const larguras = useLarguraRaiz(raiz)
</script>

<style src="../css/paginas/jornada.css"></style>
<style scoped>
.me-pagina {
  min-height: 100%;
}
.jn-raiz {
  --me-mudou: #711424;
  --me-falta: #d95f02;
}
:global(body.body--dark .me-pagina .jn-raiz) {
  --me-mudou: #f0a3b3;
  --me-falta: #ffb35c;
}
.me-aviso {
  position: fixed;
  left: 50%;
  top: 88px;
  z-index: 6100;
  transform: translateX(-50%);
  max-width: min(520px, calc(100vw - 32px));
  padding: 12px 18px;
  border-radius: 10px;
  background: #1f1a1b;
  color: #fff;
  font-weight: 600;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
}
.me-aviso.ruim {
  position: static;
  transform: none;
  max-width: none;
  margin-bottom: 12px;
  background: var(--nao-soft, #fdecec);
  color: var(--nao);
  box-shadow: none;
}
.me-corte {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 16px;
  margin: 0 0 8px;
  padding: 8px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
}
.me-corte.falta {
  background: var(--par-soft);
  color: var(--par);
}
.me-corte label {
  display: flex;
  align-items: center;
  gap: 6px;
}
.me-corte select {
  min-height: 32px;
}
.cell.vazio {
  border-style: dashed;
  background: transparent;
  box-shadow: none !important;
}
/* o que não mudou recua, para a mudança saltar; passar o mouse na linha devolve a cor */
.cell.calmo {
  opacity: 0.3;
  box-shadow: none !important;
}
.grid tr:hover .cell.calmo {
  opacity: 0.75;
}
.cell.era,
.cell.mud {
  font-size: 12px;
  font-weight: 800;
}
.cell.mud {
  outline: 3px solid var(--me-mudou);
  outline-offset: 0;
}
/* as duas linhas da mesma pessoa andam juntas, e o dia mudado vira uma faixa só */
.grid tr.dupla .cell {
  height: 30px;
  line-height: 28px;
  margin-block: 3px;
}
.jn-raiz .grid tr.dupla.previsto > td:not([rowspan]) {
  border-bottom: 0;
}
.jn-raiz .grid tr.dupla > td.nm {
  vertical-align: top;
}
.jn-raiz .grid tr.dupla > td.dm {
  background: color-mix(in srgb, var(--me-mudou) 16%, var(--surface));
}
.jn-raiz .grid tr.dupla > td.hrc b {
  display: block;
  color: var(--fg);
}
/* sem opacity: o horário fica preso ao rolar para o lado, e os dias apareceriam por trás */
.jn-raiz .grid tr.igual td.hrc {
  color: var(--muted);
}
.cell.era.hora,
.cell.mud.hora {
  font-size: 10px;
}
.cell.mud.pend {
  outline: 3px dashed var(--me-falta);
}
/* dia em branco agora: o estilo da Escala apaga o texto, mas aqui o previsto precisa aparecer */
.cell.era.c-BR,
.cell.mud.c-BR,
.cell.mud.c-DES {
  color: var(--fg) !important;
}
.cell.volt::after {
  content: '↺';
  position: absolute;
  right: 1px;
  top: -1px;
  font-size: 10px;
  line-height: 1;
}
.cell.conta {
  background: var(--me-mudou) !important;
  color: var(--surface);
  border-color: transparent !important;
}
td.falta {
  color: var(--me-falta);
  font-weight: 800;
}
td.sum {
  text-align: center;
}
.me-motivo {
  max-width: 340px;
  white-space: pre-line;
  overflow-wrap: anywhere;
}
</style>
