<template>
  <form v-if="L.length" class="pes" :class="{ embutida }" @submit.prevent="salvar" @keydown.esc="J.fecharPop()">
    <header v-if="!embutida">
      <div>
        <b>{{ um ? um.nome : L.length + ' pessoas selecionadas' }}</b>
        <span class="note">{{ um ? um.mat + ' · ' + um.equipe : nomes }}</span>
      </div>
      <button id="pX" type="button" class="lnk" @click="J.fecharPop()">Fechar</button>
    </header>

    <dl class="quadro" :class="{ mudou }">
      <template v-if="um">
        <div>
          <dt>Hoje</dt>
          <dd>{{ dias(agora) }}<br>{{ M.pesHoras(agora) }}</dd>
        </div>
        <div v-if="virada && !(mudou && !falta && desde <= virada)">
          <dt>De {{ ddmm(virada) }}</dt>
          <dd>{{ dias(um) }}<br>{{ M.pesHoras(um) }}</dd>
        </div>
        <div v-if="mudou && !falta" class="novo">
          <dt>De {{ ddmm(desde) }}</dt>
          <dd>{{ dias(sim) }}<br>{{ M.pesHoras(sim) }}</dd>
        </div>
      </template>
      <div v-else>
        <dt>Hoje</dt>
        <dd v-for="g in grupos.slice(0, 4)" :key="g.t"><b>{{ g.n }}</b> {{ g.n > 1 ? 'pessoas' : 'pessoa' }}: {{ g.t }}</dd>
        <dd v-if="grupos.length > 4">e mais {{ grupos.length - 4 }} horários diferentes</dd>
        <dd v-if="nVirada" class="note">{{ nVirada === 1 ? '1 pessoa já tem' : nVirada + ' pessoas já têm' }} mudança marcada para a frente. As perguntas abaixo mostram a escala nova.</dd>
      </div>
    </dl>

    <label>Em que dias trabalha?
      <select id="pDias" v-model="f.dias" @change="trocaDias">
        <option v-if="orig.dias === MISTO" :value="MISTO">Diferentes: manter o de cada um</option>
        <option value="">{{ padrao }}</option>
        <option v-for="c in ciclos" :key="c.id" :value="c.id">{{ c.nome }}</option>
      </select>
    </label>
    <label v-if="inicio === 'folga'">Folga em
      <select id="pFolga" :value="diaIni" @change="trocaFolga(+$event.target.value)">
        <option v-if="orig.ini === MISTO && igual('dias') && !f.ini" :value="-1">Diferentes: manter a de cada um</option>
        <option v-for="o in folgas" :key="o.k" :value="o.k">{{ o.t }}</option>
      </select>
    </label>
    <label v-else-if="inicio">{{ inicio === 'dia' ? 'Primeiro dia de trabalho' : 'Semana em que o rodízio começa' }}
      <input id="pIni" v-model="f.ini" type="date">
      <span v-if="inicio === 'semana' && f.ini" class="note">Conta da segunda-feira, {{ M.br(M.segunda(f.ini)) }}.</span>
    </label>

    <fieldset v-if="n12">
      <legend>{{ doze ? 'Em que turno?' : 'Turno de quem faz 12x36 (' + n12 + ')' }}</legend>
      <div class="turnos">
        <button v-for="t in turnos" :key="t.k" type="button" :data-tv="t.k" :aria-pressed="turno === t.k" @click="escolheTurno(t.k)">{{ t.nome }}<span>{{ t.h }}</span></button>
      </div>
      <p v-if="!turno" class="note">{{ f.tu === MISTO ? 'Turnos diferentes: cada um fica no seu, a não ser que você escolha.' : 'Turno ainda não escolhido.' }}</p>
    </fieldset>
    <p v-if="turnosDoCiclo" class="note fixo">O horário segue o turno de cada dia da escala. Para trocar o turno de um dia, clique nele no calendário.<template v-if="semEfeito"><br><b>O horário {{ semEfeito }}, escolhido antes, não vale nestes dias.</b> Para usar esse horário, troque os dias acima.</template></p>
    <label v-else-if="!doze">Em que horário?
      <select id="pHq" v-model="f.hq" @change="trocaHorario">
        <option v-if="orig.hq === MISTO" :value="MISTO">Diferentes: manter o de cada um</option>
        <option value="">{{ automatico }}</option>
        <option v-if="temAdm" value="-">Do tipo de equipe</option>
        <option v-for="q in quadro" :key="q.id" :value="q.id">{{ q.nome }} · {{ q.h[0] }} às {{ q.h[3] }}</option>
        <option value="*">Outro horário…</option>
      </select>
      <span v-if="deTurno" class="note">{{ deTurno === 1 ? '1 pessoa não muda: ela trabalha' : deTurno + ' pessoas não mudam: elas trabalham' }} por turno (12x36 ou plantão 16h).</span>
    </label>

    <div v-if="outro" class="horas">
      <label v-for="(r, i) in ['Entrada', 'Sai p/ almoço', 'Volta', 'Saída']" :key="r">{{ r }}<input :id="'pH' + (i + 1)" v-model="f.h[i]" type="time"></label>
      <label v-if="!doze" title="Só se for diferente dos outros dias">Saída na sexta<input id="pHs" v-model="f.sx" type="time"></label>
    </div>

    <label v-if="mudou">A mudança vale a partir de
      <input id="pDesde" v-model="desde" type="date" :min="M.VIG" :max="M.FIM">
      <span class="note">Antes disso nada muda, só os dias em branco que você preencher.</span>
    </label>
    <label v-if="nBrancos" class="marca">
      <input id="pBranco" v-model="preenche" type="checkbox">
      <span>Preencher {{ nBrancos === 1 ? 'o dia em branco' : 'os ' + nBrancos + ' dias em branco' }} com esta escala<br><span class="note">{{ porMes }}. Os dias já marcados não mudam.</span></span>
    </label>

    <section v-if="um" aria-label="Próximos dias">
      <table class="previa">
        <caption>{{ mudou && !falta ? 'Como fica a partir de ' + M.br(desde) : preenche && nBrancos ? 'Como ficam as próximas semanas' : 'Como estão as próximas semanas' }}</caption>
        <thead><tr><th v-for="d in M.WDN" :key="d">{{ d }}</th></tr></thead>
        <tbody>
          <tr v-for="(s, i) in semanas" :key="i">
            <td v-for="d in s" :key="d.n" :class="{ passou: d.passou }" :title="M.br(M.ds(d.n)) + ': ' + (M.COD[d.c] || d.c) + (d.mao ? ' (marcado na grade)' : '')">
              <small>{{ d.dia }}</small><span :class="d.c === 'BR' ? 'branco' : 'c-' + d.c">{{ d.c === 'BR' ? '–' : d.c }}<i v-if="d.mao" /></span>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-if="marcados" class="note"><i class="ponto" /> Dia marcado na grade: não muda por aqui.</p>
    </section>

    <p class="fora note">
      {{ um ? 'Não bate ponto?' : 'Não batem ponto?' }}
      <button id="pFora" type="button" class="lnk" @click="tiraDaGrade">{{ confFora ? 'Confirmar: tirar da grade' : 'Mover para Definir folga' }}</button>
      <template v-if="confFora"><br>{{ um ? 'A pessoa sai' : 'As pessoas saem' }} da grade e {{ um ? 'vai' : 'vão' }} para a tabela Definir folga, com no mínimo 2 folgas por semana.</template>
    </p>

    <footer>
      <p v-if="falta && mudou" class="falta" role="status">{{ falta }}</p>
      <p v-else-if="podeSalvar && confirmada" class="note">A escala deste mês já está confirmada e vai pedir nova confirmação.</p>
      <button id="pSalva" type="submit" class="pri" :disabled="!podeSalvar || salvando">{{ salvando ? 'Salvando…' : um ? 'Salvar' : 'Salvar para ' + L.length + ' pessoas' }}</button>
    </footer>
  </form>
