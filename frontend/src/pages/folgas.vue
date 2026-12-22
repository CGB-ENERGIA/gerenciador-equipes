<template>
  <q-layout view="hHh Lpr lFf">
    <CabecalhoApp titulo="Folgas e Férias" :carregando="carregando" @atualizar="carregar" />

    <q-page-container>
      <q-page class="q-pa-md pagina-folgas">
        <q-card class="cartao-painel barra-fixa q-mb-md q-pa-sm">
        <div class="row items-center q-gutter-sm q-mb-sm">
          <q-btn-toggle
            v-model="painel"
            no-caps
            unelevated
            rounded
            class="abas-pill"
            toggle-color="primary"
            :options="[
              { label: 'Férias', value: 'ferias' },
              { label: 'Baixada', value: 'baixada' }
            ]"
          />
          <q-space />
          <q-btn v-if="temFiltro" flat no-caps icon="filter_alt_off" label="Limpar filtros" @click="limparFiltros" />
          <template v-if="dados.pode.editar">
            <q-btn
              v-if="painel === 'baixada' && marcadas.length"
              outline
              no-caps
              icon="event"
              :label="`Programar saída (${marcadas.length})`"
              @click="abrirProgramar(marcadas)"
            />
            <q-btn
              v-if="painel === 'baixada'"
              color="primary"
              no-caps
              icon="how_to_reg"
              :label="marcadas.length ? `Marcar baixada (${marcadas.length})` : 'Marcar baixada'"
              @click="abrirBaixada(marcadas)"
            />
            <q-btn v-else color="primary" no-caps icon="beach_access" label="Marcar férias" @click="abrirFerias()" />
          </template>
          <q-btn
            v-if="painel === 'ferias' && dados.pode.automatica"
            outline
            no-caps
            icon="auto_fix_high"
            label="Programar automático"
            @click="abrirAutomatica"
          />
          <template v-if="painel === 'ferias' && dados.pode.importar">
            <q-btn outline no-caps icon="upload_file" label="Planilha de férias" @click="planilhaAberta = true" />
            <input ref="arquivo" type="file" accept=".xlsx" class="hidden" @change="importar" />
          </template>
          <q-btn outline no-caps icon="table_view" label="Excel" :disable="!linhas.length" @click="excel" />
        </div>

        <div class="filtros">
          <q-input v-model="busca" class="filtros__busca" dense outlined clearable debounce="250" label="Buscar por chapa ou nome" />
          <FiltroMultiplo
            v-for="f in FILTROS"
            :key="f.campo"
            v-model="filtros[f.campo]"
            :rotulo="f.rotulo"
            :opcoes="opcoes[f.campo]"
          />
        </div>
        </q-card>

        <q-banner v-if="erro" dense rounded class="bg-red-2 text-red-10 q-mb-sm">{{ erro }}</q-banner>
        <q-banner v-if="aviso" dense rounded class="bg-green-2 text-green-10 q-mb-sm" style="white-space: pre-line">
          {{ aviso }}
        </q-banner>

        <PainelAlertas
          v-model:situacao="situacao"
          v-model:programacao="programacao"
          :painel="painel"
          :pessoas="filtradas"
          :subtitulo="subtitulo"
          :filtros="filtros"
          @abrir="abrirPessoa"
          @gestor="filtrarPorGestor"
        />

        <template v-if="painel === 'ferias'">
          <GraficoSaidas
            class="q-mb-md"
            :ano="ano"
            :grupos="dados.grupos_de_funcao"
            :pessoas="filtradas"
            @ver="v => (ver = v)"
          />
          <HorizonteFerias
            v-model:ano="ano"
            class="q-mb-md"
            :anos="anos"
            :grupos="dados.grupos_de_funcao"
            :pessoas="filtradas"
            @ver="v => (ver = v)"
          />
        </template>

        <div class="row items-center q-gutter-sm q-mb-xs">
          <div class="cartao-painel__titulo">Lista de controle</div>
          <q-chip v-for="c in recortes" :key="c.texto" removable color="primary" text-color="white" @remove="c.limpar">
            {{ c.texto }}
          </q-chip>
          <div class="text-caption">{{ linhas.length }} pessoa(s)</div>
        </div>

        <q-table
          v-model:selected="selecionadas"
          v-model:pagination="paginacao[painel]"
          class="cartao-painel q-card"
          flat
          dense
          row-key="chapa"
          :selection="painel === 'baixada' && dados.pode.editar ? 'multiple' : 'none'"
          :rows="linhas"
          :columns="COLUNAS[painel]"
          :rows-per-page-options="[25, 50, 100, 0]"
          :no-data-label="
            painel === 'baixada'
              ? 'Ninguém marcado para baixada. Use Marcar baixada.'
              : 'Ninguém com os filtros atuais.'
          "
        >
          <template #body-cell-situacao="{ row }">
            <q-td><SeloSituacao :painel="painel" :situacao="row[painel].situacao" /></q-td>
          </template>
          <template #body-cell-acoes="{ row }">
            <q-td auto-width>
              <template v-if="dados.pode.editar && painel === 'baixada'">
                <q-btn flat round dense icon="event" aria-label="Programar saída" @click="abrirProgramar([row])">
                  <q-tooltip>Programar saída</q-tooltip>
                </q-btn>
                <q-btn flat round dense icon="logout" aria-label="Registrar saída" @click="abrirSaida(row)">
                  <q-tooltip>Saiu de folga</q-tooltip>
                </q-btn>
                <q-btn flat round dense icon="edit" aria-label="Editar" @click="abrirBaixada([row])" />
                <q-btn flat round dense icon="close" aria-label="Tirar da baixada" @click="tirar(row)" />
              </template>
              <template v-else-if="dados.pode.editar">
                <q-btn flat round dense icon="beach_access" aria-label="Marcar férias" @click="abrirFerias(row)" />
                <q-btn
                  flat
                  round
                  dense
                  icon="event"
                  aria-label="Informar data limite"
                  @click="abrirLimite(row)"
                />
              </template>
            </q-td>
          </template>
        </q-table>

        <p class="text-caption q-mt-sm">
          <template v-if="painel === 'baixada'">
            Dias corridos a partir do último retorno. Crítico: vence em até 15 dias; atenção: até 30; planejar: até 45
            (proporcional ao ciclo de cada um).
          </template>
          <template v-else>
            A data limite é a do cadastro de colaboradores. Crítico: menos de 90 dias; próximo: de 90 a 180. As férias
            marcadas aqui já aparecem preenchidas na Jornada.
          </template>
        </p>
      </q-page>
    </q-page-container>

    <q-dialog :model-value="ver !== null" @update:model-value="ver = null">
      <q-card style="width: 1100px; max-width: 96vw">
        <q-card-section class="row items-center q-pb-sm">
          <div>
            <div class="text-h6">{{ cabecalhoDaLista.titulo }}</div>
            <div class="text-caption">{{ cabecalhoDaLista.detalhe }}</div>
          </div>
          <q-space />
          <q-btn v-close-popup flat round dense icon="close" aria-label="Fechar" />
        </q-card-section>
        <q-table
          flat
          dense
          row-key="chapa"
          style="max-height: 70vh"
          virtual-scroll
          hide-bottom
          :rows="daLista"
          :columns="colunasDaLista"
          :pagination="{ rowsPerPage: 0 }"
          @row-click="(_, pessoa) => dados.pode.editar && abrirFerias(pessoa)"
        >
          <template #body-cell-dias="{ row }">
            <q-td><span class="dias-status" :style="corDosDias(row)">{{ row.ferias.dias ?? '—' }}</span></q-td>
          </template>
          <template #body-cell-situacao="{ row }">
            <q-td><SeloSituacao painel="ferias" :situacao="row.ferias.situacao" /></q-td>
          </template>
        </q-table>
        <q-card-section v-if="dados.pode.editar" class="text-caption q-pt-xs">
          Clique numa pessoa para marcar as férias.
        </q-card-section>
      </q-card>
    </q-dialog>

    <q-dialog v-model="automatica.aberta">
      <q-card style="width: 560px; max-width: 95vw">
        <q-card-section class="row items-center q-pb-none">
          <div class="text-h6">Programar férias automaticamente</div>
          <q-space />
          <q-btn v-close-popup flat round dense icon="close" aria-label="Fechar" />
        </q-card-section>
        <q-card-section v-if="automatica.carregando" class="text-center"><q-spinner size="32px" /></q-card-section>
        <q-card-section v-else-if="automatica.resumo">
          <p>
            Todo mundo que ainda não tem férias marcadas e tem data limite recebe uma data, sempre numa segunda-feira, saindo no
            máximo 30 dias antes da data limite e nunca antes de completar o período. Dentro dessa janela, as saídas são
            espalhadas entre os meses para evitar picos.
          </p>
          <div class="text-subtitle2">{{ automatica.resumo.total }} pessoa(s) seriam programadas</div>
          <div v-for="(n, mes) in automatica.resumo.por_mes" :key="mes" class="text-caption">{{ mes }}: {{ n }}</div>
          <p v-if="automatica.resumo.acima_da_cota" class="text-warning q-mt-sm">
            {{ automatica.resumo.acima_da_cota }} ficam em meses acima da necessidade, porque não havia mês mais vazio dentro do prazo.
          </p>
          <p v-if="automatica.resumo.atrasadas" class="text-negative">
            {{ automatica.resumo.atrasadas }} estão vencidas ou a menos de 60 dias do limite: saem na primeira segunda possível.
          </p>
          <p v-if="automatica.resumo.sem_limite" class="text-caption">
            {{ automatica.resumo.sem_limite }} sem data limite ficam de fora.
          </p>
          <p class="text-caption">As datas gravadas podem ser corrigidas depois em "Marcar férias".</p>
        </q-card-section>
        <q-card-actions align="right">
          <q-btn v-close-popup flat no-caps label="Cancelar" />
          <q-btn
            color="primary"
            no-caps
            label="Gravar as férias"
            :disable="!automatica.resumo || !automatica.resumo.total"
            :loading="carregando"
            @click="gravarAutomatica"
          />
        </q-card-actions>
      </q-card>
    </q-dialog>

    <q-dialog v-model="planilhaAberta">
      <q-card style="width: 520px; max-width: 95vw">
        <q-card-section class="row items-center q-pb-none">
          <div class="text-h6">Planilha de férias</div>
          <q-space />
          <q-btn v-close-popup flat round dense icon="close" aria-label="Fechar" />
        </q-card-section>
        <q-card-section>
          <div class="text-subtitle2">1. Baixar o modelo</div>
          <div class="text-caption q-mb-sm">
            Vem com todas as pessoas do seu acesso, a data limite e as férias já informadas (início e volta, uma linha por período).
            Corrija ou preencha e envie de volta.
          </div>
          <q-btn outline no-caps icon="download" label="Baixar modelo" href="/api/folgas/modelo" />
        </q-card-section>
        <q-separator inset />
        <q-card-section>
          <div class="text-subtitle2">2. Importar a planilha preenchida</div>
          <div class="text-caption q-mb-sm">
            Aceita só .xlsx com as colunas do modelo. Reenviar uma linha já informada não duplica nada.
          </div>
          <q-btn color="primary" no-caps icon="upload_file" label="Escolher e importar" :loading="carregando" @click="arquivo.click()" />
        </q-card-section>
      </q-card>
    </q-dialog>

    <q-dialog v-model="dialogo.aberto">
      <q-card :style="{ width: dialogo.tipo === 'ferias' ? '560px' : '460px', maxWidth: '95vw' }">
        <q-form @submit="salvar">
          <q-card-section class="text-h6">{{ TITULOS[dialogo.tipo] }}</q-card-section>
          <q-card-section class="q-gutter-sm q-pt-none">
            <q-select
              ref="seletorDePessoas"
              v-model="dialogo.chapas"
              dense
              outlined
              multiple
              use-chips
              use-input
              emit-value
              map-options
              label="Colaborador"
              :disable="dialogo.tipo === 'limite' || dialogo.tipo === 'saiu'"
              :options="pessoasFiltradas"
              :max-values="['baixada', 'programar'].includes(dialogo.tipo) ? undefined : 1"
              @filter="filtrarPessoas"
              @update:model-value="escolheuPessoa"
            />
            <template v-if="dialogo.tipo === 'baixada'">
              <q-input v-model="dialogo.retorno" dense outlined type="date" stack-label label="Último retorno" hint="Vazio: fica sem dados até informar" />
              <div class="row q-col-gutter-sm">
                <q-input
                  v-model.number="dialogo.trabalho"
                  class="col"
                  dense
                  outlined
                  type="number"
                  label="Dias trabalhando"
                />
                <q-input
                  v-model.number="dialogo.folga"
                  class="col"
                  dense
                  outlined
                  type="number"
                  label="Dias de baixada"
                />
              </div>
            </template>
            <q-input
              v-else-if="dialogo.tipo === 'programar' || dialogo.tipo === 'saiu'"
              v-model="dialogo.saida"
              dense
              outlined
              type="date"
              stack-label
              :label="dialogo.tipo === 'saiu' ? 'Saiu em' : 'Saída programada'"
              :hint="dialogo.tipo === 'saiu' ? 'O ciclo recomeça na volta' : 'Vazio apaga a programação'"
            />
            <template v-else-if="dialogo.tipo === 'ferias'">
              <div v-if="pessoaDoDialogo" class="ficha">
                <div class="ficha__topo">
                  <div>
                    <div class="ficha__nome">{{ pessoaDoDialogo.nome }}</div>
                    <div class="text-caption">
                      Chapa {{ pessoaDoDialogo.chapa }} · {{ pessoaDoDialogo.funcao || 'Sem função' }} · {{ pessoaDoDialogo.base || 'Sem base' }}
                    </div>
                  </div>
                  <SeloSituacao painel="ferias" :situacao="pessoaDoDialogo.ferias.situacao" />
                </div>
                <dl class="ficha__dados">
                  <div><dt>Data limite</dt><dd>{{ data(pessoaDoDialogo.ferias.limite) }}</dd></div>
                  <div><dt>Programar até</dt><dd>{{ data(pessoaDoDialogo.ferias.programar) }}</dd></div>
                  <div><dt>Dias restantes</dt><dd>{{ pessoaDoDialogo.ferias.dias ?? '—' }}</dd></div>
                  <div><dt>Admissão</dt><dd>{{ data(pessoaDoDialogo.admissao) }}</dd></div>
                  <div class="ficha__largo"><dt>Supervisor / responsável</dt><dd>{{ pessoaDoDialogo.supervisor || '—' }}</dd></div>
                  <div v-if="pessoaDoDialogo.ferias.inicio" class="ficha__largo">
                    <dt>{{ pessoaDoDialogo.ferias.situacao === 'em_ferias' ? 'Em férias' : 'Já marcadas' }}</dt>
                    <dd>{{ data(pessoaDoDialogo.ferias.inicio) }}, volta em {{ data(pessoaDoDialogo.ferias.volta) }}{{ pessoaDoDialogo.ferias.abono ? ', com abono' : '' }}</dd>
                  </div>
                </dl>
              </div>
              <div class="campos-ferias">
                <q-input v-model="dialogo.inicio" dense outlined type="date" stack-label label="Data de início" />
                <q-input
                  v-model.number="dialogo.dias"
                  dense
                  outlined
                  type="number"
                  min="1"
                  :max="maximoDeDias"
                  stack-label
                  label="Quantidade de dias"
                />
              </div>
              <div class="row items-center q-gutter-xs">
                <q-btn
                  v-for="n in [30, 20, 15, 10].filter(n => n <= maximoDeDias)"
                  :key="n"
                  dense
                  no-caps
                  unelevated
                  class="q-px-sm"
                  :outline="dialogo.dias !== n"
                  color="primary"
                  :label="`${n} dias`"
                  @click="dialogo.dias = n"
                />
              </div>
              <q-toggle
                :model-value="dialogo.abono"
                label="Vai haver abono (vende 10 dias e goza até 20)"
                @update:model-value="mudarAbono"
              />
              <div v-if="voltaDasFerias" class="resumo-ferias" role="status">
                Último dia de férias: <b>{{ data(vespera(voltaDasFerias)) }}</b> · Volta ao trabalho: <b>{{ data(voltaDasFerias) }}</b>
              </div>
              <div v-if="avisoDasFerias" class="aviso-ferias" role="status">{{ avisoDasFerias }}</div>
            </template>
            <q-input
              v-else
              v-model="dialogo.limite"
              dense
              outlined
              type="date"
              stack-label
              label="Data limite das férias"
              hint="Vazio apaga o que foi informado"
            />
          </q-card-section>
          <q-card-actions align="right">
            <q-btn
              v-if="dialogo.tipo === 'ferias' && dialogo.lancada"
              flat
              no-caps
              color="negative"
              :label="`Excluir férias de ${data(dialogo.lancada.split('|')[1])}`"
              :disable="salvando"
              @click="excluirFerias"
            />
            <q-space />
            <q-btn v-close-popup flat no-caps label="Cancelar" />
            <q-btn type="submit" color="primary" no-caps label="Salvar" :loading="salvando" :disable="!podeSalvar" />
          </q-card-actions>
        </q-form>
      </q-card>
    </q-dialog>
  </q-layout>
