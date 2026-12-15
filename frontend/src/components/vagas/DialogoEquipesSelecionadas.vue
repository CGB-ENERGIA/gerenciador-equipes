<!-- Setor e responsáveis das equipes selecionadas. -->
<template>
  <q-dialog v-model="dialogSelecionadas">
    <q-card style="width: 460px; max-width: 92vw">
      <q-card-section>
        <div class="text-h6">Setor e responsáveis</div>
        <div class="text-caption text-grey-7">
          Vale para todos os tipos de equipe das {{ selecionadas.length }} equipe(s) selecionada(s).
          Campo em branco não muda nada.
        </div>
      </q-card-section>

      <q-card-section class="q-gutter-md q-pt-none">
        <q-select v-model="massa.setor" outlined dense clearable label="Setor" :options="setoresNegocio" />
        <q-select
          v-model="massa.supervisor"
          outlined
          dense
          clearable
          use-input
          fill-input
          hide-selected
          input-debounce="0"
          label="Supervisor"
          :options="contasFiltradas"
          :hint="semConta('SUPERVISOR', massa.supervisor) ? 'Nome antigo, sem conta no sistema: escolha a conta' : ''"
          @filter="(termo, atualizar) => filtrarContas('SUPERVISOR', termo, atualizar)"
        />
        <q-select
          v-model="massa.coordenador"
          outlined
          dense
          clearable
          use-input
          fill-input
          hide-selected
          input-debounce="0"
          label="Coordenador"
          :options="contasFiltradas"
          :hint="semConta('COORDENADOR', massa.coordenador) ? 'Nome antigo, sem conta no sistema: escolha a conta' : ''"
          @filter="(termo, atualizar) => filtrarContas('COORDENADOR', termo, atualizar)"
        />
        <q-select
          v-model="massa.gerente"
          outlined
          dense
          clearable
          use-input
          fill-input
          hide-selected
          input-debounce="0"
          label="Gerente"
          :options="contasFiltradas"
          :hint="semConta('GERENTE', massa.gerente) ? 'Nome antigo, sem conta no sistema: escolha a conta' : ''"
          @filter="(termo, atualizar) => filtrarContas('GERENTE', termo, atualizar)"
        />
      </q-card-section>

      <q-card-actions align="right">
        <q-btn v-close-popup flat no-caps color="grey-8" label="Cancelar" />
        <q-btn
          unelevated
          no-caps
          color="primary"
          label="Aplicar"
          :loading="salvandoMassa"
          @click="aplicarEdicaoSelecionadas"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { ref, reactive } from 'vue'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  abrirEquipe,
  carregarEquipes,
  contasFiltradas,
  disciplinasDaEquipe,
  equipes,
  erro,
  filtrarContas,
  painel,
  painelAlterado,
  selecionadas,
  semConta,
  setoresNegocio,
  sucesso
} = props.tela

// ============================================================
// SETOR E RESPONSÁVEIS DE VÁRIAS EQUIPES
// ============================================================

const dialogSelecionadas = ref(false)

const salvandoMassa = ref(false)

const massa = reactive({ setor: null, supervisor: '', coordenador: '', gerente: '' })

function abrirEdicaoSelecionadas() {
  Object.assign(massa, { setor: null, supervisor: '', coordenador: '', gerente: '' })
  dialogSelecionadas.value = true
}

async function aplicarEdicaoSelecionadas() {
  const novo = {
    setor: massa.setor || '',
    supervisor: (massa.supervisor || '').trim(),
    coordenador: (massa.coordenador || '').trim(),
    gerente: (massa.gerente || '').trim()
  }
  if (!novo.setor && !novo.supervisor && !novo.coordenador && !novo.gerente) {
    dialogSelecionadas.value = false
    return
  }

  // cada disciplina mantém o que tinha nos campos deixados em branco
  const equipesPayload = equipes.value
    .filter(equipe => selecionadas.value.includes(equipe.id))
    .map(equipe => ({
      equipe_id: equipe.id,
      base: equipe.base,
      prefixo: equipe.prefixo,
      vagas: disciplinasDaEquipe(equipe).flatMap(disciplina =>
        disciplina.funcoes.map(linha => ({
          tipo: disciplina.tipo,
          funcao: linha.funcao,
          quantidade: linha.quantidade,
          setor: novo.setor || disciplina.setor || '',
          supervisor: novo.supervisor || disciplina.supervisor,
          coordenador: novo.coordenador || disciplina.coordenador,
          gerente: novo.gerente || disciplina.gerente
        }))
      ),
      confirmar_remocoes: []
    }))
    .filter(item => item.vagas.length)

  erro.value = ''
  sucesso.value = ''
  salvandoMassa.value = true
  try {
    const resposta = await fetch('/api/equipes/edicao-massa', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ equipes: equipesPayload })
    })
    const dados = await resposta.json()
    if (!resposta.ok || dados.erro) {
      const detalhe = (dados.erros || []).map(e => `${e.equipe}: ${e.erro}`).join(' | ')
      throw new Error([dados.erro || 'Não foi possível aplicar.', detalhe].filter(Boolean).join(' '))
    }
    sucesso.value = `${dados.equipes_editadas} equipe(s) atualizada(s).`
    dialogSelecionadas.value = false
    selecionadas.value = []
    await carregarEquipes()
    const aberta = equipes.value.find(item => item.id === painel.equipeId)
    if (aberta && painel.modo === 'editar' && !painelAlterado.value) {
      painel.equipeId = null
      await abrirEquipe(aberta)
    }
  } catch (e) {
    erro.value = e.message || 'Não foi possível aplicar.'
  } finally {
    salvandoMassa.value = false
  }
}

defineExpose({ abrirEdicaoSelecionadas })
</script>

<style scoped src="../../css/paginas/cadastro-vagas.css"></style>
