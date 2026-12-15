<!-- Ocupar uma vaga do BID. -->
<template>
  <q-dialog v-model="ocupar.aberto">
    <q-card style="width: 500px; max-width: 94vw">
      <q-card-section class="row items-center no-wrap">
        <q-icon name="event_seat" color="primary" size="26px" class="q-mr-sm" />
        <div>
          <div class="text-h6">
            {{ ocupar.modo === 'vaga' ? 'Ocupar vaga' : 'Pôr na vaga' }}
          </div>
          <div class="text-caption">
            {{ ocupar.setor }}
            <template v-if="ocupar.modo === 'vaga' && ocupar.vaga"> · {{ ocupar.vaga.funcao }}</template>
            <template v-else-if="ocupar.pessoa"> · {{ ocupar.pessoa.nome }}</template>
          </div>
        </div>
        <q-space />
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>

      <q-separator />

      <q-card-section class="q-gutter-md">
        <q-banner v-if="ocupar.erro" dense rounded class="bg-red-1 text-negative">
          {{ ocupar.erro }}
        </q-banner>

        <!-- vaga vazia: quem vai ocupar -->
        <q-select
          v-if="ocupar.modo === 'vaga'"
          v-model="ocupar.chapa"
          outlined
          dense
          emit-value
          map-options
          use-input
          input-debounce="0"
          label="Quem ocupa *"
          :options="opcoesOcupar"
          @filter="filtrarOcupantes"
        >
          <template #option="scope">
            <q-item-label
              v-if="scope.index === 0 || opcoesOcupar[scope.index - 1].grupo !== scope.opt.grupo"
              header
              class="q-py-xs"
            >
              {{
                { extra: 'Extras do setor', livre: 'Sem setor', outro: 'De outro setor (muda de setor)' }[
                  scope.opt.grupo
                ]
              }}
            </q-item-label>
            <q-item v-bind="scope.itemProps">
              <q-item-section>
                <q-item-label>{{ scope.opt.label }}</q-item-label>
                <q-item-label caption>{{ scope.opt.caption }}</q-item-label>
              </q-item-section>
            </q-item>
          </template>
          <template #no-option>
            <q-item>
              <q-item-section class="text-grey-7">Ninguém encontrado. Digite parte do nome.</q-item-section>
            </q-item>
          </template>
        </q-select>

        <!-- extra: em qual vaga vazia -->
        <q-option-group
          v-else
          v-model="ocupar.vagaId"
          :options="opcoesVagaParaOcupar"
          type="radio"
          dense
        />

        <!-- quem vem de fora do setor é alocado nele junto -->
        <template v-if="ocuparAlocaNoSetor && !ocuparNaGerencia">
          <div class="text-caption">
            {{ pessoaParaOcupar.nome }} vai para {{ ocupar.setor }}: confira a base e o responsável.
          </div>
          <div class="row q-col-gutter-sm">
            <div class="col-12 col-sm-4">
              <q-select v-model="ocupar.base" outlined dense label="Base *" :options="bases">
              </q-select>
            </div>
            <div class="col-12 col-sm-8">
              <q-select
                v-model="ocupar.responsavelChapa"
                outlined
                dense
                emit-value
                map-options
                use-input
                hide-selected
                fill-input
                input-debounce="0"
                label="Responsável *"
                :options="opcoesResponsavelSelect"
                @filter="filtrarResponsaveis"
              >
                <template #option="scope">
                  <q-item v-bind="scope.itemProps">
                    <q-item-section>
                      <q-item-label>{{ scope.opt.nome }}</q-item-label>
                      <q-item-label caption>{{ scope.opt.chapa }} · {{ scope.opt.funcao }}</q-item-label>
                    </q-item-section>
                  </q-item>
                </template>
              </q-select>
            </div>
          </div>
        </template>
      </q-card-section>

      <q-card-actions align="right">
        <q-btn v-close-popup flat label="Cancelar" />
        <q-btn
          color="primary"
          label="Confirmar"
          :disable="!ocuparCompleto"
          :loading="ocupar.salvando"
          @click="confirmarOcupar"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { computed, ref } from 'vue'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  SETOR_GERENCIA,
  alocados,
  bases,
  carregar,
  chamarApi,
  erro,
  filtrarResponsaveis,
  funcaoExibida,
  normalizarTexto,
  ocupar,
  ocuparAlocaNoSetor,
  opcoesResponsavelSelect,
  peloNome,
  pessoaParaOcupar,
  pessoas,
  sucesso,
  termoResponsavel,
  vagaDe,
  vagaPorId,
  vagasVaziasDoSetor
} = props.tela