</template>

<script setup>
// Caixa que abre ao clicar no nome: duas perguntas (que dias, que horário), a prévia e um Salvar só.
// Com várias pessoas, o que elas têm de diferente fica em MISTO, e só o que for escolhido muda.
import { computed, inject, reactive, ref } from 'vue'

// embutida: dentro da janela da pessoa, que já tem o nome e o Fechar
const props = defineProps({ mats: { type: Array, required: true }, embutida: { type: Boolean, default: false } })
const emit = defineEmits(['pronto'])
const J = inject('jornada')
const { M, X } = J
const MISTO = '?'
const VAZIO = ['', '', '', '']

const L = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  return props.mats.map(M.empOf).filter(Boolean)
})
const um = computed(() => (L.value.length === 1 ? L.value[0] : null))
const nomes = computed(() => L.value.slice(0, 4).map(x => x.nome.split(' ')[0]).join(', ') + (L.value.length > 4 ? '…' : ''))
// a escala que vale hoje e, quando há mudança marcada para a frente, o dia em que ela começa
const hoje = e => M.semHist(M.noDia(e, M.dn(M.HOJE)))
const agora = computed(() => um.value && hoje(um.value))
const viradaDe = e => {
  const v = (e.hist || []).at(-1)
  return v && v.ate >= M.HOJE ? M.ds(M.dn(v.ate) + 1) : ''
}
const virada = computed(() => (um.value ? viradaDe(um.value) : ''))
const nVirada = computed(() => L.value.filter(viradaDe).length)
const ddmm = s => M.br(s).slice(0, 5)
const dias = e => M.pesDias(e) || 'Sem dias definidos'
const grupos = computed(() => {
  const m = new Map()
  for (const e of L.value) {
    const t = M.pesHoras(hoje(e))
    m.set(t, (m.get(t) || 0) + 1)
  }
  return [...m].map(([t, n]) => ({ t, n })).sort((a, b) => b.n - a.n)
})

