<template>
  <q-layout view="hHh Lpr lFf">
    <MarcaDaguaFundo />

    <CabecalhoApp
      titulo="Banco de Dados"
      :carregando="carregando"
      @atualizar="carregarDados"
    />

    <q-page-container>
      <q-page class="q-pa-md banco-page">
        <!-- ================================================== -->
        <!-- CABEÇALHO -->
        <!-- ================================================== -->

        <div class="q-mb-md">
          <div class="text-h5"> Banco de Dados </div>

          <div class="text-subtitle2 text-grey-7">
            Gerenciamento de equipes e colaboradores
          </div>
        </div>

        <!-- ================================================== -->
        <!-- STATUS -->
        <!-- ================================================== -->

        <q-banner v-if="erro" class="bg-red-1 text-negative q-mb-md" rounded>
          {{ erro }}
        </q-banner>

        <!-- ================================================== -->
        <!-- FILTROS -->
        <!-- ================================================== -->

        <q-card flat bordered class="q-mb-md barra-filtros">
          <q-card-section>
            <div class="row items-center q-col-gutter-md">
              <div class="col-12 col-sm-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="baseSelecionada"
                  :options="opcoesBases"
                  icon="place"
                  label="Base"
                  @update:model-value="atualizarSelecaoBases"
                />
              </div>

              <div class="col-12 col-sm-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="tipoSelecionado"
                  :options="opcoesTipos"
                  icon="category"
                  label="Tipo"
                  @update:model-value="atualizarSelecaoTipo"
                />
              </div>

              <div class="col-12 col-sm-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="setorSelecionado"
                  :options="opcoesSetores"
                  icon="apartment"
                  label="Setor"
                  @update:model-value="atualizarSelecaoSetor"
                />
              </div>

              <div class="col-12 col-sm-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="gerenteSelecionado"
                  :options="opcoesGerentes"
                  icon="supervisor_account"
                  label="Gerente"
                  @update:model-value="atualizarSelecaoGerente"
                />
              </div>

              <div class="col-12 col-sm-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="coordenadorSelecionado"
                  :options="opcoesCoordenadores"
                  icon="badge"
                  label="Coordenador"
                  @update:model-value="atualizarSelecaoCoordenador"
                />
              </div>

              <div class="col-12 col-sm-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="supervisorSelecionado"
                  :options="opcoesSupervisores"
                  icon="engineering"
                  label="Supervisor"
                  @update:model-value="atualizarSelecaoSupervisor"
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

            <div class="row items-center q-col-gutter-sm q-mt-none">
              <div class="col-12 col-md busca-topo">
                <q-input
                  v-model="filtroEquipe"
                  debounce="200"
                  outlined
                  dense
                  clearable
                  placeholder="Prefixo, base, nome ou chapa..."
                >
                  <template #prepend>
                    <q-icon name="search" />
                  </template>
                  <q-tooltip>
                    Busca pelo prefixo e base da equipe e também pelo nome ou
                    chapa de quem está alocado. Ao achar uma pessoa, a equipe
                    dela já abre com a linha destacada.
                  </q-tooltip>
                </q-input>
              </div>

              <div class="col-auto">
                <q-btn-toggle
                  v-model="situacaoAlocacao"
                  dense
                  no-caps
                  unelevated
                  toggle-color="primary"
                  color="grey-3"
                  text-color="grey-8"
                  :options="[
                    { label: 'Todas', value: 'TODAS' },
                    { label: 'Completas', value: 'COMPLETAS' },
                    { label: 'Incompletas', value: 'INCOMPLETAS' }
                  ]"
                />
              </div>

              <div v-if="!somenteLeitura" class="col-auto">
                <q-btn
                  outline
                  dense
                  color="primary"
                  no-caps
                  label="Alocação em massa"
                  @click="abrirPlanilhaAlocacoes"
                />
              </div>

              <!-- contagens juntas, numa linha só, encostadas à direita -->
              <div class="col-auto contagens-topo">
                <q-chip dense class="chip-tonal" style="--cor-chip: var(--marca)">
                  {{ equipesFiltradas.length }} equipes
                </q-chip>
                <q-chip dense class="chip-tonal" style="--cor-chip: var(--positivo)">
                  {{ textoChipAlocados }}
                </q-chip>
                <q-chip dense class="chip-tonal" style="--cor-chip: var(--neutro)">
                  {{ colaboradoresLivres }} livres
                </q-chip>
                <q-chip dense class="chip-tonal" style="--cor-chip: var(--afastado)">
                  {{ colaboradoresAfastados }} fora de operação
                </q-chip>
              </div>
            </div>
          </q-card-section>
        </q-card>

        <!-- ================================================== -->
        <!-- CONTEÚDO -->
        <!-- ================================================== -->

        <div v-if="carregando && primeiraCarga" class="row justify-center q-pa-xl">
          <q-spinner color="primary" size="50px" />
        </div>

        <div v-else class="row q-col-gutter-md">
          <!-- ================================================= -->
          <!-- EQUIPES -->
          <!-- ================================================= -->

          <div class="col-12 col-lg-8">
            <q-card bordered>
              <q-card-section>
                <div class="row items-center q-col-gutter-sm">
                  <div class="col">
                    <div class="text-h6"> Equipes </div>
                  </div>

                  <div v-if="usuario?.ignora_vinculos" class="col-auto">
                    <q-btn
                      v-if="!somenteLeitura"
                      outline
                      dense
                      size="sm"
                      color="negative"
                      label="Remover todas as alocações"
                      :disable="!vagasOcupadas"
                      :loading="limpandoAlocacoes"
                      @click="removerTodasAlocacoes"
                    >
                      <q-tooltip>
                        {{
                          vagasOcupadas
                            ? `Libera as ${vagasOcupadas} vagas ocupadas de todas as bases`
                            : 'Nenhum colaborador alocado'
                        }}
                      </q-tooltip>
                    </q-btn>
                  </div>
                </div>
              </q-card-section>

              <q-separator />

              <q-list separator>
                <!--
                  A chave leva o texto da busca junto de propósito: quando a
                  busca muda, o item é recriado e o :default-opened volta a
                  ser avaliado — é o que faz a equipe da pessoa encontrada
                  abrir sozinha, sem tirar do usuário o direito de recolher
                  depois na mão (o que um :model-value fixo impediria).
                -->
                <q-expansion-item
                  v-for="equipe in equipesNaTela"
                  :key="`${equipe.id}-${textoBuscaEquipe}-${prefixoParaAbrir}`"
                  :default-opened="
                    buscaCasaComPessoa(equipe) ||
                    (!!prefixoParaAbrir && equipe.prefixo === prefixoParaAbrir)
                  "
                  expand-separator
                  :label="(equipe.prefixo || 'Equipe') + (equipe.extra ? ' · EXTRA' : '')"
                  :caption="`${equipe.base || ''} — ${descricaoQuantidadeVagas(equipe)}`"
                  header-class="equipe-header"
                  expand-icon="fiber_manual_record"
                  expanded-icon="fiber_manual_record"
                  :expand-icon-class="
                    equipePreenchida(equipe) ? 'text-positive' : 'text-negative'
                  "
                >
                  <q-card flat>
                    <q-card-section class="q-pb-none text-right">
                      <q-btn
                        v-if="ehEquipeFolguista(equipe) && !somenteLeitura"
                        outline
                        dense
                        size="sm"
                        color="primary"
                        label="Adicionar Folguista Extra"
                        class="q-mr-sm"
                        @click="abrirFolguistaExtra(equipe)"
                      />

                      <q-btn
                        v-if="!somenteLeitura"
                        outline
                        dense
                        size="sm"
                        color="negative"
                        label="Remover todos os colaboradores"
                        :disable="!equipe.vagas.some(vaga => vaga.colaborador)"
                        @click="liberarEquipe(equipe)"
                      >
                        <q-tooltip
                          v-if="!equipe.vagas.some(vaga => vaga.colaborador)"
                        >
                          Nenhum colaborador alocado nesta equipe
                        </q-tooltip>
                      </q-btn>
                    </q-card-section>

                    <q-card-section>
                      <div
                        class="row items-center text-center text-caption text-grey-7 text-weight-medium q-pb-sm"
                      >
                        <div class="col-12 col-sm-1">CHAPA</div>
                        <div class="col-12 col-sm-3">Colaborador</div>
                        <div class="col-12 col-sm-2">Função cadastrada</div>
                        <div class="col-12 col-sm-2">Vaga</div>
                        <div class="col-12 col-sm-1">Equipe</div>
                        <div class="col-12 col-sm-1">Status</div>
                        <div class="col-12 col-sm-2">Ações</div>
                      </div>

                      <div v-if="!vagasExibidas(equipe).length" class="text-grey-7">
                        Nenhuma vaga cadastrada.
                      </div>

                      <div
                        v-for="vaga in vagasExibidas(equipe)"
                        :key="vaga.id"
                        class="row items-center text-center q-py-sm"
                        :class="{ 'linha-encontrada': vagaCasaComBusca(vaga) }"
                      >
                        <div class="col-12 col-sm-1 text-caption">
                          {{ vaga.colaborador?.chapa || '-' }}
                        </div>

                        <div class="col-12 col-sm-3">
                          {{ vaga.colaborador?.nome || 'Vaga livre' }}
                          <div
                            v-if="vaga.colaborador?.observacao"
                            class="observacao-colaborador"
                          >
                            <q-icon name="sticky_note_2" size="14px" />
                            {{ vaga.colaborador.observacao }}
                            <q-tooltip v-if="descreverObservacaoPor(vaga.colaborador)">
                              Observação de {{ descreverObservacaoPor(vaga.colaborador) }}
                            </q-tooltip>
                          </div>
                        </div>

                        <div class="col-12 col-sm-2 text-caption">
                          {{ vaga.colaborador?.funcao || '-' }}
                        </div>

                        <div class="col-12 col-sm-2 text-weight-medium">
                          {{ vaga.funcao_er || 'Não informada' }}
                          <div v-if="vaga.eh_extra">
                            <q-chip
                              color="amber-8"
                              text-color="white"
                              size="sm"
                              icon="star"
                              class="q-ma-none"
                            >
                              EXTRA
                            </q-chip>
                          </div>
                        </div>

                        <div class="col-12 col-sm-1 text-caption">
                          {{ vaga.tipo || '-' }}
                        </div>

                        <div class="col-12 col-sm-1 flex justify-center items-center">
                          <q-chip
                            v-if="vaga.colaborador"
                            color="positive"
                            text-color="white"
                            size="sm"
                          >
                            ALOCADO
                          </q-chip>

                          <q-chip
                            v-else
                            color="grey-5"
                            text-color="white"
                            size="sm"
                          >
                            LIVRE
                          </q-chip>
                        </div>

                        <!-- botões sempre numa linha, alinhados entre as vagas -->
                        <div class="col-12 col-sm-2 acoes-vaga">
                          <template v-if="vaga.colaborador">
                            <q-btn
                              v-if="!somenteLeitura"
                              flat
                              round
                              dense
                              :color="vaga.colaborador.observacao ? 'amber-9' : 'grey-7'"
                              icon="edit_note"
                              aria-label="Observação do colaborador"
                              @click="abrirObservacao(vaga.colaborador)"
                            >
                              <q-tooltip>
                                {{ vaga.colaborador.observacao ? 'Editar observação' : 'Adicionar observação' }}
                              </q-tooltip>
                            </q-btn>

                            <q-btn
                              v-if="!somenteLeitura"
                              flat
                              round
                              dense
                              color="primary"
                              icon="swap_horiz"
                              aria-label="Trocar colaborador"
                              @click="abrirEdicaoAlocacao(vaga)"
                            />

                            <q-btn
                              v-if="!somenteLeitura && podeRemoverVaga(vaga)"
                              flat
                              round
                              dense
                              color="negative"
                              icon="person_remove"
                              aria-label="Remover colaborador"
                              :loading="removendoComposicaoId === vaga.id"
                              :disable="removendoComposicaoId !== null"
                              @click="removerColaborador(vaga.id)"
                            />
                          </template>

                          <q-btn
                            v-else-if="!somenteLeitura"
                            flat
                            round
                            dense
                            color="primary"
                            icon="person_add"
                            aria-label="Alocar colaborador"
                            @click="abrirAlocacaoParaVaga(equipe, vaga)"
                          />

                          <q-btn
                            v-if="!somenteLeitura && !vaga.colaborador && podeExcluirVaga(vaga)"
                            flat
                            round
                            dense
                            color="negative"
                            icon="delete"
                            aria-label="Excluir vaga"
                            :loading="removendoComposicaoId === vaga.id"
                            :disable="removendoComposicaoId !== null"
                            @click="excluirVagaExtra(equipe, vaga)"
                          />
                        </div>
                      </div>
                    </q-card-section>
                  </q-card>
                </q-expansion-item>
              </q-list>
              <div v-if="equipesFiltradas.length > equipesNaTela.length" class="text-center q-pa-sm">
                <q-btn flat no-caps color="primary" :label="`Mostrar mais (${equipesFiltradas.length - equipesNaTela.length} equipes)`" @click="limiteEquipes += PASSO" />
              </div>
            </q-card>
          </div>

          <!-- ================================================= -->
          <!-- COLABORADORES -->
          <!-- ================================================= -->

          <div class="col-12 col-lg-4">
            <q-card bordered>
              <q-card-section class="text-center">
                <div class="text-h6"> Colaboradores </div>
              </q-card-section>

              <q-separator />

              <q-card-section>
                <!-- situação: um segmentado de 4 partes iguais, numa linha só -->
                <div class="segmentado-situacao q-mb-md" role="tablist" aria-label="Situação">
                  <button
                    v-for="opcao in opcoesSituacao"
                    :key="opcao.valor"
                    type="button"
                    role="tab"
                    class="segmentado-situacao__item"
                    :class="{ ativo: statusColaborador === opcao.valor }"
                    :style="{ '--cor-chip': opcao.cor }"
                    :aria-selected="statusColaborador === opcao.valor ? 'true' : 'false'"
                    @click="statusColaborador = opcao.valor"
                  >
                    <span class="segmentado-situacao__num">{{ opcao.quantidade }}</span>
                    <span class="segmentado-situacao__rotulo">{{ opcao.rotulo }}</span>
                  </button>
                </div>

                <div class="row q-col-gutter-sm q-mb-md items-center">
                  <div class="col-auto">
                    <q-btn-toggle
                      v-model="tipoColaboradorFiltro"
                      dense
                      no-caps
                      toggle-color="primary"
                      :options="[
                        { label: 'Diretos', value: 'DIRETO' },
                        { label: 'Indiretos', value: 'INDIRETO' }
                      ]"
                    />
                  </div>

                  <div class="col">
                    <q-input
                      v-model="filtroColaborador"
                      debounce="200"
                      outlined
                      dense
                      clearable
                      placeholder="Pesquisar por nome ou chapa..."
                    >
                      <template #prepend>
                        <q-icon name="search" />
                      </template>
                    </q-input>
                  </div>
                </div>

                <q-list bordered separator class="rounded-borders">
                  <q-item
                    v-for="colaborador in colaboradoresNaTela"
                    :key="colaborador.chapa"
                    clickable
                    :disable="(colaborador.alocado && !souAdministrador) || somenteLeitura"
                    @click="selecionarColaborador(colaborador)"
                  >
                    <q-item-section class="text-center">
                      <q-item-label>
                        {{ colaborador.nome }}
                      </q-item-label>

                      <q-item-label caption>
                        {{ colaborador.funcao }}
                      </q-item-label>

                      <q-item-label caption>
                        SEÇÃO: {{ colaborador.secao_tratada || colaborador.secao || 'Não informada' }}
                      </q-item-label>

                      <q-item-label v-if="colaborador.tipo_ccusto" caption>
                        Tipo de ccusto: {{ colaborador.tipo_ccusto }}
                      </q-item-label>

                      <q-item-label v-if="colaborador.alocado" caption class="text-weight-medium">
                        EQUIPE: {{ equipeAtualDoColaborador(colaborador.chapa) }}
                      </q-item-label>

                      <!-- indiretos: vem da página Indiretos -->
                      <q-item-label
                        v-else-if="ehIndireto(colaborador) && colaborador.setor_indireto"
                        caption
                        class="text-weight-medium"
                      >
                        SETOR: {{ colaborador.setor_indireto }}
                      </q-item-label>
                      <q-item-label
                        v-else-if="ehIndireto(colaborador) && colaborador.lidera_indiretos"
                        caption
                        class="text-weight-medium"
                      >
                        RESPONSÁVEL NA PÁGINA INDIRETOS
                      </q-item-label>

                      <q-item-label v-if="veMotivo && colaborador.desligado" caption>
                        Desligamento em: {{ formatarDataDesligamento(colaborador.data_desligamento) }}
                      </q-item-label>

                      <q-item-label v-else-if="veMotivo && colaborador.afastado" caption>
                        Justificativa: {{ colaborador.justificativa_afastamento || 'Não informada' }}
                      </q-item-label>

                      <q-item-label v-if="veMotivo && colaborador.afastado" caption>
                        {{ colaborador.desligado ? 'Registrado por' : 'Afastado por' }}:
                        {{ descreverAfastadoPor(colaborador) }}
                      </q-item-label>

                      <q-item-label v-if="colaborador.observacao" caption>
                        <span class="observacao-colaborador">
                          <q-icon name="sticky_note_2" size="14px" />
                          {{ colaborador.observacao }}
                          <q-tooltip v-if="descreverObservacaoPor(colaborador)">
                            Observação de {{ descreverObservacaoPor(colaborador) }}
                          </q-tooltip>
                        </span>
                      </q-item-label>
                    </q-item-section>

                    <q-item-section side class="text-center">
                      <q-chip
                        v-if="estaAlocado(colaborador)"
                        color="positive"
                        text-color="white"
                        size="sm"
                      >
                        ALOCADO
                      </q-chip>

                      <q-chip
                        v-else-if="colaborador.afastado"
                        color="amber-8"
                        text-color="white"
                        size="sm"
                      >
                        {{ !veMotivo ? 'FORA DE OPERAÇÃO' : colaborador.desligado ? 'DESLIGADO' : 'AFASTADO' }}
                      </q-chip>

                      <q-chip
                        v-else
                        color="grey-6"
                        text-color="white"
                        size="sm"
                      >
                        LIVRE
                      </q-chip>
                    </q-item-section>
                  </q-item>
                </q-list>
                <div v-if="colaboradoresFiltrados.length > colaboradoresNaTela.length" class="text-center q-pa-sm">
                  <q-btn flat no-caps color="primary" :label="`Mostrar mais (${colaboradoresFiltrados.length - colaboradoresNaTela.length} colaboradores)`" @click="limiteColaboradores += PASSO" />
                </div>
              </q-card-section>
            </q-card>
          </div>
        </div>
      </q-page>
    </q-page-container>

    <DialogoAlocacao ref="refDialogoAlocacao" :tela="telaDialogoAlocacao" />

    <!-- ================================================== -->
    <!-- OBSERVAÇÃO DO COLABORADOR -->
    <!-- ================================================== -->

    <DialogoObservacao ref="refDialogoObservacao" :tela="telaDialogoObservacao" />

    <!-- ================================================== -->
    <!-- EDITAR ALOCAÇÃO (TROCAR COLABORADOR) -->
    <!-- ================================================== -->

    <DialogoEditarAlocacao ref="refDialogoEditarAlocacao" :tela="telaDialogoEditarAlocacao" />

    <!-- ================================================== -->
    <!-- FOLGUISTA EXTRA -->
    <!-- ================================================== -->

    <DialogoFolguistaExtra ref="refDialogoFolguistaExtra" :tela="telaDialogoFolguistaExtra" />

    <!-- ================================================== -->
    <!-- CONFIRMAR TRANSFERÊNCIA (colaborador já alocado) -->
    <!-- ================================================== -->

    <q-dialog v-model="confirmacaoTransferencia.aberto" persistent>
      <q-card style="min-width: 420px; max-width: 90vw">
        <q-card-section class="row items-center">
          <q-icon name="warning" color="warning" size="28px" class="q-mr-sm" />
          <div class="text-h6">Colaborador já alocado</div>
        </q-card-section>

        <q-separator />

        <q-card-section>
          <p class="q-mb-md">{{ confirmacaoTransferencia.mensagem }}</p>

          <q-list bordered dense class="rounded-borders">
            <q-item>
              <q-item-section>
                <q-item-label caption>Equipe atual</q-item-label>
                <q-item-label>
                  {{ confirmacaoTransferencia.equipe || '?' }}
                  <span v-if="confirmacaoTransferencia.base">
                    ({{ confirmacaoTransferencia.base }})
                  </span>
                </q-item-label>
              </q-item-section>
            </q-item>

            <q-item v-if="confirmacaoTransferencia.tipoEquipe">
              <q-item-section>
                <q-item-label caption>Tipo de equipe</q-item-label>
                <q-item-label>{{ confirmacaoTransferencia.tipoEquipe }}</q-item-label>
              </q-item-section>
            </q-item>

            <q-item v-if="confirmacaoTransferencia.funcaoEr">
              <q-item-section>
                <q-item-label caption>Vaga</q-item-label>
                <q-item-label>{{ confirmacaoTransferencia.funcaoEr }}</q-item-label>
              </q-item-section>
            </q-item>
          </q-list>

          <p class="q-mt-md q-mb-none">
            Deseja transferir o colaborador mesmo assim?
          </p>
        </q-card-section>

        <q-card-actions align="right">
          <q-btn flat label="Cancelar" @click="cancelarTransferenciaPendente" />

          <q-btn
            color="primary"
            label="Confirmar transferência"
            @click="confirmarTransferenciaPendente"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- ================================================== -->
    <!-- ALOCAÇÃO EM MASSA POR PLANILHA -->
    <!-- ================================================== -->

    <DialogoPlanilhaAlocacoes ref="refDialogoPlanilhaAlocacoes" :tela="telaDialogoPlanilhaAlocacoes" />
  </q-layout>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'

