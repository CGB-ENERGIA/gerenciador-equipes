<!-- Alocar um colaborador na vaga. -->
<template>
  <q-dialog v-model="dialogAlocacao">
    <q-card style="min-width: 500px; max-width: 90vw">
      <q-card-section>
        <div class="text-h6"> Alocar colaborador </div>

        <div
          v-if="colaboradorSelecionado"
          class="text-subtitle2 text-grey-7 q-mt-sm"
        >
          {{ colaboradorSelecionado.chapa }}
          -
          {{ colaboradorSelecionado.nome }}
        </div>
      </q-card-section>

      <q-separator />

      <q-card-section>
        <q-select
          v-model="colaboradorSelecionado"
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
          @update:model-value="atualizarAfastamentoSelecionado"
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
          v-if="colaboradorSelecionado?.alocado"
          dense
          rounded
          class="bg-amber-1 q-mb-md"
        >
          <template #avatar>
            <q-icon name="info" color="amber-9" />
          </template>
          {{ descricaoAlocacaoAtual(colaboradorSelecionado.chapa) }}. Escolher outra vaga
          move o colaborador (pede confirmação); marcar fora de operação libera a vaga dele.
        </q-banner>

        <div v-if="colaboradorSelecionado" class="row items-center q-mb-md">
          <div class="col-auto text-caption text-grey-7 q-mr-sm">
            Tipo de função:
          </div>
          <div class="col-auto">
            <q-btn-toggle
              v-model="tipoFuncaoSelecionada"
              dense
              no-caps
              toggle-color="primary"
              :options="[
                { label: 'Direto', value: 'DIRETO' },
                { label: 'Indireto', value: 'INDIRETO' }
              ]"
            />
          </div>
          <div class="col-auto q-ml-sm">
            <q-btn
              v-if="tipoFuncaoSelecionada !== tipoFuncaoOriginal"
              flat
              dense
              no-caps
              color="primary"
              label="Salvar tipo"
              :loading="salvandoTipoFuncao"
              @click="salvarTipoFuncao"
            />
          </div>
        </div>

        <div
          v-if="colaboradorSelecionado && descreverTipoFuncaoAlteradoPor(colaboradorSelecionado)"
          class="text-caption text-grey-7 q-mb-md"
        >
          Alterado por: {{ descreverTipoFuncaoAlteradoPor(colaboradorSelecionado) }}
        </div>

        <div v-if="colaboradorSelecionado" class="caixa-observacao q-mb-md">
          <q-icon name="sticky_note_2" size="18px" class="q-mr-sm" />
          <div class="col">
            <div v-if="colaboradorSelecionado.observacao">
              {{ colaboradorSelecionado.observacao }}
              <div
                v-if="descreverObservacaoPor(colaboradorSelecionado)"
                class="text-caption text-grey-7"
              >
                por {{ descreverObservacaoPor(colaboradorSelecionado) }}
              </div>
            </div>
            <div v-else class="text-grey-7">Sem observação</div>
          </div>
          <q-btn
            flat
            dense
            no-caps
            color="primary"
            :label="colaboradorSelecionado.observacao ? 'Editar' : 'Adicionar observação'"
            @click="abrirObservacao(colaboradorSelecionado)"
          />
        </div>

        <template v-if="tipoFuncaoOriginal === 'DIRETO'">
          <q-checkbox
            v-model="afastadoAlocacao"
            label="Marcar como fora de operação"
            class="q-mb-sm"
          />

          <q-btn-toggle
            v-if="afastadoAlocacao"
            v-model="tipoForaOperacao"
            dense
            no-caps
            unelevated
            toggle-color="primary"
            color="grey-3"
            text-color="grey-8"
            class="q-mb-md"
            :options="[
              { label: 'Afastado', value: 'afastamento' },
              { label: 'Desligamento', value: 'desligamento' }
            ]"
          />

          <template v-if="!afastadoAlocacao">
          <div v-if="colaboradorEraAfastado && !vagaAlocacao" class="text-caption text-grey-7 q-mb-sm">
            Sem escolher uma vaga, "Confirmar" só remove o afastamento e o colaborador volta a ficar livre.
          </div>

          <q-select
            v-model="baseAlocacao"
            :options="basesAlocacao"
            label="Base"
            outlined
            dense
            emit-value
            map-options
            clearable
            @update:model-value="limparEquipeAlocacao"
          />

          <q-select
            v-if="baseAlocacao"
            v-model="equipeAlocacao"
            :options="equipesAlocacao"
            label="Equipe"
            outlined
            dense
            emit-value
            map-options
            clearable
            class="q-mt-md"
            @update:model-value="limparVagaAlocacao"
          />

          <q-select
            v-if="equipeAlocacao"
            v-model="vagaAlocacao"
            :options="vagasAlocacao"
            label="Vaga"
            outlined
            dense
            emit-value
            map-options
            clearable
            class="q-mt-md"
          />
          </template>

          <q-input
            v-else-if="tipoForaOperacao === 'desligamento'"
            v-model="dataDesligamento"
            label="Data do desligamento"
            type="date"
            outlined
            dense
            stack-label
            hint="Obrigatória para confirmar o desligamento"
          />

          <q-input
            v-else
            v-model="justificativaAfastamento"
            label="Justificativa"
            type="textarea"
            outlined
            dense
            autogrow
            hint="Obrigatória para confirmar o afastamento"
          />
        </template>
      </q-card-section>

      <q-card-actions align="right">
        <q-btn flat label="Cancelar" v-close-popup />

        <q-btn
          v-if="tipoFuncaoOriginal === 'DIRETO' && afastadoAlocacao"
          color="warning"
          text-color="white"
          :label="tipoForaOperacao === 'desligamento' ? 'Confirmar desligamento' : 'Confirmar afastamento'"
          :loading="carregandoAlocacao"
          :disable="!colaboradorSelecionado || !foraOperacaoValido"
          @click="afastarColaborador"
        />

        <q-btn
          v-else-if="vagaAlocacao"
          color="primary"
          label="Alocar"
          :loading="carregandoAlocacao"
          @click="alocarColaborador"
        />

        <q-btn
          v-else-if="colaboradorEraAfastado"
          color="primary"
          label="Confirmar"
          :loading="carregandoAlocacao"
          @click="reativarColaborador"
        />

        <q-btn
          v-else
          color="primary"
          label="Alocar"
          disable
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import { descreverObservacaoPor, descreverTipoFuncaoAlteradoPor } from '../../utils/equipes'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  abrirConfirmacaoTransferencia,
  abrirObservacao,
  afastadoAlocacao,
  atualizarEstadoAposAlocacao,
  carregarDados,
  carregarForaOperacao,
  chapaExcluidaAlocacao,
  colaboradorEraAfastado,
  colaboradorSelecionado,
  dataDesligamento,
  descricaoAlocacaoAtual,
  dialogAlocacao,
  equipes,
  erro,
  filtrarColaboradoresAlocacao,
  justificativaAfastamento,
  opcoesAlocacao,
  opcoesColaboradoresAlocacao,
  opcoesColaboradoresParaFiltro,
  tipoForaOperacao,
  tipoFuncaoOriginal,
  tipoFuncaoSelecionada,
  veMotivo
} = props.tela

