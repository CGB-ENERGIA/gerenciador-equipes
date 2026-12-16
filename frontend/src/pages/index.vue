<template>
  <q-layout view="hHh Lpr lFf">
    <MarcaDaguaFundo />

    <CabecalhoApp
      titulo="Resumo"
      :carregando="carregando"
      @atualizar="atualizarResumo"
    />

    <q-page-container>
      <q-page class="q-pa-sm resumo-page">
        <!-- ================================================== -->
        <!-- CABEÇALHO -->
        <!-- ================================================== -->

        <div class="q-mb-md">
          <div class="text-h5"> Resumo </div>

          <div class="text-subtitle2 text-grey-7">
            Resumo das equipes e colaboradores
          </div>
        </div>

        <!-- ================================================== -->
        <!-- ERRO -->
        <!-- ================================================== -->

        <q-banner v-if="erro" class="bg-red-1 text-negative q-mb-md" rounded>
          {{ erro }}
        </q-banner>

        <!-- ================================================== -->
        <!-- FILTRO DE BASE -->
        <!-- ================================================== -->

        <q-card flat bordered class="q-mb-md barra-filtros">
          <q-card-section>
            <div class="row q-col-gutter-sm items-center">
              <div class="col-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="baseSelecionada"
                  :options="opcoesBases"
                  icon="place"
                  label="Base"
                  rounded
                  class="campo-filtro"
                  @update:model-value="atualizarSelecaoBases"
                />
              </div>

              <div class="col-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="tipoSelecionado"
                  :options="opcoesTipos"
                  icon="category"
                  label="Tipo de equipe"
                  rounded
                  class="campo-filtro"
                  @update:model-value="atualizarSelecaoTipo"
                />
              </div>

              <div class="col-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="setorSelecionado"
                  :options="opcoesSetores"
                  icon="apartment"
                  label="Setor"
                  rounded
                  class="campo-filtro"
                  @update:model-value="atualizarSelecaoSetor"
                />
              </div>

              <div class="col-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="gerenteSelecionado"
                  :options="opcoesGerentes"
                  icon="supervisor_account"
                  label="Gerente"
                  rounded
                  class="campo-filtro"
                  @update:model-value="atualizarSelecaoGerente"
                />
              </div>

              <div class="col-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="coordenadorSelecionado"
                  :options="opcoesCoordenadores"
                  icon="badge"
                  label="Coordenador"
                  rounded
                  class="campo-filtro"
                  @update:model-value="atualizarSelecaoCoordenador"
                />
              </div>

              <div class="col-6 col-md">
                <SelectFiltroMultiplo
                  :model-value="supervisorSelecionado"
                  :options="opcoesSupervisores"
                  icon="engineering"
                  label="Supervisor"
                  rounded
                  class="campo-filtro"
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
          </q-card-section>

          <q-separator />

          <q-card-section class="q-py-sm">
            <div class="row q-gutter-xs items-center">
              <q-chip
                v-for="grupo in totalExibido.grupos"
                :key="grupo.rotulo"
                clickable
                class="chip-tonal chip-tipo chip-topo-menor"
                :class="{ ativo: tipoEstaFiltrado(grupo) }"
                :style="{ '--cor-chip': corDoTipo(grupo) }"
                @click="alternarFiltroTipo(grupo)"
              >
                <span class="chip-tonal__num">{{ grupo.equipes }}</span>{{ rotuloCurto(grupo) }}
                <q-tooltip>
                  {{
                    tipoEstaFiltrado(grupo)
                      ? 'Clique para remover o filtro'
                      : `Filtrar por ${rotuloCurto(grupo)}`
                  }}
                </q-tooltip>
              </q-chip>

              <q-space />

              <q-chip class="chip-tonal chip-topo-menor" style="--cor-chip: var(--positivo)">
                <span class="chip-tonal__num">{{ totalExibido.alocados }}</span>alocados
              </q-chip>

              <q-chip class="chip-tonal chip-topo-menor" style="--cor-chip: var(--neutro)">
                <span class="chip-tonal__num">{{ totalExibido.vagas }}</span>vagas
              </q-chip>
            </div>
          </q-card-section>
        </q-card>

        <!-- ================================================== -->
        <!-- CARREGANDO -->
        <!-- ================================================== -->

        <div v-if="carregando && primeiraCarga" class="row justify-center q-pa-xl">
          <q-spinner color="primary" size="50px" />
        </div>

        <!-- ================================================== -->
        <!-- RESUMO -->
        <!-- ================================================== -->

        <div v-else class="row q-col-gutter-md">
          <!-- ================================================= -->
          <!-- BASES -->
          <!-- ================================================= -->

          <div class="col-12 resumo-composicao">
            <div class="text-overline text-primary text-weight-bold q-mb-sm">
              Composição das equipes
            </div>

            <div
              v-if="!basesExibidas.length"
              class="text-center text-grey-6 q-pa-md"
            >
              Nenhum dado para os filtros atuais.
            </div>

            <q-card
              v-for="base in basesExibidas"
              :key="base.codigo"
              bordered
              class="q-mb-md"
            > 
              <!-- =============================================== -->
              <!-- CABEÇALHO DA BASE -->
              <!-- =============================================== -->

              <q-card-section>
                <div class="cabecalho-base">
                  <div class="cabecalho-base-info">
                    <div class="text-h6">
                      {{ base.base }}
                    </div>

                    <div class="text-caption texto-sem-quebra">
                      {{ base.codigo }} · {{ base.equipes }} equipe(s)
                    </div>
                  </div>

                  <div class="cabecalho-base-chips">
                    <q-chip
                      v-for="grupo in base.grupos"
                      :key="grupo.rotulo"
                      dense
                      size="xs"
                      clickable
                      class="chip-tonal chip-tipo-info"
                      :style="{ '--cor-chip': corDoTipo(grupo) }"
                      @click="abrirEquipes(grupo, base)"
                    >
                      <span class="chip-tonal__num">{{ grupo.equipes }}</span>
                      <span class="chip-tonal__rotulo">{{ rotuloCurto(grupo) }}</span>
                      <q-tooltip>
                        {{ grupo.equipes }} {{ rotuloCurto(grupo) }} · clique para ver as equipes
                      </q-tooltip>
                    </q-chip>
                  </div>
                </div>
              </q-card-section>

              <q-separator />

              <!-- =============================================== -->
              <!-- UM CARD POR DISCIPLINA -->
              <!-- =============================================== -->

              <q-card-section class="q-pa-none">
                <q-markup-table flat square class="tabela-resumo tabela-base">
                  <thead>
                    <tr>
                      <th class="text-left col-equipe">Equipe</th>
                      <th class="text-left col-funcao">Função</th>
                      <th class="text-center">Vagas</th>
                      <th class="text-center">Alocados</th>
                      <th class="text-center">Diferença</th>
                    </tr>
                  </thead>

                  <tbody>
                    <template v-for="grupo in base.grupos" :key="grupo.rotulo">
                      <tr
                        v-for="(linha, indice) in grupo.funcoes"
                        :key="grupo.rotulo + '-' + linha.funcao"
                        :class="{ 'inicio-grupo': indice === 0 }"
                      >
                        <!-- celula mesclada: aparece so na primeira linha do grupo -->
                        <td
                          v-if="indice === 0"
                          :rowspan="grupo.funcoes.length"
                          class="celula-grupo"
                          :style="{ '--cor-grupo': corDoTipo(grupo) }"
                        >
                          <span class="grupo-rotulo">{{ grupo.rotulo }}</span>
                          <span
                            class="grupo-detalhe grupo-detalhe-clicavel"
                            title="Ver as equipes"
                            @click="abrirEquipes(grupo, base)"
                          >
                            {{ grupo.equipes }} equipe(s)
                          </span>
                          <span class="grupo-detalhe">{{ grupo.vagas }} vaga(s)</span>
                        </td>

                        <td class="text-left text-weight-medium celula-funcao">
                          {{ linha.funcao }}
                        </td>
                        <td class="text-center">{{ linha.vagas }}</td>
                        <td class="text-center">{{ linha.alocados }}</td>
                        <td class="text-center">
                          <span
                            class="marcador-diferenca marcador-clicavel"
                            :class="classeDiferenca(linha.diferenca)"
                            title="Ver detalhes da diferença"
                            @click="abrirDiferenca(grupo, linha, base)"
                          >
                            {{ linha.diferenca }}
                          </span>
                        </td>
                      </tr>
                    </template>
                  </tbody>
                </q-markup-table>
              </q-card-section>
            </q-card>
          </div>

          <!-- ================================================= -->
          <!-- TOTAL GERAL -->
          <!-- ================================================= -->

          <div class="col-12 resumo-lateral">
            <div class="row items-center justify-between q-mb-sm">
              <div class="text-overline text-primary text-weight-bold">
                Indicadores gerais
              </div>

              <q-btn-toggle
                v-model="visaoIndicadores"
                dense
                no-caps
                unelevated
                toggle-color="primary"
                color="grey-3"
                text-color="grey-8"
                :options="[
                  { label: 'Indicadores', value: 'cards' },
                  { label: 'Composição', value: 'tabela' }
                ]"
              />
            </div>

            <transition name="fade" mode="out-in">
              <div v-if="visaoIndicadores === 'cards'" key="cards">
                <q-card bordered>
                  <q-card-section>
                    <div class="row items-center justify-between q-mb-sm cabecalho-indicador">
                      <div>
                        <div class="text-h6">Pessoas alocadas</div>
                        <div class="text-caption text-grey-7">
                          {{ totalAlocadosGeral }} pessoa(s) · clique num número para ver a lista
                        </div>
                      </div>

                      <q-btn
                        flat
                        round
                        dense
                        icon="img:/icons/excel.png"
                        :loading="exportandoPessoas"
                        @click="exportarPessoasExcel"
                      >
                        <q-tooltip>
                          Exportar base: alocadas, não alocadas, indiretos e cadastro (Excel)
                        </q-tooltip>
                      </q-btn>
                    </div>

                    <q-table
                      flat
                      bordered
                      no-data-label="Nenhum dado para os filtros atuais"
                      :rows="linhasDisponiveis"
                      :columns="colunasDisponiveis"
                      row-key="funcao"
                      hide-pagination
                      :rows-per-page-options="[0]"
                    >
                      <template #body="props">
                        <q-tr :props="props">
                          <q-td key="funcao" :props="props">
                            <q-btn
                              flat
                              dense
                              color="primary"
                              class="text-weight-medium"
                              :label="props.row.funcao"
                              @click="abrirDetalhes(props.row.funcao)"
                            />
                          </q-td>

                          <q-td
                            v-for="base in pessoasDisponiveisFiltradas"
                            :key="base.codigo"
                            :props="props"
                            class="text-center"
                          >
                            <q-btn
                              v-if="props.row[base.codigo]"
                              flat
                              dense
                              color="primary"
                              :label="String(props.row[base.codigo])"
                              @click="abrirDetalhes(props.row.funcao, base.codigo)"
                            />

                            <span v-else>0</span>
                          </q-td>

                          <q-td key="total" :props="props" class="text-center">
                            <q-btn
                              v-if="props.row.total"
                              flat
                              dense
                              color="primary"
                              :label="String(props.row.total)"
                              @click="abrirDetalhes(props.row.funcao)"
                            />

                            <span v-else>0</span>
                          </q-td>
                        </q-tr>
                      </template>

                      <template #bottom-row>
                        <q-tr class="linha-total-indicador">
                          <q-td class="text-left">Total</q-td>
                          <q-td
                            v-for="base in pessoasDisponiveisFiltradas"
                            :key="'total-' + base.codigo"
                            class="text-center"
                          >
                            <q-btn
                              v-if="totalAlocadosPorBase[base.codigo]"
                              flat
                              dense
                              color="primary"
                              :label="String(totalAlocadosPorBase[base.codigo])"
                              @click="abrirDetalhes('', base.codigo)"
                            >
                              <q-tooltip>Ver todos os alocados em {{ base.codigo }}</q-tooltip>
                            </q-btn>
                            <span v-else>0</span>
                          </q-td>
                          <q-td class="text-center">
                            <q-btn
                              v-if="totalAlocadosGeral"
                              flat
                              dense
                              color="primary"
                              :label="String(totalAlocadosGeral)"
                              @click="abrirDetalhes('')"
                            >
                              <q-tooltip>Ver toda a composição alocada</q-tooltip>
                            </q-btn>
                            <span v-else>0</span>
                          </q-td>
                        </q-tr>
                      </template>
                    </q-table>
                  </q-card-section>
                </q-card>

                <q-card bordered class="q-mt-md">
                  <q-card-section>
                    <div class="q-mb-sm cabecalho-indicador">
                      <div class="text-h6">Pessoas não alocadas</div>
                      <div class="text-caption text-grey-7">
                        {{ totalNaoAlocadosGeral }} pessoa(s) sem vaga nas bases do filtro
                      </div>
                    </div>

                    <q-table
                      flat
                      bordered
                      no-data-label="Nenhum dado para os filtros atuais"
                      :rows="linhasNaoAlocadas"
                      :columns="colunasNaoAlocadas"
                      row-key="funcao"
                      hide-pagination
                      :rows-per-page-options="[0]"
                    >
                      <template #body="props">
                        <q-tr :props="props">
                          <q-td key="funcao" :props="props">
                            <q-btn
                              flat
                              dense
                              color="primary"
                              class="text-weight-medium"
                              :label="props.row.funcao"
                              @click="abrirNaoAlocados(props.row.funcao)"
                            />
                          </q-td>

                          <q-td
                            v-for="base in basesExibidas"
                            :key="base.codigo"
                            :props="props"
                            class="text-center"
                          >
                            <q-btn
                              v-if="props.row[base.codigo]"
                              flat
                              dense
                              color="primary"
                              :label="String(props.row[base.codigo])"
                              @click="
                                abrirNaoAlocados(props.row.funcao, base.codigo)
                              "
                            />

                            <span v-else>0</span>
                          </q-td>

                          <q-td key="total" :props="props" class="text-center">
                            <q-btn
                              v-if="props.row.total"
                              flat
                              dense
                              color="primary"
                              :label="String(props.row.total)"
                              @click="abrirNaoAlocados(props.row.funcao)"
                            />

                            <span v-else>0</span>
                          </q-td>
                        </q-tr>
                      </template>

                      <template #bottom-row>
                        <q-tr class="linha-total-indicador">
                          <q-td class="text-left">Total</q-td>
                          <q-td
                            v-for="base in basesExibidas"
                            :key="'total-na-' + base.codigo"
                            class="text-center"
                          >
                            <q-btn
                              v-if="totalNaoAlocadosPorBase[base.codigo]"
                              flat
                              dense
                              color="primary"
                              :label="String(totalNaoAlocadosPorBase[base.codigo])"
                              @click="abrirNaoAlocados('', base.codigo)"
                            >
                              <q-tooltip>Ver todos os não alocados em {{ base.codigo }}</q-tooltip>
                            </q-btn>
                            <span v-else>0</span>
                          </q-td>
                          <q-td class="text-center">
                            <q-btn
                              v-if="totalNaoAlocadosGeral"
                              flat
                              dense
                              color="primary"
                              class="text-weight-bold"
                              :label="String(totalNaoAlocadosGeral)"
                              @click="abrirNaoAlocados('')"
                            >
                              <q-tooltip>Ver todas as pessoas não alocadas</q-tooltip>
                            </q-btn>
                            <span v-else>0</span>
                          </q-td>
                        </q-tr>
                      </template>
                    </q-table>
                  </q-card-section>
                </q-card>
              </div>

              <div v-else key="tabela">
                <!-- ========================================================= -->
                <!-- COMPOSIÇÃO CONSOLIDADA: soma todas as bases do filtro     -->
                <!-- ativo em uma única tabela, em vez de um card por base.    -->
                <!-- ========================================================= -->

                <q-card bordered class="q-mb-md">
                  <q-card-section class="cabecalho-composicao">
                    <div class="cabecalho-composicao-info">
                      <div class="text-h6">Composição</div>
                      <div class="text-caption">
                        {{ basesExibidas.length }} base(s) ·
                        {{ composicaoConsolidada.reduce((s, g) => s + g.equipes, 0) }} equipe(s)
                      </div>
                    </div>

                    <q-btn
                      color="positive"
                      label="Exportar Base"
                      dense
                      :disable="!composicaoConsolidada.length"
                      :loading="exportandoPessoas"
                      @click="exportarPessoasExcel"
                    >
                      <q-tooltip>
                        Alocadas, não alocadas, indiretos e cadastro completo (Excel)
                      </q-tooltip>
                    </q-btn>
                  </q-card-section>

                  <q-separator />

                  <q-card-section class="q-pa-none">
                    <q-markup-table flat square class="tabela-resumo tabela-consolidada">
                      <thead>
                        <tr>
                          <th class="text-left col-equipe">Equipe</th>
                          <th class="text-left col-funcao">Função</th>
                          <th class="text-center">Vagas</th>
                          <th class="text-center">Alocados</th>
                          <th class="text-center">Diferença</th>
                        </tr>
                      </thead>

                      <tbody>
                        <template v-for="grupo in composicaoConsolidada" :key="grupo.rotulo">
                          <tr
                            v-for="(linha, indice) in grupo.funcoes"
                            :key="grupo.rotulo + '-' + linha.funcao"
                            :class="{ 'inicio-grupo': indice === 0 }"
                          >
                            <td
                              v-if="indice === 0"
                              :rowspan="grupo.funcoes.length"
                              class="celula-grupo"
                              :style="{ '--cor-grupo': corDoTipo(grupo) }"
                            >
                              <span class="grupo-rotulo">{{ grupo.rotulo }}</span>
                              <span
                                class="grupo-detalhe grupo-detalhe-clicavel"
                                title="Ver as equipes"
                                @click="abrirEquipes(grupo)"
                              >
                                {{ grupo.equipes }} equipe(s)
                              </span>
                              <span class="grupo-detalhe">{{ grupo.vagas }} vaga(s)</span>
                            </td>

                            <td class="text-left text-weight-medium celula-funcao">
                              {{ linha.funcao }}
                            </td>
                            <td class="text-center">{{ linha.vagas }}</td>
                            <td class="text-center">
                              <q-btn
                                v-if="linha.alocados"
                                flat
                                dense
                                color="primary"
                                :label="String(linha.alocados)"
                                @click="abrirDetalhes(linha.funcao)"
                              />
                              <span v-else>0</span>
                            </td>
                            <td class="text-center">
                              <span
                                class="marcador-diferenca marcador-clicavel"
                                :class="classeDiferenca(linha.diferenca)"
                                title="Ver detalhes da diferença"
                                @click="abrirDiferenca(grupo, linha)"
                              >
                                {{ linha.diferenca }}
                              </span>
                            </td>
                          </tr>
                        </template>
                      </tbody>

                      <tfoot v-if="composicaoConsolidada.length">
                        <tr class="linha-total-composicao">
                          <td colspan="2" class="text-left">Total</td>
                          <td class="text-center">{{ totalComposicaoConsolidada.vagas }}</td>
                          <td class="text-center">
                            <q-btn
                              v-if="totalComposicaoConsolidada.alocados"
                              flat
                              dense
                              color="primary"
                              class="text-weight-bold"
                              :label="String(totalComposicaoConsolidada.alocados)"
                              @click="abrirDetalhes('')"
                            >
                              <q-tooltip>Ver todas as pessoas alocadas</q-tooltip>
                            </q-btn>
                            <span v-else>0</span>
                          </td>
                          <td class="text-center">
                            <span
                              class="marcador-diferenca"
                              :class="classeDiferenca(totalComposicaoConsolidada.diferenca)"
                            >
                              {{ totalComposicaoConsolidada.diferenca }}
                            </span>
                          </td>
                        </tr>
                      </tfoot>
                    </q-markup-table>
                  </q-card-section>
                </q-card>

                <div v-if="!composicaoConsolidada.length" class="text-center text-grey-6 q-pa-md">
                  Nenhum dado para os filtros atuais.
                </div>

                <!-- ========================================================= -->
                <!-- TOTAL GERAL: parte do próprio indicador Composição,       -->
                <!-- respeitando os mesmos filtros ativos.                     -->
                <!-- ========================================================= -->

                <q-card v-if="composicaoConsolidada.length" bordered class="card-total-compacto">
                  <q-card-section>
                    <div class="text-h6 q-mb-md">Total geral</div>

                    <div class="row q-col-gutter-sm">
                      <div
                        v-for="indicador in indicadoresFuncoes"
                        :key="indicador.funcao"
                        class="col-12 col-sm-6"
                      >
                        <q-card
                          flat
                          bordered
                          class="cursor-pointer indicador-compacto"
                          :class="
                            indicador.diferenca < 0 ? 'bg-red-1' : 'bg-green-1'
                          "
                          @click="
                            abrirNecessidades(
                              indicador.funcao,
                              '',
                              indicador.diferenca < 0 ? 'deficit' : 'superavit'
                            )
                          "
                        >
                          <q-card-section>
                            <div class="text-caption text-grey-8">
                              {{ indicador.funcao }}
                            </div>

                            <div
                              class="text-h6"
                              :class="
                                indicador.diferenca < 0
                                  ? 'text-negative'
                                  : 'text-positive'
                              "
                            >
                              {{
                                indicador.diferenca < 0 ? 'Déficit' : 'Superávit'
                              }}:
                              {{ indicador.diferenca }}
                            </div>
                          </q-card-section>
                        </q-card>
                      </div>

                      <div class="col-12 col-sm-6">
                        <q-card
                          flat
                          bordered
                          class="cursor-pointer indicador-compacto bg-afastado"
                          @click="abrirAfastados"
                        >
                          <q-card-section>
                            <div class="text-caption text-grey-8">
                              FORA DE OPERAÇÃO
                            </div>

                            <div class="text-h6 text-afastado">
                              {{ afastadosTotal }}
                            </div>
                          </q-card-section>
                        </q-card>
                      </div>
                    </div>

                    <div class="row justify-center q-mt-lg q-col-gutter-sm">
                      <div class="col-auto">
                        <q-chip color="grey-7" text-color="white" size="lg">
                          VAGAS: {{ totalExibido.vagas }}
                        </q-chip>
                      </div>
                      <div class="col-auto">
                        <q-chip color="positive" text-color="white" size="lg">
                          ALOCADOS: {{ totalExibido.alocados }}
                        </q-chip>
                      </div>
                      <div class="col-auto">
                        <q-chip
                          :color="
                            totalExibido.diferenca < 0
                              ? 'negative'
                              : totalExibido.diferenca > 0
                                ? 'positive'
                                : 'grey-6'
                          "
                          text-color="white"
                          size="lg"
                        >
                          DIFERENÇA TOTAL: {{ totalExibido.diferenca }}
                        </q-chip>
                      </div>
                    </div>
                  </q-card-section>
                </q-card>
              </div>
            </transition>

            <q-dialog v-model="detalhesAbertos">
              <q-card class="detalhes-disponiveis tabela-alocados">
                <q-card-section class="row items-center q-pb-sm">
                  <div class="text-h6">
                    {{ detalheTitulo }}
                  </div>

                  <q-space />

                  <q-btn
                    color="positive"
                    label="Exportar Excel"
                    @click="exportarAlocados"
                  />

                  <q-btn v-close-popup flat round dense icon="close" />
                </q-card-section>

                <q-separator />

                <q-card-section>
                  <q-table
                    flat
                    bordered
                    dense
                    class="tabela-exportavel"
                    :rows="detalhesExibidos"
                    :columns="colunasDetalhes"
                    hide-pagination
                    :rows-per-page-options="[0]"
                    no-data-label="Nenhum colaborador encontrado"
                  >
                    <template #body="props">
                      <q-tr :props="props" :class="{ 'linha-afastado': props.row.afastado }">
                        <q-td v-for="col in props.cols" :key="col.name" :props="props">
                          {{ col.value }}
                        </q-td>
                      </q-tr>
                    </template>
                  </q-table>
                </q-card-section>
              </q-card>
            </q-dialog>

            <q-dialog v-model="naoAlocadosAbertos">
              <q-card class="detalhes-disponiveis tabela-nao-alocados">
                <q-card-section class="row items-center q-pb-sm">
                  <div class="text-h6">{{ naoAlocadosTitulo }}</div>

                  <q-space />

                  <q-btn
                    color="positive"
                    label="Exportar Excel"
                    :disable="carregandoNaoAlocados || !naoAlocadosDetalhes.length"
                    @click="exportarNaoAlocados"
                  />

                  <q-btn v-close-popup flat round dense icon="close" />
                </q-card-section>

                <q-separator />

                <q-card-section>
                  <q-table
                    flat
                    bordered
                    dense
                    :rows="naoAlocadosDetalhes"
                    :columns="colunasNaoAlocadosDetalhes"
                    :loading="carregandoNaoAlocados"
                    hide-pagination
                    :rows-per-page-options="[0]"
                    no-data-label="Nenhum colaborador encontrado"
                  >
                    <template #body="props">
                      <q-tr :props="props" :class="{ 'linha-afastado': props.row.afastado }">
                        <q-td v-for="col in props.cols" :key="col.name" :props="props">
                          {{ col.value }}
                        </q-td>
                      </q-tr>
                    </template>
                  </q-table>
                </q-card-section>
              </q-card>
            </q-dialog>

            <q-dialog v-model="afastadosAbertos">
              <q-card class="detalhes-disponiveis tabela-afastados">
                <q-card-section class="row items-center q-pb-sm">
                  <div class="text-h6">Fora de operação</div>

                  <q-space />

                  <q-btn v-close-popup flat round dense icon="close" />
                </q-card-section>

                <q-separator />

                <q-card-section>
                  <q-table
                    flat
                    bordered
                    dense
                    :rows="afastadosDetalhes"
                    :columns="colunasAfastados"
                    :loading="carregandoAfastados"
                    hide-pagination
                    :rows-per-page-options="[0]"
                    no-data-label="Nenhum colaborador fora de operação"
                  />
                </q-card-section>
              </q-card>
            </q-dialog>

            <q-dialog v-model="equipesAbertas">
              <q-card class="detalhes-disponiveis">
                <q-card-section class="row items-center q-pb-sm">
                  <div>
                    <div class="text-h6">Equipes · {{ equipesSelecionadas.rotulo }}</div>
                    <div class="text-caption">
                      {{ equipesSelecionadas.contexto }} · {{ equipesLinhas.length }} equipe(s)
                    </div>
                  </div>

                  <q-space />

                  <q-btn v-close-popup flat round dense icon="close" />
                </q-card-section>

                <q-separator />

                <q-card-section>
                  <q-table
                    flat
                    bordered
                    dense
                    :rows="equipesLinhas"
                    :columns="colunasEquipes"
                    hide-pagination
                    :rows-per-page-options="[0]"
                    no-data-label="Nenhuma equipe encontrada"
                  >
                    <template #body="props">
                      <q-tr :props="props">
                        <q-td key="base" :props="props">{{ props.row.base }}</q-td>
                        <q-td key="prefixo" :props="props">
                          <q-btn
                            flat
                            dense
                            no-caps
                            color="primary"
                            :icon-right="
                              chaveEquipe(props.row) === prefixoAberto ? 'expand_less' : 'expand_more'
                            "
                            :label="props.row.prefixo"
                            @click="clicarPrefixo(props.row)"
                          >
                            <q-tooltip>Ver componentes e funções</q-tooltip>
                          </q-btn>
                          <q-badge
                            v-if="props.row.extra"
                            color="deep-purple-5"
                            class="q-ml-xs"
                            label="EXTRA"
                          />
                        </q-td>
                      </q-tr>

                      <q-tr v-if="chaveEquipe(props.row) === prefixoAberto">
                        <q-td colspan="100%" class="componentes-equipe">
                          <div v-if="carregandoComponentes" class="text-caption">Carregando...</div>
                          <div v-else-if="erroComponentes" class="text-caption text-negative">
                            {{ erroComponentes }}
                          </div>
                          <div v-else-if="!componentesAbertos.length" class="text-caption">
                            Sem vagas cadastradas.
                          </div>
                          <template v-else>
                            <q-markup-table flat dense bordered separator="cell">
                              <thead>
                                <tr>
                                  <th class="text-left">FUNÇÃO</th>
                                  <th class="text-left">COLABORADOR</th>
                                </tr>
                              </thead>
                              <tbody>
                                <tr v-for="(vaga, indice) in componentesAbertos" :key="indice">
                                  <td class="text-left">{{ vaga.funcao_er }}</td>
                                  <td class="text-left">{{ vaga.colaborador?.nome || '—' }}</td>
                                </tr>
                              </tbody>
                            </q-markup-table>
                          </template>

                          <div class="q-mt-sm text-right">
                            <q-btn
                              unelevated
                              dense
                              no-caps
                              color="primary"
                              icon-right="open_in_new"
                              label="Abrir no Banco de Dados"
                              @click="clicarPrefixo(props.row)"
                            />
                          </div>
                        </q-td>
                      </q-tr>
                    </template>
                  </q-table>
                </q-card-section>
              </q-card>
            </q-dialog>

            <q-dialog v-model="diferencaAberta">
              <q-card class="detalhes-disponiveis">
                <q-card-section class="row items-center q-pb-sm">
                  <div>
                    <div class="text-h6">Diferença · {{ diferencaSelecionada.funcao }}</div>
                    <div class="text-caption">{{ diferencaSelecionada.contexto }}</div>
                  </div>

                  <q-space />

                  <q-btn v-close-popup flat round dense icon="close" />
                </q-card-section>

                <q-separator />

                <q-card-section class="q-pb-none">
                  {{ diferencaSelecionada.vagas }} vaga(s) ·
                  {{ diferencaSelecionada.alocados }} alocado(s)
                  ({{ diferencaSelecionada.extra }} extra) · diferença
                  <span
                    class="marcador-diferenca"
                    :class="classeDiferenca(diferencaSelecionada.diferenca)"
                  >
                    {{ diferencaSelecionada.diferenca }}
                  </span>
                </q-card-section>

                <q-card-section>
                  <q-table
                    flat
                    bordered
                    dense
                    :rows="diferencaLinhas"
                    :columns="colunasDiferenca"
                    hide-pagination
                    :rows-per-page-options="[0]"
                    no-data-label="Nenhum colaborador alocado"
                  />
                </q-card-section>
              </q-card>
            </q-dialog>

            <q-dialog v-model="necessidadesAbertas">
              <q-card class="detalhes-disponiveis tabela-necessidades">
                <q-card-section class="row items-center q-pb-sm">
                  <div class="text-h6">{{ necessidadeTitulo }}</div>

                  <q-space />

                  <q-btn v-close-popup flat round dense icon="close" />
                </q-card-section>

                <q-separator />

                <q-card-section>
                  <q-table
                    flat
                    bordered
                    dense
                    :rows="necessidadesExibidas"
                    :columns="colunasNecessidades"
                    hide-pagination
                    :rows-per-page-options="[0]"
                    no-data-label="Nenhuma necessidade encontrada"
                  />
                </q-card-section>
              </q-card>
            </q-dialog>
          </div>
        </div>
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'