</template>

<script setup>
import { semAcento } from '../utils/texto'
import { useQuasar } from 'quasar'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CabecalhoApp from '../components/CabecalhoApp.vue'
import FiltroMultiplo from '../components/folgas/FiltroMultiplo.vue'
import GraficoSaidas from '../components/folgas/GraficoSaidas.vue'
import HorizonteFerias from '../components/folgas/HorizonteFerias.vue'
import PainelAlertas from '../components/folgas/PainelAlertas.vue'
import { STATUS, acaoDe, data, rotuloDaProgramacao, statusDe } from '../utils/alertas'
import SeloSituacao from '../components/folgas/SeloSituacao.vue'
import { LINHAS, MESES, comparativoDoMes, cotaDoMes } from '../utils/horizonteFerias'
import { PODE_VER_JORNADA, useSessao } from '../composables/useSessao'

definePage({ meta: { permissao: PODE_VER_JORNADA } })

const $q = useQuasar()
const route = useRoute()
const router = useRouter()
const { marcarSessaoExpirada } = useSessao()

const rotuloDe = (painel, id) => statusDe(painel, id).rotulo
const ordemDe = painel => Object.fromEntries(STATUS[painel].map((s, i) => [s.id, i]))

const coluna = (name, label, field, extra = {}) => ({ name, label, field, align: 'left', sortable: true, ...extra })
const PESSOA = [
  coluna('chapa', 'Chapa', 'chapa'),
  coluna('nome', 'Nome', 'nome'),
  coluna('base', 'Base', 'base'),
  coluna('funcao', 'Função', 'funcao'),
  coluna('supervisor', 'Supervisor / responsável', 'supervisor')
]
const COLUNAS = {
  baixada: [
    ...PESSOA,
    coluna('situacao', 'Situação', r => rotuloDe('baixada', r.baixada.situacao)),
    coluna('regime', 'Regime', r => `${r.baixada.trabalho} × ${r.baixada.folga}`),
    coluna('vencimento', 'Vencimento', r => r.baixada.vencimento, { format: data }),
    coluna('dias', 'Dias p/ vencer', r => r.baixada.dias ?? '—'),
    coluna('saida', 'Saída programada', r => r.baixada.saida, { format: data }),
    coluna('volta', 'Volta em', r => r.baixada.volta, { format: data }),
    coluna('programacao', 'Programação', r => rotuloDaProgramacao(r.baixada.prog_sit)),
    coluna('acao', 'Ação sugerida', r => acaoDe(r, 'baixada')),
    { name: 'acoes', label: '', field: 'chapa', align: 'right' }
  ],
  ferias: [
    ...PESSOA,
    coluna('situacao', 'Situação', r => rotuloDe('ferias', r.ferias.situacao)),
    coluna('admissao', 'Admissão', 'admissao', { format: data }),
    coluna('limite', 'Data limite', r => r.ferias.limite, { format: data }),
    coluna('programar', 'Programar até', r => r.ferias.programar, { format: data }),
    coluna('dias', 'Dias restantes', r => r.ferias.dias ?? '—'),
    coluna('inicio', 'Início', r => r.ferias.inicio, { format: data }),
    coluna('volta', 'Volta em', r => r.ferias.volta, { format: data }),
    coluna('abono', 'Abono', r => (r.ferias.abono ? 'Sim' : 'Não')),
    coluna('programacao', 'Programação', r => rotuloDaProgramacao(r.ferias.prog_sit)),
    coluna('acao', 'Ação sugerida', r => acaoDe(r, 'ferias')),
    { name: 'acoes', label: '', field: 'chapa', align: 'right' }
  ]
}
// o que sai no Excel de férias, nesta ordem
const EXCEL_DE_FERIAS = ['chapa', 'nome', 'base', 'funcao', 'limite', 'programar', 'dias', 'inicio', 'volta', 'abono', 'programacao', 'acao']
const COLUNAS_DO_GRUPO = [
  coluna('nome', 'Nome', 'nome'),
  coluna('limite', 'Data limite', r => r.ferias.limite, { format: data }),
  coluna('dias', 'Dias', r => r.ferias.dias ?? '—'),
  coluna('programar', 'Programar até', r => r.ferias.programar, { format: data }),
  coluna('inicio', 'Data programada', r => r.ferias.inicio, { format: data }),
  coluna('situacao', 'Situação', r => rotuloDe('ferias', r.ferias.situacao)),
  coluna('acao', 'Ação sugerida', r => acaoDe(r, 'ferias')),
  coluna('chapa', 'Chapa', 'chapa'),
  coluna('funcao', 'Função', 'funcao'),
  coluna('equipe', 'Equipe', 'equipe'),
  coluna('supervisor', 'Supervisor / responsável', 'supervisor')
]
// o número de dias leva a cor do status, a mesma dos cards
const corDosDias = pessoa => {
  const s = STATUS.ferias.find(x => x.id === pessoa.ferias.situacao)
  return s ? { background: s.cor, color: s.texto } : null
}
const colunasDaLista = computed(() => {
  if (ver.value?.linha !== 'programacao') return COLUNAS_DO_GRUPO
  const lista = COLUNAS_DO_GRUPO.map(c =>
    c.name === 'inicio' ? coluna('inicio', 'Data programada', r => r.dataNoMes ?? r.ferias.inicio, { format: data }) : c
  )
  const depois = lista.findIndex(c => c.name === 'inicio') + 1
  lista.splice(depois, 0, coluna('noMes', 'No mês', 'noMes'))
  return lista
})
const FILTROS = [
  { campo: 'base', rotulo: 'Base' },
  { campo: 'setor', rotulo: 'Setor' },
  { campo: 'gerente', rotulo: 'Gerente' },
  { campo: 'coordenador', rotulo: 'Coordenador' },
  { campo: 'supervisor', rotulo: 'Supervisor' },
  { campo: 'funcao', rotulo: 'Função' },
  { campo: 'equipe', rotulo: 'Equipe' }
]
const TITULOS = {
  baixada: 'Marcar baixada',
  programar: 'Programar saída',
  saiu: 'Saída realizada',
  ferias: 'Marcar férias',
  limite: 'Data limite das férias'
}

