<template>
  <q-layout view="hHh Lpr lFf">
    <MarcaDaguaFundo />

    <CabecalhoApp
      titulo="Usuários"
      :carregando="carregando"
      @atualizar="carregarTudo"
    />

    <q-page-container>
      <q-page class="q-pa-md">
        <div class="q-mb-md">
          <div class="text-h5"> Usuários </div>

          <div class="text-subtitle2 text-grey-7">
            Quem entra no sistema, o que cada um pode fazer e sobre quais
            equipes
          </div>
        </div>

        <q-banner v-if="erro" class="bg-red-1 text-negative q-mb-md" rounded>
          {{ erro }}
        </q-banner>

        <q-banner v-if="sucesso" class="bg-green-1 text-positive q-mb-md" rounded>
          {{ sucesso }}
        </q-banner>

        <!-- ================================================== -->
        <!-- CADASTROS AGUARDANDO APROVAÇÃO -->
        <!-- ================================================== -->

        <q-card v-if="pendentes.length" bordered class="q-mb-md cartao-pendentes">
          <q-card-section>
            <div class="text-h6">
              Cadastros aguardando aprovação
              <q-badge color="warning" text-color="dark" class="q-ml-sm" :label="pendentes.length" />
            </div>

            <div class="text-caption text-grey-7">
              Pessoas que criaram o próprio acesso na tela de login. Ao aprovar,
              a conta já pode entrar, mas só vê equipes depois que você definir
              o nível e os vínculos em Editar.
            </div>
          </q-card-section>

          <q-separator />

          <q-list separator>
            <q-item v-for="pessoa in pendentes" :key="pessoa.id">
              <q-item-section>
                <q-item-label class="text-weight-medium">{{ pessoa.nome }}</q-item-label>
                <q-item-label caption>Login: {{ pessoa.usuario }}</q-item-label>
              </q-item-section>

              <q-item-section side>
                <div class="row q-gutter-xs">
                  <q-btn
                    unelevated
                    dense
                    no-caps
                    color="positive"
                    icon="check"
                    label="Aprovar"
                    class="q-px-sm"
                    :loading="aprovandoId === pessoa.id"
                    @click="aprovarUsuario(pessoa)"
                  />
                  <q-btn
                    flat
                    dense
                    no-caps
                    color="negative"
                    icon="close"
                    label="Recusar"
                    class="q-px-sm"
                    @click="recusarCadastro(pessoa)"
                  />
                </div>
              </q-item-section>
            </q-item>
          </q-list>
        </q-card>

        <div class="row q-col-gutter-md q-mb-md items-stretch">
        <!-- ================================================== -->
        <!-- USUÁRIOS EM LOTE (EXPORTAR / SUBIR) -->
        <!-- ================================================== -->

        <div class="col-12 column">
        <q-card bordered class="col column">
          <q-card-section>
            <div class="text-h6">Usuários em lote</div>
            <div class="text-caption text-grey-7">
              Baixe a planilha com os usuários de hoje, edite as linhas (ou
              acrescente novas) e envie de volta. Serve para cadastrar e para
              editar — inclusive nível, vínculos e quem responde a quem.
            </div>
          </q-card-section>

          <q-separator />

          <q-card-section class="col column">
            <div class="q-mb-md">
              <q-btn
                unelevated
                rounded
                no-caps
                dense
                color="positive"
                label="Baixar planilha de usuários"
                :loading="baixandoPlanilhaUsuarios"
                class="btn-exportar"
                @click="baixarPlanilhaUsuarios"
              />
              <div class="text-caption text-grey-7 q-mt-sm">
                Vem com todos os usuários preenchidos e uma aba
                <strong>Opções</strong> listando o que pode ser escrito em cada
                coluna (níveis, bases, disciplinas, setores e equipes).
                <strong>Ninguém é excluído</strong> por sumir da planilha — para
                tirar o acesso, escreva NAO na coluna ATIVO.
              </div>
            </div>

            <div class="row q-col-gutter-md items-start">
              <div class="col-12 col-md">
                <q-file
                  v-model="arquivoUsuarios"
                  outlined
                  dense
                  clearable
                  accept=".xlsx"
                  label="Planilha de usuários (.xlsx)"
                  @update:model-value="planoUsuarios = null; resetarOrdenacaoLote()"
                >
                </q-file>
              </div>

              <div class="col-12 col-md-auto">
                <q-btn
                  color="primary"
                  label="Conferir mudanças"
                  :disable="!arquivoUsuarios"
                  :loading="analisandoUsuarios"
                  @click="analisarPlanilhaUsuarios"
                />
              </div>
            </div>

            <div v-if="planoUsuarios" class="q-mt-md">
              <!--
                Igual ao resumo de "Atualizar cadastro de colaboradores": os
                chips só resumem a contagem — o detalhe abre num diálogo à
                parte (abrirDetalheLoteUsuarios), reaproveitando o mesmo
                componente/estilo de tabela ordenável.
              -->
              <div class="row q-gutter-sm q-mb-sm">
                <q-chip
                  v-for="chip in chipsLoteUsuarios"
                  :key="chip.tipo"
                  :color="chip.cor"
                  text-color="white"
                  :clickable="chip.total > 0 && !chip.semDetalhe"
                  @click="chip.semDetalhe || abrirDetalheLoteUsuarios(chip.tipo)"
                >
                  {{ chip.total }} {{ chip.rotulo }}
                  <q-icon v-if="chip.total > 0 && !chip.semDetalhe" name="visibility" size="16px" class="q-ml-xs" />
                  <q-tooltip v-if="chip.total > 0 && !chip.semDetalhe">Clique para ver os detalhes</q-tooltip>
                </q-chip>
              </div>

              <q-banner
                v-if="planoUsuarios.erros?.length"
                class="bg-red-1 text-negative q-mb-sm"
                rounded
                dense
              >
                {{ planoUsuarios.erros.length }} linha(s) com erro impedem a
                aplicação. Clique no chip vermelho para ver quais.
              </q-banner>

              <q-btn
                color="positive"
                label="Confirmar e aplicar"
                :disable="!!planoUsuarios.erros?.length || !linhasPlanoUsuarios.length"
                :loading="aplicandoUsuarios"
                @click="aplicarPlanilhaUsuarios"
              />
            </div>
          </q-card-section>
        </q-card>
        </div>
        </div>

        <!-- ================================================== -->
        <!-- LISTA DE USUÁRIOS -->
        <!-- ================================================== -->

        <q-card bordered>
          <q-card-section>
            <div class="row items-center q-col-gutter-sm">
              <div class="col-12 col-md">
                <div class="text-h6"> Cadastrados </div>
              </div>

              <div class="col-12 col-md-4">
                <q-input
                  v-model="filtroUsuario"
                  outlined
                  dense
                  clearable
                  placeholder="Nome, login, nível, base, setor..."
                >
                  <template #prepend>
                    <q-icon name="search" />
                  </template>
                  <q-tooltip>
                    Busca pelo nome e login, e também pelo nível, por quem a
                    pessoa responde e pelos vínculos dela (ex.: GOMAN,
                    PRES DUTRA).
                  </q-tooltip>
                </q-input>
              </div>

              <div class="col-12 col-md-auto">
                <q-btn
                  color="primary"
                  label="Novo usuário"
                  @click="abrirNovo"
                />
              </div>
            </div>
          </q-card-section>

          <q-separator />

          <div v-if="carregando && primeiraCarga" class="q-pa-md">
            <q-skeleton v-for="n in 6" :key="n" type="rect" height="44px" class="q-mb-sm" />
          </div>

          <div v-else class="q-pa-md">
            <div v-if="!usuarios.length" class="text-grey-7">
              Nenhum usuário cadastrado.
            </div>

            <div v-else-if="!usuariosFiltrados.length" class="text-grey-7">
              Nenhum usuário encontrado para "{{ filtroUsuario }}".
            </div>

            <!-- uma caixa por nível; a pesquisa de cima vale para todas -->
            <div v-else class="row q-col-gutter-md items-start">
              <div v-for="grupo in gruposDeUsuarios" :key="grupo.valor" class="col-12 col-lg-6">
                <div class="caixa-nivel">
                  <div class="caixa-nivel__cabecalho">
                    <span class="caixa-nivel__titulo">{{ grupo.rotulo }}</span>
                    <span class="caixa-nivel__contagem">
                      {{ grupo.pessoas.length === grupo.total ? grupo.total : `${grupo.pessoas.length} de ${grupo.total}` }}
                    </span>
                  </div>

                  <div v-if="!grupo.pessoas.length" class="caixa-nivel__vazio">
                    Nenhum usuário neste nível.
                  </div>

                  <q-list v-else separator class="caixa-nivel__lista">
                    <q-item v-for="pessoa in grupo.pessoas" :key="pessoa.id">
                      <q-item-section>
                        <q-item-label class="text-weight-medium">
                          {{ pessoa.nome }}
                          <q-badge
                            v-if="pessoa.id === usuario?.id"
                            color="primary"
                            class="q-ml-sm"
                            label="você"
                          />
                          <q-badge
                            v-if="pessoa.pendente"
                            color="warning"
                            text-color="dark"
                            class="q-ml-sm"
                            label="aguardando aprovação"
                          />
                          <q-badge
                            v-else-if="!pessoa.ativo"
                            color="grey-7"
                            class="q-ml-sm"
                            label="desativado"
                          />
                          <q-badge v-if="pessoa.trocar_senha" color="info" class="q-ml-xs" label="senha temporária" />
                          <q-badge
                            v-if="pessoa.bloqueado"
                            color="negative"
                            class="q-ml-sm"
                            label="bloqueado"
                          >
                            <q-tooltip>
                              Muitas senhas erradas seguidas. Libera sozinho em até
                              15 minutos, ou use o cadeado ao lado.
                            </q-tooltip>
                          </q-badge>
                        </q-item-label>

                        <q-item-label caption>
                          {{ pessoa.usuario }} · {{ pessoa.nivel_rotulo }}
                          <template v-if="pessoa.responsavel_nome">
                            · responde a {{ pessoa.responsavel_nome }}
                          </template>
                        </q-item-label>

                        <q-item-label v-if="resumoVinculos(pessoa)" caption class="q-mt-xs">
                          <q-icon name="link" size="14px" />
                          {{ resumoVinculos(pessoa) }}
                        </q-item-label>

                        <q-item-label v-else-if="pessoa.ignora_vinculos" caption class="q-mt-xs">
                          <q-icon name="public" size="14px" /> Enxerga todas as equipes
                        </q-item-label>
                      </q-item-section>

                      <q-item-section side>
                        <div class="row q-gutter-xs">
                          <q-btn
                            v-if="pessoa.bloqueado && podeAlterarConta(pessoa)"
                            flat
                            dense
                            round
                            icon="lock_open"
                            color="warning"
                            :loading="desbloqueandoId === pessoa.id"
                            @click="desbloquearUsuario(pessoa)"
                          >
                            <q-tooltip>Liberar acesso</q-tooltip>
                          </q-btn>

                          <q-btn
                            v-if="souAdministrador && pessoa.id !== usuario?.id"
                            flat
                            dense
                            round
                            icon="lock_reset"
                            color="primary"
                            aria-label="Resetar senha"
                            :loading="resetandoId === pessoa.id"
                            @click="resetarSenha(pessoa)"
                          >
                            <q-tooltip>Resetar senha</q-tooltip>
                          </q-btn>

                          <q-btn
                            v-if="podeAlterarConta(pessoa)"
                            flat
                            dense
                            round
                            icon="edit"
                            color="primary"
                            @click="abrirEdicao(pessoa)"
                          >
                            <q-tooltip>Editar</q-tooltip>
                          </q-btn>

                          <q-btn
                            v-if="podeAlterarConta(pessoa)"
                            flat
                            dense
                            round
                            icon="delete"
                            color="negative"
                            :disable="pessoa.id === usuario?.id"
                            @click="removerUsuario(pessoa)"
                          >
                            <q-tooltip>
                              {{
                                pessoa.id === usuario?.id
                                  ? 'Você não pode excluir o seu próprio usuário'
                                  : 'Excluir'
                              }}
                            </q-tooltip>
                          </q-btn>
                        </div>
                      </q-item-section>
                    </q-item>
                  </q-list>
                </div>
              </div>
            </div>
          </div>
        </q-card>

        <!-- ================================================== -->
        <!-- FORMULÁRIO -->
        <!-- ================================================== -->

        <DialogoUsuario ref="refDialogoUsuario" :tela="telaDialogoUsuario" />

        <!-- ================================================== -->
        <!-- DETALHE DO LOTE DE USUÁRIOS (novos / alterados / erros) -->
        <!-- ================================================== -->

        <DialogoLoteUsuarios ref="refDialogoLoteUsuarios" :tela="telaDialogoLoteUsuarios" />
      </q-page>
      <q-dialog v-model="temporaria.aberto" persistent>
        <q-card style="width: 420px; max-width: 95vw">
          <q-card-section>
            <div class="text-h6">Senha temporária</div>
            <div class="text-body2">
              Entregue a {{ temporaria.nome }} (login <b>{{ temporaria.login }}</b>). Ela só aparece agora.
              No primeiro acesso, a pessoa cadastra a nova senha.
            </div>
          </q-card-section>
          <q-card-section class="q-pt-none">
            <q-input :model-value="temporaria.senha" outlined readonly input-class="senha-temporaria" aria-label="Senha temporária">
              <template #append>
                <q-btn flat round dense :icon="temporaria.copiada ? 'check' : 'content_copy'" aria-label="Copiar senha" @click="copiarTemporaria">
                  <q-tooltip>{{ temporaria.copiada ? 'Copiada' : 'Copiar' }}</q-tooltip>
                </q-btn>
              </template>
            </q-input>
          </q-card-section>
          <q-card-actions align="right">
            <q-btn flat color="primary" label="Fechar" @click="fecharTemporaria" />
          </q-card-actions>
        </q-card>
      </q-dialog>
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'

