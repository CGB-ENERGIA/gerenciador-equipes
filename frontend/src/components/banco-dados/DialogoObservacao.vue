<!-- Observação do colaborador. -->
<template>
  <q-dialog v-model="dialogObservacao.aberto">
    <q-card style="min-width: 420px; max-width: 90vw">
      <q-card-section>
        <div class="text-h6">Observação do colaborador</div>
        <div class="text-subtitle2 text-grey-7 q-mt-sm">
          {{ dialogObservacao.chapa }} - {{ dialogObservacao.nome }}
        </div>
      </q-card-section>

      <q-separator />

      <q-card-section>
        <q-input
          v-model="dialogObservacao.texto"
          type="textarea"
          outlined
          dense
          autogrow
          autofocus
          :maxlength="LIMITE_OBSERVACAO"
          counter
          label="Observação"
          hint="Ex.: férias de 01/11 a 30/11. Não muda o status nem a vaga. Deixe vazio para apagar."
        />
      </q-card-section>

      <q-card-actions align="right">
        <q-btn flat label="Cancelar" v-close-popup />
        <q-btn
          color="primary"
          :label="dialogObservacao.texto.trim() || !dialogObservacao.original ? 'Salvar' : 'Apagar observação'"
          :loading="salvandoObservacao"
          :disable="dialogObservacao.texto.trim() === dialogObservacao.original"
          @click="salvarObservacao"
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
  carregarDados,
  colaboradorSelecionado,
  erro
} = props.tela

// Observação livre do colaborador (ex.: férias) — não muda status nem vaga
const LIMITE_OBSERVACAO = 500

const dialogObservacao = ref({ aberto: false, chapa: '', nome: '', texto: '', original: '' })

const salvandoObservacao = ref(false)

function abrirObservacao(colaborador) {
  if (!colaborador) {
    return
  }
  dialogObservacao.value = {
    aberto: true,
    chapa: colaborador.chapa,
    nome: colaborador.nome,
    texto: colaborador.observacao || '',
    original: colaborador.observacao || ''
  }
}

async function salvarObservacao() {
  const { chapa, texto } = dialogObservacao.value
  salvandoObservacao.value = true

  try {
    const resposta = await fetch('/api/colaboradores/observacao', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ chapa, observacao: (texto || '').trim() })
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao salvar a observação.')
    }

    dialogObservacao.value.aberto = false
    if (colaboradorSelecionado.value?.chapa === chapa) {
      colaboradorSelecionado.value = { ...colaboradorSelecionado.value, ...dados.colaborador }
    }

    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao salvar a observação.'
  } finally {
    salvandoObservacao.value = false
  }
}

defineExpose({ abrirObservacao })
</script>

<style scoped src="../../css/paginas/banco-dados.css"></style>
