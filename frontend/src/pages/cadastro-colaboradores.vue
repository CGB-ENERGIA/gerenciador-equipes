<template>
  <q-layout view="hHh Lpr lFf">
    <MarcaDaguaFundo />

    <CabecalhoApp
      titulo="Cadastro de Colaboradores"
      :carregando="carregando"
      @atualizar="carregarColaboradores"
    />

    <q-page-container>
      <q-page class="q-pa-md">
        <div class="q-mb-md">
          <div class="text-h5"> Cadastro de Colaboradores </div>

          <div class="text-subtitle2 text-grey-7">
            Inclua, edite ou remova colaboradores um a um, ou atualize o
            cadastro inteiro por planilha. Exclusivo do Administrador.
          </div>
        </div>

        <q-banner v-if="erro" class="bg-red-1 text-negative q-mb-md" rounded>
          {{ erro }}
        </q-banner>

        <q-banner v-if="sucesso" class="bg-green-1 text-positive q-mb-md" rounded>
          {{ sucesso }}
        </q-banner>

        <!-- ================================================== -->
        <!-- IMPORTAÇÃO POR PLANILHA -->
        <!-- ================================================== -->

        <ImportacaoColaboradores class="q-mb-md" @importado="carregarColaboradores" />

        <!-- ================================================== -->
        <!-- LISTA DE COLABORADORES -->
        <!-- ================================================== -->

        <q-card bordered>
          <q-card-section>
            <div class="row items-center q-col-gutter-sm">
              <div class="col-12 col-md-auto">
                <div class="text-h6"> Colaboradores ({{ colaboradoresFiltrados.length }}) </div>
              </div>

              <div class="col-12 col-md">
                <q-input
                  v-model="filtro"
                  outlined
                  dense
                  clearable
                  placeholder="Nome, chapa, função, seção... (várias chapas separadas por espaço ou vírgula)"
                >
                  <template #prepend>
                    <q-icon name="search" />
                  </template>
                </q-input>

                <div
                  v-if="chapasNaoEncontradas.length"
                  class="text-caption text-negative q-mt-xs"
                >
                  Chapa(s) não encontrada(s): {{ chapasNaoEncontradas.join(', ') }}
                </div>
              </div>

              <div class="col-auto">
                <q-btn-toggle
                  v-model="filtroTipoFuncao"
                  dense
                  no-caps
                  toggle-color="primary"
                  :options="[
                    { label: 'Todos', value: '' },
                    { label: 'Diretos', value: 'DIRETO' },
                    { label: 'Indiretos', value: 'INDIRETO' }
                  ]"
                />
              </div>

              <div class="col-12 col-md-auto">
                <q-btn
                  color="primary"
                  label="Novo colaborador"
                  @click="abrirNovo"
                />
              </div>
            </div>
          </q-card-section>

          <q-separator />

          <!--
            Aparece quando há alguém marcado. A caixa do cabeçalho da tabela
            marca só a página aberta; "Selecionar todos" marca tudo o que o
            filtro está mostrando.
          -->
          <q-banner v-if="selecionados.length" dense class="bg-blue-1 barra-selecao">
            <span class="text-weight-medium">{{ selecionados.length }} selecionado(s)</span>

            <template #action>
              <q-btn
                v-if="selecionados.length < colaboradoresFiltrados.length"
                flat
                dense
                no-caps
                color="primary"
                :label="`Selecionar todos (${colaboradoresFiltrados.length})`"
                @click="selecionarTodosFiltrados"
              />
              <q-btn
                flat
                dense
                no-caps
                color="primary"
                label="Editar em massa"
                @click="abrirEdicaoMassa"
              />
              <q-btn
                flat
                dense
                no-caps
                color="negative"
                label="Excluir selecionados"
                @click="removerSelecionados"
              />
              <q-btn flat dense no-caps label="Limpar seleção" @click="selecionados = []" />
            </template>
          </q-banner>

          <q-table
            flat
            dense
            :rows="colaboradoresFiltrados"
            :columns="colunas"
            row-key="chapa"
            selection="multiple"
            v-model:selected="selecionados"
            :loading="carregando"
            v-model:pagination="paginacao"
            :rows-per-page-options="[25, 50, 100]"
            no-data-label="Nenhum colaborador encontrado"
            rows-per-page-label="Linhas por página"
          >
            <template #body-cell-status="props">
              <q-td :props="props">
                <q-badge v-if="props.row.afastado" color="amber-8" label="Afastado" />
                <q-badge v-else-if="estaAlocado(props.row)" color="positive" label="Alocado" />
                <q-badge v-else color="grey-6" label="Livre" />
              </q-td>
            </template>

            <template #body-cell-acoes="props">
              <q-td :props="props" auto-width>
                <q-btn
                  flat
                  dense
                  round
                  color="primary"
                  icon="edit"
                  @click="abrirEdicao(props.row)"
                >
                  <q-tooltip>Editar</q-tooltip>
                </q-btn>

                <q-btn
                  flat
                  dense
                  round
                  color="negative"
                  icon="delete"
                  @click="remover(props.row)"
                >
                  <q-tooltip>Remover</q-tooltip>
                </q-btn>
              </q-td>
            </template>
          </q-table>
        </q-card>

        <!-- ================================================== -->
        <!-- FORMULÁRIO -->
        <!-- ================================================== -->

        <q-dialog v-model="dialogAberto">
          <q-card class="cartao-formulario">
            <q-card-section class="row items-center q-py-sm">
              <div class="text-h6">
                {{ editando ? 'Editar colaborador' : 'Novo colaborador' }}
              </div>
              <q-space />
              <q-btn v-close-popup flat round dense icon="close" />
            </q-card-section>

            <q-separator />

            <q-card-section class="corpo-formulario q-gutter-md">
              <q-banner v-if="erroFormulario" class="bg-red-1 text-negative" rounded dense>
                {{ erroFormulario }}
              </q-banner>

              <q-input v-model="formulario.chapa" outlined dense label="Chapa *" />

              <q-input v-model="formulario.nome" outlined dense label="Nome *" />

              <q-input v-model="formulario.funcao" outlined dense label="Função" />

              <div>
                <div class="text-caption text-grey-7 q-mb-xs">Tipo de função *</div>
                <q-btn-toggle
                  v-model="formulario.tipo_funcao"
                  dense
                  no-caps
                  toggle-color="primary"
                  :options="[
                    { label: 'Direto', value: 'DIRETO' },
                    { label: 'Indireto', value: 'INDIRETO' }
                  ]"
                />
              </div>

              <q-input v-model="formulario.secao" outlined dense label="Seção" />

              <q-input v-model="formulario.situacao" outlined dense label="Situação" />

              <q-input
                v-model="formulario.admissao"
                outlined
                dense
                type="date"
                stack-label
                label="Admissão"
              />

              <q-input
                v-model="formulario.data_limite_ferias"
                outlined
                dense
                type="date"
                stack-label
                label="Data Limite Férias"
              />

              <div>
                <div class="row items-center q-mb-xs">
                  <div class="text-caption text-grey-7">Rateios *</div>
                  <q-space />
                  <q-btn
                    flat
                    dense
                    no-caps
                    size="sm"
                    color="primary"
                    label="Adicionar rateio"
                    @click="formulario.rateios.push({ rateio: '', grpccusto: '' })"
                  />
                </div>

                <div v-if="!formulario.rateios.length" class="text-caption text-negative">
                  Informe ao menos um rateio.
                </div>

                <div
                  v-for="(item, indice) in formulario.rateios"
                  :key="indice"
                  class="row q-col-gutter-sm items-center q-mb-xs"
                >
                  <div class="col">
                    <q-input v-model="item.rateio" outlined dense label="Rateio" />
                  </div>

                  <div class="col">
                    <q-input v-model="item.grpccusto" outlined dense label="Grupo de custo" />
                  </div>

                  <div class="col-auto">
                    <q-btn
                      flat
                      dense
                      round
                      color="negative"
                      icon="close"
                      @click="formulario.rateios.splice(indice, 1)"
                    />
                  </div>
                </div>

                <div class="text-caption text-grey-6 q-mt-xs">
                  Ao salvar, os rateios acima substituem os que o colaborador
                  tinha, e a seção tratada e o tipo de ccusto são recalculados.
                </div>
              </div>
            </q-card-section>

            <q-separator />

            <q-card-actions align="right" class="q-py-sm">
              <q-btn v-close-popup flat dense label="Cancelar" />

              <q-btn
                dense
                color="primary"
                :label="editando ? 'Salvar' : 'Cadastrar'"
                :loading="salvando"
                @click="salvar"
              />
            </q-card-actions>
          </q-card>
        </q-dialog>

        <!-- ================================================== -->
        <!-- EDIÇÃO EM MASSA -->
        <!-- ================================================== -->

        <q-dialog v-model="dialogMassa">
          <q-card class="cartao-formulario">
            <q-card-section class="row items-center q-py-sm">
              <div class="text-h6">Editar {{ selecionados.length }} colaborador(es)</div>
              <q-space />
              <q-btn v-close-popup flat round dense icon="close" />
            </q-card-section>

            <q-separator />

            <q-card-section class="corpo-formulario q-gutter-md">
              <q-banner dense class="bg-blue-1" rounded>
                Só o que você preencher é alterado nos selecionados. Campo em
                branco = mantém o que cada um já tem.
              </q-banner>

              <q-banner v-if="erroMassa" class="bg-red-1 text-negative" rounded dense>
                {{ erroMassa }}
              </q-banner>

              <div>
                <div class="text-caption text-grey-7 q-mb-xs">Tipo de função</div>
                <q-btn-toggle
                  v-model="massa.tipo_funcao"
                  dense
                  no-caps
                  toggle-color="primary"
                  :options="[
                    { label: 'Não alterar', value: '' },
                    { label: 'Direto', value: 'DIRETO' },
                    { label: 'Indireto', value: 'INDIRETO' }
                  ]"
                />
              </div>

              <q-input v-model="massa.funcao" outlined dense label="Função" />

              <q-input v-model="massa.secao" outlined dense label="Seção" />

              <q-input v-model="massa.situacao" outlined dense label="Situação" />

              <q-input
                v-model="massa.admissao"
                outlined
                dense
                type="date"
                stack-label
                label="Admissão"
              />

              <div>
                <q-checkbox
                  v-model="massa.substituirRateios"
                  dense
                  label="Substituir os rateios dos selecionados"
                />

                <template v-if="massa.substituirRateios">
                  <div
                    v-for="(item, indice) in massa.rateios"
                    :key="indice"
                    class="row q-col-gutter-sm items-center q-mt-xs"
                  >
                    <div class="col">
                      <q-input v-model="item.rateio" outlined dense label="Rateio" />
                    </div>

                    <div class="col">
                      <q-input v-model="item.grpccusto" outlined dense label="Grupo de custo" />
                    </div>

                    <div class="col-auto">
                      <q-btn
                        flat
                        dense
                        round
                        color="negative"
                        icon="close"
                        :disable="massa.rateios.length === 1"
                        @click="massa.rateios.splice(indice, 1)"
                      />
                    </div>
                  </div>

                  <q-btn
                    flat
                    dense
                    no-caps
                    size="sm"
                    color="primary"
                    label="Adicionar rateio"
                    class="q-mt-xs"
                    @click="massa.rateios.push({ rateio: '', grpccusto: '' })"
                  />
                </template>
              </div>
            </q-card-section>

            <q-separator />

            <q-card-actions align="right" class="q-py-sm">
              <q-btn v-close-popup flat dense label="Cancelar" />

              <q-btn
                dense
                color="primary"
                label="Aplicar aos selecionados"
                :loading="salvandoMassa"
                @click="aplicarEdicaoMassa"
              />
            </q-card-actions>
          </q-card>
        </q-dialog>
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'

