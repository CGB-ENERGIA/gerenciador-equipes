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
                  v-for="equipe in equipesFiltradas"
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
                    v-for="colaborador in colaboradoresFiltrados"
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
              </q-card-section>
            </q-card>
          </div>
        </div>
      </q-page>
    </q-page-container>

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

    <!-- ================================================== -->
    <!-- OBSERVAÇÃO DO COLABORADOR -->
    <!-- ================================================== -->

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

    <!-- ================================================== -->
    <!-- EDITAR ALOCAÇÃO (TROCAR COLABORADOR) -->
    <!-- ================================================== -->

    <q-dialog v-model="dialogEdicaoAlocacao">
      <q-card style="min-width: 500px; max-width: 90vw">
        <q-card-section>
          <div class="text-h6">Trocar colaborador da vaga</div>

          <div v-if="vagaEmEdicao" class="text-subtitle2 text-grey-7 q-mt-sm">
            Vaga de {{ vagaEmEdicao.funcao_er }} — ocupada por
            {{ vagaEmEdicao.colaborador?.chapa }} -
            {{ vagaEmEdicao.colaborador?.nome }}
          </div>
        </q-card-section>

        <q-separator />

        <q-card-section>
          <q-select
            v-model="colaboradorNovoEdicao"
            :options="opcoesColaboradoresAlocacao"
            label="Novo colaborador"
            outlined
            dense
            use-input
            clearable
            option-label="nome"
            input-debounce="0"
            hint="Pesquise pelo nome ou pela CHAPA"
            @filter="filtrarColaboradoresAlocacao"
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
            v-if="colaboradorNovoEdicao?.afastado"
            dense
            rounded
            class="bg-amber-1 text-amber-10 q-mt-md"
          >
            <template #avatar>
              <q-icon name="warning" color="amber-10" />
            </template>
            Este colaborador está fora de operação
            <template v-if="veMotivo">({{ colaboradorNovoEdicao.desligado ? 'desligamento' : (colaboradorNovoEdicao.justificativa_afastamento || 'sem justificativa') }})</template>.
            Ao confirmar a troca, isso será retirado.
          </q-banner>
        </q-card-section>

        <q-card-actions align="right">
          <q-btn flat label="Cancelar" v-close-popup />

          <q-btn
            color="primary"
            label="Trocar"
            :loading="salvandoEdicaoAlocacao"
            :disable="!colaboradorNovoEdicao"
            @click="salvarEdicaoAlocacao()"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <!-- ================================================== -->
    <!-- FOLGUISTA EXTRA -->
    <!-- ================================================== -->

    <q-dialog v-model="dialogFolguistaExtra">
      <q-card style="min-width: 500px; max-width: 90vw">
        <q-card-section>
          <div class="text-h6">Adicionar Folguista Extra</div>

          <div class="text-caption text-grey-7 q-mt-sm">
            Equipe {{ equipeFolguistaExtra?.prefixo }} — não altera a quantidade
            padrão de folguistas, só adiciona uma alocação extra sinalizada.
          </div>
        </q-card-section>

        <q-separator />

        <q-card-section>
          <q-select
            v-model="colaboradorExtra"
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
            v-if="colaboradorExtra?.afastado"
            dense
            rounded
            class="bg-amber-1 text-amber-10 q-mb-md"
          >
            <template #avatar>
              <q-icon name="warning" color="amber-10" />
            </template>
            Este colaborador está fora de operação
            <template v-if="veMotivo">({{ colaboradorExtra.desligado ? 'desligamento' : (colaboradorExtra.justificativa_afastamento || 'sem justificativa') }})</template>.
            Ao adicionar, isso será retirado.
          </q-banner>

          <q-select
            v-model="funcaoExtra"
            :options="FUNCOES_SISTEMA"
            label="Função"
            outlined
            dense
            class="q-mb-md"
          />

          <q-select
            v-model="setorExtra"
            :options="setoresNegocio"
            label="Setor"
            outlined
            dense
            class="q-mb-md"
          />

          <q-select
            v-model="tipoExtra"
            :options="opcoesTipoExtra"
            label="Tipo de equipe"
            outlined
            dense
            class="q-mb-md"
          />

          <q-select
            v-model="coordenadorExtra"
            :options="opcoesResponsavelExtra('coordenador')"
            label="Coordenador"
            outlined
            dense
            clearable
            class="q-mb-md"
            hint="Define em qual filtro de coordenador o extra aparece"
          />

          <q-select
            v-model="supervisorExtra"
            :options="opcoesResponsavelExtra('supervisor')"
            label="Supervisor"
            outlined
            dense
            clearable
          />
        </q-card-section>

        <q-card-actions align="right">
          <q-btn flat label="Cancelar" v-close-popup />

          <q-btn
            color="primary"
            label="Adicionar"
            :loading="salvandoFolguistaExtra"
            :disable="!colaboradorExtra || !funcaoExtra || !setorExtra || !tipoExtra"
            @click="salvarFolguistaExtra()"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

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

    <q-dialog v-model="dialogPlanilhaAlocacoes" full-width>
      <q-card style="width: 1100px; max-width: 96vw">
        <q-card-section class="row items-center">
          <div class="text-h6">Alocação em massa por planilha</div>
          <q-space />
          <q-btn v-close-popup flat round dense icon="close" />
        </q-card-section>

        <q-separator />

        <q-card-section>
          <div class="q-mb-md">
            <q-btn
              unelevated
              rounded
              no-caps
              dense
              color="positive"
              label="Baixar planilha atual"
              class="btn-exportar"
              @click="baixarPlanilhaAlocacoes"
            />
          </div>

          <q-file
            v-model="arquivoPlanilhaAlocacoes"
            label="Selecionar planilha preenchida (.xlsx)"
            outlined
            dense
            accept=".xlsx"
            @update:model-value="planoAlocacoes = null"
          >
          </q-file>

          <div class="text-caption text-grey-7 q-mt-sm">
            A planilha tem duas abas: <strong>Alocações</strong> (para editar) e
            <strong>Ativos</strong> (consulta de colaboradores ativos). Na aba
            Alocações, preencha a coluna <strong>CHAPA</strong> com quem deve
            ocupar a vaga — deixe em branco para liberar. O sistema compara com
            o que já está no banco e identifica sozinho novas alocações,
            remoções e trocas. Linha sem mudança é ignorada.
          </div>

          <div class="row q-gutter-sm q-mt-md">
            <q-btn
              color="primary"
              label="Analisar planilha"
              :disable="!arquivoPlanilhaAlocacoes"
              :loading="analisandoPlanilha"
              @click="enviarPreviaAlocacoes"
            />
          </div>

          <div v-if="planoAlocacoes" class="q-mt-md">
            <div class="row q-gutter-sm q-mb-sm">
              <q-chip color="primary" text-color="white">
                {{ planoAlocacoes.alocar?.length || 0 }} para alocar
              </q-chip>
              <q-chip color="negative" text-color="white">
                {{ planoAlocacoes.remover?.length || 0 }} para remover
              </q-chip>
              <q-chip color="grey-7" text-color="white">
                {{ planoAlocacoes.ignoradas || 0 }} ignoradas
              </q-chip>
            </div>

            <div v-if="planoAlocacoes.erros?.length" class="q-mb-sm">
              <div class="text-subtitle2 text-negative q-mb-xs">
                {{ planoAlocacoes.erros.length }} linha(s) com problema
              </div>
              <q-markup-table flat dense bordered separator="horizontal" class="tabela-detalhe">
                <thead>
                  <tr>
                    <th class="text-left col-ordenavel" @click="ordenarErrosAlocacoes('linha')">
                      Linha
                      <q-icon
                        v-if="ordenacaoErrosAlocacoes.coluna === 'linha'"
                        :name="ordenacaoErrosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                        size="14px"
                        class="q-ml-xs"
                      />
                    </th>
                    <th class="text-left col-ordenavel" @click="ordenarErrosAlocacoes('equipe')">
                      Equipe
                      <q-icon
                        v-if="ordenacaoErrosAlocacoes.coluna === 'equipe'"
                        :name="ordenacaoErrosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                        size="14px"
                        class="q-ml-xs"
                      />
                    </th>
                    <th class="text-left col-ordenavel" @click="ordenarErrosAlocacoes('erro')">
                      Erro
                      <q-icon
                        v-if="ordenacaoErrosAlocacoes.coluna === 'erro'"
                        :name="ordenacaoErrosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                        size="14px"
                        class="q-ml-xs"
                      />
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(item, indice) in errosAlocacoesOrdenados" :key="indice">
                    <td>{{ item.linha }}</td>
                    <td>{{ item.equipe }}</td>
                    <td class="text-negative">{{ item.erro }}</td>
                  </tr>
                </tbody>
              </q-markup-table>
            </div>

            <q-banner
              v-if="planoAlocacoes.alocar?.some(item => item.afastado)"
              dense
              rounded
              class="bg-amber-1 text-amber-10 q-mb-sm"
            >
              <template #avatar>
                <q-icon name="warning" color="amber-10" />
              </template>
              Ao aplicar, será retirado o status de fora de operação de:
              {{ planoAlocacoes.alocar.filter(item => item.afastado).map(item => item.nome).join(', ') }}.
            </q-banner>

            <div v-if="conflitosPendentes.length" class="q-mb-sm">
              <div class="text-subtitle2 text-orange-9 q-mb-xs">
                Colaborador já alocado em outra equipe — confirme a transferência
              </div>
              <q-markup-table flat dense bordered separator="horizontal" class="tabela-detalhe">
                <thead>
                  <tr>
                    <th class="text-left col-ordenavel" @click="ordenarConflitosAlocacoes('chapa')">
                      Chapa
                      <q-icon
                        v-if="ordenacaoConflitosAlocacoes.coluna === 'chapa'"
                        :name="ordenacaoConflitosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                        size="14px"
                        class="q-ml-xs"
                      />
                    </th>
                    <th class="text-left col-ordenavel" @click="ordenarConflitosAlocacoes('nome')">
                      Nome
                      <q-icon
                        v-if="ordenacaoConflitosAlocacoes.coluna === 'nome'"
                        :name="ordenacaoConflitosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                        size="14px"
                        class="q-ml-xs"
                      />
                    </th>
                    <th class="text-left col-ordenavel" @click="ordenarConflitosAlocacoes('equipe_atual')">
                      Equipe atual
                      <q-icon
                        v-if="ordenacaoConflitosAlocacoes.coluna === 'equipe_atual'"
                        :name="ordenacaoConflitosAlocacoes.direcao === 'asc' ? 'arrow_upward' : 'arrow_downward'"
                        size="14px"
                        class="q-ml-xs"
                      />
                    </th>
                    <th class="text-left">Confirmar</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="item in conflitosPendentesOrdenados" :key="item.chapa">
                    <td>{{ item.chapa }}</td>
                    <td>{{ item.nome }}</td>
                    <td>
                      {{ item.alocacao_atual?.equipe || '?' }}
                      <span v-if="item.alocacao_atual?.tipo_equipe">
                        , {{ item.alocacao_atual.tipo_equipe }}
                      </span>
                    </td>
                    <td>
                      <q-checkbox
                        :model-value="conflitosConfirmados.has(item.chapa)"
                        @update:model-value="alternarConflito(item.chapa)"
                      />
                    </td>
                  </tr>
                </tbody>
              </q-markup-table>
            </div>

            <q-btn
              color="positive"
              label="Aplicar mudanças"
              :disable="
                !!planoAlocacoes.erros?.length ||
                conflitosPendentes.some(item => !conflitosConfirmados.has(item.chapa))
              "
              :loading="aplicandoPlanilha"
              @click="aplicarPlanilhaAlocacoes"
            />
          </div>
        </q-card-section>
      </q-card>
    </q-dialog>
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
  descreverTipoFuncaoAlteradoPor,
  ehEquipeFolguista,
  equipeCombinaComResponsavel,
  equipeCombinaComSetor,
  equipeCombinaComTipo,
  equipesParaOpcoes,
  FUNCOES_SISTEMA,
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
import { criarOrdenacaoTabela, ordenarLista } from '../utils/ordenacaoTabela'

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
const carregandoAlocacao = ref(false)
const removendoComposicaoId = ref(null)

