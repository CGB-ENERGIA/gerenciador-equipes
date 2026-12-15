<!-- Trocar o colaborador de uma vaga ocupada. -->
<template>
  <q-dialog v-model="dialogEdicaoAlocacao">
    <q-card style="min-width: 500px; max-width: 90vw">
      <q-card-section>
        <div class="text-h6">Trocar colaborador da vaga</div>

        <div v-if="vagaEmEdicao" class="text-subtitle2 text-grey-7 q-mt-sm">
          Vaga de {{ vagaEmEdicao.funcao_er }} — ocupada por
          {{ vagaEmEdicao.colaborador?.chapa }} -
          {{ vagaEmEdicao.colaborador?.nome }}
        </div>
      </q-card-section>

      <q-separator />

      <q-card-section>
        <q-select
          v-model="colaboradorNovoEdicao"
          :options="opcoesColaboradoresAlocacao"
          label="Novo colaborador"
          outlined
          dense
          use-input
          clearable
          option-label="nome"
          input-debounce="0"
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
          v-if="colaboradorNovoEdicao?.afastado"
          dense
          rounded
          class="bg-amber-1 text-amber-10 q-mt-md"
        >
          <template #avatar>
            <q-icon name="warning" color="amber-10" />
          </template>
          Este colaborador está fora de operação
          <template v-if="veMotivo">({{ colaboradorNovoEdicao.desligado ? 'desligamento' : (colaboradorNovoEdicao.justificativa_afastamento || 'sem justificativa') }})</template>.
          Ao confirmar a troca, isso será retirado.
        </q-banner>
      </q-card-section>

      <q-card-actions align="right">
        <q-btn flat label="Cancelar" v-close-popup />

        <q-btn
          color="primary"
          label="Trocar"
          :loading="salvandoEdicaoAlocacao"
          :disable="!colaboradorNovoEdicao"
          @click="salvarEdicaoAlocacao()"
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
  abrirConfirmacaoTransferencia,
  atualizarEstadoAposAlocacao,
  carregarDados,
  chapaExcluidaAlocacao,
  descricaoAlocacaoAtual,
  erro,
  filtrarColaboradoresAlocacao,
  opcoesColaboradoresAlocacao,
  opcoesColaboradoresParaFiltro,
  veMotivo
} = props.tela

// Editar alocação (trocar colaborador de uma vaga ocupada)
const dialogEdicaoAlocacao = ref(false)

const vagaEmEdicao = ref(null)

const colaboradorNovoEdicao = ref(null)

const salvandoEdicaoAlocacao = ref(false)

// ============================================================
// EDITAR ALOCAÇÃO (TROCAR COLABORADOR)
// ============================================================

function abrirEdicaoAlocacao(vaga) {
  vagaEmEdicao.value = vaga
  colaboradorNovoEdicao.value = null
  chapaExcluidaAlocacao.value = vaga.colaborador?.chapa || ''
  opcoesColaboradoresAlocacao.value = opcoesColaboradoresParaFiltro()
  dialogEdicaoAlocacao.value = true
}

async function salvarEdicaoAlocacao(confirmarTransferencia = false) {
  if (!vagaEmEdicao.value || !colaboradorNovoEdicao.value) {
    return
  }

  salvandoEdicaoAlocacao.value = true

  try {
    const resposta = await fetch('/api/equipes/editar-alocacao', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        composicao_id: vagaEmEdicao.value.id,
        chapa: colaboradorNovoEdicao.value.chapa,
        confirmar_transferencia: confirmarTransferencia
      })
    })

    const dados = await resposta.json()

    if (resposta.status === 409 && dados.conflito) {
      abrirConfirmacaoTransferencia({
        mensagem: dados.mensagem,
        alocacaoAtual: dados.alocacao_atual,
        aoConfirmar: () => salvarEdicaoAlocacao(true)
      })
      return
    }

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao trocar o colaborador.')
    }

    const composicaoId = vagaEmEdicao.value.id

    dialogEdicaoAlocacao.value = false
    vagaEmEdicao.value = null
    colaboradorNovoEdicao.value = null

    // igual à alocação: mostra a troca na hora e relê o banco em seguida,
    // sem desmontar a tela (quem saiu volta a ficar livre dentro do
    // atualizarEstadoAposAlocacao)
    atualizarEstadoAposAlocacao(composicaoId, dados.colaborador)
    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao trocar o colaborador.'
  } finally {
    salvandoEdicaoAlocacao.value = false
  }
}

defineExpose({ abrirEdicaoAlocacao })
</script>

<style scoped src="../../css/paginas/banco-dados.css"></style>
