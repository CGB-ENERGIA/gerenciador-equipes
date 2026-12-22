<!-- Alocação dos indiretos por planilha. -->
<template>
  <q-dialog v-model="planilha.aberto">
    <q-card style="width: 640px; max-width: 94vw">
      <q-card-section class="row items-center">
        <q-icon name="table_view" color="primary" size="26px" class="q-mr-sm" />
        <div class="text-h6">Planilha de indiretos</div>
        <q-space />
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>

      <q-separator />

      <q-card-section class="q-gutter-md">
        <div class="text-body2">
          Uma planilha só, no formato do BID: à esquerda o previsto (setor e função do
          BID), à direita o real (quem ocupa, base e responsável). Uma linha por vaga, na
          ordem do BID, e no fim de cada setor os extras com a função do BID em branco.
          Cada setor da planilha fica com as vagas dela; quem não estiver na planilha
          continua onde está.
        </div>

        <div class="text-body2">
          Preencha pelo <strong>nome</strong> (as chapas se preenchem sozinhas). O
          <strong>responsável</strong> é o topo do setor; o <strong>chefe imediato</strong> é
          quem fica logo acima da pessoa no organograma e, em branco, vale o próprio
          responsável.
        </div>

        <q-markup-table flat bordered dense class="tabela-modelo">
          <thead>
            <tr class="tabela-ocupacao__grupos">
              <th colspan="2" class="tabela-ocupacao__grupo-bid">BID</th>
              <th colspan="4" class="tabela-ocupacao__grupo-real">REAL</th>
            </tr>
            <tr>
              <th>SETOR</th>
              <th>FUNÇÃO (BID)</th>
              <th>NOME INDIRETO</th>
              <th>BASE</th>
              <th>NOME RESPONSÁVEL</th>
              <th>NOME CHEFE IMEDIATO</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>GOMAN</td>
              <td>SUPERVISOR OPERACIONAL</td>
              <td>CARLOS SOUZA</td>
              <td>BCB</td>
              <td>MARIA COORDENADORA</td>
              <td>JOANA SUPERVISORA</td>
            </tr>
            <tr class="linha-vaga-vazia">
              <td>GOMAN</td>
              <td>SUPERVISOR OPERACIONAL</td>
              <td></td>
              <td></td>
              <td></td>
              <td></td>
            </tr>
            <tr class="linha-extra">
              <td>GOMAN</td>
              <td></td>
              <td>MARIA ROCHA</td>
              <td>BCB</td>
              <td>MARIA COORDENADORA</td>
              <td></td>
            </tr>
          </tbody>
        </q-markup-table>

        <div class="row q-col-gutter-sm items-center">
          <div class="col-12 col-sm-auto">
            <q-btn
              outline
              no-caps
              color="primary"
              label="Baixar planilha atual"
              :loading="baixando"
              @click="baixarPlanilha"
            />
          </div>
          <div class="col">
            <q-file
              v-model="planilha.arquivo"
              outlined
              dense
              clearable
              accept=".xlsx"
              label="Escolher planilha (.xlsx)"
              @update:model-value="planilha.previa = null"
            >
            </q-file>
          </div>
        </div>

        <!-- PRÉVIA -->
        <template v-if="planilha.previa">
          <div class="row q-gutter-sm">
            <q-chip class="bg-green-1 text-positive" icon="person_add">
              {{ planilha.previa.alocar.length }} a alocar
            </q-chip>
            <q-chip class="bg-blue-1" icon="swap_horiz">
              {{ planilha.previa.mover.length }} a mover
            </q-chip>
            <q-chip class="bg-orange-1" icon="edit">
              {{ planilha.previa.atualizar.length }} a atualizar
            </q-chip>
            <q-chip v-if="planilha.previa.gerentes?.length" class="bg-blue-1" icon="supervisor_account">
              {{ planilha.previa.gerentes.length }} gerente(s) de setor
            </q-chip>
            <q-chip icon="check">{{ planilha.previa.sem_mudanca }} sem mudança</q-chip>
            <q-chip v-if="planilha.previa.vagas?.length" class="chip-vaga-vazia" icon="event_seat">
              BID: {{ planilha.previa.vagas.length }}
              {{ planilha.previa.vagas.length === 1 ? 'setor muda' : 'setores mudam' }}
            </q-chip>
            <q-chip
              v-if="planilha.previa.erros.length"
              class="bg-red-1 text-negative"
              icon="error"
            >
              {{ planilha.previa.erros.length }} com erro
            </q-chip>
          </div>

          <q-list
            v-if="planilha.previa.erros.length"
            bordered
            dense
            separator
            class="rounded-borders lista-previa"
          >
            <q-item-label header class="text-negative">
              Corrija estas linhas e envie de novo — nada é gravado enquanto houver erro
            </q-item-label>
            <q-item v-for="item in planilha.previa.erros" :key="`e${item.linha}`">
              <q-item-section>
                <q-item-label>Linha {{ item.linha }} · {{ item.chapa }}</q-item-label>
                <q-item-label caption class="text-negative">{{ item.erro }}</q-item-label>
              </q-item-section>
            </q-item>
          </q-list>

          <q-list
            v-else-if="mudancasPrevia.length"
            bordered
            dense
            separator
            class="rounded-borders lista-previa"
          >
            <q-item v-for="item in mudancasPrevia" :key="`${item.tipo}${item.chapa}`">
              <q-item-section avatar>
                <q-icon :name="item.icone" :color="item.cor" />
              </q-item-section>
              <q-item-section>
                <q-item-label>{{ item.nome }} ({{ item.chapa }})</q-item-label>
                <q-item-label caption>{{ item.texto }}</q-item-label>
              </q-item-section>
            </q-item>
          </q-list>

          <div v-else-if="!planilha.previa.vagas?.length" class="text-caption">
            Nada muda com esta planilha.
          </div>

          <q-list
            v-if="!planilha.previa.erros.length && planilha.previa.vagas?.length"
            bordered
            dense
            separator
            class="rounded-borders lista-previa"
          >
            <q-item-label header>Vagas do BID</q-item-label>
            <q-item v-for="item in planilha.previa.vagas" :key="`v${item.setor}`">
              <q-item-section avatar>
                <q-icon name="event_seat" color="primary" />
              </q-item-section>
              <q-item-section>
                <q-item-label>{{ item.setor }}</q-item-label>
                <q-item-label caption>{{ textoPreviaVagas(item) }}</q-item-label>
              </q-item-section>
            </q-item>
          </q-list>
        </template>
      </q-card-section>

      <q-card-actions align="right">
        <q-btn v-close-popup flat label="Fechar" />
        <q-btn
          v-if="!podeAplicar"
          color="primary"
          label="Analisar"
          :disable="!planilha.arquivo"
          :loading="planilha.analisando"
          @click="analisarPlanilha"
        />
        <q-btn
          v-else
          color="positive"
          label="Aplicar"
          :loading="planilha.aplicando"
          @click="aplicarPlanilha"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  carregar,
  chamarApi,
  erro,
  sucesso
} = props.tela