// ---- o que está escolhido ----
const comum = () => {
  const E = L.value.map(M.pesEstado)
  const E12 = E.filter((_, i) => M.cicOf(L.value[i])?.reg12)
  const junta = k => (E.every(x => JSON.stringify(x[k]) === JSON.stringify(E[0][k])) ? E[0][k] : MISTO)
  const h = junta('h')
  return { dias: junta('dias'), ini: junta('ini'), hq: h === MISTO ? MISTO : junta('hq'), h: h === MISTO ? [...VAZIO] : [...h], sx: h === MISTO || junta('sx') === MISTO ? '' : junta('sx'), tu: !E12.length ? '' : E12.every(x => x.tu === E12[0].tu) ? E12[0].tu : MISTO }
}
const orig = comum()
const f = reactive({ ...orig, h: [...orig.h], ini: orig.ini === MISTO ? '' : orig.ini })
const igual = k => JSON.stringify(f[k]) === JSON.stringify(k === 'ini' && orig.ini === MISTO ? '' : orig[k])
const mudou = computed(() => ['dias', 'ini', 'hq', 'h', 'sx', 'tu'].some(k => !igual(k)))
// o estado de cada pessoa com o que foi escolhido aqui; o que não mudou continua o dela
// em 12x36 e no plantão 16h o horário vem do turno: um horário escolhido para o grupo não vale para eles
const porTurno = e => !!M.cicOf(e)?.reg12 || M.temTurnos(e)
const estado = e => {
  const s = M.pesEstado(e)
  if (!igual('dias') || !igual('ini')) Object.assign(s, { dias: f.dias === MISTO ? s.dias : f.dias, ini: f.ini })
  if (!igual('dias')) {
    const eram12 = M.cicOf(e)?.reg12
    s.tu = ''
    if (eram12 || vira12.value) Object.assign(s, { hq: '', h: [...VAZIO], sx: '' })
  }
  if (f.hq !== MISTO && !(porTurno(e) && igual('dias') && !doze.value) && (!igual('hq') || !igual('h') || !igual('sx'))) Object.assign(s, { hq: f.hq, h: [...f.h], sx: f.sx })
  if (f.tu !== MISTO && (!igual('tu') || !igual('dias')) && (vira12.value || (igual('dias') && M.cicOf(e)?.reg12))) s.tu = f.tu
  return s
}
const sim = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  return M.pesSimula(L.value[0], estado(L.value[0]))
})

