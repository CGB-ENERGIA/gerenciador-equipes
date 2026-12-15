<!-- Alocar ou mover uma pessoa. -->
<template>
  <q-dialog v-model="alocacao.aberto">
    <q-card style="width: 520px; max-width: 94vw">
      <q-card-section class="row items-center">
        <q-icon
          :name="alocacao.modo === 'setor' ? 'person_add' : 'apartment'"
          color="primary"
          size="26px"
          class="q-mr-sm"
        />
        <div class="text-h6">{{ tituloAlocacao }}</div>
        <q-space />
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>

      <q-separator />

      <q-card-section class="q-gutter-md">
        <div v-if="alocacao.modo === 'pessoa' && pessoaAlocacao" class="pessoa-fixa">
          <div class="q-ml-sm">
            <div class="text-weight-medium">{{ pessoaAlocacao.nome }}</div>
            <div class="text-caption">
              {{ pessoaAlocacao.chapa }} · {{ pessoaAlocacao.funcao }}
              <template v-if="pessoaAlocacao.base_cadastro">
                · cadastro em {{ pessoaAlocacao.base_cadastro }}
              </template>
            </div>
          </div>
        </div>

        <q-select
          v-else
          v-model="alocacao.chapa"
          outlined
          dense
          emit-value
          map-options
          use-input
          input-debounce="0"
          label="Indireto *"
          :options="opcoesPessoas"
          @filter="filtrarPessoas"
        >
          <template #option="scope">
            <q-item v-bind="scope.itemProps">
              <q-item-section>
                <q-item-label>{{ scope.opt.nome }}</q-item-label>
                <q-item-label caption>
                  {{ scope.opt.value }} · {{ scope.opt.funcao }}
                </q-item-label>
              </q-item-section>
            </q-item>
          </template>
          <template #no-option>
            <q-item>
              <q-item-section class="text-grey-7">Ninguém sem setor encontrado</q-item-section>
            </q-item>
          </template>
        </q-select>

        <div class="row q-col-gutter-sm">
          <div class="col-12 col-sm-7">
            <!-- escolhe um setor existente ou digita um novo -->
            <q-select
              v-model="alocacao.setor"
              outlined
              dense
              use-input
              hide-selected
              fill-input
              input-debounce="0"
              new-value-mode="add-unique"
              label="Setor *"
              :options="opcoesSetorDialogo"
              :readonly="alocacao.modo === 'setor'"
              @filter="filtrarSetores"
              @input-value="valor => (alocacao.setorDigitado = valor)"
            >
            </q-select>
          </div>

          <div class="col-12 col-sm-5">
            <q-select
              v-if="alocandoGerente"
              v-model="alocacao.basesGerente"
              outlined
              dense
              multiple
              use-chips
              clearable
              options-dense
              label="Bases"
              hint="Vazio: fica acima de todos"
              :options="bases"
            >
            </q-select>
            <q-select
              v-else
              v-model="alocacao.base"
              outlined
              dense
              label="Base *"
              :options="bases"
            >
            </q-select>
          </div>
        </div>

        <!-- vaga do BID: só quando o setor já tem vagas -->
        <q-select
          v-if="setorEscolhidoTemBid"
          v-model="alocacao.vagaId"
          outlined
          dense
          emit-value
          map-options
          label="Vaga do BID"
          :options="opcoesVagaDialogo"
        >
          <template #option="scope">
            <q-item v-bind="scope.itemProps">
              <q-item-section>
                <q-item-label>{{ scope.opt.label }}</q-item-label>
                <q-item-label caption>{{ scope.opt.caption }}</q-item-label>
              </q-item-section>
            </q-item>
          </template>
        </q-select>

        <!-- subsetor: opcional; não aparece nos cartões, só no filtro e no organograma -->
        <q-select
          v-model="alocacao.subsetor"
          outlined
          dense
          use-input
          hide-selected
          fill-input
          clearable
          input-debounce="0"
          new-value-mode="add-unique"
          label="Subsetor (opcional)"
          :hint="dicaSubsetor"
          :options="opcoesSubsetorDialogo"
          @filter="filtrarSubsetores"
          @input-value="valor => digitarSubsetor(alocacao, valor)"
          @clear="digitarSubsetor(alocacao, '')"
        >
        </q-select>

        <q-select
          v-model="alocacao.responsavelChapa"
          outlined
          dense
          emit-value
          map-options
          use-input
          hide-selected
          fill-input
          input-debounce="0"
          :label="alocandoGerente ? 'Responsável' : 'Responsável *'"
          :clearable="alocandoGerente"
          :hint="alocandoGerente ? 'Vazio: fica acima de todos' : undefined"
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
          <template #no-option>
            <q-item>
              <q-item-section class="text-grey-7">
                Digite parte do nome ou a chapa
              </q-item-section>
            </q-item>
          </template>
        </q-select>

        <!-- função mostrada na página: só as que já existem no cadastro -->
        <q-select
          v-model="alocacao.funcao"
          outlined
          dense
          use-input
          hide-selected
          fill-input
          clearable
          input-debounce="0"
          label="Função"
          placeholder="Comece a digitar..."
          :options="opcoesFuncao"
          :hint="
            pessoaAlocacao
              ? `Só nesta página; no cadastro é ${pessoaAlocacao.funcao || 'sem função'}.`
              : 'Vazio: a do cadastro.'
          "
          @filter="filtrarFuncoes"
        >
          <template #no-option>
            <q-item>
              <q-item-section class="text-grey-7">Nenhuma função encontrada</q-item-section>
            </q-item>
          </template>
        </q-select>

        <q-input
          v-model="alocacao.observacao"
          outlined
          dense
          autogrow
          label="Observação (opcional)"
        >
        </q-input>

        <q-banner v-if="setorNovo" dense rounded class="bg-blue-1">
          <template #avatar><q-icon name="add_circle" color="primary" /></template>
          {{ setorEscolhido }} é um setor novo: ele aparece na tela assim que
          esta pessoa for alocada.
        </q-banner>
      </q-card-section>

      <q-card-actions align="right">
        <q-btn
          v-if="alocacao.modo === 'pessoa' && pessoaAlocacao?.alocacao"
          flat
          no-caps
          color="negative"
          label="Tirar do setor"
          @click="removerDoSetor(pessoaAlocacao)"
        />
        <q-space />
        <q-btn v-close-popup flat label="Cancelar" />
        <q-btn
          color="primary"
          label="Salvar"
          :disable="!alocacaoCompleta"
          :loading="salvando"
          @click="confirmarAlocacao"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useConfirmacao } from '../../composables/useConfirmacao'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  SETOR_GERENCIA,
  alocacao,
  alocadoPorChapa,
  alocados,
  avisoOrganograma,
  bases,
  carregar,
  chamarApi,
  digitarSubsetor,
  erro,
  filtrarResponsaveis,
  funcaoExibida,
  funcoes,
  nomeCurto,
  normalizarTexto,
  opcoesResponsavelSelect,
  opcoesVagaDialogo,
  organograma,
  pessoaAlocacao,
  pessoas,
  podeNoSetor,
  salvando,
  setorEscolhido,
  setoresComBid,
  subsetorEfetivo,
  sucesso,
  termoResponsavel
} = props.tela