import CabecalhoApp from '../components/CabecalhoApp.vue'
import MarcaDaguaFundo from '../components/MarcaDaguaFundo.vue'
import SelectFiltroMultiplo from '../components/SelectFiltroMultiplo.vue'
import { PODE_VER_RESUMO, useSessao } from '../composables/useSessao'
import {
  descreverAfastadoPor,
  descreverMotivoForaOperacao,
  FUNCOES_SISTEMA,
  manterSelecionadas,
  normalizarSelecaoBases,
  OPCAO_TODAS_BASES,
  proximaSelecaoBases,
  proximaSelecaoMultipla
} from '../utils/equipes'

// mantem /resumo valendo como atalho para a tela principal
definePage({ alias: '/resumo', meta: { permissao: PODE_VER_RESUMO } })

const { usuario, lerBasesSelecionadas, gravarBasesSelecionadas, filtrosCompartilhados } =
  useSessao()

// Administrador, Gerente e Coordenador veem o motivo de estar fora de operação
// (justificativa, desligamento, quem registrou); os demais só veem a marca.
const veMotivo = computed(() => Boolean(usuario.value?.ve_motivo))

// ============================================================
// ESTADO
// ============================================================

const bases = ref([])

const basesFiltro = ref([])

const baseSelecionada = ref([])
// começam do que foi escolhido na outra tela (Banco de Dados), se houver
const tipoSelecionado = ref([...filtrosCompartilhados.value.tipos])
const tiposFiltro = ref([])
const setorSelecionado = ref([...filtrosCompartilhados.value.setores])
const setoresFiltro = ref([])
const gerenteSelecionado = ref([...filtrosCompartilhados.value.gerentes])
const gerentesFiltro = ref([])
const coordenadorSelecionado = ref([...filtrosCompartilhados.value.coordenadores])
const coordenadoresFiltro = ref([])
const supervisorSelecionado = ref([...filtrosCompartilhados.value.supervisores])
const supervisoresFiltro = ref([])

