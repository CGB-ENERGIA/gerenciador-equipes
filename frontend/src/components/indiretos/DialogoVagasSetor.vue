<!-- Vagas do setor (BID). -->
<template>
  <q-dialog v-model="vagasSetor.aberto">
    <q-card style="width: 920px; max-width: 96vw">
      <q-card-section class="row items-center no-wrap">
        <q-icon name="event_seat" color="primary" size="26px" class="q-mr-sm" />
        <div>
          <div class="text-h6">Vagas · {{ vagasSetor.setor }}</div>
          <div class="text-caption">
            {{ textoResumoVagas(vagasSetor.setor) || 'Sem vagas no BID ainda' }}
          </div>
        </div>
        <q-space />
        <q-spinner v-if="vagasSetor.salvando" size="18px" color="primary" class="q-mr-sm" />
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>

      <q-separator />

      <q-banner
        v-if="vagasSetor.aviso.texto"
        dense
        rounded
        class="q-mx-md q-mt-sm"
        :class="vagasSetor.aviso.tipo === 'erro' ? 'bg-red-1 text-negative' : 'bg-green-1 text-positive'"
      >
        {{ vagasSetor.aviso.texto }}
      </q-banner>

      <q-card-section class="vagas-dialogo">
        <div class="text-caption q-mb-sm">
          Defina as funções e quantas vagas cada uma tem, todas de uma vez, na ordem do BID
          (arraste pela alça para mudar a ordem), e salve. Para pôr as pessoas nas vagas,
          use "Ocupar" na vaga vazia ou "Pôr na vaga" no extra, no cartão do setor.
        </div>

        <!-- 1) BID: várias funções de uma vez; o nome do cargo sugere as
             funções do cadastro, mas é editável -->
        <div class="vagas-secao__titulo">Vagas previstas (BID)</div>
        <div class="vagas-tabela">
          <div class="vagas-tabela__cabecalho">
            <span class="vagas-tabela__alca" />
            <span class="col">Cargo (BID)</span>
            <span class="vagas-tabela__qtd">Vagas</span>
            <span class="vagas-tabela__ocupadas">Ocupadas</span>
            <span class="vagas-tabela__acao" />
          </div>
          <div
            v-for="linha in vagasSetor.linhas"
            :key="linha.chave"
            class="vagas-tabela__linha"
            :class="{
              'vagas-tabela__linha--apagar': linha.atual && Number(linha.quantidade) === 0,
              'vagas-tabela__linha--arrastando': linhaArrastada === linha,
              'vagas-tabela__linha--alvo': linhaAlvo === linha
            }"
            @dragover="evento => sobreLinha(evento, linha)"
            @dragleave="linhaAlvo === linha && (linhaAlvo = null)"
            @drop.prevent="soltarNaLinha(linha)"
          >
            <!-- arraste pela alça para mudar a ordem do BID -->
            <span
              class="vagas-tabela__alca"
              draggable="true"
              title="Arraste para cima ou para baixo para mudar a ordem do BID"
              @dragstart="evento => iniciarArrasteDaLinha(evento, linha)"
              @dragend="encerrarArrasteDaLinha"
            >
              <q-icon name="drag_indicator" size="20px" />
            </span>
            <q-select
              v-model="linha.funcao"
              outlined
              dense
              use-input
              hide-selected
              fill-input
              input-debounce="0"
              new-value-mode="add-unique"
              class="col"
              placeholder="Escolha ou digite o cargo"
              :options="opcoesFuncaoVaga"
              :disable="vagasSetor.salvando"
              @filter="filtrarFuncoesVaga"
              @input-value="valor => (linha.funcao = valor || null)"
            >
              <template #no-option>
                <q-item>
                  <q-item-section class="text-grey-7">Cargo novo: fica como digitado</q-item-section>
                </q-item>
              </template>
            </q-select>
            <q-input
              v-model.number="linha.quantidade"
              outlined
              dense
              type="number"
              min="0"
              class="vagas-tabela__qtd"
              :disable="vagasSetor.salvando"
            />
            <span class="vagas-tabela__ocupadas">{{ linha.ocupadas || '—' }}</span>
            <q-btn
              flat
              round
              dense
              size="sm"
              icon="delete"
              class="vagas-tabela__acao"
              :aria-label="linha.atual ? 'Apagar as vagas desta função' : 'Tirar a linha'"
              :disable="vagasSetor.salvando"
              @click="removerLinhaDasVagas(linha)"
            >
              <q-tooltip>{{ linha.atual ? 'Zerar (apaga só vagas vazias)' : 'Tirar a linha' }}</q-tooltip>
            </q-btn>
          </div>
        </div>

        <div class="row items-center q-mt-sm">
          <q-btn
            flat
            no-caps
            color="primary"
            label="Adicionar função"
            :disable="vagasSetor.salvando"
            @click="adicionarLinhaDasVagas"
          />
          <q-space />
          <span v-if="problemaDasVagas" class="text-caption text-negative q-mr-sm">
            {{ problemaDasVagas }}
          </span>
          <span v-else class="text-caption q-mr-sm">Total: {{ totalDaTabela }}</span>
          <q-btn
            color="primary"
            no-caps
            label="Salvar vagas"
            :disable="!vagasMudaram || Boolean(problemaDasVagas)"
            :loading="vagasSetor.salvando"
            @click="salvarDefinicaoDasVagas"
          />
        </div>

      </q-card-section>

      <q-card-actions align="right">
        <q-btn v-close-popup flat label="Fechar" />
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
  funcoes,
  normalizarTexto,
  textoResumoVagas,
  vagas,
  vagasDoSetorPorFuncao
} = props.tela

