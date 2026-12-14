<template>
  <div style="max-width: 920px">
    <q-banner v-if="erro" dense rounded class="bg-red-2 text-red-10 q-mb-sm">{{ erro }}</q-banner>
    <p class="text-caption">Férias, afastamentos e faltas justificadas: já aparecem preenchidos na Jornada.</p>
    <q-form v-if="dados.pode.ausencias" class="row q-gutter-sm q-mb-md" @submit="incluirAusencia">
      <q-select
        v-model="ausencia.pessoa"
        dense
        outlined
        use-input
        input-debounce="0"
        label="Colaborador"
        style="width: 340px"
        :options="pessoasAchadas"
        @filter="filtrarPessoas"
      />
      <q-select
        v-model="ausencia.tipo"
        dense
        outlined
        emit-value
        map-options
        label="Tipo"
        style="width: 180px"
        :options="TIPOS_DE_AUSENCIA"
      />
      <q-input v-model="ausencia.inicio" dense outlined type="date" label="Início" stack-label />
      <q-input v-model="ausencia.fim" dense outlined type="date" label="Fim" stack-label />
      <q-btn
        type="submit"
        color="primary"
        no-caps
        label="Lançar"
        :disable="!ausencia.pessoa || !ausencia.inicio || !ausencia.fim"
      />
    </q-form>
    <q-input v-model="busca" dense outlined clearable label="Buscar por chapa ou nome" class="q-mb-sm" />
    <q-list dense bordered separator>
      <q-item v-for="a in ausencias" :key="a.id">
        <q-item-section>
          <q-item-label>{{ a.chapa }} · {{ pessoa[a.chapa]?.nome }}</q-item-label>
          <q-item-label caption>
            {{ CODIGOS[a.tipo] }}: {{ br(a.inicio) }} a {{ br(a.fim) }}
          </q-item-label>
        </q-item-section>
        <q-item-section v-if="dados.pode.ausencias" side>
          <q-btn
            flat
            round
            dense
            icon="delete"
            aria-label="Excluir lançamento"
            @click="excluirAusencia(a)"
          />
        </q-item-section>
      </q-item>
      <q-item v-if="!ausencias.length"><q-item-section>Nenhum lançamento.</q-item-section></q-item>
    </q-list>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useQuasar } from 'quasar'
import { useCadastros } from '../../composables/useCadastros'

const $q = useQuasar()

function excluirAusencia(a) {
  $q.dialog({
    title: 'Excluir lançamento',
    message: `${CODIGOS[a.tipo]} de ${br(a.inicio)} a ${br(a.fim)} (chapa ${a.chapa}). Excluir?`,
    cancel: true
  }).onOk(() => gravar({ acao: 'excluir_ausencia', id: a.id }))
}

const CODIGOS = { FER: 'Férias', AF: 'Afastamento', FJ: 'Falta justificada' }
const br = iso => (iso ? iso.split('-').reverse().join('/') : '')

const TIPOS_DE_AUSENCIA = [
  { value: 'FER', label: 'Férias' },
  { value: 'AF', label: 'Afastamento' },
  { value: 'FJ', label: 'Falta justificada' }
]

const { dados, erro, gravar } = useCadastros()

const semAcento = t =>
  String(t || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()

const pessoa = computed(() => Object.fromEntries(dados.value.pessoas.map(p => [p.chapa, p])))
const busca = ref('')
const ausencias = computed(() => {
  const termo = semAcento(busca.value)
  if (!termo) return dados.value.ausencias
  return dados.value.ausencias.filter(a => semAcento(`${a.chapa} ${pessoa.value[a.chapa]?.nome}`).includes(termo))
})

const ausencia = reactive({ pessoa: null, tipo: 'FER', inicio: '', fim: '' })
const pessoasAchadas = ref([])
function filtrarPessoas(texto, atualizar) {
  atualizar(() => {
    const termo = semAcento(texto)
    pessoasAchadas.value = dados.value.pessoas
      .map(p => ({ value: p.chapa, label: `${p.chapa} · ${p.nome}` }))
      .filter(o => semAcento(o.label).includes(termo))
      .slice(0, 50)
  })
}
async function incluirAusencia() {
  const { pessoa: escolhida, tipo, inicio, fim } = ausencia
  if (await gravar({ acao: 'ausencia', chapa: escolhida.value, tipo, inicio, fim })) {
    Object.assign(ausencia, { pessoa: null, inicio: '', fim: '' })
  }
}
</script>