const termoOcupante = ref('')

function abrirOcuparVaga(vaga) {
  termoOcupante.value = ''
  termoResponsavel.value = ''
  Object.assign(ocupar, {
    aberto: true,
    modo: 'vaga',
    setor: vaga.setor,
    vaga,
    pessoa: null,
    chapa: null,
    vagaId: vaga.id,
    base: null,
    responsavelChapa: null,
    salvando: false,
    erro: ''
  })
}

// modo 'pessoa': uma opção por função com vaga vazia, na ordem do BID
// (vagas da mesma função são iguais: vale a primeira)
const opcoesVagaParaOcupar = computed(() => {
  const porFuncao = new Map()
  for (const vaga of vagasVaziasDoSetor(ocupar.setor)) {
    if (!porFuncao.has(vaga.funcao)) porFuncao.set(vaga.funcao, [])
    porFuncao.get(vaga.funcao).push(vaga)
  }
  return [...porFuncao.entries()].map(([funcao, lista]) => ({
    label: `${funcao} · ${lista.length} ${lista.length === 1 ? 'vaga vazia' : 'vagas vazias'}`,
    value: lista[0].id
  }))
})

// modo 'vaga': quem pode ocupar
const opcoesOcupar = computed(() => {
  const termo = normalizarTexto(termoOcupante.value)
  const casa = p => !termo || normalizarTexto(`${p.nome} ${p.chapa} ${funcaoExibida(p)}`).includes(termo)
  const extras = alocados.value
    .filter(p => p.alocacao.setor === ocupar.setor && !vagaDe(p))
    .filter(casa)
    .sort(peloNome)
    .map(p => ({ value: p.chapa, label: p.nome, caption: `${funcaoExibida(p)} · extra no setor`, grupo: 'extra' }))
  const semSetor = pessoas.value
    .filter(p => !p.alocacao)
    .filter(casa)
    .sort(peloNome)
    .map(p => ({ value: p.chapa, label: p.nome, caption: `${p.funcao || 'sem função'} · sem setor`, grupo: 'livre' }))
  const outros = alocados.value
    .filter(p => p.alocacao.setor !== ocupar.setor)
    .filter(casa)
    .sort(peloNome)
    .map(p => ({
      value: p.chapa,
      label: p.nome,
      caption: `${funcaoExibida(p)} · hoje em ${p.alocacao.setor}`,
      grupo: 'outro'
    }))
  // de outro setor só depois de digitar (são muitos)
  return [...extras, ...semSetor, ...(termo.length >= 2 ? outros.slice(0, 40) : [])]
})

function filtrarOcupantes(termo, atualizar) {
  atualizar(() => {
    termoOcupante.value = termo || ''
  })
}

const ocuparNaGerencia = computed(() => ocupar.setor === SETOR_GERENCIA)

const ocuparCompleto = computed(() => {
  if (!ocupar.chapa || !ocupar.vagaId) return false
  if (!ocuparAlocaNoSetor.value || ocuparNaGerencia.value) return true
  return Boolean(ocupar.base && ocupar.responsavelChapa)
})

async function confirmarOcupar() {
  const pessoa = pessoaParaOcupar.value
  const vaga = vagaPorId.value.get(ocupar.vagaId)
  if (!pessoa || !vaga) return
  ocupar.salvando = true
  ocupar.erro = ''
  try {
    if (ocuparAlocaNoSetor.value) {
      await chamarApi(
        '/api/indiretos/alocar',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            chapa: pessoa.chapa,
            setor: ocupar.setor,
            base: ocuparNaGerencia.value ? '' : ocupar.base,
            responsavel_chapa: ocupar.responsavelChapa,
            vaga_id: vaga.id
          })
        },
        'Não foi possível alocar na vaga.'
      )
    } else {
      await chamarApi(
        '/api/indiretos/vagas/ocupar',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ vaga_id: vaga.id, chapa: pessoa.chapa })
        },
        'Não foi possível ocupar a vaga.'
      )
    }
    sucesso.value = `${pessoa.nome} agora ocupa a vaga de ${vaga.funcao} em ${ocupar.setor}.`
    erro.value = ''
    ocupar.aberto = false
    await carregar()
  } catch (e) {
    ocupar.erro = e.message
  } finally {
    ocupar.salvando = false
  }
}

defineExpose({ abrirOcuparVaga })
</script>

<style scoped src="../../css/paginas/alocacao-indiretos.css"></style>
