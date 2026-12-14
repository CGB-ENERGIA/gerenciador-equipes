<template>
  <div class="q-pa-md">
    <q-banner v-if="erro" dense rounded class="bg-red-2 text-red-10 q-mb-sm">{{ erro }}</q-banner>

    <q-tabs v-model="aba" dense no-caps align="left" active-color="primary">
      <q-tab name="feriados" label="Feriados" />
      <q-tab name="inicio" label="Início das equipes" />
      <q-tab name="escala" label="Tipos de equipe, horários e ciclos" />
      <q-tab name="pessoas" label="Colaboradores na escala" />
    </q-tabs>
    <q-separator class="q-mb-md" />

    <div v-if="aba === 'inicio'" style="max-width: 920px">
        <p class="text-caption">
          Dia em que a equipe começa o dia 1 do ciclo. Sem data, vale 14/12/2026. A mesma data pode ser mudada na grade
          da Jornada.
        </p>
        <q-input v-model="buscaEquipe" dense outlined clearable label="Buscar por base ou equipe" class="q-mb-sm" />
        <q-table
          flat
          bordered
          dense
          row-key="grupo"
          :rows="equipes"
          :columns="COLUNAS"
          :rows-per-page-options="[25, 50, 100]"
        >
          <template #body-cell-inicio="{ row }">
            <q-td style="width: 180px">
              <q-input
                dense
                borderless
                type="date"
                :model-value="row.inicio || ''"
                :disable="!dados.pode.inicio"
                :aria-label="`Início da equipe ${row.equipe}`"
                @change="e => mudarInicio(row, e)"
              >
                <template v-if="row.inicio && dados.pode.inicio" #append>
                  <q-btn
                    flat
                    round
                    dense
                    size="sm"
                    icon="close"
                    :aria-label="`Apagar o início da equipe ${row.equipe}`"
                    @click="apagarInicio(row)"
                  />
                </template>
              </q-input>
            </q-td>
          </template>
        </q-table>
    </div>

      <iframe
        v-else-if="aba === 'pessoas'"
        key="pessoas"
        class="quadro"
        src="/modulos/jornada.html?so=cadastros#cadastro"
        title="Colaboradores na escala"
        @load="aplicarTema"
      />

      <!-- as tabelas são as mesmas que estavam na Jornada: um cadastro só -->
      <iframe
        v-else-if="aba === 'escala'"
        key="escala"
        class="quadro"
        src="/modulos/jornada.html?so=cadastros"
        title="Tipos de equipe, horários e ciclos"
        @load="aplicarTema"
      />

    <div v-else style="max-width: 920px">
        <q-form v-if="dados.pode.feriados" class="row q-gutter-sm q-mb-md" @submit="incluirFeriado">
          <q-input v-model="feriado.data" dense outlined type="date" label="Data" stack-label />
          <q-select
            v-model="feriado.base"
            dense
            outlined
            label="Base"
            style="width: 200px"
            :options="['Todas', ...dados.bases]"
          />
          <q-input v-model="feriado.desc" dense outlined label="Descrição" class="col" />
          <q-btn type="submit" color="primary" no-caps label="Incluir" :disable="!feriado.data" />
        </q-form>
        <p class="text-caption">Só as equipes de plantão trabalham no feriado; as demais folgam.</p>
        <q-list dense bordered separator>
          <q-item v-for="f in dados.feriados" :key="f.data + f.base">
            <q-item-section side>{{ br(f.data) }}</q-item-section>
            <q-item-section>{{ f.desc || 'Feriado' }}</q-item-section>
            <q-item-section side>{{ f.base }}</q-item-section>
            <q-item-section v-if="dados.pode.feriados" side>
              <q-btn
                flat
                round
                dense
                icon="delete"
                aria-label="Excluir feriado"
                @click="excluirFeriado(f)"
              />
            </q-item-section>
          </q-item>
          <q-item v-if="!dados.feriados.length"><q-item-section>Nenhum feriado lançado.</q-item-section></q-item>
        </q-list>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useQuasar } from 'quasar'
import { useCadastros } from '../../composables/useCadastros'

const props = defineProps({ inicial: { type: String, default: 'feriados' } })

const br = iso => (iso ? iso.split('-').reverse().join('/') : '')
const $q = useQuasar()
const { dados, erro, gravar } = useCadastros()
const aba = ref(props.inicial)

const semAcento = t =>
  String(t || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()

const COLUNAS = [
  { name: 'base', label: 'Base', field: 'base', align: 'left', sortable: true },
  { name: 'equipe', label: 'Equipe / responsável', field: 'equipe', align: 'left', sortable: true },
  { name: 'tipo', label: 'Tipo', field: 'tipo', align: 'left', sortable: true },
  { name: 'ciclo', label: 'Ciclo', field: 'ciclo', align: 'left', sortable: true },
  { name: 'pessoas', label: 'Pessoas', field: 'pessoas', sortable: true },
  { name: 'inicio', label: 'Início', field: 'inicio', align: 'left', sortable: true }
]
const buscaEquipe = ref('')
const equipes = computed(() => {
  const termo = semAcento(buscaEquipe.value)
  if (!termo) return dados.value.equipes
  return dados.value.equipes.filter(e => semAcento(`${e.base} ${e.equipe}`).includes(termo))
})
function mudarInicio(equipe, evento) {
  const inicio = evento?.target?.value ?? evento
  if (inicio && inicio !== equipe.inicio) gravar({ acao: 'inicio', grupo: equipe.grupo, inicio })
}

// pelo botão, e não ao esvaziar o campo: quem redigita a data passa por vazio
function apagarInicio(equipe) {
  $q.dialog({
    title: 'Apagar início',
    message: `Apagar a data de início da equipe ${equipe.equipe}?`,
    cancel: true
  }).onOk(() => gravar({ acao: 'inicio', grupo: equipe.grupo, inicio: '' }))
}

// o quadro da Jornada segue o claro/escuro do sistema
function aplicarTema(evento) {
  const quadro = evento?.target || document.querySelector('iframe.quadro')
  const raiz = quadro?.contentDocument?.documentElement
  if (!raiz) return
  if ($q.dark.isActive) raiz.setAttribute('data-tema', 'escuro')
  else raiz.removeAttribute('data-tema')
}
watch(
  () => $q.dark.isActive,
  () => aplicarTema()
)

const feriado = reactive({ data: '', base: 'Todas', desc: '' })
async function incluirFeriado() {
  if (await gravar({ acao: 'feriado', ...feriado })) Object.assign(feriado, { data: '', desc: '' })
}
// vale para a Jornada e a Folgas inteiras: confirma antes
function excluirFeriado(f) {
  $q.dialog({
    title: 'Excluir feriado',
    message: `Excluir ${br(f.data)} (${f.desc || 'Feriado'}) de ${f.base}?`,
    cancel: true
  }).onOk(() => gravar({ acao: 'excluir_feriado', data: f.data, base: f.base }))
}
</script>

<style scoped>
.quadro {
  display: block;
  width: 100%;
  height: calc(100vh - 180px);
  border: 0;
}
</style>
