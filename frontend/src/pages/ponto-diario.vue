<template>
  <q-layout view="hHh Lpr lFf">
    <CabecalhoApp titulo="Ponto Diário" :carregando="carregando" @atualizar="carregar()" />

    <q-page-container>
      <q-page class="q-pa-md">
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
                { label: 'Dia', value: 'dia' },
                { label: `Sugestões (${comSugestao.length})`, value: 'sugestoes' }
              ]"
            />
            <q-space />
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
              @update:model-value="v => v && carregar(v)"
            />
            <q-btn flat round dense icon="chevron_right" aria-label="Próximo dia" :disable="!podeAvancar" @click="mover(1)" />
            <q-btn v-if="temFiltro" flat no-caps icon="filter_alt_off" label="Limpar filtros" @click="limparFiltros" />
          </div>
          <div class="filtros">
            <q-input v-model="busca" class="filtros__busca" dense outlined clearable debounce="250" label="Buscar por chapa ou nome" />
            <FiltroMultiplo v-for="f in FILTROS" :key="f.campo" v-model="filtros[f.campo]" :rotulo="f.rotulo" :opcoes="opcoes[f.campo]" />
          </div>
        </q-card>

        <q-banner v-if="erro" dense rounded class="bg-red-2 text-red-10 q-mb-sm">{{ erro }}</q-banner>
        <q-banner v-if="dados.dia === null && !carregando && !erro" dense rounded class="bg-orange-2 text-orange-10 q-mb-sm">
          Ainda não há batidas carregadas. A carga é feita na aba Horas Extras.
        </q-banner>

        <template v-if="painel === 'dia'">
          <div class="cartoes q-mb-md">
            <q-card class="cartao-painel q-pa-md">
              <div class="rotulo">Com batidas no dia</div>
              <div class="numero">{{ filtradas.length }}</div>
              <div class="text-caption">{{ dataBR(dados.dia) }}</div>
            </q-card>
            <q-card class="cartao-painel q-pa-md">
              <div class="rotulo">Com alerta</div>
              <div class="numero">{{ totalComAlerta }}</div>
              <div class="text-caption">{{ filtradas.length ? Math.round((100 * totalComAlerta) / filtradas.length) : 0 }}% do dia</div>
            </q-card>
            <q-card class="cartao-painel q-pa-md">
              <div class="rotulo">Alertas graves (CLT)</div>
              <div class="numero" :class="{ grave: totalGraves }">{{ totalGraves }}</div>
              <div class="text-caption">jornada, intervalo, descanso</div>
            </q-card>
          </div>

          <q-card class="cartao-painel q-pa-md q-mb-md">
            <div class="cartao-painel__titulo">Alertas do dia</div>
            <div class="text-caption q-mb-sm">Clique para filtrar a lista.</div>
            <div class="row q-gutter-xs">
              <q-chip
                v-for="c in codigosDoDia"
                :key="c.codigo"
                clickable
                :color="codigo === c.codigo ? 'primary' : GRAVES.has(c.codigo) ? 'red-2' : 'orange-2'"
                :text-color="codigo === c.codigo ? 'white' : GRAVES.has(c.codigo) ? 'red-10' : 'orange-10'"
                @click="codigo = codigo === c.codigo ? '' : c.codigo"
              >
                {{ dados.artigos?.[c.codigo] || c.codigo }}: <b class="q-ml-xs">{{ c.n }}</b>
              </q-chip>
              <span v-if="!codigosDoDia.length" class="text-caption">Nenhum alerta neste dia.</span>
            </div>
          </q-card>

          <div class="row items-center q-gutter-sm q-mb-xs">
            <div class="cartao-painel__titulo">Espelho do dia</div>
            <q-chip v-if="codigo" removable color="primary" text-color="white" @remove="codigo = ''">
              {{ dados.artigos?.[codigo] }}
            </q-chip>
            <q-toggle v-model="soAlerta" dense label="Só com alerta" />
            <div class="text-caption">{{ linhas.length }} pessoa(s)</div>
          </div>

          <q-table
            v-model:pagination="paginacao"
            class="cartao-painel q-card"
            flat
            dense
            row-key="chapa"
            :rows="linhas"
            :columns="COLUNAS"
            :rows-per-page-options="[25, 50, 100, 0]"
            no-data-label="Ninguém com batidas neste dia e estes filtros."
            @row-click="(_, pessoa) => (aberta = pessoa)"
          >
            <template #body-cell-alertas="{ row }">
              <q-td>
                <span
                  v-for="a in row.alertas"
                  :key="a.codigo"
                  class="selo"
                  :class="a.nivel"
                  :title="a.detalhe"
                >{{ dados.artigos?.[a.codigo] || a.codigo }}</span>
                <span v-if="!row.alertas.length" class="text-caption">—</span>
              </q-td>
            </template>
          </q-table>
        </template>

        <template v-else>
          <div class="text-caption q-mb-sm">
            Propostas para os dias seguintes a {{ dataBR(dados.dia) }}, para ninguém passar do limite da CLT. Quem aprova é o
            supervisor, que ajusta na Escala do mês.
          </div>
          <q-table
            class="cartao-painel q-card"
            flat
            dense
            row-key="chapa"
            :rows="comSugestao"
            :columns="COLUNAS_SUGESTAO"
            :rows-per-page-options="[25, 50, 100, 0]"
            no-data-label="Nenhuma sugestão para estes filtros."
            @row-click="(_, pessoa) => (aberta = pessoa)"
          />
        </template>
      </q-page>
    </q-page-container>

    <q-dialog :model-value="aberta !== null" @update:model-value="aberta = null">
      <q-card v-if="aberta" style="width: 720px; max-width: 96vw">
        <q-card-section class="row items-center q-pb-sm">
          <div>
            <div class="text-h6">{{ aberta.nome }}</div>
            <div class="text-caption">{{ aberta.chapa }} · {{ aberta.funcao }} · {{ aberta.supervisor }}</div>
          </div>
          <q-space />
          <q-btn v-close-popup flat round dense icon="close" aria-label="Fechar" />
        </q-card-section>
        <q-card-section v-if="aberta.sugestoes.length" class="q-pt-none">
          <div class="text-subtitle2">Sugestões de ajuste</div>
          <div v-for="s in aberta.sugestoes" :key="s.tipo" class="sugestao">
            <b>{{ s.texto }}</b>
            <div class="text-caption">{{ s.motivo }}</div>
          </div>
        </q-card-section>
        <q-card-section class="q-pt-none">
          <div class="text-subtitle2">Últimos dias</div>
          <q-markup-table flat dense>
            <thead>
              <tr><th class="text-left">Dia</th><th class="text-left">Previsto</th><th class="text-left">Batidas</th><th class="text-left">Alertas</th></tr>
            </thead>
            <tbody>
              <tr v-for="h in aberta.historico" :key="h.data" :class="{ destaque: h.data === dados.dia }">
                <td>{{ dataBR(h.data) }}</td>
                <td>{{ previsto(h.previsto) }}</td>
                <td>{{ batidas(h.batidas) }}</td>
                <td>{{ h.alertas.map(c => dados.artigos?.[c] || c).join('; ') || '—' }}</td>
              </tr>
            </tbody>
          </q-markup-table>
        </q-card-section>
      </q-card>
    </q-dialog>
  </q-layout>
