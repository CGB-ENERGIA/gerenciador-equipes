<template>
  <q-layout view="hHh Lpr lFf">
    <MarcaDaguaFundo />

    <CabecalhoApp titulo="Indiretos" :carregando="carregando" @atualizar="carregar" />

    <q-page-container>
      <q-page class="q-pa-md">
        <!-- ================================================== -->
        <!-- CABEÇALHO -->
        <!-- ================================================== -->

        <div class="row items-end q-col-gutter-md q-mb-md">
          <div class="col">
            <div class="text-h5">Alocação de Indiretos</div>
            <div class="text-subtitle2 text-grey-7">
              Pessoal indireto por setor, base e responsável, com as vagas do BID
            </div>
          </div>

          <!-- um botão só: o diálogo baixa a planilha atual e recebe a preenchida -->
          <div v-if="podeEditar" class="col-auto">
            <q-btn
              class="btn-exportar"
              color="positive"
              text-color="white"
              no-caps
              label="Planilha"
              @click="abrirPlanilha"
            />
          </div>
        </div>

        <q-banner v-if="erro" class="bg-red-1 text-negative q-mb-md" rounded>
          {{ erro }}
        </q-banner>

        <q-banner v-if="sucesso" class="bg-green-1 text-positive q-mb-md" rounded>
          {{ sucesso }}
        </q-banner>

        <!-- ================================================== -->
        <!-- FILTROS -->
        <!-- ================================================== -->

        <q-card flat bordered class="q-mb-md barra-filtros">
          <q-card-section>
            <div class="row items-center q-col-gutter-md">
              <div class="col-12 col-sm-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="filtroBases"
                  :options="opcoesBases"
                  icon="place"
                  label="Base"
                  @update:model-value="v => (filtroBases = proximaSelecaoMultipla(filtroBases, v, TODOS))"
                />
              </div>

              <div class="col-12 col-sm-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="filtroSetores"
                  :options="opcoesSetores"
                  icon="apartment"
                  label="Setor"
                  @update:model-value="v => (filtroSetores = proximaSelecaoMultipla(filtroSetores, v, TODOS))"
                />
              </div>

              <div class="col-12 col-sm-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="filtroSubsetores"
                  :options="opcoesSubsetores"
                  icon="account_tree"
                  label="Subsetor"
                  @update:model-value="
                    v => (filtroSubsetores = proximaSelecaoMultipla(filtroSubsetores, v, TODOS))
                  "
                />
              </div>

              <div class="col-12 col-sm-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="filtroResponsaveis"
                  :options="opcoesResponsaveis"
                  icon="supervisor_account"
                  label="Responsável"
                  @update:model-value="
                    v => (filtroResponsaveis = proximaSelecaoMultipla(filtroResponsaveis, v, TODOS))
                  "
                />
              </div>

              <div class="col-auto">
                <q-btn
                  flat
                  dense
                  rounded
                  no-caps
                  label="Limpar filtros"
                  color="grey-8"
                  @click="limparFiltros"
                />
              </div>
            </div>

            <q-separator class="q-my-md" />

            <div class="row items-center q-col-gutter-md q-mt-none">
              <div class="col-12 col-md-4">
                <q-input
                  v-model="busca"
                  debounce="200"
                  outlined
                  dense
                  clearable
                  placeholder="Nome, chapa ou função..."
                >
                  <template #prepend>
                    <q-icon name="search" />
                  </template>
                </q-input>
              </div>
              <q-space />
              <div class="col-auto">
                <q-btn
                  color="primary"
                  no-caps
                  label="Organograma geral"
                  @click="abrirVisaoGeral"
                />
              </div>
            </div>
          </q-card-section>
        </q-card>

        <!-- ================================================== -->
        <!-- INDICADORES (pessoas e vagas do BID) -->
        <!-- ================================================== -->

        <!-- uma linha de números; clicar num deles filtra (de novo, limpa) -->
        <div class="faixa-indicadores q-mb-md">
          <button
            v-for="indicador in indicadores"
            :key="indicador.chave"
            type="button"
            class="faixa-indicadores__item"
            :class="[
              `faixa-indicadores__item--${indicador.chave || 'todos'}`,
              { 'faixa-indicadores__item--ativo': filtroStatus === indicador.chave && indicador.chave }
            ]"
            @click="alternarStatus(indicador.chave)"
          >
            <span class="faixa-indicadores__valor">{{ indicador.valor }}</span>
            <span class="faixa-indicadores__rotulo">{{ indicador.rotulo.toLowerCase() }}</span>
          </button>
        </div>

        <!-- ================================================== -->
        <!-- CONTEÚDO -->
        <!-- ================================================== -->

        <!-- carregando: o formato da tela, para ela não pular quando os dados chegam -->
        <div v-if="carregando && primeiraCarga" class="mural-setores" aria-busy="true">
          <div v-for="n in 4" :key="n" class="mural-setores__item">
            <q-card flat bordered class="cartao-setor q-pa-md">
              <q-skeleton type="text" width="40%" class="q-mb-sm" />
              <q-skeleton type="text" width="25%" class="q-mb-md" />
              <div v-for="l in 6" :key="l" class="row no-wrap q-gutter-sm q-mb-xs">
                <q-skeleton type="text" width="30%" />
                <q-skeleton type="text" width="12%" />
                <q-skeleton type="text" class="col" />
              </div>
            </q-card>
          </div>
        </div>

        <div v-else class="row q-col-gutter-md">
          <!-- SETORES -->
          <div :class="podeAlocar ? 'col-12 col-lg-8 coluna-setores' : 'col-12'">
            <div class="row items-center q-mb-sm">
              <div class="text-h6">Setores</div>
              <q-chip dense class="q-ml-sm">{{ gruposSetor.length }}</q-chip>
            </div>

            <div v-if="!gruposSetor.length" class="estado-vazio">
              <q-icon name="search_off" size="40px" />
              <div>
                {{
                  pessoas.some(p => p.alocacao)
                    ? 'Nenhum setor com esses filtros.'
                    : podeEditar
                      ? 'Ninguém alocado ainda. Use "Alocar" na lista ao lado ou o botão "Planilha".'
                      : 'Ninguém alocado ainda.'
                }}
              </div>
            </div>

            <!--
              Mural: duas colunas que empilham os cartões sem deixar buraco
              (cada cartão tem a altura do próprio conteúdo). A ordem segue
              coluna a coluna.
            -->
            <div class="mural-setores">
              <!--
                Um cartão por SETOR; dentro, uma seção por BASE; dentro da base,
                as pessoas agrupadas por RESPONSÁVEL (o responsável é por
                pessoa — pode haver mais de um no mesmo setor e base).
              -->
              <div
                v-for="grupo in gruposSetor"
                :key="grupo.nome"
                class="mural-setores__item"
              >
                <q-card class="cartao-setor">
                  <div class="cartao-setor__faixa" />

                  <q-card-section class="q-pb-sm">
                    <div class="row items-center no-wrap">
                      <div>
                        <div class="cartao-setor__nome">{{ grupo.nome }}</div>
                        <div class="text-caption">
                          {{ grupo.bases.length }}
                          {{ grupo.bases.length === 1 ? 'base' : 'bases' }}
                        </div>
                        <!-- BID do setor em texto; quem edita clica para definir as vagas -->
                        <button
                          v-if="textoResumoVagas(grupo.nome) || podeEditar"
                          type="button"
                          class="resumo-vagas"
                          :disabled="!podeEditar"
                          @click="abrirVagasDoSetor(grupo.nome)"
                        >
                          {{ textoResumoVagas(grupo.nome) || 'Definir vagas do BID' }}
                        </button>
                      </div>

                      <div class="col q-px-md">
                        <button
                          v-if="grupo.responsavelPrincipal"
                          type="button"
                          class="responsavel-chip"
                          :disabled="!podeEditar"
                          @click="abrirTrocaResponsavel(grupo.responsavelPrincipal)"
                        >
                          <span v-if="grupo.responsavelPrincipal.responsavel" class="responsavel-chip__texto">
                            <strong>{{ nomeCurto(grupo.responsavelPrincipal.responsavel.nome) }}</strong>
                            <small>
                              {{ grupo.responsavelPrincipal.responsavel.chapa }}
                              <template v-if="grupo.responsavelPrincipal.responsavel.funcao">
                                · {{ grupo.responsavelPrincipal.responsavel.funcao }}
                              </template>
                            </small>
                          </span>
                          <span v-else class="sem-responsavel">Definir responsável</span>
                          <q-icon
                            v-if="podeEditar"
                            name="edit"
                            size="14px"
                            class="responsavel-chip__editar"
                          />
                          <q-tooltip v-if="podeEditar">
                            Responsável mais alto do setor · clique para trocar quem responde direto a ele
                          </q-tooltip>
                        </button>
                      </div>

                      <q-btn
                        flat
                        round
                        dense
                        icon="account_tree"
                        color="primary"
                        class="q-mr-sm"
                        aria-label="Ver como organograma"
                        @click="abrirOrganograma(grupo)"
                      >
                        <q-tooltip>Ver como organograma</q-tooltip>
                      </q-btn>

                      <div class="cartao-setor__contagem">
                        <div class="cartao-setor__numero">{{ grupo.total }}</div>
                        <div class="cartao-setor__legenda">
                          {{ grupo.total === 1 ? 'pessoa' : 'pessoas' }}
                        </div>
                      </div>
                    </div>
                  </q-card-section>

                  <!--
                    Como o BID: uma linha por vaga, na ordem do BID (ocupada ou
                    vazia), e no fim os extras. Base ao lado do nome; a função
                    real fica à direita, só em texto. Setor sem BID: as pessoas
                    pelo nome.
                  -->
                  <q-list class="lista-pessoas lista-bid">
                    <q-item
                      v-for="linha in linhasDoCartao(grupo)"
                      :key="linha.chave"
                      dense
                      class="linha-bid"
                      :class="{
                        'linha-vaga-vazia': !linha.pessoa,
                        'linha-extra': linha.extra,
                        'linha-afastado': linha.pessoa?.afastado
                      }"
                    >
                      <q-item-section avatar class="secao-chapa">
                        <span class="chapa-pessoa" :class="{ 'chapa-pessoa--vazia': !linha.pessoa }">
                          {{ linha.pessoa ? linha.pessoa.chapa : '—' }}
                        </span>
                      </q-item-section>

                      <!-- BID: o cargo previsto da vaga; extra = em branco -->
                      <q-item-section v-if="setoresComBid.has(grupo.nome)" side class="secao-bid">
                        <span class="bid-pessoa" :title="linha.vaga ? linha.vaga.funcao : 'Extra: sem vaga no BID'">
                          {{ linha.vaga ? linha.vaga.funcao : '' }}
                        </span>
                      </q-item-section>

                      <q-item-section>
                        <!-- base à esquerda do nome, na mesma linha -->
                        <q-item-label class="row items-center no-wrap">
                          <span
                            class="base-pessoa"
                            :class="{ 'base-pessoa--vazia': !(linha.pessoa ? linha.pessoa.alocacao.base : linha.vaga.base) }"
                            :style="{ '--cor-base': corDaBase(linha.pessoa ? linha.pessoa.alocacao.base : linha.vaga.base) }"
                          >
                            {{ (linha.pessoa ? linha.pessoa.alocacao.base : linha.vaga.base) || '—' }}
                          </span>
                          <span
                            v-if="linha.pessoa"
                            v-caber-na-linha
                            class="col nome-pessoa"
                            :title="[linha.pessoa.nome, linha.pessoa.alocacao.observacao].filter(Boolean).join(' · ')"
                          >
                            {{ linha.pessoa.nome }}
                          </span>
                          <span v-else class="col texto-vaga-vazia">vaga vazia</span>
                        </q-item-label>
                      </q-item-section>

                      <q-item-section side>
                        <div class="row items-center no-wrap linha-bid__direita">
                          <template v-if="linha.pessoa">
                            <span v-if="linha.pessoa.afastado" class="marca-afastado">afastado</span>
                            <span v-if="linha.extra" class="marca-extra">extra</span>
                            <span
                              class="funcao-real"
                              :title="
                                linha.pessoa.alocacao.funcao
                                  ? `${linha.pessoa.alocacao.funcao} (no cadastro: ${linha.pessoa.funcao || '—'})`
                                  : linha.pessoa.funcao
                              "
                            >
                              {{ funcaoExibida(linha.pessoa) }}
                            </span>
                          </template>
                          <template v-if="podeNoSetor(grupo.nome)">
                            <!-- alocar nas vagas direto na linha -->
                            <button
                              v-if="!linha.pessoa"
                              type="button"
                              class="acao-texto"
                              @click="abrirOcuparVaga(linha.vaga)"
                            >
                              Ocupar
                            </button>
                            <button
                              v-else-if="linha.extra && vagasVaziasDoSetor(grupo.nome).length"
                              type="button"
                              class="acao-texto"
                              @click="abrirPorNaVaga(linha.pessoa)"
                            >
                              Pôr na vaga
                            </button>
                            <q-btn
                              v-if="linha.pessoa"
                              flat
                              round
                              dense
                              icon="edit"
                              size="sm"
                              class="linha-bid__editar"
                              aria-label="Editar colaborador"
                              @click="abrirAlocacao(linha.pessoa)"
                            >
                              <q-tooltip>Editar colaborador</q-tooltip>
                            </q-btn>
                          </template>
                        </div>
                      </q-item-section>
                    </q-item>
                  </q-list>

                  <q-card-actions v-if="podeNoSetor(grupo.nome)">
                    <q-btn
                      flat
                      no-caps
                      color="primary"
                      label="Adicionar pessoa"
                      @click="abrirAdicionarNoSetor(grupo.nome)"
                    />
                  </q-card-actions>
                </q-card>
              </div>
            </div>
          </div>

          <!-- SEM SETOR (só para quem edita: é a lista de quem falta alocar) -->
          <div v-if="podeAlocar" class="col-12 col-lg-4 coluna-sem-setor">
            <q-card class="cartao-sem-setor">
              <q-card-section>
                <div class="row items-center no-wrap">
                  <div class="text-h6">Sem setor</div>
                  <q-chip dense class="q-ml-sm bg-orange-1">
                    {{ semSetorFiltrados.length }}
                  </q-chip>
                  <!-- busca só desta lista (soma com a busca geral do topo) -->
                  <q-input
                    v-model="buscaSemSetor"
                    debounce="200"
                    dense
                    outlined
                    clearable
                    placeholder="Pesquisar..."
                    class="col q-ml-sm"
                  >
                    <template #prepend><q-icon name="search" size="18px" /></template>
                  </q-input>
                </div>
                <div class="text-caption ellipsis q-mt-xs">
                  Ainda não alocados. Clique para alocar.
                </div>
              </q-card-section>

              <q-separator />

              <q-list separator class="lista-sem-setor">
                <q-item
                  v-for="pessoa in semSetorNaTela"
                  :key="pessoa.chapa"
                  clickable
                  :class="{ 'linha-afastado': pessoa.afastado }"
                  @click="abrirAlocacao(pessoa)"
                >

                  <q-item-section>
                    <q-item-label class="text-weight-medium">{{ pessoa.nome }}</q-item-label>
                    <q-item-label caption>
                      {{ pessoa.chapa }} · {{ pessoa.funcao }}
                      <template v-if="pessoa.base_cadastro">· {{ pessoa.base_cadastro }}</template>
                    </q-item-label>
                  </q-item-section>

                  <q-item-section side>
                    <q-chip
                      v-if="pessoa.afastado"
                      dense
                      class="bg-afastado text-afastado"
                      label="afastado"
                    />
                    <q-icon v-else name="chevron_right" />
                  </q-item-section>
                </q-item>

                <q-item v-if="semSetorFiltrados.length > semSetorNaTela.length">
                  <q-item-section class="text-center">
                    <q-btn flat no-caps color="primary" :label="`Mostrar mais (${semSetorFiltrados.length - semSetorNaTela.length})`" @click="limiteSemSetor += 100" />
                  </q-item-section>
                </q-item>

                <q-item v-if="!semSetorFiltrados.length">
                  <q-item-section class="text-center text-grey-7 q-py-md">
                    <q-icon name="task_alt" size="32px" color="positive" class="q-mb-xs" />
                    Ninguém sem setor com esses filtros.
                  </q-item-section>
                </q-item>
              </q-list>
            </q-card>
          </div>
        </div>
      </q-page>
    </q-page-container>

    <!-- ================================================== -->
    <!-- ORGANOGRAMA DO SETOR -->
    <!-- ================================================== -->

    <DialogoOrganograma ref="refDialogoOrganograma" :tela="telaDialogoOrganograma" />

    <!-- ================================================== -->
    <!-- ALOCAR / MOVER (pessoa + setor + base + responsável) -->
    <!-- ================================================== -->

    <DialogoAlocarPessoa ref="refDialogoAlocarPessoa" :tela="telaDialogoAlocarPessoa" />

    <!-- ================================================== -->
    <!-- VAGAS DO SETOR (BID): quantas por função e quem ocupa -->
    <!-- ================================================== -->

    <DialogoVagasSetor ref="refDialogoVagasSetor" :tela="telaDialogoVagasSetor" />

    <!-- ================================================== -->
    <!-- OCUPAR VAGA: na vaga vazia escolhe a pessoa; no extra, a vaga -->
    <!-- ================================================== -->

    <DialogoOcuparVaga ref="refDialogoOcuparVaga" :tela="telaDialogoOcuparVaga" />

    <!-- ================================================== -->
    <!-- TROCAR RESPONSÁVEL (de uma pessoa ou de um grupo) -->
    <!-- ================================================== -->

    <DialogoTrocarResponsavel :tela="telaDialogoTrocarResponsavel" />

    <!-- ================================================== -->
    <!-- PLANILHA (baixar a atual / enviar a preenchida) -->
    <!-- ================================================== -->

    <DialogoPlanilhaIndiretos ref="refDialogoPlanilhaIndiretos" :tela="telaDialogoPlanilhaIndiretos" />
  </q-layout>
