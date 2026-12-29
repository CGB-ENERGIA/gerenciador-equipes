<template>
  <q-layout view="hHh Lpr lFf">
    <CabecalhoApp titulo="Ponto Diário" :carregando="carregando" @atualizar="atualizar" />

    <q-page-container>
      <q-page class="q-pa-md">
        <q-card class="cartao-painel barra-fixa q-mb-md q-pa-sm">
          <div class="row items-center q-gutter-sm">
            <q-btn-toggle
              v-model="painel"
              no-caps
              unelevated
              rounded
              class="abas-pill"
              toggle-color="primary"
              :options="[
                { label: 'Dia', value: 'dia' },
                { label: dados.calendario ? `Calendário (${nCalAlerta})` : 'Calendário', value: 'calendario' },
                ...(podeMarcar ? [{ label: 'Folgas marcadas', value: 'folgas' }] : []),
                { label: `Sugestões (${dados.diaPronto ? comSugestao.length : '…'})`, value: 'sugestoes' }
              ]"
            />
            <q-space />
            <template v-if="painel === 'calendario'">
              <q-input
                :model-value="inicioDoPeriodo"
                dense
                outlined
                type="date"
                stack-label
                label="A partir de"
                style="width: 128px"
                @update:model-value="v => v && mudarInicio(v)"
              />
              <q-input
                :model-value="fimDoPeriodo"
                dense
                outlined
                type="date"
                stack-label
                label="Até"
                title="Último dia do calendário. Pode ser um dia sem batidas"
                style="width: 128px"
                :min="inicioDoPeriodo || undefined"
                :disable="!inicioDoPeriodo"
                @update:model-value="v => v && mudarFim(v)"
              />
              <q-btn-toggle
                v-model="qtdDias"
                no-caps
                unelevated
                rounded
                dense
                class="abas-pill"
                toggle-color="primary"
                :options="[{ label: '15 dias', value: 15 }, { label: '31 dias', value: 31 }, { label: '45 dias', value: 45 }]"
              />
            </template>
            <template v-else-if="painel === 'folgas'">
              <q-btn flat round dense icon="chevron_left" aria-label="Mês anterior" :disable="mesFolgas <= (dados.de || '').slice(0, 7)" @click="moverMes(-1)" />
              <b>{{ mesFolgas.split('-').reverse().join('/') }}</b>
              <q-btn flat round dense icon="chevron_right" aria-label="Próximo mês" :disable="mesFolgas >= (dados.ate || '').slice(0, 7)" @click="moverMes(1)" />
            </template>
            <template v-else>
            <q-btn flat round dense icon="chevron_left" aria-label="Dia anterior" :disable="!podeVoltar" @click="mover(-1)" />
            <q-input
              :model-value="dados.dia"
              dense
              outlined
              type="date"
              stack-label
              label="Dia"
              style="width: 160px"
              :min="dados.de || undefined"
              :max="dados.ate || undefined"
              @update:model-value="v => v && carregarDia(v)"
            />
            <q-btn flat round dense icon="chevron_right" aria-label="Próximo dia" :disable="!podeAvancar" @click="mover(1)" />
            </template>
            <q-btn
              no-caps
              unelevated
              icon="tune"
              :color="nFiltros ? 'primary' : undefined"
              :class="{ 'filtros__botao': !nFiltros }"
              :label="nFiltros ? `Filtros (${nFiltros})` : 'Filtros'"
              :title="filtrosPorExtenso || 'Buscar por chapa ou nome, base, supervisor, equipe…'"
              :aria-expanded="verFiltros"
              aria-controls="linha-filtros"
              @click="verFiltros = !verFiltros"
            />
            <q-btn v-if="nFiltros" flat round dense icon="filter_alt_off" title="Limpar os filtros" aria-label="Limpar os filtros" @click="limparFiltros" />
          </div>
          <div v-if="verFiltros" id="linha-filtros" class="filtros q-mt-sm">
            <q-input v-model="busca" class="filtros__busca" dense outlined clearable debounce="250" label="Buscar por chapa ou nome" />
            <FiltroMultiplo v-for="f in FILTROS" :key="f.campo" v-model="filtros[f.campo]" :rotulo="f.rotulo" :opcoes="opcoes[f.campo]" />
          </div>
        </q-card>

        <q-banner v-if="erro" dense rounded class="bg-red-2 text-red-10 q-mb-sm">{{ erro }}</q-banner>
        <q-banner v-if="dados.dia === null && !carregando && !erro" dense rounded class="bg-orange-2 text-orange-10 q-mb-sm">
          Ainda não há batidas carregadas. A carga é feita na aba Horas Extras.
        </q-banner>
        <q-banner v-if="dados.simulado" dense rounded class="simulado q-mb-sm">
          <template #avatar><q-icon name="science" /></template>
          <b>Batidas simuladas para teste.</b> Cada pessoa segue um cenário (atraso, jornada longa, interjornada, plantão de 16h…).
          Nada disto vem do banco de ponto.
          <span v-if="dados.dia === dados.ate" class="q-ml-sm">
            Conferência dos alertas: <b>{{ conferem }} de {{ comCenario }}</b> cenários batem com o esperado.
          </span>
        </q-banner>

        <div v-if="painel === 'calendario' ? !dados.calendario && carregandoCal : !dados.diaPronto && carregandoDia" class="row items-center q-gutter-sm q-pa-md" role="status">
          <q-spinner color="primary" size="24px" />
          <span>{{ painel === 'calendario' ? 'Carregando o calendário…' : 'Carregando o dia…' }}</span>
        </div>

        <template v-else-if="painel === 'dia'">
          <div class="cartoes q-mb-md">
            <button type="button" class="indicador" :class="{ ativo: !soAlerta && !codigo }" style="--cor: #711424" @click="soAlerta = false; codigo = ''">
              <span class="indicador__rotulo">Com batidas no dia</span>
              <span class="indicador__numero">{{ nBatidas }}</span>
              <span class="indicador__nota">{{ dataBR(dados.dia) }}</span>
              <q-icon name="groups" class="indicador__icone" aria-hidden="true" />
            </button>
            <button type="button" class="indicador" :class="{ ativo: soAlerta && !codigo }" style="--cor: #b7791f" @click="soAlerta = !soAlerta; codigo = ''">
              <span class="indicador__rotulo">Precisam de ação</span>
              <span class="indicador__numero">{{ nAlerta }}</span>
              <span class="indicador__nota">{{ filtradas.length ? Math.round((100 * totalComAlerta) / filtradas.length) : 0 }}% do dia</span>
              <q-icon :name="soAlerta && !codigo ? 'close' : 'arrow_forward'" class="indicador__seta" aria-hidden="true" />
            </button>
            <button type="button" class="indicador" :class="{ ativo: codigo === 'graves' }" style="--cor: #b3261e" @click="codigo = codigo === 'graves' ? '' : 'graves'; soAlerta = false">
              <span class="indicador__rotulo">Alertas graves (CLT)</span>
              <span class="indicador__numero">{{ nGraves }}</span>
              <span class="indicador__nota">jornada, intervalo, descanso</span>
              <q-icon :name="codigo === 'graves' ? 'close' : 'arrow_forward'" class="indicador__seta" aria-hidden="true" />
            </button>
            <button type="button" class="indicador" style="--cor: #1f5f8b" @click="painel = 'sugestoes'">
              <span class="indicador__rotulo">Ajustes sugeridos</span>
              <span class="indicador__numero">{{ nSugestoes }}</span>
              <span class="indicador__nota">para os próximos dias</span>
              <q-icon name="arrow_forward" class="indicador__seta" aria-hidden="true" />
            </button>
          </div>

          <q-card class="cartao-painel q-px-md q-py-sm q-mb-md">
            <ChipsDeAlerta :codigos="codigosDoDia" :escolhido="codigo" :artigos="dados.artigos" :graves="GRAVES" titulo="Alertas do dia" @escolher="c => (codigo = c)" />
          </q-card>

          <section class="secao q-mb-lg">
            <div class="row items-center q-gutter-sm q-mb-xs">
              <button type="button" class="secao__titulo cartao-painel__titulo" :aria-expanded="!fechadas.espelho" aria-controls="secao-espelho" @click="alternarSecao('espelho')">
                <q-icon name="expand_more" size="24px" class="secao__seta" aria-hidden="true" />
                Espelho do dia
              </button>
              <q-chip v-if="codigo" removable color="primary" text-color="white" @remove="codigo = ''">
                {{ codigo === 'graves' ? 'Alertas graves' : dados.artigos?.[codigo] }}
              </q-chip>
              <q-toggle v-if="!fechadas.espelho" v-model="soAlerta" dense label="Só quem precisa de ação" />
              <div class="text-caption">{{ linhas.length }} pessoa(s)</div>
              <template v-if="podeMarcar && !fechadas.espelho">
                <q-space />
                <span v-if="!marcados.length" class="text-caption">Marque quem trabalhou na folga para escolher outro dia.</span>
                <q-btn unelevated no-caps color="primary" icon="event_available" :label="marcados.length ? `Marcar folga (${marcados.length})` : 'Marcar folga'" :disable="!marcados.length" @click="marcarFolga" />
              </template>
            </div>
            <q-slide-transition>
              <div v-show="!fechadas.espelho" id="secao-espelho">
              <q-table
                v-model:pagination="paginacao"
                v-model:selected="selecao"
                :selection="podeMarcar ? 'multiple' : 'none'"
                class="cartao-painel q-card tabela-ponto"
                flat
                dense
                row-key="chapa"
                :rows="linhas"
                :columns="colunas"
                :rows-per-page-options="[25, 50, 100, 0]"
                no-data-label="Ninguém com batidas neste dia e estes filtros."
                @row-click="(_, pessoa) => (aberta = pessoa)"
              >
                <template #body-cell-nome="{ row }">
                  <q-td class="celula-pessoa">
                    <div class="pessoa__nome">{{ row.nome }}</div>
                    <div class="pessoa__sub">{{ row.chapa }} · {{ row.funcao }}</div>
                  </q-td>
                </template>
                <template #body-cell-previsto="{ row }">
                  <q-td>
                    <span v-if="row.ausencia" class="turno turno--ausente"><q-icon name="beach_access" size="16px" aria-hidden="true" />{{ AUSENCIAS[row.ausencia] || row.ausencia }}</span>
                    <span v-else-if="turno(row.previsto)" class="turno" :class="turno(row.previsto).classe">
                      <q-icon :name="turno(row.previsto).icone" size="16px" aria-hidden="true" />
                      <b>{{ turno(row.previsto).faixa }}</b>
                      <span class="turno__nome">{{ turno(row.previsto).nome }}</span>
                    </span>
                    <span v-else class="text-caption">{{ semTurno(row.base_do_dia, row.origem_previsto === 'escala' && row.codigo_escala) }}</span>
                    <span v-if="row.sobreaviso && !row.ausencia" class="sobreaviso" title="Trabalha a jornada normal e fica de sobreaviso: pode ser acionado">Sobreaviso</span>
                  </q-td>
                </template>
                <template #body-cell-batidas="{ row }">
                  <q-td>
                    <div class="linha-tempo" :title="`Previsto ${faixaPrevista(row.previsto)}`" aria-hidden="true">
                      <span v-if="banda(row.previsto)" class="linha-tempo__previsto" :style="banda(row.previsto)" />
                      <span
                        v-for="(g, i) in segmentos(row.batidas)"
                        :key="i"
                        class="linha-tempo__trabalho"
                        :class="{ 'com-alerta': row.alertas.some(ehProblema), 'continua': g.continua }"
                        :style="{ left: g.de + '%', width: g.largura + '%' }"
                      />
                    </div>
                    <div class="batidas__horas">{{ batidas(row.batidas) }}</div>
                  </q-td>
                </template>
                <template #body-cell-saldo="{ row }">
                  <q-td :class="classeSaldo(row.saldo)">{{ duracao(row.saldo) }}</q-td>
                </template>
                <template #body-cell-alertas="{ row }">
                  <q-td>
                    <span
                      v-for="a in alertasEmOrdem(row.alertas)"
                      :key="a.codigo"
                      class="selo"
                      :class="[a.nivel, codigo && (doFiltro(a.codigo) ? 'destacado' : 'apagado')]"
                      :title="a.detalhe"
                    >{{ dados.artigos?.[a.codigo] || a.codigo }}</span>
                    <span v-if="!row.alertas.length" class="text-caption">—</span>
                  </q-td>
                </template>
                <template #body-cell-cenario="{ row }">
                  <q-td>
                    <div v-if="row.cenario" class="cenario" :class="{ ruim: !row.cenario.confere }" :title="`Esperado: ${row.cenario.esperado.join(', ') || 'nenhum'} | obtido: ${row.cenario.obtido.join(', ') || 'nenhum'}`">
                      <q-icon :name="row.cenario.confere ? 'check_circle' : 'error'" size="16px" />
                      {{ row.cenario.descricao }}
                    </div>
                  </q-td>
                </template>
              </q-table>
              </div>
            </q-slide-transition>
          </section>

          <section class="secao q-mb-md">
            <div class="row items-center q-gutter-sm q-mb-xs">
              <button type="button" class="secao__titulo cartao-painel__titulo" :aria-expanded="!fechadas.ranking" aria-controls="secao-ranking" @click="alternarSecao('ranking')">
                <q-icon name="expand_more" size="24px" class="secao__seta" aria-hidden="true" />
                Ranking dos motivos de alerta
              </button>
              <template v-if="!fechadas.ranking">
                <q-input
                  :model-value="rank.inicio"
                  dense
                  outlined
                  type="date"
                  stack-label
                  label="A partir de"
                  style="width: 160px"
                  :min="dados.de || undefined"
                  :max="dados.dia || undefined"
                  @update:model-value="v => v && mudarInicio(v)"
                />
                <div class="text-caption">até {{ dataBR(dados.dia) }}</div>
              </template>
            </div>
            <q-slide-transition>
              <div v-show="!fechadas.ranking" id="secao-ranking" :class="{ 'secao--atualizando': carregandoRank && rankFiltrado.length }" :aria-busy="carregandoRank">
                <div v-if="erroRank" class="text-negative" role="alert">{{ erroRank }} <q-btn flat dense no-caps label="Tentar de novo" @click="carregarRanking" /></div>
                <q-card v-else-if="!rankFiltrado.length" class="cartao-painel q-pa-md">
                  <div v-if="carregandoRank" class="row items-center q-gutter-sm" role="status"><q-spinner color="primary" size="20px" /><span>Somando o período…</span></div>
                  <div v-else class="text-caption">Nenhum alerta neste período com estes filtros.</div>
                </q-card>
                <PainelRanking
                  v-else
                  :pessoas="rankFiltrado"
                  :inicio="rank.inicio"
                  :fim="rank.fim"
                  :artigos="dados.artigos"
                  :graves="GRAVES"
                  :grupos="OFENSORES"
                  :filtros="filtros"
                  :codigos-do-dia="codigosDoDia.map(c => c.codigo)"
                  @ofensor="clicarOfensor"
                  @espelho="verMotivo"
                  @dia="abrirDiaDoGrafico"
                />
              </div>
            </q-slide-transition>
          </section>
        </template>

        <template v-else-if="painel === 'calendario'">
          <q-card class="cartao-painel q-px-md q-py-sm q-mb-md">
            <div class="row items-center q-gutter-sm">
              <div class="cartao-painel__titulo" style="flex: 1 1 260px; min-width: 0">Calendário de {{ dataBR(diasCal[0]) }} a {{ dataBR(diasCal[diasCal.length - 1]) }}</div>
              <q-toggle v-model="soAlertaCal" dense label="Só quem precisa de ação" />
              <q-btn flat dense no-caps label="Abrir todas" @click="abrirTodas" />
              <q-btn flat dense no-caps label="Recolher" @click="recolherTodas" />
            </div>
            <ChipsDeAlerta class="q-mt-xs" :codigos="codigosCal" :escolhido="codigoCal" :artigos="dados.artigos" :graves="GRAVES" titulo="Alertas do período" @escolher="c => (codigoCal = c)" />
          </q-card>

          <div v-if="!calFiltrado.length && !carregando" class="text-caption q-pa-md">
            Ninguém com escala ou batidas para estes filtros neste período. A escala é montada na tela Controle de Jornada.
          </div>
          <template v-else>
            <div class="grade-escala cartao-painel q-card">
              <table>
                <thead>
                  <tr>
                    <th class="grade__pessoa">Empregado</th>
                    <th class="grade__horario">Horário</th>
                    <th v-for="d in diasCal" :key="d" :class="{ sabado: diaSemana(d) === 6, domingo: diaSemana(d) === 0 }">
                      <span class="grade__sem">{{ semana(d) }}</span>
                      <span class="grade__dia">{{ d.slice(8) }}/{{ d.slice(5, 7) }}</span>
                    </th>
                    <th title="Dias com batida no período">Dias trab.</th>
                    <th title="De cada mês: folgas programadas na Escala / mínimo do mês, e quantas já tirou das que passaram">Folgas do mês</th>
                    <th>Situação</th>
                  </tr>
                </thead>
                <tbody>
                  <template v-for="l in linhasCal" :key="l.id">
                    <tr v-if="l.grupo" class="grade__grupo" @click="alternar(l.id)">
                      <td class="grade__pessoa" colspan="2">
                        <b>{{ l.aberto ? '▾' : '▸' }} {{ l.id }}</b>
                        <small>{{ l.n }} pessoa(s){{ l.comAlerta ? ` · ${l.comAlerta} ${l.comAlerta > 1 ? 'precisam' : 'precisa'} de ação` : '' }}</small>
                      </td>
                      <td :colspan="diasCal.length + 3" />
                    </tr>
                    <tr v-else>
                      <td class="grade__pessoa" @click="abrirPessoa(l.p.chapa)">
                        <div class="pessoa__nome"><span class="grade__mat">{{ l.p.chapa }}</span> {{ l.p.nome }}</div>
                        <div class="pessoa__sub">{{ l.p.funcao }}</div>
                      </td>
                      <td class="grade__horario">{{ l.horario }}</td>
                      <td v-for="d in l.p.dias" :key="d.data">
                        <button
                          type="button"
                          class="cel"
                          :class="classeCelula(d, l)"
                          :title="tituloDaCelula(d, true)"
                          @click="abrirCelula(l.p.chapa, d.data)"
                        >
                          <template v-if="d.batidas.length">
                            <b>{{ hm(d.batidas[0]) }}</b>
                            <i>{{ d.batidas.length > 1 ? hm(d.batidas[d.batidas.length - 1]) : '?' }}</i>
                          </template>
                          <template v-else-if="d.turno && d.hb && d.s[0]">
                            <b>{{ hm(d.s[0]) }}</b>
                            <i>{{ hm(d.s[3] || d.s[1]) }}</i>
                          </template>
                          <template v-else>{{ d.sobreaviso ? 'ST' : d.cod }}</template>
                        </button>
                      </td>
                      <td class="grade__num">{{ l.trabalhados }}</td>
                      <td class="grade__folgas">
                        <div v-for="m in l.meses" :key="m.mes" :title="m.titulo">
                          {{ m.mes }} <b :class="`folgas--${m.situacao}`">{{ m.programadas }}/{{ m.minimo }}</b>
                          <small v-if="m.ateAData" :class="{ 'saldo--menos': m.semReposicao }">tirou {{ m.tiradas }} de {{ m.ateAData }}</small>
                        </div>
                        <template v-if="!l.meses.length">—</template>
                      </td>
                      <td class="grade__situacao">
                        <span v-if="l.nAlertas" class="selo" :class="l.grave ? 'grave' : 'atencao'" :title="l.motivos">{{ l.nFiltrados ? `${l.nFiltrados} de ${l.nAlertas}` : l.nAlertas }} alerta(s)</span>
                        <span v-else-if="l.motivos" class="text-caption" :title="l.motivos">Só informativo</span>
                        <span v-else class="grade__ok">Conforme</span>
                      </td>
                    </tr>
                  </template>
                </tbody>
              </table>
            </div>
            <div v-if="ocultas" class="text-center q-mt-sm">
              <q-btn flat no-caps :label="`Mostrar mais (${ocultas} pessoa(s))`" @click="vezesMais++" />
            </div>
            <div class="text-caption q-mt-sm">
              Dia com ponto carregado mostra a primeira e a última batida; sem ponto, o código da Escala. Clique num dia para ver o
              período da pessoa por semana{{ podeMarcar ? ' e, se ela trabalhou na folga, marcar outro dia' : '' }}.
            </div>
            <div class="legenda text-caption q-mt-xs">
              <span v-for="(nome, cod) in LEGENDA" :key="cod" class="legenda__item"><i class="cel" :class="`c-${cod}`">{{ cod }}</i>{{ nome }}</span>
              <span class="legenda__item"><i class="cel cel--batida"><b>07:00</b><i>17:00</i></i>Batidas do dia</span>
              <span class="legenda__item"><i class="cel cel--batida cel--na-folga"><b>07:00</b><i>17:00</i></i>Trabalhou na folga ou no feriado{{ podeMarcar ? ': clique para marcar outro dia' : '' }}</span>
              <span class="legenda__item"><i class="cel cel--alerta" />Precisa de ação</span>
              <span class="legenda__item"><i class="cel cel--grave" />Alerta grave (CLT)</span>
            </div>
          </template>
        </template>

        <template v-else-if="painel === 'folgas' && mesFolgas">
          <MarcarFolga v-if="aMarcar" ref="marcacao" :key="aMarcar.vez" class="q-mb-md" :dia="aMarcar.dia" :chapas="aMarcar.chapas" @mudou="atualizar" @fechar="aMarcar = null" />
          <FolgasMarcadas :key="versaoFolgas" :mes="mesFolgas" :filtrar="comFiltros" :filtros="filtrosPorExtenso" @mudou="folgaExcluida" />
        </template>

        <template v-else>
          <div class="text-caption q-mb-sm">
            Propostas para os dias seguintes a {{ dataBR(dados.dia) }}, para ninguém passar do limite da CLT. Quem aprova é o
            supervisor, que ajusta na Escala do mês.
          </div>
          <q-table
            class="cartao-painel q-card tabela-ponto"
            flat
            dense
            row-key="chapa"
            :rows="comSugestao"
            :columns="COLUNAS_SUGESTAO"
            :rows-per-page-options="[25, 50, 100, 0]"
            no-data-label="Nenhuma sugestão para estes filtros."
            @row-click="(_, pessoa) => (aberta = pessoa)"
          >
            <template #body-cell-nome="{ row }">
              <q-td class="celula-pessoa">
                <div class="pessoa__nome">{{ row.nome }}</div>
                <div class="pessoa__sub">{{ row.chapa }} · {{ row.funcao }}</div>
              </q-td>
            </template>
          </q-table>
        </template>
      </q-page>
    </q-page-container>

    <q-dialog :model-value="aberta !== null" @update:model-value="aberta = null" @show="mostrarDiaAberto">
      <!-- a caixa cresce até caber o texto dos alertas; passando de 1500px (ou da tela) a tabela ganha barra de rolagem -->
      <q-card v-if="aberta" :style="porSemana ? 'width: min(1240px, 96vw); max-width: 96vw' : 'width: max-content; min-width: min(1080px, 96vw); max-width: min(1500px, 96vw)'">
        <q-card-section class="row items-center q-pb-sm">
          <div>
            <div class="text-h6">{{ aberta.nome }}</div>
            <div class="text-caption">{{ aberta.chapa }} · {{ aberta.funcao }} · {{ aberta.supervisor }}</div>
          </div>
          <q-space />
          <q-btn v-close-popup flat round dense icon="close" aria-label="Fechar" />
        </q-card-section>
        <q-card-section v-if="aberta.cenario" class="q-pt-none">
          <div class="cenario cenario--bloco" :class="{ ruim: !aberta.cenario.confere }">
            <q-icon :name="aberta.cenario.confere ? 'check_circle' : 'error'" size="18px" />
            <div>
              <b>Cenário simulado: {{ aberta.cenario.descricao }}</b>
              <div class="text-caption">
                Esperado: {{ aberta.cenario.esperado.join(', ') || 'nenhum alerta' }} · obtido: {{ aberta.cenario.obtido.join(', ') || 'nenhum alerta' }}
                <template v-if="aberta.cenario.sugestao.length || aberta.cenario.sugestao_obtida.length">
                  · sugestão esperada: {{ aberta.cenario.sugestao.join(', ') || 'nenhuma' }}, obtida: {{ aberta.cenario.sugestao_obtida.join(', ') || 'nenhuma' }}
                </template>
              </div>
            </div>
          </div>
        </q-card-section>
        <q-card-section v-if="aberta.periodo" class="q-pt-none row items-center q-gutter-md">
          <q-btn-toggle v-model="visaoCaixa" no-caps unelevated rounded dense class="abas-pill" toggle-color="primary" aria-label="Como ver o período" :options="[{ label: 'Por semana', value: 'semanas' }, { label: 'Tabela', value: 'tabela' }]" />
          <div class="caixa-totais">
            <span>Previsto <b>{{ duracao(totaisHistorico.previsto) }}</b></span>
            <span>Trabalhado <b>{{ duracao(totaisHistorico.trabalhado) }}</b></span>
            <span>Saldo <b :class="classeSaldo(totaisHistorico.trabalhado - totaisHistorico.previsto)">{{ duracao(totaisHistorico.trabalhado - totaisHistorico.previsto) }}</b></span>
            <span v-for="m in aberta.meses" :key="m.mes" :title="m.titulo">Folgas de {{ m.mes }} <b :class="`folgas--${m.situacao}`">{{ m.programadas }}/{{ m.minimo }}</b></span>
          </div>
        </q-card-section>
        <q-card-section v-if="porSemana" class="q-pt-none">
          <PontoSemanas :dias="aberta.dias" :selecionado="aberta.diaAberto" :ultimo="ultimoPonto" :artigos="dados.artigos" @escolher="d => abrirCelula(aberta.chapa, d)">
            <FolgaPeloCalendario v-if="mostraFolga" :key="`${aberta.chapa}|${aberta.diaAberto}`" :chapa="aberta.chapa" :trabalhadas="aberta.trabalhadas" :clicado="aberta.diaDaFolga" @mudou="folgaPeloCalendario" />
            <section v-if="aberta.sugestoes.length">
              <b>Sugestões de ajuste</b>
              <div v-for="s in aberta.sugestoes" :key="s.tipo" class="q-mt-xs"><b>{{ s.texto }}</b><div class="text-caption">{{ s.motivo }}</div></div>
            </section>
            <div v-else-if="aberta.completando" class="row items-center q-gutter-sm text-caption" role="status"><q-spinner color="primary" size="16px" /><span>Buscando as sugestões do dia…</span></div>
          </PontoSemanas>
        </q-card-section>
        <template v-else>
        <q-card-section v-if="mostraFolga" class="q-pt-none">
          <FolgaPeloCalendario :key="`${aberta.chapa}|${aberta.diaAberto}`" :chapa="aberta.chapa" :trabalhadas="aberta.trabalhadas" :clicado="aberta.diaDaFolga" @mudou="folgaPeloCalendario" />
        </q-card-section>
        <q-card-section v-if="!dados.calendario && carregandoCal" class="q-pt-none row items-center q-gutter-sm" role="status">
          <q-spinner color="primary" size="18px" />
          <span class="text-caption">Buscando os próximos dias na escala…</span>
        </q-card-section>
        <q-card-section v-if="proximos.length" class="q-pt-none">
          <div class="text-subtitle2">Próximos dias na escala</div>
          <div class="proximos">
            <span
              v-for="d in proximos"
              :key="d.data"
              class="grade__celula"
              :class="[celulaEscala(d).classe, { 'grade__celula--alerta': d.alertas.some(ehProblema), 'grade__celula--grave': d.alertas.some(a => a.nivel === 'grave') }]"
              :title="tituloDaCelula(d)"
            >
              <small>{{ semana(d.data) }} {{ d.data.slice(8) }}</small>
              {{ celulaEscala(d).texto }}
            </span>
          </div>
        </q-card-section>
        <q-card-section v-if="aberta.amanha" class="q-pt-none">
          <div class="text-subtitle2">Amanhã na escala</div>
          <span v-if="turno(aberta.amanha)" class="turno" :class="turno(aberta.amanha).classe">
            <q-icon :name="turno(aberta.amanha).icone" size="16px" aria-hidden="true" />
            <b>{{ turno(aberta.amanha).faixa }}</b>
            <span class="turno__nome">{{ turno(aberta.amanha).nome }}</span>
          </span>
          <span v-else class="text-caption">Folga</span>
        </q-card-section>
        <q-card-section v-if="aberta.sugestoes.length" class="q-pt-none">
          <div class="text-subtitle2">Sugestões de ajuste</div>
          <div v-for="s in aberta.sugestoes" :key="s.tipo" class="sugestao">
            <b>{{ s.texto }}</b>
            <div class="text-caption">{{ s.motivo }}</div>
          </div>
        </q-card-section>
        <q-card-section class="q-pt-none">
          <div class="text-subtitle2">{{ aberta.periodo ? `Batidas de ${dataBR(aberta.periodo[0])} a ${dataBR(aberta.periodo[1])}` : 'Últimos dias' }}</div>
          <div class="historico-rolavel">
          <q-markup-table flat dense>
            <thead>
              <tr><th class="text-left">Dia</th><th class="text-left">Turno previsto</th><th class="text-left">Batidas</th><th class="text-right">Previsto</th><th class="text-right">Trabalhado</th><th class="text-left">Alertas</th></tr>
            </thead>
            <tbody>
              <tr v-for="h in aberta.historico" :key="h.data" :class="{ destaque: h.data === (aberta.diaAberto || dados.dia) }">
                <td>{{ dataBR(h.data) }}</td>
                <td>
                  <span v-if="turno(h.previsto)" class="turno turno--mini" :class="turno(h.previsto).classe">{{ turno(h.previsto).faixa }} {{ turno(h.previsto).nome }}</span>
                  <span v-else class="text-caption">{{ semTurno(h.hb, h.cod) }}</span>
                </td>
                <td>{{ batidas(h.batidas) }}</td>
                <td class="text-right">{{ h.hb ? duracao(h.hb) : '—' }}</td>
                <td class="text-right">{{ h.batidas?.length ? duracao(h.ht) : '—' }}</td>
                <td class="alertas-completos">{{ h.alertas.map(c => dados.artigos?.[c] || c).join('; ') || '—' }}</td>
              </tr>
              <tr v-if="!aberta.historico.length"><td colspan="6" class="text-caption">Ainda não há batidas carregadas neste período.</td></tr>
            </tbody>
            <tfoot v-if="aberta.historico.length">
              <tr class="totais">
                <td colspan="3">Total no período</td>
                <td class="text-right">{{ duracao(totaisHistorico.previsto) }}</td>
                <td class="text-right">{{ duracao(totaisHistorico.trabalhado) }}</td>
                <td>
                  <span :class="totaisHistorico.trabalhado - totaisHistorico.previsto < 0 ? 'text-negative' : 'text-positive'">
                    Saldo {{ totaisHistorico.trabalhado - totaisHistorico.previsto > 0 ? '+' : '' }}{{ duracao(totaisHistorico.trabalhado - totaisHistorico.previsto) }}
                  </span>
                </td>
              </tr>
            </tfoot>
          </q-markup-table>
          </div>
        </q-card-section>
        </template>
      </q-card>
    </q-dialog>
  </q-layout>