const carregandoAlocacao = ref(false)

const baseAlocacao = ref(null)

const equipeAlocacao = ref(null)

const vagaAlocacao = ref(null)

const foraOperacaoValido = computed(() =>
  tipoForaOperacao.value === 'desligamento'
    ? Boolean(dataDesligamento.value)
    : Boolean(justificativaAfastamento.value.trim())
)

const salvandoTipoFuncao = ref(false)

const basesAlocacao = computed(() => {
  return Object.keys(opcoesAlocacao.value)
    .sort((a, b) => a.localeCompare(b, 'pt-BR'))
    .map(base => ({
      label: base,
      value: base
    }))
})

const equipesAlocacao = computed(() => {
  if (!baseAlocacao.value) {
    return []
  }

  return (opcoesAlocacao.value[baseAlocacao.value] || [])
    .map(equipe => ({
      label: equipe.prefixo || 'Equipe sem prefixo',
      value: equipe.id
    }))
    .sort((a, b) => a.label.localeCompare(b.label, 'pt-BR'))
})

const vagasAlocacao = computed(() => {
  if (!baseAlocacao.value || !equipeAlocacao.value) {
    return []
  }

  const idEquipe = String(equipeAlocacao.value)
  const equipeDasOpcoes = (opcoesAlocacao.value[baseAlocacao.value] || []).find(
    item => String(item.id) === idEquipe
  )
  // As opções de alocação são carregadas uma vez; a tela, porém, muda a cada
  // remoção ou afastamento. Sem olhar também a equipe da tela, uma vaga que
  // acabou de ficar livre não estava na lista e o campo mostrava o número dela.
  const equipeDaTela = equipes.value.find(item => String(item.id) === idEquipe)
  const ocupadasNaTela = new Set(
    (equipeDaTela?.vagas || []).filter(vaga => vaga.ocupada).map(vaga => vaga.id)
  )

  const rotulo = (funcao, estrutura) =>
    [funcao, estrutura].filter(Boolean).join(' | ') || 'Função não informada'

  const porId = new Map()

  for (const vaga of equipeDasOpcoes?.vagas || []) {
    if (!ocupadasNaTela.has(vaga.id)) {
      porId.set(vaga.id, { label: rotulo(vaga.funcao_er, vaga.estrutura), value: vaga.id })
    }
  }

  for (const vaga of equipeDaTela?.vagas || []) {
    if (!vaga.ocupada && !porId.has(vaga.id)) {
      porId.set(vaga.id, { label: rotulo(vaga.funcao_er, vaga.tipo), value: vaga.id })
    }
  }

  return [...porId.values()]
})

