<template>
  <div class="painel">
    <!-- o período de relance -->
    <q-card class="cartao-painel abertura">
      <div class="numeros">
        <div class="numeros__rotulo">{{ motivoValido ? nome(motivoValido) : 'Ocorrências no período' }}</div>
        <div class="numeros__total">{{ milhar(evolucao.n) }}</div>
        <dl>
          <div><dt>Média por dia</dt><dd>{{ milhar(Math.round(evolucao.n / Math.max(1, periodo.dias))) }}</dd></div>
          <div><dt>Pessoas</dt><dd>{{ milhar(evolucao.pessoas) }}</dd></div>
          <div v-if="!motivoValido"><dt>Graves</dt><dd>{{ Math.round((100 * evolucao.graves) / Math.max(1, evolucao.n)) }}%</dd></div>
          <div v-else><dt>Do total</dt><dd>{{ motivos.find(m => m.codigo === motivoValido).parte || '&lt;1' }}%</dd></div>
        </dl>
      </div>
      <div class="abertura__grafico">
        <div class="cabeca">
          <h3>Evolução por dia</h3>
          <div class="legenda"><span><i class="amostra amostra--graves" />Graves</span><span><i class="amostra amostra--outros" />Outras</span></div>
        </div>
        <EvolucaoAlertas :inicio="inicio" :dias="evolucao.dias" @dia="d => $emit('dia', d)" />
      </div>
    </q-card>

    <!-- motivos -->
    <q-card class="cartao-painel q-pa-md">
      <div class="cabeca q-mb-sm">
        <h3>Motivos</h3>
        <span class="sub">Clique num motivo para ver só ele em todos os gráficos.</span>
      </div>
      <ol class="lista motivos">
        <li v-for="m in motivos" :key="m.codigo">
          <button type="button" class="motivo" :class="[tom(m.codigo), { escolhido: motivoValido === m.codigo, apagado: motivoValido && motivoValido !== m.codigo }]" :aria-pressed="motivoValido === m.codigo" :aria-label="`${nome(m.codigo)}: ${resumo(m)}`" @click="motivo = motivoValido === m.codigo ? '' : m.codigo">
            <span class="motivo__icone"><q-icon :name="MOTIVOS[m.codigo]?.icone || 'warning'" size="20px" /></span>
            <span class="motivo__nome">{{ nome(m.codigo) }}<small>{{ milhar(m.pessoas) }} pessoa(s)<template v-if="graves.has(m.codigo)"> · <b>Grave</b></template></small></span>
            <span class="trilho" aria-hidden="true"><span :style="{ width: m.largura + '%' }" /></span>
            <span class="motivo__valor">{{ milhar(m.n) }}<small>{{ m.parte || '&lt;1' }}%</small></span>
            <span class="motivo__linha"><MiniLinha :valores="m.serie" /></span>
          </button>
        </li>
      </ol>
    </q-card>

    <!-- ofensores -->
    <div class="cabeca cabeca--ofensores">
      <h2 class="cartao-painel__titulo">Principais ofensores: {{ motivoValido ? nome(motivoValido) : 'todos os motivos' }}</h2>
      <q-btn v-if="motivoValido" flat dense no-caps color="primary" class="acao" icon="close" label="Ver todos os motivos" @click="motivo = ''" />
      <q-btn v-if="codigosDoDia.includes(motivoValido)" flat dense no-caps color="primary" class="acao" icon="list" :label="`Ver no espelho de ${fim.split('-').reverse().join('/')}`" @click="$emit('espelho', motivoValido)" />
      <q-space />
      <q-btn-toggle v-model="visao" no-caps unelevated rounded dense class="abas-pill visao" toggle-color="primary" aria-label="Forma de ver" :options="[{ label: 'Gráficos', value: 'grafico', icon: 'bar_chart' }, { label: 'Tabela', value: 'tabela', icon: 'grid_on' }]" />
    </div>
    <div class="escolha" role="group" :aria-label="visao === 'grafico' ? 'Mostrar ofensores por' : 'Agrupar a tabela por'">
      <span class="sub">{{ visao === 'grafico' ? 'Mostrar por' : 'Agrupar por' }}</span>
      <button v-for="g in grupos" :key="g.campo" type="button" class="opcao" :class="{ ligada: ligado(g.campo) }" :aria-pressed="ligado(g.campo)" @click="visao === 'grafico' ? alternar(g.campo) : (agrupar = g.campo)">
        <q-icon :name="ICONES[g.campo]" size="17px" aria-hidden="true" />{{ g.rotulo }}
      </button>
    </div>

    <q-card v-if="visao === 'tabela'" class="cartao-painel q-pa-md">
      <TabelaOfensores :key="agrupar" :titulo="grupos.find(g => g.campo === agrupar).rotulo" :linhas="listaDe(agrupar)" :motivos="colunas" :por-pessoa="agrupar === 'chapa'" @abrir="l => $emit('ofensor', agrupar, l)" />
    </q-card>
    <div v-else-if="cartoes.length" class="cartoes">
      <q-card v-for="g in cartoes" :key="g.campo" class="cartao-painel cartao">
        <div class="cartao__cabeca">
          <q-icon :name="ICONES[g.campo]" size="20px" aria-hidden="true" />
          <h3>{{ g.rotulo }}</h3>
          <span class="sub">{{ milhar(g.total) }} com alerta</span>
        </div>
        <ol class="lista">
          <li v-for="(o, k) in g.visiveis" :key="o.chave">
            <button type="button" class="ofensor" :class="{ lider: !k, escolhido: g.campo !== 'chapa' && filtros[g.campo].includes(o.chave) }" :disabled="!o.chave" :aria-label="`${k + 1}º ${o.nome}: ${resumo(o)}, ${milhar(o.graves)} grave(s)`" @click="$emit('ofensor', g.campo, o)">
              <span class="ofensor__posicao">{{ k + 1 }}</span>
              <span class="ofensor__nome">{{ o.nome }}<small v-if="!k">{{ g.campo === 'chapa' ? `chapa ${o.chave}` : `${milhar(o.pessoas)} pessoa(s)` }} · {{ o.parte || '&lt;1' }}% do total</small></span>
              <span class="ofensor__valor">{{ milhar(o.n) }}</span>
              <span v-if="!k" class="ofensor__linha" :class="motivoValido && tom(motivoValido)"><MiniLinha :valores="o.serie" /></span>
              <span class="dividida" aria-hidden="true">
                <span class="dividida__barra" :style="{ width: o.largura + '%' }">
                  <i v-if="o.graves" class="parte--graves" :style="{ flexGrow: o.graves }" />
                  <i v-if="o.n > o.graves" class="parte--outros" :style="{ flexGrow: o.n - o.graves }" />
                </span>
              </span>
              <q-tooltip anchor="top middle" self="bottom middle" class="dica-ofensor">
                <div><b>{{ milhar(o.n) }}</b> ocorrência(s), {{ o.parte || 'menos de 1' }}% do total</div>
                <div>{{ milhar(o.graves) }} graves e {{ milhar(o.n - o.graves) }} outras</div>
                <div>{{ g.campo === 'chapa' ? `Chapa ${o.chave}. Clique para abrir a pessoa` : `${milhar(o.pessoas)} pessoa(s). Clique para filtrar a tela` }}</div>
              </q-tooltip>
            </button>
          </li>
        </ol>
        <q-btn v-if="g.total > NA_TELA" flat dense no-caps color="primary" class="acao" :label="g.inteiro ? `Mostrar só os ${NA_TELA} primeiros` : `Mostrar todos (${milhar(g.total)})`" @click="inteiros[g.campo] = !g.inteiro" />
      </q-card>
    </div>
    <div v-else class="sub">Escolha acima por quem mostrar os ofensores.</div>
  </div>