import CabecalhoApp from '../components/CabecalhoApp.vue'
import MarcaDaguaFundo from '../components/MarcaDaguaFundo.vue'
import {
  PODE_GERENCIAR_USUARIOS,
  useSessao
} from '../composables/useSessao'
import { useConfirmacao } from '../composables/useConfirmacao'
import { criarOrdenacaoTabela } from '../utils/ordenacaoTabela'
import DialogoUsuario from '../components/usuarios/DialogoUsuario.vue'
import DialogoLoteUsuarios from '../components/usuarios/DialogoLoteUsuarios.vue'

definePage({ meta: { permissao: PODE_GERENCIAR_USUARIOS } })

const {
  usuario,
  niveis,
  tiposVinculo,
  setoresIndiretos,
  buscarSessao
} = useSessao()
const { confirmar } = useConfirmacao()

// níveis de acesso e contas de Administrador: só Administrador altera
const souAdministrador = computed(() => Boolean(usuario.value?.ignora_vinculos))

function podeAlterarConta(pessoa) {
  return souAdministrador.value || !pessoa.ignora_vinculos
}

// planilha de usuários em lote (exportar -> editar -> conferir -> aplicar)
const arquivoUsuarios = ref(null)
const baixandoPlanilhaUsuarios = ref(false)
const planoUsuarios = ref(null)
const analisandoUsuarios = ref(false)
const aplicandoUsuarios = ref(false)