import CabecalhoApp from '../components/CabecalhoApp.vue'
import ImportacaoColaboradores from '../components/ImportacaoColaboradores.vue'
import MarcaDaguaFundo from '../components/MarcaDaguaFundo.vue'
import { PODE_GERENCIAR_COLABORADORES } from '../composables/useSessao'
import { useConfirmacao } from '../composables/useConfirmacao'

definePage({ meta: { permissao: PODE_GERENCIAR_COLABORADORES } })

const { confirmar } = useConfirmacao()

const colaboradores = ref([])
const carregando = ref(false)
const erro = ref('')
const sucesso = ref('')

const filtro = ref('')
const filtroTipoFuncao = ref('')
const paginacao = ref({ page: 1, rowsPerPage: 25 })
const selecionados = ref([])

function limparAvisos() {
  erro.value = ''
  sucesso.value = ''
}

// ------------------------------------------------------------
// Lista
// ------------------------------------------------------------

function dataBr(iso) {
  if (!iso) {
    return '—'
  }

  const [ano, mes, dia] = iso.split('-')
  return `${dia}/${mes}/${ano}`
}


// Alocado = ocupa vaga numa equipe OU, sendo indireto, está num setor da
// página Indiretos ou é responsável por alguém lá (mesma regra do Banco de Dados).
function estaAlocado(colaborador) {
  return (
    Boolean(colaborador.alocado) ||
    (colaborador.tipo_funcao === 'INDIRETO' &&
      (Boolean(colaborador.setor_indireto) || Boolean(colaborador.lidera_indiretos)))
  )
}