watch(
  [tipoSelecionado, setorSelecionado, gerenteSelecionado, coordenadorSelecionado, supervisorSelecionado],
  ([tipos, setores, gerentes, coordenadores, supervisores]) => {
    filtrosCompartilhados.value = {
      tipos: tipos.filter(Boolean),
      setores: setores.filter(Boolean),
      gerentes: gerentes.filter(Boolean),
      coordenadores: coordenadores.filter(Boolean),
      supervisores: supervisores.filter(Boolean)
    }
  },
  { deep: true }
)

const visaoIndicadores = ref('tabela')

const carregando = ref(false)
// Spinner que OCUPA a tela inteira só na primeira abertura. Numa recarga
// (depois de alocar, salvar, aplicar planilha...) o conteúdo fica no lugar:
// trocar tudo pelo spinner desmontava a lista, a página encolhia para menos
// de uma tela e o navegador jogava a rolagem para o topo — além de fechar a
// equipe que estivesse aberta. O ícone de atualizar do cabeçalho continua
// girando, então o recarregamento não fica invisível.
const primeiraCarga = ref(true)

const erro = ref('')

const pessoasDisponiveis = ref([])

// contagem por base (vem no resumo) e nomes da célula aberta (vêm sob demanda)
const naoAlocadosPorBase = ref([])
const naoAlocadosDetalhes = ref([])
const carregandoNaoAlocados = ref(false)

