<!-- Alocação em massa por planilha. -->
<template>
  <q-dialog v-model="dialogPlanilhaAlocacoes">
    <q-card :style="{ width: temDetalhe ? '1100px' : '520px', maxWidth: '94vw' }">
      <q-card-section class="row items-center">
        <div class="text-h6">Alocação em massa por planilha</div>
        <q-space />
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>

      <q-separator />

      <q-card-section>
        <div class="q-mb-md">
          <q-btn
            unelevated
            rounded
            no-caps
            dense
            color="positive"
            label="Baixar planilha atual"
            class="btn-exportar"
            @click="baixarPlanilhaAlocacoes"
          />
        </div>

        <q-file
          v-model="arquivoPlanilhaAlocacoes"
          label="Selecionar planilha preenchida (.xlsx)"
          outlined
          dense
          accept=".xlsx"
          @update:model-value="planoAlocacoes = null"
        >
        </q-file>

        <div class="text-caption text-grey-7 q-mt-sm">
          A planilha tem duas abas: <strong>Alocações</strong> (para editar) e
          <strong>Ativos</strong> (consulta de colaboradores ativos). Na aba
          Alocações, preencha a coluna <strong>CHAPA</strong> com quem deve
          ocupar a vaga — deixe em branco para liberar. O sistema compara com
          o que já está no banco e identifica sozinho novas alocações,
          remoções e trocas. Linha sem mudança é ignorada.
        </div>

        <div class="row q-gutter-sm q-mt-md">
          <q-btn
            color="primary"
            label="Analisar planilha"
            :disable="!arquivoPlanilhaAlocacoes"
            :loading="analisandoPlanilha"
            @click="enviarPreviaAlocacoes"
          />
        </div>

        <div v-if="planoAlocacoes" class="q-mt-md">
          <div class="row q-gutter-sm q-mb-sm">
            <q-chip color="primary" text-color="white">
              {{ planoAlocacoes.alocar?.length || 0 }} para alocar
            </q-chip>
            <q-chip color="negative" text-color="white">
              {{ planoAlocacoes.remover?.length || 0 }} para remover
            </q-chip>
            <q-chip color="grey-7" text-color="white">
              {{ planoAlocacoes.ignoradas || 0 }} ignoradas
            </q-chip>
          </div>

          <div v-if="planoAlocacoes.erros?.length" class="q-mb-sm">
            <div class="text-subtitle2 text-negative q-mb-xs">
              {{ planoAlocacoes.erros.length }} linha(s) com problema
            </div>
            <q-markup-table flat dense bordered separator="horizontal" class="tabela-detalhe">
              <thead>
                <tr>
                  <th class="text-left col-ordenavel" @click="ordenarErrosAlocacoes('linha')">
                    Linha
                    <q-icon
                      v-if="ordenacaoErrosAlocacoes.coluna === 'linha'"
                      :name="ordenacaoErrosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarErrosAlocacoes('equipe')">
                    Equipe
                    <q-icon
                      v-if="ordenacaoErrosAlocacoes.coluna === 'equipe'"
                      :name="ordenacaoErrosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarErrosAlocacoes('erro')">
                    Erro
                    <q-icon
                      v-if="ordenacaoErrosAlocacoes.coluna === 'erro'"
                      :name="ordenacaoErrosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(item, indice) in errosAlocacoesOrdenados" :key="indice">
                  <td>{{ item.linha }}</td>
                  <td>{{ item.equipe }}</td>
                  <td class="text-negative">{{ item.erro }}</td>
                </tr>
              </tbody>
            </q-markup-table>
          </div>

          <q-banner
            v-if="planoAlocacoes.alocar?.some(item => item.afastado)"
            dense
            rounded
            class="bg-amber-1 text-amber-10 q-mb-sm"
          >
            <template #avatar>
              <q-icon name="warning" color="amber-10" />
            </template>
            Ao aplicar, será retirado o status de fora de operação de:
            {{ planoAlocacoes.alocar.filter(item => item.afastado).map(item => item.nome).join(', ') }}.
          </q-banner>

          <div v-if="conflitosPendentes.length" class="q-mb-sm">
            <div class="text-subtitle2 text-orange-9 q-mb-xs">
              Colaborador já alocado em outra equipe — confirme a transferência
            </div>
            <q-markup-table flat dense bordered separator="horizontal" class="tabela-detalhe">
              <thead>
                <tr>
                  <th class="text-left col-ordenavel" @click="ordenarConflitosAlocacoes('chapa')">
                    Chapa
                    <q-icon
                      v-if="ordenacaoConflitosAlocacoes.coluna === 'chapa'"
                      :name="ordenacaoConflitosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarConflitosAlocacoes('nome')">
                    Nome
                    <q-icon
                      v-if="ordenacaoConflitosAlocacoes.coluna === 'nome'"
                      :name="ordenacaoConflitosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarConflitosAlocacoes('equipe_atual')">
                    Equipe atual
                    <q-icon
                      v-if="ordenacaoConflitosAlocacoes.coluna === 'equipe_atual'"
                      :name="ordenacaoConflitosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left">Confirmar</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in conflitosPendentesOrdenados" :key="item.chapa">
                  <td>{{ item.chapa }}</td>
                  <td>{{ item.nome }}</td>
                  <td>
                    {{ item.alocacao_atual?.equipe || '?' }}
                    <span v-if="item.alocacao_atual?.tipo_equipe">
                      , {{ item.alocacao_atual.tipo_equipe }}
                    </span>
                  </td>
                  <td>
                    <q-checkbox
                      :model-value="conflitosConfirmados.has(item.chapa)"
                      @update:model-value="alternarConflito(item.chapa)"
                    />
                  </td>
                </tr>
              </tbody>
            </q-markup-table>
          </div>

          <q-btn
            color="positive"
            label="Aplicar mudanças"
            :disable="
              !!planoAlocacoes.erros?.length ||
              conflitosPendentes.some(item => !conflitosConfirmados.has(item.chapa))
            "
            :loading="aplicandoPlanilha"
            @click="aplicarPlanilhaAlocacoes"
          />
        </div>
      </q-card-section>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import { criarOrdenacaoTabela, ordenarLista } from '../../utils/ordenacaoTabela'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  carregarDados,
  erro
} = props.tela

