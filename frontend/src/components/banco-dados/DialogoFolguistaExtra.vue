<!-- Adicionar folguista extra. -->
<template>
  <q-dialog v-model="dialogFolguistaExtra">
    <q-card style="min-width: 500px; max-width: 90vw">
      <q-card-section>
        <div class="text-h6">Adicionar Folguista Extra</div>

        <div class="text-caption text-grey-7 q-mt-sm">
          Equipe {{ equipeFolguistaExtra?.prefixo }} — não altera a quantidade
          padrão de folguistas, só adiciona uma alocação extra sinalizada.
        </div>
      </q-card-section>

      <q-separator />

      <q-card-section>
        <q-select
          v-model="colaboradorExtra"
          :options="opcoesColaboradoresAlocacao"
          label="Colaborador"
          outlined
          dense
          use-input
          clearable
          option-label="nome"
          input-debounce="0"
          class="q-mb-md"
          hint="Pesquise pelo nome ou pela CHAPA"
          @filter="filtrarColaboradoresAlocacao"
        >
          <template #option="scope">
            <q-item v-bind="scope.itemProps">
              <q-item-section>
                <q-item-label>{{ scope.opt.nome }}</q-item-label>
                <q-item-label caption>
                  CHAPA: {{ scope.opt.chapa }} |
                  {{ scope.opt.funcao || 'Função não informada' }}
                </q-item-label>
              </q-item-section>

              <q-item-section side>
                <q-chip
                  v-if="scope.opt.alocado"
                  color="amber-8"
                  text-color="white"
                  size="sm"
                  dense
                >
                  {{ descricaoAlocacaoAtual(scope.opt.chapa) }}
                </q-chip>

                <q-chip
                  v-else-if="scope.opt.afastado"
                  color="deep-orange-7"
                  text-color="white"
                  size="sm"
                  dense
                >
                  {{ !veMotivo ? "Fora de operação" : scope.opt.desligado ? "Desligado" : "Afastado" }}
                </q-chip>

                <q-chip v-else color="positive" text-color="white" size="sm" dense>
                  Livre
                </q-chip>
              </q-item-section>
            </q-item>
          </template>
        </q-select>

        <q-banner
          v-if="colaboradorExtra?.afastado"
          dense
          rounded
          class="bg-amber-1 text-amber-10 q-mb-md"
        >
          <template #avatar>
            <q-icon name="warning" color="amber-10" />
          </template>
          Este colaborador está fora de operação
          <template v-if="veMotivo">({{ colaboradorExtra.desligado ? 'desligamento' : (colaboradorExtra.justificativa_afastamento || 'sem justificativa') }})</template>.
          Ao adicionar, isso será retirado.
        </q-banner>

        <q-select
          v-model="funcaoExtra"
          :options="FUNCOES_SISTEMA"
          label="Função"
          outlined
          dense
          class="q-mb-md"
        />

        <q-select
          v-model="setorExtra"
          :options="setoresNegocio"
          label="Setor"
          outlined
          dense
          class="q-mb-md"
        />

        <q-select
          v-model="tipoExtra"
          :options="opcoesTipoExtra"
          label="Tipo de equipe"
          outlined
          dense
          class="q-mb-md"
        />

        <q-select
          v-model="coordenadorExtra"
          :options="opcoesResponsavelExtra('coordenador')"
          label="Coordenador"
          outlined
          dense
          clearable
          class="q-mb-md"
          hint="Define em qual filtro de coordenador o extra aparece"
        />

        <q-select
          v-model="supervisorExtra"
          :options="opcoesResponsavelExtra('supervisor')"
          label="Supervisor"
          outlined
          dense
          clearable
        />
      </q-card-section>

      <q-card-actions align="right">
        <q-btn flat label="Cancelar" v-close-popup />

        <q-btn
          color="primary"
          label="Adicionar"
          :loading="salvandoFolguistaExtra"
          :disable="!colaboradorExtra || !funcaoExtra || !setorExtra || !tipoExtra"
          @click="salvarFolguistaExtra()"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import {
  FUNCOES_SISTEMA,
  opcoesResponsavelFiltro,
  opcoesTipoFiltro,
  RESPONSAVEL_TODOS,
  TIPO_FOLGUISTA,
  TIPO_TODOS
} from '../../utils/equipes'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  abrirConfirmacaoTransferencia,
  carregarDados,
  chapaExcluidaAlocacao,
  descricaoAlocacaoAtual,
  equipes,
  erro,
  filtrarColaboradoresAlocacao,
  opcoesColaboradoresAlocacao,
  opcoesColaboradoresParaFiltro,
  setoresNegocio,
  veMotivo
} = props.tela

// Folguista Extra
const dialogFolguistaExtra = ref(false)

const equipeFolguistaExtra = ref(null)

const colaboradorExtra = ref(null)

const funcaoExtra = ref('')

const setorExtra = ref(null)

const salvandoFolguistaExtra = ref(false)

const tipoExtra = ref(null)

const coordenadorExtra = ref(null)

const supervisorExtra = ref(null)

// ============================================================
// FOLGUISTA EXTRA
// ============================================================

function abrirFolguistaExtra(equipe) {
  equipeFolguistaExtra.value = equipe
  colaboradorExtra.value = null
  funcaoExtra.value = ''
  setorExtra.value = null
  tipoExtra.value = null
  coordenadorExtra.value = null
  supervisorExtra.value = null
  chapaExcluidaAlocacao.value = ''
  opcoesColaboradoresAlocacao.value = opcoesColaboradoresParaFiltro()
  dialogFolguistaExtra.value = true
}

function opcoesResponsavelExtra(campo) {
  return opcoesResponsavelFiltro(equipes.value, campo, '')
    .map(opcao => opcao.value)
    .filter(valor => valor && valor !== RESPONSAVEL_TODOS)
}

// disciplinas existentes nas equipes carregadas (a equipe Folguista mistura tipos)
const opcoesTipoExtra = computed(() =>
  opcoesTipoFiltro(equipes.value)
    .map(opcao => opcao.value)
    .filter(valor => valor !== TIPO_TODOS && valor !== TIPO_FOLGUISTA)
)

async function salvarFolguistaExtra(confirmarTransferencia = false) {
  if (!equipeFolguistaExtra.value || !colaboradorExtra.value || !funcaoExtra.value || !setorExtra.value || !tipoExtra.value) {
    return
  }

  salvandoFolguistaExtra.value = true

  try {
    const resposta = await fetch(
      `/api/equipes/${equipeFolguistaExtra.value.id}/folguista-extra`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          funcao_er: funcaoExtra.value,
          chapa: colaboradorExtra.value.chapa,
          setor: setorExtra.value,
          tipo: tipoExtra.value,
          coordenador: coordenadorExtra.value || '',
          supervisor: supervisorExtra.value || '',
          confirmar_transferencia: confirmarTransferencia
        })
      }
    )

    const dados = await resposta.json()

    if (resposta.status === 409 && dados.conflito) {
      abrirConfirmacaoTransferencia({
        mensagem: dados.mensagem,
        alocacaoAtual: dados.alocacao_atual,
        aoConfirmar: () => salvarFolguistaExtra(true)
      })
      return
    }

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao adicionar Folguista Extra.')
    }

    dialogFolguistaExtra.value = false
    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao adicionar Folguista Extra.'
  } finally {
    salvandoFolguistaExtra.value = false
  }
}

defineExpose({ abrirFolguistaExtra })
</script>

<style scoped src="../../css/paginas/banco-dados.css"></style>
