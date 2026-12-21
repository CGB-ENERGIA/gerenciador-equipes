// Janela de detalhe e de listas da Análise de Horas Extras (dia a dia do colaborador, quem compõe uma semana, etc.).
import { reactive } from 'vue'
import { apiHE } from './useAnaliseHE'
import { LIM, infoDe } from '../utils/he/analise'
import { N, dbr, fmt } from '../utils/he/formato'

// hora na lista: negativa (saldo a compensar) em vermelho suave
const hc = (v, b = false) => ({ t: fmt(v), neg: v < 0, b })

/**
 * Célula de lista: texto simples ou { t, b (negrito), neg (vermelho), sub (cinza pequeno), dot (cor) }.
 * Linha de lista: { chapa, celulas: [...] }; clicar na linha abre o dia a dia do colaborador.
 */
export function useModalHE(he) {
  const modal = reactive({
    aberto: false,
    tipo: 'lista', // lista | detalhe
    titulo: '',
    colab: null, // detalhe: { chapa, nome, ... } (o nome vira link para o banco de horas)
    carregando: false,
    erro: '',
    cab: [],
    linhas: [],
    nota: '',
    dias: [],
    aoIrParaBanco: null
  })

  function fechar() {
    modal.aberto = false
  }

  function lista(titulo, cab, linhas, nota = '') {
    Object.assign(modal, { aberto: true, tipo: 'lista', titulo, colab: null, carregando: false, erro: '', cab, linhas, nota, dias: [] })
  }

  function carregandoLista(titulo) {
    Object.assign(modal, { aberto: true, tipo: 'lista', titulo, colab: null, carregando: true, erro: '', cab: [], linhas: [], nota: '', dias: [] })
  }

  function falhou(e) {
    modal.carregando = false
    modal.erro = 'Não foi possível carregar: ' + e.message
  }

  async function detalhe(ch) {
    const v = he.view
    const c =
      v.colabs.find(x => x.chapa === ch) ||
      (() => {
        const x = he.colabs.find(y => y[0] === ch)
        return x ? { chapa: ch, nome: x[1], ci: infoDe(he.cad, ch), total: 0, ent: 0, alm: 0, sai: 0 } : null
      })()
    if (!c) return
    Object.assign(modal, { aberto: true, tipo: 'detalhe', titulo: '', colab: c, carregando: true, erro: '', cab: [], linhas: [], nota: '', dias: [] })
    try {
      const r = await apiHE('/api/he-analise', 'POST', { acao: 'dias', chapa: ch, de: he.d1 || null, ate: he.d2 || null, tol: LIM.tol })
      modal.dias = r.dias
      modal.carregando = false
    } catch (e) {
      falhou(e)
    }
  }

  // quem compõe a semana ou o dia da semana clicado
  async function quando(tipo, valor) {
    const DN = ['domingos', 'segundas', 'terças', 'quartas', 'quintas', 'sextas', 'sábados']
    const tit = tipo === 'semana' ? `Semana de ${dbr(valor).slice(0, 5)}` : `Todos os ${DN[+valor]} do recorte`
    carregandoLista(tit)
    try {
      const chapas = he.chapasDaBusca()
      const r = await apiHE('/api/he-analise', 'POST', { acao: 'quando', tipo, valor: String(valor), de: he.d1 || null, ate: he.d2 || null, tol: LIM.tol, chapas })
      const nm = new Map(he.colabs.map(c => [c[0], c[1]]))
      const tot = r.linhas.reduce((a, x) => a + x.tot, 0)
      lista(
        `${tit} · ${N(r.linhas.length)} colaboradores · HE líquida ${fmt(tot)}`,
        ['Chapa', 'Colaborador', 'Base', 'Entrada', 'Almoço', 'Saída', 'Total', 'Dias', 'Dias e horas'],
        r.linhas.map(x => ({
          chapa: x.chapa,
          celulas: [x.chapa, nm.get(x.chapa) || '—', infoDe(he.cad, x.chapa).base, hc(x.ent), hc(x.alm), hc(x.sai), hc(x.tot, true), x.dias, { t: x.datas || '', sub: true }]
        })),
        'Clique num colaborador para ver o dia a dia. Horas negativas (em vermelho) são saldo a compensar.'
      )
    } catch (e) {
      falhou(e)
    }
  }

  // dias com número ímpar de batidas, seguindo o período e os filtros da tela
  async function impares() {
    carregandoLista('Dias com batidas ímpares')
    try {
      const ok = he.view.colabs.map(c => c.chapa)
      const r = await apiHE('/api/he-analise', 'POST', { acao: 'impares', de: he.d1 || null, ate: he.d2 || null, chapas: ok })
      const nm = new Map(he.colabs.map(c => [c[0], c[1]]))
      lista(
        `Dias com batidas ímpares · ${N(r.linhas.length)}${r.linhas.length >= 3000 ? '+' : ''} dias`,
        ['Chapa', 'Colaborador', 'Base', 'Data', 'Qtd.', 'Batidas'],
        r.linhas.map(x => ({
          chapa: x.chapa,
          celulas: [x.chapa, nm.get(x.chapa) || '—', infoDe(he.cad, x.chapa).base, dbr(x.data), x.batidas.length, x.batidas.map(fmt).join(' · ')]
        })),
        'Estes dias ficam fora da jornada média e da HE. Corrija a batida que falta no ponto. Clique num colaborador para ver o dia a dia.'
      )
    } catch (e) {
      falhou(e)
    }
  }

  return { modal, fechar, lista, detalhe, quando, impares }
}