// novos e alterados numa lista só, na ordem da planilha — o "novo" de cada
// item é o que decide o selo e a cor na tela
const linhasPlanoUsuarios = computed(() => {
  if (!planoUsuarios.value) {
    return []
  }

  const novos = (planoUsuarios.value.criar || []).map(item => ({ ...item, novo: true }))
  const alterados = (planoUsuarios.value.atualizar || []).map(item => ({
    ...item,
    novo: false
  }))

  return [...novos, ...alterados].sort((a, b) => a.linha - b.linha)
})

const chipsLoteUsuarios = computed(() => {
  const plano = planoUsuarios.value || {}

  return [
    { tipo: 'criados', cor: 'positive', rotulo: 'novo(s)', total: plano.criar?.length || 0 },
    {
      tipo: 'atualizados',
      cor: 'primary',
      rotulo: 'alterado(s)',
      total: plano.atualizar?.length || 0
    },
    // só a contagem: não há o que detalhar no que não muda
    {
      tipo: 'ignorados',
      cor: 'grey-7',
      rotulo: 'sem mudança',
      total: plano.ignoradas || 0,
      semDetalhe: true
    },
    {
      tipo: 'erros',
      cor: plano.erros?.length ? 'negative' : 'grey-5',
      rotulo: 'com erro',
      total: plano.erros?.length || 0
    }
  ]
})

