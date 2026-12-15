<!-- Detalhe da planilha de usuários. -->
<template>
  <q-dialog v-model="dialogDetalheLoteUsuarios">
    <q-card style="width: 820px; max-width: 94vw">
      <q-card-section class="row items-center q-py-sm">
        <div class="text-h6">{{ tituloDetalheLoteUsuarios }}</div>
        <q-space />
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>

      <q-separator />

      <q-card-section class="q-pa-none" style="max-height: 62vh; overflow: auto">
        <q-markup-table flat dense separator="horizontal" class="tabela-detalhe">
          <thead>
            <tr v-if="detalheLoteUsuarios === 'criados'">
              <th
                v-for="coluna in COLUNAS_LOTE_USUARIOS_CRIADOS"
                :key="coluna.chave"
                class="text-left col-ordenavel"
                @click="ordenarLote(coluna.chave)"
              >
                {{ coluna.rotulo }}
                <q-icon
                  v-if="ordenacaoLote.coluna === coluna.chave"
                  :name="ordenacaoLote.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                  size="14px"
                  class="q-ml-xs"
                />
              </th>
            </tr>
            <tr v-else-if="detalheLoteUsuarios === 'atualizados'">
              <th
                v-for="coluna in COLUNAS_LOTE_USUARIOS_ATUALIZADOS"
                :key="coluna.chave"
                class="text-left"
                :class="coluna.ordenavel ? 'col-ordenavel' : ''"
                @click="coluna.ordenavel && ordenarLote(coluna.chave)"
              >
                {{ coluna.rotulo }}
                <q-icon
                  v-if="ordenacaoLote.coluna === coluna.chave"
                  :name="ordenacaoLote.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                  size="14px"
                  class="q-ml-xs"
                />
              </th>
            </tr>
            <tr v-else>
              <th
                v-for="coluna in COLUNAS_LOTE_USUARIOS_ERROS"
                :key="coluna.chave"
                class="text-left col-ordenavel"
                @click="ordenarLote(coluna.chave)"
              >
                {{ coluna.rotulo }}
                <q-icon
                  v-if="ordenacaoLote.coluna === coluna.chave"
                  :name="ordenacaoLote.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                  size="14px"
                  class="q-ml-xs"
                />
              </th>
            </tr>
          </thead>

          <tbody v-if="detalheLoteUsuarios === 'criados'">
            <tr v-for="item in criadosLoteOrdenados" :key="item.linha">
              <td>{{ item.linha }}</td>
              <td>{{ item.usuario }}</td>
              <td>{{ item.nome }}</td>
              <td>{{ item.nivel_rotulo }}</td>
              <td>{{ item.ativo ? 'Ativo' : 'Desativado' }}</td>
            </tr>
          </tbody>

          <!--
            Igual ao detalhe de colaboradores atualizados: ordenar por
            Campo/De/Para exibe uma linha por mudança (achatada); nas
            demais colunas (ou sem ordenação) agrupa por usuário.
          -->
          <tbody
            v-else-if="detalheLoteUsuarios === 'atualizados' && loteUsuariosOrdenaPorMudanca"
          >
            <tr v-for="(linha, indice) in loteUsuariosLinhasFlatOrdenadas" :key="indice">
              <td>{{ linha.linha }}</td>
              <td>{{ linha.usuario }}</td>
              <td>{{ linha.nome }}</td>
              <td class="text-weight-medium">{{ linha.campo }}</td>
              <td class="text-grey-7">{{ linha.de }}</td>
              <td class="text-positive text-weight-medium">{{ linha.para }}</td>
            </tr>
          </tbody>

          <tbody v-else-if="detalheLoteUsuarios === 'atualizados'">
            <template
              v-for="item in atualizadosLoteOrdenados"
              :key="item.linha"
            >
              <tr
                v-for="(mudanca, indice) in item.mudancas"
                :key="`${item.linha}-${indice}`"
                :class="indice === 0 ? 'linha-inicio-grupo' : ''"
              >
                <td>{{ indice === 0 ? item.linha : '' }}</td>
                <td>{{ indice === 0 ? item.usuario : '' }}</td>
                <td>{{ indice === 0 ? item.nome : '' }}</td>
                <td class="text-weight-medium">{{ mudanca.campo }}</td>
                <td class="text-grey-7">{{ mudanca.de }}</td>
                <td class="text-positive text-weight-medium">{{ mudanca.para }}</td>
              </tr>
            </template>
          </tbody>

          <tbody v-else>
            <tr v-for="(item, indice) in errosLoteOrdenados" :key="indice">
              <td>{{ item.linha }}</td>
              <td>{{ item.usuario || '—' }}</td>
              <td class="text-negative">{{ item.erro }}</td>
            </tr>
          </tbody>
        </q-markup-table>
      </q-card-section>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { computed, ref } from 'vue'
import { ordenarLista } from '../../utils/ordenacaoTabela'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  chipsLoteUsuarios,
  ordenacaoLote,
  ordenarLote,
  planoUsuarios,
  resetarOrdenacaoLote
} = props.tela

// ------------------------------------------------------------
// Detalhe do lote de usuários — mesmo padrão de "Atualizar cadastro de
// colaboradores": chips resumem, um diálogo à parte mostra a tabela.
// ------------------------------------------------------------