import CabecalhoApp from '../components/CabecalhoApp.vue'
import MarcaDaguaFundo from '../components/MarcaDaguaFundo.vue'
import SelectFiltroMultiplo from '../components/SelectFiltroMultiplo.vue'
import {
  PODE_GERENCIAR_VAGAS,
  PODE_REMOVER_ALOCACAO,
  PODE_VER_EQUIPES,
  useSessao
} from '../composables/useSessao'
import { useConfirmacao } from '../composables/useConfirmacao'
import {
  descreverAfastadoPor,
  descreverObservacaoPor,
  ehEquipeFolguista,
  equipeCombinaComResponsavel,
  equipeCombinaComSetor,
  equipeCombinaComTipo,
  equipesParaOpcoes,
  manterSelecionadas,
  normalizarSelecaoBases,
  OPCAO_TODAS_BASES,
  opcoesResponsavelFiltro,
  opcoesSetorFiltro,
  opcoesTipoFiltro,
  proximaSelecaoBases,
  proximaSelecaoMultipla,
  RESPONSAVEL_TODOS,
  SETOR_TODOS,
  TIPO_FOLGUISTA,
  TIPO_TODOS
} from '../utils/equipes'
import {
  filtrarEOrdenarPorBusca,
  posicaoDaPessoaNaBusca,
  posicaoNaBusca
} from '../utils/busca'
import DialogoPlanilhaAlocacoes from '../components/banco-dados/DialogoPlanilhaAlocacoes.vue'
import DialogoObservacao from '../components/banco-dados/DialogoObservacao.vue'
import DialogoEditarAlocacao from '../components/banco-dados/DialogoEditarAlocacao.vue'
import DialogoFolguistaExtra from '../components/banco-dados/DialogoFolguistaExtra.vue'
import DialogoAlocacao from '../components/banco-dados/DialogoAlocacao.vue'
definePage({ meta: { permissao: PODE_VER_EQUIPES } })