</template>

<script setup>
import { semAcento } from '../utils/texto'
import { computed, nextTick, onMounted, provide, reactive, ref, watch } from 'vue'
import CabecalhoApp from '../components/CabecalhoApp.vue'
import MarcaDaguaFundo from '../components/MarcaDaguaFundo.vue'
import SelectFiltroMultiplo from '../components/SelectFiltroMultiplo.vue'
import { PODE_VER_INDIRETOS, useSessao } from '../composables/useSessao'
import { manterSelecionadas, proximaSelecaoMultipla } from '../utils/equipes'
import DialogoOrganograma from '../components/indiretos/DialogoOrganograma.vue'
import DialogoAlocarPessoa from '../components/indiretos/DialogoAlocarPessoa.vue'
import DialogoVagasSetor from '../components/indiretos/DialogoVagasSetor.vue'
import DialogoOcuparVaga from '../components/indiretos/DialogoOcuparVaga.vue'
import DialogoTrocarResponsavel from '../components/indiretos/DialogoTrocarResponsavel.vue'
import DialogoPlanilhaIndiretos from '../components/indiretos/DialogoPlanilhaIndiretos.vue'

// mesmas regras do Banco de Dados; enquanto a página está em liberação
// gradual, só o Administrador abre (ver router/index.js e indiretos.py)
definePage({ meta: { permissao: PODE_VER_INDIRETOS } })

