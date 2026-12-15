<!-- Conta de acesso e seus vínculos. -->
<template>
  <q-dialog v-model="dialogAberto">
    <q-card class="cartao-formulario">
      <q-card-section class="row items-center q-py-sm">
        <div class="text-subtitle1 text-weight-bold">
          {{ editando ? 'Editar usuário' : 'Novo usuário' }}
        </div>

        <q-space />

        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>

      <q-separator />

      <q-card-section class="q-gutter-sm q-px-md q-py-sm corpo-formulario">
        <q-banner
          v-if="erroFormulario"
          dense
          class="bg-red-1 text-negative"
          rounded
        >
          {{ erroFormulario }}
        </q-banner>

        <q-input
          v-model="formulario.usuario"
          outlined
          dense
          label="Usuário (login)"
          hint="É o que a pessoa digita para entrar"
        />

        <q-input
          v-model="formulario.nome"
          outlined
          dense
          label="Nome completo"
        />

        <q-input
          v-model="formulario.senha"
          outlined
          dense
          type="password"
          autocomplete="new-password"
          :label="editando ? 'Nova senha (deixe em branco para manter)' : 'Senha'"
          :hint="`Mínimo de ${SENHA_MINIMA} caracteres`"
        />

        <q-select
          v-model="formulario.nivel"
          outlined
          dense
          emit-value
          map-options
          label="Nível de acesso"
          :options="opcoesNiveis"
        />

        <q-select
          v-if="nivelDoResponsavel"
          v-model="formulario.responsavel_id"
          outlined
          dense
          clearable
          emit-value
          map-options
          label="Responde a (responsável direto)"
          :hint="`Escolha um usuário do nível ${niveisDoResponsavel.map(rotuloDoNivel).join(' ou ')}`"
          :options="opcoesResponsaveis"
        />

        <q-input
          v-model="formulario.chapa"
          outlined
          dense
          label="Chapa no cadastro (opcional)"
          hint="Liga a conta à pessoa no cadastro de colaboradores e nos Indiretos"
        />

        <div v-if="!nivelIgnoraVinculos">
          <div class="text-caption text-grey-7 q-mb-xs">Perfil da conta</div>
          <q-btn-toggle
            v-model="formulario.perfil"
            unelevated
            no-caps
            toggle-color="primary"
            :options="opcoesPerfil"
          />
          <div class="text-caption text-grey-7 q-mt-xs">
            <template v-if="formulario.perfil === 'INDIRETO'">
              Vê Resumo, Banco de Dados e Indiretos inteiros, sem alterar a operação. Nos
              Indiretos, aloca e remove só no(s) setor(es) escolhido(s) abaixo.
            </template>
            <template v-else>
              Vê e aloca as equipes do vínculo (base, setor, tipo). O setor do vínculo (ex.:
              GOMAN, GSTC) vale automaticamente também nos Indiretos desse mesmo setor, em
              qualquer base. Setores que só existem nos Indiretos (Administrativo, Frota...)
              precisam do vínculo "Setor de indiretos". Sem nenhum dos dois, os Indiretos
              ficam só para consulta.
            </template>
          </div>
        </div>

        <q-toggle
          v-model="formulario.ativo"
          label="Usuário ativo"
          :disable="editando && formulario.id === usuario?.id"
        />

        <!-- ------------------------------------------- -->
        <!-- VÍNCULOS -->
        <!-- ------------------------------------------- -->

        <q-separator />

        <div>
          <div class="text-subtitle2">Vínculos</div>

          <div class="text-caption text-grey-7 q-mb-sm">
            <template v-if="nivelIgnoraVinculos">
              O nível
              <strong>{{ rotuloDoNivel(formulario.nivel) }}</strong>
              enxerga todas as equipes — vínculos não se aplicam.
            </template>

            <template v-else>
              Cada vínculo preenchido filtra uma dimensão; os que ficam
              em branco não restringem. Só SETOR = todas as equipes
              daquele setor, em qualquer base. TODOS em uma dimensão
              libera todas as opções dela.
              <strong>Sem nenhum vínculo a pessoa não enxerga equipe alguma</strong>

              <template v-if="nivelSomaVinculoDeSubordinados">
                — a não ser que algum Supervisor (ou Coordenador)
                configurado para responder a ela tenha vínculo próprio:
                o alcance final é a <strong>soma</strong> do vínculo
                preenchido aqui com o de todos que respondem a ela.
              </template>
              <template v-else>.</template>
            </template>
          </div>

          <div v-if="!nivelIgnoraVinculos" class="q-gutter-sm">
            <template v-for="(rotulo, tipo) in tiposVinculo" :key="tipo">
              <!-- Indireto: só o setor de indiretos; Direto: as dimensões das
                   equipes e, opcionalmente, o setor de indiretos -->
              <template v-if="tipo !== 'SETOR_INDIRETO' && formulario.perfil === 'INDIRETO'" />
              <q-select
                v-else-if="tipo === 'EQUIPE'"
                v-model="formulario.vinculos[tipo]"
                outlined
                dense
                multiple
                use-chips
                emit-value
                map-options
                :label="rotulo"
                :options="opcoesEquipeVinculo"
              />

              <q-select
                v-else
                v-model="formulario.vinculos[tipo]"
                outlined
                dense
                multiple
                use-chips
                use-input
                new-value-mode="add-unique"
                input-debounce="0"
                :label="rotulo"
                :options="opcoesVinculo[tipo] || []"
                @update:model-value="valores => ajustarTodos(tipo, valores)"
              />
            </template>
          </div>
        </div>
      </q-card-section>

      <q-separator />

      <q-card-actions align="right" class="q-py-sm">
        <q-btn v-close-popup flat dense label="Cancelar" />

        <q-btn
          dense
          color="primary"
          :label="editando ? 'Salvar' : 'Criar'"
          :loading="salvando"
          @click="salvar"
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
  buscarSessao,
  carregarTudo,
  equipes,
  formulario,
  niveis,
  niveisDoResponsavel,
  nivelDoResponsavel,
  nivelIgnoraVinculos,
  setoresIndiretos,
  sucesso,
  tiposVinculo,
  usuario,
  usuarios
} = props.tela

