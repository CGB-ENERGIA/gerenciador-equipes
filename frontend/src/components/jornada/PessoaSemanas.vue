<template>
  <!-- A escala de uma pessoa por semana. A mesma janela serve à Escala (com o ajuste ao lado) e às Mudanças da
       Escala (com o previsto, o histórico e o motivo ao lado): só o painel da direita muda. -->
  <dialog ref="caixa" class="js" aria-labelledby="jsNome" @cancel.prevent="emit('fechar')" @mousedown.self="emit('fechar')">
    <div class="js-dentro">
      <header class="js-cab">
        <div class="js-quem">
          <h2 id="jsNome">{{ soLista ? tituloEquipe : nome }}</h2>
          <p>{{ soLista ? equipe.length + ' pessoas. Escolha uma para ver a escala por semana.' : sub }}</p>
        </div>
        <div v-if="total > 1 && !soLista" class="js-nav" role="group" aria-label="Pessoa da equipe">
          <button type="button" :disabled="posicao <= 1" aria-label="Pessoa anterior" title="Pessoa anterior da equipe" @click="emit('pessoa', -1)"><JnSeta lado="esq" /></button>
          <button type="button" class="js-eq" :aria-expanded="lista" aria-controls="jsLista" :title="lista ? 'Esconder a lista da equipe' : 'Ver a lista da equipe'" @click="lista = !lista">{{ posicao }} de {{ total }} na equipe</button>
          <button type="button" :disabled="posicao >= total" aria-label="Próxima pessoa" title="Próxima pessoa da equipe" @click="emit('pessoa', 1)"><JnSeta /></button>
        </div>
        <div class="js-nav" role="group" aria-label="Mês">
          <button type="button" :disabled="!antes" aria-label="Mês anterior" title="Mês anterior" @click="emit('mes', -1)"><JnSeta lado="esq" /></button>
          <b>{{ periodo }}</b>
          <button type="button" :disabled="!depois" aria-label="Próximo mês" title="Próximo mês" @click="emit('mes', 1)"><JnSeta /></button>
        </div>
        <button type="button" class="js-fecha" @click="emit('fechar')">Fechar</button>
      </header>

      <ul v-if="resumo.length && !soLista" class="js-resumo">
        <li v-for="r in resumo" :key="r.t" :class="r.cls"><b>{{ r.v }}</b> {{ r.t }}</li>
      </ul>

      <div class="js-corpo" :class="{ 'com-lista': lista && !estreita }">
        <nav v-if="lista" id="jsLista" ref="menu" class="js-lista" :aria-label="'Pessoas de ' + tituloEquipe" @keydown="aoTeclaLista">
          <p v-if="!soLista"><b>{{ tituloEquipe }}</b><span>{{ equipe.length }} pessoas</span></p>
          <button v-for="x in equipe" :key="x.k" type="button" :aria-current="x.k === atual ? 'true' : undefined" @click="abreDaLista(x.k)">
            <b>{{ x.nome }}</b>
            <span>{{ x.info }}</span>
            <span v-if="x.alerta" :class="x.cls">{{ x.alerta }}</span>
          </button>
        </nav>
        <div v-show="!soLista" class="js-cal">
          <div v-if="semanas.length" class="js-grade" role="group" :aria-label="'Dias de ' + periodo">
            <span class="js-th js-th-sem">Semana</span>
            <span v-for="(d, i) in ['Seg', 'Ter', 'Qua', 'Qui', 'Sex', 'Sáb', 'Dom']" :key="d" class="js-th" :class="{ fds: i > 4 }">{{ d }}</span>
            <template v-for="w in semanas" :key="w.k">
              <button type="button" class="js-sem" :title="'Escolher os dias da semana de ' + w.rotulo" @click="escolheSemana(w)">
                <b>{{ w.rotulo }}</b>
                <span v-for="r in w.resumo" :key="r.t" :class="r.cls">{{ r.t }}</span>
              </button>
              <template v-for="(d, i) in w.dias" :key="d ? d.s : w.k + i">
                <span v-if="!d || d.vazio" class="js-dia nada"><small v-if="d">{{ d.num }}</small></span>
                <button
                  v-else
                  type="button"
                  class="js-dia"
                  :class="['k-' + (d.cod || 'BR'), d.cls, { fora: d.fora, sel: escolhidos.has(d.s), mudou: d.antes, calmo: d.calmo, hoje: d.hoje, ruim: d.ruim, falta: d.falta }]"
                  :disabled="d.fora"
                  :data-s="d.s"
                  :title="d.dica"
                  :aria-label="d.dica"
                  :aria-pressed="escolhidos.has(d.s)"
                  @pointerdown="aoPressionar($event, d.s)"
                  @pointerenter="aoPassar($event, d.s)"
                  @click="aoClicar($event, d.s)"
                  @keydown="aoTecla($event, d.s)"
                >
                  <small>
                    {{ d.num }}
                    <span><i v-if="d.antes" class="cell era" :class="'c-' + (d.antes.cod || 'BR')">{{ letra(d.antes.cod) }}</i><JnSeta v-if="d.antes" /><i class="cell" :class="'c-' + (d.cod || 'BR')">{{ letra(d.cod) }}</i></span>
                  </small>
                  <s v-if="d.antes">{{ d.antes.hora || d.antes.nome }}</s>
                  <b>{{ d.nome }}</b>
                  <span v-if="d.hora" class="js-hora">{{ d.hora }}</span>
                  <em v-if="d.marcas.length">{{ d.marcas.join(', ') }}</em>
                </button>
              </template>
            </template>
          </div>
          <p v-else class="js-vazio">{{ vazio }}</p>
          <p v-if="semanas.length" class="note js-dica">{{ dica }}</p>
        </div>
        <aside v-show="!soLista" ref="lado" class="js-lado"><slot /></aside>
      </div>
    </div>
  </dialog>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import JnSeta from './JnSeta.vue'