const colunas = [
  { name: 'chapa', label: 'CHAPA', field: 'chapa', align: 'left', sortable: true },
  { name: 'nome', label: 'NOME', field: 'nome', align: 'left', sortable: true },
  {
    name: 'funcao',
    label: 'FUNÇÃO',
    field: 'funcao',
    align: 'left',
    sortable: true,
    format: valor => valor || '—'
  },
  {
    name: 'tipo_funcao',
    label: 'TIPO',
    field: 'tipo_funcao',
    align: 'left',
    sortable: true
  },
  {
    name: 'secao',
    label: 'SEÇÃO',
    field: row => row.secao_tratada || row.secao,
    align: 'left',
    sortable: true,
    format: valor => valor || '—'
  },
  {
    name: 'situacao',
    label: 'SITUAÇÃO',
    field: 'situacao',
    align: 'left',
    sortable: true,
    format: valor => valor || '—'
  },
  {
    name: 'admissao',
    label: 'ADMISSÃO',
    field: 'admissao',
    align: 'left',
    sortable: true,
    format: dataBr
  },
  {
    name: 'data_limite_ferias',
    label: 'DATA LIMITE FÉRIAS',
    field: 'data_limite_ferias',
    align: 'left',
    sortable: true,
    format: dataBr
  },
  {
    name: 'rateios',
    label: 'RATEIOS',
    field: row => row.rateios.map(item => item.rateio).join(' / '),
    align: 'left',
    format: valor => valor || '—'
  },
  { name: 'status', label: 'STATUS', field: 'alocado', align: 'center' },
  { name: 'acoes', label: '', field: 'chapa', align: 'right' }
]