const { estado: ordenacaoLote, ordenarPor: ordenarLote, resetar: resetarOrdenacaoLote } =
  criarOrdenacaoTabela()

const usuarios = ref([])
const equipes = ref([])
const carregando = ref(false)
// Spinner que OCUPA a tela inteira só na primeira abertura. Numa recarga
// (depois de alocar, salvar, aplicar planilha...) o conteúdo fica no lugar:
// trocar tudo pelo spinner desmontava a lista, a página encolhia para menos
// de uma tela e o navegador jogava a rolagem para o topo — além de fechar a
// equipe que estivesse aberta. O ícone de atualizar do cabeçalho continua
// girando, então o recarregamento não fica invisível.
const primeiraCarga = ref(true)
const erro = ref('')
const sucesso = ref('')

const formulario = reactive({
  id: null,
  usuario: '',
  nome: '',
  senha: '',
  nivel: '',
  ativo: true,
  vinculos: {},
  responsavel_id: null,
  chapa: ''
})

const nivelIgnoraVinculos = computed(
  () =>
    niveis.value.find(nivel => nivel.valor === formulario.nivel)
      ?.ignora_vinculos ?? false
)

// De QUAIS NIVEIS pode ser o responsavel de quem esta sendo editado: o
// Supervisor responde a um Coordenador ou direto a um Gerente.
const niveisDoResponsavel = computed(
  () => niveis.value.find(nivel => nivel.valor === formulario.nivel)?.niveis_do_responsavel || []
)