// ============================================================
// VAGAS DO SETOR (BID): quantidade por função e quem ocupa cada uma
// ============================================================

// linhas: a tabela do BID que se edita de uma vez ({ chave, atual, funcao,
// quantidade, ocupadas }); atual = nome de hoje ('' = função nova)
// aviso: mostrado dentro do diálogo (o banner da página fica atrás dele)
const vagasSetor = reactive({
  aberto: false,
  setor: '',
  linhas: [],
  salvando: false,
  aviso: { tipo: '', texto: '' }
})

const opcoesFuncaoVaga = ref([])

let proximaChaveLinha = 0

const funcoesDasVagas = computed(() => vagasDoSetorPorFuncao(vagasSetor.setor))

function linhaDaTabela(atual = '', quantidade = 1, ocupadas = 0) {
  return { chave: ++proximaChaveLinha, atual, funcao: atual || null, quantidade, ocupadas }
}

// a tabela parte do BID de hoje; setor sem BID começa com uma linha em branco
function montarLinhasDasVagas() {
  const linhas = funcoesDasVagas.value.map(f =>
    linhaDaTabela(f.funcao, f.vagas.length, f.vagas.filter(v => v.ocupante).length)
  )
  vagasSetor.linhas = linhas.length ? linhas : [linhaDaTabela()]
}

function abrirVagasDoSetor(setor) {
  opcoesFuncaoVaga.value = sugestoesDeCargo.value
  Object.assign(vagasSetor, { aberto: true, setor, salvando: false, aviso: { tipo: '', texto: '' } })
  montarLinhasDasVagas()
}

function adicionarLinhaDasVagas() {
  vagasSetor.linhas.push(linhaDaTabela())
}

// função que já existe vai a 0 (apaga as vagas vazias); linha nova sai da tabela
function removerLinhaDasVagas(linha) {
  if (linha.atual) linha.quantidade = 0
  else vagasSetor.linhas = vagasSetor.linhas.filter(l => l !== linha)
}

// Nome do cargo da vaga: sugere as funções do cadastro e as que já estão no
// BID, mas é texto livre (o BID pode usar um nome que o cadastro não tem)
const sugestoesDeCargo = computed(() =>
  [...new Set([...funcoes.value, ...vagas.value.map(v => v.funcao)])].sort((a, b) =>
    a.localeCompare(b, 'pt-BR')
  )
)

function cargoDigitado(valor) {
  return String(valor || '').trim().replace(/\s+/g, ' ').toUpperCase()
}

// primeiro os que começam com o texto, depois os que o contêm; a primeira
// já fica marcada (Enter completa com ela) e o texto continua editável
function filtrarFuncoesVaga(texto, atualizar) {
  atualizar(
    () => {
      const termo = normalizarTexto(texto)
      if (!termo) {
        opcoesFuncaoVaga.value = sugestoesDeCargo.value
        return
      }
      const comecam = []
      const contem = []
      for (const funcao of sugestoesDeCargo.value) {
        const nome = normalizarTexto(funcao)
        if (nome.startsWith(termo)) comecam.push(funcao)
        else if (nome.includes(termo)) contem.push(funcao)
      }
      opcoesFuncaoVaga.value = [...comecam, ...contem]
    },
    campo => {
      if (texto && campo.options.length) {
        campo.setOptionIndex(-1)
        campo.moveOptionSelection(1, true)
      }
    }
  )
}