// Todos que veem equipes consultam a página; editar (alocar, mover, trocar
// responsável, planilha) é só do Administrador — o servidor também barra.
const { usuario } = useSessao()
const podeEditar = computed(() => Boolean(usuario.value?.ignora_vinculos))

// Conta de perfil Indireto: aloca e remove só nos setores do vínculo (o
// servidor devolve a lista e também barra o resto). O restante da edição —
// BID, responsáveis, organograma, planilha — fica com o Administrador.
const setoresPermitidos = ref([])
const podeAlocar = computed(() => podeEditar.value || setoresPermitidos.value.length > 0)

function podeNoSetor(nome) {
  if (podeEditar.value) return true
  const setor = String(nome || '').trim().toUpperCase()
  return (
    setor !== SETOR_GERENCIA &&
    (setoresPermitidos.value.includes('TODOS') || setoresPermitidos.value.includes(setor))
  )
}

// ============================================================
// DADOS (GET /api/indiretos)
// ============================================================

// pessoas: os indiretos do cadastro, cada um com `alocacao` (setor, base,
// responsável...) ou null. responsaveis: o cadastro inteiro (qualquer
// colaborador pode ser responsável).
const pessoas = ref([])
const responsaveis = ref([])
const bases = ref([])
const setoresGerencia = ref([])
const funcoes = ref([])
// vagas do BID: { id, setor, funcao }; quem ocupa vem em alocacao.vaga_id
const vagas = ref([])
const carregando = ref(false)
const primeiraCarga = ref(true)
const erro = ref('')
const sucesso = ref('')

let sequenciaCarga = 0

async function carregar() {
  const minhaSequencia = ++sequenciaCarga
  carregando.value = true
  erro.value = ''
  try {
    const resposta = await fetch('/api/indiretos')
    const dados = await resposta.json()
    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao carregar os indiretos.')
    }
    if (minhaSequencia !== sequenciaCarga) return
    pessoas.value = dados.pessoas || []
    responsaveis.value = dados.responsaveis || []
    bases.value = dados.bases || []
    setoresGerencia.value = dados.setores_gerencia || []
    funcoes.value = dados.funcoes || []
    vagas.value = dados.vagas || []
    setoresPermitidos.value = dados.pode_alterar?.setores || []
  } catch (e) {
    if (minhaSequencia === sequenciaCarga) {
      erro.value = e.message || 'Erro ao carregar os indiretos.'
    }
  } finally {
    if (minhaSequencia === sequenciaCarga) {
      carregando.value = false
      primeiraCarga.value = false
    }
  }
}

onMounted(carregar)

const responsaveisPorChapa = computed(
  () => new Map(responsaveis.value.map(r => [r.chapa, r]))
)

function responsavelPorChapa(chapa) {
  return responsaveisPorChapa.value.get(chapa) || null
}

// Primeiro e segundo nome ("CAMILA CORREA ARAUJO" -> "CAMILA CORREA")
// v-caber-na-linha: diminui a fonte do texto (até 70% do tamanho normal) para
// ele caber numa linha só; acompanha a largura do cartão. Se nem assim
// couber, corta com reticências.
const REDUCAO_MAXIMA = 0.7

function caberNaLinha(el) {
  el.style.fontSize = ''
  const normal = parseFloat(getComputedStyle(el).fontSize)
  let tamanho = normal
  while (el.scrollWidth > el.clientWidth && tamanho > normal * REDUCAO_MAXIMA) {
    tamanho -= 0.5
    el.style.fontSize = `${tamanho}px`
  }
}

const vCaberNaLinha = {
  mounted(el) {
    el.style.whiteSpace = 'nowrap'
    el.style.overflow = 'hidden'
    el.style.textOverflow = 'ellipsis'
    caberNaLinha(el)
    el._observador = new ResizeObserver(() => caberNaLinha(el))
    el._observador.observe(el)
  },
  updated(el) {
    caberNaLinha(el)
  },
  unmounted(el) {
    el._observador?.disconnect()
  }
}

// Dois primeiros nomes; se o segundo for partícula (DA, DE, DOS...), entra
// também o seguinte: "JUNIEL DA SILVA", e não "JUNIEL DA".
const PARTICULAS = new Set(['DA', 'DE', 'DO', 'DAS', 'DOS', 'E', "D'"])

function nomeCurto(nome) {
  const partes = String(nome || '').trim().split(/\s+/)
  const curto = partes.slice(0, 2)
  let i = 2
  while (PARTICULAS.has(curto[curto.length - 1]?.toUpperCase()) && i < partes.length) {
    curto.push(partes[i++])
  }
  return curto.join(' ')
}

async function chamarApi(url, opcoes, mensagemErro) {
  const resposta = await fetch(url, opcoes)
  const dados = await resposta.json().catch(() => ({}))
  if (!resposta.ok || dados.erro) {
    throw new Error(dados.erro || mensagemErro)
  }
  return dados
}

// ============================================================
// FILTROS
// ============================================================

// Igual às outras telas: cada filtro começa em "Todos"; escolher um item
// tira o "Todos", e "Limpar filtros" volta tudo ao início.
const TODOS = 'TODOS'
const filtroBases = ref([TODOS])
const filtroSetores = ref([TODOS])
const filtroSubsetores = ref([TODOS])
// quem não tem subsetor é do setor geral: opção "Geral" do filtro
const SEM_SUBSETOR = '__SEM_SUBSETOR__'
// mesmo nome de indiretos.py: SETOR_GERENCIA
const SETOR_GERENCIA = 'GERÊNCIA'
const filtroResponsaveis = ref([TODOS])
const busca = ref('')
const buscaSemSetor = ref('')
const limiteSemSetor = ref(100) // lista longa: desenha um pedaço de cada vez

// o que está de fato escolhido (vazio = todos)
const escolhidos = selecao => (selecao.includes(TODOS) ? [] : selecao)
const basesAtivas = computed(() => escolhidos(filtroBases.value))
const setoresAtivos = computed(() => escolhidos(filtroSetores.value))
const subsetoresAtivos = computed(() => escolhidos(filtroSubsetores.value))
const responsaveisAtivos = computed(() => escolhidos(filtroResponsaveis.value))

function limparFiltros() {
  filtroBases.value = [TODOS]
  filtroSetores.value = [TODOS]
  filtroSubsetores.value = [TODOS]
  filtroResponsaveis.value = [TODOS]
  busca.value = ''
  buscaSemSetor.value = ''
  filtroStatus.value = ''
}
// clicar num indicador filtra por status; clicar de novo limpa
const filtroStatus = ref('')

const alocados = computed(() => pessoas.value.filter(p => p.alocacao))

// Quem é responsável por alguém já tem lugar (lidera um setor), mesmo sem
// alocação própria: conta como alocado e não aparece em "Sem setor".
const chapasResponsaveis = computed(
  () => new Set(alocados.value.map(p => p.alocacao.responsavel_chapa).filter(Boolean))
)

function estaAlocado(pessoa) {
  return Boolean(pessoa.alocacao) || chapasResponsaveis.value.has(pessoa.chapa)
}

function opcoesUnicas(valores) {
  return [...new Set(valores.filter(Boolean))]
    .sort((a, b) => a.localeCompare(b, 'pt-BR'))
    .map(valor => ({ label: valor, value: valor }))
}