const baseAlocacao = ref(null)
const equipeAlocacao = ref(null)
const vagaAlocacao = ref(null)
const afastadoAlocacao = ref(false)
const justificativaAfastamento = ref('')
// "fora de operação": afastamento (pede justificativa) ou desligamento (pede data)
const tipoForaOperacao = ref('afastamento')
const dataDesligamento = ref('')
const colaboradorEraAfastado = ref(false)

const foraOperacaoValido = computed(() =>
  tipoForaOperacao.value === 'desligamento'
    ? Boolean(dataDesligamento.value)
    : Boolean(justificativaAfastamento.value.trim())
)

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
const salvandoTipoFuncao = ref(false)

// Observação livre do colaborador (ex.: férias) — não muda status nem vaga
const LIMITE_OBSERVACAO = 500
const dialogObservacao = ref({ aberto: false, chapa: '', nome: '', texto: '', original: '' })
const salvandoObservacao = ref(false)

// Editar alocação (trocar colaborador de uma vaga ocupada)
const dialogEdicaoAlocacao = ref(false)
const vagaEmEdicao = ref(null)
const colaboradorNovoEdicao = ref(null)
const salvandoEdicaoAlocacao = ref(false)

// Folguista Extra
const dialogFolguistaExtra = ref(false)
const equipeFolguistaExtra = ref(null)
const colaboradorExtra = ref(null)
const funcaoExtra = ref('')
const setorExtra = ref(null)
const salvandoFolguistaExtra = ref(false)
const tipoExtra = ref(null)
const coordenadorExtra = ref(null)
const supervisorExtra = ref(null)
const setoresNegocio = ref([])

