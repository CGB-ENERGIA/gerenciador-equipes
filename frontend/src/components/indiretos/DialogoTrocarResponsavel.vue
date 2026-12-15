<!-- Trocar o responsável de uma pessoa ou de um grupo. -->
<template>
  <q-dialog v-model="trocaResponsavel.aberto">
    <q-card style="width: 460px; max-width: 94vw">
      <q-card-section class="row items-center">
        <q-icon name="supervisor_account" color="primary" size="26px" class="q-mr-sm" />
        <div class="text-h6">Trocar responsável</div>
        <q-space />
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>

      <q-separator />

      <q-card-section class="q-gutter-md">
        <div class="text-body2">
          Vale para
          <strong>
            {{
              trocaResponsavel.pessoas.length === 1
                ? trocaResponsavel.pessoas[0].nome
                : `${trocaResponsavel.pessoas.length} pessoas`
            }}
          </strong>
          <template v-if="trocaResponsavel.responsavelAtual">
            (hoje com {{ trocaResponsavel.responsavelAtual.nome }})</template>.
        </div>

        <q-select
          v-model="trocaResponsavel.chapa"
          outlined
          dense
          emit-value
          map-options
          use-input
          hide-selected
          fill-input
          input-debounce="0"
          label="Novo responsável *"
          :options="opcoesResponsavelSelect"
          @filter="filtrarResponsaveis"
        >
          <template #option="scope">
            <q-item v-bind="scope.itemProps">
              <q-item-section>
                <q-item-label>{{ scope.opt.nome }}</q-item-label>
                <q-item-label caption>
                  {{ scope.opt.chapa }} · {{ scope.opt.funcao }}
                </q-item-label>
              </q-item-section>
            </q-item>
          </template>
        </q-select>
      </q-card-section>

      <q-card-actions align="right">
        <q-btn v-close-popup flat label="Cancelar" />
        <q-btn
          color="primary"
          label="Salvar"
          :disable="!trocaResponsavel.chapa"
          :loading="salvando"
          @click="salvarResponsavel"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  carregar,
  chamarApi,
  erro,
  filtrarResponsaveis,
  opcoesResponsavelSelect,
  responsavelPorChapa,
  salvando,
  sucesso,
  trocaResponsavel
} = props.tela

async function salvarResponsavel() {
  salvando.value = true
  erro.value = ''
  sucesso.value = ''
  try {
    const dados = await chamarApi(
      '/api/indiretos/responsavel',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          chapas: trocaResponsavel.pessoas.map(p => p.chapa),
          responsavel_chapa: trocaResponsavel.chapa
        })
      },
      'Não foi possível trocar o responsável.'
    )
    const novo = responsavelPorChapa(trocaResponsavel.chapa)
    sucesso.value = `Responsável de ${dados.alteradas} ${dados.alteradas === 1 ? 'pessoa' : 'pessoas'} agora é ${novo?.nome || trocaResponsavel.chapa}.`
    trocaResponsavel.aberto = false
    await carregar()
  } catch (e) {
    erro.value = e.message
  } finally {
    salvando.value = false
  }
}
</script>

<style scoped src="../../css/paginas/alocacao-indiretos.css"></style>
