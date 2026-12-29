<template>
  <PessoaSemanas
    v-if="e"
    :nome="e.nome"
    :sub="sub"
    :periodo="nomeMes"
    :antes="iMes > 0"
    :depois="iMes < M.MESES.length - 1"
    :posicao="equipe.indexOf(e.mat) + 1"
    :total="equipe.length"
    :equipe="lista"
    :titulo-equipe="tituloEquipe"
    :atual="e.mat"
    :com-lista="!!p.lista"
    :resumo="resumo"
    :semanas="semanas"
    :escolhidos="dias"
    :dica="soVe ? 'Clique num dia para ver os detalhes.' : undefined"
    @fechar="J.fecharPop()"
    @mes="d => J.trocaMes(M.MESES[iMes + d])"
    @pessoa="d => abre(equipe[equipe.indexOf(e.mat) + d])"
    @abrir="abre"
    @escolher="escolher"
  >
    <div v-if="!soVe" class="ep-abas" role="tablist">
      <button type="button" role="tab" :aria-selected="aba === 'dias'" @click="aba = 'dias'">Ajustar dias</button>
      <button type="button" role="tab" :aria-selected="aba === 'fixa'" @click="aba = 'fixa'">Escala e horário</button>
    </div>

    <p v-if="J.aviso.value" class="ep-erro" role="alert">{{ J.aviso.value }}</p>
    <p v-if="feito" class="ep-feito" role="status">
      <span>{{ J.pendentes.value ? 'Salvando…' : feito.texto }}</span>
      <button v-if="feito.antes" type="button" class="lnk" @click="desfazer">Desfazer</button>
    </p>

    <!-- dias de trabalho, ciclo e horário, com a data em que passam a valer -->
    <JnPessoa v-if="aba === 'fixa' && !soVe" :key="e.mat + versao" :mats="[e.mat]" embutida @pronto="escalaSalva" />

    <template v-else>
      <!-- faltou dizer o horário (folguista) ou o turno (plantão, vigia) -->
      <template v-if="passo">
        <h3>{{ passo.tipo === 'turno' ? 'Qual turno?' : 'Qual horário?' }}</h3>
        <p class="note">{{ tituloDias }}</p>
        <div v-if="passo.tipo === 'turno'" class="ep-lista">
          <button type="button" @click="grava(passo.k, 'A')"><b>{{ turnos.vg ? 'Dia' : 'Manhã' }}</b><span>{{ turnos.A }}</span></button>
          <button type="button" @click="grava(passo.k, 'B')"><b>{{ turnos.vg ? 'Noite' : 'Tarde' }}</b><span>{{ turnos.B }}</span></button>
        </div>
        <div v-else class="ep-lista">
          <button type="button" @click="grava(passo.k, '-')"><b>Não exibir horário</b><span>vale o do cadastro</span></button>
          <button v-for="b in opcoesHorario(M)" :key="b[0]" type="button" @click="grava(passo.k, b[0])"><b>{{ b[1] }}</b><span>{{ b[2] }}</span></button>
        </div>
        <button type="button" class="ep-sec" @click="passo = null">Voltar</button>
      </template>

      <template v-else-if="dias.size">
        <div class="ep-tit">
          <h3>{{ tituloDias }}</h3>
          <button type="button" class="lnk" @click="escolher([])">Limpar seleção</button>
        </div>
        <template v-if="um">
          <p>{{ nomeCod(um.cod) }}{{ um.hora ? ', ' + um.hora : '' }}{{ um.aj && um.aj.c ? (M.ehTroca(um.aj) ? ' (troca de folga com ' + M.br(um.aj.par) + ')' : ' (ajuste manual)') : '' }}</p>
          <p class="note">
            Pela escala: {{ nomeCod(um.b) }}<template v-if="um.d?.de != null"> · compensa o repouso trabalhado em {{ M.brs(um.d.de) }}</template><template v-if="um.d?.folga != null"> · folga obrigatória em {{ M.brs(um.d.folga) }}</template><template v-if="um.sob"> · sobreaviso previsto</template><template v-if="um.d?.P.length"> · batidas {{ um.d.P.map(M.tt).join(' ') }}</template>
          </p>
        </template>

        <template v-if="!soVe">
          <h4>Mudar para</h4>
          <div class="ep-cods">
            <button v-for="k in CODS" :key="k" type="button" :data-k="k" :title="M.COD[k]" :aria-pressed="um?.cod === k" @click="muda(k)"><i class="cell" :class="'c-' + k">{{ k }}</i>{{ nomeCod(k) }}</button>
            <template v-if="M.turCic(e) && !M.turAsk(e)">
              <button v-for="t in turnosDe(M, e)" :key="t.k" type="button" :data-k="'T@' + t.k" :title="t.titulo" @click="muda('T@' + t.k)"><i class="cell c-T">T</i>{{ t.rotulo }}</button>
            </template>
          </div>
          <div class="ep-mais">
            <button type="button" class="ep-sec" :disabled="!temAjuste" title="Tira o ajuste manual: vale de novo o que o ciclo da pessoa manda" @click="muda('_ciclo')">Voltar à escala</button>
            <button v-if="comST.length" type="button" class="ep-sec" title="O dia continua de trabalho, com o mesmo horário" @click="tiraSobreaviso">Tirar o sobreaviso</button>
            <button type="button" class="ep-sec" title="Deixa sem escala lançada" @click="confirma('branco', () => muda('BR'))">{{ conf === 'branco' ? 'Confirmar: deixar em branco' : 'Deixar em branco' }}</button>
          </div>
          <p v-if="confirmada" class="note">A escala desta equipe já está confirmada: mudar um dia pede nova confirmação.</p>
        </template>
      </template>

      <template v-else>
        <h3>{{ alertas.length ? 'Alertas do mês' : 'Nenhum alerta no mês' }}</h3>
        <p v-if="!alertas.length" class="note">{{ soVe ? 'Escolha um dia no calendário para ver os detalhes.' : 'Escolha um ou mais dias no calendário para mudar.' }}</p>
      </template>

      <ul v-if="!passo && alertas.length" class="ep-alertas" :aria-label="dias.size ? 'Alertas dos dias escolhidos' : 'Alertas do mês'">
        <li v-for="(x, i) in alertas" :key="i">
          <details>
            <summary><span class="pill" :class="x.sev">{{ x.sev === 'v' ? 'Violação' : x.sev === 'a' ? 'Atenção' : 'Info' }}</span> <b>{{ x.quando }}</b> {{ x.txt }}</summary>
            <p><b>Regra</b><template v-if="x.cl"> ({{ x.cl }})</template>: {{ regraDe(M, x)[1] }}</p>
            <p><b>Como corrigir</b>: {{ regraDe(M, x)[2] }}</p>
            <button v-if="x.dia != null && !dias.has(M.ds(x.dia))" type="button" class="lnk" @click="escolher([M.ds(x.dia)])">Ir para o dia</button>
          </details>
        </li>
      </ul>

      <p v-if="!passo && !dias.size && !soVe" class="ep-fim">
        <button v-if="tudoBranco" type="button" class="ep-sec" @click="aba = 'fixa'">Preencher a escala do mês</button>
        <button v-else type="button" class="lnk" title="Deixa em branco todos os dias, para lançar a escala do zero" @click="confirma('mes', limpaMes)">{{ conf === 'mes' ? 'Confirmar: deixar tudo em branco' : X.PER ? 'Limpar a escala do período' : 'Limpar a escala do mês' }}</button>
      </p>
    </template>
  </PessoaSemanas>