const {
  usuario,
  temPermissao,
  lerBasesSelecionadas,
  gravarBasesSelecionadas,
  filtrosCompartilhados
} = useSessao()

// Administrador, Gerente e Coordenador veem o motivo de estar fora de operação;
// os demais só veem que a pessoa está fora (o servidor nem manda o motivo).
const veMotivo = computed(() => Boolean(usuario.value?.ve_motivo))

// O Administrador também abre quem já está alocado (para editar, mover de vaga,
// mudar o tipo, a observação ou marcar fora de operação); os demais só abrem
// quem está livre.
const souAdministrador = computed(() => Boolean(usuario.value?.ignora_vinculos))

// Perfil Indireto e nível Visualizador não alteram a operação: sem os botões de
// alocar, trocar, remover, observação e fora de operação (o servidor também barra).
const somenteLeitura = computed(() =>
  Boolean(usuario.value?.le_tudo || usuario.value?.somente_leitura)
)
const { confirmar } = useConfirmacao()

// Sem a permissão remover_alocacao, a única vaga que dá pra remover é o
// Folguista Extra (não conta como vaga padrão da equipe).
function podeRemoverVaga(vaga) {
  return temPermissao(PODE_REMOVER_ALOCACAO) || Boolean(vaga?.eh_extra)
}

