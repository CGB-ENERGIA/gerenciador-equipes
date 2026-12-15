<template>
  <div class="painel">
    <!-- destaque e indicadores por status -->
    <div class="topo">
      <q-card class="cartao-painel destaque" :class="{ 'destaque--ok': !alertas }">
        <q-icon :name="alertas ? 'warning_amber' : 'verified'" class="destaque__marca" />
        <div class="destaque__numero">{{ alertas }}</div>
        <div class="destaque__titulo">
          {{ painel === 'baixada' ? 'vencidos ou críticos sem programação' : 'vencidas ou críticas sem férias marcadas' }}
        </div>
        <button v-if="alertas" type="button" class="destaque__botao" @click="emit('update:soAlerta', !soAlerta)">
          {{ soAlerta ? 'Mostrar todos' : 'Ver quem são' }}
          <q-icon :name="soAlerta ? 'close' : 'arrow_forward'" />
        </button>
        <div v-else class="destaque__botao destaque__botao--parado">Tudo programado</div>
      </q-card>

      <div class="area-indicadores">
      <div class="indicadores">
        <q-card
          v-for="s in status"
          :key="s.id"
          class="cartao-painel indicador"
          :class="{ ativo: situacao === s.id }"
          :style="{ '--cor': s.cor, '--txt': s.texto }"
        >
          <button
            type="button"
            :aria-pressed="situacao === s.id"
            @click="emit('update:situacao', situacao === s.id ? '' : s.id)"
          >
            <q-icon name="arrow_forward" class="indicador__seta" aria-hidden="true" />
            <span class="indicador__rotulo"><i />{{ s.rotulo }}</span>
            <span class="indicador__numero">{{ contar(s.id) }}</span>
            <span class="indicador__medidor"><i :style="{ width: pct(contar(s.id), pessoas.length, true) }" /></span>
            <span class="cartao-painel__sub">{{ pct(contar(s.id), pessoas.length) }} do total</span>
          </button>
        </q-card>
      </div>
      </div>
    </div>

    <!-- distribuição: as mesmas contagens, como parte do todo -->
    <q-card class="cartao-painel q-mb-md">
      <q-card-section>
        <div class="row items-baseline q-gutter-x-sm">
          <div class="cartao-painel__titulo">Distribuição</div>
          <div class="cartao-painel__sub">{{ subtitulo }}. Clique numa faixa ou legenda para filtrar.</div>
        </div>

        <div v-for="f in faixas" :key="f.nome" class="faixa">
          <div class="faixa__nome">{{ f.nome }}</div>
          <div class="faixa__barra">
            <button
              v-for="t in f.trechos"
              :key="t.id"
              v-show="t.n"
              type="button"
              :style="{ flexGrow: t.n, background: t.cor }"
              :class="{ apagado: f.escolhido && f.escolhido !== t.id }"
              :aria-label="`${t.rotulo}: ${t.n}`"
              @click="emit(f.evento, f.escolhido === t.id ? '' : t.id)"
            >
              <q-tooltip>{{ t.rotulo }}: {{ t.n }} ({{ pct(t.n, f.total) }})</q-tooltip>
            </button>
            <span v-if="!f.total" class="faixa__vazia">sem dados</span>
          </div>
          <div class="faixa__legenda">
            <button
              v-for="t in f.trechos"
              :key="t.id"
              type="button"
              :class="{ escolhido: f.escolhido === t.id }"
              :aria-pressed="f.escolhido === t.id"
              @click="emit(f.evento, f.escolhido === t.id ? '' : t.id)"
            >
              <i :style="{ background: t.cor }" />{{ t.rotulo }} <b>{{ t.n }}</b>
              <span>{{ pct(t.n, f.total) }}</span>
            </button>
          </div>
        </div>
      </q-card-section>
    </q-card>

    <!-- quem vence primeiro -->
    <q-card class="cartao-painel q-mb-md">
      <q-card-section>
        <div class="cartao-painel__titulo">Mais urgentes</div>
        <div class="cartao-painel__sub q-mb-sm">Os que vencem primeiro. Clique para abrir.</div>
        <div class="lista">
          <button v-for="p in urgentes" :key="p.chapa" type="button" class="pessoa" @click="emit('abrir', p)">
            <span class="pessoa__dias" :style="{ '--cor': cor(p[painel].situacao) }">
              <b>{{ p[painel].dias }}</b><small>dias</small>
            </span>
            <span class="pessoa__quem">
              <b>{{ p.nome }}</b>
              <small>{{ p.chapa }} · {{ p.supervisor || 'sem supervisor' }}</small>
              <small class="pessoa__acao">{{ acaoDe(p, painel) }}</small>
            </span>
            <SeloSituacao :painel="painel" :situacao="p[painel].situacao" />
          </button>
          <div v-if="!urgentes.length" class="cartao-painel__sub">Ninguém com vencimento calculado ainda.</div>
        </div>
      </q-card-section>
    </q-card>

    <!-- por gestor -->
    <div class="row q-col-gutter-md q-mb-md">
      <div v-for="g in GESTORES" :key="g.campo" class="col-12 col-md-6">
        <q-card class="cartao-painel full-height">
          <q-card-section>
            <div class="cartao-painel__titulo">Por {{ g.rotulo.toLowerCase() }}</div>
            <div class="cartao-painel__sub q-mb-sm">
              A barra mostra o peso de cada um nos pendentes. Clique para filtrar.
            </div>
            <div class="gestores">
              <button
                v-for="l in resumos[g.campo]"
                :key="l.nome"
                type="button"
                class="gestor"
                :class="{ escolhido: filtros[g.campo].includes(l.nome) }"
                :disabled="!l.nome"
                @click="emit('gestor', g.campo, l.nome)"
              >
                <span class="gestor__nome">{{ l.nome || `(sem ${g.rotulo.toLowerCase()})` }}</span>
                <span class="gestor__numeros">
                  <span v-if="l.vencidos" class="etiqueta etiqueta--vencido">{{ l.vencidos }} venc.</span>
                  <span v-if="l.criticos" class="etiqueta etiqueta--critico">{{ l.criticos }} crít.</span>
                  <span v-if="l.atencao" class="etiqueta etiqueta--atencao">
                    {{ l.atencao }} {{ painel === 'baixada' ? 'atenção' : 'próx.' }}
                  </span>
                  <span class="cartao-painel__sub">{{ l.sem }} sem prog. de {{ l.total }}</span>
                </span>
                <span class="gestor__barra"><i :style="{ width: `${(l.sem / maiorSem[g.campo]) * 100}%` }" /></span>
              </button>
            </div>
          </q-card-section>
        </q-card>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { PROGRAMACAO, STATUS, acaoDe, emAlerta, maisUrgentes, resumoPor, statusDe } from '../../utils/alertas'
