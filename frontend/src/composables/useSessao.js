import { computed, ref } from 'vue'
import { CHAVE_BASES_SELECIONADAS } from '../utils/equipes'

// Estado fora da função: quem está logado é um dado só, compartilhado por
// todas as telas e pelo guarda de rota.
const usuario = ref(null)
const niveis = ref([])
const tiposVinculo = ref({})
const setoresNegocio = ref([])
const setoresIndiretos = ref([])
const carregada = ref(false)

// Tipo, setor, gerente, coordenador e supervisor escolhidos nos filtros do Resumo e do
// Banco de Dados. Ficam aqui, fora das telas, porque cada tela é recriada a
// cada troca de aba: sem isto o filtro se perderia ao ir de uma para a outra.
// Guardam só valores reais (nunca o "Todos" de cada tela) e só em memória:
// recarregar a página ou sair da conta volta tudo ao padrão.
function filtrosVazios() {
  return { tipos: [], setores: [], gerentes: [], coordenadores: [], supervisores: [] }
}

const filtrosCompartilhados = ref(filtrosVazios())

let carregamentoEmAndamento = null

async function buscarSessao() {
  const resposta = await fetch('/api/sessao')
  const dados = await resposta.json()

  usuario.value = dados.autenticado ? dados.usuario : null
  niveis.value = dados.niveis || []
  tiposVinculo.value = dados.tipos_vinculo || {}
  setoresNegocio.value = dados.setores_negocio || []
  setoresIndiretos.value = dados.setores_indiretos || []
  carregada.value = true

  return usuario.value
}

/**
 * Garante que a sessão foi consultada uma vez. Chamadas simultâneas (o guarda
 * de rota e a tela, por exemplo) compartilham a mesma requisição.
 */
async function garantirSessao() {
  if (carregada.value) {
    return usuario.value
  }

  carregamentoEmAndamento =
    carregamentoEmAndamento ||
    buscarSessao().finally(() => {
      carregamentoEmAndamento = null
    })

  return carregamentoEmAndamento
}

async function entrar(login, senha) {
  const resposta = await fetch('/api/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ usuario: login, senha })
  })

  const dados = await resposta.json()

  if (!resposta.ok || dados.erro) {
    const erro = new Error(dados.erro || 'Não foi possível entrar.')
    // a tela de login usa o 429 para mostrar o aviso fixo de bloqueio
    erro.status = resposta.status
    // conta criada pela própria pessoa e ainda não aprovada
    erro.pendente = Boolean(dados.pendente)
    throw erro
  }

  // relê a sessão para trazer também níveis e tipos de vínculo
  await buscarSessao()

  return usuario.value
}

/** Autocadastro: cria a conta como pendente; um administrador aprova depois. */
async function solicitarCadastro({ nome, usuario: login, senha, chapa }) {
  const resposta = await fetch('/api/cadastro', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ nome, usuario: login, senha, chapa })
  })

  const dados = await resposta.json().catch(() => ({}))

  if (!resposta.ok || dados.erro) {
    throw new Error(dados.erro || 'Não foi possível enviar o cadastro.')
  }

  return dados
}

// O filtro de base fica no localStorage, que é do navegador e não da conta.
// Sem o id do usuário na chave, quem entrasse depois no mesmo computador
// herdaria o filtro de quem saiu.
function chaveBasesSelecionadas() {
  const id = usuario.value?.id
  return id == null ? null : `${CHAVE_BASES_SELECIONADAS}_${id}`
}

function lerBasesSelecionadas() {
  const chave = chaveBasesSelecionadas()
  if (!chave) {
    return []
  }
  try {
    const salvo = JSON.parse(localStorage.getItem(chave) || '[]')
    return Array.isArray(salvo) ? salvo : []
  } catch {
    return []
  }
}

function gravarBasesSelecionadas(bases) {
  const chave = chaveBasesSelecionadas()
  if (!chave) {
    return
  }
  try {
    localStorage.setItem(chave, JSON.stringify(bases))
  } catch {
    // sem localStorage (aba anônima, bloqueio): o filtro só não persiste
  }
}

function limparBasesSelecionadas() {
  try {
    const chave = chaveBasesSelecionadas()
    if (chave) {
      localStorage.removeItem(chave)
    }
    // chave antiga, global, gravada antes de o filtro ser separado por conta
    localStorage.removeItem(CHAVE_BASES_SELECIONADAS)
  } catch {
    // nada a limpar se o localStorage não está disponível
  }
}

async function sair() {
  try {
    await fetch('/api/logout', { method: 'POST' })
  } finally {
    limparBasesSelecionadas()
    filtrosCompartilhados.value = filtrosVazios()
    usuario.value = null
    carregada.value = true
  }
}

/** Chamado quando a API responde 401: a sessão caiu por trás da tela. */
function marcarSessaoExpirada() {
  filtrosCompartilhados.value = filtrosVazios()
  usuario.value = null
  carregada.value = true
}

export function useSessao() {
  return {
    usuario,
    niveis,
    tiposVinculo,
    setoresNegocio,
    setoresIndiretos,
    autenticado: computed(() => Boolean(usuario.value)),
    temPermissao: permissao => {
      const tem = nome => Boolean(usuario.value?.permissoes?.includes(nome))
      // a tela de Vagas abre para quem gerencia e, só para olhar, ao Visualizador
      if (permissao === PODE_VER_VAGAS) {
        return tem(PODE_GERENCIAR_VAGAS) || Boolean(usuario.value?.somente_leitura)
      }
      return tem(permissao)
    },
    garantirSessao,
    buscarSessao,
    entrar,
    solicitarCadastro,
    sair,
    lerBasesSelecionadas,
    gravarBasesSelecionadas,
    filtrosCompartilhados,
    marcarSessaoExpirada
  }
}

// Permissões, iguais às do auth.py
export const PODE_VER_RESUMO = 'ver_resumo'
export const PODE_VER_EQUIPES = 'ver_equipes'
export const PODE_VER_INDIRETOS = 'ver_indiretos'
export const PODE_REMOVER_ALOCACAO = 'remover_alocacao'
export const PODE_GERENCIAR_VAGAS = 'gerenciar_vagas'
export const PODE_VER_VAGAS = 'ver_vagas'
export const PODE_GERENCIAR_USUARIOS = 'gerenciar_usuarios'
export const PODE_GERENCIAR_COLABORADORES = 'gerenciar_colaboradores'
export const PODE_VER_JORNADA = 'ver_jornada'
export const PODE_EDITAR_ESCALA = 'editar_escala'
export const PODE_VER_HORAS_EXTRAS = 'ver_horas_extras'
export const PODE_GERENCIAR_HORAS_EXTRAS = 'gerenciar_horas_extras'