import { trecho } from '../../utils/jornada/semanas.js'

const props = defineProps({
  nome: { type: String, default: '' },
  sub: { type: String, default: '' },
  periodo: { type: String, default: '' }, // "jan/2027"
  antes: { type: Boolean, default: true }, // dá para ir ao mês anterior
  depois: { type: Boolean, default: true },
  posicao: { type: Number, default: 1 },
  total: { type: Number, default: 1 },
  // a equipe da pessoa, para trocar de uma para outra: [{ k, nome, info, alerta, cls }]
  equipe: { type: Array, default: () => [] },
  tituloEquipe: { type: String, default: '' },
  atual: { type: String, default: '' }, // o k da pessoa aberta
  comLista: { type: Boolean, default: false }, // já abre com a lista (veio do cabeçalho da equipe)
  resumo: { type: Array, default: () => [] }, // [{ v, t, cls }]
  // [{ k, rotulo, resumo: [{ t, cls }], dias: [7 × null | { s, num, cod, nome, hora, antes, marcas, dica, fora... }] }]
  semanas: { type: Array, default: () => [] },
  escolhidos: { type: Set, default: () => new Set() },
  vazio: { type: String, default: '' },
  dica: { type: String, default: 'Clique num dia para ver e ajustar. Para vários dias, arraste, use Shift ou clique na semana.' }
})
const emit = defineEmits(['fechar', 'pessoa', 'abrir', 'mes', 'escolher'])

const caixa = ref(null)
const lado = ref(null)
const letra = c => (!c || c === 'BR' ? '–' : c)
const dias = computed(() => props.semanas.flatMap(w => w.dias).filter(d => d && !d.vazio))

// ---- a lista da equipe: ao lado do calendário; em tela estreita, no lugar dele ----
const menu = ref(null)
const mq = window.matchMedia('(max-width: 1180px)')
const estreita = ref(mq.matches)
const aoMudarLargura = ev => (estreita.value = ev.matches)
mq.addEventListener('change', aoMudarLargura)
const aberta = ref(props.comLista)
const lista = computed({ get: () => aberta.value && props.equipe.length > 1, set: v => (aberta.value = v) })
const soLista = computed(() => lista.value && estreita.value)
const mostraAtual = () => nextTick(() => menu.value?.querySelector('[aria-current]')?.scrollIntoView({ block: 'nearest' }))
watch([() => props.atual, lista], mostraAtual)
function abreDaLista(k) {
  if (estreita.value) aberta.value = false
  if (k !== props.atual) emit('abrir', k)
}
function aoTeclaLista(ev) {
  const p = { ArrowUp: 'previousElementSibling', ArrowDown: 'nextElementSibling' }[ev.key]
  const b = p && ev.target[p]
  if (b?.tagName !== 'BUTTON') return
  ev.preventDefault()
  b.focus()
}