// Os filtros se reconhecem: cada um lista só o que sobra com os outros já
// escolhidos (filtrar o responsável X deixa em Base só as bases dele). Quem já
// está marcado continua na lista, para dar para desmarcar.
function alocadosParaOpcoes(ignorar) {
  return alocados.value.filter(pessoa => {
    const a = pessoa.alocacao
    if (ignorar !== 'base' && basesAtivas.value.length && !basesAtivas.value.includes(a.base)) {
      return false
    }
    if (ignorar !== 'setor' && setoresAtivos.value.length && !setoresAtivos.value.includes(a.setor)) {
      return false
    }
    if (
      ignorar !== 'subsetor' &&
      subsetoresAtivos.value.length &&
      !subsetoresAtivos.value.includes(subsetorEfetivo(pessoa) || SEM_SUBSETOR)
    ) {
      return false
    }
    if (
      ignorar !== 'responsavel' &&
      responsaveisAtivos.value.length &&
      !responsaveisAtivos.value.includes(topoDaCadeia(pessoa))
    ) {
      return false
    }
    return true
  })
}

const opcoesBases = computed(() =>
  manterSelecionadas(
    [
      { label: 'Todas as bases', value: TODOS },
      ...opcoesUnicas(alocadosParaOpcoes('base').map(p => p.alocacao.base))
    ],
    filtroBases.value,
    TODOS
  )
)
const opcoesSubsetores = computed(() =>
  manterSelecionadas(
    [
      { label: 'Todos os subsetores', value: TODOS },
      // sem subsetor atribuído = o setor geral
      { label: 'Geral', value: SEM_SUBSETOR },
      ...opcoesUnicas(alocadosParaOpcoes('subsetor').map(subsetorEfetivo))
    ],
    filtroSubsetores.value,
    TODOS
  )
)

const opcoesSetores = computed(() =>
  manterSelecionadas(
    [
      { label: 'Todos os setores', value: TODOS },
      ...opcoesUnicas(alocadosParaOpcoes('setor').map(p => p.alocacao.setor))
    ],
    filtroSetores.value,
    TODOS
  )
)
// só os dois primeiros nomes, como no chip; se dois ficarem iguais, a chapa
// desempata
// Responsável é uma CADEIA (coordenador > supervisor > analista...): o filtro
// lista só o topo de cada cadeia — o mesmo responsável dos cartões — e
// escolher alguém traz a cadeia inteira dele.
const opcoesResponsaveis = computed(() => {
  const opcoes = [...new Set(alocadosParaOpcoes('responsavel').map(topoDaCadeia).filter(Boolean))]
    .map(chapa => ({ label: nomeCurto(responsavelPorChapa(chapa)?.nome) || chapa, value: chapa }))
  const repetidos = new Set(
    opcoes.map(o => o.label).filter((label, i, todos) => todos.indexOf(label) !== i)
  )
  return manterSelecionadas(
    [
      { label: 'Todos os responsáveis', value: TODOS },
      ...opcoes
        .map(o => (repetidos.has(o.label) ? { ...o, label: `${o.label} (${o.value})` } : o))
        .sort((a, b) => a.label.localeCompare(b.label, 'pt-BR'))
    ],
    filtroResponsaveis.value,
    TODOS,
    chapa => nomeCurto(responsavelPorChapa(chapa)?.nome) || chapa
  )
})

function casaComBusca(pessoa, texto = busca.value) {
  const termo = (texto || '').trim().toLowerCase()
  if (!termo) return true
  return [pessoa.nome, pessoa.chapa, pessoa.funcao, funcaoExibida(pessoa)].some(valor =>
    String(valor || '').toLowerCase().includes(termo)
  )
}

function casaComStatus(pessoa) {
  if (filtroStatus.value === 'afastados') return Boolean(pessoa.afastado)
  if (filtroStatus.value === 'alocados') return estaAlocado(pessoa)
  if (filtroStatus.value === 'semSetor') return !estaAlocado(pessoa)
  if (filtroStatus.value === 'extras') return ehExtra(pessoa)
  // os setores que têm vaga vazia (com todo mundo deles)
  if (filtroStatus.value === 'vagasVazias') {
    return Boolean(pessoa.alocacao && resumoVagasPorSetor.value.get(pessoa.alocacao.setor)?.vazias)
  }
  return true
}

// ============================================================
// VAGAS (BID)
// ============================================================
//
// Cada vaga é uma linha do BID: setor + função. Quem a ocupa é a pessoa com
// alocacao.vaga_id dela, mesmo com outra função real. Alocado sem vaga num
// setor que já tem BID = EXTRA; setor ainda sem BID não marca ninguém.

const vagaPorId = computed(() => new Map(vagas.value.map(v => [v.id, v])))
const ocupantePorVaga = computed(
  () => new Map(alocados.value.filter(p => p.alocacao.vaga_id).map(p => [p.alocacao.vaga_id, p]))
)
const setoresComBid = computed(() => new Set(vagas.value.map(v => v.setor)))

function vagaDe(pessoa) {
  return vagaPorId.value.get(pessoa.alocacao?.vaga_id) || null
}

function ehExtra(pessoa) {
  return Boolean(
    pessoa.alocacao && !vagaDe(pessoa) && setoresComBid.value.has(pessoa.alocacao.setor)
  )
}

// setor -> { total, ocupadas, vazias, extras }
const resumoVagasPorSetor = computed(() => {
  const resumo = new Map()
  const doSetor = setor => {
    if (!resumo.has(setor)) resumo.set(setor, { total: 0, ocupadas: 0, vazias: 0, extras: 0 })
    return resumo.get(setor)
  }
  for (const vaga of vagas.value) {
    const r = doSetor(vaga.setor)
    r.total++
    if (ocupantePorVaga.value.has(vaga.id)) r.ocupadas++
    else r.vazias++
  }
  for (const pessoa of alocados.value) {
    if (ehExtra(pessoa)) doSetor(pessoa.alocacao.setor).extras++
  }
  return resumo
})

function textoResumoVagas(setor) {
  const r = resumoVagasPorSetor.value.get(setor)
  if (!r?.total) return ''
  return [
    `${r.total} ${r.total === 1 ? 'vaga' : 'vagas'}`,
    r.vazias ? `${r.vazias} ${r.vazias === 1 ? 'vazia' : 'vazias'}` : '',
    r.extras ? `${r.extras} ${r.extras === 1 ? 'extra' : 'extras'}` : ''
  ]
    .filter(Boolean)
    .join(', ')
}

// vagas vazias no cartão do setor: somem com os filtros que só pessoas
// têm (base, subsetor, responsável, busca, extras, afastados)
function vagasVaziasNoCartao(setor) {
  if (
    basesAtivas.value.length ||
    subsetoresAtivos.value.length ||
    responsaveisAtivos.value.length ||
    (busca.value || '').trim() ||
    !['', 'vagasVazias', 'alocados'].includes(filtroStatus.value)
  ) {
    return []
  }
  return vagasDoSetorPorFuncao(setor).flatMap(f => f.vagas.filter(v => !v.ocupante))
}

// vagas de um setor agrupadas por função, na ordem do BID (o servidor já
// manda as vagas ordenadas: setor, ordem, id)
function vagasDoSetorPorFuncao(setor) {
  const porFuncao = new Map()
  for (const vaga of vagas.value.filter(v => v.setor === setor)) {
    if (!porFuncao.has(vaga.funcao)) porFuncao.set(vaga.funcao, [])
    porFuncao.get(vaga.funcao).push({ ...vaga, ocupante: ocupantePorVaga.value.get(vaga.id) || null })
  }
  return [...porFuncao.entries()].map(([funcao, lista]) => ({ funcao, vagas: lista }))
}

const alocadosFiltrados = computed(() =>
  alocados.value.filter(pessoa => {
    const a = pessoa.alocacao
    if (basesAtivas.value.length && !basesAtivas.value.includes(a.base)) return false
    if (setoresAtivos.value.length && !setoresAtivos.value.includes(a.setor)) return false
    if (
      subsetoresAtivos.value.length &&
      !subsetoresAtivos.value.includes(subsetorEfetivo(pessoa) || SEM_SUBSETOR)
    ) {
      return false
    }
    if (
      responsaveisAtivos.value.length &&
      !responsaveisAtivos.value.includes(topoDaCadeia(pessoa))
    ) {
      return false
    }
    return casaComBusca(pessoa) && casaComStatus(pessoa)
  })
)

const semSetorFiltrados = computed(() =>
  pessoas.value.filter(
    pessoa =>
      !estaAlocado(pessoa) &&
      filtroStatus.value !== 'alocados' &&
      casaComStatus(pessoa) &&
      !setoresAtivos.value.length &&
      !subsetoresAtivos.value.length &&
      !responsaveisAtivos.value.length &&
      (!basesAtivas.value.length || basesAtivas.value.includes(pessoa.base_cadastro)) &&
      casaComBusca(pessoa) &&
      casaComBusca(pessoa, buscaSemSetor.value)
  )
)
const semSetorNaTela = computed(() => semSetorFiltrados.value.slice(0, limiteSemSetor.value))
watch(buscaSemSetor, () => { limiteSemSetor.value = 100 })