function semAcento(texto) {
  return String(texto || '')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
}

// Várias chapas de uma vez: se tudo o que foi digitado são números separados
// por espaço, vírgula, ponto e vírgula ou quebra de linha (ex.: colar uma
// coluna do Excel), cada número é uma chapa e a lista mostra só essas.
// Qualquer outro texto continua sendo uma busca livre — e, com vírgula ou
// ponto e vírgula, cada trecho vira um termo (basta bater em um deles).
const chapasDigitadas = computed(() => {
  const pedacos = filtro.value
    ? filtro.value.split(/[\s,;]+/).filter(Boolean)
    : []

  return pedacos.length > 1 && pedacos.every(pedaco => /^\d+$/.test(pedaco))
    ? [...new Set(pedacos)]
    : []
})

const chapasNaoEncontradas = computed(() => {
  const existentes = new Set(colaboradores.value.map(item => item.chapa))
  return chapasDigitadas.value.filter(chapa => !existentes.has(chapa))
})

const termosDeBusca = computed(() => {
  if (chapasDigitadas.value.length) {
    return []
  }

  return (filtro.value || '')
    .split(/[,;]+/)
    .map(termo => semAcento(termo).trim())
    .filter(Boolean)
})

const colaboradoresFiltrados = computed(() => {
  const chapas = new Set(chapasDigitadas.value)
  const termos = termosDeBusca.value

  return colaboradores.value.filter(colaborador => {
    if (filtroTipoFuncao.value && colaborador.tipo_funcao !== filtroTipoFuncao.value) {
      return false
    }

    if (chapas.size) {
      return chapas.has(colaborador.chapa)
    }

    if (!termos.length) {
      return true
    }

    const texto = semAcento(
      [
        colaborador.chapa,
        colaborador.nome,
        colaborador.funcao,
        colaborador.secao,
        colaborador.secao_tratada,
        colaborador.situacao,
        colaborador.rateios.map(item => item.rateio).join(' ')
      ].join(' ')
    )

    return termos.some(termo => texto.includes(termo))
  })
})