// Alocação em massa por planilha
const dialogPlanilhaAlocacoes = ref(false)
const arquivoPlanilhaAlocacoes = ref(null)
const analisandoPlanilha = ref(false)
const aplicandoPlanilha = ref(false)
const planoAlocacoes = ref(null)
const conflitosConfirmados = ref(new Set())

const conflitosPendentes = computed(() =>
  (planoAlocacoes.value?.alocar || []).filter(item => item.conflito)
)

// ------------------------------------------------------------
// Ordenação das tabelas de "Alocação em massa" (clique no cabeçalho)
// ------------------------------------------------------------

const {
  estado: ordenacaoErrosAlocacoes,
  ordenarPor: ordenarErrosAlocacoes,
  resetar: resetarOrdenacaoErrosAlocacoes
} = criarOrdenacaoTabela()

const {
  estado: ordenacaoConflitosAlocacoes,
  ordenarPor: ordenarConflitosAlocacoes,
  resetar: resetarOrdenacaoConflitosAlocacoes
} = criarOrdenacaoTabela()

function resetarOrdenacaoAlocacoes() {
  resetarOrdenacaoErrosAlocacoes()
  resetarOrdenacaoConflitosAlocacoes()
}

const errosAlocacoesOrdenados = computed(() => {
  const extratores = {
    linha: item => item.linha,
    equipe: item => item.equipe,
    erro: item => item.erro
  }
  const extrair = extratores[ordenacaoErrosAlocacoes.coluna]
  const lista = planoAlocacoes.value?.erros || []
  return extrair ? ordenarLista(lista, extrair, ordenacaoErrosAlocacoes) : lista
})

