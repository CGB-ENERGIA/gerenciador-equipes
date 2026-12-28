<template>
  <div>
    <q-card class="cartao-painel q-pa-md q-mb-md">
      <div class="row items-center q-gutter-md">
        <q-btn flat round dense icon="close" aria-label="Fechar a marcação" title="Fechar a marcação" @click="$emit('fechar')" />
        <div>
          <div class="cartao-painel__titulo">Folga trabalhada em {{ dataBR(dia) }} ({{ semana(dia) }})</div>
          <div class="text-caption">Escolha o dia em que cada um vai folgar no lugar. Precisa ser um dia previsto de trabalho e sem batida, em {{ mes }}. Pode ser um dia que já passou.</div>
        </div>
        <q-space />
        <div v-if="pessoas.length > 1 && podem.length" class="row items-center q-gutter-sm">
          <q-input v-model="paraTodos" dense outlined type="date" stack-label label="Mesma data para todos" style="width: 190px" :min="de" :max="ate" />
          <q-btn outline no-caps color="primary" class="acao" label="Aplicar" :disable="!paraTodos" @click="aplicarATodos" />
        </div>
      </div>
    </q-card>

    <q-banner v-if="erro" dense rounded class="bg-red-2 text-red-10 q-mb-md" role="alert">{{ erro }}</q-banner>
    <q-banner v-if="feitas" dense rounded class="bg-green-2 text-green-10 q-mb-md" role="status">
      {{ feitas }} folga(s) marcada(s). A Escala, o Ponto Diário e as Horas Extras já usam a mudança, sem confirmar a jornada de novo.
      <b v-if="comErro.length">{{ comErro.length }} não {{ comErro.length > 1 ? 'foram marcadas' : 'foi marcada' }}: o motivo está em vermelho na linha.</b>
    </q-banner>

    <div v-if="carregando && !pessoas.length" class="row items-center q-gutter-sm q-pa-md" role="status">
      <q-spinner color="primary" size="24px" /><span>Buscando a escala…</span>
    </div>
    <q-card v-else-if="pessoas.length" class="cartao-painel q-pa-sm">
      <div class="rolagem">
        <table>
          <thead>
            <tr>
              <th scope="col">Colaborador</th>
              <th scope="col">Dia trabalhado: {{ curta(dia) }}</th>
              <th scope="col">Nova folga</th>
              <th scope="col">Como fica a Escala</th>
              <th scope="col"><span class="so-leitor">Tirar da lista</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in pessoas" :key="p.chapa">
              <th scope="row">
                {{ p.nome }}<small>{{ p.chapa }} · {{ p.funcao }}{{ p.equipe ? ` · ${p.equipe}` : '' }}</small>
              </th>
              <td>{{ p.batidas.length ? p.batidas.map(hora).join(' · ') : 'Sem batida' }}</td>
              <td>
                <q-input
                  v-if="!p.motivo && !p.feita"
                  v-model="datas[p.chapa]"
                  dense
                  outlined
                  type="date"
                  style="width: 170px"
                  :min="de"
                  :max="ate"
                  :error="Boolean(datas[p.chapa] && motivoDe(p))"
                  hide-bottom-space
                  :aria-label="`Nova folga de ${p.nome}`"
                />
                <b v-else-if="p.feita">{{ dataBR(p.feita) }} ({{ semana(p.feita) }})</b>
                <span v-else>—</span>
              </td>
              <td>
                <span v-if="p.feita" class="certo"><q-icon name="check_circle" size="18px" /> Folga marcada</span>
                <span v-else-if="p.motivo" class="ruim"><q-icon name="block" size="18px" /> {{ p.motivo }}</span>
                <span v-else-if="datas[p.chapa] && motivoDe(p)" class="ruim" role="alert"><q-icon name="error" size="18px" /> {{ motivoDe(p) }}</span>
                <template v-if="!p.motivo && !(datas[p.chapa] && motivoDe(p))">
                  <span v-for="t in trocasDe(p)" :key="t.data" class="troca">
                    <span class="troca__dia">{{ curta(t.data) }}</span>
                    <span class="cod cod--antes" :class="`cod--${t.antes}`" :title="`Era ${NOMES[t.antes] || t.antes}`">{{ t.antes }}</span>
                    <q-icon name="arrow_forward" size="16px" aria-label="passa a ser" />
                    <span class="cod" :class="`cod--${t.depois}`"><b>{{ t.depois }}</b> {{ NOMES[t.depois] }}</span>
                  </span>
                  <span v-for="a in avisosDe(p)" :key="a" class="aviso" role="status"><q-icon name="warning" size="18px" /> {{ a }}</span>
                </template>
              </td>
              <td><q-btn v-if="!p.feita" flat round dense icon="close" :aria-label="`Tirar ${p.nome} da lista`" @click="tirar(p)" /></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="row items-center q-gutter-md q-pa-sm">
        <div class="text-caption">{{ resumo }}</div>
        <q-space />
        <q-btn unelevated no-caps color="primary" icon="event_available" :label="`Confirmar marcação (${prontas.length})`" :disable="!prontas.length" :loading="gravando" @click="confirmar" />
      </div>
    </q-card>
  </div>