const naoAlocadosAbertos = ref(false)

const naoAlocadosSelecionados = ref({
  funcao: '',
  codigo: ''
})

const detalhesAbertos = ref(false)

const detalheSelecionado = ref({
  funcao: '',
  codigo: ''
})

const diferencaAberta = ref(false)

const diferencaSelecionada = ref({
  funcao: '',
  contexto: '',
  rotulo: '',
  codigo: '',
  vagas: 0,
  alocados: 0,
  extra: 0,
  diferenca: 0
})

// Detalha a diferenca de uma linha da Composicao: vagas padrao x alocados,
// separando quem ocupa vaga Folguista Extra (conta como alocado, nao como vaga)
function abrirDiferenca(grupo, linha, base = null) {
  diferencaSelecionada.value = {
    funcao: linha.funcao,
    contexto: [base?.base, grupo.rotulo].filter(Boolean).join(' · '),
    rotulo: grupo.rotulo,
    codigo: base?.codigo || '',
    vagas: linha.vagas || 0,
    alocados: linha.alocados || 0,
    extra: linha.extra || 0,
    diferenca: linha.diferenca || 0
  }
  diferencaAberta.value = true
}

// Lista as equipes (prefixos) que formam o numero de equipes de uma disciplina,
// de uma base (card da base) ou de todas as bases do filtro (Composicao)
const equipesAbertas = ref(false)
const equipesSelecionadas = ref({ rotulo: '', contexto: '', codigo: '' })

function abrirEquipes(grupo, base = null) {
  equipesSelecionadas.value = {
    rotulo: grupo.rotulo,
    contexto: base ? base.base : `${basesExibidas.value.length} base(s)`,
    codigo: base?.codigo || ''
  }
  prefixoAberto.value = ''
  equipesAbertas.value = true
}

const router = useRouter()

// Primeiro clique no prefixo: mostra os componentes e as funções ocupadas.
// Segundo clique no mesmo prefixo: abre o Banco de Dados com ele expandido.
const prefixoAberto = ref('')
const componentesAbertos = ref([])
const carregandoComponentes = ref(false)
const erroComponentes = ref('')
let equipesDetalhe = null

const chaveEquipe = linha => `${linha.base}|${linha.prefixo}`

async function carregarComponentes(linha) {
  carregandoComponentes.value = true
  erroComponentes.value = ''
  componentesAbertos.value = []

  try {
    if (!equipesDetalhe) {
      const resposta = await fetch('/api/equipes')
      const dados = await resposta.json()
      if (!resposta.ok || dados.erro) {
        throw new Error(dados.erro || 'Não foi possível carregar os componentes.')
      }
      equipesDetalhe = dados
    }

    const equipe = equipesDetalhe.find(
      item => item.prefixo === linha.prefixo && item.base === linha.base
    )
    componentesAbertos.value = equipe?.vagas || []
  } catch (erro) {
    erroComponentes.value = erro.message || 'Não foi possível carregar os componentes.'
  } finally {
    carregandoComponentes.value = false
  }
}

function clicarPrefixo(linha) {
  if (chaveEquipe(linha) !== prefixoAberto.value) {
    prefixoAberto.value = chaveEquipe(linha)
    carregarComponentes(linha)
    return
  }

  equipesAbertas.value = false
  router.push({
    path: '/banco-dados',
    query: { base: linha.base, equipe: linha.prefixo }
  })
}

const colunasEquipes = [
  { name: 'base', label: 'BASE', field: 'base', align: 'left' },
  { name: 'prefixo', label: 'PREFIXO', field: 'prefixo', align: 'left' }
]

const equipesLinhas = computed(() => {
  const { rotulo, codigo } = equipesSelecionadas.value

  return basesExibidas.value
    .filter(base => !codigo || base.codigo === codigo)
    .flatMap(base =>
      (base.grupos || [])
        .filter(grupo => grupo.rotulo === rotulo)
        .flatMap(grupo =>
          (grupo.prefixos || []).map(prefixo => ({
            base: base.base,
            prefixo,
            extra: (grupo.prefixos_extra || []).includes(prefixo)
          }))
        )
    )
    .sort(
      (a, b) =>
        a.base.localeCompare(b.base, 'pt-BR') ||
        a.prefixo.localeCompare(b.prefixo, 'pt-BR', { numeric: true })
    )
})

const colunasDiferenca = [
  { name: 'equipe', label: 'EQUIPE', field: 'equipe', align: 'left' },
  { name: 'vaga', label: 'VAGAS', field: 'vaga', align: 'left' },
  { name: 'nome', label: 'NOME', field: 'nome', align: 'left' },
  {
    name: 'funcao_cadastrada',
    label: 'FUNÇÃO CADASTRADA',
    field: 'funcao_cadastrada',
    align: 'left'
  }
]

// um colaborador por linha, de toda a disciplina clicada (todas as funcoes),
// com "EXTRA" no lugar da vaga quando ocupa uma vaga de Folguista Extra
const diferencaLinhas = computed(() => {
  const { rotulo, codigo } = diferencaSelecionada.value

  return pessoasDisponiveisFiltradas.value
    .filter(base => !codigo || base.codigo === codigo)
    .flatMap(base => Object.values(base.detalhes || {}).flat())
    .filter(pessoa => pessoa.grupo === rotulo)
    .map(pessoa => ({
      // disciplina (tipo de equipe) da vaga: no Folguista e o tipo ao qual
      // ele esta vinculado, nao o rotulo "FOLGUISTA"
      equipe: pessoa.tipo,
      vaga: pessoa.extra ? 'EXTRA' : pessoa.funcao,
      nome: pessoa.nome,
      funcao_cadastrada: pessoa.funcao_sistema,
      ordem: ordemFuncaoIndice(pessoa.funcao)
    }))
    .sort(
      (a, b) =>
        Number(a.vaga === 'EXTRA') - Number(b.vaga === 'EXTRA') ||
        a.ordem - b.ordem ||
        a.nome.localeCompare(b.nome, 'pt-BR')
    )
})

const necessidadesAbertas = ref(false)

const necessidadeSelecionada = ref({
  funcao: '',
  codigo: '',
  tipo: 'deficit'
})

const afastadosTotal = ref(0)
const afastadosDetalhes = ref([])
const carregandoAfastados = ref(false)
const afastadosAbertos = ref(false)

// ============================================================
// OPÇÕES DE BASE
// ============================================================

// Os filtros se reconhecem: o servidor devolve, para cada um, só o que existe com
// os outros já escolhidos (inclusive as bases). Quem já está marcado continua na
// lista, para dar para desmarcar.
const opcoesTipos = computed(() =>
  manterSelecionadas(
    [
      { label: 'Todos os tipos', value: '' },
      ...tiposFiltro.value.map(tipo => ({ label: tipo.toUpperCase(), value: tipo }))
    ],
    tipoSelecionado.value,
    '',
    valor => String(valor).toUpperCase()
  )
)

const opcoesSetores = computed(() =>
  manterSelecionadas(
    [
      { label: 'Todos os setores', value: '' },
      ...setoresFiltro.value.map(setor => ({ label: setor, value: setor }))
    ],
    setorSelecionado.value,
    ''
  )
)

const opcoesGerentes = computed(() =>
  manterSelecionadas(
    [
      { label: 'Todos os gerentes', value: '' },
      ...gerentesFiltro.value.map(gerente => ({ label: gerente, value: gerente }))
    ],
    gerenteSelecionado.value,
    ''
  )
)

const opcoesCoordenadores = computed(() =>
  manterSelecionadas(
    [
      { label: 'Todos os coordenadores', value: '' },
      ...coordenadoresFiltro.value.map(coordenador => ({
        label: coordenador,
        value: coordenador
      }))
    ],
    coordenadorSelecionado.value,
    ''
  )
)

const opcoesSupervisores = computed(() =>
  manterSelecionadas(
    [
      { label: 'Todos os supervisores', value: '' },
      ...supervisoresFiltro.value.map(supervisor => ({
        label: supervisor,
        value: supervisor
      }))
    ],
    supervisorSelecionado.value,
    ''
  )
)

const opcoesBases = computed(() => {
  const opcoes = [
    {
      label: 'Todas as bases',
      value: OPCAO_TODAS_BASES
    },
    ...basesFiltro.value.map(item => ({
      label: `${item.base} (${item.codigo})`,
      value: item.base
    }))
  ]

  return opcoes
})

function atualizarSelecaoBases(selecao) {
  baseSelecionada.value = proximaSelecaoBases(baseSelecionada.value, selecao)
  // as opções dos outros filtros dependem das bases escolhidas
  carregarResumo()
}

// as opcoes "Todos" destes 4 filtros usam '' como valor-sentinela
function atualizarSelecaoTipo(selecao) {
  tipoSelecionado.value = proximaSelecaoMultipla(tipoSelecionado.value, selecao, '')
  carregarResumo()
}

function atualizarSelecaoSetor(selecao) {
  setorSelecionado.value = proximaSelecaoMultipla(setorSelecionado.value, selecao, '')
  carregarResumo()
}

function atualizarSelecaoGerente(selecao) {
  gerenteSelecionado.value = proximaSelecaoMultipla(gerenteSelecionado.value, selecao, '')
  carregarResumo()
}

function atualizarSelecaoCoordenador(selecao) {
  coordenadorSelecionado.value = proximaSelecaoMultipla(coordenadorSelecionado.value, selecao, '')
  carregarResumo()
}

function atualizarSelecaoSupervisor(selecao) {
  supervisorSelecionado.value = proximaSelecaoMultipla(supervisorSelecionado.value, selecao, '')
  carregarResumo()
}

function limparFiltros() {
  baseSelecionada.value = [OPCAO_TODAS_BASES]
  tipoSelecionado.value = []
  setorSelecionado.value = []
  gerenteSelecionado.value = []
  coordenadorSelecionado.value = []
  supervisorSelecionado.value = []
  carregarResumo()
}

const basesExibidas = computed(() => {
  if (
    !baseSelecionada.value.length ||
    baseSelecionada.value.includes(OPCAO_TODAS_BASES)
  ) {
    return bases.value
  }

  return bases.value.filter(base => baseSelecionada.value.includes(base.base))
})

const totalExibido = computed(() => {
  const grupos = new Map()
  let vagas = 0
  let alocados = 0
  let extra = 0

  for (const base of basesExibidas.value) {
    for (const grupo of base.grupos || []) {
      const atual = grupos.get(grupo.rotulo) || {
        rotulo: grupo.rotulo,
        tipo: grupo.tipo,
        folguista: grupo.folguista,
        equipes: 0
      }
      atual.equipes += grupo.equipes || 0
      grupos.set(grupo.rotulo, atual)

      vagas += grupo.vagas || 0
      alocados += grupo.alocados || 0
      extra += grupo.extra || 0
    }
  }

  return {
    grupos: [...grupos.values()],
    vagas,
    alocados,
    // Folguista Extra conta como alocado, mas nao como vaga prevista: sobra (positivo)
    diferenca: alocados - vagas
  }
})