const painel = ref('ferias')
const situacao = ref('')
const programacao = ref('')
const busca = ref('')
const filtros = reactive(Object.fromEntries(FILTROS.map(f => [f.campo, []])))
const selecionadas = ref([])
// 2027 é o primeiro ano de programação de férias no sistema
const ano = ref(Math.max(2027, new Date().getFullYear()))
const ver = ref(null) // lista aberta pelos gráficos: { grupo, linha, mes, meta }
const paginacao = reactive({ baixada: { rowsPerPage: 50 }, ferias: { rowsPerPage: 50 } })
const carregando = ref(false)
const erro = ref('')
const aviso = ref('')
const arquivo = ref(null)
const planilhaAberta = ref(false)
const JSON_HEADERS = { 'Content-Type': 'application/json' }
const automatica = reactive({ aberta: false, carregando: false, resumo: null })
const dados = ref({
  pessoas: [],
  grupos_de_funcao: [],
  padrao: { trabalho: 60, folga: 7 },
  pode: { editar: false, importar: false }
})

function limparRecortes() {
  situacao.value = ''
  programacao.value = ''
}
watch(painel, () => {
  limparRecortes()
  selecionadas.value = []
  aviso.value = ''
})

const recortes = computed(() => {
  const lista = []
  if (situacao.value) {
    lista.push({ texto: rotuloDe(painel.value, situacao.value), limpar: () => (situacao.value = '') })
  }
  if (programacao.value) {
    lista.push({ texto: rotuloDaProgramacao(programacao.value), limpar: () => (programacao.value = '') })
  }
  return lista
})