const nivelDoResponsavel = computed(() => niveisDoResponsavel.value.length > 0)

function resumoVinculos(pessoa) {
  const partes = Object.entries(pessoa.vinculos || {})
    .filter(([, valores]) => valores.length)
    .map(([tipo, valores]) => `${tiposVinculo.value[tipo] || tipo}: ${valores.join(', ')}`)

  return partes.join(' · ')
}

// A busca cobre tudo que a própria linha mostra — nome, login, nível, a
// quem responde e os vínculos. Procurar por "GOMAN" ou "PRES DUTRA" e achar
// quem tem aquele escopo é o caso mais útil no dia a dia, e sai de graça
// reaproveitando o mesmo resumoVinculos que a linha já exibe.
const filtroUsuario = ref('')

const usuariosFiltrados = computed(() => {
  const filtro = (filtroUsuario.value || '').trim().toLowerCase()

  if (!filtro) {
    return usuarios.value
  }

  return usuarios.value.filter(pessoa =>
    [
      pessoa.nome,
      pessoa.usuario,
      pessoa.nivel_rotulo,
      pessoa.responsavel_nome,
      resumoVinculos(pessoa)
    ]
      .filter(Boolean)
      .some(texto => String(texto).toLowerCase().includes(filtro))
  )
})

// Uma caixa por nível, na ordem dos níveis. Pesquisando, some a caixa sem
// resultado; sem pesquisa, todas aparecem. Nível que não está mais na lista
// (ex.: descontinuado) ganha caixa própria, para ninguém sumir da tela.
const gruposDeUsuarios = computed(() => {
  const conhecidos = niveis.value.map(nivel => ({ valor: nivel.valor, rotulo: nivel.rotulo }))
  const outros = usuarios.value
    .filter(pessoa => !niveis.value.some(nivel => nivel.valor === pessoa.nivel))
    .map(pessoa => ({ valor: pessoa.nivel, rotulo: pessoa.nivel_rotulo || pessoa.nivel }))
    .filter((grupo, i, lista) => lista.findIndex(g => g.valor === grupo.valor) === i)
  const pesquisando = Boolean((filtroUsuario.value || '').trim())

  return [...conhecidos, ...outros]
    .map(grupo => ({
      ...grupo,
      total: usuarios.value.filter(pessoa => pessoa.nivel === grupo.valor).length,
      pessoas: usuariosFiltrados.value
        .filter(pessoa => pessoa.nivel === grupo.valor)
        .sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'))
    }))
    .filter(grupo => !pesquisando || grupo.pessoas.length)
})

function limparAvisos() {
  erro.value = ''
  sucesso.value = ''
}

async function carregarTudo() {
  carregando.value = true
  limparAvisos()

  try {
    const [respostaUsuarios, respostaEquipes] = await Promise.all([
      fetch('/api/usuarios'),
      fetch('/api/equipes')
    ])

    const dadosUsuarios = await respostaUsuarios.json()

    if (!respostaUsuarios.ok || dadosUsuarios.erro) {
      throw new Error(dadosUsuarios.erro || 'Erro ao carregar os usuários.')
    }

    usuarios.value = dadosUsuarios

    // as sugestões de vínculo são um extra: se falharem, a tela segue
    const dadosEquipes = await respostaEquipes.json()
    equipes.value = Array.isArray(dadosEquipes) ? dadosEquipes : []
  } catch (e) {
    erro.value = e.message || 'Erro ao carregar os usuários.'
  } finally {
    carregando.value = false
    primeiraCarga.value = false
  }
}