import SeloSituacao from './SeloSituacao.vue'

const props = defineProps({
  painel: { type: String, required: true }, // 'baixada' ou 'ferias'
  pessoas: { type: Array, required: true },
  subtitulo: { type: String, default: '' },
  situacao: { type: String, default: '' },
  programacao: { type: String, default: '' },
  soAlerta: { type: Boolean, default: false },
  filtros: { type: Object, required: true } // para destacar o gestor escolhido
})
const emit = defineEmits(['update:situacao', 'update:programacao', 'update:soAlerta', 'abrir', 'gestor'])

const GESTORES = [
  { campo: 'supervisor', rotulo: 'Supervisor' },
  { campo: 'coordenador', rotulo: 'Coordenador' }
]

const status = computed(() => STATUS[props.painel])
const contagem = campo =>
  computed(() => {
    const n = {}
    for (const p of props.pessoas) n[p[props.painel][campo]] = (n[p[props.painel][campo]] || 0) + 1
    return n
  })
const porStatus = contagem('situacao')
const porProg = contagem('prog_sit')

const contar = id => porStatus.value[id] || 0
const contarProg = id => porProg.value[id] || 0
const comProgramacao = computed(() => PROGRAMACAO.reduce((a, s) => a + contarProg(s.id), 0))

const faixas = computed(() => [
  {
    nome: 'Status',
    total: props.pessoas.length,
    escolhido: props.situacao,
    evento: 'update:situacao',
    trechos: status.value.map(s => ({ ...s, n: contar(s.id) }))
  },
  {
    nome: 'Programação',
    total: comProgramacao.value,
    escolhido: props.programacao,
    evento: 'update:programacao',
    trechos: PROGRAMACAO.map(s => ({ ...s, n: contarProg(s.id) }))
  }
])

