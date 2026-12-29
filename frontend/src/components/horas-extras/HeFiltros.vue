<template>
  <div>
    <div class="linha">
      <label class="data">De<input id="d1" v-model="he.d1" type="date" /></label>
      <label class="data">Até<input id="d2" v-model="he.d2" type="date" /></label>
      <label>Buscar<input id="q" v-model="he.texto" placeholder="nome ou chapa" /></label>
      <div v-for="[id] in naTela" :key="id" class="fdd" :class="{ on: he.sel[id].length }" @keydown.esc="aberto = null">
        <span class="fl" :title="FNOME[id]">{{ FNOME[id] }}</span>
        <button type="button" class="fbtn" @click.stop="alternarMenu(id)">
          <span class="fv">{{ resumo(id) }}</span>
        </button>
        <div v-if="aberto === id" class="fmenu" @click.stop>
          <input
            v-if="he.opcoes[id].length > 10"
            ref="buscaMenu"
            v-model="buscaOpcao"
            type="search"
            placeholder="Buscar"
            autocomplete="off"
          />
          <div
            v-for="v in opcoesVisiveis(id)"
            :key="v"
            class="fopt"
            :class="{ sel: he.sel[id].includes(v) }"
            tabindex="0"
            role="option"
            @click="he.fSet(id, v)"
            @keydown.enter.prevent="he.fSet(id, v)"
            @keydown.space.prevent="he.fSet(id, v)"
            @keydown.down.prevent="foco($event, 1)"
            @keydown.up.prevent="foco($event, -1)"
          >
            {{ v }}
          </div>
        </div>
      </div>
      <button type="button" class="mais" :aria-expanded="mais" @click="alternarMais">{{ mais ? 'Menos filtros' : 'Mais filtros' }}</button>
      <button v-if="he.filtrosAtivos" id="fLimpar" type="button" class="fclear" @click="he.limparTudo()">Limpar ({{ he.filtrosAtivos }})</button>
    </div>

    <div class="fchips">
      <template v-for="[id] in FIL" :key="id">
        <button
          v-for="x in he.sel[id]"
          :key="id + x"
          type="button"
          class="fchip"
          title="Tirar este filtro"
          @click="he.fSet(id, x)"
        >
          {{ FNOME[id] }}: {{ x }} <b>✕</b>
        </button>
      </template>
      <button v-if="he.texto.trim()" type="button" class="fchip" title="Tirar este filtro" @click="he.texto = ''">
        Busca: {{ he.texto.trim() }} <b>✕</b>
      </button>
      <button v-if="he.periodo" type="button" class="fchip" title="Tirar este filtro" @click="he.limparPeriodo()">
        Período: {{ NOMES_ORIGEM[he.periodo] }}{{ he.periodoBase ? ' · base ' + he.periodoBase : '' }} <b>✕</b>
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { FIL, FNOME } from '../../utils/he/analise'
import { NOMES_ORIGEM, norm } from '../../utils/he/formato'

const he = inject('he')

// à vista ficam os mais usados e os que estão filtrando, como no Ponto Diário; os outros abrem em Mais filtros
const PRINCIPAIS = new Set(['f_base', 'f_coord', 'f_sup', 'f_eq'])
const CHAVE = 'horas-extras-mais-filtros'
const mais = ref(false)
try {
  mais.value = localStorage.getItem(CHAVE) === '1'
} catch { /* navegador sem localStorage: começa recolhido */ }
function alternarMais() {
  mais.value = !mais.value
  try {
    localStorage.setItem(CHAVE, mais.value ? '1' : '0')
  } catch { /* só não fica guardado */ }
}
const naTela = computed(() => FIL.filter(([id]) => mais.value || PRINCIPAIS.has(id) || he.sel[id].length))

const aberto = ref(null)
const buscaOpcao = ref('')
const buscaMenu = ref(null)

const resumo = id => {
  const v = he.sel[id]
  return v.length > 1 ? `${v.length} marcados` : v[0] || 'Todos'
}

function alternarMenu(id) {
  buscaOpcao.value = ''
  aberto.value = aberto.value === id ? null : id
  if (aberto.value) {
    nextTick(() => {
      const busca = buscaMenu.value?.[0] || buscaMenu.value
      if (busca?.focus) busca.focus()
    })
  }
}

function opcoesVisiveis(id) {
  const t = norm(buscaOpcao.value)
  return he.opcoes[id].filter(v => v && (!t || norm(v).includes(t)))
}

function foco(e, passo) {
  const l = [...e.currentTarget.parentElement.querySelectorAll('.fopt')]
  l[l.indexOf(e.currentTarget) + passo]?.focus()
}

const fecharFora = e => {
  if (!e.target.closest?.('.fdd')) aberto.value = null
}
onMounted(() => document.addEventListener('click', fecharFora))
onBeforeUnmount(() => document.removeEventListener('click', fecharFora))
</script>

<style scoped>
.linha {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 8px;
}
.linha > label,
.linha > .fdd {
  flex: 1 1 104px;
  min-width: 0;
}
.linha > .data {
  flex: 0 1 134px;
}
.linha input {
  width: 100%;
}
.linha .fl {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.linha .fbtn .fv {
  max-width: none;
}
.mais {
  white-space: nowrap;
}
</style>