// ============================================================
// PLANILHA DE USUÁRIOS (EM LOTE)
// ============================================================

async function baixarPlanilhaUsuarios() {
  limparAvisos()
  baixandoPlanilhaUsuarios.value = true

  try {
    const resposta = await fetch('/api/usuarios/planilha')

    if (!resposta.ok) {
      const dados = await resposta.json().catch(() => ({}))
      throw new Error(dados.erro || 'Erro ao gerar a planilha de usuários.')
    }

    const blob = await resposta.blob()
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'usuarios.xlsx'
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  } catch (e) {
    erro.value = e.message || 'Erro ao gerar a planilha de usuários.'
  } finally {
    baixandoPlanilhaUsuarios.value = false
  }
}

async function analisarPlanilhaUsuarios() {
  if (!arquivoUsuarios.value) {
    return
  }

  limparAvisos()
  analisandoUsuarios.value = true
  resetarOrdenacaoLote()

  try {
    const corpo = new FormData()
    corpo.append('arquivo', arquivoUsuarios.value)

    const resposta = await fetch('/api/usuarios/planilha/previa', {
      method: 'POST',
      body: corpo
    })

    const dados = await resposta.json()

    // a prévia com linhas em erro volta 200 com a lista de erros dentro;
    // 400 aqui é problema no arquivo inteiro (coluna faltando, não é xlsx)
    if (!resposta.ok) {
      throw new Error(dados.erro || 'Erro ao analisar a planilha.')
    }

    planoUsuarios.value = dados
  } catch (e) {
    erro.value = e.message || 'Erro ao analisar a planilha.'
  } finally {
    analisandoUsuarios.value = false
  }
}

async function aplicarPlanilhaUsuarios() {
  if (!arquivoUsuarios.value) {
    return
  }

  limparAvisos()
  aplicandoUsuarios.value = true

  try {
    const corpo = new FormData()
    corpo.append('arquivo', arquivoUsuarios.value)

    const resposta = await fetch('/api/usuarios/planilha/aplicar', {
      method: 'POST',
      body: corpo
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      planoUsuarios.value = dados.plano || planoUsuarios.value
      throw new Error(dados.erro || 'Erro ao aplicar a planilha.')
    }

    sucesso.value =
      `Usuários atualizados: ${dados.criados} novo(s), ` +
      `${dados.atualizados} alterado(s), ${dados.ignoradas} sem mudança.`
    arquivoUsuarios.value = null
    planoUsuarios.value = null
    await carregarTudo()
  } catch (e) {
    erro.value = e.message || 'Erro ao aplicar a planilha.'
  } finally {
    aplicandoUsuarios.value = false
  }
}

const pendentes = computed(() => usuarios.value.filter(pessoa => pessoa.pendente))
const aprovandoId = ref(null)

// Libera a conta criada pela própria pessoa (ver rotas/usuarios.py, aprovar_usuario).
async function aprovarUsuario(pessoa) {
  limparAvisos()
  aprovandoId.value = pessoa.id

  try {
    const resposta = await fetch(`/api/usuarios/${pessoa.id}/aprovar`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}'
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Não foi possível aprovar o cadastro.')
    }

    sucesso.value = `${dados.mensagem} Defina o nível e os vínculos em Editar.`
    await carregarTudo()
  } catch (e) {
    erro.value = e.message || 'Não foi possível aprovar o cadastro.'
  } finally {
    aprovandoId.value = null
  }
}

// Recusar = apagar a conta pendente; a pessoa pode pedir de novo.
async function recusarCadastro(pessoa) {
  const confirmado = await confirmar(
    `Recusar o cadastro de "${pessoa.nome}" (${pessoa.usuario})?\n\n` +
      'A solicitação é apagada e a pessoa não consegue entrar.'
  )

  if (!confirmado) {
    return
  }

  limparAvisos()

  try {
    const resposta = await fetch(`/api/usuarios/${pessoa.id}`, { method: 'DELETE' })
    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Não foi possível recusar o cadastro.')
    }

    sucesso.value = 'Cadastro recusado.'
    await carregarTudo()
  } catch (e) {
    erro.value = e.message || 'Não foi possível recusar o cadastro.'
  }
}

const resetandoId = ref(null)
const temporaria = reactive({ aberto: false, nome: '', login: '', senha: '', copiada: false })