// ---- opções ----
const vira12 = computed(() => f.dias[0] === '@' || !!X.S.cic.find(c => c.id === f.dias)?.reg12)
const vigias = computed(() => M.HQL().filter(q => q.k === 'r'))
const quadro = computed(() => M.HQL().filter(q => q.k !== 'r'))
const temAdm = computed(() => L.value.some(M.ehAdm))
const padrao = computed(() => (um.value ? 'Padrão da equipe: ' + dias(M.pesSimula(um.value, { dias: '', ini: '', hq: '', h: VAZIO, sx: '', tu: '' })) : 'Padrão da equipe de cada um'))
const automatico = computed(() => {
  if (!um.value) return 'Automático: o do setor ou da equipe de cada um'
  const a = M.pesSimula(um.value, { ...estado(um.value), hq: '', h: VAZIO, sx: '', tu: '' })
  const q = M.hqDe(a)
  return 'Automático: ' + (q ? q.nome + ' · ' : '') + a.h1 + ' às ' + a.h4
})
// nomes sem repetição: o 12x36 do quadro ao lado do 12x36 comum, e um só ciclo de semana fixa (as folgas são a pergunta seguinte)
const gira = (a, b) => a.length === b.length && (a + a).includes(b)
const ciclos = computed(() => {
  const V = vigias.value.map(q => ({ id: '@' + q.id, nome: '12x36, o sistema alterna com os colegas' + (vigias.value.length > 1 ? ' (' + q.nome + ')' : '') }))
  const vistos = []
  const C = []
  for (const c of X.S.cic) {
    if (M.semanal(c)) {
      const s = c.p.slice(0, 7)
      if (vistos.some(x => gira(x, s)) && c.id !== orig.dias) continue
      vistos.push(s)
      const n = [...s].filter(x => x !== 'F').length
      C.push({ id: c.id, nome: n + ' dias por semana, com folga fixa' })
    } else C.push({ id: c.id, nome: c.reg12 ? '12x36, a partir do dia que eu escolher' : M.cicNome(c) })
  }
  return [...C.filter(c => !c.nome.startsWith('12x36')), ...V, ...C.filter(c => c.nome.startsWith('12x36'))]
})
// semana fixa: a folga sai do dia da semana em que o ciclo começa
const diaIni = computed(() => (f.ini ? M.wd(M.dn(f.ini)) : orig.ini === MISTO && igual('dias') ? -1 : 0))
const folgas = computed(() => M.WDN.map((_, k) => ({ k, t: M.pesDias({ ciclo: f.dias, off: M.offIni(f.dias, M.ds(M.dn(M.ANC) + k)) }).replace(/^.*, folga /, '') })))
function trocaFolga(k) {
  const o = orig.ini && orig.ini !== MISTO ? M.wd(M.dn(orig.ini)) : 0
  f.ini = k < 0 || (igual('dias') && orig.ini !== MISTO && k === o) ? (orig.ini === MISTO ? '' : orig.ini) : M.ds(M.dn(M.ANC) + k)
}
const semEfeito = computed(() => {
  const s = um.value && M.pesEstado(um.value)
  if (!s || !s.hq || s.hq === '-') return ''
  if (s.hq === '*') return s.h[0] + ' às ' + s.h[3]
  const q = quadro.value.find(x => x.id === s.hq)
  return !q || q.id === 'gstc_16h' ? '' : q.nome
})
const inicio = computed(() => (f.dias === MISTO ? '' : M.pesInicio(f.dias)))
const sims = computed(() => (um.value ? [sim.value] : L.value.map(e => M.pesSimula(e, estado(e)))))
const n12 = computed(() => sims.value.filter(e => M.cicOf(e)?.reg12).length)
const doze = computed(() => (igual('dias') ? L.value.every(e => M.cicOf(e)?.reg12) : vira12.value || n12.value === L.value.length))
const deTurno = computed(() => (um.value || !igual('dias') ? 0 : L.value.filter(porTurno).length))
const turnosDoCiclo = computed(() => sims.value.every(M.temTurnos))
// o 12x36 que vem do quadro (vigia) ou da função da pessoa não aceita outro horário: ele é o próprio quadro
const doCiclo = computed(() => !!X.S.cic.find(c => c.id === f.dias))
const turnos = computed(() => {
  const h = (vigias.value.find(q => q.tu) || {}).h || ['07:00', '19:00', '19:00', '07:00']
  const T = [{ k: 'A', nome: 'Dia', h: h[0] + ' às ' + h[1] }, { k: 'B', nome: 'Noite', h: h[2] + ' às ' + h[3] }]
  return doCiclo.value ? [...T, { k: '*', nome: 'Outro', h: 'digitar' }] : T
})
const turno = computed(() => (f.tu === 'A' || f.tu === 'B' ? f.tu : doCiclo.value && f.tu !== MISTO && f.hq === '*' ? '*' : ''))
const outro = computed(() => !turnosDoCiclo.value && (doze.value ? turno.value === '*' : f.hq === '*'))