const conflitosPendentesOrdenados = computed(() => {
  const extratores = {
    chapa: item => item.chapa,
    nome: item => item.nome,
    equipe_atual: item => item.alocacao_atual?.equipe
  }
  const extrair = extratores[ordenacaoConflitosAlocacoes.coluna]
  return extrair
    ? ordenarLista(conflitosPendentes.value, extrair, ordenacaoConflitosAlocacoes)
    : conflitosPendentes.value
})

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

function filtrarColaboradoresAlocacao(valor, atualizar) {
  atualizar(() => {
    opcoesColaboradoresAlocacao.value = opcoesColaboradoresParaFiltro(valor)
  })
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

// ============================================================
// EDITAR ALOCAÇÃO (TROCAR COLABORADOR)
// ============================================================

function abrirEdicaoAlocacao(vaga) {
  vagaEmEdicao.value = vaga
  colaboradorNovoEdicao.value = null
  chapaExcluidaAlocacao.value = vaga.colaborador?.chapa || ''
  opcoesColaboradoresAlocacao.value = opcoesColaboradoresParaFiltro()
  dialogEdicaoAlocacao.value = true
}

async function salvarEdicaoAlocacao(confirmarTransferencia = false) {
  if (!vagaEmEdicao.value || !colaboradorNovoEdicao.value) {
    return
  }

  salvandoEdicaoAlocacao.value = true

  try {
    const resposta = await fetch('/api/equipes/editar-alocacao', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        composicao_id: vagaEmEdicao.value.id,
        chapa: colaboradorNovoEdicao.value.chapa,
        confirmar_transferencia: confirmarTransferencia
      })
    })

    const dados = await resposta.json()

    if (resposta.status === 409 && dados.conflito) {
      abrirConfirmacaoTransferencia({
        mensagem: dados.mensagem,
        alocacaoAtual: dados.alocacao_atual,
        aoConfirmar: () => salvarEdicaoAlocacao(true)
      })
      return
    }

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao trocar o colaborador.')
    }

    const composicaoId = vagaEmEdicao.value.id

    dialogEdicaoAlocacao.value = false
    vagaEmEdicao.value = null
    colaboradorNovoEdicao.value = null

    // igual à alocação: mostra a troca na hora e relê o banco em seguida,
    // sem desmontar a tela (quem saiu volta a ficar livre dentro do
    // atualizarEstadoAposAlocacao)
    atualizarEstadoAposAlocacao(composicaoId, dados.colaborador)
    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao trocar o colaborador.'
  } finally {
    salvandoEdicaoAlocacao.value = false
  }
}