// ============================================================
// PLANILHA: baixar / analisar / aplicar
// ============================================================

const baixando = ref(false)

const planilha = reactive({
  aberto: false,
  arquivo: null,
  previa: null,
  analisando: false,
  aplicando: false
})

function abrirPlanilha() {
  Object.assign(planilha, { aberto: true, arquivo: null, previa: null })
}

function baixarPlanilha() {
  return baixarArquivo('/api/indiretos/planilha', 'alocacao-indiretos.xlsx')
}

async function baixarArquivo(endereco, nome) {
  baixando.value = true
  erro.value = ''
  try {
    const resposta = await fetch(endereco)
    if (!resposta.ok) {
      const dados = await resposta.json().catch(() => ({}))
      throw new Error(dados.erro || 'Erro ao gerar a planilha.')
    }
    const url = URL.createObjectURL(await resposta.blob())
    const link = document.createElement('a')
    link.href = url
    link.download = nome
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  } catch (e) {
    erro.value = e.message || 'Erro ao gerar a planilha.'
  } finally {
    baixando.value = false
  }
}

function corpoArquivo() {
  const corpo = new FormData()
  corpo.append('arquivo', planilha.arquivo)
  return corpo
}

async function analisarPlanilha() {
  planilha.analisando = true
  erro.value = ''
  try {
    planilha.previa = await chamarApi(
      '/api/indiretos/planilha/previa',
      { method: 'POST', body: corpoArquivo() },
      'Erro ao analisar a planilha.'
    )
  } catch (e) {
    planilha.previa = null
    erro.value = e.message
    planilha.aberto = false
  } finally {
    planilha.analisando = false
  }
}