</template>

<script setup>
// Janela da pessoa na Escala: o mês por semana, com o ajuste de um ou vários dias e a troca do ciclo e do horário.
import { computed, inject, ref, shallowRef, watch } from 'vue'
import JnPessoa from './JnPessoa.vue'
import PessoaSemanas from './PessoaSemanas.vue'
import { useSessao } from '../../composables/useSessao'
import { CODS, nomeCod, nomeCurto, opcoesHorario, perguntaDoAjuste, regraDe, semanasDe, turnosDaLista, turnosDe, valoresDoAjuste } from '../../utils/jornada/semanas.js'

const J = inject('jornada')
const { M, X } = J
const { usuario } = useSessao()
const soVe = computed(() => !!usuario.value?.somente_leitura)

const p = computed(() => J.popup.value)
const e = computed(() => (J.tick.value, M.empOf(p.value?.mat)))
const o = computed(() => (J.tick.value, J.EV.value.find(x => x.e.mat === e.value.mat) || M.evalEmp(e.value, X.mes)))
const equipe = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  const k = M.gk(e.value)
  const L = J.VIS.value.filter(x => M.gk(x.e) === k).map(x => x.e.mat)
  return L.includes(e.value.mat) ? L : [e.value.mat]
})
// na lista da equipe: o mês de cada um em uma linha, e o alerta mais grave
const lista = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  return equipe.value.map(mat => {
    const x = J.EV.value.find(y => y.e.mat === mat) || M.evalEmp(M.empOf(mat), X.mes)
    const v = x.al.filter(y => y.sev === 'v').length
    const a = x.al.filter(y => y.sev === 'a').length
    return {
      k: mat, nome: x.e.nome, info: x.trab + ' de trabalho, ' + x.rep + (x.rep === 1 ? ' folga' : ' folgas'),
      alerta: v ? v + (v > 1 ? ' violações' : ' violação') : a ? a + (a > 1 ? ' pontos de atenção' : ' ponto de atenção') : '', cls: v ? 'v' : 'a'
    }
  })
})
const tituloEquipe = computed(() => (J.tick.value, M.gk(e.value)))
const sub = computed(() => (J.tick.value, [e.value.mat, e.value.funcao, e.value.base + ' · ' + e.value.equipe, M.horTxt(e.value).replace(/ · .*$/, '')].filter(Boolean).join('  |  ')))
const iMes = computed(() => M.MESES.indexOf(J.mes.value))
const nomeMes = computed(() => M.MN[+J.mes.value.slice(5) - 1] + '/' + J.mes.value.slice(0, 4))
const abre = mat => J.abrirPop({ tipo: 'pessoa', mat })

