<template>
  <!-- cabeçalho das telas da Escala: período, busca e ações numa linha; os outros filtros abrem embaixo -->
  <header class="band top jf">
    <template v-if="barra">
      <div class="bar jf-linha">
        <div class="jf-mes" role="group" aria-label="Mês">
          <button type="button" :disabled="iMes <= 0" aria-label="Mês anterior" title="Mês anterior" @click="emit('mes', opcoesMes[iMes - 1].v)"><JnSeta lado="esq" /></button>
          <JnCombo :opcoes="opcoesMes" :modelo="mes" rotulo="Mês" :neutro="mes" @update:modelo="v => emit('mes', v)" />
          <button type="button" :disabled="iMes >= opcoesMes.length - 1" aria-label="Próximo mês" title="Próximo mês" @click="emit('mes', opcoesMes[iMes + 1].v)"><JnSeta /></button>
        </div>
        <label>De<input id="fDe" type="date" title="Início do período" :min="min" :max="max" :value="de" @change="emit('periodo', $event.target.value, ate)"></label>
        <label>Até<input id="fAte" type="date" title="Fim do período" :min="min" :max="max" :value="ate" @change="emit('periodo', de, $event.target.value)"></label>
        <button v-if="parcial" id="bMesCompleto" type="button" title="Volta ao mês inteiro" @click="emit('completo')">Mês completo</button>
        <label class="jf-busca">Buscar<input id="fBusca" type="search" :value="busca" placeholder="Nome ou matrícula" @input="emit('busca', $event.target.value)"></label>
        <button type="button" class="jf-abre" :class="{ on: ativos.length }" :aria-expanded="aberto" aria-controls="jfCampos" @click="aberto = !aberto">Filtros{{ ativos.length ? ' (' + ativos.length + ')' : '' }} <JnSeta lado="baixo" /></button>
        <div class="jf-acoes"><slot name="acoes" /></div>
      </div>

      <div v-if="aberto" id="jfCampos" class="bar jf-campos">
        <template v-for="f in filtros" :key="f.campo">
          <label v-if="f.marca" class="ckl"><input type="checkbox" :checked="f.modelo" @change="emit('filtro', f.campo, $event.target.checked)">{{ f.rotulo }}</label>
          <label v-else :title="f.dica">{{ f.rotulo }}
            <JnCombo :opcoes="opcoes(f)" :modelo="f.modelo" :rotulo="f.rotulo" :multi="!f.opcoes" @update:modelo="v => emit('filtro', f.campo, v)" />
          </label>
        </template>
      </div>
      <div v-if="ativos.length || busca || info" class="jf-ativos">
        <button v-for="a in ativos" :key="a.campo" type="button" :title="'Tirar o filtro ' + a.rotulo" @click="emit('filtro', a.campo, a.limpo)">{{ a.texto }} <JnSeta lado="x" /></button>
        <button v-if="ativos.length || busca" id="bLimpa" type="button" class="jf-limpa" @click="emit('limpar')">Limpar filtros</button>
        <span v-if="info">{{ info }}</span>
      </div>
    </template>

    <div v-if="$slots.numeros" class="kpis jf-num"><slot name="numeros" /></div>

    <nav class="tabs" aria-label="Escala">
      <router-link v-for="a in ABAS" :key="a.k" :to="{ path: a.path, query: { mes, ...a.query } }" :class="{ on: aba === a.k }" :aria-current="aba === a.k ? 'page' : null">{{ a.t }}</router-link>
    </nav>
  </header>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import JnCombo from './JnCombo.vue'
import JnSeta from './JnSeta.vue'

const ABAS = [
  { k: 'grade', t: 'Escala do mês', path: '/jornada' },
  { k: 'mudancas', t: 'Mudanças da Escala', path: '/mudancas-escala' },
  { k: 'sobreaviso', t: 'Sobreaviso', path: '/jornada', query: { v: 'sobreaviso' } },
  { k: 'regras', t: 'Regras aplicadas', path: '/jornada', query: { v: 'regras' } }
]
const props = defineProps({
  aba: { type: String, required: true },
  barra: { type: Boolean, default: true },
  opcoesMes: { type: Array, required: true }, // [{ v: 'AAAA-MM', t }]
  mes: { type: String, required: true },
  de: { type: String, default: '' },
  ate: { type: String, default: '' },
  min: { type: String, default: '' },
  max: { type: String, default: '' },
  parcial: { type: Boolean, default: false }, // o período não é o mês inteiro
  info: { type: String, default: '' },
  busca: { type: String, default: '' },
  // [{ campo, rotulo, modelo, dica?, opcoes? (escolha única), marca? (caixa de seleção) }]; sem opcoes, vêm de opcoesDe(campo)
  filtros: { type: Array, default: () => [] },
  opcoesDe: { type: Function, default: () => [] }
})
const emit = defineEmits(['mes', 'periodo', 'completo', 'busca', 'filtro', 'limpar'])

const iMes = computed(() => props.opcoesMes.findIndex(o => o.v === props.mes))
const opcoes = f => f.opcoes || props.opcoesDe(f.campo)

const CHAVE = 'escala-filtros-abertos'
const lembra = () => {
  try {
    return localStorage.getItem(CHAVE) === '1'
  } catch {
    return false // navegador sem armazenamento
  }
}
const aberto = ref(lembra())
watch(aberto, v => {
  try {
    localStorage.setItem(CHAVE, v ? '1' : '0')
  } catch {
    /* só não lembra na próxima vez */
  }
})

const ativos = computed(() => props.filtros.filter(f => (Array.isArray(f.modelo) ? f.modelo.length : f.modelo)).map(f => ({
  campo: f.campo,
  rotulo: f.rotulo,
  limpo: Array.isArray(f.modelo) ? [] : f.marca ? false : '',
  texto: f.marca ? f.rotulo : f.rotulo + ': ' + (Array.isArray(f.modelo) ? (f.modelo.length === 1 ? f.modelo[0] : f.modelo.length + ' selecionados') : f.opcoes.find(o => o.v === f.modelo)?.t || f.modelo)
})))
</script>