// ============================================================
// FOLGUISTA EXTRA
// ============================================================

function abrirFolguistaExtra(equipe) {
  equipeFolguistaExtra.value = equipe
  colaboradorExtra.value = null
  funcaoExtra.value = ''
  setorExtra.value = null
  tipoExtra.value = null
  coordenadorExtra.value = null
  supervisorExtra.value = null
  chapaExcluidaAlocacao.value = ''
  opcoesColaboradoresAlocacao.value = opcoesColaboradoresParaFiltro()
  dialogFolguistaExtra.value = true
}

function opcoesResponsavelExtra(campo) {
  return opcoesResponsavelFiltro(equipes.value, campo, '')
    .map(opcao => opcao.value)
    .filter(valor => valor && valor !== RESPONSAVEL_TODOS)
}

// disciplinas existentes nas equipes carregadas (a equipe Folguista mistura tipos)
const opcoesTipoExtra = computed(() =>
  opcoesTipoFiltro(equipes.value)
    .map(opcao => opcao.value)
    .filter(valor => valor !== TIPO_TODOS && valor !== TIPO_FOLGUISTA)
)

async function salvarFolguistaExtra(confirmarTransferencia = false) {
  if (!equipeFolguistaExtra.value || !colaboradorExtra.value || !funcaoExtra.value || !setorExtra.value || !tipoExtra.value) {
    return
  }

  salvandoFolguistaExtra.value = true

  try {
    const resposta = await fetch(
      `/api/equipes/${equipeFolguistaExtra.value.id}/folguista-extra`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          funcao_er: funcaoExtra.value,
          chapa: colaboradorExtra.value.chapa,
          setor: setorExtra.value,
          tipo: tipoExtra.value,
          coordenador: coordenadorExtra.value || '',
          supervisor: supervisorExtra.value || '',
          confirmar_transferencia: confirmarTransferencia
        })
      }
    )

    const dados = await resposta.json()

    if (resposta.status === 409 && dados.conflito) {
      abrirConfirmacaoTransferencia({
        mensagem: dados.mensagem,
        alocacaoAtual: dados.alocacao_atual,
        aoConfirmar: () => salvarFolguistaExtra(true)
      })
      return
    }

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao adicionar Folguista Extra.')
    }

    dialogFolguistaExtra.value = false
    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao adicionar Folguista Extra.'
  } finally {
    salvandoFolguistaExtra.value = false
  }
}