const SENHA_MINIMA = 6

const dialogAberto = ref(false)

const editando = ref(false)

const salvando = ref(false)

const erroFormulario = ref('')

const opcoesPerfil = [
  { label: 'Direto', value: 'DIRETO' },
  { label: 'Indireto', value: 'INDIRETO' }
]

const opcoesNiveis = computed(() =>
  niveis.value.map(nivel => ({ label: nivel.rotulo, value: nivel.valor }))
)

// Gerente/Coordenador: o alcance soma o vinculo da propria conta com o de
// todo Supervisor (ou Coordenador) que responde a ela — ver
// auth.escopo_efetivo. So pra ajustar o aviso da secao de Vinculos.
const nivelSomaVinculoDeSubordinados = computed(
  () =>
    niveis.value.find(nivel => nivel.valor === formulario.nivel)
      ?.soma_vinculo_de_subordinados ?? false
)

const opcoesResponsaveis = computed(() => {
  if (!nivelDoResponsavel.value) {
    return []
  }

  const variosNiveis = niveisDoResponsavel.value.length > 1
  return usuarios.value
    .filter(
      pessoa =>
        niveisDoResponsavel.value.includes(pessoa.nivel) && pessoa.id !== formulario.id
    )
    .map(pessoa => ({
      label: variosNiveis ? `${pessoa.nome} · ${rotuloDoNivel(pessoa.nivel)}` : pessoa.nome,
      value: pessoa.id
    }))
    .sort((a, b) => a.label.localeCompare(b.label, 'pt-BR'))
})

// Sugestões vindas do que já está cadastrado nas vagas, para não digitar
// setor e supervisor de novo — mas o campo aceita texto novo também.
const opcoesVinculo = computed(() => {
  const mapa = {
    BASE: new Set(),
    TIPO_EQUIPE: new Set(),
    SETOR: new Set(),
    SUPERVISOR: new Set(),
    COORDENADOR: new Set(),
    SETOR_INDIRETO: new Set(setoresIndiretos.value)
  }

  for (const equipe of equipes.value) {
    if (equipe.base) {
      mapa.BASE.add(String(equipe.base).trim())
    }

    for (const vaga of equipe.vagas || []) {
      const tipo = String(vaga.tipo || '').trim()
      if (tipo) {
        mapa.TIPO_EQUIPE.add(tipo)
      }

      for (const campo of ['setor', 'supervisor', 'coordenador']) {
        const valor = String(vaga[campo] || '').trim()

        if (valor) {
          mapa[campo.toUpperCase()].add(valor)
        }
      }
    }
  }

  return Object.fromEntries(
    Object.entries(mapa).map(([tipo, valores]) => [
      tipo,
      [
        ...(VINCULOS_COM_TODOS.includes(tipo) ? [VALOR_TODOS] : []),
        ...[...valores].sort((a, b) => a.localeCompare(b, 'pt-BR'))
      ]
    ])
  )
})