async function carregarColaboradores() {
  carregando.value = true
  erro.value = ''

  try {
    const resposta = await fetch('/api/colaboradores/cadastro')
    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao carregar os colaboradores.')
    }

    colaboradores.value = dados

    // a lista foi refeita: mantém marcados só quem ainda existe
    const chapasMarcadas = new Set(selecionados.value.map(item => item.chapa))
    selecionados.value = dados.filter(item => chapasMarcadas.has(item.chapa))
  } catch (e) {
    erro.value = e.message || 'Erro ao carregar os colaboradores.'
  } finally {
    carregando.value = false
  }
}

// ------------------------------------------------------------
// Formulário (novo / editar)
// ------------------------------------------------------------

const dialogAberto = ref(false)
const editando = ref(false)
const chapaOriginal = ref('')
const salvando = ref(false)
const erroFormulario = ref('')

const formulario = reactive({
  chapa: '',
  nome: '',
  funcao: '',
  tipo_funcao: 'DIRETO',
  secao: '',
  situacao: '',
  admissao: '',
  data_limite_ferias: '',
  rateios: []
})

function preencher(colaborador) {
  formulario.chapa = colaborador?.chapa || ''
  formulario.nome = colaborador?.nome || ''
  formulario.funcao = colaborador?.funcao || ''
  formulario.tipo_funcao = colaborador?.tipo_funcao || 'DIRETO'
  formulario.secao = colaborador?.secao || ''
  formulario.situacao = colaborador?.situacao || ''
  formulario.admissao = colaborador?.admissao || ''
  formulario.data_limite_ferias = colaborador?.data_limite_ferias || ''
  formulario.rateios = colaborador?.rateios?.length
    ? colaborador.rateios.map(item => ({ ...item }))
    : [{ rateio: '', grpccusto: '' }]
}

function abrirNovo() {
  limparAvisos()
  erroFormulario.value = ''
  editando.value = false
  chapaOriginal.value = ''
  preencher(null)
  dialogAberto.value = true
}

function abrirEdicao(colaborador) {
  limparAvisos()
  erroFormulario.value = ''
  editando.value = true
  chapaOriginal.value = colaborador.chapa
  preencher(colaborador)
  dialogAberto.value = true
}

async function salvar() {
  erroFormulario.value = ''

  if (!formulario.rateios.some(item => item.rateio.trim())) {
    erroFormulario.value = 'RATEIO não informado. Informe ao menos um rateio.'
    return
  }

  salvando.value = true

  try {
    const corpo = {
      chapa: formulario.chapa.trim(),
      nome: formulario.nome.trim(),
      funcao: formulario.funcao.trim(),
      tipo_funcao: formulario.tipo_funcao,
      secao: formulario.secao.trim(),
      situacao: formulario.situacao.trim(),
      admissao: formulario.admissao,
      data_limite_ferias: formulario.data_limite_ferias,
      rateios: formulario.rateios
    }

    const resposta = await fetch(
      editando.value
        ? `/api/colaboradores/cadastro/${encodeURIComponent(chapaOriginal.value)}`
        : '/api/colaboradores/cadastro',
      {
        method: editando.value ? 'PUT' : 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(corpo)
      }
    )

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Não foi possível salvar o colaborador.')
    }

    dialogAberto.value = false
    sucesso.value = editando.value
      ? dados.mensagem || 'Colaborador atualizado.'
      : 'Colaborador cadastrado.'
    await carregarColaboradores()
  } catch (e) {
    erroFormulario.value = e.message || 'Não foi possível salvar o colaborador.'
  } finally {
    salvando.value = false
  }
}