async function resetarSenha(pessoa) {
  const confirmado = await confirmar(
    `Gerar uma senha temporária para "${pessoa.nome}" (${pessoa.usuario})?\n\n` +
      'A senha atual deixa de valer e as sessões abertas são encerradas.',
    { titulo: 'Resetar senha', textoConfirmar: 'Resetar' }
  )
  if (!confirmado) return

  limparAvisos()
  resetandoId.value = pessoa.id
  try {
    const resposta = await fetch(`/api/usuarios/${pessoa.id}/resetar-senha`, { method: 'POST' })
    const dados = await resposta.json()
    if (!resposta.ok || dados.erro) throw new Error(dados.erro || 'Não foi possível resetar a senha.')
    Object.assign(temporaria, { aberto: true, nome: pessoa.nome, login: dados.usuario, senha: dados.senha_temporaria, copiada: false })
    await carregarTudo()
  } catch (e) {
    erro.value = e.message || 'Não foi possível resetar a senha.'
  } finally {
    resetandoId.value = null
  }
}

async function copiarTemporaria() {
  try {
    await navigator.clipboard.writeText(temporaria.senha)
    temporaria.copiada = true
  } catch {
    // sem área de transferência: a senha está na caixa para copiar à mão
  }
}

function fecharTemporaria() {
  Object.assign(temporaria, { aberto: false, senha: '' })
}

const desbloqueandoId = ref(null)

// Zera as senhas erradas registradas para a conta (ver rotas/usuarios.py,
// desbloquear_usuario), sem esperar os 15 minutos do bloqueio.
async function desbloquearUsuario(pessoa) {
  limparAvisos()
  desbloqueandoId.value = pessoa.id

  try {
    const resposta = await fetch(`/api/usuarios/${pessoa.id}/desbloquear`, {
      method: 'POST'
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Não foi possível liberar o acesso.')
    }

    sucesso.value = `Acesso de ${pessoa.nome} liberado.`
    await carregarTudo()
  } catch (e) {
    erro.value = e.message || 'Não foi possível liberar o acesso.'
  } finally {
    desbloqueandoId.value = null
  }
}

async function removerUsuario(pessoa) {
  const subordinados = usuarios.value.filter(u => u.responsavel_id === pessoa.id).length
  const avisoSubordinados = subordinados
    ? `\n\n${subordinados} usuário(s) respondem a ele e ficam sem responsável. ` +
      'Quem está acima dele deixa de enxergar as equipes deles.'
    : ''

  const confirmado = await confirmar(
    `Excluir o usuário "${pessoa.nome}" (${pessoa.usuario})?\n\n` +
      'Ele perde o acesso imediatamente. Isso não pode ser desfeito.' +
      avisoSubordinados
  )

  if (!confirmado) {
    return
  }

  limparAvisos()

  try {
    const resposta = await fetch(`/api/usuarios/${pessoa.id}`, {
      method: 'DELETE'
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Não foi possível remover o usuário.')
    }

    sucesso.value = 'Usuário removido.'
    await carregarTudo()
  } catch (e) {
    erro.value = e.message || 'Não foi possível remover o usuário.'
  }
}

// trocar para um nível que ignora vínculos limpa o que estava escolhido
watch(nivelIgnoraVinculos, ignora => {
  if (ignora) {
    for (const tipo of Object.keys(formulario.vinculos)) {
      formulario.vinculos[tipo] = []
    }
  }
})

watch(nivelDoResponsavel, permitido => {
  if (!permitido) {
    formulario.responsavel_id = null
  }
})

onMounted(carregarTudo)

// Conta de acesso e seus vínculos.
const refDialogoUsuario = ref(null)

function abrirNovo(...args) {
  return refDialogoUsuario.value.abrirNovo(...args)
}

function abrirEdicao(...args) {
  return refDialogoUsuario.value.abrirEdicao(...args)
}

const telaDialogoUsuario = {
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
}

// Detalhe da planilha de usuários.
const refDialogoLoteUsuarios = ref(null)

function abrirDetalheLoteUsuarios(...args) {
  return refDialogoLoteUsuarios.value.abrirDetalheLoteUsuarios(...args)
}

const telaDialogoLoteUsuarios = {
  chipsLoteUsuarios,
  ordenacaoLote,
  ordenarLote,
  planoUsuarios,
  resetarOrdenacaoLote
}
</script>

<style scoped src="../css/paginas/usuarios.css"></style>
