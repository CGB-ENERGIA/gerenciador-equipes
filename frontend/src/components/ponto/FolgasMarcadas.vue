<template>
  <q-banner v-if="erro" dense rounded class="bg-red-2 text-red-10 q-mb-md" role="alert">{{ erro }}</q-banner>
  <q-banner v-if="excluida" dense rounded class="bg-green-2 text-green-10 q-mb-md" role="status">{{ excluida }}</q-banner>
  <q-card class="cartao-painel q-pa-md">
    <div class="row items-start q-gutter-sm q-mb-sm">
      <div class="col">
        <div class="cartao-painel__titulo">Folgas marcadas em {{ nomeMes }}</div>
        <div class="text-caption">
          {{ visiveis.length }} folga(s). Excluir devolve os dois dias ao que eram na Escala. Para marcar outra, clique no dia trabalhado na aba Calendário ou, para várias pessoas, escolha-as no Espelho da aba Dia.
        </div>
      </div>
      <q-btn
        unelevated
        no-caps
        no-wrap
        color="primary"
        icon="picture_as_pdf"
        label="Exportar PDF"
        title="Abre a impressão com as folgas da lista: escolha Salvar como PDF"
        :disable="!visiveis.length"
        @click="exportar"
      />
    </div>
    <div v-if="carregando && !marcadas.length" class="row items-center q-gutter-sm" role="status">
      <q-spinner color="primary" size="20px" /><span>Buscando as folgas marcadas…</span>
    </div>
    <div v-else-if="!visiveis.length">
      {{ marcadas.length ? 'Nenhuma folga marcada com estes filtros.' : 'Nenhuma folga marcada neste mês.' }}
    </div>
    <div v-else class="rolagem">
      <table>
        <thead>
          <tr>
            <th scope="col">Colaborador</th>
            <th scope="col">Supervisor</th>
            <th scope="col">Dia trabalhado</th>
            <th scope="col">Nova folga</th>
            <th scope="col"><span class="so-leitor">Excluir</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="m in visiveis" :key="m.chapa + m.de">
            <th scope="row">{{ m.nome }}<small>{{ m.chapa }} · {{ m.funcao }}{{ m.equipe ? ` · ${m.equipe}` : '' }}</small></th>
            <td>{{ m.supervisor || '—' }}</td>
            <td>{{ dataBR(m.de) }} ({{ semana(m.de) }})</td>
            <td>
              {{ dataBR(m.para) }} ({{ semana(m.para) }})
              <span v-for="a in m.avisos || []" :key="a" class="aviso"><q-icon name="warning" size="16px" /> {{ a }}</span>
            </td>
            <td class="text-right">
              <span v-if="m.motivo" class="ruim">{{ m.motivo }}</span>
              <q-btn
                v-else
                outline
                no-caps
                no-wrap
                color="negative"
                class="excluir"
                icon="delete"
                :label="aExcluir === m.chapa + m.de ? 'Confirmar exclusão' : 'Excluir'"
                :aria-label="`${aExcluir === m.chapa + m.de ? 'Confirmar exclusão' : 'Excluir'}: folga marcada de ${m.nome}`"
                :loading="excluindo === m.chapa + m.de"
                :disable="Boolean(excluindo)"
                @click="excluir(m)"
              />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </q-card>
</template>

<script setup>
// As folgas marcadas de um mês, com a exclusão (ponto/marcacao_folga.py): aba do Ponto Diário.
import { computed, ref, watch } from 'vue'
import { useEnviar } from '../../composables/useEnviar'
import { htmlDasFolgas, imprimir } from '../../utils/ponto/relatorioFolgas'

const props = defineProps({
  mes: { type: String, required: true }, // AAAA-MM
  filtrar: { type: Function, default: lista => lista }, // os filtros da tela
  filtros: { type: String, default: '' } // os mesmos, por extenso, para o relatório
})
const emit = defineEmits(['mudou'])
const enviar = useEnviar()

const marcadas = ref([])
const carregando = ref(false)
const erro = ref('')
const excluida = ref('')
const aExcluir = ref('') // o primeiro clique pede a confirmação
const excluindo = ref('')

const dataBR = iso => iso.split('-').reverse().join('/')
const semana = iso => ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'][new Date(`${iso}T12:00:00Z`).getUTCDay()]
const nomeMes = computed(() => props.mes.split('-').reverse().join('/'))
const visiveis = computed(() => props.filtrar(marcadas.value))

let vez = 0
async function carregar() {
  const esta = ++vez
  carregando.value = true
  erro.value = ''
  try {
    const r = await enviar(`/api/marcacao-folga?dia=${props.mes}-01`)
    if (esta === vez) marcadas.value = r.marcadas
  } catch (e) {
    if (esta === vez) erro.value = e.message
  } finally {
    if (esta === vez) carregando.value = false
  }
}
watch(() => props.mes, () => {
  marcadas.value = []
  excluida.value = ''
  carregar()
}, { immediate: true })

// sai o que está na lista: o mês e os filtros da tela
function exportar() {
  imprimir(htmlDasFolgas({ mes: props.mes, marcadas: visiveis.value, filtros: props.filtros, gerado: new Date().toLocaleDateString('pt-BR') }))
}

async function excluir(m) {
  const chave = m.chapa + m.de
  if (aExcluir.value !== chave) {
    aExcluir.value = chave
    setTimeout(() => aExcluir.value === chave && (aExcluir.value = ''), 5000)
    return
  }
  aExcluir.value = ''
  excluindo.value = chave
  excluida.value = ''
  let falha = ''
  try {
    await enviar('/api/marcacao-folga/excluir', { dia: m.de, chapa: m.chapa })
    excluida.value = `Folga de ${m.nome} excluída: ${dataBR(m.de)} e ${dataBR(m.para)} voltaram ao que eram na Escala.`
    emit('mudou', m)
  } catch (e) {
    falha = e.message
  }
  await carregar()
  if (falha) erro.value = falha
  excluindo.value = ''
}
</script>

<style scoped>
.aviso {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-top: 4px;
  font-size: 13px;
  font-weight: 600;
  color: #9a4b00;
}
.body--dark .aviso {
  color: #ffb870;
}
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
td.text-right {
  text-align: right;
}
small {
  display: block;
  font-weight: 400;
  color: var(--tinta-fraca);
}
.ruim {
  font-weight: 600;
  color: #b3261e;
}
.body--dark .ruim {
  color: #ff9d95;
}
.body--dark .excluir {
  color: #ff9d95 !important;
}
.so-leitor {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