</template>

<script setup>
import { semAcento } from '../utils/texto'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CabecalhoApp from '../components/CabecalhoApp.vue'
import FiltroMultiplo from '../components/folgas/FiltroMultiplo.vue'
import { PODE_VER_JORNADA, useSessao } from '../composables/useSessao'

definePage({ meta: { permissao: PODE_VER_JORNADA } })

const route = useRoute()
const router = useRouter()
const { marcarSessaoExpirada } = useSessao()

const GRAVES = new Set(['jornada_longa', 'extra_acima', 'sem_intervalo', 'interjornada', 'dias_seguidos'])
const FILTROS = [
  { campo: 'base', rotulo: 'Base' },
  { campo: 'setor', rotulo: 'Setor' },
  { campo: 'supervisor', rotulo: 'Supervisor' },
  { campo: 'funcao', rotulo: 'Função' },
  { campo: 'equipe', rotulo: 'Equipe' }
]

const dataBR = iso => (iso ? iso.split('-').reverse().join('/') : '—')
const hhmm = m => {
  const dia = m >= 1440 ? ' (+1)' : ''
  const v = m % 1440
  return `${String(Math.floor(v / 60)).padStart(2, '0')}:${String(v % 60).padStart(2, '0')}${dia}`
}
const duracao = m => (m === null || m === undefined ? '—' : `${m < 0 ? '-' : ''}${Math.floor(Math.abs(m) / 60)}h${String(Math.abs(m) % 60).padStart(2, '0')}`)
const batidas = lista => (lista.length ? lista.map(hhmm).join(' · ') : '—')
const previsto = s => {
  const partes = []
  if (s[0] && s[1]) partes.push(`${hhmm(s[0])}–${hhmm(s[1])}`)
  if (s[2] && s[3]) partes.push(`${hhmm(s[2])}–${hhmm(s[3])}`)
  return partes.join(' · ') || '—'
}