// do ano passado até o último ano em que há prazo ou férias lançadas
const anos = computed(() => {
  const atual = new Date().getFullYear()
  let ultimo = atual + 2
  for (const p of dados.value.pessoas) {
    for (const dia of [p.ferias.limite, ...p.lancamentos.map(l => l[0])]) {
      if (dia) ultimo = Math.max(ultimo, Number(dia.slice(0, 4)))
    }
  }
  return Array.from({ length: ultimo - atual + 2 }, (_, i) => atual - 1 + i)
})

async function chamar(url, opcoes) {
  const resposta = await fetch(url, opcoes)
  if (resposta.status === 401) {
    marcarSessaoExpirada()
    router.replace({ path: '/login', query: { destino: route.fullPath } })
  }
  if (!resposta.ok) {
    const corpo = await resposta.json().catch(() => null)
    throw new Error(corpo?.error || corpo?.erro || `O servidor respondeu com erro ${resposta.status}.`)
  }
  return resposta
}
const emJson = corpo => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(corpo)
})

async function carregar() {
  carregando.value = true
  try {
    dados.value = await (await chamar('/api/folgas')).json()
    erro.value = ''
    return true
  } catch (e) {
    erro.value = e.message
    return false
  } finally {
    carregando.value = false
  }
}
onMounted(carregar)