// maiúsculas e sem acento, para comparar textos
const normalizarTexto = texto => semAcento(texto || '').toUpperCase()

// Ordem do BID: a posição da vaga que a pessoa ocupa (as vagas já vêm
// ordenadas por setor, ordem do BID e id). Extra ou setor sem BID vai depois,
// e aí desempata o nome. Não há mais ordem pelo nome da função.
const SEM_POSICAO_NO_BID = Number.MAX_SAFE_INTEGER
const posicaoNoBid = computed(() => new Map(vagas.value.map((v, i) => [v.id, i])))

function ordemBid(chapa) {
  const vaga = vagaDe(alocadoPorChapa.value.get(chapa) || {})
  return vaga ? posicaoNoBid.value.get(vaga.id) : SEM_POSICAO_NO_BID
}

// setor -> base -> responsável -> pessoas
// O responsável é o chefe DIRETO (o organograma mostra a cadeia). Nos
// cartões, a pessoa fica no grupo do TOPO da cadeia dentro do setor: quem
// responde ao Rikelme, que responde à Camila, aparece sob a Camila.
const alocadoPorChapa = computed(() => new Map(alocados.value.map(p => [p.chapa, p])))

// Subsetor herdado: sem um próprio, a pessoa usa o do chefe (e assim por
// diante na cadeia, dentro do mesmo setor). Luís em OBRAS -> a equipe dele
// também. Quem tem subsetor próprio fica com o dele. "" = setor geral.
function subsetorEfetivo(pessoa) {
  const setor = pessoa.alocacao?.setor
  const vistos = new Set()
  let atual = pessoa
  while (atual?.alocacao && !vistos.has(atual.chapa)) {
    if (atual.alocacao.subsetor) return atual.alocacao.subsetor
    // pendurado abaixo de um bloco ("CARGO|SUBSETOR"): herda o do bloco
    const doBloco = (atual.alocacao.abaixo_de_funcao || '').split('|')[1]
    if (doBloco) return doBloco
    vistos.add(atual.chapa)
    const chefe = alocadoPorChapa.value.get(atual.alocacao.responsavel_chapa)
    if (!chefe || chefe.alocacao.setor !== setor) return ''
    atual = chefe
  }
  return ''
}

function topoDaCadeia(pessoa) {
  let chapa = pessoa.alocacao.responsavel_chapa || ''
  const vistos = new Set([pessoa.chapa])
  while (chapa && !vistos.has(chapa)) {
    vistos.add(chapa)
    const chefe = alocadoPorChapa.value.get(chapa)
    const acima = chefe?.alocacao.responsavel_chapa
    // o chefe está no mesmo setor e responde a outra pessoa: sobe mais um
    if (!chefe || chefe.alocacao.setor !== pessoa.alocacao.setor || !acima || acima === chapa) break
    chapa = acima
  }
  return chapa
}

function montarGruposSetor(lista) {
  const porSetor = new Map()
  for (const pessoa of lista) {
    const { setor, base } = pessoa.alocacao
    const chapaResp = topoDaCadeia(pessoa)
    if (!porSetor.has(setor)) porSetor.set(setor, new Map())
    const porBase = porSetor.get(setor)
    if (!porBase.has(base)) porBase.set(base, new Map())
    const porResp = porBase.get(base)
    const chave = chapaResp || ''
    if (!porResp.has(chave)) porResp.set(chave, [])
    porResp.get(chave).push(pessoa)
  }

  const porFuncaoENome = (a, b) =>
    ordemBid(a.chapa) - ordemBid(b.chapa) || a.nome.localeCompare(b.nome, 'pt-BR')

  return [...porSetor.entries()]
    .map(([nome, porBase]) => {
      const secoes = [...porBase.entries()]
        .map(([base, porResp]) => {
          const times = [...porResp.entries()]
            .map(([chapa, lista]) => ({
              chapa,
              responsavel: responsavelPorChapa(chapa),
              pessoas: lista.slice().sort(porFuncaoENome)
            }))
            .sort((a, b) => b.pessoas.length - a.pessoas.length)
          return {
            base,
            responsaveis: times,
            total: times.reduce((soma, t) => soma + t.pessoas.length, 0)
          }
        })
        .sort((a, b) => a.base.localeCompare(b.base))
      // O cabeçalho mostra só o responsável mais alto do setor (o topo da
      // cadeia com mais gente); quem responde a quem fica no organograma.
      const porTopo = new Map()
      for (const time of secoes.flatMap(s => s.responsaveis)) {
        if (!porTopo.has(time.chapa)) porTopo.set(time.chapa, [])
        porTopo.get(time.chapa).push(...time.pessoas)
      }
      const [chapaPrincipal, pessoasDoPrincipal] =
        [...porTopo.entries()].sort((a, b) => b[1].length - a[1].length)[0] || []
      return {
        nome,
        bases: secoes,
        total: secoes.reduce((soma, s) => soma + s.total, 0),
        responsavelPrincipal: chapaPrincipal !== undefined
          ? {
              chapa: chapaPrincipal,
              responsavel: responsavelPorChapa(chapaPrincipal),
              pessoas: pessoasDoPrincipal
            }
          : null
      }
    })
    .sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'))
}

const gruposSetor = computed(() => montarGruposSetor(alocadosFiltrados.value))

// ============================================================
// INDICADORES
// ============================================================

// ============================================================
// ORGANOGRAMA DO SETOR
// ============================================================
//
// Pessoa a pessoa: cada caixa é uma pessoa (cargo + nome) e fica abaixo de
// quem ela responde — o mesmo "Responsável" dos cartões da página. Quem é
// ASSESSORIA do chefe aparece ao lado da linha dele, fora da cadeia
// principal. A base entra só no cargo, "(BCB)", quando o setor tem mais de
// uma. Responsável de fora do setor aparece no topo, tracejado.

// setor: '' = visão geral (todos os setores). bases: só estas bases do setor
// (vazio = todas). topos: só estes responsáveis e quem está abaixo deles (vazio
// = todos). completo: veio da visão geral, ignora os filtros da página.
const organograma = reactive({ aberto: false, setor: '', bases: [], topos: [], completo: false })
const salvandoOrganograma = ref(false)
// erro e aviso mostrados dentro do diálogo (o banner da página fica atrás dele)
const avisoOrganograma = ref({ tipo: '', texto: '' })

function abrirOrganograma(grupo) {
  avisoOrganograma.value = { tipo: '', texto: '' }
  Object.assign(organograma, { aberto: true, setor: grupo.nome, bases: [], topos: [], completo: false })
}

function abrirVisaoGeral() {
  avisoOrganograma.value = { tipo: '', texto: '' }
  Object.assign(organograma, { aberto: true, setor: '', bases: [], topos: [], completo: true })
}

// Desenho maior que a janela abriria rolado para a esquerda, com o topo (que
// fica no meio) fora da vista. Só ao abrir ou trocar de visão: depois de
// arrastar alguém, a rolagem fica onde a pessoa deixou.
watch(
  () => [organograma.aberto, organograma.setor, organograma.completo],
  async () => {
    if (!organograma.aberto) {
      return
    }
    await nextTick()
    const area = desenhoOrganograma.value?.closest('.area-organograma')
    if (area) {
      area.scrollLeft = (area.scrollWidth - area.clientWidth) / 2
    }
  }
)

// ---------- arrastar (só quem edita; ver OrganogramaNo.vue)

const emArraste = ref(null)

function chefeDe(chapa) {
  const responsavel = alocadoPorChapa.value.get(chapa)?.alocacao.responsavel_chapa
  return responsavel && responsavel !== chapa ? responsavel : ''
}

// "b" está abaixo de "a" na cadeia de responsáveis?
function estaAbaixoDe(b, a) {
  const vistos = new Set()
  let atual = chefeDe(b)
  while (atual && !vistos.has(atual)) {
    if (atual === a) return true
    vistos.add(atual)
    atual = chefeDe(atual)
  }
  return false
}

async function salvarOrganograma(mudancas, mensagem) {
  salvandoOrganograma.value = true
  avisoOrganograma.value = { tipo: '', texto: '' }
  try {
    await chamarApi(
      '/api/indiretos/organograma',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mudancas })
      },
      'Não foi possível mover no organograma.'
    )
    avisoOrganograma.value = { tipo: 'ok', texto: mensagem }
    await carregar()
  } catch (e) {
    avisoOrganograma.value = { tipo: 'erro', texto: e.message }
  } finally {
    salvandoOrganograma.value = false
  }
}