const { confirmar } = useConfirmacao()

const nomesSetores = computed(() =>
  [...new Set(alocados.value.map(p => p.alocacao.setor))].sort((a, b) =>
    a.localeCompare(b, 'pt-BR')
  )
)

const termoPessoa = ref('')

const termoSetor = ref('')

const tituloAlocacao = computed(() => {
  if (alocacao.modo === 'setor') return `Adicionar em ${alocacao.setor}`
  return pessoaAlocacao.value?.alocacao ? 'Editar colaborador' : 'Alocar em um setor'
})

const opcoesPessoas = computed(() => {
  const termo = termoPessoa.value.toLowerCase()
  return pessoas.value
    .filter(p => !p.alocacao)
    .filter(p => !termo || `${p.nome} ${p.chapa}`.toLowerCase().includes(termo))
    .slice(0, 80)
    .map(p => ({ label: `${p.nome} (${p.chapa})`, value: p.chapa, nome: p.nome, funcao: p.funcao }))
})

function filtrarPessoas(termo, atualizar) {
  atualizar(() => {
    termoPessoa.value = termo || ''
  })
}

const opcoesSetorDialogo = computed(() => {
  const termo = termoSetor.value.toLowerCase()
  return nomesSetores.value.filter(
    nome => podeNoSetor(nome) && (!termo || nome.toLowerCase().includes(termo))
  )
})