// grava e devolve na hora; a lista é recarregada em seguida, sem segurar quem salvou
async function gravar(url, corpo) {
  try {
    await chamar(url, emJson(corpo))
    return true
  } catch (e) {
    erro.value = `Não foi salvo: ${e.message}`
    return false
  }
}
async function atualizarDepoisDeGravar() {
  if (!(await carregar())) {
    erro.value = `Salvo, mas a lista não atualizou (${erro.value}). Use o botão de atualizar.`
  }
}

// ---------- lista ----------

const doPainel = computed(() =>
  painel.value === 'baixada' ? dados.value.pessoas.filter(p => p.baixada) : dados.value.pessoas
)
const opcoes = computed(() =>
  Object.fromEntries(
    FILTROS.map(f => [
      f.campo,
      [...new Set(doPainel.value.map(p => p[f.campo]).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'pt-BR'))
    ])
  )
)
const filtradas = computed(() => {
  const termo = semAcento(busca.value)
  return doPainel.value.filter(
    p =>
      FILTROS.every(f => !filtros[f.campo].length || filtros[f.campo].includes(p[f.campo])) &&
      (!termo || semAcento(`${p.chapa} ${p.nome}`).includes(termo))
  )
})
// o mais urgente primeiro
const linhas = computed(() => {
  const chave = painel.value
  const ordem = ordemDe(chave)
  const quando = p => (chave === 'baixada' ? p.baixada.vencimento : p.ferias.limite) || '9999'
  return filtradas.value
    .filter(p => !situacao.value || p[chave].situacao === situacao.value)
    .filter(p => !programacao.value || p[chave].prog_sit === programacao.value)
    .sort((a, b) => ordem[a[chave].situacao] - ordem[b[chave].situacao] || quando(a).localeCompare(quando(b)))
})