function abrirAlocacaoParaVaga(equipe, vaga) {
  colaboradorSelecionado.value = null
  baseAlocacao.value = equipe.base
  equipeAlocacao.value = equipe.id
  vagaAlocacao.value = vaga.id
  chapaExcluidaAlocacao.value = ''
  opcoesColaboradoresAlocacao.value = opcoesColaboradoresParaFiltro()
  carregarForaOperacao(null)
  tipoFuncaoSelecionada.value = 'DIRETO'
  tipoFuncaoOriginal.value = 'DIRETO'
  dialogAlocacao.value = true
}

function atualizarAfastamentoSelecionado(colaborador) {
  carregarForaOperacao(colaborador)
  tipoFuncaoSelecionada.value = colaborador?.tipo_funcao === 'INDIRETO' ? 'INDIRETO' : 'DIRETO'
  tipoFuncaoOriginal.value = tipoFuncaoSelecionada.value
}

function limparEquipeAlocacao() {
  equipeAlocacao.value = null
  vagaAlocacao.value = null
}

function limparVagaAlocacao() {
  vagaAlocacao.value = null
}

async function alocarColaborador(confirmarTransferencia = false) {
  if (!colaboradorSelecionado.value || !vagaAlocacao.value) {
    return
  }

  carregandoAlocacao.value = true
  const composicaoId = vagaAlocacao.value

  try {
    const resposta = await fetch('/api/equipes/alocar', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        composicao_id: vagaAlocacao.value,
        chapa: colaboradorSelecionado.value.chapa,
        confirmar_transferencia: confirmarTransferencia
      })
    })

    const dados = await resposta.json()

    if (resposta.status === 409 && dados.conflito) {
      abrirConfirmacaoTransferencia({
        mensagem: dados.mensagem || 'Este colaborador já está alocado em outra equipe.',
        alocacaoAtual: dados.alocacao_atual,
        aoConfirmar: () => alocarColaborador(true)
      })
      return
    }

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao alocar colaborador.')
    }

    dialogAlocacao.value = false
    colaboradorSelecionado.value = null
    baseAlocacao.value = null
    equipeAlocacao.value = null
    vagaAlocacao.value = null
    afastadoAlocacao.value = false
    justificativaAfastamento.value = ''
    colaboradorEraAfastado.value = false
    tipoFuncaoSelecionada.value = 'DIRETO'
    tipoFuncaoOriginal.value = 'DIRETO'

    // reflete na hora e só depois relê o banco: a tela não some, a rolagem
    // fica onde está e a equipe aberta continua aberta. A rebusca ainda
    // acontece (é ela que traz o que outras pessoas mudaram enquanto isso).
    atualizarEstadoAposAlocacao(composicaoId, dados.colaborador)
    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao alocar colaborador.'
  } finally {
    carregandoAlocacao.value = false
  }
}

