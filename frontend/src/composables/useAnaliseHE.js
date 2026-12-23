// Estado e carregamento da Análise de Horas Extras (tela nativa em Vue).
// O servidor calcula tudo por pessoa uma vez por período; filtrar é só escolher as pessoas e somar aqui.
import { computed, reactive, ref, shallowRef, watch } from 'vue'
import { mesDe, partesPorChapa, periodoPadrao, periodosDaMeta } from '../utils/he/metas'
import { FIL, LIM, aplicarSel, montarCad, montarView, opcoesDosFiltros, infoDe, chapasFiltradas } from '../utils/he/analise'

export async function apiHE(url, metodo = 'GET', corpo) {
  const opcoes = { method: metodo, cache: 'no-store' }
  if (corpo) {
    opcoes.headers = { 'content-type': 'application/json' }
    opcoes.body = JSON.stringify(corpo)
  }
  const r = await fetch(url, opcoes)
  let d = {}
  try {
    d = await r.json()
  } catch {
    /* corpo vazio */
  }
  if (!r.ok) throw new Error(d.erro || 'Erro ' + r.status)
  return d
}

const filtrosVazios = () => Object.fromEntries(FIL.map(([id]) => [id, []]))

export function useAnaliseHE() {
  const pronta = ref(false)
  const carregando = ref(false)
  const aviso = ref('')
  const fonte = ref('')
  const semBatidas = ref(false)

  const d1 = ref('')
  const d2 = ref('')
  const texto = ref('')
  const sel = reactive(filtrosVazios())
  // período escolhido (ent, alm, sai) e a base dele
  const periodo = ref(null)
  const periodoBase = ref(null)
  const sortK = ref('total')
  const sortDir = ref(-1)

  const cad = shallowRef(new Map())
  const colabs = shallowRef([])
  const opcoes = shallowRef({})
  const view0 = shallowRef(null)
  const view = computed(() => aplicarSel(view0.value, periodo.value))

  // metas de HE por coordenador: [[mes, coordenador, horas]]
  const metas = shallowRef([])
  const mesDaMeta = computed(() => mesDe(d2.value) || mesDe(new Date().toISOString()))
  const periodosMeta = computed(() => periodosDaMeta(d1.value, d2.value))
  const partesMeta = computed(() => partesPorChapa(colabs.value, cad.value, metas.value, periodosMeta.value))
  async function carregarMetas() {
    try {
      metas.value = (await apiHE('/api/he-dados?tipo=metas')).metas || []
    } catch {
      metas.value = []
    }
  }

  // ponto bruto: dias provisórios (do relógio) ainda sem o tratado
  const bruto = shallowRef(null)
  async function carregarBruto() {
    try {
      const r = await apiHE('/api/he-dados?tipo=bruto_resumo')
      bruto.value = r.dias_bruto ? r : null
    } catch {
      bruto.value = null
    }
  }

  const bancos = shallowRef([])
  const focoBanco = ref(null)
  const nivelGestor = ref(false)

  // ---- cache por período (últimos 4)
  const BASES = new Map()
  function carga(de, ate) {
    const k = de + '|' + ate
    let p = BASES.get(k)
    if (!p) {
      p = apiHE('/api/he-analise', 'POST', { acao: 'resumo', de: de || null, ate: ate || null, tol: LIM.tol, chapas: null })
      BASES.set(k, p)
      p.catch(() => BASES.delete(k))
      if (BASES.size > 4) BASES.delete(BASES.keys().next().value)
    }
    return p
  }

  let busca = 0
  async function buscar() {
    const id = ++busca
    const tudo = await carga(d1.value, d2.value)
    if (id !== busca) return false // chegou uma busca mais nova
    view0.value = montarView(tudo, colabs.value, cad.value, texto.value, sel)
    return true
  }

  let atraso = null
  async function atualizar() {
    clearTimeout(atraso)
    carregando.value = true
    try {
      await buscar()
      aviso.value = ''
    } catch (e) {
      aviso.value = 'Não foi possível atualizar a análise: ' + e.message
    } finally {
      carregando.value = false
    }
  }
  const atualizarComAtraso = () => {
    clearTimeout(atraso)
    atraso = setTimeout(atualizar, 120)
  }

  async function carregar(gestor) {
    nivelGestor.value = !!gestor
    BASES.clear()
    if (carregando.value && !pronta.value) return
    carregando.value = true
    aviso.value = 'Calculando a análise no servidor…'
    try {
      // tudo de uma vez: cada ida ao servidor em sequência somava na abertura
      const listas = Promise.all([
        apiHE('/api/he-dados?tipo=colabs'),
        apiHE('/api/he-dados?tipo=cadastro'),
        carregarMetas(),
        carregarBruto()
      ])
      listas.catch(() => {}) // o erro é tratado no await abaixo
      carga(...periodoPadrao())
      const res = await apiHE('/api/he-dados?tipo=resumo')
      if (!res.linhas) {
        semBatidas.value = true
        aviso.value =
          'O banco ainda não tem batidas. ' +
          (gestor
            ? 'Use a aba Carga da base para enviar a primeira planilha.'
            : 'Peça a quem alimenta a base para enviar a primeira planilha.')
        return
      }
      semBatidas.value = false
      const [cb, cd] = await listas
      cad.value = montarCad(cd.cadastro)
      colabs.value = cb.colabs
      opcoes.value = opcoesDosFiltros(cb.colabs, cad.value)
      // valores marcados que não existem mais saem
      for (const [id] of FIL) sel[id] = sel[id].filter(v => opcoes.value[id].includes(v))
      ;[d1.value, d2.value] = periodoPadrao(res.ate)
      const fora = cb.fora ? ` ${cb.fora.toLocaleString('pt-BR')} sem cadastro ou desligados ficam fora da análise.` : ''
      fonte.value = { res, fora }
      bancos.value = res.dins || []
      aviso.value = ''
      pronta.value = true
      await atualizar()
    } catch (e) {
      aviso.value = 'Não foi possível carregar: ' + e.message
    } finally {
      carregando.value = false
    }
  }

  // ---- filtros
  function fSet(id, valor) {
    const a = sel[id]
    sel[id] = a.includes(valor) ? a.filter(v => v !== valor) : [...a, valor]
  }
  const filtrosAtivos = computed(() => {
    let n = 0
    for (const [id] of FIL) n += sel[id].length
    if (texto.value.trim()) n++
    if (periodo.value) n++
    return n
  })
  function limparTudo() {
    for (const [id] of FIL) sel[id] = []
    texto.value = ''
    periodo.value = null
    periodoBase.value = null
    sortK.value = 'total'
    sortDir.value = -1
  }
  function limparPeriodo() {
    periodo.value = null
    periodoBase.value = null
    sortK.value = 'total'
    sortDir.value = -1
  }
  // card de período: vale para a tela toda
  function escolherPeriodo(k) {
    periodo.value = periodo.value === k ? null : k
    periodoBase.value = null
    sortK.value = periodo.value || 'total'
    sortDir.value = -1
  }
  // trecho de base: período + filtro de base, na tela toda
  function escolherPeriodoBase(k, base) {
    const igual = periodo.value === k && sel.f_base.join('|') === base
    periodo.value = igual ? null : k
    sel.f_base = igual ? [] : [base]
    periodoBase.value = null
    sortK.value = periodo.value || 'total'
    sortDir.value = -1
  }

  // buscar de novo quando muda a busca, o período ou algum filtro de filiação
  watch(
    () => [texto.value, d1.value, d2.value, ...FIL.map(([id]) => sel[id].join('\u0001'))],
    () => {
      if (pronta.value) atualizarComAtraso()
    }
  )

  const info = ch => infoDe(cad.value, ch)
  const chapasDaBusca = () => chapasFiltradas(colabs.value, cad.value, texto.value, sel)

  return {
    pronta,
    carregando,
    aviso,
    fonte,
    semBatidas,
    d1,
    d2,
    texto,
    sel,
    periodo,
    periodoBase,
    sortK,
    sortDir,
    cad,
    colabs,
    opcoes,
    view0,
    view,
    bancos,
    metas,
    bruto,
    mesDaMeta,
    partesMeta,
    periodosMeta,
    carregarMetas,
    focoBanco,
    nivelGestor,
    carregar,
    atualizar,
    fSet,
    filtrosAtivos,
    limparTudo,
    limparPeriodo,
    escolherPeriodo,
    escolherPeriodoBase,
    info,
    chapasDaBusca
  }
}