// Idem para excluir a vaga em si (só faz sentido vazia): sem
// gerenciar_vagas, só a de Folguista Extra pode ser excluída.
function podeExcluirVaga(vaga) {
  return temPermissao(PODE_GERENCIAR_VAGAS) || Boolean(vaga?.eh_extra)
}

// ============================================================
// ESTADO
// ============================================================

const equipes = ref([])

const colaboradores = ref([])

const carregando = ref(false)
// Spinner que OCUPA a tela inteira só na primeira abertura. Numa recarga
// (depois de alocar, salvar, aplicar planilha...) o conteúdo fica no lugar:
// trocar tudo pelo spinner desmontava a lista, a página encolhia para menos
// de uma tela e o navegador jogava a rolagem para o topo — além de fechar a
// equipe que estivesse aberta. O ícone de atualizar do cabeçalho continua
// girando, então o recarregamento não fica invisível.
const primeiraCarga = ref(true)

const erro = ref('')

const route = useRoute()
// prefixo que veio do Resumo e deve aparecer já expandido
const prefixoParaAbrir = ref('')
const baseSelecionada = ref([])
// começam do que foi escolhido na outra tela (Resumo); sem nada, "Todos"
function selecaoInicial(valores, todos) {
  return valores.length ? [...valores] : [todos]
}

const tipoSelecionado = ref(selecaoInicial(filtrosCompartilhados.value.tipos, TIPO_TODOS))
const setorSelecionado = ref(selecaoInicial(filtrosCompartilhados.value.setores, SETOR_TODOS))
const gerenteSelecionado = ref(
  selecaoInicial(filtrosCompartilhados.value.gerentes, RESPONSAVEL_TODOS)
)
const coordenadorSelecionado = ref(
  selecaoInicial(filtrosCompartilhados.value.coordenadores, RESPONSAVEL_TODOS)
)
const supervisorSelecionado = ref(
  selecaoInicial(filtrosCompartilhados.value.supervisores, RESPONSAVEL_TODOS)
)

const filtrosAtuais = computed(() => ({
  base: baseSelecionada.value,
  tipo: tipoSelecionado.value,
  setor: setorSelecionado.value,
  gerente: gerenteSelecionado.value,
  coordenador: coordenadorSelecionado.value,
  supervisor: supervisorSelecionado.value
}))

watch(
  [tipoSelecionado, setorSelecionado, gerenteSelecionado, coordenadorSelecionado, supervisorSelecionado],
  ([tipos, setores, gerentes, coordenadores, supervisores]) => {
    filtrosCompartilhados.value = {
      tipos: tipos.filter(valor => valor && valor !== TIPO_TODOS),
      setores: setores.filter(valor => valor && valor !== SETOR_TODOS),
      gerentes: gerentes.filter(valor => valor && valor !== RESPONSAVEL_TODOS),
      coordenadores: coordenadores.filter(valor => valor && valor !== RESPONSAVEL_TODOS),
      supervisores: supervisores.filter(valor => valor && valor !== RESPONSAVEL_TODOS)
    }
  },
  { deep: true }
)
const filtroEquipe = ref('')
const situacaoAlocacao = ref('TODAS')
const limpandoAlocacoes = ref(false)

const filtroColaborador = ref('')
// as duas listas são longas: desenha um pedaço de cada vez, para o filtro responder logo
const PASSO = 100
const limiteEquipes = ref(PASSO)
const limiteColaboradores = ref(PASSO)
const statusColaborador = ref('TODOS')
// Switch Direto/Indireto da tabela de Colaboradores: só "DIRETO" entra no
// conjunto disponível pra alocação (ver obter_colaboradores no backend), e
// sem esse filtro quem virasse INDIRETO desapareceria da tela sem dar pra
// reclassificar de volta.
const tipoColaboradorFiltro = ref('DIRETO')

// Opções do combo de busca nos diálogos de Alocar/Trocar/Folguista Extra.
// Inclui colaboradores JÁ ALOCADOS de propósito (com o "Alocado em ..."
// aparecendo no item) — o backend já sabe mover alguém de uma vaga para
// outra com confirmação (ver o fluxo de "conflito" em cada função de
// salvar), então esconder quem já está alocado só forçava o usuário a
// remover a pessoa da equipe atual antes, num passo a mais. Livres
// aparecem primeiro na lista.
const opcoesColaboradoresAlocacao = ref([])
// CHAPA a excluir das opções (o próprio ocupante da vaga, no diálogo de
// trocar) — sem isso a pessoa apareceria como opção pra "substituir a si
// mesma".
const chapaExcluidaAlocacao = ref('')

// Diálogo (dentro do próprio site, sem window.confirm — nativo do
// navegador pode ser bloqueado/ignorado silenciosamente, e não segue o
// visual do projeto) usado pelos 3 fluxos que podem mover alguém de uma
// equipe pra outra: Alocar, Trocar colaborador e Folguista Extra.
const confirmacaoTransferencia = ref({
  aberto: false,
  mensagem: '',
  equipe: '',
  base: '',
  tipoEquipe: '',
  funcaoEr: '',
  aoConfirmar: null
})

function abrirConfirmacaoTransferencia({ mensagem, alocacaoAtual, aoConfirmar }) {
  const atual = alocacaoAtual || {}
  confirmacaoTransferencia.value = {
    aberto: true,
    mensagem: mensagem || 'Este colaborador já está alocado em outra equipe.',
    equipe: atual.equipe || '',
    base: atual.base || '',
    tipoEquipe: atual.tipo_equipe || '',
    funcaoEr: atual.funcao_er || '',
    aoConfirmar
  }
}

function confirmarTransferenciaPendente() {
  const acao = confirmacaoTransferencia.value.aoConfirmar
  confirmacaoTransferencia.value.aberto = false
  if (acao) {
    acao()
  }
}

function cancelarTransferenciaPendente() {
  confirmacaoTransferencia.value.aberto = false
  confirmacaoTransferencia.value.aoConfirmar = null
}

const opcoesAlocacao = ref({})
const colaboradorSelecionado = ref(null)
const dialogAlocacao = ref(false)
const removendoComposicaoId = ref(null)

const afastadoAlocacao = ref(false)
const justificativaAfastamento = ref('')
// "fora de operação": afastamento (pede justificativa) ou desligamento (pede data)
const tipoForaOperacao = ref('afastamento')
const dataDesligamento = ref('')
const colaboradorEraAfastado = ref(false)

function formatarDataDesligamento(iso) {
  const [ano, mes, dia] = String(iso || '').split('-')
  return ano && mes && dia ? `${dia}/${mes}/${ano}` : 'Não informada'
}

// carrega no diálogo o estado de fora de operação do colaborador escolhido
function carregarForaOperacao(colaborador) {
  afastadoAlocacao.value = Boolean(colaborador?.afastado)
  justificativaAfastamento.value = colaborador?.justificativa_afastamento || ''
  tipoForaOperacao.value = colaborador?.desligado ? 'desligamento' : 'afastamento'
  dataDesligamento.value = colaborador?.data_desligamento || ''
  colaboradorEraAfastado.value = Boolean(colaborador?.afastado)
}

const tipoFuncaoSelecionada = ref('DIRETO')
const tipoFuncaoOriginal = ref('DIRETO')
const setoresNegocio = ref([])

// ============================================================
// BASES
// ============================================================

// Folguista Extra nao entra no calculo de completude: a equipe e considerada
// completa/incompleta so pelas vagas padrao dela.
function vagasPadrao(equipe) {
  return (equipe.vagas || []).filter(vaga => !vaga.eh_extra)
}