// ============================================================
// ALOCAÇÃO EM MASSA POR PLANILHA
// ============================================================

function abrirPlanilhaAlocacoes() {
  arquivoPlanilhaAlocacoes.value = null
  planoAlocacoes.value = null
  conflitosConfirmados.value = new Set()
  dialogPlanilhaAlocacoes.value = true
}

function baixarPlanilhaAlocacoes() {
  window.location.href = '/api/alocacoes/planilha'
}

function alternarConflito(chapa) {
  const novo = new Set(conflitosConfirmados.value)
  if (novo.has(chapa)) {
    novo.delete(chapa)
  } else {
    novo.add(chapa)
  }
  conflitosConfirmados.value = novo
}

async function enviarPreviaAlocacoes() {
  if (!arquivoPlanilhaAlocacoes.value) {
    return
  }

  analisandoPlanilha.value = true
  erro.value = ''

  try {
    const formData = new FormData()
    formData.append('arquivo', arquivoPlanilhaAlocacoes.value)

    const resposta = await fetch('/api/alocacoes/planilha/previa', {
      method: 'POST',
      body: formData
    })

    const dados = await resposta.json()

    if (!resposta.ok || (dados.erro && !dados.alocar)) {
      throw new Error(dados.erro || 'Erro ao analisar a planilha.')
    }

    planoAlocacoes.value = dados
    conflitosConfirmados.value = new Set()
    resetarOrdenacaoAlocacoes()
  } catch (e) {
    erro.value = e.message || 'Erro ao analisar a planilha.'
  } finally {
    analisandoPlanilha.value = false
  }
}