const mudancasPrevia = computed(() => {
  const p = planilha.previa
  if (!p) return []
  return [
    ...p.alocar.map(i => ({
      ...i, tipo: 'a', icone: 'person_add', cor: 'positive',
      texto: `alocar em ${i.setor} · ${i.base} · responsável ${i.responsavel_nome}`
    })),
    ...p.mover.map(i => ({
      ...i, tipo: 'm', icone: 'swap_horiz', cor: 'primary',
      texto: `de ${i.de} para ${i.setor} · ${i.base} · responsável ${i.responsavel_nome}`
    })),
    ...p.atualizar.map(i => ({
      ...i, tipo: 'u', icone: 'edit', cor: 'warning',
      texto: (i.mudancas || []).join(' · ')
    })),
    ...(p.gerentes || []).map(i => ({
      chapa: i.gerente_chapa, nome: i.gerente_nome, tipo: `g${i.setor}`,
      icone: 'supervisor_account', cor: 'primary',
      texto: `gerente do setor ${i.setor}${i.antes ? ` (antes: ${i.antes})` : ''}`
    }))
  ]
})

const podeAplicar = computed(
  () =>
    Boolean(planilha.previa && !planilha.previa.erros.length) &&
    Boolean(mudancasPrevia.value.length || planilha.previa.vagas?.length)
)

async function aplicarPlanilha() {
  planilha.aplicando = true
  erro.value = ''
  sucesso.value = ''
  try {
    const r = await chamarApi(
      '/api/indiretos/planilha/aplicar',
      { method: 'POST', body: corpoArquivo() },
      'Erro ao aplicar a planilha.'
    )
    const bid = r.vagas?.length
      ? `; BID de ${r.vagas.length} ${r.vagas.length === 1 ? 'setor atualizado' : 'setores atualizados'}`
      : ''
    sucesso.value = `Planilha aplicada: ${r.alocados} alocados, ${r.movidos} movidos, ${r.atualizados} atualizados${r.gerentes ? `, ${r.gerentes} gerente(s) de setor` : ''}${bid}.`
    planilha.aberto = false
    await carregar()
  } catch (e) {
    erro.value = e.message
    planilha.aberto = false
  } finally {
    planilha.aplicando = false
  }
}

function textoPreviaVagas(item) {
  const partes = [
    item.antes === item.depois ? `${item.depois} vagas` : `vagas: ${item.antes} → ${item.depois}`,
    item.criadas ? `${item.criadas} ${item.criadas === 1 ? 'nova' : 'novas'}` : '',
    item.removidas ? `${item.removidas} ${item.removidas === 1 ? 'apagada' : 'apagadas'}` : '',
    `${item.ocupadas} ${item.ocupadas === 1 ? 'ocupada' : 'ocupadas'}`,
    item.vazias ? `${item.vazias} ${item.vazias === 1 ? 'vazia' : 'vazias'}` : '',
    item.extras ? `${item.extras} ${item.extras === 1 ? 'extra' : 'extras'}` : ''
  ]
  return partes.filter(Boolean).join(' · ')
}

defineExpose({ abrirPlanilha })
</script>

<style scoped src="../../css/paginas/alocacao-indiretos.css"></style>
