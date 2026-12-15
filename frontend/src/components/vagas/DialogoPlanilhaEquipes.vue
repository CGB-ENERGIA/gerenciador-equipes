<!-- Enviar a planilha de equipes e conferir a prévia. -->
<template>
  <q-dialog v-model="dialogEnvioPlanilha">
    <q-card style="width: 460px; max-width: 92vw">
      <q-card-section>
        <div class="text-h6">Enviar planilha preenchida</div>
        <div class="text-caption text-grey-7">
          Use a planilha baixada aqui. Na coluna AÇÃO, escreva <strong>criar</strong>,
          <strong>editar</strong> ou <strong>excluir</strong>; linha sem ação é ignorada.
          Nada é gravado antes de você conferir.
        </div>
      </q-card-section>

      <q-card-section class="q-pt-none">
        <q-file
          v-model="arquivoPlanilha"
          outlined
          dense
          clearable
          accept=".xlsx"
          label="Planilha (.xlsx)"
        >
        </q-file>
      </q-card-section>

      <q-card-actions align="right">
        <q-btn v-close-popup flat no-caps color="grey-8" label="Cancelar" />
        <q-btn
          unelevated
          no-caps
          color="primary"
          label="Conferir mudanças"
          :disable="!arquivoPlanilha"
          :loading="analisandoPlanilha"
          @click="analisarPlanilha"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>

  <q-dialog v-model="dialogPlanilha">
    <q-card style="min-width: 560px; max-width: 90vw">
      <q-card-section>
        <div class="text-h6"> Conferir mudanças </div>
        <div class="text-caption text-grey-7">
          Nada foi gravado ainda. Confira e confirme.
        </div>
      </q-card-section>

      <q-separator />

      <q-card-section style="max-height: 60vh" class="scroll">
        <div v-if="planoPlanilha" class="q-gutter-md">
          <div class="row q-gutter-sm">
            <q-chip
              :color="planoPlanilha.criar.length ? 'positive' : 'grey-5'"
              text-color="white"
            >
              {{ planoPlanilha.criar.length }} a criar
            </q-chip>
            <q-chip
              :color="planoPlanilha.editar.length ? 'primary' : 'grey-5'"
              text-color="white"
            >
              {{ planoPlanilha.editar.length }} a editar
            </q-chip>
            <q-chip
              :color="planoPlanilha.excluir.length ? 'negative' : 'grey-5'"
              text-color="white"
            >
              {{ planoPlanilha.excluir.length }} a excluir
            </q-chip>
            <q-chip
              :color="planoPlanilha.erros.length ? 'negative' : 'grey-5'"
              text-color="white"
            >
              {{ planoPlanilha.erros.length }} com erro
            </q-chip>
            <q-chip color="grey-6" text-color="white">
              {{ planoPlanilha.ignoradas }} sem alteração
            </q-chip>
          </div>

          <q-banner
            v-if="planoPlanilha.erros.length"
            class="bg-red-1 text-negative"
            rounded
          >
            Corrija as linhas com erro antes de aplicar. Nada será gravado
            enquanto houver erro.
          </q-banner>

          <div v-if="planoPlanilha.erros.length">
            <div class="text-subtitle2 text-negative q-mb-xs"> Erros </div>
            <q-markup-table flat dense bordered separator="horizontal" class="tabela-detalhe">
              <thead>
                <tr>
                  <th class="text-left col-ordenavel" @click="ordenarErrosPlanilha('linha')">
                    Linha
                    <q-icon
                      v-if="ordenacaoErrosPlanilha.coluna === 'linha'"
                      :name="ordenacaoErrosPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarErrosPlanilha('equipe')">
                    Equipe
                    <q-icon
                      v-if="ordenacaoErrosPlanilha.coluna === 'equipe'"
                      :name="ordenacaoErrosPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarErrosPlanilha('erro')">
                    Erro
                    <q-icon
                      v-if="ordenacaoErrosPlanilha.coluna === 'erro'"
                      :name="ordenacaoErrosPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="e in errosPlanilhaOrdenados" :key="'e' + e.linha">
                  <td>{{ e.linha }}</td>
                  <td>{{ e.equipe }}</td>
                  <td class="text-negative">{{ e.erro }}</td>
                </tr>
              </tbody>
            </q-markup-table>
          </div>

          <div v-if="planoPlanilha.criar.length">
            <div class="text-subtitle2 q-mb-xs"> Criar </div>
            <q-markup-table flat dense bordered separator="horizontal" class="tabela-detalhe">
              <thead>
                <tr>
                  <th class="text-left col-ordenavel" @click="ordenarCriarPlanilha('linha')">
                    Linha
                    <q-icon
                      v-if="ordenacaoCriarPlanilha.coluna === 'linha'"
                      :name="ordenacaoCriarPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarCriarPlanilha('equipe')">
                    Equipe
                    <q-icon
                      v-if="ordenacaoCriarPlanilha.coluna === 'equipe'"
                      :name="ordenacaoCriarPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarCriarPlanilha('total')">
                    Vagas
                    <q-icon
                      v-if="ordenacaoCriarPlanilha.coluna === 'total'"
                      :name="ordenacaoCriarPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left">Detalhe</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="i in criarPlanilhaOrdenados" :key="'c' + i.linha">
                  <td>{{ i.linha }}</td>
                  <td>
                    {{ i.equipe }}
                    <q-badge
                      v-if="i.era_edicao"
                      color="orange"
                      text-color="white"
                      class="q-ml-sm"
                    >
                      equipe nova
                    </q-badge>
                    <div v-if="i.era_edicao" class="text-caption text-orange-9">
                      Estava como "editar", mas essa equipe ainda não existe.
                    </div>
                  </td>
                  <td>{{ i.total }}</td>
                  <td>
                    {{
                      Object.entries(i.vagas)
                        .map(([f, q]) => q + ' ' + f)
                        .join(', ')
                    }}
                  </td>
                </tr>
              </tbody>
            </q-markup-table>
          </div>

          <div v-if="planoPlanilha.editar.length">
            <div class="text-subtitle2 q-mb-xs"> Editar </div>
            <q-markup-table flat dense bordered separator="horizontal" class="tabela-detalhe">
              <thead>
                <tr>
                  <th class="text-left col-ordenavel" @click="ordenarEditarPlanilha('linha')">
                    Linha
                    <q-icon
                      v-if="ordenacaoEditarPlanilha.coluna === 'linha'"
                      :name="ordenacaoEditarPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarEditarPlanilha('equipe')">
                    Equipe
                    <q-icon
                      v-if="ordenacaoEditarPlanilha.coluna === 'equipe'"
                      :name="ordenacaoEditarPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left">Resumo</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="i in editarPlanilhaOrdenados" :key="'ed' + i.linha">
                  <td>{{ i.linha }}</td>
                  <td>{{ i.equipe }}</td>
                  <td>{{ i.resumo }}</td>
                </tr>
              </tbody>
            </q-markup-table>
          </div>

          <div v-if="planoPlanilha.excluir.length">
            <div class="text-subtitle2 text-negative q-mb-xs"> Excluir </div>
            <q-markup-table flat dense bordered separator="horizontal" class="tabela-detalhe">
              <thead>
                <tr>
                  <th class="text-left col-ordenavel" @click="ordenarExcluirPlanilha('linha')">
                    Linha
                    <q-icon
                      v-if="ordenacaoExcluirPlanilha.coluna === 'linha'"
                      :name="ordenacaoExcluirPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarExcluirPlanilha('equipe')">
                    Equipe
                    <q-icon
                      v-if="ordenacaoExcluirPlanilha.coluna === 'equipe'"
                      :name="ordenacaoExcluirPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                  <th class="text-left col-ordenavel" @click="ordenarExcluirPlanilha('vagas')">
                    Vagas perdidas
                    <q-icon
                      v-if="ordenacaoExcluirPlanilha.coluna === 'vagas'"
                      :name="ordenacaoExcluirPlanilha.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                      size="14px"
                      class="q-ml-xs"
                    />
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="i in excluirPlanilhaOrdenados" :key="'x' + i.linha">
                  <td>{{ i.linha }}</td>
                  <td>{{ i.equipe }}</td>
                  <td>{{ i.vagas }}</td>
                </tr>
              </tbody>
            </q-markup-table>
          </div>
        </div>
      </q-card-section>

      <q-separator />

      <q-card-actions align="right">
        <q-btn v-close-popup flat label="Cancelar" color="grey-7" />

        <q-btn
          color="primary"
          label="Aplicar"
          :disable="!podeAplicarPlanilha"
          :loading="aplicandoPlanilha"
          @click="aplicarPlanilha"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import { criarOrdenacaoTabela, ordenarLista } from '../../utils/ordenacaoTabela'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  carregarEquipes,
  dialogEnvioPlanilha,
  erro,
  preencherPainel,
  sucesso
} = props.tela