</template>

<script setup>
// Ranking dos motivos de alerta do período e dos principais ofensores, na aba Dia do Ponto Diário
import { computed, reactive, ref } from 'vue'
import { evolucaoDosAlertas, principaisOfensores, rankingDeAlertas } from '../../utils/ponto/ranking'
import EvolucaoAlertas from './EvolucaoAlertas.vue'
import MiniLinha from './MiniLinha.vue'
import TabelaOfensores from './TabelaOfensores.vue'

const props = defineProps({
  pessoas: { type: Array, required: true }, // já com os filtros da tela
  inicio: { type: String, required: true },
  fim: { type: String, required: true },
  artigos: { type: Object, default: () => ({}) },
  graves: { type: Set, required: true },
  grupos: { type: Array, required: true }, // [{ campo, rotulo }]
  filtros: { type: Object, required: true },
  codigosDoDia: { type: Array, default: () => [] }
})
defineEmits(['ofensor', 'espelho', 'dia'])

const NA_TELA = 5
const MOTIVOS = {
  desvio: { icone: 'schedule', curto: 'Fora do horário' },
  jornada_longa: { icone: 'more_time', curto: 'Art. 59' },
  sem_intervalo: { icone: 'no_meals', curto: 'Art. 71 sem' },
  intervalo_curto: { icone: 'timelapse', curto: 'Art. 71 menor' },
  interjornada: { icone: 'bedtime', curto: 'Art. 66' },
  dias_seguidos: { icone: 'date_range', curto: 'Art. 67' },
  almoco_curto: { icone: 'restaurant', curto: 'Almoço' },
  batida_impar: { icone: 'fingerprint', curto: 'Sem par' },
  sem_batida: { icone: 'person_off', curto: 'Sem batida' },
  folga_trabalhada: { icone: 'event_busy', curto: 'Folga' }
}
const ICONES = { base: 'place', coordenador: 'supervisor_account', supervisor: 'badge', funcao: 'engineering', tipo_equipe: 'groups', chapa: 'person' }