</template>

<script setup>
import { semAcento } from '../utils/texto'
import { abrirCalendario, emPartes, juntarPartes, quantosDias, somarDias } from '../utils/ponto/calendario'
import { DIAS_DE_FOLGA, CODIGOS_DE_FOLGA, ehProblema, folgasTrabalhadas, resumoDoMes, trabalhouNaFolga } from '../utils/ponto/folga'
import { computed, nextTick, onMounted, onBeforeUnmount, reactive, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CabecalhoApp from '../components/CabecalhoApp.vue'
import ChipsDeAlerta from '../components/ponto/ChipsDeAlerta.vue'
import FolgaPeloCalendario from '../components/ponto/FolgaPeloCalendario.vue'
import FolgasMarcadas from '../components/ponto/FolgasMarcadas.vue'
import MarcarFolga from '../components/ponto/MarcarFolga.vue'
import PontoSemanas from '../components/ponto/PontoSemanas.vue'
import PainelRanking from '../components/ponto/PainelRanking.vue'
import FiltroMultiplo from '../components/folgas/FiltroMultiplo.vue'
import { PODE_EDITAR_ESCALA, PODE_VER_JORNADA, useSessao } from '../composables/useSessao'

definePage({ meta: { permissao: PODE_VER_JORNADA } })

const route = useRoute()
const router = useRouter()
const { marcarSessaoExpirada, temPermissao } = useSessao()

const GRAVES = new Set(['jornada_longa', 'sem_intervalo', 'interjornada', 'dias_seguidos'])
const FILTROS = [
  { campo: 'base', rotulo: 'Base' },
  { campo: 'setor', rotulo: 'Setor' },
  { campo: 'gerente', rotulo: 'Gerente' },
  { campo: 'coordenador', rotulo: 'Coordenador / responsável' },
  { campo: 'supervisor', rotulo: 'Supervisor' },
  { campo: 'funcao', rotulo: 'Função' },
  { campo: 'tipo_equipe', rotulo: 'Tipo de equipe' },
  { campo: 'equipe', rotulo: 'Equipe' }
]
// por quem o ranking mostra os principais ofensores de cada motivo
const OFENSORES = [
  ...['base', 'coordenador', 'supervisor', 'funcao', 'tipo_equipe'].map(c => FILTROS.find(f => f.campo === c)),
  { campo: 'chapa', rotulo: 'Colaborador' }
]

const dataBR = iso => (iso ? iso.split('-').reverse().join('/') : '—')
const totaisHistorico = computed(() => {
  const h = aberta.value?.historico || []
  return {
    previsto: h.reduce((t, x) => t + (x.hb || 0), 0),
    trabalhado: h.reduce((t, x) => t + (x.batidas?.length ? x.ht || 0 : 0), 0),
  }
})
const hhmm = m => {
  const dia = m >= 1440 ? ' (+1)' : ''
  const v = m % 1440
  return `${String(Math.floor(v / 60)).padStart(2, '0')}:${String(v % 60).padStart(2, '0')}${dia}`
}
const duracao = m => (m === null || m === undefined ? '—' : `${m < 0 ? '-' : ''}${Math.floor(Math.abs(m) / 60)}h${String(Math.abs(m) % 60).padStart(2, '0')}`)
const batidas = lista => (lista.length ? lista.map(hhmm).join(' · ') : '—')
const hm = m => {
  const v = m % 1440
  return `${String(Math.floor(v / 60)).padStart(2, '0')}:${String(v % 60).padStart(2, '0')}`
}
const previsto = s => {
  if (s[0] && s[3]) return `${hm(s[0])}–${hm(s[3])}`
  return [s[0] && s[1] ? `${hm(s[0])}–${hm(s[1])}` : '', s[2] && s[3] ? `${hm(s[2])}–${hm(s[3])}` : ''].filter(Boolean).join(' · ') || '—'
}
const faixaPrevista = s => previsto(s)

// O turno da escala, em palavras: 07:00 ~ 15:00 Manhã. Entrada ao meio-dia ou depois é Tarde;
// a partir das 18h, ou saída depois da meia-noite, é Noite.
const AUSENCIAS = { FER: 'Férias', FOL: 'Folga', AFA: 'Afastado', ATE: 'Atestado' }
const TURNOS = {
  manha: { nome: 'Manhã', icone: 'wb_sunny', classe: 'turno--manha' },
  tarde: { nome: 'Tarde', icone: 'wb_twilight', classe: 'turno--tarde' },
  noite: { nome: 'Noite', icone: 'bedtime', classe: 'turno--noite' }
}
function turno(s) {
  if (!s || !s[0]) return null
  const fim = s[3] || s[1] || 0
  const tipo = s[0] >= 1080 || fim > 1440 ? 'noite' : s[0] >= 720 ? 'tarde' : 'manha'
  return { ...TURNOS[tipo], faixa: fim ? `${hm(s[0])} ~ ${hm(fim)}${fim > 1440 ? ' (+1)' : ''}` : hm(s[0]) }
}

// Dia sem turno: só é folga quando a jornada do dia é zero. Sem horário mas com jornada, falta o horário no previsto.
const semTurno = (base, cod) => (cod && cod !== 'T' && CODIGOS[cod]) || (base === 0 ? 'Folga' : 'Sem horário previsto')

// A linha do tempo da célula: 24h, o previsto em faixa clara e o trabalhado em barra cheia.
const pct = m => Math.min(100, Math.max(0, (m / 1440) * 100))
function banda(s) {
  if (!s || !s[0]) return null
  const fim = s[3] || s[1]
  if (!fim) return null
  return { left: `${pct(s[0])}%`, width: `${Math.max(pct(fim) - pct(s[0]), 1.5)}%` }
}
function segmentos(lista) {
  const saida = []
  for (let i = 0; i < lista.length; i += 2) {
    const de = lista[i]
    const ate = lista[i + 1] ?? null
    saida.push({ de: pct(de), largura: Math.max(pct(ate ?? de + 20) - pct(de), 1.2), continua: ate === null || ate > 1440 })
  }
  return saida
}
const classeSaldo = saldo => (saldo === null || saldo === undefined ? '' : saldo > 0 ? 'saldo--mais' : saldo < 0 ? 'saldo--menos' : '')

const coluna = (name, label, field, extra = {}) => ({ name, label, field, align: 'left', sortable: true, ...extra })
const COLUNAS = [
  coluna('nome', 'Colaborador', 'nome'),
  coluna('supervisor', 'Supervisor', 'supervisor'),
  coluna('previsto', 'Turno previsto', r => previsto(r.previsto), { sortable: true }),
  coluna('batidas', 'Batidas', r => batidas(r.batidas), { sortable: false }),
  coluna('trabalhado', 'Trabalhado', r => duracao(r.trabalhado), { sort: (_a, _b, x, y) => (x.trabalhado ?? -1) - (y.trabalhado ?? -1) }),
  coluna('saldo', 'Saldo', r => duracao(r.saldo), { sort: (_a, _b, x, y) => (x.saldo ?? -9999) - (y.saldo ?? -9999) }),
  coluna('alertas', 'Alertas', r => r.alertas.filter(ehProblema).length, { sortable: true })
]
const colunas = computed(() => (dados.value.simulado ? [...COLUNAS, coluna('cenario', 'Cenário (teste)', r => r.cenario?.descricao || '')] : COLUNAS))
const COLUNAS_SUGESTAO = [
  coluna('nome', 'Colaborador', 'nome'),
  coluna('supervisor', 'Supervisor', 'supervisor'),
  coluna('sugestao', 'Sugestão', r => r.sugestoes.map(s => s.texto).join('; ')),
  coluna('motivo', 'Motivo (CLT)', r => r.sugestoes.map(s => s.motivo).join(' '), { sortable: false })
]

const painel = ref('dia')
const busca = ref('')
const soAlerta = ref(false)
const codigo = ref('')
const filtros = reactive(Object.fromEntries(FILTROS.map(f => [f.campo, []])))
const verFiltros = ref(false) // a linha de filtros só aparece quando o botão Filtros abre
const aberta = ref(null)
const paginacao = ref({ rowsPerPage: 50, sortBy: 'alertas', descending: true })
const carregandoDia = ref(false)
const carregandoCal = ref(false)
const carregando = computed(() => carregandoDia.value || carregandoCal.value)
const erro = ref('')
// shallowRef: são dezenas de milhares de células, sempre trocadas por inteiro
const dados = shallowRef({ dia: null, de: null, ate: null, inicio: null, pessoas: [], resumo: {}, artigos: {}, calendario: null, diaPronto: false })
const soAlertaCal = ref(false)
const codigoCal = ref('')

const qtdDias = ref(31) // o período do calendário: os botões dão 15, 31 e 45, e a data "Até" dá qualquer outro
const MAIOR_PERIODO = 366
const inicio = ref('') // vazio: o servidor escolhe o dia 16 do período atual
// o que já foi carregado fica na memória da tela: voltar a um dia ou a um período é na hora.
// O botão de atualizar esvazia os dois.
const diasGuardados = new Map()
const calendariosGuardados = new Map()
const rankingsGuardados = new Map()
// a Escala mudou (folga excluída) ou pediram para atualizar: nada do que está guardado vale
function guardadosVazios() {
  diasGuardados.clear()
  calendariosGuardados.clear()
  rankingsGuardados.clear()
}
function esvaziar() {
  guardadosVazios()
  dados.value = { ...dados.value, calendario: null }
  carregarDia(dados.value.dia)
}
function atualizar() {
  esvaziar()
  versaoFolgas.value++
  if (rankingVisivel.value) carregarRanking()
  if (painel.value === 'calendario') carregarCalendario()
}
async function pedir(so, extras) {
  const consulta = new URLSearchParams({ so, enxuto: '1', ...extras })
  const resposta = await fetch(`/api/ponto-diario?${consulta}`)
  if (resposta.status === 401) {
    marcarSessaoExpirada()
    router.replace({ path: '/login', query: { destino: route.fullPath } })
  }
  const corpo = await resposta.json().catch(() => null)
  if (!resposta.ok) throw new Error(corpo?.erro || corpo?.error || `O servidor respondeu com erro ${resposta.status}.`)
  return corpo
}

// A tela abre no Dia e pede só o dia. O calendário é bem maior e só é pedido quando alguém precisa
// dele: ao abrir a aba Calendário ou a caixa de uma pessoa (os próximos dias na escala).
let vezDia = 0
let emCurso = null
function carregarDia(dia) {
  emCurso = buscarDia(dia)
  return emCurso
}
async function buscarDia(dia) {
  const vez = ++vezDia
  erro.value = ''
  const guardado = dia && diasGuardados.get(dia)
  if (guardado) {
    dados.value = { ...dados.value, ...guardado }
    carregandoDia.value = false
    return
  }
  carregandoDia.value = true
  try {
    const { inicio: _inicio, horizonte: _horizonte, ...doDia } = await pedir('dia', dia ? { dia } : {})
    if (vez !== vezDia) return // chegou um pedido mais novo
    const partes = { ...doDia, diaPronto: true }
    if (partes.dia) diasGuardados.set(partes.dia, partes)
    dados.value = { ...dados.value, ...partes }
  } catch (e) {
    if (vez === vezDia) erro.value = e.message
  } finally {
    if (vez === vezDia) carregandoDia.value = false
  }
}

async function buscarCalendario(de, quantos) {
  // sem data escolhida, quem diz de onde o período começa é o servidor
  const pedidos = de ? emPartes(de, quantos) : [{ horizonte: quantos }]
  const partes = []
  for (let i = 0; i < pedidos.length; i += 3) { // três de cada vez, para não sobrecarregar o banco
    partes.push(...await Promise.all(pedidos.slice(i, i + 3).map(p => pedir('calendario', p))))
  }
  if (!partes[0].dia) return { calendario: [] } // a base está sem batidas
  return {
    calendario: juntarPartes(partes.map(c => ({ calendario: abrirCalendario(c.calendario, c.inicio, c.horizonte), inicio: c.inicio, horizonte: c.horizonte }))),
    inicio: partes[0].inicio
  }
}

let vezCal = 0
let calendarioEmCurso = ''
async function carregarCalendario() {
  const periodo = `${inicio.value}|${qtdDias.value}`
  if (carregandoCal.value && calendarioEmCurso === periodo) return
  const vez = ++vezCal
  erro.value = ''
  const guardado = calendariosGuardados.get(periodo)
  if (guardado) {
    dados.value = { ...dados.value, ...guardado }
    carregandoCal.value = false
    return
  }
  calendarioEmCurso = periodo
  carregandoCal.value = true
  try {
    const partes = await buscarCalendario(inicio.value, qtdDias.value)
    if (vez !== vezCal) return
    calendariosGuardados.set(periodo, partes)
    dados.value = { ...dados.value, ...partes }
  } catch (e) {
    if (vez === vezCal) erro.value = e.message
  } finally {
    if (vez === vezCal) carregandoCal.value = false
  }
}
onMounted(() => carregarDia(/^\d{4}-\d{2}-\d{2}$/.test(route.query.dia || '') ? route.query.dia : undefined))
watch(qtdDias, carregarCalendario)
watch([painel, aberta], () => {
  if (!dados.value.calendario && (painel.value === 'calendario' || aberta.value)) carregarCalendario()
})
// digitando a data, o campo passa por anos como 0002: só vale ano de verdade
const dataValida = v => /^20[2-9]\d-/.test(v)
const inicioDoPeriodo = computed(() => inicio.value || dados.value.inicio || '')
const fimDoPeriodo = computed(() => (inicioDoPeriodo.value ? somarDias(inicioDoPeriodo.value, qtdDias.value - 1) : ''))
// a data "A partir de" é uma só: vale para o calendário e o ranking. No calendário, o "Até" fica onde
// está; começando depois dele, ou mudando pelo ranking, o período anda inteiro
function mudarInicio(v) {
  if (!dataValida(v)) return
  if (painel.value === 'calendario' && fimDoPeriodo.value && v <= fimDoPeriodo.value) qtdDias.value = Math.min(MAIOR_PERIODO, quantosDias(v, fimDoPeriodo.value))
  inicio.value = v
  if (painel.value === 'calendario') carregarCalendario()
  else dados.value = { ...dados.value, calendario: null } // o do período antigo; o novo é pedido quando a aba abrir
}
function mudarFim(v) {
  if (!inicioDoPeriodo.value || !dataValida(v) || v < inicioDoPeriodo.value) return
  inicio.value = inicioDoPeriodo.value
  qtdDias.value = Math.min(MAIOR_PERIODO, quantosDias(inicio.value, v))
  carregarCalendario()
}

function mover(passo) {
  const d = new Date(`${dados.value.dia}T12:00:00Z`)
  d.setUTCDate(d.getUTCDate() + passo)
  carregarDia(d.toISOString().slice(0, 10))
}
const podeVoltar = computed(() => Boolean(dados.value.dia && dados.value.dia > dados.value.de))
const podeAvancar = computed(() => Boolean(dados.value.dia && dados.value.dia < dados.value.ate))

const opcoes = computed(() =>
  Object.fromEntries(
    FILTROS.map(f => [
      f.campo,
      [...new Set([...dados.value.pessoas, ...(dados.value.calendario || []), ...rank.value.pessoas].map(p => p[f.campo]).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'pt-BR'))
    ])
  )
)
const filtradas = computed(() => comFiltros(dados.value.pessoas))
function comFiltros(pessoas) {
  const termo = semAcento(busca.value)
  return pessoas.filter(
    p =>
      FILTROS.every(f => !filtros[f.campo].length || filtros[f.campo].includes(p[f.campo])) &&
      (!termo || semAcento(`${p.chapa} ${p.nome}`).includes(termo))
  )
}
// os alertas de folga são do mês: quem está de folga no dia escolhido também entra na lista deles
const foraDoDia = computed(() => comFiltros(dados.value.pessoas_sem_dia || []).filter(p => p.alertas.some(a => CODIGOS_DE_FOLGA.includes(a.codigo))))
const linhas = computed(() =>
  (CODIGOS_DE_FOLGA.includes(codigo.value) ? [...filtradas.value, ...foraDoDia.value] : filtradas.value)
    .filter(p => !codigo.value || p.alertas.some(a => (codigo.value === 'graves' ? a.nivel === 'grave' : a.codigo === codigo.value)))
    .filter(p => !soAlerta.value || p.alertas.some(ehProblema))
)
// quem foi marcado no Espelho para a marcação de folga; quem sai da lista pelo filtro não vai junto
const podeMarcar = computed(() => temPermissao(PODE_EDITAR_ESCALA) && !dados.value.simulado)
const selecao = ref([])
const marcados = computed(() => {
  const naLista = new Set(linhas.value.map(p => p.chapa))
  return selecao.value.filter(p => naLista.has(p.chapa))
})
watch(() => dados.value.dia, () => (selecao.value = []))
// quem está sendo marcado agora, na aba Folgas marcadas, acima da lista
const aMarcar = ref(null)
const marcacao = ref(null)
let vezes = 0
function marcarFolga() {
  aMarcar.value = { dia: dados.value.dia, chapas: marcados.value.map(p => p.chapa), vez: ++vezes }
  selecao.value = []
  mesEscolhido.value = dados.value.dia.slice(0, 7)
  painel.value = 'folgas'
}
function folgaExcluida(m) {
  marcacao.value?.desfeita(m)
  esvaziar()
}
// a aba Folgas marcadas mostra um mês calendário por vez; começa no do dia da tela
const mesEscolhido = ref('')
const mesFolgas = computed(() => mesEscolhido.value || (dados.value.dia || '').slice(0, 7))
const versaoFolgas = ref(0) // muda para a lista ser pedida de novo
function moverMes(passo) {
  const [ano, mes] = mesFolgas.value.split('-').map(Number)
  mesEscolhido.value = new Date(Date.UTC(ano, mes - 1 + passo, 1)).toISOString().slice(0, 7)
}
const comSugestao = computed(() => filtradas.value.filter(p => p.sugestoes.length))
// o alerta é o que está filtrado na aba Dia? "graves" são todos os da CLT
const doFiltro = c => (codigo.value === 'graves' ? GRAVES.has(c) : c === codigo.value)
const alertasEmOrdem = lista => (codigo.value ? [...lista].sort((a, b) => Number(doFiltro(b.codigo)) - Number(doFiltro(a.codigo))) : lista)
const totalComAlerta = computed(() => filtradas.value.filter(p => p.alertas.some(ehProblema)).length)
const totalGraves = computed(() => filtradas.value.filter(p => p.alertas.some(a => a.nivel === 'grave')).length)
const codigosDoDia = computed(() => {
  const n = {}
  for (const p of filtradas.value) for (const a of p.alertas) n[a.codigo] = (n[a.codigo] || 0) + 1
  for (const p of foraDoDia.value) for (const a of p.alertas) if (CODIGOS_DE_FOLGA.includes(a.codigo)) n[a.codigo] = (n[a.codigo] || 0) + 1
  return Object.entries(n)
    .map(([c, qtd]) => ({ codigo: c, n: qtd }))
    .sort((a, b) => Number(GRAVES.has(b.codigo)) - Number(GRAVES.has(a.codigo)) || b.n - a.n)
})

// O ranking soma o período, da data "A partir de" até o dia da tela, com os mesmos filtros da lista.
const rank = shallowRef({ inicio: '', fim: '', pessoas: [] })
const carregandoRank = ref(false)
const erroRank = ref('')
let vezRank = 0
async function carregarRanking() {
  const dia = dados.value.dia
  const chave = `${inicio.value}|${dia}`
  const vez = ++vezRank
  erroRank.value = ''
  carregandoRank.value = !rankingsGuardados.has(chave)
  try {
    if (!rankingsGuardados.has(chave)) {
      rankingsGuardados.set(chave, await pedir('ranking', { dia, ...(inicio.value ? { inicio: inicio.value } : {}) }))
    }
    if (vez === vezRank) rank.value = rankingsGuardados.get(chave)
  } catch (e) {
    if (vez === vezRank) erroRank.value = e.message
  } finally {
    if (vez === vezRank) carregandoRank.value = false
  }
}
const rankFiltrado = computed(() => comFiltros(rank.value.pessoas))
// grupo: filtra a tela inteira por ele (clicar de novo tira o filtro). Pessoa: abre a caixa dela.
function clicarOfensor(campo, o) {
  if (campo === 'chapa') {
    const quem = p => p.chapa === o.chave
    const pessoa = dados.value.pessoas.find(quem) || dados.value.pessoas_sem_dia?.find(quem)
    if (pessoa) aberta.value = pessoa
    else busca.value = o.chave // sem ponto nos últimos dias: a caixa não tem o que mostrar
    return
  }
  filtros[campo] = filtros[campo].includes(o.chave) ? filtros[campo].filter(x => x !== o.chave) : [o.chave]
}
// clicar numa coluna da evolução abre aquele dia, no topo da tela
function abrirDiaDoGrafico(dia) {
  if (dia === dados.value.dia) return
  carregarDia(dia)
  window.scrollTo({ top: 0, behavior: 'smooth' })
}
function verMotivo(c) {
  codigo.value = codigo.value === c ? '' : c
  soAlerta.value = false
  if (!codigo.value) return
  if (fechadas.espelho) alternarSecao('espelho')
  nextTick(() => document.getElementById('secao-espelho')?.parentElement.scrollIntoView({ behavior: 'smooth', block: 'start' }))
}

// Seções recolhidas: a escolha fica guardada no navegador
const CHAVE_SECOES = 'ponto-diario-secoes-fechadas'
const fechadas = reactive({ espelho: false, ranking: false })
try {
  for (const nome of JSON.parse(localStorage.getItem(CHAVE_SECOES) || '[]')) if (nome in fechadas) fechadas[nome] = true
} catch { /* navegador sem localStorage: as seções começam abertas */ }
function alternarSecao(nome) {
  fechadas[nome] = !fechadas[nome]
  try {
    localStorage.setItem(CHAVE_SECOES, JSON.stringify(Object.keys(fechadas).filter(n => fechadas[n])))
  } catch { /* só não fica guardado */ }
}
// o ranking só é pedido com a seção aberta, depois que o dia chegou
const rankingVisivel = computed(() => painel.value === 'dia' && dados.value.diaPronto && Boolean(dados.value.dia) && !fechadas.ranking)
watch([rankingVisivel, () => dados.value.dia, inicio], () => rankingVisivel.value && carregarRanking())

const comCenario = computed(() => dados.value.pessoas.filter(p => p.cenario).length)
const conferem = computed(() => dados.value.pessoas.filter(p => p.cenario?.confere).length)

// Os números dos cartões sobem até o valor novo (sem animação com movimento reduzido).
function animado(fonte) {
  const atual = ref(0)
  let quadro = 0
  watch(fonte, alvo => {
    cancelAnimationFrame(quadro)
    const parado = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    if (parado || alvo === atual.value) {
      atual.value = alvo
      return
    }
    const origem = atual.value
    const inicio = performance.now()
    const passo = agora => {
      const t = Math.min(1, (agora - inicio) / 450)
      atual.value = Math.round(origem + (alvo - origem) * (1 - Math.pow(1 - t, 3)))
      if (t < 1) quadro = requestAnimationFrame(passo)
    }
    quadro = requestAnimationFrame(passo)
  }, { immediate: true })
  onBeforeUnmount(() => cancelAnimationFrame(quadro))
  return atual
}
const nBatidas = animado(computed(() => filtradas.value.length))
const nAlerta = animado(computed(() => totalComAlerta.value))
const nGraves = animado(computed(() => totalGraves.value))
const nSugestoes = animado(computed(() => comSugestao.value.length))

// ---------- Calendário: o período, dia a dia, por equipe ----------
const SEMANA = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb']
const semana = iso => SEMANA[new Date(`${iso}T12:00:00Z`).getUTCDay()]
const diaSemana = iso => new Date(`${iso}T12:00:00Z`).getUTCDay()
const CODIGOS = { T: 'Trabalho', F: 'Folga', FER: 'Férias', FE: 'Feriado', AF: 'Afast.', FJ: 'Falta just.', FI: 'Falta', FC: 'Comp.', FB: 'Folga baixada', FO: 'Folga', SA: 'Sobreaviso', DES: 'Deslig.', BR: '—', '?': '—' }
const LEGENDA = { T: 'Trabalho', ST: 'Sobreaviso trabalhado', F: 'Folga', FE: 'Feriado', FER: 'Férias', AF: 'Afastado', FC: 'Compensação' }
const hora = m => {
  const v = m % 1440
  return v % 60 ? hm(m) : String(Math.floor(v / 60)).padStart(2, '0')
}
function celulaEscala(d) {
  if (d.hb && d.s?.[0]) {
    const t = turno(d.s)
    return { texto: `${hora(d.s[0])}–${hora(d.s[3] || d.s[1])}`, classe: ['grade__celula--turno', t?.classe] }
  }
  return { texto: CODIGOS[d.cod] || d.cod, classe: ['grade__celula--folga'] }
}
const tituloDaCelula = (d, naGrade = false) =>
  [
    `${dataBR(d.data)} (${semana(d.data)})`,
    d.hb && d.s?.[0] ? `Previsto ${previsto(d.s)}` : CODIGOS[d.cod] || d.cod,
    d.sobreaviso ? 'Sobreaviso trabalhado: pode ser acionado' : '',
    d.batidas.length ? `Batidas ${batidas(d.batidas)}` : '',
    ...d.alertas.map(a => `${dados.value.artigos?.[a.codigo] || a.codigo}: ${a.detalhe}`),
    naGrade && podeMarcar.value && trabalhouNaFolga(d) ? 'Clique para marcar outro dia de folga' : ''
  ]
    .filter(Boolean)
    .join('\n')
// com um alerta filtrado, só os dias dele ficam em destaque. Os de folga são do mês: a folga trabalhada
// destaca os dias em que trabalhou, e os do mínimo, todas as folgas
const temOFiltrado = (d, l) => {
  if (codigoCal.value === 'menos_folga') return l.folgasTrabalhadas.has(d.data)
  if (CODIGOS_DE_FOLGA.includes(codigoCal.value)) return DIAS_DE_FOLGA.has(d.cod)
  return d.alertas.some(a => a.codigo === codigoCal.value)
}
const classeCelula = (d, l) => [
  d.batidas.length ? 'cel--batida' : `c-${d.cod}`,
  codigoCal.value && (temOFiltrado(d, l) ? 'destacado' : 'apagado'),
  { 'cel--na-folga': trabalhouNaFolga(d), 'cel--st': d.sobreaviso, 'cel--alerta': d.alertas.some(ehProblema), 'cel--grave': d.alertas.some(a => a.nivel === 'grave') }
]

const ultimoPonto = computed(() => {
  let ultimo = ''
  for (const e of dados.value.calendario || []) for (const d of e.dias) if (d.data > ultimo && d.batidas.length) ultimo = d.data
  return ultimo
})
// todos os alertas de cada pessoa: os de cada dia e os das folgas do mês
const alertasPorPessoa = computed(() => new Map((dados.value.calendario || []).map(e => [e, [...e.dias.flatMap(d => d.alertas), ...e.alertas_folga]])))
const alertasDe = e => alertasPorPessoa.value.get(e)
const comProblema = e => alertasDe(e).some(ehProblema)
const diasCal = computed(() => (dados.value.calendario?.[0]?.dias || []).map(d => d.data))
const calDosFiltros = computed(() => comFiltros(dados.value.calendario || []))
const calFiltrado = computed(() =>
  calDosFiltros.value
    .filter(e => !soAlertaCal.value || comProblema(e))
    .filter(e => !codigoCal.value || alertasDe(e).some(a => a.codigo === codigoCal.value))
)
const nCalAlerta = computed(() => calDosFiltros.value.filter(comProblema).length)
const codigosCal = computed(() => {
  const n = {}
  for (const e of calDosFiltros.value) {
    const vistos = new Set(alertasDe(e).map(a => a.codigo))
    for (const c of vistos) n[c] = (n[c] || 0) + 1
  }
  return Object.entries(n)
    .map(([c, qtd]) => ({ codigo: c, n: qtd }))
    .sort((a, b) => Number(GRAVES.has(b.codigo)) - Number(GRAVES.has(a.codigo)) || b.n - a.n)
})

// um alerta escolhido que some com outro filtro não pode continuar filtrando escondido
watch(codigosCal, lista => {
  if (codigoCal.value && !lista.some(c => c.codigo === codigoCal.value)) codigoCal.value = ''
})
watch(codigosDoDia, lista => {
  if (codigo.value && codigo.value !== 'graves' && !lista.some(c => c.codigo === codigo.value)) codigo.value = ''
})

const nomeDoGrupo = p => `${p.base || 'Sem base'} · ${p.equipe || 'Sem equipe'}`
const grupos = computed(() => {
  const mapa = new Map()
  for (const p of calFiltrado.value) {
    const id = nomeDoGrupo(p)
    if (!mapa.has(id)) mapa.set(id, [])
    mapa.get(id).push(p)
  }
  return [...mapa.entries()].sort((a, b) => a[0].localeCompare(b[0], 'pt-BR'))
})
const abertas = ref(new Set())
// cada linha tem uma célula por dia: desenhar poucas de cada vez mantém o filtro rápido, e período longo pede menos linhas
const PASSO = computed(() => Math.max(20, Math.round(100 * Math.min(1, 45 / Math.max(1, diasCal.value.length)))))
const vezesMais = ref(1)
const limite = computed(() => PASSO.value * vezesMais.value)
// com poucas pessoas, ou com busca e alerta escolhidos, as equipes já vêm abertas
const tudoAberto = computed(() => calFiltrado.value.length <= 60 || Boolean(busca.value || soAlertaCal.value || codigoCal.value))
const recolhidas = ref(new Set())
const estaAberta = id => (tudoAberto.value ? !recolhidas.value.has(id) : abertas.value.has(id))
function alternar(id) {
  const alvo = tudoAberto.value ? recolhidas : abertas
  const novo = new Set(alvo.value)
  if (!novo.delete(id)) novo.add(id)
  alvo.value = novo
}
function abrirTodas() {
  recolhidas.value = new Set()
  abertas.value = new Set(grupos.value.map(g => g[0]))
}
function recolherTodas() {
  abertas.value = new Set()
  recolhidas.value = new Set(grupos.value.map(g => g[0]))
}

function resumoDaPessoa(p) {
  const todos = alertasDe(p)
  const alertas = todos.filter(ehProblema)
  const dia = p.dias.find(d => d.hb && d.s?.[0])
  return {
    id: p.chapa,
    p,
    horario: dia ? previsto(dia.s) : '—',
    trabalhados: p.dias.filter(d => d.batidas.length).length,
    meses: p.folgas.map(resumoDoMes),
    motivos: [...new Set((alertas.length ? alertas : todos).map(a => dados.value.artigos?.[a.codigo] || a.codigo))].join('; ') || undefined,
    nAlertas: alertas.length,
    nFiltrados: todos.filter(a => a.codigo === codigoCal.value).length,
    folgasTrabalhadas: new Set(p.folgas.flatMap(c => c.trabalhadas)),
    grave: alertas.some(a => a.nivel === 'grave')
  }
}
const montagem = computed(() => {
  const saida = []
  let pessoas = 0
  let ocultas = 0
  for (const [id, lista] of grupos.value) {
    const aberto = estaAberta(id)
    saida.push({ grupo: true, id, aberto, n: lista.length, comAlerta: lista.filter(comProblema).length })
    if (!aberto) continue
    for (const p of lista) {
      if (pessoas >= limite.value) ocultas++
      else {
        saida.push(resumoDaPessoa(p))
        pessoas++
      }
    }
  }
  return { saida, ocultas }
})
const linhasCal = computed(() => montagem.value.saida)
const ocultas = computed(() => montagem.value.ocultas)

// a caixa aberta pelo calendário mostra o período por semana ou em tabela; a escolha fica guardada no navegador
const CHAVE_CAIXA = 'ponto-diario-caixa'
const visaoCaixa = ref('semanas')
try {
  if (localStorage.getItem(CHAVE_CAIXA) === 'tabela') visaoCaixa.value = 'tabela'
} catch { /* navegador sem localStorage: por semana */ }
watch(visaoCaixa, v => {
  try {
    localStorage.setItem(CHAVE_CAIXA, v)
  } catch { /* só não fica guardado */ }
})
const porSemana = computed(() => Boolean(aberta.value?.periodo) && visaoCaixa.value === 'semanas')
const mostraFolga = computed(() => podeMarcar.value && Boolean(aberta.value?.periodo) && (aberta.value.trabalhadas.length > 0 || marcouPeloCalendario.value))

const calendarioPorChapa = computed(() => Object.fromEntries((dados.value.calendario || []).map(e => [e.chapa, e])))
const proximos = computed(() =>
  (calendarioPorChapa.value[aberta.value?.chapa]?.dias || []).filter(d => d.data > (aberta.value?.diaAberto || dados.value.dia)).slice(0, 10)
)
// aberta pelo calendário, a caixa mostra as batidas do período filtrado inteiro, seja qual for o dia clicado
function doPeriodo(cal, data) {
  const ate = ultimoPonto.value
  const trabalhadas = folgasTrabalhadas(cal)
  const clicado = cal.dias.find(d => d.data === data)
  // o dia clicado já entra na marcação de folga: é a folga trabalhada ou, sem batida, o dia que pode virar folga
  const serve = clicado && (trabalhouNaFolga(clicado) || (!clicado.batidas.length && clicado.hb && trabalhadas.some(d => d.slice(0, 7) === data.slice(0, 7))))
  return {
    periodo: [diasCal.value[0], ate && ate < diasCal.value.at(-1) ? ate : diasCal.value.at(-1)],
    diaAberto: data,
    dias: cal.dias,
    meses: cal.folgas.map(resumoDoMes),
    trabalhadas,
    diaDaFolga: serve ? data : '',
    historico: cal.dias
      .filter(d => d.data <= ate && (d.batidas.length || d.hb || d.cod))
      .map(d => ({ data: d.data, batidas: d.batidas, previsto: d.s, ht: d.ht || 0, hb: d.hb, cod: d.cod, alertas: d.alertas.map(a => a.codigo) }))
  }
}
// a caixa abre na hora com o que o calendário já sabe; o que é só do dia (as sugestões) chega depois
async function abrirPessoa(chapa, data = '', espera = dados.value.diaPronto ? null : emCurso) {
  montarCaixa(chapa, data, Boolean(espera))
  if (!espera) return
  await espera
  if (aberta.value?.chapa === chapa && aberta.value.diaAberto === data) montarCaixa(chapa, data)
}
function montarCaixa(chapa, data, completando = false) {
  const cal = calendarioPorChapa.value[chapa]
  if (!cal) return
  const pessoa = completando ? null : dados.value.pessoas.find(p => p.chapa === chapa) || (dados.value.pessoas_sem_dia || []).find(p => p.chapa === chapa)
  aberta.value = {
    // sem linha no dia escolhido (ponto daquele dia incompleto ou pessoa sem batida): só o que o calendário sabe
    ...(pessoa || {
      ...cal,
      batidas: [], previsto: [0, 0, 0, 0], base_do_dia: null, trabalhado: null, saldo: null,
      alertas: [], ausencia: null, sugestoes: [], amanha: null, turno: null, codigo_escala: '',
      origem_previsto: 'escala'
    }),
    completando,
    ...doPeriodo(cal, data)
  }
}
// célula de um dia com ponto carregado: a caixa abre naquele dia
async function abrirCelula(chapa, data) {
  const outroDia = data !== dados.value.dia && data >= dados.value.de && data <= dados.value.ate
  await abrirPessoa(chapa, data, outroDia ? carregarDia(data) : undefined)
}
// marcou (ou desfez) a folga na caixa do calendário: busca tudo de novo sem tirar a grade nem a caixa da tela
const marcouPeloCalendario = ref(false)
watch(() => aberta.value?.chapa, () => (marcouPeloCalendario.value = false))
async function folgaPeloCalendario() {
  marcouPeloCalendario.value = true
  const { chapa, diaAberto } = aberta.value
  guardadosVazios()
  versaoFolgas.value++
  await Promise.all([carregarDia(dados.value.dia), carregarCalendario()])
  if (aberta.value?.chapa === chapa && aberta.value.diaAberto === diaAberto) abrirPessoa(chapa, diaAberto)
}
// num período longo, o dia clicado pode estar fora da vista
function mostrarDiaAberto() {
  if (podeMarcar.value && aberta.value?.diaDaFolga) return // a marcação de folga, no alto da caixa, é o que interessa
  if (aberta.value?.diaAberto) document.querySelector('.historico-rolavel .destaque')?.scrollIntoView({ block: 'center' })
}

const filtrosPorExtenso = computed(() => [
  ...FILTROS.filter(f => filtros[f.campo].length).map(f => `${f.rotulo}: ${filtros[f.campo].join(', ')}`),
  ...(busca.value ? [`Busca: ${busca.value}`] : [])
].join(' · '))
const nFiltros = computed(() => Number(Boolean(busca.value)) + FILTROS.filter(f => filtros[f.campo].length).length)
function limparFiltros() {
  busca.value = ''
  for (const f of FILTROS) filtros[f.campo] = []
}
</script>

<style scoped>
.secao {
  scroll-margin-top: 190px; /* a barra de filtros fica presa no topo */
}
.secao__titulo {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 40px;
  padding: 4px 10px 4px 4px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  cursor: pointer;
}
.secao__titulo:hover {
  background: rgba(128, 128, 128, 0.14);
}
.secao__titulo:focus-visible {
  outline: 3px solid #1e6fd9;
}
.secao__seta {
  transition: transform 250ms cubic-bezier(0.22, 1, 0.36, 1);
}
.secao__titulo[aria-expanded='false'] .secao__seta {
  transform: rotate(-90deg);
}
.secao--atualizando {
  opacity: 0.55;
}
.historico-rolavel {
  overflow-x: auto;
  max-width: 100%;
}
/* o estilo global das tabelas corta o que passa da borda (overflow: hidden); aqui a rolagem horizontal volta */
.historico-rolavel :deep(.q-markup-table) {
  overflow-x: auto;
}
.alertas-completos {
  white-space: nowrap;
}
.abas-pill {
  padding: 3px;
  background: rgba(128, 128, 128, 0.14);
}
.barra-fixa {
  position: sticky;
  top: 64px;
  z-index: 10;
}
.filtros__botao {
  color: var(--marca-texto);
  background: rgba(128, 128, 128, 0.14);
}
.caixa-totais {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 18px;
  color: var(--tinta-fraca);
}
.body--dark .caixa-totais .saldo--menos {
  color: #ff9d95;
}
.body--dark .caixa-totais .saldo--mais {
  color: #8fd6a5;
}
/* no celular, as quatro abas cabem na largura da tela */
@media (max-width: 599px) {
  .abas-pill :deep(.q-btn) {
    padding-inline: 9px;
    font-size: 13px;
  }
}
.caixa-totais b:not([class]) {
  color: var(--tinta);
  font-variant-numeric: tabular-nums;
}
.filtros {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 8px;
}
.filtros__busca {
  grid-column: span 2;
}
.filtros .filtro {
  width: 100%;
  min-width: 0;
}
.cartoes {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 12px;
}
@media (max-width: 599px) {
  .cartoes {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }
  .indicador {
    min-height: 96px;
    padding: 10px 12px;
  }
  .indicador__numero {
    font-size: 30px;
  }
  .indicador__nota {
    font-size: 11.5px;
    padding-right: 24px;
  }
}
.indicador {
  --txt: #fff;
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-height: 112px;
  padding: 14px 16px;
  overflow: hidden;
  text-align: left;
  color: var(--txt);
  cursor: pointer;
  border: 0;
  border-radius: 16px;
  font: inherit;
  background: linear-gradient(135deg, var(--cor), color-mix(in srgb, var(--cor) 80%, #000));
  box-shadow: 0 2px 8px color-mix(in srgb, var(--cor) 28%, transparent);
  transition: box-shadow 250ms cubic-bezier(0.22, 1, 0.36, 1), outline-color 150ms ease;
}
.indicador::after {
  content: '';
  position: absolute;
  top: -26px;
  right: -26px;
  width: 78px;
  height: 78px;
  background: rgba(255, 255, 255, 0.16);
  transform: rotate(45deg);
  border-radius: 10px;
}
.indicador:hover {
  box-shadow: 0 6px 18px color-mix(in srgb, var(--cor) 38%, transparent);
}
.indicador:focus-visible {
  outline: 3px solid var(--cor);
  outline-offset: 2px;
}
.indicador.ativo {
  outline: 3px solid color-mix(in srgb, var(--cor) 55%, #fff);
  outline-offset: 2px;
}
.indicador__rotulo {
  font-size: 12.5px;
  font-weight: 700;
  opacity: 0.92;
}
.indicador__numero {
  font-size: 38px;
  font-weight: 800;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}
.indicador__nota {
  font-size: 12.5px;
  opacity: 0.9;
}
.indicador__seta,
.indicador__icone {
  position: absolute;
  right: 12px;
  bottom: 12px;
  font-size: 22px;
  opacity: 0.85;
  transition: transform 250ms cubic-bezier(0.22, 1, 0.36, 1);
}
.indicador:hover .indicador__seta {
  transform: translateX(3px);
}
.simulado {
  background: #e3f0fa;
  color: #0b3a5c;
  border: 1px dashed #1f5f8b;
}
.selo {
  display: inline-block;
  margin: 1px 4px 1px 0;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
}
.selo.grave {
  background: #fde0e0;
  color: #8a0000;
}
.selo.info {
  background: #dcebfa;
  color: #0b3a5c;
}
.selo.atencao {
  background: #fff0cc;
  color: #7a5200;
}
/* com um alerta filtrado: ele em destaque, o resto apagado (volta ao passar o mouse ou focar) */
.apagado {
  opacity: 0.35;
  transition: opacity 150ms;
}
.apagado:hover,
.apagado:focus-visible {
  opacity: 1;
}
.selo.destacado {
  outline: 2px solid currentColor;
  outline-offset: -1px;
}
.cel.destacado {
  outline: 2px solid var(--marca-texto);
  outline-offset: 1px;
}
.celula-pessoa {
  min-width: 190px;
}
.pessoa__nome {
  font-weight: 700;
  line-height: 1.2;
}
.pessoa__sub {
  font-size: 12px;
  opacity: 0.72;
}
.turno {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12.5px;
  white-space: nowrap;
  color: var(--t-txt);
  background: var(--t-fundo);
  --t-txt: #5a3b00;
  --t-fundo: #fdecc8;
}
.turno b {
  font-variant-numeric: tabular-nums;
}
.turno__nome {
  font-size: 11.5px;
  opacity: 0.85;
}
.turno--manha {
  --t-txt: #0b4a4d;
  --t-fundo: #cdeceb;
}
.turno--tarde {
  --t-txt: #7a3300;
  --t-fundo: #fbd9c4;
}
.turno--noite {
  --t-txt: #0f3556;
  --t-fundo: #d3e4f3;
}
.turno--ausente {
  --t-txt: #14532d;
  --t-fundo: #d6f0de;
}
.turno--mini {
  padding: 1px 8px;
  font-size: 12px;
  font-weight: 600;
}
.linha-tempo {
  position: relative;
  width: 168px;
  height: 10px;
  margin-bottom: 3px;
  border-radius: 999px;
  background: rgba(128, 128, 128, 0.16);
  overflow: hidden;
}
.linha-tempo__previsto {
  position: absolute;
  top: 0;
  bottom: 0;
  border-radius: 999px;
  background: rgba(113, 20, 36, 0.22);
}
.linha-tempo__trabalho {
  position: absolute;
  top: 2px;
  bottom: 2px;
  min-width: 3px;
  border-radius: 999px;
  background: #2e7d4f;
  transition: width 400ms cubic-bezier(0.22, 1, 0.36, 1), left 400ms cubic-bezier(0.22, 1, 0.36, 1);
}
.linha-tempo__trabalho.com-alerta {
  background: #c27b0e;
}
.linha-tempo__trabalho.continua {
  border-top-right-radius: 0;
  border-bottom-right-radius: 0;
}
.batidas__horas {
  font-size: 12px;
  font-variant-numeric: tabular-nums;
  opacity: 0.85;
}
.saldo--mais {
  color: #1c6b3e;
  font-weight: 700;
}
.saldo--menos {
  color: #b3261e;
  font-weight: 700;
}
.cenario {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: #14532d;
}
.cenario.ruim {
  color: #b3261e;
  font-weight: 700;
}
.cenario--bloco {
  align-items: flex-start;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 10px;
  background: #e8f5ec;
  font-size: 14px;
}
.cenario--bloco.ruim {
  background: #fde0e0;
}
.tabela-ponto :deep(thead th) {
  background: rgba(128, 128, 128, 0.12);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.tabela-ponto :deep(tbody tr) {
  cursor: pointer;
  transition: background-color 150ms ease;
}
.tabela-ponto :deep(tbody tr:hover) {
  background: rgba(113, 20, 36, 0.06);
}
.tabela-ponto :deep(td) {
  padding-top: 8px;
  padding-bottom: 8px;
}
/* Calendário no mesmo desenho do Controle de Jornada: cabeçalho bordô, sábado e domingo em azul, células quadradas arredondadas */
.grade-escala {
  max-height: 68vh;
  overflow: auto;
  padding: 0;
}
.grade-escala table {
  border-collapse: separate;
  border-spacing: 0;
  min-width: 100%;
}
.grade-escala th,
.grade-escala td {
  padding: 6px 3px;
  text-align: center;
  white-space: nowrap;
  border-bottom: 1px solid rgba(128, 128, 128, 0.16);
  border-right: 1px solid rgba(128, 128, 128, 0.1);
}
.grade-escala thead th {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 7px 3px;
  background: #711622;
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  border-right-color: rgba(255, 255, 255, 0.18);
}
.grade-escala thead th.sabado {
  background: #4f7fb0;
}
.grade-escala thead th.domingo {
  background: #1f4e79;
}
.grade-escala .grade__pessoa {
  position: sticky;
  left: 0;
  z-index: 1;
  box-sizing: border-box;
  width: 260px;
  min-width: 260px;
  max-width: 260px;
  overflow: hidden;
  text-overflow: ellipsis;
  cursor: pointer;
  text-align: left;
  padding-left: 12px;
  background: var(--superficie, #fff);
  border-right: 2px solid rgba(113, 22, 34, 0.25);
}
.grade-escala thead th.grade__pessoa {
  z-index: 3;
  background: #711622;
}
.grade-escala tbody tr:hover td,
.grade-escala tbody tr:hover .grade__pessoa {
  background: color-mix(in srgb, var(--q-primary, #711424) 7%, var(--superficie, #fff));
}
.grade-escala .grade__horario {
  position: sticky;
  left: 260px;
  z-index: 1;
  min-width: 92px;
  padding: 2px 8px;
  text-align: left;
  font-size: 11.5px;
  font-weight: 700;
  color: #711622;
  background: var(--superficie, #fff);
  border-right: 2px solid rgba(113, 22, 34, 0.25);
}
.grade-escala thead th.grade__horario {
  z-index: 3;
  color: #fff;
  background: #711622;
}
.body--dark .grade-escala td.grade__horario {
  color: #f0b9c1;
}
.grade__mat {
  font-weight: 500;
  font-size: 12px;
  opacity: 0.65;
}
.grade__num {
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
}
.grade__folgas {
  padding: 2px 10px !important;
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  text-align: left !important;
  white-space: nowrap;
}
.grade__folgas small {
  margin-left: 6px;
}
.folgas--abaixo {
  color: #b3261e;
}
.folgas--acima {
  color: #1f5f8b;
}
.body--dark .folgas--abaixo {
  color: #ff9d95;
}
.body--dark .folgas--acima {
  color: #8ec5f0;
}
.grade__situacao {
  padding: 0 8px !important;
}
.grade__ok {
  font-size: 12px;
  font-weight: 700;
  color: #1c6b3e;
}
.grade__grupo {
  cursor: pointer;
}
.grade-escala .grade__grupo td {
  padding: 8px 12px;
  text-align: left;
  background: color-mix(in srgb, #711622 6%, var(--superficie, #fff));
}
.grade__grupo b,
.grade__grupo small {
  display: block;
  white-space: nowrap;
}
.grade__grupo small {
  font-size: 11.5px;
  opacity: 0.7;
}
.grade-escala .grade__grupo .grade__pessoa {
  width: auto;
  max-width: none;
}
.cel {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  box-sizing: border-box;
  width: 40px;
  height: 36px;
  padding: 0;
  border: 1px solid rgba(128, 128, 128, 0.25);
  border-radius: 5px;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 11px;
  font-weight: 700;
  font-style: normal;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
}
.cel b,
.cel i {
  font-size: 10px;
  font-style: normal;
}
.cel i {
  border-top: 1px solid currentColor;
  font-weight: 600;
}
.cel:focus-visible {
  outline: 3px solid #1e6fd9;
}
.cel.c-T {
  color: #0a2540;
  background: #d7eefe;
  border-color: transparent;
}
.cel.c-ST {
  color: #0a2540;
  background: #d7eefe;
  border-color: transparent;
}
.cel.c-ST,
.cel.cel--st {
  box-shadow: inset 0 -4px 0 #6b2fa0;
}
.sobreaviso {
  display: inline-block;
  margin-left: 6px;
  padding: 1px 8px;
  border-radius: 999px;
  color: #fff;
  background: #6b2fa0;
  font-size: 11.5px;
  font-weight: 700;
}
.cel.c-F,
.cel.c-FO {
  color: #6b5200;
  background: #fbe9a6;
  border-color: transparent;
}
.cel.c-FE {
  color: #4b3a99;
  background: #e9e3fb;
  border-color: transparent;
}
.cel.c-FB {
  color: #0b4f6c;
  background: #d5ecf7;
  border-color: transparent;
}
.cel.c-FC {
  color: #0a2540;
  background: #8fd3ff;
  border-color: transparent;
}
.cel.c-FER,
.cel.c-AF,
.cel.c-FJ {
  border-style: dashed;
  background: rgba(128, 128, 128, 0.12);
}
.cel.cel--batida {
  color: #14532d;
  background: #d6f0de;
  border-color: transparent;
}
/* o canto na cor da folga: bateu ponto num dia que era de folga ou feriado */
.cel.cel--batida.cel--na-folga {
  background-image: linear-gradient(225deg, #d99a00 9px, transparent 9.5px);
}
.cel.cel--alerta {
  border: 2px solid #c27b0e;
}
.cel.cel--grave {
  border: 2px solid #b3261e;
  box-shadow: 0 0 0 2px rgba(179, 38, 30, 0.18);
}
.cel.cel--grave.cel--st {
  box-shadow: inset 0 -4px 0 #6b2fa0, 0 0 0 2px rgba(179, 38, 30, 0.18);
}
.legenda__item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-right: 8px;
}
.legenda__item .cel {
  cursor: default;
}
.grade__sem {
  display: block;
  text-transform: uppercase;
  opacity: 0.85;
  letter-spacing: 0.04em;
}
.grade__dia {
  display: block;
  font-variant-numeric: tabular-nums;
}
.grade__celula {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 2px;
  min-width: 56px;
  height: 30px;
  padding: 0 6px;
  border-radius: 7px;
  font-size: 11.5px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  border: 2px solid transparent;
}
.grade__celula small {
  font-size: 10.5px;
  font-weight: 700;
  opacity: 0.8;
  text-transform: uppercase;
}
.grade__celula--turno {
  color: var(--t-txt);
  background: var(--t-fundo);
}
.grade__celula--folga {
  color: #6b5200;
  background: #fbe9a6;
  font-weight: 700;
}
.grade__celula--alerta {
  border-color: #c27b0e;
}
.grade__celula--grave {
  border-color: #b3261e;
  box-shadow: 0 0 0 2px rgba(179, 38, 30, 0.18);
}
.totais td {
  font-weight: 700;
  border-top: 2px solid rgba(113, 22, 34, 0.35);
  font-variant-numeric: tabular-nums;
}
.legenda {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.proximos {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.proximos .grade__celula {
  flex-direction: column;
  height: auto;
  gap: 0;
  padding: 3px 10px;
  border-radius: 12px;
}
@media (prefers-reduced-motion: reduce) {
  .indicador,
  .indicador__seta,
  .secao__seta,
  .linha-tempo__trabalho,
  .tabela-ponto :deep(tbody tr) {
    transition: none;
  }
}
.sugestao {
  margin: 6px 0;
  padding: 6px 10px;
  border-left: 3px solid #711424;
  background: rgba(128, 128, 128, 0.1);
}
.destaque td {
  font-weight: 700;
}
@media (max-width: 599px) {
  .barra-fixa {
    position: static;
  }
  .secao {
    scroll-margin-top: 72px;
  }
  .q-chip {
    max-width: 100%;
    height: auto;
    min-height: 2em;
  }
  .q-chip :deep(.q-chip__content) {
    white-space: normal;
  }
  .grade-escala .grade__pessoa {
    width: 150px;
    min-width: 150px;
    max-width: 150px;
  }
  .grade-escala .grade__horario {
    position: static;
  }
}
</style>