function soltarNoOrganograma(origem, alvo, posicao) {
  // visão geral: setor ou responsável de setor solto num gerente
  if (origem.setor) {
    soltarSetorNoGerente(origem, alvo, posicao)
    return
  }
  if (origem.vagaIds) {
    posicionarVagas(origem, alvo)
    return
  }
  if (alvo.vaga) {
    soltarNaVaga(origem, alvo)
    return
  }
  // soltou sobre um cartão agrupado (várias pessoas da mesma função)
  if (alvo.grupo) {
    soltarNoGrupo(origem, alvo)
    return
  }
  // cartão de grupo arrastado: todas as pessoas dele vão juntas
  if (origem.chapas) {
    moverGrupo(origem, alvo, posicao)
    return
  }
  if (origem.chapa === alvo.chapa) return
  const quem = origem.nome
  const de = alvo.nome
  if (posicao !== 'acima' && estaAbaixoDe(alvo.chapa, origem.chapa)) {
    avisoOrganograma.value = {
      tipo: 'erro',
      texto: `${de} já está abaixo de ${quem}: primeiro mova ${de} para outro lugar.`
    }
    return
  }
  if (posicao === 'lado') {
    salvarOrganograma(
      [{ chapa: origem.chapa, responsavel_chapa: alvo.chapa, assessoria: true }],
      `${quem} agora é assessoria de ${de}.`
    )
    return
  }
  if (posicao === 'acima') {
    // quem foi arrastado fica com o chefe do alvo, e o alvo passa a responder a ele
    // (acima de quem não tem chefe: vira o novo topo, respondendo a si mesmo)
    const chefeAtual = chefeDe(alvo.chapa)
    const chefeDoAlvo = chefeAtual || origem.chapa
    if (alvo.externo || !alocadoPorChapa.value.has(alvo.chapa) || chefeAtual === origem.chapa) {
      avisoOrganograma.value = { tipo: 'erro', texto: `Não dá para pôr ${quem} acima de ${de}.` }
      return
    }
    salvarOrganograma(
      [
        { chapa: origem.chapa, responsavel_chapa: chefeDoAlvo, assessoria: false },
        { chapa: alvo.chapa, responsavel_chapa: origem.chapa, assessoria: false }
      ],
      `${quem} agora fica acima de ${de}.`
    )
    return
  }
  salvarOrganograma(
    [{ chapa: origem.chapa, responsavel_chapa: alvo.chapa, assessoria: false }],
    `${quem} agora responde a ${de}.`
  )
}

// Mesma função do grupo: entra nele (passa a responder ao mesmo chefe).
// Outra função: pergunta a qual pessoa do grupo passa a responder — ex.:
// auxiliares soltos no cartão dos almoxarifes escolhem o almoxarife.
// BLOCO = opção "abaixo do bloco todo" (sem ligar a uma pessoa)
const BLOCO = '__BLOCO__'
const escolhaDoChefe = reactive({
  aberto: false,
  origem: null,
  cargo: '',
  subsetor: '',
  chefe: '',
  chefeNome: '',
  pessoas: [],
  chapa: null
})

function soltarNoGrupo(origem, alvo) {
  if (origem.cargo === alvo.cargo) {
    if (!alvo.chefe) return
    // grupo da assessoria: entra também como assessoria do mesmo chefe
    soltarNoOrganograma(
      origem,
      { chapa: alvo.chefe, nome: alvo.chefeNome },
      alvo.assessoria ? 'lado' : 'abaixo'
    )
    return
  }
  Object.assign(escolhaDoChefe, {
    aberto: true,
    origem,
    cargo: alvo.cargo,
    subsetor: alvo.subsetor || '',
    chefe: alvo.chefe,
    chefeNome: alvo.chefeNome,
    pessoas: alvo.pessoas,
    chapa: BLOCO
  })
}

function moverGrupo(origem, alvo, posicao) {
  const chapas = origem.chapas.filter(chapa => chapa !== alvo.chapa)
  if (chapas.some(chapa => estaAbaixoDe(alvo.chapa, chapa))) {
    avisoOrganograma.value = {
      tipo: 'erro',
      texto: `${alvo.nome} está abaixo de alguém do grupo: mova ${alvo.nome} primeiro.`
    }
    return
  }
  const assessoria = posicao === 'lado'
  salvarOrganograma(
    chapas.map(chapa => ({ chapa, responsavel_chapa: alvo.chapa, assessoria })),
    `${origem.nome} agora ${assessoria ? 'são assessoria de' : 'respondem a'} ${alvo.nome}.`
  )
}

// Setor solto num gerente: fica inteiro com ele, abaixo ou como apoio. Nome de
// um responsável: só ele e quem está abaixo dele. Em "Sem gerente" (ou o nome
// solto em quem está acima de todos), desfaz a ligação e volta com o resto.
async function soltarSetorNoGerente(origem, alvo, posicao) {
  const apoio = posicao === 'lado'
  const responsaveis = origem.responsaveis || []
  const desfazer = alvo.semGerente || (responsaveis.length && alvo.acimaDeTodos && !apoio)
  salvandoOrganograma.value = true
  avisoOrganograma.value = { tipo: '', texto: '' }
  try {
    await chamarApi(
      '/api/indiretos/setor-gerente',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          setor: origem.setor,
          responsaveis,
          gerente_chapa: desfazer ? '' : alvo.chapa,
          apoio
        })
      },
      'Não foi possível ligar ao gerente.'
    )
    let texto = `${origem.nome} agora fica abaixo de ${alvo.nome}.`
    if (desfazer) texto = `${origem.nome} voltou para o resto do setor ${origem.setor}.`
    else if (apoio) texto = `${origem.nome} agora é apoio de ${alvo.nome}.`
    avisoOrganograma.value = { tipo: 'ok', texto }
    await carregar()
  } catch (e) {
    avisoOrganograma.value = { tipo: 'erro', texto: e.message }
  } finally {
    salvandoOrganograma.value = false
  }
}

provide('arrasteOrganograma', {
  habilitado: computed(() => podeEditar.value && !salvandoOrganograma.value),
  emArraste,
  soltar: soltarNoOrganograma,
  abrirBases: abrirBasesDaPessoa,
  abrirVaga: id => vagaPorId.value.get(id) && abrirOcuparVaga(vagaPorId.value.get(id))
})

// ---------- exportar

// Exporta o organograma em imagens 4K (3840 × 2160, 16:9), no tema da tela.
// As medidas abaixo são de uma tela 1920 × 1080, dobradas na hora de gerar. Se o desenho inteiro cabe numa imagem com o texto legível (ao menos
// LEITURA_MINIMA do tamanho da tela), sai um arquivo só; senão, divide pelos
// galhos do primeiro nível abaixo do topo — o máximo que ainda fica legível
// em cada imagem — e cada imagem repete o topo.
const desenhoOrganograma = ref(null)
const indicadores = computed(() => [
  { chave: '', rotulo: 'Indiretos', icone: 'groups', valor: pessoas.value.length },
  {
    chave: 'alocados',
    rotulo: 'Alocados',
    icone: 'how_to_reg',
    valor: pessoas.value.filter(estaAlocado).length
  },
  {
    chave: 'semSetor',
    rotulo: 'Sem setor',
    icone: 'person_search',
    valor: pessoas.value.filter(p => !estaAlocado(p)).length
  },
  {
    chave: 'vagasVazias',
    rotulo: 'Vagas vazias',
    icone: 'event_seat',
    valor: vagas.value.filter(v => !ocupantePorVaga.value.has(v.id)).length
  },
  {
    chave: 'extras',
    rotulo: 'Extras',
    icone: 'person_add_alt',
    valor: alocados.value.filter(ehExtra).length
  },
  {
    chave: 'afastados',
    rotulo: 'Afastados',
    icone: 'event_busy',
    valor: pessoas.value.filter(p => p.afastado).length
  }
  // quem só consulta não vê a lista "Sem setor", então nem o indicador dela;
  // sem BID nenhum ainda, os de vagas não dizem nada
]
  .filter(indicador => podeEditar.value || indicador.chave !== 'semSetor')
  .filter(indicador => vagas.value.length || !['vagasVazias', 'extras'].includes(indicador.chave)))

function alternarStatus(chave) {
  filtroStatus.value = filtroStatus.value === chave ? '' : chave
}

// ============================================================
// RESPONSÁVEL: pesquisa (os dois diálogos usam)
// ============================================================

// o cadastro tem ~1.000 pessoas: só lista depois de 2 letras digitadas, e
// no máximo 50 opções, para o campo não travar
const termoResponsavel = ref('')

const opcoesResponsavelSelect = computed(() => {
  const termo = termoResponsavel.value.trim().toLowerCase()
  const selecionadas = [alocacao.responsavelChapa, trocaResponsavel.chapa, ocupar.responsavelChapa].filter(Boolean)
  const lista = termo.length < 2
    ? responsaveis.value.filter(r => selecionadas.includes(r.chapa))
    : responsaveis.value
      .filter(r => `${r.nome} ${r.chapa}`.toLowerCase().includes(termo))
      .slice(0, 50)
  return lista.map(r => ({ label: `${r.nome} (${r.chapa})`, value: r.chapa, ...r }))
})