const milhar = n => n.toLocaleString('pt-BR')
const nome = c => props.artigos[c] || c
const tom = c => (props.graves.has(c) ? 'tom-grave' : 'tom-outro')
const resumo = x => `${milhar(x.n)} ocorrência(s), ${x.parte || 'menos de 1'}% do total, ${milhar(x.pessoas)} pessoa(s)`

const periodo = computed(() => ({ dias: Math.round((Date.parse(props.fim) - Date.parse(props.inicio)) / 864e5) + 1, graves: props.graves }))
const motivos = computed(() => rankingDeAlertas(props.pessoas, periodo.value))
const motivo = ref('')
// o motivo escolhido pode sumir com outro filtro ou período: aí valem todos
const motivoValido = computed(() => (motivos.value.some(m => m.codigo === motivo.value) ? motivo.value : ''))
const evolucao = computed(() => evolucaoDosAlertas(props.pessoas, motivoValido.value, periodo.value))

const visao = ref('grafico')
const agrupar = ref('base')
// na tabela, os artigos da CLT vêm primeiro, sempre nesta ordem; os outros motivos seguem do maior para o menor
const CLT = ['jornada_longa', 'interjornada', 'dias_seguidos', 'sem_intervalo', 'intervalo_curto']
const lugar = m => (CLT.includes(m.codigo) ? CLT.indexOf(m.codigo) : CLT.length)
const colunas = computed(() => motivos.value.filter(m => !motivoValido.value || m.codigo === motivoValido.value).sort((a, b) => lugar(a) - lugar(b)).map(m => ({ codigo: m.codigo, curto: MOTIVOS[m.codigo]?.curto || nome(m.codigo), nome: nome(m.codigo), grave: props.graves.has(m.codigo) })))
const listaDe = campo => principaisOfensores(props.pessoas, motivoValido.value, campo, periodo.value)

// quais gráficos aparecem: a escolha fica guardada no navegador
const CHAVE = 'ponto-diario-ofensores-por'
const ligados = ref(props.grupos.map(g => g.campo))
try {
  const guardados = JSON.parse(localStorage.getItem(CHAVE) || 'null')
  if (Array.isArray(guardados)) ligados.value = guardados.filter(c => props.grupos.some(g => g.campo === c))
} catch { /* navegador sem localStorage: aparecem todos */ }
function alternar(campo) {
  ligados.value = ligados.value.includes(campo) ? ligados.value.filter(c => c !== campo) : [...ligados.value, campo]
  try {
    localStorage.setItem(CHAVE, JSON.stringify(ligados.value))
  } catch { /* só não fica guardado */ }
}
const ligado = campo => (visao.value === 'grafico' ? ligados.value.includes(campo) : agrupar.value === campo)

const inteiros = reactive({})
const cartoes = computed(() =>
  props.grupos.filter(g => ligados.value.includes(g.campo)).map(g => {
    const lista = listaDe(g.campo)
    const inteiro = Boolean(inteiros[g.campo])
    return { ...g, inteiro, total: lista.length, visiveis: inteiro ? lista : lista.slice(0, NA_TELA) }
  })
)
</script>