async function aplicarPlanilhaAlocacoes() {
  if (!arquivoPlanilhaAlocacoes.value || !planoAlocacoes.value) {
    return
  }

  aplicandoPlanilha.value = true
  erro.value = ''

  try {
    const formData = new FormData()
    formData.append('arquivo', arquivoPlanilhaAlocacoes.value)
    for (const chapa of conflitosConfirmados.value) {
      formData.append('confirmar_conflitos', chapa)
    }

    const resposta = await fetch('/api/alocacoes/planilha/aplicar', {
      method: 'POST',
      body: formData
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      planoAlocacoes.value = dados.plano || planoAlocacoes.value
      throw new Error(dados.erro || 'Erro ao aplicar a planilha.')
    }

    dialogPlanilhaAlocacoes.value = false
    await carregarDados()
  } catch (e) {
    erro.value = e.message || 'Erro ao aplicar a planilha.'
  } finally {
    aplicandoPlanilha.value = false
  }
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
</script>

<style scoped>
.busca-topo {
  min-width: 220px;
}

.contagens-topo {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  gap: 4px;
  margin-left: auto;
}

.contagens-topo .q-chip {
  margin: 0;
}

/* situação dos colaboradores: 4 partes iguais numa linha, número em cima */
.segmentado-situacao {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border: 1px solid var(--linha);
  border-radius: 10px;
  overflow: hidden;
  background: var(--superficie);
}

.segmentado-situacao__item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  min-width: 0;
  padding: 6px 4px;
  border: 0;
  border-left: 1px solid var(--linha);
  background: transparent;
  color: var(--tinta-fraca);
  font: inherit;
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.segmentado-situacao__item:first-child {
  border-left: 0;
}

.segmentado-situacao__item:hover {
  background: var(--superficie-2);
}

.segmentado-situacao__item:focus-visible {
  outline: 2px solid var(--marca-clara);
  outline-offset: -2px;
}

.segmentado-situacao__num {
  font-size: 1.05rem;
  font-weight: 700;
  line-height: 1.1;
  color: var(--tinta);
  font-variant-numeric: tabular-nums;
}

.segmentado-situacao__rotulo {
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.02em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.segmentado-situacao__item.ativo {
  background: color-mix(in srgb, var(--cor-chip) 12%, var(--superficie));
  color: color-mix(in srgb, var(--cor-chip) 88%, #000);
  box-shadow: inset 0 -2px 0 var(--cor-chip);
}

.segmentado-situacao__item.ativo .segmentado-situacao__num {
  color: inherit;
}

body.body--dark .segmentado-situacao__item.ativo {
  background: color-mix(in srgb, var(--cor-chip) 22%, var(--superficie));
  color: color-mix(in srgb, var(--cor-chip) 45%, #fff);
}

/* ações da vaga: uma linha só, sem quebrar, mesma posição em todas as vagas */
.acoes-vaga {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  justify-content: flex-start;
  padding-left: 12px;
  gap: 4px;
}
/* observação livre do colaborador (ex.: férias) — tom de "lembrete" */
.observacao-colaborador {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-top: 2px;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px dashed var(--linha-forte);
  background: var(--superficie-2);
  color: var(--tinta);
  font-size: 0.75rem;
  font-weight: 500;
  white-space: normal;
}

.caixa-observacao {
  display: flex;
  align-items: center;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px dashed var(--linha-forte);
  background: var(--superficie-2);
  color: var(--tinta);
}

.observacao-colaborador .q-icon,
.caixa-observacao > .q-icon {
  color: var(--marca-clara);
}
.tabela-detalhe :deep(th) {
  font-family: var(--fonte-ui);
  letter-spacing: 0.04em;
  text-transform: uppercase;
  font-size: 0.7rem;
}

.tabela-detalhe :deep(td) {
  font-size: 0.8rem;
  white-space: normal;
}

.tabela-detalhe :deep(th.col-ordenavel) {
  cursor: pointer;
  user-select: none;
  white-space: nowrap;
}

.tabela-detalhe :deep(th.col-ordenavel:hover) {
  color: var(--q-primary);
}

.banco-page :deep(.q-list .q-item__section--main) {
  text-align: center;
}

.banco-page :deep(.equipe-header .q-item__section--main) {
  align-items: flex-start !important;
  justify-content: flex-start !important;
  text-align: left !important;
  width: 100%;
}

.banco-page :deep(.equipe-header .q-item__label) {
  display: block;
  width: 100%;
  text-align: left !important;
}

/* linha da pessoa que a busca encontrou: a equipe pode ter 8+ vagas, então o
   destaque é o que faz o olho cair direto em quem foi procurado */
.linha-encontrada {
  background: var(--realce);
  border-left: 3px solid var(--marca);
  border-radius: 4px;
  font-weight: 600;
}
</style>