let zerou = false
function trocaDias() {
  const c = X.S.cic.find(x => x.id === f.dias)
  const doOrig = { hq: orig.hq, h: [...orig.h], sx: orig.sx }
  if (igual('dias')) {
    Object.assign(f, orig, doOrig, { ini: orig.ini === MISTO ? '' : orig.ini })
    zerou = false
    return
  }
  // o horário continua o mesmo quando só os dias mudam; entrando ou saindo do 12x36 ele recomeça
  Object.assign(f, { ini: '', tu: c && c.reg12 ? 'A' : '' })
  if (vira12.value || L.value.every(e => M.cicOf(e)?.reg12)) {
    Object.assign(f, { hq: '', h: [...VAZIO], sx: '' })
    zerou = true
  } else if (zerou) {
    Object.assign(f, doOrig)
    zerou = false
  }
}
function horasIniciais(h, sx) {
  if (!f.h.some(Boolean)) Object.assign(f, { h, sx: sx || '' })
}
function trocaHorario() {
  if (f.hq === '*') {
    const e = L.value[0]
    horasIniciais([e.h1, e.h2, e.h3, e.h4], e.hsx)
  } else Object.assign(f, f.hq === orig.hq ? { h: [...orig.h], sx: orig.sx } : { h: [...VAZIO], sx: '' })
}
function escolheTurno(k) {
  if (k === '*') {
    Object.assign(f, { tu: '', hq: '*' })
    horasIniciais(['07:00', '12:00', '13:00', '20:00'])
  } else f.tu = f.tu === k && !doCiclo.value ? '' : k
}

// ---- a partir de quando, e os dias em branco ----
const desde = ref(M.pesDesde())
const preenche = ref(true)
const brancos = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  return L.value.map(M.pesBrancos)
})
const nBrancos = computed(() => brancos.value.reduce((n, b) => n + b.length, 0))
const porMes = computed(() => {
  const m = new Map()
  for (const d of brancos.value.flat()) m.set(d.slice(0, 7), (m.get(d.slice(0, 7)) || 0) + 1)
  return [...m].sort((a, b) => (a[0] < b[0] ? -1 : 1)).map(([k, n]) => n + ' em ' + M.MN[+k.slice(5) - 1]).join(', ')
})