// ---- escolher dias: clique, arraste, Shift (do último até aqui), Ctrl (soma ou tira) e a semana inteira ----
let ancora = ''
let arrastou = false
const escolhe = L => emit('escolher', L)
function aoPressionar(ev, s) {
  arrastou = false
  if (ev.pointerType === 'mouse' && ev.button === 0 && !ev.shiftKey && !ev.ctrlKey && !ev.metaKey) ancora = s
}
function aoPassar(ev, s) {
  if (ev.pointerType !== 'mouse' || !(ev.buttons & 1) || !ancora || (!arrastou && s === ancora)) return
  arrastou = true
  escolhe(trecho(dias.value, ancora, s))
}
function aoClicar(ev, s) {
  if (arrastou) {
    arrastou = false
    return
  }
  const E = props.escolhidos
  if (ev.shiftKey && ancora) return escolhe(trecho(dias.value, ancora, s))
  ancora = s
  if (ev.ctrlKey || ev.metaKey) return escolhe(E.has(s) ? [...E].filter(x => x !== s) : [...E, s])
  escolhe(E.size === 1 && E.has(s) ? [] : [s])
}
function escolheSemana(w) {
  const L = w.dias.filter(d => d && !d.vazio && !d.fora).map(d => d.s)
  ancora = L[0] || ''
  escolhe(L.length && L.every(s => props.escolhidos.has(s)) && L.length === props.escolhidos.size ? [] : L)
}
function aoTecla(ev, s) {
  const p = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }[ev.key]
  if (!p) return
  ev.preventDefault()
  const alvo = dias.value[dias.value.findIndex(d => d.s === s) + p]
  if (alvo) caixa.value.querySelector('[data-s="' + alvo.s + '"]')?.focus()
}

// em tela estreita o painel fica embaixo do calendário: escolheu um dia, ele aparece
watch(() => props.escolhidos, E => {
  if (E.size && !arrastou && window.matchMedia('(max-width: 900px)').matches) nextTick(() => lado.value?.scrollIntoView({ block: 'nearest' }))
})
onMounted(() => {
  caixa.value.showModal()
  const [s] = props.escolhidos
  if (s) caixa.value.querySelector('[data-s="' + s + '"]')?.focus()
  else menu.value?.querySelector('[aria-current]')?.focus()
})
onBeforeUnmount(() => {
  mq.removeEventListener('change', aoMudarLargura)
  caixa.value?.close()
})
</script>