function equipePreenchida(equipe) {
  const vagas = vagasPadrao(equipe)

  return vagas.length > 0 && vagas.every(vaga => Boolean(vaga.colaborador))
}

function atualizarSelecaoBases(bases) {
  baseSelecionada.value = proximaSelecaoBases(baseSelecionada.value, bases)
}

function atualizarSelecaoTipo(selecao) {
  tipoSelecionado.value = proximaSelecaoMultipla(tipoSelecionado.value, selecao, TIPO_TODOS)
}

function atualizarSelecaoSetor(selecao) {
  setorSelecionado.value = proximaSelecaoMultipla(setorSelecionado.value, selecao, SETOR_TODOS)
}

function atualizarSelecaoGerente(selecao) {
  gerenteSelecionado.value = proximaSelecaoMultipla(
    gerenteSelecionado.value,
    selecao,
    RESPONSAVEL_TODOS
  )
}

function atualizarSelecaoCoordenador(selecao) {
  coordenadorSelecionado.value = proximaSelecaoMultipla(
    coordenadorSelecionado.value,
    selecao,
    RESPONSAVEL_TODOS
  )
}

function atualizarSelecaoSupervisor(selecao) {
  supervisorSelecionado.value = proximaSelecaoMultipla(
    supervisorSelecionado.value,
    selecao,
    RESPONSAVEL_TODOS
  )
}

function limparFiltros() {
  baseSelecionada.value = [OPCAO_TODAS_BASES]
  tipoSelecionado.value = [TIPO_TODOS]
  setorSelecionado.value = [SETOR_TODOS]
  gerenteSelecionado.value = [RESPONSAVEL_TODOS]
  coordenadorSelecionado.value = [RESPONSAVEL_TODOS]
  supervisorSelecionado.value = [RESPONSAVEL_TODOS]
  filtroEquipe.value = ''
  situacaoAlocacao.value = 'TODAS'
}

// nome da base -> sigla, montado a partir do que o servidor manda em cada
// equipe. Antes era uma tabela fixa aqui, que saía do ar sempre que uma base
// nova aparecia no backend.
const codigosPorBase = computed(() => {
  const mapa = {}

  for (const equipe of equipes.value) {
    const base = String(equipe.base || '').trim()

    if (base && equipe.codigo_base) {
      mapa[base] = equipe.codigo_base
    }
  }

  return mapa
})

const opcoesBases = computed(() => {
  const bases = [
    {
      label: 'Todas as bases',
      value: OPCAO_TODAS_BASES
    }
  ]

  // só as bases que ainda existem com os outros filtros escolhidos
  for (const equipe of equipesParaOpcoes(equipes.value, filtrosAtuais.value, 'base')) {
    const base = String(equipe.base || '').trim()

    if (!base) {
      continue
    }

    if (!bases.some(item => item.value === base)) {
      const codigo = codigosPorBase.value[base]
      bases.push({
        label: codigo && codigo !== base ? `${base} (${codigo})` : base,
        value: base
      })
    }
  }

  const ordenadas = bases.sort((a, b) => {
    if (a.value === OPCAO_TODAS_BASES) return -1
    if (b.value === OPCAO_TODAS_BASES) return 1
    return a.label.localeCompare(b.label, 'pt-BR')
  })

  return manterSelecionadas(ordenadas, baseSelecionada.value, OPCAO_TODAS_BASES)
})

// Os filtros se reconhecem: cada um lista só o que sobra com os outros já
// escolhidos (ver equipesParaOpcoes em utils/equipes.js)
const opcoesTipos = computed(() =>
  manterSelecionadas(
    opcoesTipoFiltro(equipesParaOpcoes(equipes.value, filtrosAtuais.value, 'tipo')),
    tipoSelecionado.value,
    TIPO_TODOS,
    valor => String(valor).toUpperCase()
  )
)

const opcoesSetores = computed(() =>
  manterSelecionadas(
    opcoesSetorFiltro(equipesParaOpcoes(equipes.value, filtrosAtuais.value, 'setor')),
    setorSelecionado.value,
    SETOR_TODOS
  )
)

const opcoesGerentes = computed(() =>
  manterSelecionadas(
    opcoesResponsavelFiltro(
      equipesParaOpcoes(equipes.value, filtrosAtuais.value, 'gerente'),
      'gerente',
      'Todos os gerentes'
    ),
    gerenteSelecionado.value,
    RESPONSAVEL_TODOS
  )
)

const opcoesCoordenadores = computed(() =>
  manterSelecionadas(
    opcoesResponsavelFiltro(
      equipesParaOpcoes(equipes.value, filtrosAtuais.value, 'coordenador'),
      'coordenador',
      'Todos os coordenadores'
    ),
    coordenadorSelecionado.value,
    RESPONSAVEL_TODOS
  )
)

const opcoesSupervisores = computed(() =>
  manterSelecionadas(
    opcoesResponsavelFiltro(
      equipesParaOpcoes(equipes.value, filtrosAtuais.value, 'supervisor'),
      'supervisor',
      'Todos os supervisores'
    ),
    supervisorSelecionado.value,
    RESPONSAVEL_TODOS
  )
)

// ============================================================
// EQUIPES FILTRADAS
// ============================================================

const textoBuscaEquipe = computed(() =>
  (filtroEquipe.value || '').trim().toLowerCase()
)

// A busca cobre a equipe (prefixo/base) E as pessoas dentro dela (nome/chapa),
// para achar "onde fulano está alocado" sem abrir equipe por equipe.
// Nome composto: "RAIMUNDO CRUZ" acha também "RAIMUNDO FERREIRA CRUZ" (ver
// utils/busca.js). A equipe com a melhor pessoa vem primeiro.
function posicaoDaVagaNaBusca(vaga) {
  const texto = textoBuscaEquipe.value
  if (!texto || !vaga?.colaborador) {
    return -1
  }
  return posicaoDaPessoaNaBusca(vaga.colaborador, texto)
}

function vagaCasaComBusca(vaga) {
  return posicaoDaVagaNaBusca(vaga) >= 0
}

function buscaCasaComPessoa(equipe) {
  return (equipe.vagas || []).some(vagaCasaComBusca)
}

// 0 = começa com a busca ... 2 = palavras em qualquer ordem; -1 = não casa.
// Vale a melhor entre o prefixo/base da equipe e as pessoas dela.
function posicaoDaEquipeNaBusca(equipe) {
  const texto = textoBuscaEquipe.value
  if (!texto) {
    return 0
  }
  const posicoes = [
    posicaoNaBusca(`${equipe.prefixo || ''} ${equipe.base || ''}`, texto),
    ...(equipe.vagas || []).map(posicaoDaVagaNaBusca)
  ].filter(posicao => posicao >= 0)
  return posicoes.length ? Math.min(...posicoes) : -1
}

function filtrosAtivos(selecao, opcaoTodos) {
  return (selecao || []).filter(valor => valor && valor !== opcaoTodos)
}

// Vagas da equipe que batem com os filtros de tipo/setor/gerente/coordenador/supervisor.
// Os filtros valem por vaga (inclusive Folguista Extra), nao so pela equipe:
// uma equipe Folguista mistura disciplinas e setores.
function vagasFiltradas(equipe) {
  const tipos = filtrosAtivos(tipoSelecionado.value, TIPO_TODOS)
  const setores = filtrosAtivos(setorSelecionado.value, SETOR_TODOS)
  const gerentes = filtrosAtivos(gerenteSelecionado.value, RESPONSAVEL_TODOS)
  const coordenadores = filtrosAtivos(coordenadorSelecionado.value, RESPONSAVEL_TODOS)
  const supervisores = filtrosAtivos(supervisorSelecionado.value, RESPONSAVEL_TODOS)

  return (equipe.vagas || []).filter(vaga => {
    if (
      tipos.length &&
      !tipos.some(t => (t === TIPO_FOLGUISTA ? ehEquipeFolguista(equipe) : t === vaga.tipo))
    ) {
      return false
    }
    if (setores.length && !setores.includes(vaga.setor)) return false
    if (gerentes.length && !gerentes.includes(vaga.gerente)) return false
    if (coordenadores.length && !coordenadores.includes(vaga.coordenador)) return false
    if (supervisores.length && !supervisores.includes(vaga.supervisor)) return false
    return true
  })
}