function ordemFuncaoIndice(funcao) {
  const indice = FUNCOES_SISTEMA.indexOf(funcao)
  return indice === -1 ? 99 : indice
}

// Consolida a Composição em uma única tabela por (disciplina, função),
// somando todas as bases do filtro ativo em vez de mostrar um card por base.
const composicaoConsolidada = computed(() => {
  const grupos = new Map()

  for (const base of basesExibidas.value) {
    for (const grupo of base.grupos || []) {
      const atual = grupos.get(grupo.rotulo) || {
        rotulo: grupo.rotulo,
        tipo: grupo.tipo,
        folguista: grupo.folguista,
        equipes: 0,
        vagas: 0,
        funcoes: new Map()
      }

      atual.equipes += grupo.equipes || 0
      atual.vagas += grupo.vagas || 0

      for (const linha of grupo.funcoes || []) {
        const funcaoAtual = atual.funcoes.get(linha.funcao) || {
          funcao: linha.funcao,
          vagas: 0,
          alocados: 0,
          extra: 0,
          diferenca: 0
        }

        funcaoAtual.vagas += linha.vagas || 0
        funcaoAtual.alocados += linha.alocados || 0
        funcaoAtual.extra += linha.extra || 0
        funcaoAtual.diferenca += linha.diferenca || 0

        atual.funcoes.set(linha.funcao, funcaoAtual)
      }

      grupos.set(grupo.rotulo, atual)
    }
  }

  return [...grupos.values()]
    .map(grupo => ({
      ...grupo,
      funcoes: [...grupo.funcoes.values()].sort(
        (a, b) => ordemFuncaoIndice(a.funcao) - ordemFuncaoIndice(b.funcao)
      )
    }))
    .sort((a, b) => {
      if (a.folguista !== b.folguista) {
        return a.folguista ? 1 : -1
      }
      return a.rotulo.localeCompare(b.rotulo, 'pt-BR')
    })
})

// soma Vagas/Alocados/Diferença de todas as linhas da tabela Composição,
// para a linha de total no rodapé
const totalComposicaoConsolidada = computed(() =>
  composicaoConsolidada.value.reduce(
    (total, grupo) => {
      for (const linha of grupo.funcoes) {
        total.vagas += linha.vagas || 0
        total.alocados += linha.alocados || 0
        total.diferenca += linha.diferenca || 0
      }
      return total
    },
    { vagas: 0, alocados: 0, diferenca: 0 }
  )
)

// a cor identifica a disciplina de forma consistente entre chips e cards
// construcao e folguista sao os dois conceitos fixos do sistema e tem cor
// propria; as demais disciplinas saem da paleta abaixo
const CORES_TIPO = {
  'CONSTRUÇÃO': 'var(--tipo-construcao)'
}

const PALETA_TIPOS = [
  'var(--tipo-p1)',
  'var(--tipo-p2)',
  'var(--tipo-p3)',
  'var(--tipo-p4)',
  'var(--tipo-p5)',
  'var(--tipo-p6)',
  'var(--tipo-p7)',
  'var(--tipo-p8)',
  'var(--tipo-p9)',
  'var(--tipo-p10)'
]

// distribui a paleta pelas disciplinas em ordem alfabetica, garantindo cor
// distinta para cada uma. construcao fica fora porque ja tem cor fixa.
const coresPorTipo = computed(() => {
  const mapa = { ...CORES_TIPO }
  let proxima = 0

  for (const tipo of [...tiposFiltro.value].sort()) {
    if (!tipo || tipo === 'FOLGUISTA' || mapa[tipo]) {
      continue
    }
    mapa[tipo] = PALETA_TIPOS[proxima % PALETA_TIPOS.length]
    proxima += 1
  }

  return mapa
})

function corDoTipo(grupo) {
  if (grupo.folguista) {
    return 'var(--tipo-folguista)'
  }
  return coresPorTipo.value[grupo.tipo] || 'var(--tipo-outro)'
}

// clicar no chip liga o filtro daquele tipo; clicar de novo desliga (sem
// mexer nos demais tipos ja selecionados no combo)
function alternarFiltroTipo(grupo) {
  const alvo = grupo.folguista ? 'FOLGUISTA' : grupo.tipo
  const atual = tipoSelecionado.value.filter(Boolean)

  tipoSelecionado.value = atual.includes(alvo)
    ? atual.filter(tipo => tipo !== alvo)
    : [...atual, alvo]

  carregarResumo()
}

function tipoEstaFiltrado(grupo) {
  const alvo = grupo.folguista ? 'FOLGUISTA' : grupo.tipo
  return tipoSelecionado.value.includes(alvo)
}

function rotuloCurto(grupo) {
  // nome de tipo de equipe sempre em caixa alta
  return grupo.rotulo.toUpperCase()
}

// diferenca = alocados - vagas. negativa = falta gente, positiva = sobrou
// gente (o card "Total geral" ja trata superavit como estado proprio —
// aqui essas tabelas por funcao/equipe tambem precisam diferenciar, em vez
// de tratar "sobrou" igual a "bateu certinho")
function classeDiferenca(diferenca) {
  if (diferenca < 0) return 'negativa'
  if (diferenca > 0) return 'positiva'
  return 'neutra'
}

const colunasDisponiveis = computed(() => {
  const colunas = [
    {
      name: 'funcao',
      label: 'FUNÇÃO',
      field: 'funcao',
      align: 'left'
    }
  ]

  for (const base of pessoasDisponiveisFiltradas.value) {
    colunas.push({
      name: base.codigo,
      label: base.codigo,
      field: linha => linha[base.codigo] || 0,
      align: 'center'
    })
  }

  colunas.push({
    name: 'total',
    label: 'TOTAL GERAL',
    field: 'total',
    align: 'center'
  })

  return colunas
})

const colunasAfastadosCompletas = [
  {
    name: 'chapa',
    label: 'CHAPA',
    field: 'chapa',
    align: 'left'
  },
  {
    name: 'nome',
    label: 'COLABORADOR',
    field: 'nome',
    align: 'left'
  },
  {
    name: 'funcao_sistema',
    label: 'FUNÇÃO NO SISTEMA',
    field: 'funcao_sistema',
    align: 'left'
  },
  {
    name: 'secao_sistema',
    label: 'SEÇÃO NO SISTEMA',
    field: 'secao_sistema',
    align: 'left'
  },
  {
    name: 'motivo',
    label: 'MOTIVO',
    field: pessoa => descreverMotivoForaOperacao({ ...pessoa, afastado: true }, veMotivo.value),
    align: 'left'
  },
  {
    name: 'justificativa',
    label: 'JUSTIFICATIVA',
    field: 'justificativa',
    align: 'left'
  },
  {
    name: 'afastado_por',
    label: 'REGISTRADO POR',
    // a tabela de afastados só lista afastados: sem registro = anterior
    // à migration 014
    field: pessoa => descreverAfastadoPor({ ...pessoa, afastado: true }),
    align: 'left'
  }
]

const colunasNaoAlocadosDetalhesCompletas = [
  {
    name: 'chapa',
    label: 'CHAPA',
    field: 'chapa',
    align: 'left',
    sortable: true
  },
  {
    name: 'nome',
    label: 'COLABORADOR',
    field: 'nome',
    align: 'left',
    sortable: true
  },
  {
    name: 'funcao',
    label: 'FUNÇÃO NO SISTEMA',
    field: 'funcao',
    align: 'left',
    sortable: true
  },
  {
    name: 'secao',
    label: 'SEÇÃO NO SISTEMA',
    field: 'base',
    align: 'left',
    sortable: true
  },
  {
    name: 'codigo',
    label: 'BASE',
    field: 'codigo',
    align: 'center',
    sortable: true
  },
  {
    name: 'motivo',
    label: 'MOTIVO',
    field: pessoa => descreverMotivoForaOperacao(pessoa, veMotivo.value),
    align: 'left',
    sortable: true
  },
  {
    name: 'justificativa',
    label: 'JUSTIFICATIVA',
    field: 'justificativa',
    align: 'left',
    sortable: true
  },
  {
    name: 'afastado_por',
    label: 'REGISTRADO POR',
    field: descreverAfastadoPor,
    align: 'left',
    sortable: true
  }
]

const COLUNAS_DO_MOTIVO = ['justificativa', 'afastado_por']
const semColunasDoMotivo = colunas =>
  veMotivo.value ? colunas : colunas.filter(coluna => !COLUNAS_DO_MOTIVO.includes(coluna.name))
const colunasAfastados = computed(() => semColunasDoMotivo(colunasAfastadosCompletas))
const colunasNaoAlocadosDetalhes = computed(() =>
  semColunasDoMotivo(colunasNaoAlocadosDetalhesCompletas)
)

const colunasNaoAlocadas = computed(() => {
  const colunas = [
    {
      name: 'funcao',
      label: 'FUNÇÃO',
      field: 'funcao',
      align: 'left'
    }
  ]

  for (const base of basesExibidas.value) {
    colunas.push({
      name: base.codigo,
      label: base.codigo,
      field: linha => linha[base.codigo] || 0,
      align: 'center'
    })
  }

  colunas.push({
    name: 'total',
    label: 'TOTAL GERAL',
    field: 'total',
    align: 'center'
  })

  return colunas
})

const colunasDetalhes = [
  {
    name: 'equipe',
    label: 'EQUIPE',
    field: 'equipe',
    align: 'left',
    sortable: true
  },
  {
    name: 'chapa',
    label: 'CHAPA',
    field: 'chapa',
    align: 'left',
    sortable: true
  },
  {
    name: 'nome',
    label: 'COLABORADOR',
    field: 'nome',
    align: 'left',
    sortable: true
  },
  {
    name: 'funcao_sistema',
    label: 'FUNÇÃO NO SISTEMA',
    field: 'funcao_sistema',
    align: 'left',
    sortable: true
  },
  {
    name: 'vaga',
    label: 'VAGA',
    field: 'vaga',
    align: 'left',
    sortable: true
  },
  {
    name: 'secao_sistema',
    label: 'SEÇÃO NO SISTEMA',
    field: 'secao_sistema',
    align: 'left',
    sortable: true
  },
  {
    name: 'base',
    label: 'BASE',
    field: 'base',
    align: 'left',
    sortable: true
  },
  {
    name: 'justificativa',
    label: 'JUSTIFICATIVA',
    field: 'justificativa',
    align: 'left',
    sortable: true
  }
]

const colunasNecessidades = [
  {
    name: 'base',
    label: 'BASE',
    field: 'base',
    align: 'left'
  },
  {
    name: 'equipe',
    label: 'EQUIPE',
    field: 'equipe',
    align: 'left'
  },
  {
    name: 'vaga',
    label: 'VAGA',
    field: 'vaga',
    align: 'left'
  },
  {
    name: 'quantidade',
    label: 'QUANTIDADE',
    field: 'quantidade',
    align: 'center'
  }
]

// funções de vaga fora da lista padrão (FUNCOES_SISTEMA) entram somadas
// numa linha "OUTRAS", para o total da tabela bater com a lista de pessoas
const FUNCAO_OUTRAS = 'OUTRAS'

function ehOutraFuncao(funcao) {
  return !FUNCOES_SISTEMA.includes(funcao)
}