const subtitulo = computed(() => {
  const hoje = `Data de referência: ${data(dados.value.hoje)}`
  return painel.value === 'baixada'
    ? `${hoje} · ${doPainel.value.length} marcados na baixada, de ${dados.value.pessoas.length} colaboradores`
    : `${hoje} · ${dados.value.pessoas.length} colaboradores`
})

function abrirPessoa(pessoa) {
  if (!dados.value.pode.editar) {
    busca.value = pessoa.chapa
  } else if (painel.value === 'baixada') {
    abrirProgramar([pessoa])
  } else {
    abrirFerias(pessoa)
  }
}
function filtrarPorGestor(campo, nome) {
  const jaEscolhido = filtros[campo].length === 1 && filtros[campo][0] === nome
  filtros[campo] = jaEscolhido ? [] : [nome]
}
// quem vence primeiro no topo; sem data limite no fim
const porPrazo = (a, b) =>
  (a.ferias.limite || '9999').localeCompare(b.ferias.limite || '9999') || a.nome.localeCompare(b.nome, 'pt-BR')

// clique na linha Necessidade: o que precisa sair no mês contra o que está programado
const comparativo = computed(() => {
  if (ver.value?.linha !== 'programacao') return null
  const { grupo, mes, meta } = ver.value
  const pessoas = filtradas.value.filter(p => !grupo || p.grupo_funcao === grupo)
  // no total, a cota é a soma das cotas de cada função (como na tabela)
  const tamanhos = {}
  for (const p of pessoas) tamanhos[p.grupo_funcao] = (tamanhos[p.grupo_funcao] || 0) + 1
  const cota = m => Object.values(tamanhos).reduce((a, n) => a + cotaDoMes(n, m), 0)
  return comparativoDoMes(pessoas, ano.value, mes, meta, cota, dados.value.hoje)
})

const daLista = computed(() => {
  if (!ver.value) return []
  if (comparativo.value) return comparativo.value.lista
  const { grupo, linha, mes } = ver.value
  return filtradas.value
    .filter(p => !grupo || p.grupo_funcao === grupo)
    .filter(p => {
      if (!linha) return true
      return LINHAS[linha](p, ano.value, mes)
    })
    .sort(porPrazo)
})

const cabecalhoDaLista = computed(() => {
  if (!ver.value) return { titulo: '', detalhe: '' }
  const { grupo, linha, mes, meta } = ver.value
  const nome = grupo || 'Todas as funções'
  const quando = `${MESES[mes - 1]}/${ano.value}`
  const quantos = `${daLista.value.length} pessoa(s), do prazo mais crítico ao mais folgado`
  if (linha === 'programacao') {
    const { programados, saldo } = comparativo.value
    const diferenca = saldo > 0 ? `${saldo} acima` : saldo < 0 ? `faltam ${-saldo}` : 'na medida'
    return { titulo: `${nome} · necessidade de ${quando}`, detalhe: `Necessidade: ${meta} · Programados: ${programados} · ${diferenca}` }
  }
  const assunto = { saem: 'saem de férias', vencimento: 'vencem' }[linha]
  return { titulo: assunto ? `${nome} · ${assunto} em ${quando}` : nome, detalhe: quantos }
})

const temFiltro = computed(() => Boolean(busca.value) || FILTROS.some(f => filtros[f.campo].length))
function limparFiltros() {
  busca.value = ''
  for (const f of FILTROS) filtros[f.campo] = []
}

const marcadas = computed(() => selecionadas.value)

// ---------- diálogo ----------

const dialogo = reactive({ aberto: false, tipo: 'baixada', chapas: [] })
const termoDaPessoa = ref('')
// depois de escolher, a lista fecha: aberta, ela cobre o botão Salvar e o 1º clique só a fecharia
const seletorDePessoas = ref(null)
const opcoesDePessoas = computed(() =>
  dados.value.pessoas.map(p => ({ value: p.chapa, label: `${p.chapa} · ${p.nome}` }))
)
const pessoasFiltradas = computed(() => {
  const termo = semAcento(termoDaPessoa.value)
  return opcoesDePessoas.value.filter(o => !termo || semAcento(o.label).includes(termo)).slice(0, 60)
})
function filtrarPessoas(valor, atualizar) {
  atualizar(() => {
    termoDaPessoa.value = valor
  })
}