const arquivoPlanilha = ref(null)

const planoPlanilha = ref(null)

const dialogPlanilha = ref(false)

const analisandoPlanilha = ref(false)

const aplicandoPlanilha = ref(false)

// ------------------------------------------------------------
// Ordenação das tabelas de "Conferir mudanças" (clique no cabeçalho)
// ------------------------------------------------------------

const {
  estado: ordenacaoErrosPlanilha,
  ordenarPor: ordenarErrosPlanilha,
  resetar: resetarOrdenacaoErrosPlanilha
} = criarOrdenacaoTabela()

const {
  estado: ordenacaoCriarPlanilha,
  ordenarPor: ordenarCriarPlanilha,
  resetar: resetarOrdenacaoCriarPlanilha
} = criarOrdenacaoTabela()

const {
  estado: ordenacaoEditarPlanilha,
  ordenarPor: ordenarEditarPlanilha,
  resetar: resetarOrdenacaoEditarPlanilha
} = criarOrdenacaoTabela()

const {
  estado: ordenacaoExcluirPlanilha,
  ordenarPor: ordenarExcluirPlanilha,
  resetar: resetarOrdenacaoExcluirPlanilha
} = criarOrdenacaoTabela()

function resetarOrdenacaoPlanilha() {
  resetarOrdenacaoErrosPlanilha()
  resetarOrdenacaoCriarPlanilha()
  resetarOrdenacaoEditarPlanilha()
  resetarOrdenacaoExcluirPlanilha()
}