const linhasDisponiveis = computed(() => {
  const linhas = FUNCOES_SISTEMA.map(funcao => {
    const linha = { funcao, total: 0 }

    for (const base of pessoasDisponiveisFiltradas.value) {
      const quantidade = base.funcoes?.[funcao] || 0
      linha[base.codigo] = quantidade
      linha.total += quantidade
    }

    return linha
  })

  const outras = { funcao: FUNCAO_OUTRAS, total: 0 }
  for (const base of pessoasDisponiveisFiltradas.value) {
    const quantidade = Object.entries(base.funcoes || {})
      .filter(([funcao]) => ehOutraFuncao(funcao))
      .reduce((soma, [, valor]) => soma + (valor || 0), 0)
    outras[base.codigo] = quantidade
    outras.total += quantidade
  }

  if (outras.total) {
    linhas.push(outras)
  }

  return linhas
})

// linha "Total" das tabelas de indicadores (soma das funções)
function somarPorBase(linhas) {
  const totais = {}
  for (const linha of linhas) {
    for (const [chave, valor] of Object.entries(linha)) {
      if (chave !== 'funcao' && chave !== 'total') {
        totais[chave] = (totais[chave] || 0) + (valor || 0)
      }
    }
  }
  return totais
}

const totalAlocadosPorBase = computed(() => somarPorBase(linhasDisponiveis.value))
const totalAlocadosGeral = computed(() =>
  linhasDisponiveis.value.reduce((soma, linha) => soma + linha.total, 0)
)
const totalNaoAlocadosPorBase = computed(() => somarPorBase(linhasNaoAlocadas.value))
const totalNaoAlocadosGeral = computed(() =>
  linhasNaoAlocadas.value.reduce((soma, linha) => soma + linha.total, 0)
)

const necessidadePorFuncao = computed(() => {
  return basesExibidas.value.reduce((acumulado, base) => {
    for (const linha of (base.grupos || []).flatMap(g => g.funcoes || [])) {
      if (!acumulado[linha.funcao]) {
        acumulado[linha.funcao] = {
          vagas: 0,
          alocados: 0,
          extra: 0
        }
      }

      acumulado[linha.funcao].vagas += linha.vagas || 0
      acumulado[linha.funcao].alocados += linha.alocados || 0
      acumulado[linha.funcao].extra += linha.extra || 0
    }

    return acumulado
  }, {})
})

const indicadoresFuncoes = computed(() => {
  return FUNCOES_SISTEMA.map(funcao => {
    const necessidade = necessidadePorFuncao.value[funcao] || {
      vagas: 0,
      alocados: 0,
      extra: 0
    }

    return {
      funcao,
      diferenca: necessidade.alocados - necessidade.vagas
    }
  })
})

// O resumo traz so a contagem por base e função; os nomes chegam por
// /api/pessoas-nao-alocadas quando alguém abre uma célula.
const linhasNaoAlocadas = computed(() => {
  const porCodigo = new Map(
    naoAlocadosPorBase.value.map(base => [base.codigo, base.funcoes || {}])
  )

  return FUNCOES_SISTEMA.map(funcao => {
    const linha = { funcao, total: 0 }

    for (const base of basesExibidas.value) {
      const quantidade = porCodigo.get(base.codigo)?.[funcao] || 0

      linha[base.codigo] = quantidade
      linha.total += quantidade
    }

    return linha
  })
})

const naoAlocadosTitulo = computed(() => {
  // sem função: o total (todas as funções)
  const funcao = naoAlocadosSelecionados.value.funcao || 'Pessoas não alocadas'

  if (naoAlocadosSelecionados.value.codigo) {
    return `${funcao} em ${naoAlocadosSelecionados.value.codigo}`
  }

  return `${funcao} em todas as bases`
})

const necessidadesExibidas = computed(() => {
  return basesExibidas.value
    .filter(
      base =>
        !necessidadeSelecionada.value.codigo ||
        base.codigo === necessidadeSelecionada.value.codigo
    )
    .flatMap(base =>
      (base.grupos || [])
        .flatMap(grupo =>
          (grupo.funcoes || []).map(item => ({ ...item, equipe: grupo.rotulo }))
        )
        .filter(item => item.funcao === necessidadeSelecionada.value.funcao)
        .map((item, indice) => {
          const diferenca = item.alocados - item.vagas

          return {
            id: `${base.codigo}-${item.equipe}-${indice}`,
            base: base.codigo,
            equipe: item.equipe,
            vaga: item.funcao,
            quantidade:
              necessidadeSelecionada.value.tipo === 'superavit'
                ? Math.max(diferenca, 0)
                : Math.max(-diferenca, 0)
          }
        })
        .filter(item => item.quantidade > 0)
    )
})

const necessidadeTitulo = computed(() => {
  if (necessidadeSelecionada.value.codigo) {
    return `${necessidadeSelecionada.value.funcao} em ${necessidadeSelecionada.value.codigo}`
  }

  const tipo =
    necessidadeSelecionada.value.tipo === 'superavit'
      ? 'Superávit de'
      : 'Déficit de'

  return `${tipo} ${necessidadeSelecionada.value.funcao}`
})

const pessoasDisponiveisFiltradas = computed(() => {
  if (
    !baseSelecionada.value.length ||
    baseSelecionada.value.includes(OPCAO_TODAS_BASES)
  ) {
    return pessoasDisponiveis.value
  }

  return pessoasDisponiveis.value.filter(base =>
    baseSelecionada.value.includes(base.base)
  )
})

const detalhesExibidos = computed(() => {
  const linhas = pessoasDisponiveisFiltradas.value
    .filter(
      base =>
        !detalheSelecionado.value.codigo ||
        base.codigo === detalheSelecionado.value.codigo
    )
    .flatMap(base =>
      // funcao vazia = exportar a base toda: junta todas as funcoes, nao
      // so uma
      detalheSelecionado.value.funcao === FUNCAO_OUTRAS
        ? Object.entries(base.detalhes || {})
            .filter(([funcao]) => ehOutraFuncao(funcao))
            .flatMap(([, pessoas]) => pessoas)
        : detalheSelecionado.value.funcao
          ? base.detalhes?.[detalheSelecionado.value.funcao] || []
          : Object.values(base.detalhes || {}).flat()
    )

  // ordem padrão (antes de clicar em qualquer cabeçalho): afastados primeiro
  return linhas.slice().sort((a, b) => Number(b.afastado) - Number(a.afastado))
})

const detalheTitulo = computed(() => {
  const funcao =
    detalheSelecionado.value.funcao === FUNCAO_OUTRAS
      ? 'Outras funções'
      : detalheSelecionado.value.funcao || 'Todas as funções'

  if (detalheSelecionado.value.codigo) {
    return `${funcao} em ${detalheSelecionado.value.codigo}`
  }

  return `${funcao} em todas as bases`
})

function abrirDetalhes(funcao, codigo = '') {
  detalheSelecionado.value = { funcao, codigo }
  detalhesAbertos.value = true
}

// Mesmo cuidado de carregarResumo: abrir outra função/base antes da resposta
// anterior chegar não pode deixar a lista antiga no diálogo.
let sequenciaNaoAlocados = 0

async function abrirNaoAlocados(funcao, codigo = '') {
  const minhaSequencia = ++sequenciaNaoAlocados

  naoAlocadosSelecionados.value = { funcao, codigo }
  naoAlocadosAbertos.value = true
  naoAlocadosDetalhes.value = []

  // sem base escolhida, respeita as bases que estão visíveis no filtro
  const codigos = codigo
    ? [codigo]
    : basesExibidas.value.map(base => base.codigo)

  if (!codigos.length) {
    return
  }

  carregandoNaoAlocados.value = true

  try {
    const parametros = new URLSearchParams()

    parametros.append('funcao', funcao)

    for (const item of codigos) {
      parametros.append('base', item)
    }

    const resposta = await fetch(`/api/pessoas-nao-alocadas?${parametros}`)
    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao carregar as pessoas não alocadas.')
    }

    if (minhaSequencia !== sequenciaNaoAlocados) {
      return
    }

    // ordem padrão (antes de clicar em qualquer cabeçalho): afastados primeiro
    naoAlocadosDetalhes.value = dados
      .slice()
      .sort((a, b) => Number(b.afastado) - Number(a.afastado))
  } catch (e) {
    if (minhaSequencia === sequenciaNaoAlocados) {
      erro.value = e.message || 'Erro ao carregar as pessoas não alocadas.'
    }
  } finally {
    if (minhaSequencia === sequenciaNaoAlocados) {
      carregandoNaoAlocados.value = false
    }
  }
}

function abrirNecessidades(funcao, codigo = '', tipo = 'deficit') {
  necessidadeSelecionada.value = { funcao, codigo, tipo }
  necessidadesAbertas.value = true
}

let sequenciaAfastados = 0

async function abrirAfastados() {
  const minhaSequencia = ++sequenciaAfastados

  afastadosAbertos.value = true

  carregandoAfastados.value = true

  try {
    const resposta = await fetch('/api/pessoas-afastadas')
    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Erro ao carregar os afastados.')
    }

    if (minhaSequencia === sequenciaAfastados) {
      afastadosDetalhes.value = dados
    }
  } catch (e) {
    if (minhaSequencia === sequenciaAfastados) {
      erro.value = e.message || 'Erro ao carregar os afastados.'
    }
  } finally {
    if (minhaSequencia === sequenciaAfastados) {
      carregandoAfastados.value = false
    }
  }
}

function escaparCsv(valor) {
  return `"${String(valor ?? '').replaceAll('"', '""')}"`
}

function exportarAlocados() {
  const cabecalho = [
    'EQUIPE',
    'CHAPA',
    'COLABORADOR',
    'FUNÇÃO NO SISTEMA',
    'VAGA',
    'SEÇÃO NO SISTEMA',
    'BASE'
  ]

  const linhas = detalhesExibidos.value.map(colaborador => [
    colaborador.equipe,
    colaborador.chapa,
    colaborador.nome,
    colaborador.funcao_sistema,
    colaborador.vaga,
    colaborador.secao_sistema,
    colaborador.base
  ])

  const csv = [cabecalho, ...linhas]
    .map(linha => linha.map(escaparCsv).join(';'))
    .join('\r\n')
  const arquivo = new Blob([`\ufeff${csv}`], {
    type: 'text/csv;charset=utf-8;'
  })
  const url = URL.createObjectURL(arquivo)
  const link = document.createElement('a')

  const nomeFuncao = detalheSelecionado.value.funcao
    ? detalheSelecionado.value.funcao.toLowerCase()
    : 'todas-as-funcoes'

  link.href = url
  link.download = `pessoas-alocadas-${nomeFuncao}.csv`
  link.click()
  URL.revokeObjectURL(url)
}

function exportarNaoAlocados() {
  const cabecalho = [
    'CHAPA',
    'COLABORADOR',
    'FUNÇÃO NO SISTEMA',
    'SEÇÃO NO SISTEMA',
    'BASE'
  ]
  const linhas = naoAlocadosDetalhes.value.map(colaborador => [
    colaborador.chapa,
    colaborador.nome,
    colaborador.funcao,
    colaborador.base,
    colaborador.codigo
  ])
  const csv = [cabecalho, ...linhas]
    .map(linha => linha.map(escaparCsv).join(';'))
    .join('\r\n')
  const arquivo = new Blob([`\ufeff${csv}`], {
    type: 'text/csv;charset=utf-8;'
  })
  const url = URL.createObjectURL(arquivo)
  const link = document.createElement('a')

  link.href = url
  link.download = `pessoas-nao-alocadas${naoAlocadosSelecionados.value.funcao ? '-' + naoAlocadosSelecionados.value.funcao.toLowerCase() : ''}.csv`
  link.click()
  URL.revokeObjectURL(url)
}