</template>

<script setup>
// Marcação de folga: troca o dia de folga trabalhado por outro dia, na Escala (ponto/marcacao_folga.py).
// Fica na aba Folgas marcadas do Ponto Diário, com quem foi escolhido no Espelho do dia.
import { computed, onMounted, reactive, ref } from 'vue'
import { useEnviar } from '../../composables/useEnviar'

const props = defineProps({
  dia: { type: String, required: true }, // o dia de folga trabalhado
  chapas: { type: Array, required: true }
})
const emit = defineEmits(['mudou', 'fechar'])
const enviar = useEnviar()
let chapas = [...props.chapas]

const de = ref('')
const ate = ref('')
const pessoas = ref([])
const datas = reactive({})
const paraTodos = ref('')
const carregando = ref(false)
const gravando = ref(false)
const erro = ref('')
const feitas = ref(0)

const dataBR = iso => iso.split('-').reverse().join('/')
const curta = iso => dataBR(iso).slice(0, 5)
const semana = iso => ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'][new Date(`${iso}T12:00:00Z`).getUTCDay()]
const hora = m => `${String(Math.floor((m % 1440) / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}${m >= 1440 ? ' (+1)' : ''}`

const mes = computed(() => props.dia.slice(0, 7).split('-').reverse().join('/'))
const codigoEm = (p, data) => p.dias[data]?.[0] || '?'
const NOMES = { T: 'Trabalho', TF: 'Trabalho no feriado', F: 'Folga', FO: 'Folga', FC: 'Folga', FB: 'Folga', SA: 'Sobreaviso', FE: 'Feriado' }
const trocasDe = p => [
  { data: props.dia, antes: p.cod, depois: p.cod === 'FE' ? 'TF' : 'T' },
  ...(datas[p.chapa] ? [{ data: datas[p.chapa], antes: codigoEm(p, datas[p.chapa]), depois: 'F' }] : [])
]
const motivoDe = p => {
  const d = p.dias[datas[p.chapa]]
  if (d) return d[1]
  return datas[p.chapa].slice(0, 7) === props.dia.slice(0, 7)
    ? `Escolha uma data entre ${dataBR(de.value)} e ${dataBR(ate.value)}.`
    : `A folga precisa ficar no mesmo mês do dia trabalhado (${mes.value}).`
}
const avisosDe = p => p.dias[p.feita || datas[p.chapa]]?.[2] || []
const podem = computed(() => pessoas.value.filter(p => !p.motivo && !p.feita))
const comData = computed(() => podem.value.filter(p => datas[p.chapa]))
const prontas = computed(() => comData.value.filter(p => !motivoDe(p)))
const comErro = computed(() => comData.value.filter(p => motivoDe(p)))
const resumo = computed(() => {
  const recusadas = comErro.value.length
  const falta = podem.value.length - comData.value.length
  const avisadas = prontas.value.filter(p => avisosDe(p).length).length
  return [
    avisadas ? `${avisadas} com aviso (em laranja): dá para marcar assim mesmo.` : '',
    recusadas ? `${recusadas} com data recusada (em vermelho): não entra(m) na marcação até trocar a data.` : '',
    falta ? `${falta} ainda sem data: fica(m) de fora desta marcação.` : ''
  ].filter(Boolean).join(' ')
})