const coluna = (name, label, field, extra = {}) => ({ name, label, field, align: 'left', sortable: true, ...extra })
const COLUNAS = [
  coluna('chapa', 'Chapa', 'chapa'),
  coluna('nome', 'Nome', 'nome'),
  coluna('funcao', 'Função', 'funcao'),
  coluna('supervisor', 'Supervisor', 'supervisor'),
  coluna('previsto', 'Previsto', r => previsto(r.previsto), { sortable: false }),
  coluna('batidas', 'Batidas', r => batidas(r.batidas), { sortable: false }),
  coluna('trabalhado', 'Trabalhado', r => duracao(r.trabalhado), { sort: (_a, _b, x, y) => (x.trabalhado ?? -1) - (y.trabalhado ?? -1) }),
  coluna('saldo', 'Saldo', r => duracao(r.saldo)),
  coluna('alertas', 'Alertas', r => r.alertas.length, { sortable: true })
]
const COLUNAS_SUGESTAO = [
  coluna('chapa', 'Chapa', 'chapa'),
  coluna('nome', 'Nome', 'nome'),
  coluna('supervisor', 'Supervisor', 'supervisor'),
  coluna('sugestao', 'Sugestão', r => r.sugestoes.map(s => s.texto).join('; ')),
  coluna('motivo', 'Motivo (CLT)', r => r.sugestoes.map(s => s.motivo).join(' '), { sortable: false })
]

const painel = ref('dia')
const busca = ref('')
const soAlerta = ref(false)
const codigo = ref('')
const filtros = reactive(Object.fromEntries(FILTROS.map(f => [f.campo, []])))
const aberta = ref(null)
const paginacao = ref({ rowsPerPage: 50, sortBy: 'alertas', descending: true })
const carregando = ref(false)
const erro = ref('')
const dados = ref({ dia: null, de: null, ate: null, pessoas: [], resumo: {}, artigos: {} })

async function carregar(dia) {
  carregando.value = true
  try {
    const resposta = await fetch(`/api/ponto-diario${dia ? `?dia=${dia}` : ''}`)
    if (resposta.status === 401) {
      marcarSessaoExpirada()
      router.replace({ path: '/login', query: { destino: route.fullPath } })
    }
    const corpo = await resposta.json().catch(() => null)
    if (!resposta.ok) throw new Error(corpo?.erro || corpo?.error || `O servidor respondeu com erro ${resposta.status}.`)
    dados.value = corpo
    erro.value = ''
  } catch (e) {
    erro.value = e.message
  } finally {
    carregando.value = false
  }
}
onMounted(() => carregar())

function mover(passo) {
  const d = new Date(`${dados.value.dia}T12:00:00Z`)
  d.setUTCDate(d.getUTCDate() + passo)
  carregar(d.toISOString().slice(0, 10))
}
const podeVoltar = computed(() => Boolean(dados.value.dia && dados.value.dia > dados.value.de))
const podeAvancar = computed(() => Boolean(dados.value.dia && dados.value.dia < dados.value.ate))

const opcoes = computed(() =>
  Object.fromEntries(
    FILTROS.map(f => [
      f.campo,
      [...new Set(dados.value.pessoas.map(p => p[f.campo]).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'pt-BR'))
    ])
  )
)
const filtradas = computed(() => {
  const termo = semAcento(busca.value)
  return dados.value.pessoas.filter(
    p =>
      FILTROS.every(f => !filtros[f.campo].length || filtros[f.campo].includes(p[f.campo])) &&
      (!termo || semAcento(`${p.chapa} ${p.nome}`).includes(termo))
  )
})
const linhas = computed(() =>
  filtradas.value
    .filter(p => !codigo.value || p.alertas.some(a => a.codigo === codigo.value))
    .filter(p => !soAlerta.value || p.alertas.length)
)
const comSugestao = computed(() => filtradas.value.filter(p => p.sugestoes.length))
const totalComAlerta = computed(() => filtradas.value.filter(p => p.alertas.length).length)
const totalGraves = computed(() => filtradas.value.filter(p => p.alertas.some(a => a.nivel === 'grave')).length)
const codigosDoDia = computed(() => {
  const n = {}
  for (const p of filtradas.value) for (const a of p.alertas) n[a.codigo] = (n[a.codigo] || 0) + 1
  return Object.entries(n)
    .map(([c, qtd]) => ({ codigo: c, n: qtd }))
    .sort((a, b) => Number(GRAVES.has(b.codigo)) - Number(GRAVES.has(a.codigo)) || b.n - a.n)
})

const temFiltro = computed(() => Boolean(busca.value) || FILTROS.some(f => filtros[f.campo].length))
function limparFiltros() {
  busca.value = ''
  for (const f of FILTROS) filtros[f.campo] = []
}
</script>

<style scoped>
.abas-pill {
  padding: 3px;
  background: rgba(128, 128, 128, 0.14);
}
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
.cartoes {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 12px;
}
.rotulo {
  font-size: 12px;
  font-weight: 700;
  opacity: 0.75;
}
.numero {
  font-size: 34px;
  font-weight: 800;
  line-height: 1.1;
}
.numero.grave {
  color: #c00000;
}
.selo {
  display: inline-block;
  margin: 1px 4px 1px 0;
  padding: 1px 8px;
  border-radius: 10px;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}
.selo.grave {
  background: #fde0e0;
  color: #8a0000;
}
.selo.atencao {
  background: #fff0cc;
  color: #7a5200;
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
}
</style>
