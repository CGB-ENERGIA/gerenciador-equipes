<!-- Editar vários colaboradores de uma vez. -->
<template>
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
</template>

<script setup>
import { reactive, ref } from 'vue'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  carregarColaboradores,
  confirmar,
  limparAvisos,
  selecionados,
  sucesso
} = props.tela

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

defineExpose({ abrirEdicaoMassa })
</script>

<style scoped src="../../css/paginas/cadastro-colaboradores.css"></style>
