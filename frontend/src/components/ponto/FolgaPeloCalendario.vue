<template>
  <section class="folga" aria-label="Marcar folga">
    <div v-if="feita" class="folga__feita" role="status">
      <q-icon name="check_circle" size="22px" aria-hidden="true" />
      <div class="col">
        <b>Folga marcada para {{ porExtenso(feita.para) }}, no lugar de {{ porExtenso(feita.de) }}.</b>
        <div>A Escala, o Ponto Diário e as Horas Extras já usam a mudança.</div>
      </div>
      <q-btn flat dense no-caps class="acao" icon="undo" label="Desfazer" :loading="gravando" @click="desfazer" />
    </div>

    <template v-if="origens.length">
      <div class="folga__topo">
        <b>Marcar folga</b>
        <span>{{ pergunta }}</span>
        <div class="folga__origens" role="group" aria-label="Dia trabalhado">
          <button v-for="d in origens" :key="d" type="button" class="origem" :aria-pressed="d === origem" @click="escolherOrigem(d)">{{ porExtenso(d) }}</button>
        </div>
      </div>

      <div v-if="erro" class="ruim" role="alert"><q-icon name="error" size="18px" aria-hidden="true" /> {{ erro }}</div>
      <div v-if="carregando && !pessoa" class="row items-center q-gutter-sm" role="status"><q-spinner color="primary" size="18px" /><span>Buscando os dias de {{ mes }}…</span></div>
      <div v-else-if="pessoa && pessoa.motivo" class="ruim" role="alert"><q-icon name="block" size="18px" aria-hidden="true" /> {{ pessoa.motivo }}</div>

      <div v-else-if="pessoa" class="folga__escolha" :aria-busy="carregando">
        <div>
          <div class="folga__mes" role="group" :aria-label="`Dias de ${mes}`">
            <span v-for="s in ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom']" :key="s" class="folga__sem" aria-hidden="true">{{ s }}</span>
            <template v-for="(sem, i) in semanas" :key="i">
              <template v-for="(d, j) in sem" :key="j">
                <span v-if="!d" />
                <button
                  v-else
                  type="button"
                  class="dia"
                  :class="{ livre: !d.motivo, trabalhado: d.s === origem, escolhido: d.s === destino, 'com-aviso': d.avisos.length }"
                  :aria-pressed="d.motivo ? undefined : d.s === destino"
                  :aria-disabled="Boolean(d.motivo) || undefined"
                  :title="d.motivo || d.avisos.join('\n') || 'Escolher este dia para a folga'"
                  :aria-label="`${porExtenso(d.s)}, ${nomeCod(d.cod)}. ${d.motivo || d.avisos.join(' ') || 'Pode receber a folga.'}`"
                  @click="escolher(d)"
                >
                  <b>{{ Number(d.s.slice(8)) }}</b>
                  <small>{{ d.s === origem ? 'bateu' : d.cod }}</small>
                  <q-icon v-if="d.avisos.length" name="warning" size="12px" class="dia__aviso" aria-hidden="true" />
                </button>
              </template>
            </template>
          </div>
          <div class="folga__legenda">
            <span><i class="dia livre" />Pode receber a folga</span>
            <span><i class="dia livre com-aviso"><q-icon name="warning" size="12px" class="dia__aviso" /></i>Pode, com aviso</span>
            <span><i class="dia" />Não pode: clique para ver o motivo</span>
          </div>
        </div>

        <div class="folga__resumo" aria-live="polite">
          <div v-if="recusado" class="ruim"><q-icon name="block" size="18px" aria-hidden="true" /> {{ porExtenso(recusado.s) }}: {{ recusado.motivo }}</div>
          <p v-if="!destino && !recusado">Clique no dia em que a pessoa vai folgar.</p>
          <template v-if="destino">
            <b>Como fica a Escala</b>
            <div v-for="t in trocas" :key="t.s" class="troca">
              <span class="troca__dia">{{ porExtenso(t.s) }}</span>
              <span>{{ nomeCod(t.antes) }}</span>
              <q-icon name="arrow_forward" size="16px" aria-label="passa a ser" />
              <b>{{ nomeCod(t.depois) }}</b>
            </div>
            <div v-for="a in escolhido.avisos" :key="a" class="aviso"><q-icon name="warning" size="18px" aria-hidden="true" /> {{ a }}</div>
            <div v-if="escolhido.avisos.length" class="text-caption">O aviso não impede a marcação.</div>
            <q-btn class="q-mt-sm" unelevated no-caps color="primary" icon="event_available" :label="`Marcar folga em ${curta(destino)}`" :loading="gravando" :disable="carregando" @click="confirmar" />
          </template>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup>