function filtrarSetores(termo, atualizar) {
  atualizar(() => {
    termoSetor.value = termo || ''
  })
}

const alocandoGerente = computed(() => setorEscolhido.value === SETOR_GERENCIA)

// subsetores que já existem no setor escolhido (pode digitar um novo)
const termoSubsetor = ref('')

const opcoesSubsetorDialogo = computed(() => {
  const termo = termoSubsetor.value.toLowerCase()
  const nomes = new Set(
    alocados.value
      .filter(p => p.alocacao.setor === setorEscolhido.value && p.alocacao.subsetor)
      .map(p => p.alocacao.subsetor)
  )
  return [...nomes]
    .sort((a, b) => a.localeCompare(b, 'pt-BR'))
    .filter(nome => !termo || nome.toLowerCase().includes(termo))
})

function filtrarSubsetores(termo, atualizar) {
  atualizar(() => {
    termoSubsetor.value = termo || ''
  })
}

// campo vazio: mostra o que a pessoa herda do responsável escolhido
const dicaSubsetor = computed(() => {
  const chefe = alocadoPorChapa.value.get(alocacao.responsavelChapa)
  const herdado =
    chefe && chefe.alocacao.setor === setorEscolhido.value ? subsetorEfetivo(chefe) : ''
  if (herdado && !subsetorEscolhido.value) {
    return `Herdado de ${nomeCurto(chefe.nome)}: ${herdado}. Preencha só para usar outro.`
  }
  return ''
})

// como no setor: vale o texto digitado mesmo sem Enter
const subsetorEscolhido = computed(() =>
  String(alocacao.subsetor || alocacao.subsetorDigitado || '')
    .trim()
    .replace(/\s+/g, ' ')
    .toUpperCase()
)

const setorNovo = computed(
  () => Boolean(setorEscolhido.value) && !nomesSetores.value.includes(setorEscolhido.value)
)

const alocacaoCompleta = computed(() =>
  Boolean(
    alocacao.chapa &&
      setorEscolhido.value &&
      (alocandoGerente.value || (alocacao.base && alocacao.responsavelChapa))
  )
)

function abrirAlocacao(pessoa) {
  termoResponsavel.value = ''
  termoSetor.value = ''
  opcoesFuncao.value = funcoes.value
  const atual = pessoa.alocacao
  Object.assign(alocacao, {
    aberto: true,
    modo: 'pessoa',
    chapa: pessoa.chapa,
    setor: atual?.setor || null,
    setorDigitado: '',
    base: atual?.base || null,
    basesGerente: [...(atual?.bases_responsavel || [])],
    responsavelChapa: atual?.responsavel_chapa || null,
    funcao: funcaoExibida(pessoa) || null,
    subsetor: atual?.subsetor || null,
    subsetorDigitado: '',
    observacao: atual?.observacao || '',
    vagaId: atual?.vaga_id || null
  })
}

function abrirAdicionarNoSetor(nomeSetor) {
  termoPessoa.value = ''
  termoResponsavel.value = ''
  opcoesFuncao.value = funcoes.value
  Object.assign(alocacao, {
    aberto: true,
    modo: 'setor',
    chapa: null,
    setor: nomeSetor,
    setorDigitado: '',
    base: null,
    basesGerente: [],
    responsavelChapa: null,
    funcao: null,
    subsetor: null,
    subsetorDigitado: '',
    observacao: '',
    vagaId: null
  })
}