<style scoped>
/* vinho = grave, âmbar = as outras. Pares conferidos para daltonismo e contraste nos dois temas */
.painel {
  --grave: #a3283f;
  --outro: #c98412;
  --trilho: rgba(65, 32, 38, 0.09);
  --apoio: rgba(65, 32, 38, 0.1);
  --eixo: rgba(65, 32, 38, 0.3);
  --cor-mini: var(--tinta-fraca); /* soma de todos os motivos: cor neutra */
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 14px;
}
.body--dark .painel {
  --grave: #d64f6a;
  --outro: #c08a1f;
  --trilho: rgba(255, 255, 255, 0.09);
  --apoio: rgba(255, 255, 255, 0.09);
  --eixo: rgba(255, 255, 255, 0.3);
}
h2,
h3 {
  margin: 0;
  line-height: 1.3;
}
h3 {
  font-size: 16px;
  font-weight: 700;
}
.sub {
  font-size: 13px;
  color: var(--tinta-fraca);
}
.cabeca {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
}
.cabeca--ofensores {
  margin-top: 10px;
}
.lista {
  margin: 0;
  padding: 0;
  list-style: none;
}
button:focus-visible {
  outline: 3px solid #1e6fd9;
  outline-offset: 1px;
}
.body--dark .acao {
  color: var(--marca-texto) !important;
}

/* abertura */
.abertura {
  display: grid;
  grid-template-columns: 250px minmax(0, 1fr);
}
.numeros {
  display: flex;
  flex-direction: column;
  padding: 20px;
  border-radius: 18px 0 0 18px;
  background: linear-gradient(160deg, #a8304a 0%, #711424 48%, #4e0b17 100%);
  color: #fff;
}
.numeros__rotulo {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.3;
}
.numeros__total {
  margin: 4px 0 auto;
  font-size: 52px;
  font-weight: 800;
  line-height: 1.1;
}
.numeros dl {
  margin: 18px 0 0;
}
.numeros dl div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  padding: 7px 0;
  border-top: 1px solid rgba(255, 255, 255, 0.2);
}
.numeros dt {
  font-size: 13px;
}
.numeros dd {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
}
.abertura__grafico {
  min-width: 0;
  padding: 18px 20px 14px;
}
.abertura .cabeca {
  justify-content: space-between;
}
.legenda {
  display: flex;
  gap: 14px;
  font-size: 13px;
}
.amostra {
  display: inline-block;
  width: 11px;
  height: 11px;
  margin-right: 6px;
  border-radius: 3px;
}
.amostra--graves,
.parte--graves {
  background: var(--grave);
}
.amostra--outros,
.parte--outros {
  background: var(--outro);
}