// Marcar folga a partir do Calendário do Ponto Diário, para uma pessoa: o dia de folga trabalhado e, no mês
// dele, o dia que vira folga. As regras e os avisos vêm do servidor (ponto/marcacao_folga.py); em lote, é o MarcarFolga.vue.
import { computed, onMounted, ref } from 'vue'
import { useEnviar } from '../../composables/useEnviar'
import { nomeCod, semanasDe } from '../../utils/jornada/semanas'

const props = defineProps({
  chapa: { type: String, required: true },
  trabalhadas: { type: Array, required: true }, // as folgas e os feriados em que a pessoa bateu ponto
  clicado: { type: String, default: '' } // o dia clicado no calendário: o trabalhado ou o que vai virar folga
})
const emit = defineEmits(['mudou'])
const enviar = useEnviar()

const origem = ref('')
const destino = ref('')
const pessoa = ref(null)
const recusado = ref(null)
const carregando = ref(false)
const gravando = ref(false)
const erro = ref('')
const feita = ref(null)

const curta = iso => `${iso.slice(8)}/${iso.slice(5, 7)}`
const porExtenso = iso => `${['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'][new Date(`${iso}T12:00:00Z`).getUTCDay()]} ${curta(iso)}`
const mes = computed(() => origem.value.slice(0, 7).split('-').reverse().join('/'))
// clicou num dia que pode virar folga, e há mais de uma folga trabalhada: falta dizer qual
const querido = ref('')
const pergunta = computed(() =>
  origem.value ? 'no lugar do dia trabalhado:' : querido.value ? `em ${porExtenso(querido.value)}, no lugar de qual dia trabalhado?` : 'no lugar de qual dia trabalhado?')

// a grade leva alguns segundos para voltar com a mudança: o dia recém-marcado já sai, e o desfeito já volta
const origens = computed(() => [...new Set([...props.trabalhadas.filter(d => d !== feita.value?.de), ...(origem.value ? [origem.value] : [])])].sort())

const dias = computed(() => Object.entries(pessoa.value?.dias || {}).map(([s, [cod, motivo, avisos]]) => ({ s, cod, motivo, avisos })))
const semanas = computed(() => semanasDe(dias.value))
const escolhido = computed(() => dias.value.find(d => d.s === destino.value))
const trocas = computed(() => [
  { s: origem.value, antes: pessoa.value.cod, depois: pessoa.value.cod === 'FE' ? 'TF' : 'T' },
  { s: destino.value, antes: escolhido.value.cod, depois: 'F' }
].sort((a, b) => (a.s < b.s ? -1 : 1)))

function escolher(d) {
  recusado.value = d.motivo ? d : null
  if (!d.motivo) destino.value = d.s
}

let vez = 0
async function buscar() {
  const esta = ++vez
  carregando.value = true
  erro.value = ''
  try {
    const { pessoas } = await enviar('/api/marcacao-folga/consultar', { dia: origem.value, chapas: [props.chapa] })
    if (esta !== vez) return
    pessoa.value = pessoas[0] || null
    if (!pessoa.value) erro.value = 'Você não pode mudar a escala desta pessoa.'
    if (escolhido.value?.motivo) escolher(escolhido.value) // deixou de valer: mostra o motivo
    if (!escolhido.value || escolhido.value.motivo) destino.value = ''
  } catch (e) {
    if (esta === vez) erro.value = e.message
  } finally {
    if (esta === vez) carregando.value = false
  }
}
function escolherOrigem(d) {
  if (d === origem.value) return
  // o dia já escolhido continua, se for do mesmo mês
  const manter = destino.value || querido.value
  destino.value = manter.slice(0, 7) === d.slice(0, 7) ? manter : ''
  origem.value = d
  pessoa.value = null
  recusado.value = null
  feita.value = null
  return buscar()
}
onMounted(() => {
  if (props.trabalhadas.includes(props.clicado)) return escolherOrigem(props.clicado)
  const doMes = props.trabalhadas.filter(d => d.slice(0, 7) === props.clicado.slice(0, 7))
  if (!doMes.length) return
  querido.value = props.clicado
  if (doMes.length === 1) escolherOrigem(doMes[0])
})