function abrir(tipo, extra) {
  termoDaPessoa.value = ''
  Object.assign(dialogo, { aberto: true, tipo, ...extra })
}
function abrirBaixada(pessoas) {
  const atual = pessoas.length === 1 ? pessoas[0].baixada : null
  abrir('baixada', {
    chapas: pessoas.map(p => p.chapa),
    retorno: atual ? atual.retorno || '' : dados.value.hoje,
    trabalho: atual?.trabalho || dados.value.padrao.trabalho,
    folga: atual?.folga || dados.value.padrao.folga
  })
}
function abrirProgramar(pessoas) {
  const atual = pessoas.length === 1 ? pessoas[0].baixada : null
  abrir('programar', { chapas: pessoas.map(p => p.chapa), saida: atual?.programada || '' })
}
function abrirSaida(pessoa) {
  abrir('saiu', { chapas: [pessoa.chapa], saida: dados.value.hoje })
}
// o que o diálogo mostra e sugere para a pessoa
function feriasDe(pessoa) {
  // quem já tem a saída marcada para a frente: o diálogo traz essa data e a nova substitui a antiga
  const f = pessoa?.ferias
  // (inclusive a marcada para depois do prazo, que não aparece como "programada")
  const marcada = Boolean(f?.inicio) && f.inicio > dados.value.hoje
  return {
    inicio: marcada ? f.inicio : '',
    dias: marcada ? diasEntre(f.inicio, f.volta) : 30,
    abono: marcada && f.abono,
    substitui: marcada ? `${pessoa.chapa}|${f.inicio}|FER` : '',
    // as que podem ser excluídas: a próxima ou a que está em curso
    lancada: f?.inicio ? `${pessoa.chapa}|${f.inicio}|FER` : ''
  }
}
function abrirFerias(pessoa) {
  abrir('ferias', { chapas: pessoa ? [pessoa.chapa] : [], ...feriasDe(pessoa) })
}
// trocar a pessoa dentro do diálogo traz as férias que ela já tem
function escolheuPessoa() {
  seletorDePessoas.value?.hidePopup()
  if (dialogo.tipo === 'ferias') Object.assign(dialogo, feriasDe(pessoaDoDialogo.value))
}

const pessoaDoDialogo = computed(() => dados.value.pessoas.find(p => p.chapa === dialogo.chapas?.[0]))
const maximoDeDias = computed(() => (dialogo.abono ? 20 : 30))
const diasValidos = computed(() => Number.isInteger(dialogo.dias) && dialogo.dias >= 1 && dialogo.dias <= maximoDeDias.value)
const voltaDasFerias = computed(() => (dialogo.inicio && diasValidos.value ? somarDias(dialogo.inicio, dialogo.dias) : ''))
const avisoDasFerias = computed(() => {
  if (dialogo.dias && !diasValidos.value) return `Informe de 1 a ${maximoDeDias.value} dias.`
  const limite = pessoaDoDialogo.value?.ferias.limite
  if (!voltaDasFerias.value || !limite) return ''
  if (dialogo.inicio > limite) return `Começa depois da data limite (${data(limite)}).`
  return vespera(voltaDasFerias.value) > limite ? `Termina depois da data limite (${data(limite)}).` : ''
})
function mudarAbono(sim) {
  dialogo.abono = sim
  if (sim && dialogo.dias > 20) dialogo.dias = 20
  else if (!sim && dialogo.dias === 20) dialogo.dias = 30
}
function abrirLimite(pessoa) {
  abrir('limite', { chapas: [pessoa.chapa], limite: pessoa.ferias.limite || '' })
}

const podeSalvar = computed(() => {
  if (!dialogo.chapas?.length) return false
  if (dialogo.tipo === 'baixada') return dialogo.trabalho > 0 && dialogo.folga > 0
  if (dialogo.tipo === 'saiu') return Boolean(dialogo.saida)
  if (dialogo.tipo === 'ferias') return Boolean(voltaDasFerias.value)
  return true
})

// o cadastro guarda o último dia de férias; a volta é o dia seguinte
function somarDias(iso, n) {
  const dia = new Date(`${iso}T12:00:00Z`)
  dia.setUTCDate(dia.getUTCDate() + n)
  return dia.toISOString().slice(0, 10)
}
const vespera = iso => somarDias(iso, -1)
const diasEntre = (inicio, volta) => Math.round((Date.parse(volta) - Date.parse(inicio)) / 864e5)

const salvando = ref(false)
async function salvar() {
  if (salvando.value) return
  salvando.value = true
  try {
    await gravarDoDialogo()
  } finally {
    salvando.value = false
  }
}

async function gravarDoDialogo() {
  const { tipo, chapas } = dialogo
  let gravou
  if (tipo === 'baixada') {
    const { retorno, trabalho, folga } = dialogo
    gravou = await gravar('/api/folgas', { acao: 'baixada', chapas, retorno, trabalho, folga })
  } else if (tipo === 'programar' || tipo === 'saiu') {
    gravou = await gravar('/api/folgas', { acao: tipo, chapas: [chapas].flat(), saida: dialogo.saida || '' })
  } else if (tipo === 'ferias') {
    gravou = await gravar('/api/cadastros', {
      acao: 'ausencia',
      chapa: [chapas].flat()[0],
      tipo: 'FER',
      inicio: dialogo.inicio,
      fim: vespera(voltaDasFerias.value),
      abono: dialogo.abono,
      substitui: dialogo.substitui || ''
    })
  } else {
    gravou = await gravar('/api/folgas', { acao: 'limite', chapa: [chapas].flat()[0], limite: dialogo.limite || '' })
  }
  if (gravou) {
    dialogo.aberto = false
    selecionadas.value = []
    await atualizarDepoisDeGravar()
  }
}

function excluirFerias() {
  const id = dialogo.lancada
  $q.dialog({
    title: 'Excluir férias',
    message: `As férias marcadas para ${data(id.split('|')[1])} deixam de existir. Excluir?`,
    cancel: true
  }).onOk(async () => {
    if (await gravar('/api/cadastros', { acao: 'excluir_ausencia', id })) {
      dialogo.aberto = false
      await atualizarDepoisDeGravar()
    }
  })
}

function tirar(pessoa) {
  $q.dialog({
    title: 'Tirar da baixada',
    message: `${pessoa.nome} deixa de ser acompanhado na baixada.`,
    cancel: true
  }).onOk(async () => {
    if (await gravar('/api/folgas', { acao: 'sem_baixada', chapas: [pessoa.chapa] })) await atualizarDepoisDeGravar()
  })
}