async function salvarTipoFuncao() {
  if (!colaboradorSelecionado.value || tipoFuncaoSelecionada.value === tipoFuncaoOriginal.value) {
    return
  }

  salvandoTipoFuncao.value = true

  try {
    const resposta = await fetch('/api/colaboradores/tipo-funcao', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        chapa: colaboradorSelecionado.value.chapa,
        tipo_funcao: tipoFuncaoSelecionada.value
      })
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao atualizar o tipo de função.')
    }

    tipoFuncaoOriginal.value = tipoFuncaoSelecionada.value
    colaboradorSelecionado.value = {
      ...colaboradorSelecionado.value,
      tipo_funcao: dados.colaborador.tipo_funcao,
      alocado: dados.colaborador.alocado
    }

    // virou indireto: o diálogo de alocar/afastar deixa de fazer sentido
    // pra essa pessoa (se estava numa vaga, o backend libera a vaga)
    if (dados.colaborador.tipo_funcao === 'INDIRETO') {
      dialogAlocacao.value = false
    }

    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao atualizar o tipo de função.'
  } finally {
    salvandoTipoFuncao.value = false
  }
}

async function afastarColaborador() {
  if (!colaboradorSelecionado.value || !foraOperacaoValido.value) {
    return
  }

  const desligamento = tipoForaOperacao.value === 'desligamento'
  carregandoAlocacao.value = true

  try {
    const resposta = await fetch('/api/colaboradores/afastar', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        chapa: colaboradorSelecionado.value.chapa,
        tipo: desligamento ? 'desligamento' : 'afastamento',
        justificativa: desligamento ? '' : justificativaAfastamento.value.trim(),
        data_desligamento: desligamento ? dataDesligamento.value : ''
      })
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao registrar o colaborador fora de operação.')
    }

    dialogAlocacao.value = false
    colaboradorSelecionado.value = null
    baseAlocacao.value = null
    equipeAlocacao.value = null
    vagaAlocacao.value = null
    afastadoAlocacao.value = false
    justificativaAfastamento.value = ''
    colaboradorEraAfastado.value = false
    tipoFuncaoSelecionada.value = 'DIRETO'
    tipoFuncaoOriginal.value = 'DIRETO'

    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao registrar o colaborador fora de operação.'
  } finally {
    carregandoAlocacao.value = false
  }
}

async function reativarColaborador() {
  if (!colaboradorSelecionado.value) {
    return
  }

  carregandoAlocacao.value = true

  try {
    const resposta = await fetch('/api/colaboradores/reativar', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        chapa: colaboradorSelecionado.value.chapa
      })
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao remover o afastamento.')
    }

    dialogAlocacao.value = false
    colaboradorSelecionado.value = null
    baseAlocacao.value = null
    equipeAlocacao.value = null
    vagaAlocacao.value = null
    afastadoAlocacao.value = false
    justificativaAfastamento.value = ''
    colaboradorEraAfastado.value = false
    tipoFuncaoSelecionada.value = 'DIRETO'
    tipoFuncaoOriginal.value = 'DIRETO'

    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao remover o afastamento.'
  } finally {
    carregandoAlocacao.value = false
  }
}

defineExpose({ abrirAlocacaoParaVaga })
</script>

<style scoped src="../../css/paginas/banco-dados.css"></style>