// "TODOS" libera a dimensão inteira (mesmo valor de auth.VALOR_TODOS): não
// convive com valores avulsos. Escolher TODOS limpa os outros; escolher um
// valor avulso depois tira o TODOS.
const VALOR_TODOS = 'TODOS'

const VINCULOS_COM_TODOS = ['BASE', 'TIPO_EQUIPE', 'SETOR', 'SETOR_INDIRETO']

function ajustarTodos(tipo, valores) {
  if (!VINCULOS_COM_TODOS.includes(tipo)) {
    return
  }
  const lista = (valores || []).map(v => (String(v).trim().toUpperCase() === VALOR_TODOS ? VALOR_TODOS : v))
  const ultimo = lista[lista.length - 1]
  formulario.vinculos[tipo] =
    ultimo === VALOR_TODOS ? [VALOR_TODOS] : lista.filter(v => v !== VALOR_TODOS)
}

const opcoesEquipeVinculo = computed(() =>
  [...equipes.value]
    .map(equipe => ({
      label: `${equipe.prefixo || 'Equipe'} — ${equipe.base || ''}`,
      value: String(equipe.id)
    }))
    .sort((a, b) => a.label.localeCompare(b.label, 'pt-BR'))
)

function rotuloDoNivel(valor) {
  return niveis.value.find(nivel => nivel.valor === valor)?.rotulo || valor
}

function preencher(pessoa) {
  formulario.id = pessoa?.id ?? null
  formulario.usuario = pessoa?.usuario || ''
  formulario.nome = pessoa?.nome || ''
  formulario.senha = ''
  formulario.nivel = pessoa?.nivel || niveis.value[0]?.valor || ''
  formulario.ativo = pessoa ? pessoa.ativo : true
  formulario.responsavel_id = pessoa?.responsavel_id ?? null
  formulario.chapa = pessoa?.chapa || ''
  formulario.perfil = pessoa?.perfil || 'DIRETO'
  // os da própria conta, não a soma com os subordinados que a lista mostra
  const proprios = pessoa?.vinculos_proprios || pessoa?.vinculos || {}
  formulario.vinculos = Object.fromEntries(
    Object.keys(tiposVinculo.value).map(tipo => [tipo, [...(proprios[tipo] || [])]])
  )
}

function abrirNovo() {
  erroFormulario.value = ''
  editando.value = false
  preencher(null)
  dialogAberto.value = true
}

function abrirEdicao(pessoa) {
  erroFormulario.value = ''
  editando.value = true
  preencher(pessoa)
  dialogAberto.value = true
}

async function salvar() {
  erroFormulario.value = ''
  salvando.value = true

  try {
    const corpo = {
      usuario: formulario.usuario.trim(),
      nome: formulario.nome.trim(),
      nivel: formulario.nivel,
      ativo: formulario.ativo,
      vinculos: nivelIgnoraVinculos.value ? {} : formulario.vinculos,
      responsavel_id: nivelDoResponsavel.value ? formulario.responsavel_id : null,
      chapa: (formulario.chapa || '').trim(),
      perfil: nivelIgnoraVinculos.value ? 'DIRETO' : formulario.perfil
    }

    if (formulario.senha) {
      corpo.senha = formulario.senha
    }

    const resposta = await fetch(
      editando.value ? `/api/usuarios/${formulario.id}` : '/api/usuarios',
      {
        method: editando.value ? 'PUT' : 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(corpo)
      }
    )

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Não foi possível salvar o usuário.')
    }

    dialogAberto.value = false
    sucesso.value = editando.value ? 'Usuário atualizado.' : 'Usuário criado.'

    await carregarTudo()

    // se a pessoa mexeu no próprio cadastro, o menu precisa refletir isso
    if (formulario.id === usuario.value?.id) {
      await buscarSessao()
    }
  } catch (e) {
    erroFormulario.value = e.message || 'Não foi possível salvar o usuário.'
  } finally {
    salvando.value = false
  }
}

defineExpose({ abrirNovo, abrirEdicao })
</script>

<style scoped src="../../css/paginas/usuarios.css"></style>