const dialogDetalheLoteUsuarios = ref(false)

const detalheLoteUsuarios = ref('criados')

const TITULOS_DETALHE_LOTE_USUARIOS = {
  criados: 'Usuários novos',
  atualizados: 'Usuários atualizados (de → para)',
  erros: 'Linhas com erro'
}

const tituloDetalheLoteUsuarios = computed(
  () => TITULOS_DETALHE_LOTE_USUARIOS[detalheLoteUsuarios.value] || 'Detalhes'
)

function abrirDetalheLoteUsuarios(tipo) {
  const chip = chipsLoteUsuarios.value.find(item => item.tipo === tipo)

  if (!chip?.total) {
    return
  }

  detalheLoteUsuarios.value = tipo
  resetarOrdenacaoLote()
  dialogDetalheLoteUsuarios.value = true
}

const COLUNAS_LOTE_USUARIOS_CRIADOS = [
  { chave: 'linha', rotulo: 'Linha' },
  { chave: 'usuario', rotulo: 'Usuário' },
  { chave: 'nome', rotulo: 'Nome' },
  { chave: 'nivel_rotulo', rotulo: 'Nível' },
  { chave: 'ativo', rotulo: 'Situação' }
]

const COLUNAS_LOTE_USUARIOS_ERROS = [
  { chave: 'linha', rotulo: 'Linha' },
  { chave: 'usuario', rotulo: 'Usuário' },
  { chave: 'erro', rotulo: 'Erro' }
]

// Campo/De/Para não são ordenáveis aqui: cada mudança é por usuário, não
// por colaborador — ordenar por essas colunas troca para a lista achatada
// (loteUsuariosLinhasFlatOrdenadas), que já cobre esse caso.
const COLUNAS_LOTE_USUARIOS_ATUALIZADOS = [
  { chave: 'linha', rotulo: 'Linha', ordenavel: true },
  { chave: 'usuario', rotulo: 'Usuário', ordenavel: true },
  { chave: 'nome', rotulo: 'Nome', ordenavel: true },
  { chave: 'campo', rotulo: 'Campo', ordenavel: true },
  { chave: 'de', rotulo: 'De', ordenavel: true },
  { chave: 'para', rotulo: 'Para', ordenavel: true }
]

const EXTRATORES_LOTE_CRIADOS = {
  linha: item => item.linha,
  usuario: item => item.usuario,
  nome: item => item.nome,
  nivel_rotulo: item => item.nivel_rotulo,
  ativo: item => item.ativo
}

const criadosLoteOrdenados = computed(() => {
  const extrair = EXTRATORES_LOTE_CRIADOS[ordenacaoLote.coluna]
  const lista = planoUsuarios.value?.criar || []
  return extrair ? ordenarLista(lista, extrair, ordenacaoLote) : lista
})

const EXTRATORES_LOTE_ERROS = {
  linha: item => item.linha,
  usuario: item => item.usuario,
  erro: item => item.erro
}

const errosLoteOrdenados = computed(() => {
  const extrair = EXTRATORES_LOTE_ERROS[ordenacaoLote.coluna]
  const lista = planoUsuarios.value?.erros || []
  return extrair ? ordenarLista(lista, extrair, ordenacaoLote) : lista
})

const EXTRATORES_LOTE_ATUALIZADOS = {
  linha: item => item.linha,
  usuario: item => item.usuario,
  nome: item => item.nome
}

const atualizadosLoteOrdenados = computed(() => {
  const extrair = EXTRATORES_LOTE_ATUALIZADOS[ordenacaoLote.coluna]
  const lista = planoUsuarios.value?.atualizar || []
  return extrair ? ordenarLista(lista, extrair, ordenacaoLote) : lista
})

// Igual ao detalhe de colaboradores: ordenar por Campo/De/Para só faz
// sentido linha a linha (por mudança), quebrando o agrupamento por usuário.
const COLUNAS_LOTE_POR_MUDANCA = ['campo', 'de', 'para']

const loteUsuariosOrdenaPorMudanca = computed(() =>
  COLUNAS_LOTE_POR_MUDANCA.includes(ordenacaoLote.coluna)
)

const loteUsuariosLinhasFlat = computed(() => {
  const linhas = []

  ;(planoUsuarios.value?.atualizar || []).forEach(item => {
    (item.mudancas || []).forEach(mudanca => {
      linhas.push({
        linha: item.linha,
        usuario: item.usuario,
        nome: item.nome,
        campo: mudanca.campo,
        de: mudanca.de,
        para: mudanca.para
      })
    })
  })

  return linhas
})

const EXTRATORES_LOTE_POR_MUDANCA = {
  campo: linha => linha.campo,
  de: linha => linha.de,
  para: linha => linha.para
}

const loteUsuariosLinhasFlatOrdenadas = computed(() => {
  const extrair = EXTRATORES_LOTE_POR_MUDANCA[ordenacaoLote.coluna]
  return extrair
    ? ordenarLista(loteUsuariosLinhasFlat.value, extrair, ordenacaoLote)
    : loteUsuariosLinhasFlat.value
})

defineExpose({ abrirDetalheLoteUsuarios })
</script>

<style scoped src="../../css/paginas/usuarios.css"></style>