const aba = ref(p.value.aba || 'dias')
const dias = shallowRef(new Set(p.value.n != null ? [M.ds(p.value.n)] : []))
const passo = shallowRef(null)
const feito = shallowRef(null) // { texto, antes: o que os dias tinham, para desfazer }
const versao = ref(0)
const conf = ref('')
let tc
function confirma(k, fn) {
  if (conf.value === k) {
    conf.value = ''
    fn()
    return
  }
  conf.value = k
  clearTimeout(tc)
  tc = setTimeout(() => (conf.value = ''), 5000)
}
function escolher(L) {
  dias.value = new Set([...L].sort())
  passo.value = null
  conf.value = ''
  if (L.length) aba.value = 'dias'
}
// trocou de pessoa ou de mês: a seleção e o desfazer eram dos dias de antes
watch([() => p.value?.mat, J.mes], () => {
  escolher([])
  feito.value = null
  versao.value++
})
watch(p, v => v?.n != null && escolher([M.ds(v.n)]))

// ---- os dias do mês, com a ponta das semanas dos meses vizinhos ----
const diasMes = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  const [a, m] = J.mes.value.split('-').map(Number)
  const i = Date.UTC(a, m - 1, 1) / 864e5
  const f = Date.UTC(a, m, 0) / 864e5
  const R = M.rng(X.mes)
  const out = []
  for (let n = i - M.wd(i); n <= f + 6 - M.wd(f); n++) {
    const s = M.ds(n)
    const d = o.value.D[n]
    const c = d ? d.c : M.previsto(e.value, n)
    const cod = M.codVis(e.value, n, c)
    const aj = X.S.aj[e.value.mat]?.[s]
    const trab = M.WORK.has(c)
    const tu = M.turDia(e.value, n, c)
    const H = trab ? M.horDia(e.value, n) : null
    const semTurno = trab && !tu && !aj?.sh && M.turObrig(M.noDia(e.value, n))
    const hora = !trab || aj?.sh || semTurno ? '' : tu ? tu.txt : M.tt(H.ent) + '–' + M.tt(H.sai)
    const fora = n < i || n > f
    const sob = M.sobHas(e.value.mat, s)
    const marcas = fora ? [] : [semTurno && 'sem turno', sob && 'sobreaviso', d?.wk && 'batida', aj?.c && c !== 'BR' && 'ajuste'].filter(Boolean)
    out.push({
      s, n, d, c, b: M.base(e.value, n), aj, cod, trab, pm: H ? H.pm : 0, sob, fora, hora, nome: nomeCurto(cod), marcas,
      num: +s.slice(8) + (fora || +s.slice(8) === 1 ? ' ' + M.MN[+s.slice(5, 7) - 1] : ''),
      cls: M.dhCls(n, e.value.base), hoje: s === M.HOJE, ruim: !fora && o.value.bad.has(n), no: n >= R.a && n <= R.b,
      dica: M.WDN[M.wd(n)] + ' ' + M.br(s) + ' · ' + (M.COD[cod] || cod) + (hora ? ' ' + hora : '') + (M.dhTit(n, e.value.base) ? ' · ' + M.dhTit(n, e.value.base) : '') + (marcas.length ? ' · ' + marcas.join(', ') : '')
    })
  }
  return out
})
const semanas = computed(() => semanasDe(diasMes.value).map(L => {
  const [a, b] = [L[0], L[6]]
  const t = L.filter(d => d.trab)
  const r = L.filter(d => M.REST.has(d.c)).length
  const branco = L.filter(d => !d.fora && d.c === 'BR').length
  const quando = 'sem. ' + M.brs(a.n) + '–' + M.brs(b.n)
  const al = o.value.al.filter(x => x.sev !== 'i' && (x.quando === quando || (x.dia != null && x.dia >= a.n && x.dia <= b.n)))
  const v = al.filter(x => x.sev === 'v').length
  return {
    k: a.s,
    rotulo: M.brs(a.n) + ' a ' + M.brs(b.n),
    dias: L,
    resumo: [
      { t: t.length + (t.length === 1 ? ' dia' : ' dias') + (t.length ? ', ' + M.hm(t.reduce((s, d) => s + d.pm, 0) / 60) : '') },
      { t: r + (r === 1 ? ' folga' : ' folgas') },
      branco && { t: branco + ' em branco' },
      al.length && { t: v ? v + (v > 1 ? ' violações' : ' violação') : al.length + ' atenção', cls: v ? 'v' : 'a' }
    ].filter(Boolean)
  }
}))
const resumo = computed(() => {
  const x = o.value
  const min = M.rng(X.mes).full ? x.min : (x.minP ?? null)
  return [
    { v: x.trab, t: 'dias de trabalho' },
    { v: x.rep, t: (x.rep === 1 ? 'folga' : 'folgas') + (min == null ? '' : ' (mínimo ' + min + ')'), cls: min != null && x.rep < min ? 'v' : '' },
    { v: x.dom, t: x.dom === 1 ? 'domingo de folga' : 'domingos de folga' },
    { v: x.seq, t: 'dias seguidos, no máximo', cls: x.seq > 6 ? 'v' : '' }
  ]
})