// Vagas que a equipe mostra por dentro. Buscando uma PESSOA, só ficam as vagas
// dela (a sequência digitada antes das palavras em outra ordem); se a busca
// casa com o prefixo/base da equipe, mostra todas as vagas como sempre.
function vagasExibidas(equipe) {
  const lista = vagasFiltradas(equipe)
  const texto = textoBuscaEquipe.value
  if (!texto) {
    return lista
  }
  if (posicaoNaBusca(`${equipe.prefixo || ''} ${equipe.base || ''}`, texto) >= 0) {
    return lista
  }
  return filtrarEOrdenarPorBusca(lista, texto, posicaoDaVagaNaBusca)
}

function descricaoQuantidadeVagas(equipe) {
  const lista = vagasFiltradas(equipe)
  const extras = lista.filter(vaga => vaga.eh_extra).length
  const padrao = lista.length - extras
  return `${padrao} vaga(s)${extras ? ` + ${extras} extra` : ''}`
}

const equipesFiltradas = computed(() => {
  const visiveisPorBase =
    !baseSelecionada.value.length ||
    baseSelecionada.value.includes(OPCAO_TODAS_BASES)
      ? equipes.value
      : equipes.value.filter(equipe => {
          const base = String(equipe.base || '').trim()
          return baseSelecionada.value.includes(base)
        })

  const textoBusca = textoBuscaEquipe.value

  const equipesVisiveis = visiveisPorBase.filter(equipe => {
    if (
      !equipeCombinaComTipo(equipe, tipoSelecionado.value) ||
      !equipeCombinaComSetor(equipe, setorSelecionado.value) ||
      !equipeCombinaComResponsavel(equipe, 'gerente', gerenteSelecionado.value) ||
      !equipeCombinaComResponsavel(equipe, 'coordenador', coordenadorSelecionado.value) ||
      !equipeCombinaComResponsavel(equipe, 'supervisor', supervisorSelecionado.value)
    ) {
      return false
    }

    if (textoBusca && posicaoDaEquipeNaBusca(equipe) < 0) {
      return false
    }

    if (situacaoAlocacao.value !== 'TODAS') {
      const completa = equipePreenchida(equipe)
      if (situacaoAlocacao.value === 'COMPLETAS' && !completa) {
        return false
      }
      if (situacaoAlocacao.value === 'INCOMPLETAS' && completa) {
        return false
      }
    }

    return true
  })

  const posicoes = new Map(
    textoBusca ? equipesVisiveis.map(equipe => [equipe.id, posicaoDaEquipeNaBusca(equipe)]) : []
  )

  return [...equipesVisiveis].sort((a, b) => {
    // com busca: quem casa melhor vem primeiro (sequência exata antes de
    // palavras em outra ordem); sem busca, só a ordem de sempre
    if (textoBusca) {
      const porPosicao = posicoes.get(a.id) - posicoes.get(b.id)
      if (porPosicao !== 0) {
        return porPosicao
      }
    }

    const baseA = String(a.base || '').trim()
    const baseB = String(b.base || '').trim()
    const comparacaoBase = baseA.localeCompare(baseB, 'pt-BR')

    if (comparacaoBase !== 0) {
      return comparacaoBase
    }

    // Folguista fica no fim da base, igual ao resto do sistema
    const folguistaA = ehEquipeFolguista(a) ? 1 : 0
    const folguistaB = ehEquipeFolguista(b) ? 1 : 0

    if (folguistaA !== folguistaB) {
      return folguistaA - folguistaB
    }

    return String(a.prefixo || '')
      .trim()
      .localeCompare(String(b.prefixo || '').trim(), 'pt-BR')
  })
})

// ============================================================
// COLABORADORES FILTRADOS
// ============================================================

const colaboradoresBase = computed(() => {
  if (
    !baseSelecionada.value.length ||
    baseSelecionada.value.includes(OPCAO_TODAS_BASES)
  ) {
    return colaboradores.value
  }

  return colaboradores.value.filter(colaborador =>
    baseSelecionada.value.some(
      base =>
        base === colaborador.base ||
        codigosPorBase.value[base] === colaborador.codigo_base
    )
  )
})

// Colaboradores da base/busca selecionada que batem com o switch Direto/
// Indireto -- fonte dos contadores e da lista abaixo.
const colaboradoresDoTipo = computed(() => {
  return colaboradoresBase.value.filter(
    colaborador => (colaborador.tipo_funcao || 'DIRETO') === tipoColaboradorFiltro.value
  )
})

const colaboradoresFiltrados = computed(() => {
  // o "X" do campo (clearable) troca o valor por null, não por '' — sem o
  // "|| ''" o .trim() quebrava o computed e a lista ficava vazia
  const filtro = (filtroColaborador.value || '').trim().toLowerCase()

  const porStatus = colaboradoresDoTipo.value.filter(
    colaborador =>
      statusColaborador.value === 'TODOS' ||
      (statusColaborador.value === 'ALOCADOS' && estaAlocado(colaborador)) ||
      (statusColaborador.value === 'LIVRES' && !estaAlocado(colaborador) && !colaborador.afastado) ||
      (statusColaborador.value === 'AFASTADOS' && colaborador.afastado)
  )

  // Nome composto: "RAIMUNDO CRUZ" mostra primeiro quem tem essa sequência e,
  // logo abaixo, quem tem as palavras em outra ordem (utils/busca.js)
  return filtrarEOrdenarPorBusca(porStatus, filtro, colaborador =>
    posicaoDaPessoaNaBusca(colaborador, filtro, ['funcao'])
  )
})

const colaboradoresNaTela = computed(() => colaboradoresFiltrados.value.slice(0, limiteColaboradores.value))
watch([filtroColaborador, statusColaborador], () => { limiteColaboradores.value = PASSO })
// quando a tela vai abrir uma equipe pelo prefixo, ela precisa estar desenhada
const equipesNaTela = computed(() =>
  prefixoParaAbrir.value ? equipesFiltradas.value : equipesFiltradas.value.slice(0, limiteEquipes.value)
)
watch([filtroEquipe, situacaoAlocacao], () => { limiteEquipes.value = PASSO })

// ============================================================
// CONTADORES
// ============================================================

// Direto: alocado = ocupa uma vaga de equipe. Indireto: também quem está
// num setor da página Indiretos ou é responsável por alguém lá (a mesma
// regra daquela página).
function ehIndireto(colaborador) {
  return colaborador.tipo_funcao === 'INDIRETO'
}

function estaAlocado(colaborador) {
  return (
    Boolean(colaborador.alocado) ||
    (ehIndireto(colaborador) &&
      (Boolean(colaborador.setor_indireto) || Boolean(colaborador.lidera_indiretos)))
  )
}

const colaboradoresAlocados = computed(() => {
  return colaboradoresDoTipo.value.filter(estaAlocado).length
})

// ao lado de "N equipes": quem tem vínculo vê as vagas ocupadas nas equipes
// dele, não o total da empresa, que é o que vem na lista de colaboradores
const textoChipAlocados = computed(() => {
  if (usuario.value?.ignora_vinculos) {
    return `${colaboradoresAlocados.value} alocados`
  }
  const ocupadas = equipesFiltradas.value
    .flatMap(equipe => equipe.vagas || [])
    .filter(vaga => vaga.colaborador).length
  return `${ocupadas} alocados nas suas equipes`
})

const colaboradoresLivres = computed(() => {
  return colaboradoresDoTipo.value.filter(
    colaborador => !estaAlocado(colaborador) && !colaborador.afastado
  ).length
})

// vagas de equipe ocupadas em todas as bases — o que "Remover todas as
// alocações" libera (não inclui os indiretos)
const vagasOcupadas = computed(() => colaboradores.value.filter(c => c.alocado).length)

const colaboradoresAfastados = computed(() => {
  return colaboradoresDoTipo.value.filter(colaborador => colaborador.afastado)
    .length
})