const exportandoPessoas = ref(false)

// O mesmo arquivo nos dois botões (ícone do Excel em "Pessoas alocadas" e
// "Exportar Base" da Composição): alocadas e não alocadas respeitando os
// filtros da tela, mais Indiretos e o cadastro inteiro (ver
// exportar_pessoas_resumo em rotas/resumo.py). A tela manda só quem está em cada
// lista; os detalhes vêm do banco.
async function exportarPessoasExcel() {
  exportandoPessoas.value = true

  try {
    const alocadas = pessoasDisponiveisFiltradas.value.flatMap(base =>
      Object.values(base.detalhes || {}).flat()
    )

    const parametros = new URLSearchParams()

    for (const base of basesExibidas.value) {
      parametros.append('base', base.codigo)
    }

    let naoAlocadas = []

    if (basesExibidas.value.length) {
      const respostaNao = await fetch(`/api/pessoas-nao-alocadas?${parametros}`)
      const dadosNao = await respostaNao.json()

      if (!respostaNao.ok || dadosNao.erro) {
        throw new Error(dadosNao.erro || 'Erro ao carregar as pessoas não alocadas.')
      }

      naoAlocadas = dadosNao
    }

    const resposta = await fetch('/api/exportar-pessoas', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ alocadas, nao_alocadas: naoAlocadas })
    })

    if (!resposta.ok) {
      const dados = await resposta.json().catch(() => ({}))
      throw new Error(dados.erro || 'Erro ao gerar a planilha.')
    }

    const url = URL.createObjectURL(await resposta.blob())
    const link = document.createElement('a')

    link.href = url
    link.download = 'base-resumo.xlsx'
    link.click()
    URL.revokeObjectURL(url)
  } catch (e) {
    erro.value = e.message || 'Erro ao gerar a planilha.'
  } finally {
    exportandoPessoas.value = false
  }
}

// ============================================================
// CARREGAR RESUMO
// ============================================================

// trocar o filtro rapido dispara varias chamadas em paralelo; sem isso, a
// que responder por ultimo vence, nao a mais recente clicada — o contador
// garante que so a resposta da ULTIMA chamada disparada grava na tela.
let sequenciaResumo = 0
// combinações de filtro já consultadas: voltar a uma delas não vai ao servidor.
// O botão de atualizar (e sair da tela) esvazia.
const resumosGuardados = new Map()
function atualizarResumo() {
  resumosGuardados.clear()
  carregarResumo()
}

async function carregarResumo() {
  const minhaSequencia = ++sequenciaResumo

  carregando.value = true

  erro.value = ''

  try {
    const parametros = new URLSearchParams()
    for (const valor of tipoSelecionado.value) {
      if (valor) parametros.append('tipo', valor)
    }
    for (const valor of setorSelecionado.value) {
      if (valor) parametros.append('setor', valor)
    }
    for (const valor of gerenteSelecionado.value) {
      if (valor) parametros.append('gerente', valor)
    }
    for (const valor of coordenadorSelecionado.value) {
      if (valor) parametros.append('coordenador', valor)
    }
    for (const valor of supervisorSelecionado.value) {
      if (valor) parametros.append('supervisor', valor)
    }
    // só para as opções dos filtros (a resposta continua trazendo todas as bases)
    for (const valor of baseSelecionada.value) {
      if (valor && valor !== OPCAO_TODAS_BASES) parametros.append('opcoes_base', valor)
    }

    const chave = parametros.toString()
    let dados = resumosGuardados.get(chave)

    if (!dados) {
      const resposta = await fetch(`/api/resumo?${chave}`)

      if (!resposta.ok) {
        throw new Error('Erro ao carregar resumo.')
      }

      dados = await resposta.json()
      if (!dados.erro) resumosGuardados.set(chave, dados)
    }

    if (dados.erro) {
      throw new Error(dados.erro)
    }

    if (minhaSequencia !== sequenciaResumo) {
      // uma chamada mais recente ja foi disparada — esta resposta esta
      // desatualizada, ignora para nao sobrescrever o filtro atual
      return
    }

    bases.value = dados.bases || []

    basesFiltro.value = dados.bases_filtro || []
    tiposFiltro.value = dados.tipos_filtro || []
    setoresFiltro.value = dados.setores_filtro || []
    gerentesFiltro.value = dados.gerentes_filtro || []
    coordenadoresFiltro.value = dados.coordenadores_filtro || []
    supervisoresFiltro.value = dados.supervisores_filtro || []

    pessoasDisponiveis.value = dados.pessoas_disponiveis || []

    naoAlocadosPorBase.value = dados.nao_alocados_por_base || []
    afastadosTotal.value = dados.afastados_total || 0
  } catch (e) {
    console.error(e)

    if (minhaSequencia === sequenciaResumo) {
      erro.value = e.message || 'Erro ao carregar resumo.'
    }
  } finally {
    if (minhaSequencia === sequenciaResumo) {
      carregando.value = false
      primeiraCarga.value = false
    }
  }
}

// ============================================================
// INICIALIZAÇÃO
// ============================================================

onMounted(async () => {
  // as bases salvas da outra tela já vão no primeiro pedido: uma ida ao servidor, não duas
  try {
    const filtroSalvo = lerBasesSelecionadas()
    baseSelecionada.value =
      Array.isArray(filtroSalvo) && filtroSalvo.length
        ? normalizarSelecaoBases(filtroSalvo)
        : [OPCAO_TODAS_BASES]
  } catch {
    baseSelecionada.value = [OPCAO_TODAS_BASES]
  }

  await carregarResumo()

  // alguma base salva deixou de existir: tira e refaz o pedido
  if (erro.value) return
  const existentes = opcoesBases.value.map(opcao => opcao.value)
  const validas = baseSelecionada.value.filter(
    base => base === OPCAO_TODAS_BASES || existentes.includes(base)
  )
  if (validas.length !== baseSelecionada.value.length) {
    baseSelecionada.value = validas.length ? validas : [OPCAO_TODAS_BASES]
    await carregarResumo()
  }
})

watch(
  baseSelecionada,
  selecao => {
    const basesNormalizadas = normalizarSelecaoBases(selecao)

    if (JSON.stringify(basesNormalizadas) !== JSON.stringify(selecao)) {
      baseSelecionada.value = basesNormalizadas
      return
    }

    // grava no formato que as outras telas leem, para a seleção continuar
    // valendo ao trocar de aba
    gravarBasesSelecionadas(selecao)
  },
  { deep: true }
)
</script>

<style scoped>
/* nunca deixa "BCB · 37 equipe(s)" quebrar palavra por palavra quando a
   coluna aperta — corta com reticencias em vez de virar 3 linhas soltas */