// ---- o painel do lado ----
const escolhidos = computed(() => diasMes.value.filter(d => dias.value.has(d.s)))
const um = computed(() => (escolhidos.value.length === 1 ? escolhidos.value[0] : null))
const tituloDias = computed(() => (um.value ? M.WDN[M.wd(um.value.n)] + ', ' + M.br(um.value.s) : escolhidos.value.length + ' dias escolhidos'))
const tudoBranco = computed(() => diasMes.value.length > 0 && diasMes.value.every(d => d.c === 'BR'))
const temAjuste = computed(() => escolhidos.value.some(d => d.aj && (d.aj.c || d.aj.st)))
const comST = computed(() => escolhidos.value.filter(d => M.temST(e.value, d.n, d.c)))
const confirmada = computed(() => (J.tick.value, M.cfEstado(M.gk(e.value)).s === 'c'))
const turnos = computed(() => turnosDaLista(M, [M.noDia(e.value, escolhidos.value[0]?.n ?? M.dn(M.HOJE))]))
const alertas = computed(() => {
  const ordem = { v: 0, a: 1, i: 2 }
  return o.value.al.filter(x => (dias.value.size ? x.dia != null && dias.value.has(M.ds(x.dia)) : x.sev !== 'i')).sort((a, b) => ordem[a.sev] - ordem[b.sev] || (a.dia ?? 0) - (b.dia ?? 0))
})