// Alocação em massa por planilha
const dialogPlanilhaAlocacoes = ref(false)

const arquivoPlanilhaAlocacoes = ref(null)

const analisandoPlanilha = ref(false)

const aplicandoPlanilha = ref(false)

const planoAlocacoes = ref(null)

const conflitosConfirmados = ref(new Set())

const conflitosPendentes = computed(() =>
  (planoAlocacoes.value?.alocar || []).filter(item => item.conflito)
)

// o diálogo só alarga quando a prévia traz tabela para conferir
const temDetalhe = computed(() =>
  Boolean(planoAlocacoes.value?.erros?.length || conflitosPendentes.value.length)
)

// ------------------------------------------------------------
// Ordenação das tabelas de "Alocação em massa" (clique no cabeçalho)
// ------------------------------------------------------------

const {
  estado: ordenacaoErrosAlocacoes,
  ordenarPor: ordenarErrosAlocacoes,
  resetar: resetarOrdenacaoErrosAlocacoes
} = criarOrdenacaoTabela()

const {
  estado: ordenacaoConflitosAlocacoes,
  ordenarPor: ordenarConflitosAlocacoes,
  resetar: resetarOrdenacaoConflitosAlocacoes
} = criarOrdenacaoTabela()

function resetarOrdenacaoAlocacoes() {
  resetarOrdenacaoErrosAlocacoes()
  resetarOrdenacaoConflitosAlocacoes()
}

const errosAlocacoesOrdenados = computed(() => {
  const extratores = {
    linha: item => item.linha,
    equipe: item => item.equipe,
    erro: item => item.erro
  }
  const extrair = extratores[ordenacaoErrosAlocacoes.coluna]
  const lista = planoAlocacoes.value?.erros || []
  return extrair ? ordenarLista(lista, extrair, ordenacaoErrosAlocacoes) : lista
})

const conflitosPendentesOrdenados = computed(() => {
  const extratores = {
    chapa: item => item.chapa,
    nome: item => item.nome,
    equipe_atual: item => item.alocacao_atual?.equipe
  }
  const extrair = extratores[ordenacaoConflitosAlocacoes.coluna]
  return extrair
    ? ordenarLista(conflitosPendentes.value, extrair, ordenacaoConflitosAlocacoes)
    : conflitosPendentes.value
})

// ============================================================
// ALOCAÇÃO EM MASSA POR PLANILHA
// ============================================================

function abrirPlanilhaAlocacoes() {
  arquivoPlanilhaAlocacoes.value = null
  planoAlocacoes.value = null
  conflitosConfirmados.value = new Set()
  dialogPlanilhaAlocacoes.value = true
}

function baixarPlanilhaAlocacoes() {
  window.location.href = '/api/alocacoes/planilha'
}

function alternarConflito(chapa) {
  const novo = new Set(conflitosConfirmados.value)
  if (novo.has(chapa)) {
    novo.delete(chapa)
  } else {
    novo.add(chapa)
  }
  conflitosConfirmados.value = novo
}

async function enviarPreviaAlocacoes() {
  if (!arquivoPlanilhaAlocacoes.value) {
    return
  }

  analisandoPlanilha.value = true
  erro.value = ''

  try {
    const formData = new FormData()
    formData.append('arquivo', arquivoPlanilhaAlocacoes.value)

    const resposta = await fetch('/api/alocacoes/planilha/previa', {
      method: 'POST',
      body: formData
    })

    const dados = await resposta.json()

    if (!resposta.ok || (dados.erro && !dados.alocar)) {
      throw new Error(dados.erro || 'Erro ao analisar a planilha.')
    }

    planoAlocacoes.value = dados
    conflitosConfirmados.value = new Set()
    resetarOrdenacaoAlocacoes()
  } catch (e) {
    erro.value = e.message || 'Erro ao analisar a planilha.'
  } finally {
    analisandoPlanilha.value = false
  }
}

async function aplicarPlanilhaAlocacoes() {
  if (!arquivoPlanilhaAlocacoes.value || !planoAlocacoes.value) {
    return
  }

  aplicandoPlanilha.value = true
  erro.value = ''

  try {
    const formData = new FormData()
    formData.append('arquivo', arquivoPlanilhaAlocacoes.value)
    for (const chapa of conflitosConfirmados.value) {
      formData.append('confirmar_conflitos', chapa)
    }

    const resposta = await fetch('/api/alocacoes/planilha/aplicar', {
      method: 'POST',
      body: formData
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      planoAlocacoes.value = dados.plano || planoAlocacoes.value
      throw new Error(dados.erro || 'Erro ao aplicar a planilha.')
    }

    dialogPlanilhaAlocacoes.value = false
    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao aplicar a planilha.'
  } finally {
    aplicandoPlanilha.value = false
  }
}

defineExpose({ abrirPlanilhaAlocacoes })
</script>

<style scoped src="../../css/paginas/banco-dados.css"></style>