async function confirmarAlocacao() {
  salvando.value = true
  erro.value = ''
  sucesso.value = ''
  try {
    await chamarApi(
      '/api/indiretos/alocar',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          chapa: alocacao.chapa,
          setor: setorEscolhido.value,
          // gerente: a base dele é a que ele cuida (abaixo), não onde está
          base: alocandoGerente.value ? '' : alocacao.base,
          responsavel_chapa: alocacao.responsavelChapa,
          // vazio ou igual à do cadastro: o servidor volta a usar a do cadastro
          funcao: alocacao.funcao || '',
          subsetor: subsetorEscolhido.value,
          observacao: alocacao.observacao,
          vaga_id: setorEscolhidoTemBid.value ? alocacao.vagaId : null
        })
      },
      'Não foi possível alocar.'
    )
    if (alocandoGerente.value) {
      await chamarApi(
        '/api/indiretos/responsavel-base',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ chapa: alocacao.chapa, bases: alocacao.basesGerente || [] })
        },
        'Não foi possível salvar as bases do gerente.'
      )
    }
    const onde = alocandoGerente.value ? alocacao.basesGerente || [] : [alocacao.base]
    sucesso.value = `${pessoaAlocacao.value?.nome || 'Indireto'} salvo em ${[setorEscolhido.value, ...onde].join(' · ')}.`
    alocacao.aberto = false
    // aberto pela visão geral: o aviso da página ficaria atrás do organograma
    if (organograma.aberto) avisoOrganograma.value = { tipo: 'ok', texto: sucesso.value }
    await carregar()
  } catch (e) {
    erro.value = e.message
    if (organograma.aberto) avisoOrganograma.value = { tipo: 'erro', texto: e.message }
  } finally {
    salvando.value = false
  }
}

async function removerDoSetor(pessoa) {
  const { setor, base } = pessoa.alocacao
  if (
    !(await confirmar(`Tirar ${pessoa.nome} do setor ${setor} (${base})?`, {
      textoConfirmar: 'Tirar do setor'
    }))
  ) {
    return
  }
  erro.value = ''
  sucesso.value = ''
  try {
    await chamarApi(
      `/api/indiretos/alocacao/${encodeURIComponent(pessoa.chapa)}`,
      { method: 'DELETE' },
      'Não foi possível tirar do setor.'
    )
    sucesso.value = `${pessoa.nome} saiu de ${setor} · ${base}.`
    alocacao.aberto = false
    await carregar()
  } catch (e) {
    erro.value = e.message
  }
}

const setorEscolhidoTemBid = computed(() => setoresComBid.value.has(setorEscolhido.value))

const opcoesFuncao = ref([])

// Sugere enquanto digita: primeiro as funções que COMEÇAM com o texto, depois
// as que o contêm; a primeira já fica marcada, e Enter completa com ela.
function filtrarFuncoes(texto, atualizar) {
  atualizar(
    () => {
      const termo = normalizarTexto(texto)
      if (!termo) {
        opcoesFuncao.value = funcoes.value
        return
      }
      const comecam = []
      const contem = []
      for (const funcao of funcoes.value) {
        const nome = normalizarTexto(funcao)
        if (nome.startsWith(termo)) comecam.push(funcao)
        else if (nome.includes(termo)) contem.push(funcao)
      }
      opcoesFuncao.value = [...comecam, ...contem]
    },
    campo => {
      if (texto && campo.options.length) {
        campo.setOptionIndex(-1)
        campo.moveOptionSelection(1, true)
      }
    }
  )
}

defineExpose({ abrirAlocacao, abrirAdicionarNoSetor })
</script>

<style scoped src="../../css/paginas/alocacao-indiretos.css"></style>