// ---- gravar (os mesmos caminhos da grade) ----
function salva(V) {
  const mat = e.value.mat
  const L = Object.entries(V)
  if (L.length === 1) {
    J.saveAj(mat, L[0][0], L[0][1])
    return
  }
  const A = (X.S.aj[mat] = X.S.aj[mat] || {})
  for (const [s, v] of L) A[s] = v
  J.ajFila(mat)
  J.render()
}
function aplica(V, texto) {
  const A = X.S.aj[e.value.mat] || {}
  const antes = Object.fromEntries(Object.keys(V).map(s => [s, A[s] || null]))
  salva(V)
  feito.value = { texto, antes }
  passo.value = null
}
const quantos = n => (n === 1 ? M.br([...dias.value][0]).slice(0, 5) : n + ' dias')
function muda(k) {
  const L = [...dias.value]
  const tipo = perguntaDoAjuste(M, e.value, L, k)
  if (tipo) passo.value = { tipo, k }
  else grava(k)
}
function grava(k, escolha) {
  const L = [...dias.value]
  const nome = k === '_ciclo' ? 'de volta à escala' : nomeCod(k.split('@')[0])
  aplica(valoresDoAjuste(M, e.value, L, k, escolha, X.S.aj[e.value.mat]), 'Salvo: ' + quantos(L.length) + ', ' + nome + '.')
}
function tiraSobreaviso() {
  aplica(Object.fromEntries(comST.value.map(d => [d.s, M.tiraST(d.aj)])), 'Salvo: sobreaviso retirado.')
}
function desfazer() {
  salva(feito.value.antes)
  feito.value = { texto: 'Mudança desfeita.' }
}
function limpaMes() {
  const R = M.rng(X.mes)
  const A = X.S.aj[e.value.mat] || {}
  const antes = {}
  for (let n = R.ma; n <= R.mb; n++) antes[M.ds(n)] = A[M.ds(n)] || null
  J.limpaAj([e.value])
  feito.value = { texto: 'Salvo: escala em branco.', antes }
}
function escalaSalva() {
  versao.value++
  feito.value = { texto: 'Escala salva.' }
}
</script>

<style scoped>
.ep-abas {
  display: grid;
  grid-template-columns: 1fr 1fr;
  margin: 0 0 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  overflow: hidden;
}
.jn-raiz .ep-abas button {
  min-height: 38px !important;
  padding: 0 8px !important;
  border: 0 !important;
  border-radius: 0 !important;
  background: transparent !important;
  color: var(--muted) !important;
  font-weight: 600 !important;
}
.jn-raiz .ep-abas button[aria-selected='true'] {
  background: var(--accent-soft) !important;
  color: var(--accent) !important;
  font-weight: 700 !important;
}
.jn-raiz .ep-abas button:focus-visible {
  outline-offset: -3px;
}
.jn-raiz h3 {
  margin: 0 0 4px;
  font-size: 15px;
  text-transform: none;
  letter-spacing: 0;
  color: var(--fg);
}
h4 {
  margin: 14px 0 6px;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.4;
  letter-spacing: 0;
}
p {
  margin: 0 0 4px;
}
.jn-raiz p.note {
  margin: 0 0 4px;
}
.ep-tit {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
}
.ep-feito,
.ep-erro {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin: 0 0 12px;
  padding: 7px 12px;
  border-radius: 8px;
  background: var(--sup-soft);
  color: var(--sup);
  font-weight: 600;
}
.ep-erro {
  background: var(--nao-soft);
  color: var(--nao);
}
.jn-raiz .ep-feito .lnk {
  color: inherit;
  white-space: nowrap;
}
.ep-cods {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}
.jn-raiz .ep-cods button {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: center;
  gap: 8px;
  min-height: 42px !important;
  padding: 4px 8px !important;
  font-size: 12.5px;
  font-weight: 600 !important;
  line-height: 1.2;
  text-align: left;
}
.jn-raiz .ep-cods .cell {
  width: 32px;
  height: 26px;
  margin: 0;
  line-height: 24px;
  font-style: normal;
  cursor: inherit;
}
.jn-raiz .ep-cods button[aria-pressed='true'] {
  border-color: var(--accent) !important;
  background: var(--accent-soft) !important;
}
.ep-mais {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 12px 0 10px;
}
.jn-raiz .ep-sec {
  min-height: 34px !important;
  padding: 0 12px !important;
  font-size: 12.5px;
  font-weight: 600 !important;
}
.jn-raiz .ep-sec:disabled {
  opacity: 0.45;
  cursor: default;
}
.ep-lista {
  display: grid;
  gap: 6px;
  margin: 10px 0 12px;
}
.jn-raiz .ep-lista button {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  min-height: 42px !important;
  text-align: left;
}
.ep-lista span {
  font-weight: 500;
  white-space: nowrap;
}
.ep-alertas {
  margin: 12px 0 0;
  padding: 0;
  list-style: none;
}
.ep-alertas li {
  border-top: 1px solid var(--line);
}
.jn-raiz .ep-alertas details {
  padding: 9px 0;
  border: 0;
  border-radius: 0;
  background: none;
  box-shadow: none;
}
.jn-raiz .ep-alertas summary {
  margin: 0;
  color: var(--fg);
  font-size: 13px;
  font-weight: 500;
  line-height: 1.45;
  letter-spacing: 0;
  text-transform: none;
}
.ep-alertas details p {
  margin: 8px 0 0;
  font-size: 13px;
}
.ep-fim {
  margin-top: 16px;
}
</style>