const opcoesSituacao = computed(() => [
  { valor: 'TODOS', rotulo: 'Todos', quantidade: colaboradoresDoTipo.value.length, cor: 'var(--marca)' },
  { valor: 'ALOCADOS', rotulo: 'Alocados', quantidade: colaboradoresAlocados.value, cor: 'var(--positivo)' },
  { valor: 'LIVRES', rotulo: 'Livres', quantidade: colaboradoresLivres.value, cor: 'var(--neutro)' },
  { valor: 'AFASTADOS', rotulo: 'Fora de operação', quantidade: colaboradoresAfastados.value, cor: 'var(--afastado)' }
])

// CHAPA -> onde a pessoa esta alocada hoje (prefixo + base da equipe) — usa
// pra rotular "Alocado em ..." nas opções de colaborador dos diálogos de
// Alocar/Trocar/Folguista Extra.
const mapaEquipeAtualPorChapa = computed(() => {
  const mapa = new Map()

  for (const equipe of equipes.value) {
    for (const vaga of equipe.vagas || []) {
      if (vaga.colaborador?.chapa) {
        mapa.set(String(vaga.colaborador.chapa), {
          prefixo: equipe.prefixo,
          base: equipe.base
        })
      }
    }
  }

  return mapa
})

function descricaoAlocacaoAtual(chapa) {
  const atual = mapaEquipeAtualPorChapa.value.get(String(chapa))
  if (!atual) {
    return 'Alocado em outra equipe'
  }
  return `Alocado em ${atual.prefixo} (${atual.base})`
}

// Rotulo curto (sem "Alocado em") pra exibir na lista de Colaboradores,
// facilitando ver de relance em qual equipe cada folguista alocado esta.
function equipeAtualDoColaborador(chapa) {
  const atual = mapaEquipeAtualPorChapa.value.get(String(chapa))
  if (!atual) {
    return 'outra equipe'
  }
  return `${atual.prefixo} (${atual.base})`
}

// ============================================================
// CARREGAR DADOS
// ============================================================

// Chamada depois de cada alocação/remoção/afastamento; se duas se cruzam, só
// a última disparada grava na tela (mesmo padrão de carregarResumo, no
// Resumo), para uma resposta antiga não desfazer o que acabou de mudar.
let sequenciaDados = 0

async function carregarDados() {
  const minhaSequencia = ++sequenciaDados

  carregando.value = true

  erro.value = ''

  try {
    const [respostaEquipes, respostaColaboradores] = await Promise.all([
      fetch('/api/equipes'),

      fetch('/api/colaboradores')
    ])

    if (!respostaEquipes.ok) {
      throw new Error('Erro ao carregar equipes.')
    }

    if (!respostaColaboradores.ok) {
      throw new Error('Erro ao carregar colaboradores.')
    }

    const dadosEquipes = await respostaEquipes.json()

    const dadosColaboradores = await respostaColaboradores.json()

    if (dadosEquipes.erro) {
      throw new Error(dadosEquipes.erro)
    }

    if (dadosColaboradores.erro) {
      throw new Error(dadosColaboradores.erro)
    }

    if (minhaSequencia !== sequenciaDados) {
      return
    }

    equipes.value = dadosEquipes

    colaboradores.value = dadosColaboradores

    const respostaOpcoes = await fetch('/api/opcoes-alocacao')

    if (!respostaOpcoes.ok) {
      throw new Error('Erro ao carregar opções de alocação.')
    }

    const dadosOpcoes = await respostaOpcoes.json()

    if (dadosOpcoes.erro) {
      throw new Error(dadosOpcoes.erro)
    }

    if (minhaSequencia === sequenciaDados) {
      opcoesAlocacao.value = dadosOpcoes
    }
  } catch (e) {
    console.error(e)

    if (minhaSequencia === sequenciaDados) {
      erro.value = e.message || 'Erro ao carregar dados.'
    }
  } finally {
    if (minhaSequencia === sequenciaDados) {
      carregando.value = false
      primeiraCarga.value = false
    }
  }
}

// Lista as opções do combo de colaborador dos 3 diálogos (Alocar, Trocar,
// Folguista Extra): livres primeiro, depois os afastados e os já alocados
// (identificados no item pelo "Alocado em ..." — ver mapaEquipeAtualPorChapa),
// e sem a CHAPA marcada em chapaExcluidaAlocacao (o proprio ocupante da vaga,
// so no diálogo de trocar).
function ordemNasOpcoes(colaborador) {
  if (colaborador.alocado) {
    return 2
  }
  return colaborador.afastado ? 1 : 0
}

function opcoesColaboradoresParaFiltro(filtro = '') {
  const termo = String(filtro || '').trim()
  const excluir = String(chapaExcluidaAlocacao.value || '')

  const candidatos = colaboradores.value
    .filter(colaborador => {
      // só "DIRETO" pode ser alocado numa vaga (ver alocar_colaborador no
      // backend) -- "INDIRETO" só aparece pra reclassificação, não aqui
      if ((colaborador.tipo_funcao || 'DIRETO') !== 'DIRETO') {
        return false
      }
      if (excluir && String(colaborador.chapa) === excluir) {
        return false
      }
      return true
    })

  // livres primeiro (ver ordemNasOpcoes); dentro de cada grupo, a sequência
  // digitada antes das palavras em outra ordem ("RAIMUNDO CRUZ" antes de
  // "RAIMUNDO FERREIRA CRUZ")
  return filtrarEOrdenarPorBusca(candidatos, termo, colaborador =>
    posicaoDaPessoaNaBusca(colaborador, termo)
  )
    .slice()
    .sort((a, b) => {
      const porStatus = ordemNasOpcoes(a) - ordemNasOpcoes(b)
      if (porStatus !== 0 || !termo) {
        return porStatus
      }
      return posicaoDaPessoaNaBusca(a, termo) - posicaoDaPessoaNaBusca(b, termo)
    })
}

function selecionarColaborador(colaborador) {
  if (colaborador.alocado && !souAdministrador.value) {
    return
  }

  colaboradorSelecionado.value = colaborador
  chapaExcluidaAlocacao.value = ''
  opcoesColaboradoresAlocacao.value = opcoesColaboradoresParaFiltro()
  carregarForaOperacao(colaborador)
  tipoFuncaoSelecionada.value = colaborador.tipo_funcao === 'INDIRETO' ? 'INDIRETO' : 'DIRETO'
  tipoFuncaoOriginal.value = tipoFuncaoSelecionada.value

  dialogAlocacao.value = true
}

function filtrarColaboradoresAlocacao(valor, atualizar) {
  atualizar(() => {
    opcoesColaboradoresAlocacao.value = opcoesColaboradoresParaFiltro(valor)
  })
}

async function carregarSetoresNegocio() {
  try {
    const resposta = await fetch('/api/sessao')
    const dados = await resposta.json()
    setoresNegocio.value = dados.setores_negocio || []
  } catch (e) {
    console.error(e)
  }
}

function localizarVaga(composicaoId) {
  for (const equipe of equipes.value) {
    const vaga = (equipe.vagas || []).find(
      item => String(item.id) === String(composicaoId)
    )

    if (vaga) {
      return vaga
    }
  }

  return null
}

/**
 * Põe o colaborador na vaga aqui na tela, sem esperar a releitura do banco.
 *
 * Mesma ideia do atualizarEstadoAposRemocao logo abaixo: a resposta do
 * servidor já confirmou a mudança, então dá pra refletir na hora e deixar a
 * rebusca acontecer depois, sem a tela piscar nem perder a rolagem. Os
 * contadores ("alocados", "livres") saem de computed sobre estas mesmas
 * listas, então se ajustam sozinhos.
 *
 * Cobre os dois efeitos colaterais de uma alocação:
 * - a vaga podia estar ocupada por outra pessoa (troca) — quem sai volta a
 *   ficar livre;
 * - quem entra podia estar em outra vaga (transferência) — aquela vaga fica
 *   vazia. Procuro pela CHAPA em vez de confiar num id vindo da resposta:
 *   funciona igual tendo passado pelo aviso de conflito ou não.
 */