<style scoped>
.js {
  width: min(1240px, calc(100vw - 32px));
  max-width: none;
  max-height: calc(100dvh - 32px);
  margin: auto;
  padding: 0;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface);
  color: var(--fg);
  box-shadow: 0 24px 60px rgba(30, 5, 12, 0.35);
}
.js::backdrop {
  background: rgba(30, 10, 15, 0.5);
}
.js-dentro {
  display: flex;
  flex-direction: column;
  max-height: calc(100dvh - 34px);
}
.js-cab {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 20px;
  padding: 14px 20px;
  background: var(--accent-bg);
  color: #fff;
}
.js-quem {
  flex: 1 1 260px;
  min-width: 0;
}
.jn-raiz .js-quem h2 {
  margin: 0;
  font-size: 18px;
  line-height: 1.25;
  color: #fff;
  overflow-wrap: anywhere;
}
.js-quem p {
  margin: 2px 0 0;
  font-size: 13px;
  color: rgba(255, 255, 255, 0.82);
}
.js-nav {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  white-space: nowrap;
}
.js-nav b {
  min-width: 66px;
  text-align: center;
  font-size: 14px;
}
.jn-raiz .js-cab button {
  display: inline-grid;
  place-items: center;
  min-height: 34px !important;
  padding: 0 14px !important;
  border: 1px solid rgba(255, 255, 255, 0.32) !important;
  border-radius: 10px !important;
  background: transparent !important;
  color: #fff !important;
  font-weight: 600 !important;
}
.jn-raiz .js-nav button {
  width: 34px;
  padding: 0 !important;
}
.jn-raiz .js-nav .js-eq {
  width: auto;
  padding: 0 12px !important;
}
.jn-raiz .js-cab .js-eq[aria-expanded='true'] {
  background: rgba(255, 255, 255, 0.2) !important;
}
.jn-raiz .js-cab button:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.16) !important;
}
.jn-raiz .js-cab button:disabled {
  opacity: 0.4;
  cursor: default;
}
.jn-raiz .js-cab button:focus-visible {
  outline: 3px solid #fff;
  outline-offset: 1px;
}
.js-resumo {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 22px;
  margin: 0;
  padding: 10px 20px;
  list-style: none;
  border-bottom: 1px solid var(--line);
  font-size: 13px;
  color: var(--muted);
}
.js-resumo b {
  color: var(--fg);
  font-size: 15px;
  font-variant-numeric: tabular-nums;
}
.js-resumo .v,
.js-resumo .v b {
  color: var(--nao);
}
.js-resumo .a,
.js-resumo .a b {
  color: var(--par);
}
.js-corpo {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 360px;
  min-height: 0;
  overflow: hidden;
}
.js:has(.com-lista) {
  width: min(1440px, calc(100vw - 32px));
}
.js-corpo.com-lista {
  grid-template-columns: 232px minmax(0, 1fr) 340px;
}
.js-lista {
  padding: 12px 10px 16px;
  border-right: 1px solid var(--line);
}
.js-lista p {
  display: flex;
  flex-direction: column;
  gap: 1px;
  margin: 0 0 8px;
  padding: 0 10px;
  font-size: 13px;
  overflow-wrap: anywhere;
}
.js-lista p span {
  font-size: 12px;
  color: var(--muted);
}
.jn-raiz .js-lista button {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  justify-content: flex-start;
  gap: 1px;
  width: 100%;
  min-height: 44px !important;
  margin: 0 0 2px;
  padding: 7px 10px !important;
  border: 1px solid transparent !important;
  border-radius: 9px !important;
  background: none !important;
  color: var(--muted) !important;
  font-size: 12px !important;
  font-weight: 500 !important;
  line-height: 1.35;
  text-align: left;
}
.jn-raiz .js-lista button b {
  color: var(--fg);
  font-size: 12.5px;
  font-weight: 600;
  overflow-wrap: anywhere;
}
.jn-raiz .js-lista button:hover {
  background: var(--sunken) !important;
}
.jn-raiz .js-lista button[aria-current] {
  border-color: var(--line-accent) !important;
  background: var(--accent-soft) !important;
}
.jn-raiz .js-lista button[aria-current] b {
  font-weight: 700;
}
.jn-raiz .js-lista button:focus-visible {
  outline: 3px solid color-mix(in srgb, var(--accent) 55%, transparent);
  outline-offset: -1px;
}
.js-lista .v {
  color: var(--nao);
  font-weight: 700;
}
.js-lista .a {
  color: var(--par);
  font-weight: 700;
}
.js-lista,
.js-cal,
.js-lado {
  min-height: 0;
  overflow: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
}
.js-cal {
  padding: 14px 20px 16px;
}
.js-lado {
  padding: 14px 20px 16px;
  border-left: 1px solid var(--line);
  background: var(--surface);
}
.js-grade {
  display: grid;
  grid-template-columns: 104px repeat(7, minmax(0, 1fr));
  gap: 6px;
  user-select: none;
}
.js-th {
  font-size: 12px;
  font-weight: 600;
  color: var(--muted);
  text-align: center;
}
.js-th-sem {
  text-align: left;
}
.js-th.fds {
  color: var(--accent);
}
.jn-raiz .js-grade .js-sem {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: flex-start;
  gap: 1px;
  min-height: 0 !important;
  padding: 6px 8px !important;
  border: 1px solid transparent !important;
  border-radius: 8px !important;
  background: none !important;
  color: var(--muted) !important;
  font-size: 12px !important;
  font-weight: 500 !important;
  line-height: 1.35;
  text-align: left;
}
.jn-raiz .js-grade .js-sem b {
  color: var(--fg);
  font-weight: 700;
  white-space: nowrap;
}
.jn-raiz .js-grade .js-sem:hover {
  border-color: var(--line-accent) !important;
  background: var(--accent-soft) !important;
}
.js-sem .v {
  color: var(--nao);
  font-weight: 700;
}
.js-sem .a {
  color: var(--par);
  font-weight: 700;
}
.jn-raiz .js-grade .js-dia {
  --k: var(--sunken);
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  align-items: stretch;
  gap: 0;
  min-height: 78px !important;
  padding: 6px 7px 7px !important;
  border: 1px solid color-mix(in srgb, var(--k) 70%, var(--line)) !important;
  border-radius: 9px !important;
  background: color-mix(in srgb, var(--k) 38%, var(--surface)) !important;
  color: var(--fg) !important;
  font-size: 12px !important;
  font-weight: 500 !important;
  line-height: 1.35;
  text-align: left;
  cursor: pointer;
}
.js-dia.k-T,
.js-dia.k-ST { --k: var(--k-t-bg) !important; }
.js-dia.k-F,
.js-dia.k-SA { --k: var(--k-f-bg) !important; }
.js-dia.k-AR { --k: color-mix(in srgb, var(--k-ar) 45%, transparent) !important; }
.js-dia.k-FO { --k: var(--k-fo-bg) !important; }
.js-dia.k-FC,
.js-dia.k-FB { --k: color-mix(in srgb, var(--k-fc) 45%, transparent) !important; }
.js-dia.k-FE,
.js-dia.k-TF { --k: var(--k-tf-bg) !important; }
.js-dia.k-FER { --k: color-mix(in srgb, var(--k-fer) 45%, transparent) !important; }
.js-dia.k-AF { --k: color-mix(in srgb, var(--k-af) 40%, transparent) !important; }
.js-dia.k-FJ { --k: color-mix(in srgb, var(--k-fj) 45%, transparent) !important; }
.js-dia.k-FI { --k: color-mix(in srgb, var(--k-fi) 45%, transparent) !important; }
.jn-raiz .js-grade .js-dia.k-BR {
  border-style: dashed !important;
  background: var(--surface) !important;
}
.jn-raiz .js-grade .js-dia:hover:not(:disabled) {
  border-color: var(--accent) !important;
}
.jn-raiz .js-grade .js-dia:focus-visible {
  outline: 3px solid color-mix(in srgb, var(--accent) 55%, transparent);
  outline-offset: 1px;
}
.jn-raiz .js-grade .js-dia.sel {
  outline: 3px solid #1e6fd9;
  outline-offset: -1px;
}
.jn-raiz .js-grade .js-dia.fora {
  border-color: transparent !important;
  background: none !important;
  opacity: 0.5;
  cursor: default;
}
.jn-raiz .js-grade .js-dia.nada {
  border-color: transparent !important;
  background: none !important;
  cursor: default;
}
.jn-raiz .js-grade .js-dia.ruim {
  border-color: var(--nao) !important;
}
/* em Mudanças da Escala: o que não mudou fica neutro, o que mudou ganha o contorno da grade */
.jn-raiz .js-grade .js-dia.calmo {
  border-color: var(--line) !important;
  background: none !important;
  color: var(--muted) !important;
}
.js-dia.calmo .cell {
  opacity: 0.55;
}
.js-dia.calmo > b {
  font-weight: 500;
}
.jn-raiz .js-grade .js-dia.mudou:not(.sel) {
  outline: 2px solid var(--me-mudou, var(--accent));
  outline-offset: -1px;
}
.jn-raiz .js-grade .js-dia.falta:not(.sel) {
  outline: 2px dashed var(--me-falta, var(--par));
}
.js-dia > small {
  display: flex;
  align-items: center;
  width: 100%;
  margin-bottom: 3px;
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}
.js-dia.dom > small,
.js-dia.fer > small {
  color: var(--nao);
}
.js-dia.hoje > small {
  color: var(--accent);
  font-weight: 800;
  text-decoration: underline;
  text-underline-offset: 3px;
}
.js-dia em {
  font-style: normal;
  font-size: 11.5px;
  color: var(--muted);
}
.js-dia.falta em {
  color: var(--me-falta, var(--par));
  font-weight: 700;
}
.js-dia > b {
  font-weight: 700;
  overflow-wrap: break-word;
}
.js-dia > s {
  color: var(--muted);
}
.js-dia > s,
.js-hora {
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.js-dia > small > span {
  display: inline-flex;
  align-items: center;
  gap: 1px;
  margin-left: auto;
}
.js-dia > small svg {
  width: 10px;
  height: 10px;
}
.jn-raiz .js-dia .cell {
  width: 30px;
  height: 22px;
  margin: 0;
  line-height: 20px;
  font-size: 10.5px;
  font-style: normal;
  cursor: inherit;
  box-shadow: none;
}
.jn-raiz .js-dia.mudou .cell {
  width: 25px;
}
.jn-raiz .com-lista .js-dia.mudou .cell {
  width: 22px;
}
.jn-raiz .js-dia .cell.era {
  opacity: 0.55;
}
.jn-raiz .js-dia .cell.c-BR {
  color: var(--muted) !important;
}
.js-vazio {
  margin: 0;
  padding: 40px 20px;
  text-align: center;
  color: var(--muted);
}
.jn-raiz .js-dica {
  margin: 12px 0 0;
}
@media (prefers-reduced-motion: no-preference) {
  .js[open] {
    animation: js-abre 0.2s cubic-bezier(0.16, 1, 0.3, 1);
  }
  @keyframes js-abre {
    from {
      transform: translateY(10px) scale(0.985);
      opacity: 0;
    }
  }
}
@media (max-width: 1180px) {
  /* aqui a lista fica sozinha, no lugar do calendário */
  .js-lista {
    grid-column: 1 / -1;
    border-right: 0;
  }
}
@media (max-width: 1100px) {
  .js-corpo {
    grid-template-columns: minmax(0, 1fr) 310px;
  }
  .js-grade {
    grid-template-columns: 92px repeat(7, minmax(0, 1fr));
    gap: 4px;
  }
  .jn-raiz .js-dia .cell {
    width: 24px;
  }
}
@media (max-width: 900px) {
  .js {
    width: 100vw;
    max-height: 100dvh;
    border: 0;
    border-radius: 0;
  }
  .js-dentro {
    max-height: 100dvh;
  }
  .js-corpo {
    display: block;
    overflow: auto;
  }
  .js-cal,
  .js-lado {
    overflow: visible;
    padding: 12px;
  }
  .js-lado {
    border-left: 0;
    border-top: 1px solid var(--line);
  }
  .js-cab,
  .js-resumo {
    padding-inline: 12px;
  }
}
@media (max-width: 620px) {
  .js-quem {
    flex-basis: calc(100% - 100px);
  }
  .js-fecha {
    order: -1;
  }
  .js-quem {
    order: -2;
  }
  .js-grade {
    grid-template-columns: repeat(7, minmax(0, 1fr));
  }
  .js-th-sem,
  .js-dica {
    display: none;
  }
  .jn-raiz .js-grade .js-sem {
    grid-column: 1 / -1;
    flex-flow: row wrap;
    justify-content: flex-start;
    align-items: baseline;
    gap: 0 10px;
    padding: 8px 2px 2px !important;
  }
  .jn-raiz .js-grade .js-dia {
    align-items: center;
    min-height: 52px !important;
    padding: 4px 1px !important;
  }
  .js-dia > small {
    flex-direction: column;
    gap: 2px;
    margin: 0;
    font-size: 12px;
  }
  .js-dia > small > span {
    margin: 0;
  }
  .js-dia > b,
  .js-dia > s,
  .js-dia > em,
  .js-hora,
  .js-dia > small svg,
  .jn-raiz .js-dia .cell.era {
    display: none;
  }
}
</style>