// ------------------------------------------------------------
// Remover
// ------------------------------------------------------------

// O servidor é quem sabe quem responde a quem: responde 409 com as contagens,
// e só aqui a pessoa confirma que eles ficam sem chefe.
function confirmarDependentes(dados, titulo, textoConfirmar) {
  const partes = []
  if (dados.subordinados) {
    partes.push(`${dados.subordinados} pessoa(s) ficam sem responsável`)
  }
  if (dados.setores) {
    partes.push(`${dados.setores} ligação(ões) de setor saem do organograma geral`)
  }
  return confirmar(
    `Na página Indiretos, ${partes.join(' e ')}. Deseja continuar?`,
    { titulo, textoConfirmar }
  )
}

async function remover(colaborador, confirmarSubordinados = false) {
  limparAvisos()

  if (confirmarSubordinados) {
    return removerNoServidor(colaborador, true)
  }

  const mensagem = colaborador.alocado
    ? `${colaborador.nome} está alocado em uma equipe. Remover o colaborador também libera a vaga dele. Deseja continuar?`
    : `Deseja realmente remover ${colaborador.nome} (chapa ${colaborador.chapa})?`

  if (!(await confirmar(mensagem, { titulo: 'Remover colaborador', textoConfirmar: 'Remover' }))) {
    return
  }

  return removerNoServidor(colaborador, false)
}

async function removerNoServidor(colaborador, confirmarSubordinados) {
  const parametros = new URLSearchParams()
  if (colaborador.alocado) {
    parametros.set('desalocar', '1')
  }
  if (confirmarSubordinados) {
    parametros.set('confirmar_subordinados', '1')
  }

  try {
    const resposta = await fetch(
      `/api/colaboradores/cadastro/${encodeURIComponent(colaborador.chapa)}?${parametros}`,
      { method: 'DELETE' }
    )

    const dados = await resposta.json()

    if (resposta.status === 409 && (dados.subordinados || dados.setores)) {
      if (await confirmarDependentes(dados, 'Remover colaborador', 'Remover')) {
        await remover(colaborador, true)
      }
      return
    }

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Não foi possível remover o colaborador.')
    }

    sucesso.value = 'Colaborador removido.'
    await carregarColaboradores()
  } catch (e) {
    erro.value = e.message || 'Não foi possível remover o colaborador.'
  }
}

// ------------------------------------------------------------
// Seleção e ações em massa
// ------------------------------------------------------------

// quem some do filtro sai da seleção: excluir/editar nunca pode atingir uma
// linha que a pessoa não está vendo
watch(colaboradoresFiltrados, lista => {
  if (!selecionados.value.length) {
    return
  }

  const visiveis = new Set(lista.map(item => item.chapa))
  const mantidos = selecionados.value.filter(item => visiveis.has(item.chapa))

  if (mantidos.length !== selecionados.value.length) {
    selecionados.value = mantidos
  }
})

function selecionarTodosFiltrados() {
  selecionados.value = [...colaboradoresFiltrados.value]
}

const dialogMassa = ref(false)
const salvandoMassa = ref(false)
const erroMassa = ref('')

const massa = reactive({
  tipo_funcao: '',
  funcao: '',
  secao: '',
  situacao: '',
  admissao: '',
  substituirRateios: false,
  rateios: [{ rateio: '', grpccusto: '' }]
})