async function carregar() {
  if (!chapas.length) return
  carregando.value = true
  erro.value = ''
  try {
    const r = await enviar('/api/marcacao-folga/consultar', { dia: props.dia, chapas })
    // quem já foi marcado aqui continua mostrando o antes e o depois
    const jaFeitas = Object.fromEntries(pessoas.value.filter(p => p.feita).map(p => [p.chapa, p]))
    pessoas.value = r.pessoas.map(p => jaFeitas[p.chapa] || p)
    de.value = r.de
    ate.value = r.ate
  } catch (e) {
    erro.value = e.message
  } finally {
    carregando.value = false
  }
}
onMounted(carregar)

function aplicarATodos() {
  for (const p of podem.value) datas[p.chapa] = paraTodos.value
}
function tirar(p) {
  pessoas.value = pessoas.value.filter(x => x !== p)
  chapas = chapas.filter(c => c !== p.chapa)
  delete datas[p.chapa]
  if (!chapas.length) emit('fechar')
}
async function confirmar() {
  const lote = prontas.value.map(p => ({ chapa: p.chapa, para: datas[p.chapa] }))
  gravando.value = true
  erro.value = ''
  try {
    const { erros } = await enviar('/api/marcacao-folga', { dia: props.dia, marcacoes: lote })
    const semZeros = c => String(c).replace(/^0+/, '')
    const marcados = lote.filter(x => !erros[semZeros(x.chapa)])
    const para = Object.fromEntries(marcados.map(x => [x.chapa, x.para]))
    pessoas.value = pessoas.value.map(p => (para[p.chapa] ? { ...p, feita: para[p.chapa] } : p))
    feitas.value += marcados.length
    emit('mudou')
    await carregar()
  } catch (e) {
    // a escala mudou depois de a tela abrir: mostra o motivo atual em cada linha
    await carregar()
    erro.value = e.message
  } finally {
    gravando.value = false
  }
}
// a folga foi excluída na lista: a pessoa volta a poder escolher a data
function desfeita(m) {
  if (m.de !== props.dia) return
  pessoas.value = pessoas.value.map(p => (p.chapa === m.chapa ? { ...p, feita: '' } : p))
  delete datas[m.chapa]
  feitas.value = 0
  carregar()
}
defineExpose({ desfeita })
</script>

<style scoped>
.rolagem {
  overflow-x: auto;
}
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}
th,
td {
  padding: 10px 12px;
  text-align: left;
  vertical-align: middle;
  border-bottom: 1px solid rgba(128, 128, 128, 0.25);
}
thead th {
  font-size: 12.5px;
  color: var(--tinta-fraca);
}
tbody th {
  font-weight: 600;
}
small {
  display: block;
  font-weight: 400;
  color: var(--tinta-fraca);
}
.troca {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin: 3px 20px 3px 0;
  white-space: nowrap;
}
.troca__dia {
  font-weight: 700;
}
/* mesmas cores dos códigos na grade do Calendário */
.cod {
  padding: 4px 10px;
  border-radius: 8px;
  color: #3d3d3d;
  background: #e6e6e6;
}
.cod--antes {
  opacity: 0.65;
  text-decoration: line-through;
}
.cod--T,
.cod--TF {
  color: #0a2540;
  background: #a9d8fb;
}
.cod--F,
.cod--FO,
.cod--FC,
.cod--FB,
.cod--SA {
  color: #5c4600;
  background: #fbd95f;
}
.cod--FE {
  color: #4b3a99;
  background: #e9e3fb;
}
.certo,
.ruim {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-right: 14px;
  font-weight: 600;
}
.aviso {
  display: flex;
  align-items: center;
  gap: 4px;
  margin: 3px 0;
  font-weight: 600;
  color: #9a4b00;
}
.body--dark .aviso {
  color: #ffb870;
}
.certo {
  color: #1b7a3d;
}
.ruim {
  color: #b3261e;
}
.body--dark .certo {
  color: #7fd69a;
}
.body--dark .ruim {
  color: #ff9d95;
}
.body--dark .acao {
  color: var(--marca-texto) !important;
}
.so-leitor {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
