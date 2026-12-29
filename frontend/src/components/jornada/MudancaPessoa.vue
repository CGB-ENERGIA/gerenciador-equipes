<template>
  <PessoaSemanas
    :nome="nome"
    :sub="p ? [p.chapa, p.funcao, p.grupo, p.horario].filter(Boolean).join('  |  ') : ''"
    :periodo="periodo"
    :antes="antes"
    :depois="depois"
    :posicao="equipe.indexOf(p) + 1"
    :total="p ? equipe.length : 1"
    :equipe="lista"
    :titulo-equipe="tituloEquipe"
    :atual="p?.chapa"
    :com-lista="comLista"
    :resumo="resumo"
    :semanas="semanas"
    :escolhidos="escolhidos"
    vazio="Esta pessoa não tem previsto congelado neste período."
    dica="O dia contornado mudou: riscado está o previsto e, embaixo, como ficou. Para vários dias, arraste, use Shift ou clique na semana."
    @fechar="emit('fechar')"
    @mes="d => emit('mes', d)"
    @abrir="k => emit('pessoa', equipe.find(x => x.chapa === k))"
    @pessoa="d => emit('pessoa', equipe[equipe.indexOf(p) + d])"
    @escolher="L => (escolhidos = new Set([...L].sort()))"
  >
    <template v-if="p">
      <p v-if="salvo" class="mp-feito" role="status">{{ salvo }}</p>

      <!-- um dia: o que era, o que é, e cada mudança -->
      <template v-if="um">
        <div class="mp-tit"><h3>{{ um.d.sem }}, {{ br(um.d.s) }}</h3><button type="button" class="lnk" @click="escolhidos = new Set()">Ver todos</button></div>
        <dl>
          <dt>Previsto</dt><dd>{{ nomeDia(um.c.previsto) }}</dd>
          <dt>Atual</dt><dd><b>{{ nomeDia(um.c.atual) }}</b>{{ um.c.voltou ? ' (voltou ao previsto)' : '' }}</dd>
        </dl>
        <p v-if="!um.c.historico.length" class="note">{{ um.c.mudou ? '' : 'Este dia está como previsto.' }}</p>
        <ol v-else class="mp-hist" aria-label="Histórico do dia">
          <li v-for="(h, i) in [...um.c.historico].reverse()" :key="i">
            <b>{{ descreve(h.de) }} → {{ descreve(h.para) }}</b><br>
            <span class="note">{{ autor(h) }}, {{ brHora(h.em) }} · {{ h.onde }}</span>
            <p>{{ h.motivo ? 'Motivo: ' + h.motivo : 'Sem motivo informado' }}<span v-if="h.motivo_por" class="note"> ({{ h.motivo_por }})</span></p>
          </li>
        </ol>
      </template>

      <!-- o resumo da pessoa: cada dia que mudou -->
      <template v-else>
        <div class="mp-tit"><h3>{{ escolhidos.size ? escolhidos.size + ' dias escolhidos' : mudados.length ? 'O que mudou' : 'Tudo como previsto' }}</h3><button v-if="escolhidos.size" type="button" class="lnk" @click="escolhidos = new Set()">Ver todos</button></div>
        <p v-if="!mudados.length" class="note">{{ escolhidos.size ? 'Nenhum dos dias escolhidos mudou.' : 'Nenhum dia mudou desde o congelamento.' }}</p>
        <ul v-else class="mp-lista">
          <li v-for="x in mudados" :key="x.d.s">
            <button type="button" @click="escolhidos = new Set([x.d.s])">
              <b>{{ x.d.sem }} {{ br(x.d.s).slice(0, 5) }}</b>
              <span>{{ descreve(x.c.previsto) }} → {{ descreve(x.c.atual) }}</span>
              <small :class="{ falta: x.c.pendente }">{{ x.c.pendente ? 'Falta o motivo' : x.c.historico.at(-1)?.motivo }}</small>
            </button>
          </li>
        </ul>
      </template>

      <form v-if="podeMotivo && alvo.length" @submit.prevent="salvar">
        <label for="mpMotivo">{{ um ? (um.c.pendente ? 'Motivo da mudança' : 'Trocar o motivo') : 'Motivo para ' + (alvo.length === 1 ? 'o dia' : 'os ' + alvo.length + ' dias') + ' sem motivo' }}</label>
        <textarea id="mpMotivo" v-model="texto" rows="3" />
        <p v-if="erro" class="mp-erro" role="alert">{{ erro }}</p>
        <button type="submit" class="pri" :disabled="!texto.trim() || salvando">{{ salvando ? 'Salvando…' : 'Salvar motivo' }}</button>
      </form>
      <p class="mp-fim"><button type="button" class="lnk" @click="emit('escala', p)">Abrir na Escala{{ podeMotivo ? ' para ajustar' : '' }}</button></p>
    </template>
  </PessoaSemanas>