function filtrarResponsaveis(termo, atualizar) {
  atualizar(() => {
    termoResponsavel.value = termo || ''
  })
}

// ============================================================
// ALOCAR / MOVER / ADICIONAR
// ============================================================

// modo 'pessoa': veio da pessoa (fixa; escolhe setor)
// modo 'setor': veio do botão do cartão (setor fixo; escolhe a pessoa)
const alocacao = reactive({
  aberto: false,
  modo: 'pessoa',
  chapa: null,
  setor: null,
  setorDigitado: '',
  base: null,
  basesGerente: [],
  responsavelChapa: null,
  funcao: null,
  subsetor: null,
  subsetorDigitado: '',
  observacao: '',
  // vaga do BID que ocupa (null = extra)
  vagaId: null
})
const salvando = ref(false)
const pessoaAlocacao = computed(() => pessoas.value.find(p => p.chapa === alocacao.chapa))

// o setor pode ter sido só digitado (sem Enter): vale o texto do campo
const setorEscolhido = computed(() =>
  String(alocacao.setor || alocacao.setorDigitado || '')
    .trim()
    .replace(/\s+/g, ' ')
    .toUpperCase()
)

// O texto do campo de subsetor É o valor: digitar um novo ou escolher da
// lista. Guardar só o texto à parte não basta — ao clicar fora do campo (no
// Salvar) o Quasar limpa o texto em edição e o subsetor ia vazio.
function digitarSubsetor(alvo, valor) {
  alvo.subsetorDigitado = valor || ''
  alvo.subsetor = valor || null
}

// sugestão de responsável: o mais comum no setor + base escolhidos
watch(
  () => [setorEscolhido.value, alocacao.base],
  ([setor, base]) => {
    if (!setor || !base || alocacao.responsavelChapa) return
    const contagem = new Map()
    for (const p of alocados.value) {
      if (p.alocacao.setor === setor && p.alocacao.base === base && p.alocacao.responsavel_chapa) {
        const chapa = p.alocacao.responsavel_chapa
        contagem.set(chapa, (contagem.get(chapa) || 0) + 1)
      }
    }
    const [maisComum] = [...contagem.entries()].sort((a, b) => b[1] - a[1])
    if (maisComum) alocacao.responsavelChapa = maisComum[0]
  }
)

// ---------- linhas do cartão do setor (como o BID)

function peloNome(a, b) {
  return a.nome.localeCompare(b.nome, 'pt-BR')
}

// Cada base com uma cor fixa (a paleta das disciplinas, que já se ajusta ao
// modo escuro): a mesma base tem a mesma cor em todos os setores
const CORES_DAS_BASES = {
  BCB: 'var(--tipo-p8)',
  BDC: 'var(--tipo-p1)',
  ITM: 'var(--tipo-p3)',
  PDS: 'var(--tipo-p4)',
  PDT: 'var(--tipo-p5)',
  STI: 'var(--tipo-p2)',
  'SPOT STI': 'var(--tipo-p9)'
}
const CORES_DE_SOBRA = ['var(--tipo-p6)', 'var(--tipo-p7)', 'var(--tipo-p10)']
// gerente sem base (indiretos.py: BASE_GERENCIA) fica neutro
const BASE_GERAL = 'GERAL'

function corDaBase(base) {
  if (!base || base === BASE_GERAL) return null
  if (CORES_DAS_BASES[base]) return CORES_DAS_BASES[base]
  const soma = [...base].reduce((total, letra) => total + letra.charCodeAt(0), 0)
  return CORES_DE_SOBRA[soma % CORES_DE_SOBRA.length]
}

// vagas vazias do setor (sem olhar os filtros)
function vagasVaziasDoSetor(setor) {
  return vagas.value.filter(v => v.setor === setor && !ocupantePorVaga.value.has(v.id))
}

// Uma linha por vaga, na ordem do BID (com quem ocupa, ou vazia), e no fim os
// extras. Só entra quem passou nos filtros da página; vaga vazia some com os
// filtros que só pessoas têm. Setor sem BID: as pessoas pelo nome.
function linhasDoCartao(grupo) {
  const pessoasDoGrupo = grupo.bases.flatMap(b => b.responsaveis.flatMap(t => t.pessoas))
  if (!setoresComBid.value.has(grupo.nome)) {
    return pessoasDoGrupo
      .slice()
      .sort(peloNome)
      .map(pessoa => ({ chave: pessoa.chapa, pessoa, vaga: null, extra: false }))
  }
  const visiveis = new Set(pessoasDoGrupo.map(p => p.chapa))
  const comVazias = vagasVaziasNoCartao(grupo.nome).length > 0
  const linhas = []
  for (const vaga of vagas.value.filter(v => v.setor === grupo.nome)) {
    const ocupante = ocupantePorVaga.value.get(vaga.id)
    if (ocupante ? visiveis.has(ocupante.chapa) : comVazias) {
      linhas.push({ chave: `vaga-${vaga.id}`, pessoa: ocupante || null, vaga, extra: false })
    }
  }
  for (const pessoa of pessoasDoGrupo.filter(p => !vagaDe(p)).sort(peloNome)) {
    linhas.push({ chave: pessoa.chapa, pessoa, vaga: null, extra: true })
  }
  return linhas
}

// ============================================================
// OCUPAR VAGA (na linha do cartão)
// ============================================================
//
// modo 'vaga': clicou "Ocupar" numa vaga vazia e escolhe a pessoa (extras do
// setor primeiro, depois quem está sem setor e, por último, de outro setor).
// Quem não é do setor é alocado nele na hora: pede só base e responsável.
// modo 'pessoa': clicou "Pôr na vaga" num extra e escolhe a vaga vazia.

const ocupar = reactive({
  aberto: false,
  modo: 'vaga',
  setor: '',
  vaga: null,
  pessoa: null,
  chapa: null,
  vagaId: null,
  base: null,
  responsavelChapa: null,
  salvando: false,
  erro: ''
})
function abrirPorNaVaga(pessoa) {
  const setor = pessoa.alocacao.setor
  const vazias = vagasVaziasDoSetor(setor)
  // sugere a vaga da mesma função da pessoa, se houver
  const mesma = vazias.find(v => normalizarTexto(v.funcao) === normalizarTexto(funcaoExibida(pessoa)))
  Object.assign(ocupar, {
    aberto: true,
    modo: 'pessoa',
    setor,
    vaga: null,
    pessoa,
    chapa: pessoa.chapa,
    vagaId: (mesma || vazias[0] || {}).id || null,
    base: null,
    responsavelChapa: null,
    salvando: false,
    erro: ''
  })
}

const pessoaParaOcupar = computed(() =>
  ocupar.modo === 'pessoa' ? ocupar.pessoa : pessoas.value.find(p => p.chapa === ocupar.chapa) || null
)
// quem não está no setor da vaga é alocado nele junto (precisa de base e responsável)
const ocuparAlocaNoSetor = computed(
  () => Boolean(pessoaParaOcupar.value && pessoaParaOcupar.value.alocacao?.setor !== ocupar.setor)
)
// escolheu alguém de fora: sugere a base e o responsável mais comuns do setor
watch(
  () => ocupar.chapa,
  () => {
    if (!ocupar.aberto || ocupar.modo !== 'vaga' || !ocuparAlocaNoSetor.value) return
    const doSetor = alocados.value.filter(p => p.alocacao.setor === ocupar.setor)
    const maisComum = valores => {
      const contagem = new Map()
      for (const v of valores.filter(Boolean)) contagem.set(v, (contagem.get(v) || 0) + 1)
      return [...contagem.entries()].sort((a, b) => b[1] - a[1])[0]?.[0] || null
    }
    // a vaga posicionada no organograma já diz a base e o chefe
    ocupar.base = ocupar.vaga?.base || maisComum(doSetor.map(p => p.alocacao.base))
    ocupar.responsavelChapa =
      ocupar.vaga?.responsavel_chapa ||
      maisComum(doSetor.filter(p => p.alocacao.base === ocupar.base).map(p => p.alocacao.responsavel_chapa))
  }
)