function atualizarEstadoAposAlocacao(composicaoId, dadosColaborador) {
  const chapa = String(dadosColaborador?.chapa || '')
  if (!chapa) {
    return
  }

  // transferência: esvazia a vaga de onde a pessoa saiu
  for (const equipe of equipes.value) {
    for (const outra of equipe.vagas || []) {
      if (
        String(outra.id) !== String(composicaoId) &&
        String(outra.colaborador?.chapa || '') === chapa
      ) {
        outra.colaborador = null
        outra.ocupada = false
      }
    }
  }

  const vaga = localizarVaga(composicaoId)

  if (vaga) {
    // troca: quem estava nesta vaga volta pra lista de livres
    const chapaAnterior = String(vaga.colaborador?.chapa || '')

    if (chapaAnterior && chapaAnterior !== chapa) {
      const anterior = colaboradores.value.find(item => item.chapa === chapaAnterior)
      if (anterior) {
        anterior.alocado = false
      }
    }

    vaga.colaborador = {
      chapa,
      nome: dadosColaborador.nome || '',
      funcao: dadosColaborador.funcao || ''
    }
    vaga.ocupada = true
  }

  const colaboradorLista = colaboradores.value.find(item => item.chapa === chapa)

  if (colaboradorLista) {
    colaboradorLista.alocado = true
  }

  // tira a vaga recém-ocupada do seletor "Vaga" do diálogo de alocar, que
  // só lista vaga livre
  for (const equipesDaBase of Object.values(opcoesAlocacao.value)) {
    const equipeComAVaga = equipesDaBase.find(item =>
      (item.vagas || []).some(
        vagaItem => String(vagaItem.id) === String(composicaoId)
      )
    )

    if (equipeComAVaga) {
      equipeComAVaga.vagas = equipeComAVaga.vagas.filter(
        vagaItem => String(vagaItem.id) !== String(composicaoId)
      )
      break
    }
  }
}

function atualizarEstadoAposRemocao(chapa, composicaoId) {
  const vaga = localizarVaga(composicaoId)

  if (vaga) {
    vaga.colaborador = null
    vaga.ocupada = false
  }

  const colaborador = colaboradores.value.find(item => item.chapa === chapa)

  if (colaborador) {
    colaborador.alocado = false
  }
}


async function removerColaborador(composicaoId) {
  if (!await confirmar('Deseja realmente remover este colaborador da equipe?')) {
    return
  }

  erro.value = ''
  const vaga = equipes.value
    .flatMap(equipe => equipe.vagas || [])
    .find(item => String(item.id) === String(composicaoId))
  const chapa = vaga?.colaborador?.chapa

  removendoComposicaoId.value = composicaoId
  try {
    const resposta = await fetch('/api/equipes/remover', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        composicao_id: composicaoId
      })
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao remover colaborador.')
    }

    atualizarEstadoAposRemocao(chapa, composicaoId)
  } catch (e) {
    erro.value = e.message || 'Erro ao remover colaborador.'
  } finally {
    removendoComposicaoId.value = null
  }
}

async function excluirVagaExtra(equipe, vaga) {
  if (!await confirmar('Deseja realmente excluir esta vaga de Folguista Extra?')) {
    return
  }

  erro.value = ''
  removendoComposicaoId.value = vaga.id
  try {
    const resposta = await fetch(`/api/equipes/vagas/${vaga.id}`, {
      method: 'DELETE'
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao excluir a vaga.')
    }

    equipe.vagas = (equipe.vagas || []).filter(item => item.id !== vaga.id)
  } catch (e) {
    erro.value = e.message || 'Erro ao excluir a vaga.'
  } finally {
    removendoComposicaoId.value = null
  }
}

async function removerTodasAlocacoes() {
  if (
    !await confirmar(
      `Remover as ${vagasOcupadas.value} alocações de TODAS as bases?

` +
        'As vagas continuam cadastradas — só os colaboradores saem delas. ' +
        'Isso não pode ser desfeito.'
    )
  ) {
    return
  }

  erro.value = ''
  limpandoAlocacoes.value = true

  try {
    const resposta = await fetch('/api/membros', { method: 'DELETE' })
    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao remover as alocações.')
    }

    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao remover as alocações.'
  } finally {
    limpandoAlocacoes.value = false
  }
}

async function liberarEquipe(equipe) {
  const ocupadas = (equipe.vagas || []).filter(vaga => vaga.colaborador)

  if (!ocupadas.length) {
    return
  }

  if (
    !await confirmar(
      `Remover os ${ocupadas.length} colaboradores da equipe ${equipe.prefixo}?`
    )
  ) {
    return
  }

  erro.value = ''

  try {
    const resposta = await fetch(`/api/equipes/${equipe.id}/membros`, {
      method: 'DELETE'
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao remover os colaboradores da equipe.')
    }

    ocupadas.forEach(vaga => {
      atualizarEstadoAposRemocao(vaga.colaborador?.chapa, vaga.id)
    })
  } catch (e) {
    erro.value = e.message || 'Erro ao remover os colaboradores da equipe.'
  }
}

// ============================================================
// INICIALIZAÇÃO
// ============================================================

onMounted(() => {
  carregarSetoresNegocio()
  carregarDados().then(() => {
    try {
      const filtroSalvo = lerBasesSelecionadas()

      if (Array.isArray(filtroSalvo)) {
        if (filtroSalvo.length === 0) {
          baseSelecionada.value = [OPCAO_TODAS_BASES]
        } else {
          const basesExistentes = opcoesBases.value.map(opcao => opcao.value)
          const validas = filtroSalvo.filter(
            base => basesExistentes.includes(base) || base === OPCAO_TODAS_BASES
          )
          baseSelecionada.value = validas.length
            ? normalizarSelecaoBases(validas)
            : [OPCAO_TODAS_BASES]
        }
      } else {
        baseSelecionada.value = [OPCAO_TODAS_BASES]
      }
    } catch {
      baseSelecionada.value = [OPCAO_TODAS_BASES]
    }

    // vindo do Resumo (clique no prefixo): filtra pela base e pela equipe
    const { base, equipe } = route.query
    if (equipe) {
      const baseExiste = opcoesBases.value.some(opcao => opcao.value === base)
      baseSelecionada.value = baseExiste ? [base] : [OPCAO_TODAS_BASES]
      prefixoParaAbrir.value = String(equipe)
      filtroEquipe.value = String(equipe)
    }
  })
})

watch(
  baseSelecionada,
  bases => {
    const basesNormalizadas = normalizarSelecaoBases(bases)

    if (JSON.stringify(basesNormalizadas) !== JSON.stringify(bases)) {
      baseSelecionada.value = basesNormalizadas
      return
    }

    gravarBasesSelecionadas(basesNormalizadas)
  },
  { deep: true }
)

// Alocação em massa por planilha.
const refDialogoPlanilhaAlocacoes = ref(null)

function abrirPlanilhaAlocacoes(...args) {
  return refDialogoPlanilhaAlocacoes.value.abrirPlanilhaAlocacoes(...args)
}

const telaDialogoPlanilhaAlocacoes = {
  carregarDados,
  erro
}

// Observação do colaborador.
const refDialogoObservacao = ref(null)

function abrirObservacao(...args) {
  return refDialogoObservacao.value.abrirObservacao(...args)
}

const telaDialogoObservacao = {
  carregarDados,
  colaboradorSelecionado,
  erro
}

// Trocar o colaborador de uma vaga ocupada.
const refDialogoEditarAlocacao = ref(null)

function abrirEdicaoAlocacao(...args) {
  return refDialogoEditarAlocacao.value.abrirEdicaoAlocacao(...args)
}

const telaDialogoEditarAlocacao = {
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
}

// Adicionar folguista extra.
const refDialogoFolguistaExtra = ref(null)

function abrirFolguistaExtra(...args) {
  return refDialogoFolguistaExtra.value.abrirFolguistaExtra(...args)
}

const telaDialogoFolguistaExtra = {
  abrirConfirmacaoTransferencia,
  carregarDados,
  chapaExcluidaAlocacao,
  descricaoAlocacaoAtual,
  equipes,
  erro,
  filtrarColaboradoresAlocacao,
  opcoesColaboradoresAlocacao,
  opcoesColaboradoresParaFiltro,
  setoresNegocio,
  veMotivo
}

// Alocar um colaborador na vaga.
const refDialogoAlocacao = ref(null)

function abrirAlocacaoParaVaga(...args) {
  return refDialogoAlocacao.value.abrirAlocacaoParaVaga(...args)
}

const telaDialogoAlocacao = {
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
}
</script>

<style scoped src="../css/paginas/banco-dados.css"></style>