</template>

<script setup>
// Janela da pessoa em Mudanças da Escala: as semanas com o previsto e o atual, o histórico do dia e o motivo.
import { computed, ref, shallowRef, watch } from 'vue'
import PessoaSemanas from './PessoaSemanas.vue'
import { autor, br, brHora, descreve, salvarMotivo } from '../../utils/jornada/mudancas.js'
import { nomeCod, nomeCurto, semanasDe } from '../../utils/jornada/semanas.js'

const props = defineProps({
  p: { type: Object, default: null }, // a pessoa como está em abrir(); null se ela não tem previsto no período
  nome: { type: String, required: true },
  dia: { type: String, default: '' }, // já abre neste dia
  dias: { type: Array, required: true },
  equipe: { type: Array, required: true },
  tituloEquipe: { type: String, default: '' },
  comLista: { type: Boolean, default: false }, // aberta pelo cabeçalho da equipe
  periodo: { type: String, required: true },
  antes: { type: Boolean, default: true },
  depois: { type: Boolean, default: true },
  hoje: { type: String, required: true },
  podeMotivo: { type: Boolean, default: false },
  meses: { type: Array, required: true } // nomes curtos dos 12 meses
})
const emit = defineEmits(['fechar', 'mes', 'pessoa', 'salvo', 'escala'])

const escolhidos = shallowRef(new Set(props.dia ? [props.dia] : []))
const texto = ref('')
const erro = ref('')
const salvo = ref('')
const salvando = ref(false)
watch([() => props.p?.chapa, () => props.periodo], () => (escolhidos.value = new Set()))
watch(escolhidos, () => {
  texto.value = ''
  erro.value = ''
  salvo.value = ''
})

const lista = computed(() => props.equipe.map(x => ({
  k: x.chapa, nome: x.nome, info: x.mudados ? x.mudados + (x.mudados === 1 ? ' dia mudou' : ' dias mudaram') : 'Como previsto',
  alerta: x.semMotivo ? x.semMotivo + ' sem motivo' : '', cls: 'a'
})))
const nomeDia = d => (d.cod ? nomeCod(d.cod) + (d.horario ? ', ' + d.horario : '') : 'Sem escala')
const hora = d => (d.entrada ? d.entrada + '–' + d.saida : '')
const semanas = computed(() => {
  if (!props.p) return []
  const L = props.dias.map((d, i) => {
    const c = props.p.celulas[i]
    const num = +d.s.slice(8) + (+d.s.slice(8) === 1 || !i ? ' ' + props.meses[+d.s.slice(5, 7) - 1] : '')
    if (!c) return { s: d.s, num, vazio: true }
    return {
      s: d.s, num, d, c, cls: d.classe, hoje: d.s === props.hoje, cod: c.atual.cod, nome: nomeCurto(c.atual.cod), hora: hora(c.atual),
      antes: c.mudou ? { cod: c.previsto.cod, nome: nomeCurto(c.previsto.cod), hora: hora(c.previsto) } : null,
      calmo: !c.mudou, falta: c.pendente, marcas: [c.pendente ? 'sem motivo' : c.voltou && 'voltou'].filter(Boolean),
      dica: d.sem + ' ' + br(d.s) + (c.mudou ? ' · previsto: ' + nomeDia(c.previsto) + ' · atual: ' : ' · ') + nomeDia(c.atual) + (c.pendente ? ' · falta o motivo' : '')
    }
  })
  return semanasDe(L).map(S => {
    const D = S.filter(Boolean)
    const m = D.filter(d => d.c?.mudou).length
    const f = D.filter(d => d.c?.pendente).length
    return {
      k: D[0].s,
      rotulo: br(D[0].s).slice(0, 5) + ' a ' + br(D.at(-1).s).slice(0, 5),
      dias: S,
      resumo: [{ t: m ? m + (m === 1 ? ' dia mudou' : ' dias mudaram') : 'como previsto' }, f && { t: f + ' sem motivo', cls: 'a' }].filter(Boolean)
    }
  })
})
const todos = computed(() => semanas.value.flatMap(w => w.dias).filter(d => d && d.c))
const um = computed(() => (escolhidos.value.size === 1 ? todos.value.find(x => escolhidos.value.has(x.s)) : null))
const mudados = computed(() => todos.value.filter(x => x.c.mudou && (!escolhidos.value.size || escolhidos.value.has(x.s))))
// num dia só dá para trocar o motivo; em vários, vai para os que ainda não têm
const alvo = computed(() => (um.value ? (um.value.c.mudou ? [um.value] : []) : mudados.value.filter(x => x.c.pendente)))
const resumo = computed(() => {
  if (!props.p) return []
  const n = todos.value.length
  const { mudados: m, semMotivo: f } = props.p
  return [
    { v: n - m + ' de ' + n, t: 'dias como previsto' },
    { v: m, t: m === 1 ? 'dia mudou' : 'dias mudaram' },
    { v: f, t: 'sem motivo', cls: f ? 'a' : '' }
  ]
})

