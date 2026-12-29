<template>
  <!-- copiar o ranking e exportar as batidas, no período e nos filtros escolhidos -->
  <div class="he-acoes">
    <span class="note" role="status">{{ copiaMsg }}</span>
    <button id="copiar" type="button" @click="copiarRanking">Copiar ranking</button>
    <button id="exportar" class="pri" type="button" :disabled="exportando" title="Excel com uma linha por colaborador e dia, no período e nos filtros escolhidos" @click="exportarBase">
      {{ exportando ? 'Exportando…' : 'Exportar batidas' }}
    </button>
  </div>
  <textarea v-if="copiaTexto" class="copia-fallback" aria-label="Ranking para copiar" :value="copiaTexto" readonly />
</template>

<script setup>
import { inject, ref } from 'vue'
import { LIM } from '../../utils/he/analise'
import { apiHE } from '../../composables/useAnaliseHE'
import { LIMITE_LINHAS, diasEntre, lotesDeChapas, montarBase, montarPlanilha } from '../../utils/he/exportar'
import { carregarXLSX } from '../../utils/he/planilhas'
import { N, dbr, fmt, origemPrincipal } from '../../utils/he/formato'

const he = inject('he')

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
.he-acoes {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-left: auto;
}
.copia-fallback {
  flex-basis: 100%;
  width: 100%;
  height: 120px;
}
</style>