// linhas que vão para o servidor: as em branco (sem cargo) de função nova são ignoradas
const linhasParaSalvar = computed(() =>
  vagasSetor.linhas
    .filter(l => l.atual || cargoDigitado(l.funcao))
    .map(l => ({ atual: l.atual, funcao: cargoDigitado(l.funcao), quantidade: Number(l.quantidade) }))
)

const problemaDasVagas = computed(() => {
  const linhas = linhasParaSalvar.value
  if (linhas.some(l => !l.funcao)) return 'Preencha o nome do cargo de todas as linhas.'
  if (linhas.some(l => !Number.isInteger(l.quantidade) || l.quantidade < 0)) {
    return 'A quantidade precisa ser um número inteiro (0 apaga as vagas).'
  }
  const nomes = linhas.filter(l => l.quantidade > 0 || l.atual).map(l => l.funcao)
  const repetido = nomes.find((n, i) => nomes.indexOf(n) !== i)
  if (repetido) return `${repetido} aparece em mais de uma linha: junte numa só.`
  return ''
})

const vagasMudaram = computed(() => {
  const hoje = new Map(funcoesDasVagas.value.map(f => [f.funcao, f.vagas.length]))
  const ordemDeHoje = funcoesDasVagas.value.map(f => f.funcao).join('|')
  const ordemDaTabela = vagasSetor.linhas.filter(l => l.atual).map(l => l.atual).join('|')
  return (
    ordemDaTabela !== ordemDeHoje ||
    linhasParaSalvar.value.some(
      l => !l.atual || l.funcao !== l.atual || l.quantidade !== hoje.get(l.atual)
    )
  )
})

// ---------- arrastar o cargo para cima ou para baixo (ordem do BID)
const linhaArrastada = ref(null)

const linhaAlvo = ref(null)

function iniciarArrasteDaLinha(evento, linha) {
  linhaArrastada.value = linha
  evento.dataTransfer.effectAllowed = 'move'
  evento.dataTransfer.setData('text/plain', linha.funcao || '')
}

function sobreLinha(evento, linha) {
  if (!linhaArrastada.value || linhaArrastada.value === linha) return
  evento.preventDefault()
  evento.dataTransfer.dropEffect = 'move'
  linhaAlvo.value = linha
}

function soltarNaLinha(linha) {
  const origem = linhaArrastada.value
  linhaArrastada.value = null
  linhaAlvo.value = null
  if (!origem || origem === linha) return
  const lista = vagasSetor.linhas.filter(l => l !== origem)
  const destino = vagasSetor.linhas.indexOf(linha) > vagasSetor.linhas.indexOf(origem)
    ? lista.indexOf(linha) + 1
    : lista.indexOf(linha)
  lista.splice(destino, 0, origem)
  vagasSetor.linhas = lista
}

function encerrarArrasteDaLinha() {
  linhaArrastada.value = null
  linhaAlvo.value = null
}

const totalDaTabela = computed(() =>
  linhasParaSalvar.value.reduce((soma, l) => soma + (l.quantidade > 0 ? l.quantidade : 0), 0)
)

async function salvarDefinicaoDasVagas() {
  // função nova com 0 vagas não precisa ir
  const linhas = linhasParaSalvar.value.filter(l => l.atual || l.quantidade > 0)
  if (!linhas.length || problemaDasVagas.value) return
  if (
    await salvarNasVagas(
      '/api/indiretos/vagas/definir',
      { setor: vagasSetor.setor, linhas },
      `${vagasSetor.setor}: BID salvo, ${totalDaTabela.value} ${totalDaTabela.value === 1 ? 'vaga' : 'vagas'}.`
    )
  ) {
    montarLinhasDasVagas()
  }
}

async function salvarNasVagas(url, corpo, mensagem) {
  vagasSetor.salvando = true
  vagasSetor.aviso = { tipo: '', texto: '' }
  try {
    await chamarApi(
      url,
      { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) },
      'Não foi possível salvar as vagas.'
    )
    vagasSetor.aviso = { tipo: 'ok', texto: mensagem }
    await carregar()
    return true
  } catch (e) {
    vagasSetor.aviso = { tipo: 'erro', texto: e.message }
    return false
  } finally {
    vagasSetor.salvando = false
  }
}

defineExpose({ abrirVagasDoSetor })
</script>

<style scoped src="../../css/paginas/alocacao-indiretos.css"></style>