const errosPlanilhaOrdenados = computed(() => {
  const extratores = { linha: e => e.linha, equipe: e => e.equipe, erro: e => e.erro }
  const extrair = extratores[ordenacaoErrosPlanilha.coluna]
  const lista = planoPlanilha.value?.erros || []
  return extrair ? ordenarLista(lista, extrair, ordenacaoErrosPlanilha) : lista
})

const criarPlanilhaOrdenados = computed(() => {
  const extratores = { linha: i => i.linha, equipe: i => i.equipe, total: i => i.total }
  const extrair = extratores[ordenacaoCriarPlanilha.coluna]
  const lista = planoPlanilha.value?.criar || []
  return extrair ? ordenarLista(lista, extrair, ordenacaoCriarPlanilha) : lista
})

const editarPlanilhaOrdenados = computed(() => {
  const extratores = { linha: i => i.linha, equipe: i => i.equipe }
  const extrair = extratores[ordenacaoEditarPlanilha.coluna]
  const lista = planoPlanilha.value?.editar || []
  return extrair ? ordenarLista(lista, extrair, ordenacaoEditarPlanilha) : lista
})

const excluirPlanilhaOrdenados = computed(() => {
  const extratores = { linha: i => i.linha, equipe: i => i.equipe, vagas: i => i.vagas }
  const extrair = extratores[ordenacaoExcluirPlanilha.coluna]
  const lista = planoPlanilha.value?.excluir || []
  return extrair ? ordenarLista(lista, extrair, ordenacaoExcluirPlanilha) : lista
})

const podeAplicarPlanilha = computed(() => {
  const plano = planoPlanilha.value
  if (!plano || plano.erros.length) {
    return false
  }
  return Boolean(plano.criar.length || plano.editar.length || plano.excluir.length)
})

async function enviarPlanilha(rota) {
  const corpo = new FormData()
  corpo.append('arquivo', arquivoPlanilha.value)
  const resposta = await fetch(rota, { method: 'POST', body: corpo })
  const dados = await resposta.json()
  return { ok: resposta.ok, dados }
}

async function analisarPlanilha() {
  if (!arquivoPlanilha.value) {
    return
  }

  erro.value = ''
  sucesso.value = ''
  analisandoPlanilha.value = true

  try {
    const { ok, dados } = await enviarPlanilha('/api/equipes/planilha/previa')
    if (!ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao analisar a planilha.')
    }
    planoPlanilha.value = dados
    resetarOrdenacaoPlanilha()
    dialogEnvioPlanilha.value = false
    dialogPlanilha.value = true
  } catch (e) {
    erro.value = e.message || 'Erro ao analisar a planilha.'
    dialogEnvioPlanilha.value = false
  } finally {
    analisandoPlanilha.value = false
  }
}

async function aplicarPlanilha() {
  erro.value = ''
  sucesso.value = ''
  aplicandoPlanilha.value = true

  try {
    const { ok, dados } = await enviarPlanilha('/api/equipes/planilha/aplicar')
    if (!ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao aplicar a planilha.')
    }
    sucesso.value =
      `Planilha aplicada: ${dados.criadas} equipe(s) criada(s), ` +
      `${dados.editadas} editada(s), ${dados.excluidas} excluída(s).`
    dialogPlanilha.value = false
    planoPlanilha.value = null
    arquivoPlanilha.value = null
    preencherPainel(null, {})
    await carregarEquipes()
  } catch (e) {
    erro.value = e.message || 'Erro ao aplicar a planilha.'
  } finally {
    aplicandoPlanilha.value = false
  }
}
</script>

<style scoped src="../../css/paginas/cadastro-vagas.css"></style>
