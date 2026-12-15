<!-- Cadastro de um colaborador. -->
<template>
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
</template>

<script setup>
import { ref } from 'vue'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  carregarColaboradores,
  formulario,
  limparAvisos,
  sucesso
} = props.tela

// ------------------------------------------------------------
// Formulário (novo / editar)
// ------------------------------------------------------------

const dialogAberto = ref(false)

const editando = ref(false)

const chapaOriginal = ref('')

const salvando = ref(false)

const erroFormulario = ref('')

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

defineExpose({ abrirNovo, abrirEdicao })
</script>

<style scoped src="../../css/paginas/cadastro-colaboradores.css"></style>