async function gravar(acao) {
  gravando.value = true
  erro.value = ''
  try {
    await acao()
    emit('mudou')
  } catch (e) {
    // a escala mudou depois de a caixa abrir: mostra os dias como estão agora
    if (origem.value) await buscar()
    erro.value = Object.values(e.erros || {})[0] || e.message
  } finally {
    gravando.value = false
  }
}
const confirmar = () => gravar(async () => {
  const troca = { de: origem.value, para: destino.value }
  await enviar('/api/marcacao-folga', { dia: troca.de, marcacoes: [{ chapa: props.chapa, para: troca.para }] })
  feita.value = troca
  origem.value = destino.value = querido.value = ''
  pessoa.value = null
})
const desfazer = () => gravar(async () => {
  const { de } = feita.value
  await enviar('/api/marcacao-folga/excluir', { dia: de, chapa: props.chapa })
  await escolherOrigem(de) // de volta à escolha do dia
})
</script>

<style scoped>
.folga {
  display: grid;
  gap: 10px;
  padding: 12px 14px;
  border: 1px solid rgba(128, 128, 128, 0.3);
  border-radius: 12px;
  background: var(--superficie-2);
}
.folga__topo,
.folga__origens,
.folga__feita,
.folga__legenda {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
}
.folga__feita {
  color: #1b7a3d;
}
.origem {
  min-height: 32px;
  padding: 4px 12px;
  border: 1px solid rgba(128, 128, 128, 0.5);
  border-radius: 999px;
  color: inherit;
  background: var(--superficie);
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}
.origem[aria-pressed='true'] {
  color: #fff;
  border-color: #711424;
  background: #711424;
}
.folga__escolha {
  display: flex;
  flex-wrap: wrap;
  gap: 14px 28px;
}
.folga__mes {
  display: grid;
  grid-template-columns: repeat(7, minmax(34px, 46px));
  gap: 4px;
}
.folga__sem {
  text-align: center;
  font-size: 12px;
  font-weight: 600;
  color: var(--tinta-fraca);
}
.dia {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 42px;
  padding: 0;
  border: 1px solid transparent;
  border-radius: 8px;
  color: var(--tinta-fraca);
  background: rgba(128, 128, 128, 0.12);
  font: inherit;
  font-variant-numeric: tabular-nums;
  line-height: 1.15;
  cursor: help;
}
.dia small {
  font-size: 11px;
}
.dia.livre {
  color: #0a2540;
  border-color: #5aa9dd;
  background: #d7eefe;
  cursor: pointer;
}
.dia.livre:hover {
  background: #bfe2fb;
}
.dia.com-aviso {
  border-color: #c27b0e;
}
.dia.trabalhado {
  color: #14532d;
  border-color: #2e8b57;
  background: #d6f0de;
}
.dia.escolhido {
  color: #4a3800;
  border: 2px solid #8a6a00;
  background: #fbd95f;
}
.dia__aviso {
  position: absolute;
  top: 1px;
  right: 1px;
  color: #9a4b00;
}
.dia:focus-visible,
.origem:focus-visible {
  outline: 3px solid #1e6fd9;
  outline-offset: 1px;
}
.folga__legenda {
  margin-top: 8px;
  gap: 4px 14px;
  max-width: 350px;
  font-size: 12px;
  color: var(--tinta-fraca);
}
.folga__legenda span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.folga__legenda .dia {
  width: 20px;
  height: 18px;
  border-radius: 5px;
  cursor: default;
}
.folga__resumo {
  flex: 1 1 260px;
  min-width: 0;
}
.troca {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
  margin: 6px 0;
}
.troca__dia {
  min-width: 72px;
  font-weight: 700;
}
.aviso,
.ruim {
  display: flex;
  align-items: flex-start;
  gap: 5px;
  margin: 4px 0;
  font-weight: 600;
  white-space: normal;
}
.aviso {
  color: #9a4b00;
}
.ruim {
  color: #b3261e;
}
.body--dark .folga__feita {
  color: #7fd69a;
}
.body--dark .aviso {
  color: #ffb870;
}
.body--dark .ruim {
  color: #ff9d95;
}
.body--dark .acao {
  color: var(--marca-texto);
}
</style>