// organograma: vagas arrastadas ficam abaixo de alguém e/ou numa base; na
// caixa "Vagas vazias", saem da cadeia
async function posicionarVagas(origem, alvo) {
  let corpo
  let mensagem
  const quantas = origem.vagaIds.length === 1 ? 'A vaga' : `As ${origem.vagaIds.length} vagas`
  if (alvo.limparVagas) {
    corpo = {}
    mensagem = `${quantas} de ${origem.cargo} ${origem.vagaIds.length === 1 ? 'saiu' : 'saíram'} da cadeia.`
  } else {
    const chefe = alvo.grupo ? alvo.chefe : alvo.chapa
    const nomeDoChefe = alvo.grupo ? alvo.chefeNome : alvo.nome
    const base = alvo.base || alocadoPorChapa.value.get(chefe)?.alocacao.base || ''
    if (alvo.externo) {
      avisoOrganograma.value = { tipo: 'erro', texto: `${nomeDoChefe} está fora deste setor.` }
      return
    }
    corpo = { base, responsavel_chapa: chefe || '' }
    const verbo = origem.vagaIds.length === 1 ? 'fica' : 'ficam'
    mensagem = `${quantas} de ${origem.cargo} agora ${verbo}${chefe ? ` abaixo de ${nomeDoChefe}` : ''}${base ? ` em ${base}` : ''}.`
  }
  salvandoOrganograma.value = true
  avisoOrganograma.value = { tipo: '', texto: '' }
  try {
    await chamarApi(
      '/api/indiretos/vagas/posicao',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ vaga_ids: origem.vagaIds, ...corpo })
      },
      'Não foi possível posicionar a vaga.'
    )
    avisoOrganograma.value = { tipo: 'ok', texto: mensagem }
    await carregar()
  } catch (e) {
    avisoOrganograma.value = { tipo: 'erro', texto: e.message }
  } finally {
    salvandoOrganograma.value = false
  }
}

// organograma: pessoa solta numa vaga vazia passa a ocupá-la
async function soltarNaVaga(origem, alvo) {
  if (origem.chapas) {
    avisoOrganograma.value = { tipo: 'erro', texto: 'Arraste uma pessoa por vez para a vaga.' }
    return
  }
  salvandoOrganograma.value = true
  avisoOrganograma.value = { tipo: '', texto: '' }
  try {
    await chamarApi(
      '/api/indiretos/vagas/ocupar',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ vaga_id: alvo.vagaIds[0], chapa: origem.chapa })
      },
      'Não foi possível ocupar a vaga.'
    )
    avisoOrganograma.value = { tipo: 'ok', texto: `${origem.nome} agora ocupa a vaga de ${alvo.cargo}.` }
    await carregar()
  } catch (e) {
    avisoOrganograma.value = { tipo: 'erro', texto: e.message }
  } finally {
    salvandoOrganograma.value = false
  }
}

// ---------- vaga no diálogo de alocar

// vagas do setor escolhido que a pessoa pode ocupar: as vazias e a dela
const opcoesVagaDialogo = computed(() => {
  const lista = vagas.value
    .filter(v => v.setor === setorEscolhido.value)
    .filter(v => {
      const ocupante = ocupantePorVaga.value.get(v.id)
      return !ocupante || ocupante.chapa === alocacao.chapa
    })
  // várias vagas vazias da mesma função: basta uma opção por função
  const vistas = new Set()
  const opcoes = []
  for (const vaga of lista) {
    const dela = ocupantePorVaga.value.get(vaga.id)?.chapa === alocacao.chapa
    if (!dela && vistas.has(vaga.funcao)) continue
    if (!dela) vistas.add(vaga.funcao)
    const vazias = lista.filter(v => v.funcao === vaga.funcao && !ocupantePorVaga.value.has(v.id)).length
    opcoes.push({
      label: vaga.funcao,
      value: vaga.id,
      caption: dela ? 'vaga atual' : `${vazias} ${vazias === 1 ? 'vazia' : 'vazias'}`
    })
  }
  return [{ label: 'Sem vaga (extra)', value: null, caption: 'fica como extra no setor' }, ...opcoes]
})
// trocou o setor (ou a pessoa): se a vaga escolhida não é do setor, sugere
// uma vaga vazia da mesma função da pessoa
watch(
  () => [setorEscolhido.value, alocacao.chapa],
  () => {
    if (!alocacao.aberto) return
    const atual = vagaPorId.value.get(alocacao.vagaId)
    if (atual && atual.setor === setorEscolhido.value) return
    const pessoa = pessoaAlocacao.value
    // continua no setor de hoje: fica como está (extra continua extra)
    if (pessoa?.alocacao && pessoa.alocacao.setor === setorEscolhido.value) {
      alocacao.vagaId = pessoa.alocacao.vaga_id || null
      return
    }
    const funcao = normalizarTexto(alocacao.funcao || (pessoa ? funcaoExibida(pessoa) : ''))
    const sugerida = opcoesVagaDialogo.value.find(
      o => o.value && normalizarTexto(o.label) === funcao && o.caption !== 'vaga atual'
    )
    alocacao.vagaId = sugerida ? sugerida.value : null
  }
)

// ============================================================
// FUNÇÃO NA PÁGINA (só a mostrada aqui; o cadastro não muda)
// ============================================================

// A função escolhida na página, se houver; senão, a do cadastro
function funcaoExibida(pessoa) {
  return pessoa.alocacao?.funcao || pessoa.funcao || ''
}

// ============================================================
// TROCAR RESPONSÁVEL (pessoa ou grupo)
// ============================================================

const trocaResponsavel = reactive({
  aberto: false,
  pessoas: [],
  responsavelAtual: null,
  chapa: null
})

function abrirTrocaResponsavel(grupo) {
  termoResponsavel.value = ''
  Object.assign(trocaResponsavel, {
    aberto: true,
    // troca só quem responde DIRETO a ele: quem está abaixo de um
    // sub-responsável (ex.: equipe do Rikelme) continua com o seu chefe
    pessoas: grupo.chapa
      ? grupo.pessoas.filter(p => p.alocacao.responsavel_chapa === grupo.chapa)
      : grupo.pessoas,
    responsavelAtual: grupo.responsavel || null,
    chapa: grupo.responsavel?.chapa || null
  })
}

// Organograma do setor e o que se edita nele.
const refDialogoOrganograma = ref(null)

function abrirBasesDaPessoa(...args) {
  return refDialogoOrganograma.value.abrirBasesDaPessoa(...args)
}

const telaDialogoOrganograma = {
  BLOCO,
  SETOR_GERENCIA,
  abrirAdicionarNoSetor,
  abrirVagasDoSetor,
  abrirVisaoGeral,
  alocadoPorChapa,
  alocados,
  avisoOrganograma,
  bases,
  carregar,
  chamarApi,
  desenhoOrganograma,
  digitarSubsetor,
  ehExtra,
  escolhaDoChefe,
  funcaoExibida,
  gruposSetor,
  montarGruposSetor,
  nomeCurto,
  ordemBid,
  organograma,
  podeEditar,
  posicaoNoBid,
  responsavelPorChapa,
  salvandoOrganograma,
  salvarOrganograma,
  setoresGerencia,
  soltarNoOrganograma,
  subsetorEfetivo,
  topoDaCadeia,
  vagaDe,
  vagasVaziasDoSetor
}

// Alocar ou mover uma pessoa.
const refDialogoAlocarPessoa = ref(null)

function abrirAlocacao(...args) {
  return refDialogoAlocarPessoa.value.abrirAlocacao(...args)
}

function abrirAdicionarNoSetor(...args) {
  return refDialogoAlocarPessoa.value.abrirAdicionarNoSetor(...args)
}

const telaDialogoAlocarPessoa = {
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
}

// Vagas do setor (BID).
const refDialogoVagasSetor = ref(null)

function abrirVagasDoSetor(...args) {
  return refDialogoVagasSetor.value.abrirVagasDoSetor(...args)
}

const telaDialogoVagasSetor = {
  carregar,
  chamarApi,
  funcoes,
  normalizarTexto,
  textoResumoVagas,
  vagas,
  vagasDoSetorPorFuncao
}

// Ocupar uma vaga do BID.
const refDialogoOcuparVaga = ref(null)

function abrirOcuparVaga(...args) {
  return refDialogoOcuparVaga.value.abrirOcuparVaga(...args)
}

const telaDialogoOcuparVaga = {
  SETOR_GERENCIA,
  alocados,
  bases,
  carregar,
  chamarApi,
  erro,
  filtrarResponsaveis,
  funcaoExibida,
  normalizarTexto,
  ocupar,
  ocuparAlocaNoSetor,
  opcoesResponsavelSelect,
  peloNome,
  pessoaParaOcupar,
  pessoas,
  sucesso,
  termoResponsavel,
  vagaDe,
  vagaPorId,
  vagasVaziasDoSetor
}

// Trocar o responsável de uma pessoa ou de um grupo.
const telaDialogoTrocarResponsavel = {
  carregar,
  chamarApi,
  erro,
  filtrarResponsaveis,
  opcoesResponsavelSelect,
  responsavelPorChapa,
  salvando,
  sucesso,
  trocaResponsavel
}

// Alocação dos indiretos por planilha.
const refDialogoPlanilhaIndiretos = ref(null)

function abrirPlanilha(...args) {
  return refDialogoPlanilhaIndiretos.value.abrirPlanilha(...args)
}

const telaDialogoPlanilhaIndiretos = {
  carregar,
  chamarApi,
  erro,
  sucesso
}
</script>

<style scoped src="../css/paginas/alocacao-indiretos.css"></style>