function abrirEdicaoMassa() {
  limparAvisos()
  erroMassa.value = ''
  massa.tipo_funcao = ''
  massa.funcao = ''
  massa.secao = ''
  massa.situacao = ''
  massa.admissao = ''
  massa.substituirRateios = false
  massa.rateios = [{ rateio: '', grpccusto: '' }]
  dialogMassa.value = true
}

async function aplicarEdicaoMassa() {
  erroMassa.value = ''

  const corpo = {
    chapas: selecionados.value.map(item => item.chapa),
    tipo_funcao: massa.tipo_funcao,
    funcao: massa.funcao.trim(),
    secao: massa.secao.trim(),
    situacao: massa.situacao.trim(),
    admissao: massa.admissao
  }

  if (massa.substituirRateios) {
    if (!massa.rateios.some(item => item.rateio.trim())) {
      erroMassa.value = 'RATEIO não informado. Informe ao menos um rateio.'
      return
    }

    corpo.rateios = massa.rateios
  }

  const nadaPreenchido =
    !corpo.tipo_funcao &&
    !corpo.funcao &&
    !corpo.secao &&
    !corpo.situacao &&
    !corpo.admissao &&
    !massa.substituirRateios

  if (nadaPreenchido) {
    erroMassa.value = 'Preencha ao menos um campo para alterar.'
    return
  }

  const confirmado = await confirmar(
    `Aplicar as alterações a ${corpo.chapas.length} colaborador(es)?`,
    { titulo: 'Editar em massa', textoConfirmar: 'Aplicar', perigo: false }
  )

  if (!confirmado) {
    return
  }

  salvandoMassa.value = true

  try {
    const resposta = await fetch('/api/colaboradores/cadastro/editar-massa', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(corpo)
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Não foi possível atualizar os colaboradores.')
    }

    dialogMassa.value = false
    sucesso.value = dados.mensagem
    selecionados.value = []
    await carregarColaboradores()
  } catch (e) {
    erroMassa.value = e.message || 'Não foi possível atualizar os colaboradores.'
  } finally {
    salvandoMassa.value = false
  }
}

async function removerSelecionados() {
  limparAvisos()

  const chapas = selecionados.value.map(item => item.chapa)
  const alocados = selecionados.value.filter(item => item.alocado).length

  const mensagem = alocados
    ? `Remover ${chapas.length} colaborador(es)? ${alocados} deles estão alocados em equipes e as vagas serão liberadas. Esta ação não pode ser desfeita.`
    : `Remover ${chapas.length} colaborador(es)? Esta ação não pode ser desfeita.`

  const confirmado = await confirmar(mensagem, {
    titulo: 'Excluir selecionados',
    textoConfirmar: 'Excluir'
  })

  if (!confirmado) {
    return
  }

  await excluirSelecionadosNoServidor(chapas, alocados, false)
}

async function excluirSelecionadosNoServidor(chapas, alocados, confirmarSubordinados) {
  try {
    const resposta = await fetch('/api/colaboradores/cadastro/excluir-massa', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        chapas,
        desalocar: alocados > 0,
        confirmar_subordinados: confirmarSubordinados
      })
    })

    const dados = await resposta.json()

    if (resposta.status === 409 && (dados.subordinados || dados.setores)) {
      if (await confirmarDependentes(dados, 'Excluir selecionados', 'Excluir')) {
        await excluirSelecionadosNoServidor(chapas, alocados, true)
      }
      return
    }

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Não foi possível remover os colaboradores.')
    }

    sucesso.value = dados.mensagem
    selecionados.value = []
    await carregarColaboradores()
  } catch (e) {
    erro.value = e.message || 'Não foi possível remover os colaboradores.'
  }
}

onMounted(carregarColaboradores)
</script>

<style scoped>
.barra-selecao {
  border-bottom: 1px solid var(--q-primary);
}

.cartao-formulario {
  width: 100%;
  max-width: 480px;
}

/* formulário longo: rola só o miolo e deixa cabeçalho e botões à vista */
.corpo-formulario {
  max-height: 68vh;
  overflow-y: auto;
}
</style>