// ---------- planilhas ----------

async function abrirAutomatica() {
  Object.assign(automatica, { aberta: true, carregando: true, resumo: null })
  try {
    const r = await (await chamar('/api/folgas/programar-ferias', { method: 'POST', headers: JSON_HEADERS, body: JSON.stringify({}) })).json()
    automatica.resumo = r.resumo
  } catch (e) {
    automatica.aberta = false
    erro.value = e.message
  } finally {
    automatica.carregando = false
  }
}

async function gravarAutomatica() {
  carregando.value = true
  try {
    const r = await (
      await chamar('/api/folgas/programar-ferias', { method: 'POST', headers: JSON_HEADERS, body: JSON.stringify({ aplicar: true }) })
    ).json()
    automatica.aberta = false
    await carregar()
    aviso.value = `${r.resumo.total} férias programadas.`
  } catch (e) {
    erro.value = e.message
  } finally {
    carregando.value = false
  }
}

async function importar(evento) {
  const escolhido = evento.target.files[0]
  evento.target.value = ''
  if (!escolhido) return
  planilhaAberta.value = false
  const corpo = new FormData()
  corpo.append('arquivo', escolhido)
  carregando.value = true
  try {
    const r = await (await chamar('/api/folgas/importar', { method: 'POST', body: corpo })).json()
    await carregar()
    aviso.value = [
      `Importado: ${r.limites} data(s) limite e ${r.ferias} férias.`,
      r.total_recusadas ? `${r.total_recusadas} linha(s) ficaram de fora:` : '',
      ...r.recusadas.slice(0, 10)
    ]
      .filter(Boolean)
      .join('\n')
  } catch (e) {
    erro.value = e.message
  } finally {
    carregando.value = false
  }
}

async function excel() {
  const todas = COLUNAS[painel.value]
  const colunas = painel.value === 'ferias'
    ? EXCEL_DE_FERIAS.map(nome => todas.find(c => c.name === nome))
    : todas.filter(c => c.name !== 'acoes')
  const corpo = {
    painel: painel.value,
    colunas: colunas.map(c => c.label),
    linhas: linhas.value.map(r =>
      colunas.map(c => {
        const valor = typeof c.field === 'function' ? c.field(r) : r[c.field]
        // número vai como número, para o Excel ordenar e somar
        return typeof valor === 'number' ? valor : String((c.format ? c.format(valor) : valor) ?? '')
      })
    )
  }
  try {
    const resposta = await chamar('/api/folgas/excel', emJson(corpo))
    const link = document.createElement('a')
    link.href = URL.createObjectURL(await resposta.blob())
    link.download = `${painel.value}.xlsx`
    link.click()
    URL.revokeObjectURL(link.href)
  } catch (e) {
    erro.value = e.message
  }
}
</script>

<style scoped>
.abas-pill {
  padding: 3px;
  background: rgba(128, 128, 128, 0.14);
}
/* fica logo abaixo do cabeçalho enquanto a página rola */
.barra-fixa {
  position: sticky;
  top: 64px;
  z-index: 10;
}
.filtros {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(118px, 1fr));
  gap: 8px;
}
.filtros__busca {
  grid-column: span 2;
}
.filtros .filtro {
  width: 100%;
  min-width: 0;
}
.ficha {
  padding: 12px;
  border-radius: 10px;
  background: color-mix(in srgb, var(--q-primary, #711424) 7%, transparent);
}
.campos-ferias {
  display: grid;
  grid-template-columns: 3fr 2fr;
  gap: 8px;
}
.aviso-ferias {
  padding: 8px 12px;
  border-radius: 8px;
  background: #ffe8b3;
  color: #5c3b00;
  font-weight: 600;
}
.ficha__topo {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}
.ficha__nome {
  font-size: 16px;
  font-weight: 700;
}
.ficha__dados {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
  gap: 8px 12px;
  margin: 10px 0 0;
}
.ficha__largo {
  grid-column: 1 / -1;
}
.ficha__dados dt {
  font-size: 12px;
  color: var(--tinta-fraca);
}
.ficha__dados dd {
  margin: 0;
  font-weight: 600;
}
/* no celular a barra ocuparia a tela toda */
@media (max-width: 599px) {
  .barra-fixa {
    position: static;
  }
}
</style>

<style>
/* Visual da página Folgas e Férias: mesma linguagem da Horas Extras (pílulas, faixa no topo dos cartões, tabela com cabeçalho em faixa) */
.dias-status {
  display: inline-block;
  min-width: 44px;
  padding: 2px 8px;
  border-radius: 6px;
  font-weight: 700;
  text-align: center;
}
.pagina-folgas .cartao-painel.q-card:not(.indicador):not(.destaque):not(.barra-fixa) {
  border-top: 4px solid var(--q-primary, #711424);
  background: linear-gradient(180deg, color-mix(in srgb, var(--q-primary, #711424) 6%, var(--superficie)) 0, var(--superficie) 110px);
}
.pagina-folgas .q-field--outlined .q-field__control {
  border-radius: 999px;
}
.pagina-folgas .filtros__busca .q-field__control {
  padding-left: 6px;
}
.pagina-folgas .abas-pill .q-btn {
  border-radius: 999px;
}
.pagina-folgas .q-table thead th {
  background: color-mix(in srgb, currentColor 7%, var(--superficie));
  color: var(--tinta-fraca);
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.pagina-folgas .q-table tbody tr:hover td {
  background: color-mix(in srgb, var(--q-primary, #711424) 6%, transparent);
}
.pagina-folgas .q-chip {
  border-radius: 999px;
}
</style>