async function salvar() {
  salvando.value = true
  erro.value = ''
  try {
    await salvarMotivo(texto.value, alvo.value.map(x => ({ chapa: props.p.chapa, data: x.s })))
    texto.value = ''
    salvo.value = 'Motivo salvo.'
    emit('salvo')
  } catch (e) {
    erro.value = e.message
  } finally {
    salvando.value = false
  }
}
</script>

<style scoped>
.jn-raiz h3 {
  margin: 0;
  font-size: 15px;
  text-transform: none;
  letter-spacing: 0;
  color: var(--fg);
}
p {
  margin: 0;
}
.jn-raiz p.note {
  margin: 6px 0 0;
}
.mp-tit {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
}
.mp-feito {
  margin: 0 0 12px;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--sup-soft);
  color: var(--sup);
  font-weight: 600;
}
dl {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 2px 12px;
  margin: 8px 0 0;
}
dt {
  color: var(--muted);
}
dd {
  margin: 0;
}
.mp-hist,
.mp-lista {
  margin: 12px 0 0;
  padding: 0;
  list-style: none;
}
.mp-hist li {
  padding: 8px 0;
  border-top: 1px solid var(--line);
}
.mp-hist p {
  margin: 2px 0 0;
  white-space: pre-line;
  overflow-wrap: anywhere;
}
.mp-lista li {
  border-top: 1px solid var(--line);
}
.jn-raiz .mp-lista button {
  display: grid;
  grid-template-columns: 78px minmax(0, 1fr);
  gap: 0 10px;
  width: 100%;
  min-height: 0 !important;
  padding: 8px 6px !important;
  border: 0 !important;
  border-radius: 6px !important;
  background: none !important;
  font-weight: 500 !important;
  text-align: left;
}
.jn-raiz .mp-lista button:hover {
  background: var(--accent-soft) !important;
}
.mp-lista small {
  grid-column: 2;
  overflow: hidden;
  font-size: 12.5px;
  color: var(--muted);
  text-overflow: ellipsis;
  white-space: nowrap;
}
.mp-lista small.falta {
  color: var(--me-falta);
  font-weight: 700;
}
form {
  margin-top: 14px;
}
label {
  display: block;
  margin: 0 0 4px;
  font-weight: 600;
}
textarea {
  width: 100%;
  resize: vertical;
}
form .pri {
  margin-top: 8px;
}
.mp-erro {
  color: var(--nao);
  font-weight: 700;
}
.jn-raiz form .pri:not(:disabled) {
  background: var(--accent-bg) !important;
  border-color: var(--accent-bg) !important;
  color: #fff !important;
}
.jn-raiz form .pri:disabled {
  opacity: 0.5;
  cursor: default;
}
.mp-fim {
  margin-top: 14px;
}
</style>
