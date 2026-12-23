<template>
  <div class="card">
    <div class="row">
      <label>De<input id="d1" v-model="he.d1" type="date" /></label>
      <label>Até<input id="d2" v-model="he.d2" type="date" /></label>
      <label>
        Buscar colaborador / chapa
        <input id="q" v-model="he.texto" placeholder="nome ou chapa" size="18" />
      </label>
      <button id="copiar" class="pri" type="button" @click="copiarRanking">Copiar ranking</button>
      <button id="exportar" class="pri" type="button" :disabled="exportando" title="Excel com uma linha por colaborador e dia, no período e nos filtros escolhidos" @click="exportarBase">
        {{ exportando ? 'Exportando…' : 'Exportar batidas' }}
      </button>
      <span class="note" role="status">{{ copiaMsg }}</span>
    </div>

    <div class="fbar">
      <div class="fgrid">
        <div
          v-for="[id] in FIL"
          :key="id"
          class="fdd"
          :class="{ on: he.sel[id].length }"
          @keydown.esc="aberto = null"
        >
          <span class="fl">{{ FNOME[id] }}</span>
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
      </div>
      <button id="fLimpar" type="button" class="fclear" :disabled="!he.filtrosAtivos" @click="he.limparTudo()">
        {{ he.filtrosAtivos ? `Limpar filtros (${he.filtrosAtivos})` : 'Limpar filtros' }}
      </button>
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

    <div v-if="he.fonte" class="note">
      Banco: {{ N(he.fonte.res.linhas) }} registros de {{ N(he.fonte.res.colaboradores) }} colaboradores, de
      {{ dbr(he.fonte.res.de) }} a {{ dbr(he.fonte.res.ate) }}. Cadastro: {{ N(he.fonte.res.cadastro) }} chapas.{{
        he.fonte.fora
      }}
    </div>
    <textarea v-if="copiaTexto" ref="copiaArea" class="copia-fallback" :value="copiaTexto" readonly />
  </div>
</template>

<script setup>
import { inject, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { FIL, FNOME, LIM } from '../../utils/he/analise'
import { apiHE } from '../../composables/useAnaliseHE'
import { LIMITE_LINHAS, diasEntre, lotesDeChapas, montarBase, montarPlanilha } from '../../utils/he/exportar'
import { carregarXLSX } from '../../utils/he/planilhas'
import { NOMES_ORIGEM, N, dbr, fmt, origemPrincipal, norm } from '../../utils/he/formato'

const he = inject('he')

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

// ---- exportar a base de batidas para o Excel
const exportando = ref(false)
async function exportarBase() {
  if (exportando.value) return
  // período e filtros do momento do clique, mesmo que mudem durante a exportação
  const { colabs, cad } = he
  const de = he.d1 > he.fonte.res.de ? he.d1 : he.fonte.res.de
  const ate = he.d2 && he.d2 < he.fonte.res.ate ? he.d2 : he.fonte.res.ate
  const chapas = he.chapasDaBusca() || colabs.map(c => c[0])
  if (!chapas.length || de > ate) {
    copiaMsg.value = 'Não há batidas neste período e filtros.'
    return
  }
  const dias = diasEntre(de, ate)
  if (chapas.length * dias > LIMITE_LINHAS) {
    copiaMsg.value = 'Período grande demais para uma planilha. Escolha menos dias ou filtre os colaboradores.'
    return
  }
  exportando.value = true
  copiaMsg.value = 'Buscando as batidas…'
  try {
    const fila = lotesDeChapas(chapas, dias)
    const linhas = []
    const buscar = async () => {
      while (fila.length) {
        const r = await apiHE('/api/he-analise', 'POST', { acao: 'exportar', de, ate, tol: LIM.tol, chapas: fila.shift() })
        for (const l of r.linhas) linhas.push(Object.fromEntries(r.colunas.map((c, i) => [c, l[i]])))
      }
    }
    const [X] = await Promise.all([carregarXLSX(), buscar(), buscar(), buscar()])
    if (!linhas.length) {
      copiaMsg.value = 'Não há batidas neste período e filtros.'
      return
    }
    copiaMsg.value = `Montando a planilha com ${N(linhas.length)} linhas…`
    await new Promise(ok => setTimeout(ok, 50)) // deixa a mensagem aparecer antes do trabalho pesado
    X.writeFile(montarPlanilha(X, montarBase(linhas, colabs, cad)), `batidas-${de}-a-${ate}.xlsx`, { compression: true })
    copiaMsg.value = `Exportado: ${N(linhas.length)} linhas, de ${dbr(de)} a ${dbr(ate)}.`
  } catch (e) {
    copiaMsg.value = 'Não foi possível exportar: ' + e.message
  } finally {
    exportando.value = false
  }
}

// ---- copiar o ranking para colar no Excel
const copiaMsg = ref('')
const copiaTexto = ref('')
function copiarRanking() {
  const v = he.view
  if (!v) return
  const linhas = [
    ['Posição', 'Chapa', 'Colaborador', 'Função', 'Base', 'Setor', 'Supervisor / responsável', 'Coordenador', 'Equipe', 'Tipo de equipe', 'Direto / Indireto', 'HE Entrada', 'HE Almoço', 'HE Saída', 'Falta', 'Total HE', 'Origem principal', 'Dias com HE'],
    ...v.colabs
      .filter(c => c.total > 0)
      .sort((a, b) => b.total - a.total)
      .map((c, i) => [i + 1, c.chapa, c.nome, c.funcao, c.ci.base, c.ci.setor, c.ci.sup, c.ci.coord, c.ci.eq, c.ci.teq, c.ci.tf, fmt(c.ent), fmt(c.alm), fmt(c.sai), fmt(c.fal), fmt(c.total), origemPrincipal(c), c.diasHE])
  ]
  const tsv = linhas.map(r => r.join('\t')).join('\n')
  const falha = () => {
    copiaMsg.value = 'Cópia bloqueada pelo navegador. Selecione o texto abaixo e copie (Ctrl+C).'
    copiaTexto.value = tsv
  }
  try {
    navigator.clipboard.writeText(tsv).then(() => {
      copiaMsg.value = `Copiado: ${linhas.length - 1} colaboradores. Cole no Excel.`
      copiaTexto.value = ''
    }, falha)
  } catch {
    falha()
  }
}
</script>

<style scoped>
.copia-fallback {
  width: 100%;
  height: 120px;
  margin-top: 8px;
}
</style>