.texto-sem-quebra {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* cabecalho do card de base: flexbox puro reagindo ao espaco real do
   card, nao ao tamanho da tela — usar breakpoint de tela (col-sm) aqui
   colidia de novo, porque este card vive numa coluna de 60% da largura
   da pagina (ver .resumo-composicao), entao uma tela larga nao garante
   card largo. min-width:0 deixa o titulo encolher e cortar com
   reticencias em vez de espremer os chips por cima do texto. */
.cabecalho-base {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 8px;
}

.cabecalho-base-info {
  flex: 1 1 140px;
  min-width: 0;
}

/* mesma logica do .cabecalho-base: flex-wrap reagindo ao espaco real do
   card (nao ao breakpoint de tela), titulo encolhe antes do botao */
.cabecalho-composicao {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.cabecalho-composicao-info {
  flex: 1 1 160px;
  min-width: 0;
}

/* Ao lado do nome da base quando cabe; sem espaço, desce para baixo dele e
   quebra em quantas linhas precisar. Com 2 linhas fixas, base com muitas
   disciplinas vazava pela direita do card. Largura fixa deixa todos os chips
   do mesmo tamanho. */
.cabecalho-base-chips {
  flex: 1 1 400px;
  min-width: 0;
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-content: flex-start;
  gap: 4px;
}

.cabecalho-base-chips :deep(.q-chip) {
  margin: 0;
  width: 108px;
  justify-content: flex-start;
}

/* número fixo à esquerda (no lugar do ícone), nome corta com "…" */
.cabecalho-base-chips :deep(.q-chip__content) {
  justify-content: flex-start;
  flex-wrap: nowrap;
  width: 100%;
  min-width: 0;
  white-space: nowrap;
}

.cabecalho-base-chips :deep(.chip-tonal__num) {
  flex: none;
}

.cabecalho-base-chips :deep(.chip-tonal__rotulo) {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}

/* chips da barra de filtro (topo da tabela): tipo, alocados e vagas.
   Partiu de 90% (10% menores que o padrao do Quasar) e o Igor pediu +5%
   depois de ver na tela: 90 x 1,05 = 94,5%. */
.chip-topo-menor {
  font-size: 94.5%;
}

/* chip de tipo: e um filtro, entao precisa parecer clicavel e mostrar
   claramente qual esta ativo */
.chip-tipo {
  cursor: pointer;
  transition: transform 0.12s ease, box-shadow 0.12s ease;
}

.chip-tipo:hover {
  transform: translateY(-1px);
}

/* filtro ativo: contorno na própria cor da disciplina */
.chip-tipo.ativo {
  box-shadow: inset 0 0 0 1.5px currentColor !important;
}

@media (prefers-reduced-motion: reduce) {
  .chip-tipo {
    transition: none;
  }

  .chip-tipo:hover {
    transform: none;
  }
}

/* chip do cabecalho do card de base: so mostra a contagem por disciplina,
   nao e filtro (o filtro fica so na barra do topo) — menor e sem cursor
   de clique */
.chip-tipo-info {
  cursor: default;
  font-size: 0.68rem;
  height: 20px;
}

.chip-tipo-info .chip-tonal__num {
  min-width: 16px;
  height: 14px;
  padding: 0 3px;
  margin-right: 4px;
  border-radius: 4px;
}

/* celula de grupo mesclada: uma vez por disciplina, abrangendo suas funcoes */
/* a largura vem das variaveis --largura-equipe-* (uma por tabela) */
.celula-grupo {
  vertical-align: middle;
  text-align: left;
  border-left: 3px solid var(--cor-grupo, var(--marca));
  background: transparent;
  white-space: nowrap;
  padding-left: 12px !important;
}

/* O tamanho destes dois textos define a altura MINIMA da celula mesclada,
   e e ela que estica a linha das equipes com uma funcao so (a celula
   inteira precisa caber em 1 linha, enquanto numa equipe de 4 funcoes a
   mesma altura se divide por 4). Por isso sao compactos.
   O font-size fica nas regras por tabela, mais abaixo. */
.grupo-rotulo {
  display: block;
  font-family: var(--fonte-ui);
  font-weight: 700;
  line-height: 1;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--cor-grupo, var(--marca));
}

.grupo-detalhe {
  display: block;
  line-height: 1;
  margin-top: 3px;
  color: var(--tinta-fraca);
}

.grupo-detalhe-clicavel {
  cursor: pointer;
  text-decoration: underline;
}

/* ============================================================
   ALTURA DAS LINHAS DAS TABELAS — MEXA SO AQUI
   ============================================================
   Estes 4 valores valem para TODAS as tabelas do Resumo ao mesmo
   tempo (composicao por base, composicao consolidada, pessoas
   alocadas e pessoas nao alocadas), entao elas nunca saem do
   padrao uma da outra.

   --linha-altura  : espaco vertical entre as linhas. E o principal.
                     Menor = linhas mais juntas. (1.1 = atual)
   --linha-padding : folga vertical extra dentro da celula.
   --linha-fonte   : tamanho do texto das celulas. Este valor vale para as
                     tabelas de pessoas alocadas/nao alocadas; as duas de
                     composicao tem os seus proprios, logo abaixo.
   --cabecalho-*   : so o cabecalho vermelho, independente do corpo.
   --grupo-*       : os dois textos da celula mesclada da esquerda (nome
                     da disciplina e "6 equipe(s) · 36 vaga(s)"). Sao eles
                     que esticam a linha das equipes de uma funcao so —
                     aumentar aqui volta a descompassar as alturas.
*/
.resumo-page {
  --linha-altura: 2.2;
  --linha-padding: 2.5px;
  --linha-fonte: 0.85rem;
  --cabecalho-altura: 1.2;
  --cabecalho-padding: 4px;

  /* Texto das colunas (Funcao, Vagas, Alocados, Diferenca) e do
     cabecalho de cada tabela de composicao, separado porque as duas tem
     larguras totais diferentes.
     -base        = card de cada base
     -consolidada = tabela Composicao */
  --linha-fonte-base: 0.85rem;
  --linha-fonte-consolidada: 0.88rem;

  /* Texto da celula Equipe, separado pelo mesmo motivo */
  --grupo-rotulo-base: 1.2rem;
  --grupo-detalhe-base: 0.55rem;
  --grupo-rotulo-consolidada: 1.21rem;
  --grupo-detalhe-consolidada: 0.6rem;

  /* Largura das colunas Equipe e Funcao. Separadas por tabela de
     proposito: a composicao por base ocupa a largura cheia da pagina e a
     consolidada vive numa coluna mais estreita, entao o mesmo valor nao
     serve para as duas.
     Cuidado ao reduzir a de Funcao: se ficar menor que "AUXILIAR DE
     ELETRICISTA", o texto quebra em duas linhas e a linha cresce. */
  --largura-equipe-base: 190px;
  --largura-funcao-base: 150px;
  --largura-equipe-consolidada: 170px;
  --largura-funcao-consolidada: 140px;
}

/* cada tabela de composicao redefine --linha-fonte para si mesma, entao
   as regras de th/td mais abaixo (que leem essa variavel) ja pegam o
   valor certo sem precisar de uma regra de font-size por tabela */
.tabela-base {
  --linha-fonte: var(--linha-fonte-base);
}

.tabela-consolidada {
  --linha-fonte: var(--linha-fonte-consolidada);
}

.tabela-base :deep(.grupo-rotulo) {
  font-size: var(--grupo-rotulo-base);
}

.tabela-base :deep(.grupo-detalhe) {
  font-size: var(--grupo-detalhe-base);
}

.tabela-consolidada :deep(.grupo-rotulo) {
  font-size: var(--grupo-rotulo-consolidada);
}

.tabela-consolidada :deep(.grupo-detalhe) {
  font-size: var(--grupo-detalhe-consolidada);
}

.tabela-base :deep(.col-equipe),
.tabela-base :deep(.celula-grupo) {
  width: var(--largura-equipe-base);
}

.tabela-base :deep(.col-funcao),
.tabela-base :deep(.celula-funcao) {
  width: var(--largura-funcao-base);
}

.tabela-consolidada :deep(.col-equipe),
.tabela-consolidada :deep(.celula-grupo) {
  width: var(--largura-equipe-consolidada);
}

.tabela-consolidada :deep(.col-funcao),
.tabela-consolidada :deep(.celula-funcao) {
  width: var(--largura-funcao-consolidada);
}

/* o Quasar fixa altura na propria <tr> (nao so padding da celula) —
   sem isso, baixar o padding sozinho nao encolhe a linha de verdade */
.tabela-resumo :deep(tr) {
  height: auto;
}

/* cabecalho: padrao normal, igual nas duas tabelas (ver
   .resumo-page .q-table th, mais abaixo) */
.tabela-resumo :deep(th) {
  padding: var(--cabecalho-padding) 10px;
  line-height: var(--cabecalho-altura);
  font-size: var(--linha-fonte);
}

/* corpo: o Quasar fixa height:48px na <td> do tbody — e ISSO, nao o
   padding, que segurava a altura das linhas dentro do card */
.tabela-resumo :deep(tbody td) {
  height: auto;
  padding: var(--linha-padding) 10px;
  line-height: var(--linha-altura);
  font-size: var(--linha-fonte);
}

.tabela-resumo :deep(tbody td) {
  border-color: var(--linha);
}

.tabela-resumo :deep(tr.inicio-grupo td) {
  border-top: 1px solid var(--linha-forte);
}

.resumo-page :deep(tr.linha-total-indicador td) {
  border-top: 2px solid var(--linha-forte);
  background: var(--superficie-2);
  font-weight: 700;
}

.cabecalho-indicador .text-h6 {
  line-height: 1.2;
}

.tabela-resumo :deep(tr.linha-total-composicao td) {
  border-top: 2px solid var(--linha-forte);
  background: var(--superficie-2);
  font-weight: 700;
}

.tabela-resumo :deep(tbody tr:hover) {
  background: var(--superficie-2);
}

.tabela-resumo :deep(tbody td) {
  font-variant-numeric: tabular-nums;
}

.marcador-diferenca {
  display: inline-block;
  min-width: 34px;
  padding: 1px 9px;
  border-radius: 10px;
  font-weight: 600;
}

.marcador-diferenca.marcador-clicavel {
  cursor: pointer;
}

.marcador-diferenca.marcador-clicavel:hover {
  filter: brightness(0.95);
  text-decoration: underline;
}

.marcador-diferenca.negativa {
  color: var(--negativo);
  background: var(--negativo-fundo);
}

.marcador-diferenca.positiva {
  color: var(--positivo);
  background: var(--positivo-fundo);
}

/* zero = sem diferença: só o número apagado, sem pílula — a cor fica
   para o que pede atenção (falta ou sobra) */
.marcador-diferenca.neutra {
  color: var(--tinta-fraca);
  background: transparent;
  font-weight: 500;
}

/* cabeçalho nas cores da CGB (degradê vinho na LINHA, células
   transparentes para o degradê não se repetir coluna a coluna), com rótulo
   pequeno em caixa alta — segura a cor da tela agora que os chips são suaves */
.resumo-page :deep(.q-table thead tr) {
  background: var(--gradiente-marca) !important;
}

.resumo-page :deep(.q-table thead th) {
  background: transparent !important;
  color: #fff !important;
  font-weight: 600;
  font-size: 11px !important;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  text-align: center !important;
  border-bottom: 0 !important;
}

.resumo-page :deep(.q-table thead th.text-left) {
  text-align: left !important;
}

.resumo-page {
  font-size: 95%;
}

.resumo-page :deep(.q-card__section) {
  padding: 12px;
}

/* mesmo padrao da .tabela-resumo (composicao por base e consolidada),
   acima: cabecalho normal, corpo apertado */
.resumo-page :deep(.q-table th) {
  padding: var(--cabecalho-padding) 10px;
  line-height: var(--cabecalho-altura);
  font-size: var(--linha-fonte);
}

.resumo-page :deep(.q-table tbody td) {
  height: auto;
  padding: var(--linha-padding) 10px;
  line-height: var(--linha-altura);
  font-size: var(--linha-fonte);
}

/* nesta tabela o nome da funcao e um q-btn, que tem altura minima
   propria e ignora o padding da celula */
.resumo-page :deep(.q-table .q-btn) {
  min-height: 0;
  padding: 0 4px;
  font-size: var(--linha-fonte);
}

.resumo-page :deep(.q-table .q-btn__content) {
  line-height: var(--linha-altura);
}

.resumo-lateral :deep(.q-table th),
.resumo-lateral :deep(.q-table td) {
  padding: 2px 3px !important;
  line-height: 1.10 !important;
}

/* Total geral: cards mais compactos, sem perder legibilidade */
.card-total-compacto > :deep(.q-card__section) {
  padding: 10px;
}

.indicador-compacto :deep(.q-card__section) {
  padding: 6px 8px;
}

.indicador-compacto :deep(.text-h6) {
  font-size: 1.05rem;
}

/* transicao entre a visao de indicadores e a tabela-resumo */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

@media (prefers-reduced-motion: reduce) {
  .fade-enter-active,
  .fade-leave-active {
    transition: none;
  }
}

.resumo-page :deep(.text-h5) {
  font-size: 1.425rem;
}

.resumo-page :deep(.text-h6) {
  font-size: 1.1875rem;
}

.resumo-page :deep(.text-subtitle2) {
  font-size: 0.83125rem;
}

.resumo-composicao,
.resumo-lateral {
  flex: 0 0 100%;
  max-width: 100%;
}

/* meio a meio: com 60/40 a tabela de cada base sobrava espaço vazio entre
   as colunas e a Composição (à direita) ficava espremida */
@media (min-width: 1024px) {
  .resumo-composicao {
    flex-basis: 50%;
    max-width: 50%;
  }

  .resumo-lateral {
    flex-basis: 50%;
    max-width: 50%;
  }
}

.tabela-equipe :deep(.q-table th),
.tabela-equipe :deep(.q-table td) {
  padding: 3px 5px;
  line-height: 1.10;
}

.detalhes-disponiveis {
  width: 95vw;
  max-width: 1200px;
}

.tabela-alocados {
  width: 76vw;
  max-width: 960px;
}

.tabela-nao-alocados {
  width: 76vw;
  max-width: 960px;
}

.tabela-exportavel,
.tabela-necessidades,
.tabela-nao-alocados {
  font-size: 90%;
  user-select: text;
}

.tabela-exportavel :deep(th),
.tabela-exportavel :deep(td),
.tabela-necessidades :deep(th),
.tabela-necessidades :deep(td) {
  font-size: 11.9px !important;
  line-height: 1.1 !important;
  padding: 1px 3px !important;
  text-align: center !important;
}

.tabela-nao-alocados :deep(th),
.tabela-nao-alocados :deep(td) {
  font-size: 11.9px !important;
  line-height: 1.1 !important;
  padding: 1px 3px !important;
  text-align: center !important;
}

.tabela-exportavel :deep(table),
.tabela-necessidades :deep(table),
.tabela-nao-alocados :deep(table) {
  white-space: nowrap;
}

.tabela-necessidades {
  width: 53.2vw;
  max-width: 672px;
}

@media (max-width: 600px) {
  .tabela-alocados,
  .tabela-necessidades,
  .tabela-nao-alocados {
    width: 95vw;
  }
}

.tabela-necessidades :deep(th:nth-child(1)),
.tabela-necessidades :deep(td:nth-child(1)) {
  width: 20%;
}

.tabela-necessidades :deep(th:nth-child(2)),
.tabela-necessidades :deep(td:nth-child(2)) {
  width: 30%;
}

.tabela-necessidades :deep(th:nth-child(3)),
.tabela-necessidades :deep(td:nth-child(3)) {
  width: 35%;
}

.tabela-necessidades :deep(th:nth-child(4)),
.tabela-necessidades :deep(td:nth-child(4)) {
  width: 15%;
}
.componentes-equipe {
  background: rgba(128, 128, 128, 0.08);
}
.componentes-equipe :deep(th) {
  background: transparent;
  color: inherit;
  font-weight: 700;
  font-size: 11px;
}
.componentes-equipe :deep(th),
.componentes-equipe :deep(td) {
  padding: 4px 8px;
}
</style>