const falta = computed(() => {
  if (mudou.value && !(desde.value >= M.VIG && desde.value <= M.FIM)) return 'Escolha uma data de ' + M.br(M.VIG) + ' a ' + M.br(M.FIM) + '.'
  if (inicio.value && inicio.value !== 'folga' && !f.ini && !(orig.dias === f.dias && orig.ini === MISTO)) return inicio.value === 'dia' ? 'Escolha o primeiro dia de trabalho.' : 'Escolha a semana em que o rodízio começa.'
  if (!outro.value) return ''
  if (f.h.some(x => !x)) return 'Preencha os quatro horários.'
  const [a, b, c, d] = f.h.map(M.mins)
  if (!(a < b && b <= c && c < d)) return 'Confira a ordem: entrada, almoço, volta e saída.' + (doze.value ? ' Para virar a noite, escolha Noite.' : '')
  if (f.sx && M.mins(f.sx) <= c) return 'A saída na sexta tem de ser depois da volta do almoço.'
  return ''
})
const podeSalvar = computed(() => (mudou.value ? !falta.value : preenche.value && nBrancos.value > 0))
// só pede nova confirmação quando o mês aberto na tela é atingido
const confirmada = computed(() => {
  const mes = X.mes
  if (!(mudou.value && desde.value.slice(0, 7) <= mes) && !(preenche.value && brancos.value.some(b => b.some(d => d.slice(0, 7) === mes)))) return false
  return [...new Set(L.value.map(M.gk))].some(k => M.cfEstado(k).s === 'c')
})

// ---- prévia: da segunda desta semana em diante, ou da semana em que a mudança começa ----
const semanas = computed(() => {
  const muda = mudou.value && !falta.value
  const nova = muda ? sim.value : M.semHist(um.value)
  // a mudança pode começar num dia que já passou: a prévia abre nele
  const de = muda ? M.dn(desde.value) : 0
  const ini = muda ? de : Math.max(M.dn(M.HOJE), M.dn(M.VIG))
  const seg = ini - M.wd(ini)
  const c = M.cicOf(nova)
  const n = M.semanal(c) ? 2 : Math.min(4, Math.max(2, Math.ceil((c?.p.length || 0) / 7)))
  return Array.from({ length: n }, (_, s) =>
    Array.from({ length: 7 }, (_, i) => {
      const d = seg + s * 7 + i
      const a = X.S.aj[um.value.mat]?.[M.ds(d)]
      const br = a && a.c === 'BR'
      const seguinte = br || (muda && d >= de) ? nova : um.value
      return { n: d, dia: +M.ds(d).slice(8), c: a && a.c && !(br && preenche.value) ? a.c : M.base(seguinte, d), mao: !!(a && a.c && !br), passou: d < ini }
    })
  )
})
const marcados = computed(() => semanas.value.some(s => s.some(d => d.mao)))

// ---- gravar ----
const salvando = ref(false)
async function salvar() {
  if (!podeSalvar.value || salvando.value) return
  salvando.value = true
  await J.pesGrava(L.value.map((e, i) => ({ e, s: mudou.value ? estado(e) : null, dias: preenche.value ? brancos.value[i] : [] })), desde.value)
  if (props.embutida) emit('pronto')
  else J.fecharPop()
}
const confFora = ref(false)
function tiraDaGrade() {
  if (!confFora.value) {
    confFora.value = true
    return
  }
  J.fecharPop()
  J.setFora(L.value.map(x => x.mat), true, 'Definir folga')
}
</script>