const resumos = computed(() =>
  Object.fromEntries(GESTORES.map(g => [g.campo, resumoPor(props.pessoas, props.painel, g.campo)]))
)
const maiorSem = computed(() =>
  Object.fromEntries(GESTORES.map(g => [g.campo, Math.max(1, ...resumos.value[g.campo].map(l => l.sem))]))
)
const alertas = computed(() => props.pessoas.filter(p => emAlerta(p, props.painel)).length)
const urgentes = computed(() => maisUrgentes(props.pessoas, props.painel, 12))

// paraEstilo: com ponto, para virar largura em CSS
const pct = (a, b, paraEstilo) => {
  const v = b ? (a / b) * 100 : 0
  return paraEstilo ? `${v}%` : `${v.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`
}
const cor = id => statusDe(props.painel, id).cor
</script>

<style scoped>
button {
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
button:disabled {
  cursor: default;
}

.topo {
  display: grid;
  grid-template-columns: minmax(200px, 260px) 1fr;
  gap: 16px;
  margin-bottom: 16px;
}
.destaque.q-card {
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 20px;
  color: #fff;
  background:
    radial-gradient(300px 200px at 100% 0%, rgba(255, 159, 179, 0.35), transparent 70%),
    linear-gradient(135deg, #3d0812 0%, #6a1222 50%, #a8304a 100%);
}
.destaque--ok.q-card {
  background: linear-gradient(135deg, #0f3d2a 0%, #1b6b45 100%);
}
.destaque__marca {
  position: absolute;
  right: -18px;
  bottom: -22px;
  font-size: 130px;
  opacity: 0.1;
}
.destaque__numero {
  font-family: var(--fonte-ui);
  font-size: 68px;
  font-weight: 700;
  line-height: 1;
}
.destaque__titulo {
  font-size: 13px;
  line-height: 1.35;
  opacity: 0.9;
}
.destaque__botao {
  align-self: flex-start;
  margin-top: auto;
  padding: 8px 14px;
  border-radius: 12px;
  background: #fff;
  color: #711424;
  font-size: 13px;
  font-weight: 700;
}
.destaque__botao--parado {
  background: rgba(255, 255, 255, 0.16);
  color: #fff;
}

/* sete status: numa linha quando cabe, senão 4 + 3 (ou de dois em dois) */
.area-indicadores {
  container-type: inline-size;
}
.indicadores {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
@container (min-width: 560px) {
  .indicadores {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
@container (min-width: 920px) {
  .indicadores {
    grid-template-columns: repeat(7, minmax(0, 1fr));
  }
}
.indicador.q-card {
  position: relative;
  overflow: hidden;
  color: var(--txt);
  background: linear-gradient(135deg, var(--cor), color-mix(in srgb, var(--cor) 82%, #000));
  box-shadow: 0 6px 16px -8px rgba(43, 42, 42, 0.35);
  transition:
    transform 0.25s cubic-bezier(0.22, 1, 0.36, 1),
    box-shadow 0.25s cubic-bezier(0.22, 1, 0.36, 1);
}
/* canto geométrico, como nos painéis de vencimento */
.indicador.q-card::after {
  content: '';
  position: absolute;
  top: -24px;
  right: -24px;
  width: 64px;
  height: 64px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.2);
  transform: rotate(45deg);
  pointer-events: none;
}
.indicador.q-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 22px -10px rgba(43, 42, 42, 0.45);
}
.indicador.q-card.ativo {
  box-shadow:
    0 0 0 3px var(--superficie),
    0 0 0 5px var(--cor),
    0 12px 22px -10px rgba(43, 42, 42, 0.45);
}
.indicador button {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  height: 100%;
  padding: 14px;
  border-radius: inherit;
}
.indicador button:focus-visible {
  outline: 3px solid var(--txt);
  outline-offset: -4px;
}
.indicador__seta {
  position: absolute;
  top: 10px;
  right: 10px;
  z-index: 1;
  font-size: 16px;
  opacity: 0.85;
}
.indicador__rotulo {
  display: flex;
  align-items: center;
  gap: 7px;
  padding-right: 18px;
  font-size: 12px;
  font-weight: 700;
}
.indicador__rotulo i {
  display: none;
}
.indicador__numero {
  font-family: var(--fonte-ui);
  font-size: 34px;
  font-weight: 700;
  line-height: 1.05;
}
.indicador__medidor {
  height: 5px;
  border-radius: 5px;
  background: color-mix(in srgb, var(--txt) 22%, transparent);
  overflow: hidden;
}
.indicador__medidor i {
  display: block;
  height: 100%;
  border-radius: 5px;
  background: var(--txt);
  opacity: 0.85;
}
.indicador .cartao-painel__sub {
  color: inherit;
  opacity: 0.9;
}

.faixa {
  margin-top: 14px;
}
.faixa__nome {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--tinta-fraca);
  margin-bottom: 6px;
}
.faixa__barra {
  display: flex;
  gap: 2px;
  height: 18px;
  border-radius: 9px;
  overflow: hidden;
  background: rgba(128, 128, 128, 0.14);
}
.faixa__barra button {
  flex-basis: 0;
  min-width: 6px;
  padding: 0;
  transition: opacity 0.15s;
}
.faixa__barra button.apagado {
  opacity: 0.25;
}
.faixa__vazia {
  margin: auto;
  font-size: 11px;
  color: var(--tinta-fraca);
}
.faixa__legenda {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 6px;
  margin-top: 8px;
}
.faixa__legenda button {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 12px;
}
.faixa__legenda button:hover,
.faixa__legenda button.escolhido {
  background: rgba(128, 128, 128, 0.16);
}
.faixa__legenda i {
  width: 9px;
  height: 9px;
  border-radius: 3px;
}
.faixa__legenda span {
  color: var(--tinta-fraca);
  font-size: 11px;
}

.lista {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
  gap: 8px;
}
.pessoa {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 14px;
  background: rgba(128, 128, 128, 0.07);
}
.pessoa:hover {
  background: rgba(128, 128, 128, 0.15);
}
.pessoa__dias {
  flex: none;
  display: grid;
  place-content: center;
  width: 54px;
  height: 54px;
  border-radius: 14px;
  text-align: center;
  line-height: 1;
  box-shadow: inset 0 0 0 2px var(--cor);
}
.pessoa__dias b {
  font-family: var(--fonte-ui);
  font-size: 20px;
}
.pessoa__dias small {
  font-size: 10px;
  color: var(--tinta-fraca);
}
.pessoa__quem {
  flex: 1;
  min-width: 0;
  display: grid;
}
.pessoa__quem b,
.pessoa__quem small {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.pessoa__quem b {
  font-size: 13px;
}
.pessoa__quem small {
  font-size: 11px;
  color: var(--tinta-fraca);
}
.pessoa__quem .pessoa__acao {
  color: var(--tinta);
}

.gestores {
  display: grid;
  gap: 4px;
  align-content: start;
  max-height: 360px;
  overflow: auto;
}
.gestor {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 4px 10px;
  align-items: center;
  padding: 8px 10px;
  border-radius: 12px;
}
.gestor:not(:disabled):hover {
  background: rgba(128, 128, 128, 0.1);
}
.gestor.escolhido {
  background: rgba(176, 40, 63, 0.12);
  box-shadow: inset 0 0 0 1.5px rgba(176, 40, 63, 0.55);
}
.gestor__nome {
  font-size: 13px;
  font-weight: 600;
}
.gestor__numeros {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-items: center;
  gap: 6px;
}
.gestor__barra {
  grid-column: 1 / -1;
  height: 5px;
  border-radius: 5px;
  background: rgba(128, 128, 128, 0.14);
  overflow: hidden;
}
.gestor__barra i {
  display: block;
  height: 100%;
  border-radius: 5px;
  background: linear-gradient(90deg, #6a1222, #b0283f);
}
.etiqueta {
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 700;
}
.etiqueta--vencido {
  background: #c00000;
  color: #fff;
}
.etiqueta--critico {
  background: #ff6b6b;
  color: #000;
}
.etiqueta--atencao {
  background: #ffc000;
  color: #000;
}

@media (max-width: 800px) {
  .topo {
    grid-template-columns: 1fr;
  }
  .lista {
    grid-template-columns: 1fr;
  }
}
</style>
