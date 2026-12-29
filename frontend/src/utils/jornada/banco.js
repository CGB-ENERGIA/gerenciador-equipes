// Acesso à API da Jornada (/api/jornada) com a mesma interface que a tela usa (doc/collection/onSnapshot/lote).
// Cada coleção (emps, cic, fer, aus, aj, bh, pt, tp) é lida de novo a cada 20 s e depois de cada gravação;
// a leitura periódica só pergunta a versão (contagem + última alteração) e baixa tudo se mudou.
// Só o gestor de Horas Extras grava: o servidor responde 403 e a tela avisa.
const API = '/api/jornada'

const erro = (st, msg) =>
  Object.assign(new Error(msg || 'Erro ' + st), {
    code: st === 403 ? 'invalid_argument' : st === 413 ? 'quota_exceeded' : 'falha'
  })

/**
 * opcoes.fetchFn: para testes; opcoes.gravando(): há gravação a caminho (a leitura espera);
 * opcoes.intervalo: ms entre leituras (20000); opcoes.visivel(): a aba está visível.
 */
export function criarBanco(opcoes = {}) {
  const fetchFn = opcoes.fetchFn || ((...a) => fetch(...a))
  const gravando = opcoes.gravando || (() => false)
  const visivel = opcoes.visivel || (() => typeof document === 'undefined' || !document.hidden)
  const escuta = []
  let pausado = false
  let timer = null

  async function chamar(url, corpo) {
    const r = await fetchFn(url, {
      method: corpo ? 'POST' : 'GET',
      cache: 'no-store',
      headers: corpo ? { 'content-type': 'application/json' } : {},
      body: corpo ? JSON.stringify(corpo) : undefined
    })
    let d = {}
    try {
      d = await r.json()
    } catch {
      /* resposta sem corpo */
    }
    if (!r.ok) throw erro(r.status, d.erro)
    return d
  }

  async function atualizar(o, forcar) {
    const q = '?col=' + encodeURIComponent(o.col) + (o.ym ? '&ym=' + encodeURIComponent(o.ym.join(',')) : '')
    try {
      if (!forcar && o.ver != null) {
        const v = await chamar(API + q + '&ver=1')
        if (v.v === o.ver) return
      }
      const d = await chamar(API + q)
      if (gravando() && o.avisou) return // há gravação a caminho: a próxima leitura traz tudo
      o.ver = d.v != null ? d.v : null
      const docs = d.docs.map(x => ({ id: x.id, data: () => x.data }))
      const h = JSON.stringify(d.docs)
      if (h !== o.ultimo) {
        o.ultimo = h
        o.ok({ docs, metadata: { fromCache: false } })
      } else if (!o.avisou) {
        o.ok({ docs, metadata: { fromCache: false } })
      }
      o.avisou = true
    } catch (e) {
      if (o.err) o.err(e)
    }
  }

  const todas = forcar => escuta.forEach(o => atualizar(o, forcar))
  const depois = () => setTimeout(() => todas(true), 150)

  const consulta = (col, ym) => ({
    where: (_c, _op, v) => consulta(col, v),
    onSnapshot(ok, err) {
      const o = { col, ym, ok, err, ultimo: null }
      escuta.push(o)
      atualizar(o)
      return () => {
        const i = escuta.indexOf(o)
        if (i >= 0) escuta.splice(i, 1)
      }
    }
  })

  const db = {
    lote: async (col, docs, auto = false) => {
      await chamar(API, { op: 'setmany', col, docs, ...(auto ? { auto } : {}) })
      depois()
    },
    collection: col => consulta(col, null),
    doc(path) {
      const [col, id] = path.split('/')
      const enviar = async (op, data) => {
        await chamar(API, { op, col, id, data })
        depois()
      }
      return { set: d => enviar('set', d), update: d => enviar('update', d), delete: () => enviar('delete') }
    }
  }

  return {
    db,
    // a tela escondida não consulta; ao voltar, lê na hora
    pausar() {
      pausado = true
    },
    reativar() {
      pausado = false
      todas(false)
    },
    iniciar(intervalo = opcoes.intervalo || 20000) {
      this.parar()
      timer = setInterval(() => {
        if (visivel() && !pausado) todas(false)
      }, intervalo)
    },
    parar() {
      if (timer) clearInterval(timer)
      timer = null
      escuta.length = 0
    },
    recarregar: todas
  }
}

// cadastro de colaboradores para conferir a escala (banco da Gestão): chapa → colaborador
export async function lerCadastro(fetchFn = (...a) => fetch(...a)) {
  const r = await fetchFn('/api/jornada?conferir=1', { cache: 'no-store' })
  if (!r.ok) throw new Error(r.status)
  return r.json()
}