<style scoped>
.pes { display: grid; gap: 12px; scrollbar-width: thin; max-height: calc(100vh - 140px); overflow: auto; margin: -4px -12px -4px -4px; padding: 4px 12px 4px 4px; }
.pes.embutida { max-height: none; overflow: visible; margin: 0; padding: 0; }
.embutida > label:not(.marca), .embutida .horas label { display: flex; flex-direction: column; gap: 4px; }
.jn-raiz .embutida select, .jn-raiz .embutida input:not([type='checkbox']) { width: 100%; }
.embutida footer { bottom: -16px; margin-bottom: -16px; padding-bottom: 16px; }
.pes p, .pes dl, .pes dd { margin: 0; }
header { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
header .note { display: block; }
.pes > label, .horas label { font-weight: 600; font-size: 13px; }
.quadro { display: grid; gap: 8px; background: var(--sunken); border-radius: var(--r-sm); padding: 10px 12px; font-size: 13px; line-height: 1.45; }
.quadro > div { display: grid; grid-template-columns: 62px 1fr; gap: 0 8px; }
.quadro dt { color: var(--muted); }
.quadro dd { grid-column: 2; }
.quadro.mudou > div:not(.novo):not(:last-child) { opacity: .65; }
.quadro .novo dt, .quadro .novo dd { color: var(--accent); font-weight: 700; }
fieldset { border: 0; padding: 0; margin: 0; min-width: 0; }
legend { font-weight: 600; font-size: 13px; padding: 0; margin-bottom: 4px; }
fieldset .note { margin-top: 6px; }
.turnos { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 6px; }
.jn-raiz .turnos button { min-height: 50px !important; padding: 4px 6px !important; line-height: 1.35; }
.turnos span { display: block; font-weight: 500; font-size: 12px; }
.jn-raiz .turnos button[aria-pressed='true'] { background: var(--accent-bg) !important; border-color: var(--accent-bg) !important; color: #fff !important; }
.pes .marca { display: grid; grid-template-columns: auto 1fr; gap: 8px; align-items: start; }
.jn-raiz .marca input { width: 18px; height: 18px; min-height: 0; margin: 1px 0 0; accent-color: var(--accent-bg); }
.pes label .note { font-weight: 400; }
.fixo { background: var(--sunken); border-radius: var(--r-sm); padding: 10px 12px; }
.horas { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
.jn-raiz .horas input { padding: 6px !important; min-width: 0; }
.horas label { justify-content: end; white-space: nowrap; }
.previa { width: 100%; border-collapse: separate; border-spacing: 3px; table-layout: fixed; min-width: 0; }
.previa caption { text-align: left; font-size: 13px; font-weight: 600; padding: 0 0 4px; color: inherit; caption-side: top; }
.previa th { background: none !important; color: var(--muted) !important; font-size: 11px; font-weight: 500; padding: 0; text-align: center; border: 0; text-transform: none; letter-spacing: 0; }
.previa td { padding: 0; border: 0; text-align: center; background: none; }
.previa td.passou { opacity: .4; }
.previa small { display: block; font-size: 11px; color: var(--muted); line-height: 1.3; }
.previa td > span { display: block; position: relative; border-radius: 6px; font-size: 12px; font-weight: 700; line-height: 24px; }
.previa .branco { background: var(--sunken); color: var(--muted); }
.previa i { position: absolute; top: 3px; right: 3px; width: 4px; height: 4px; border-radius: 50%; background: currentColor; }
.ponto { display: inline-block; width: 5px; height: 5px; border-radius: 50%; background: currentColor; vertical-align: middle; margin-right: 2px; }
footer { display: grid; gap: 8px; position: sticky; bottom: -4px; background: var(--surface); padding: 10px 0 4px; border-top: 1px solid var(--line); }
.jn-raiz footer .pri { width: 100%; background: var(--accent-bg) !important; border-color: var(--accent-bg) !important; color: #fff !important; }
.jn-raiz footer .pri:disabled { opacity: .45; }
.falta { color: var(--par); font-size: 13px; font-weight: 600; }
</style>