/* motivos */
.tom-grave {
  --cor: var(--grave);
  --cor-mini: var(--grave);
}
.tom-outro {
  --cor: var(--outro);
  --cor-mini: var(--outro);
}
.motivo {
  display: grid;
  grid-template-columns: 38px minmax(0, 300px) minmax(0, 1fr) 70px 110px;
  align-items: center;
  gap: 14px;
  width: 100%;
  min-height: 54px;
  padding: 6px 10px;
  border: 0;
  border-radius: 12px;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 14px;
  line-height: 1.3;
  text-align: left;
  cursor: pointer;
  transition: background-color 150ms ease-out, opacity 150ms ease-out;
}
.motivo:hover,
.ofensor:hover:enabled {
  background: var(--superficie-2);
}
.motivo.escolhido {
  background: color-mix(in srgb, var(--cor) 14%, transparent);
}
.motivo.apagado:not(:hover, :focus-visible) .trilho,
.motivo.apagado:not(:hover, :focus-visible) .motivo__linha,
.motivo.apagado:not(:hover, :focus-visible) .motivo__icone {
  opacity: 0.4;
}
.motivo__icone {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 11px;
  background: color-mix(in srgb, var(--cor) 16%, transparent);
}
.motivo__nome {
  font-weight: 600;
}
.motivo__nome small,
.ofensor__nome small {
  display: block;
  font-size: 12.5px;
  font-weight: 400;
  color: var(--tinta-fraca);
}
.motivo__nome small b {
  color: var(--tinta);
}
.trilho {
  height: 12px;
  border-radius: 4px;
  background: var(--trilho);
}
.trilho span {
  display: block;
  min-width: 3px;
  height: 100%;
  border-radius: 0 4px 4px 0;
  background: var(--cor);
  transition: width 400ms cubic-bezier(0.22, 1, 0.36, 1);
}
.motivo__valor {
  font-size: 17px;
  font-weight: 700;
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.motivo__valor small {
  display: block;
  font-size: 12.5px;
  font-weight: 400;
  color: var(--tinta-fraca);
}

/* por quem mostrar */
.escolha {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.opcao {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 38px;
  padding: 6px 14px 6px 11px;
  border: 1px solid var(--linha-forte);
  border-radius: 999px;
  background: var(--superficie);
  color: var(--tinta);
  font: inherit;
  font-size: 13.5px;
  cursor: pointer;
  transition: background-color 150ms ease-out;
}
.opcao.ligada {
  border-color: transparent;
  background: var(--marca);
  color: #fff;
  font-weight: 600;
}
.visao :deep(.q-btn) {
  min-height: 34px;
  padding: 2px 14px;
}
.visao :deep(.q-icon) {
  margin-right: 6px;
  font-size: 18px;
}

/* cartões dos ofensores */
.cartoes {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(320px, 100%), 1fr));
  gap: 14px;
  align-items: start;
}
.cartao {
  padding: 16px 12px 10px;
}
.cartao__cabeca {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 6px 10px;
}
.cartao__cabeca .sub {
  margin-left: auto;
  white-space: nowrap;
}
.ofensor {
  display: grid;
  grid-template-columns: 20px minmax(0, 1fr) auto;
  align-items: center;
  gap: 5px 10px;
  width: 100%;
  min-height: 52px;
  padding: 7px 10px 9px 6px;
  border: 0;
  border-radius: 12px;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 13.5px;
  line-height: 1.3;
  text-align: left;
  cursor: pointer;
}
.ofensor:disabled {
  cursor: default;
}
.ofensor__posicao {
  text-align: right;
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  color: var(--tinta-fraca);
}
.ofensor__nome {
  overflow-wrap: anywhere;
}
.ofensor__valor {
  font-size: 15px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.ofensor.lider {
  margin-bottom: 6px;
  padding: 12px 12px 14px 8px;
  background: color-mix(in srgb, var(--marca-clara) 8%, transparent);
}
.lider .ofensor__nome {
  font-size: 15px;
  font-weight: 700;
}
.lider .ofensor__valor {
  font-size: 28px;
  font-weight: 800;
  line-height: 1.1;
}
.ofensor__linha {
  grid-column: 2 / -1;
}
.ofensor.escolhido {
  box-shadow: inset 0 0 0 2px var(--grave);
}
.dividida {
  grid-column: 2 / -1;
  height: 8px;
  border-radius: 4px;
  background: var(--trilho);
}
.dividida__barra {
  display: flex;
  gap: 2px;
  min-width: 4px;
  height: 100%;
  overflow: hidden;
  border-radius: 0 4px 4px 0;
  transition: width 400ms cubic-bezier(0.22, 1, 0.36, 1);
}
.dividida__barra i {
  flex-basis: 0;
}

@media (max-width: 1023px) {
  .motivo {
    grid-template-columns: 38px minmax(0, 1fr) 84px auto;
    gap: 6px 12px;
  }
  .motivo__valor {
    grid-area: 1 / 4;
  }
  .motivo__linha {
    grid-area: 1 / 3;
  }
  .motivo .trilho {
    grid-column: 2 / -1;
    height: 8px;
  }
}
@media (max-width: 700px) {
  .abertura {
    grid-template-columns: minmax(0, 1fr);
  }
  .numeros {
    border-radius: 18px 18px 0 0;
  }
  .abertura__grafico {
    padding: 16px 12px 12px;
  }
}
@media (max-width: 599px) {
  .motivo {
    grid-template-columns: 38px minmax(0, 1fr) auto;
    padding: 8px 4px;
  }
  .motivo__valor {
    grid-area: 1 / 3;
  }
  .motivo__linha {
    display: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .motivo,
  .opcao,
  .trilho span,
  .dividida__barra {
    transition: none;
  }
}
</style>
