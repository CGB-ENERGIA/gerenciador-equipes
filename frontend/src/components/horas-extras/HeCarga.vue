<template>
  <section id="vCarga">
    <div class="card">
      <h2>Importar planilhas</h2>
      <div
        id="drop"
        :class="{ over: sobre }"
        tabindex="0"
        role="button"
        aria-label="Selecionar planilhas para importar"
        @click="entrada.click()"
        @keydown.enter.prevent="entrada.click()"
        @keydown.space.prevent="entrada.click()"
        @dragover.prevent="sobre = true"
        @dragenter.prevent="sobre = true"
        @dragleave.prevent="sobre = false"
        @drop.prevent="soltou"
      >
        <b>Clique aqui ou arraste as planilhas (.xlsx)</b><br />
        <span class="note">Pode selecionar vários arquivos ao mesmo tempo. O sistema reconhece o tipo pela aba: Batidas, Cadastro (Pessoas alocadas, Indiretos, Colaboradores) ou Banco Dinâmica.</span>
      </div>
      <input ref="entrada" type="file" accept=".xlsx,.xlsm,.xls" multiple class="hidden" @change="escolheu" />
      <div class="row" style="margin-top: 12px; align-items: center; gap: 8px; flex-wrap: wrap">
        <span class="note">Precisa do formato certo? Baixe o modelo (colunas, exemplo e instruções):</span>
        <button type="button" @click="baixarModelo('batidas')">Modelo de batidas</button>
        <button type="button" @click="baixarModelo('bancodin')">Modelo do banco dinâmica</button>
      </div>
    </div>

    <div v-if="lidos" id="prev" class="card">
      <h2>Arquivos lidos</h2>
      <div id="prevtxt">
        <div v-if="lendo">Lendo os arquivos… (planilhas grandes levam alguns segundos)</div>
        <div v-for="(m, i) in mensagens" :key="i" style="margin-bottom: 6px">
          <span v-if="m.erro" class="bad-txt">{{ m.nome }}: {{ m.erro }}</span>
          <template v-else-if="m.tipo === 'batidas'">
            <b>Batidas</b> · {{ m.nome }} · {{ N(m.linhas) }} registros de {{ N(m.colabs) }} colaboradores · {{ dbr(m.de) }} a {{ dbr(m.ate) }}<template v-if="m.ignoradas"> · <span class="bad-txt">{{ N(m.ignoradas) }} linhas sem data foram ignoradas</span></template>
          </template>
          <template v-else>
            <b>Banco de horas / premissas</b> · {{ m.nome }}
            <template v-if="m.abas.length">
              <div class="note">Informe a <b>data de referência</b> de cada aba que deseja enviar (a data até a qual o banco foi atualizado, por exemplo 01/11, ou o dia 15 de um fechamento). Deixe em branco a que não quer enviar.</div>
              <div v-for="(a, k) in m.abas" :key="k" style="margin: 4px 0">
                {{ a.aba }} · {{ a.tipo === 'bancodin' ? 'banco dinâmica' : 'exportação do RM' }} · {{ N(a.linhas.length) }} linhas · referência
                <input v-model="periodos[a.id]" type="date" @input="limparPrevia" />
              </div>
            </template>
            <div v-if="m.premissas">Premissas: {{ N(m.premissas.filter(x => x.tipo === 'processo').length) }} centros de custo e {{ N(m.premissas.filter(x => x.tipo === 'base').length) }} seções</div>
          </template>
        </div>
      </div>
      <div class="row" style="margin-top: 10px">
        <button class="pri" type="button" :disabled="!podeAnalisar || analisando" @click="analisar">Analisar planilha</button>
        <button type="button" :disabled="!podeEnviar || enviando" @click="enviar">Confirmar e aplicar</button>
        <span class="note">{{ msg }}</span>
      </div>
      <div v-if="RES" id="chips">
        <div class="note" style="margin: 8px 0 4px">Prévia: nada foi gravado ainda. Clique num resumo para ver os detalhes.</div>
        <div class="row" style="gap: 8px">
          <button v-for="c in chips" :key="c.d" class="chip" :style="{ '--cc': `var(${c.cor})` }" :disabled="!c.n || !['criados', 'atualizados', 'erros'].includes(c.d)" @click="abrirPrev(c.d)">{{ N(c.n) }} {{ c.rot }}</button>
        </div>
        <div v-if="RES.duplicadas" class="note" style="margin-top: 6px">{{ N(RES.duplicadas) }} linha(s) repetida(s) na planilha (mesma chave): vale a última.</div>
        <div v-if="RES.totalErros" class="fi alta" style="margin-top: 8px"><b>{{ N(RES.totalErros) }} linha(s) com erro impedem a aplicação.</b><div class="d">Clique no resumo vermelho para ver quais. Corrija a planilha e analise de novo.</div></div>
        <div v-else class="fi info" style="margin-top: 8px; --k: var(--pos)"><b>Sem erros. Pronto para aplicar.</b><div class="d">Clique em “Confirmar e aplicar” para gravar. Linha que não vier na planilha é mantida.</div></div>
      </div>
      <div class="note" style="margin-top: 8px">Primeiro o sistema <b>analisa</b> sem gravar nada e mostra o que é novo, o que muda (de → para) e as linhas com erro. Só depois de analisar, e sem erros, dá para confirmar. Linha nova entra; linha que mudou é atualizada e o antes/depois fica registrado; linha igual não muda nada; linha que não vier no arquivo é mantida.</div>
    </div>

    <div v-if="resultado.length" id="resul" class="card">
      <h2 class="ok-txt">Carga concluída</h2>
      <div v-for="[n, r] in resultado" :key="n">
        <b>{{ n }}</b> · {{ r.arquivo }}: {{ N(r.linhas) }} linhas · <b>{{ N(r.novas) }} novas</b> · <b>{{ N(r.alteradas) }} alteradas</b> · {{ N(r.iguais) }} iguais<template v-if="r.periodo_ini"> · período {{ dbr(r.periodo_ini) }} a {{ dbr(r.periodo_fim) }}</template>
      </div>
    </div>

    <div class="card">
      <h2>O que o banco tem</h2>
      <div id="resumo" class="note">
        <template v-if="erroCarga">{{ erroCarga }}</template>
        <template v-else-if="!dados">Carregando…</template>
        <template v-else-if="!dados.res.linhas">O banco ainda está vazio.</template>
        <template v-else>
          <b>Período das batidas no banco: {{ dbr(dados.res.de) }} a {{ dbr(dados.res.ate) }}</b> · {{ N(dados.res.linhas) }} registros de {{ N(dados.res.colaboradores) }} colaboradores. Cadastro: {{ N(dados.res.cadastro) }} chapas.
          <div class="tbl" style="max-height: none; margin-top: 8px">
            <table>
              <thead><tr><th>Mês</th><th>Período com batidas</th><th class="num">Dias</th><th class="num">Colaboradores</th><th class="num">Registros</th></tr></thead>
              <tbody>
                <tr v-for="m in dados.res.meses || []" :key="m.mes"><td>{{ m.mes.slice(5) }}/{{ m.mes.slice(0, 4) }}</td><td>{{ dbr(m.de) }} a {{ dbr(m.ate) }}</td><td class="num">{{ N(m.dias) }}</td><td class="num">{{ N(m.colaboradores) }}</td><td class="num">{{ N(m.linhas) }}</td></tr>
              </tbody>
            </table>
          </div>
        </template>
      </div>
    </div>

    <div class="card">
      <h2>Últimas cargas</h2>
      <div id="cargas" class="tbl" style="max-height: none">
        <table>
          <thead><tr><th>Quando</th><th>Tipo</th><th>Arquivo</th><th>Enviado por</th><th class="num">Linhas</th><th class="num">Novas</th><th class="num">Alteradas</th><th class="num">Iguais</th><th>Período</th></tr></thead>
          <tbody>
            <tr v-if="dados && !dados.res.cargas.length"><td colspan="9">Nenhuma carga ainda.</td></tr>
            <tr v-for="(c, i) in dados?.res.cargas || []" :key="i">
              <td>{{ quando(c.iniciada_em) }}</td><td>{{ c.tipo }}</td><td>{{ c.arquivo }}</td><td>{{ c.usuario_nome }}</td>
              <td class="num">{{ N(c.linhas) }}</td><td class="num">{{ N(c.novas) }}</td><td class="num">{{ N(c.alteradas) }}</td><td class="num">{{ N(c.iguais) }}</td>
              <td>{{ c.periodo_ini ? dbr(c.periodo_ini) + ' a ' + dbr(c.periodo_fim) : '—' }}<span v-if="!c.concluida_em" class="tag bad"> incompleta</span></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h2>Correções do banco de horas</h2>
      <div class="note" style="margin-bottom: 6px">Fechamentos reenviados com valores diferentes: o novo substitui o antigo e o que era fica aqui. O histórico não pode ser alterado nem apagado.</div>
      <div id="ajBanco" class="tbl">
        <div v-if="erroBanco" class="note" style="padding: 8px">{{ erroBanco }}</div>
        <div v-else-if="ajBanco && !ajBanco.length" class="note" style="padding: 8px">Nenhuma correção até agora.</div>
        <table v-else-if="ajBanco">
          <thead><tr><th>Quando</th><th>Fechamento</th><th>Colaborador</th><th>O que mudou</th></tr></thead>
          <tbody>
            <tr v-for="(a, i) in ajBanco" :key="i">
              <td>{{ quando(a.em) }}</td><td>{{ dbr(a.periodo) }}</td><td>{{ a.chapa }} · {{ a.nome || '' }}</td>
              <td><div v-for="c in a.campos" :key="c">{{ c }}: {{ vBanco(c, a.antes) }} → <b>{{ vBanco(c, a.depois) }}</b></div></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h2>Últimos ajustes</h2>
      <div class="note" style="margin-bottom: 6px">Linhas que vieram diferentes do que já estava no banco. O histórico não pode ser alterado nem apagado.</div>
      <div id="ajustes" class="tbl">
        <table>
          <thead><tr><th>Quando</th><th>Chapa</th><th>Colaborador</th><th>Dia</th><th>O que mudou (antes → depois)</th></tr></thead>
          <tbody>
            <tr v-if="dados && !dados.aj.ajustes.length"><td colspan="5">Nenhum ajuste registrado.</td></tr>
            <tr v-for="(a, i) in dados?.aj.ajustes || []" :key="i">
              <td>{{ quando(a.em) }}</td><td>{{ a.chapa }}</td><td>{{ a.nome }}</td><td>{{ dbr(a.data) }}</td>
              <td><template v-for="(c, k) in a.campos" :key="c">{{ k ? ' · ' : '' }}{{ c }}: {{ vAj(c, a.antes) }} → <b>{{ vAj(c, a.depois) }}</b></template></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div v-if="prev" id="modalPrev" style="display: flex" @click.self="prev = null" @keydown.esc="prev = null">
      <div class="card" style="max-width: min(1100px, 98vw); width: 100%; margin: 0">
        <div class="row" style="justify-content: space-between"><b>{{ prev.titulo }}</b><button type="button" @click="prev = null">Fechar</button></div>
        <div class="tbl" style="margin-top: 10px; max-height: 70vh">
          <table>
            <thead v-if="prev.d === 'criados'"><tr><th>Origem</th><th>Chapa / chave</th><th>Nome</th><th>Referência</th></tr></thead>
            <thead v-else-if="prev.d === 'atualizados'"><tr><th>Origem</th><th>Chapa / chave</th><th>Nome</th><th>Referência</th><th>Campo</th><th>De</th><th>Para</th></tr></thead>
            <thead v-else><tr><th>Origem</th><th>Linha</th><th>Chapa / chave</th><th>Nome</th><th>Erro</th></tr></thead>
            <tbody v-if="prev.d === 'criados'">
              <tr v-for="(x, i) in prev.lista" :key="i"><td>{{ x.tipo }}</td><td>{{ x.chapa }}</td><td>{{ x.nome || '—' }}</td><td>{{ ref_(x.data) }}</td></tr>
            </tbody>
            <tbody v-else-if="prev.d === 'atualizados'">
              <template v-for="(x, i) in prev.lista" :key="i">
                <tr v-for="(m, k) in x.mudancas" :key="k" :style="k === 0 ? 'border-top: 2px solid var(--linha-forte)' : ''">
                  <td>{{ k ? '' : x.tipo }}</td><td>{{ k ? '' : x.chapa }}</td><td>{{ k ? '' : x.nome || '—' }}</td><td>{{ k ? '' : ref_(x.data) }}</td>
                  <td><b>{{ m.campo }}</b></td><td class="zero">{{ m.de }}</td><td><b style="color: var(--pos)">{{ m.para }}</b></td>
                </tr>
              </template>
            </tbody>
            <tbody v-else>
              <tr v-for="(x, i) in prev.lista" :key="i"><td>{{ x.tipo }}</td><td>{{ x.linha == null ? '—' : x.linha }}</td><td>{{ x.chapa || '—' }}</td><td>{{ x.nome || '—' }}</td><td style="color: var(--bad)">{{ x.erro }}</td></tr>
            </tbody>
            <tfoot v-if="prev.total > prev.lista.length"><tr><td colspan="7" class="note">Mostrando os primeiros {{ N(prev.lista.length) }} de {{ N(prev.total) }}.</td></tr></tfoot>
          </table>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { apiHE } from '../../composables/useAnaliseHE'
import { N, dbr, fmt, quando } from '../../utils/he/formato'
import { carregarXLSX, lerWorkbook, montarModelo } from '../../utils/he/planilhas'

const emit = defineEmits(['aplicada'])

const entrada = ref(null)
const sobre = ref(false)
const lidos = ref(false)
const lendo = ref(false)
const mensagens = ref([])
const msg = ref('')
const RES = ref(null)
const analisando = ref(false)
const enviando = ref(false)
const resultado = ref([])
const prev = ref(null)
const periodos = reactive({})
// o que está na tela e vale para aplicar: só o último conjunto de arquivos lidos
let UP = { batidas: null, banco: null }

const temArquivos = ref(false)
const podeAnalisar = computed(() => !lendo.value && temArquivos.value)
const podeEnviar = computed(() => !!RES.value && RES.value.totalErros === 0)

function limparPrevia() {
  RES.value = null
}

// ---- ler os arquivos
const lerArq = f => new Promise((ok, err) => {
  const fr = new FileReader()
  fr.onload = () => ok(fr.result)
  fr.onerror = () => err(fr.error)
  fr.readAsArrayBuffer(f)
})

async function lerArquivos(files) {
  UP = { batidas: null, banco: null, premissas: null }
  for (const k of Object.keys(periodos)) delete periodos[k]
  lidos.value = true
  lendo.value = true
  msg.value = ''
  resultado.value = []
  limparPrevia()
  mensagens.value = []
  temArquivos.value = false
  const msgs = []
  try {
    const X = await carregarXLSX()
    let idAba = 0
    for (const f of files) {
      try {
        const wb = X.read(new Uint8Array(await lerArq(f)), { type: 'array' })
        const r = lerWorkbook(X, wb)
        if (r.tipo === 'cadastro') {
          msgs.push({ nome: f.name, erro: 'o base-resumo não é mais importado: o vínculo vem do Gerenciador de Equipes.' })
        } else if (r.tipo === 'banco') {
          r.abas.forEach(a => (a.id = idAba++))
          if (r.abas.length) UP.banco = { arquivo: f.name, abas: r.abas }
          if (r.premissas) UP.premissas = { arquivo: f.name, linhas: r.premissas }
          msgs.push({ nome: f.name, tipo: 'banco', abas: r.abas, premissas: r.premissas })
        } else {
          UP.batidas = { arquivo: f.name, linhas: r.linhas }
          const ds = r.linhas.map(x => x.data).filter(Boolean).sort()
          msgs.push({ nome: f.name, tipo: 'batidas', linhas: r.linhas.length, colabs: new Set(r.linhas.map(x => x.chapa)).size, de: ds[0], ate: ds[ds.length - 1], ignoradas: r.ignoradas })
        }
      } catch (e) {
        msgs.push({ nome: f.name, erro: e.message })
      }
    }
  } catch (e) {
    msgs.push({ nome: 'Planilhas', erro: 'não foi possível abrir o leitor de planilhas: ' + e.message })
  }
  mensagens.value = msgs
  temArquivos.value = !!(UP.batidas || UP.banco || UP.premissas)
  lendo.value = false
}

const escolheu = e => {
  if (e.target.files.length) lerArquivos([...e.target.files])
  e.target.value = ''
}
const soltou = e => {
  sobre.value = false
  if (e.dataTransfer.files.length) lerArquivos([...e.dataTransfer.files])
}

// ---- tarefas (na ordem de envio: premissas, banco, batidas)
function tarefas() {
  const t = []
  if (UP.premissas) t.push({ tipo: 'premissas', rot: 'Premissas', linhas: UP.premissas.linhas, arquivo: UP.premissas.arquivo })
  if (UP.banco) {
    for (const a of UP.banco.abas) {
      const per = periodos[a.id]
      if (per) t.push({ tipo: a.tipo || 'banco', rot: `${a.tipo === 'bancodin' ? 'Banco dinâmica' : 'Banco de horas (RM)'} ${dbr(per)}`, linhas: a.linhas, periodo: per, arquivo: UP.banco.arquivo + ' · ' + a.aba, per })
    }
  }
  if (UP.batidas) t.push({ tipo: 'batidas', rot: 'Batidas', linhas: UP.batidas.linhas, arquivo: UP.batidas.arquivo })
  return t
}

async function analisar() {
  limparPrevia()
  analisando.value = true
  try {
    if (UP.banco && !UP.banco.abas.some(a => periodos[a.id])) throw new Error('informe a data de referência de pelo menos uma aba do banco de horas')
    const R = { novas: 0, alteradas: 0, iguais: 0, protegidas: 0, duplicadas: 0, totalErros: 0, erros: [], criados: [], atualizados: [] }
    for (const tk of tarefas()) {
      for (let i = 0; i < tk.linhas.length; i += 1000) {
        const r = await apiHE('/api/he-carga', 'POST', { acao: 'previa', tipo: tk.tipo, periodo: tk.periodo, linhas: tk.linhas.slice(i, i + 1000) })
        R.novas += r.novas; R.alteradas += r.alteradas; R.iguais += r.iguais; R.protegidas += r.protegidas; R.duplicadas += r.duplicadas; R.totalErros += r.totalErros
        for (const e of r.erros) if (R.erros.length < 500) R.erros.push({ ...e, tipo: tk.rot })
        for (const c of r.criados) if (R.criados.length < 500) R.criados.push({ ...c, tipo: tk.rot })
        for (const a of r.atualizados) if (R.atualizados.length < 1000) R.atualizados.push({ ...a, tipo: tk.rot })
        msg.value = `Analisando ${tk.rot}… ${N(Math.min(i + 1000, tk.linhas.length))} de ${N(tk.linhas.length)}`
      }
    }
    RES.value = R
    msg.value = ''
  } catch (e) {
    msg.value = 'Não foi possível analisar: ' + e.message
  } finally {
    analisando.value = false
  }
}

const chips = computed(() => {
  const R = RES.value
  const c = [
    { d: 'criados', cor: '--pos', rot: 'novo(s)', n: R.novas },
    { d: 'atualizados', cor: '--acc', rot: 'atualizado(s)', n: R.alteradas },
    { d: 'iguais', cor: '--mut', rot: 'igual(is): nada muda', n: R.iguais }
  ]
  if (R.protegidas) c.push({ d: 'protegidos', cor: '--alm', rot: 'protegido(s): editados à mão, não mudam', n: R.protegidas })
  c.push({ d: 'erros', cor: R.totalErros ? '--bad' : '--mut', rot: 'com erro', n: R.totalErros })
  return c
})

const TIT = { criados: 'Registros novos', atualizados: 'Registros atualizados (de → para)', erros: 'Linhas com erro' }
const ref_ = d => (d ? (/^\d{4}-/.test(d) ? dbr(d) : d) : '—')
function abrirPrev(d) {
  const R = RES.value
  if (!R) return
  const lista = d === 'criados' ? R.criados : d === 'atualizados' ? R.atualizados : R.erros
  const total = d === 'criados' ? R.novas : d === 'atualizados' ? R.alteradas : R.totalErros
  prev.value = { d, titulo: TIT[d], lista, total }
}

// ---- enviar
async function enviarTipo(tipo, arquivo, linhas, lote, prog, periodo) {
  const { carga } = await apiHE('/api/he-carga', 'POST', { acao: 'iniciar', tipo, arquivo, periodo })
  for (let i = 0; i < linhas.length; i += lote) {
    await apiHE('/api/he-carga', 'POST', { acao: 'lote', carga, linhas: linhas.slice(i, i + lote) })
    prog(Math.min(i + lote, linhas.length), linhas.length)
  }
  return apiHE('/api/he-carga', 'POST', { acao: 'concluir', carga })
}

async function enviar() {
  enviando.value = true
  const out = []
  try {
    // premissas primeiro, depois o banco e por último as batidas
    if (UP.premissas) {
      const r = await enviarTipo('premissas', UP.premissas.arquivo, UP.premissas.linhas, 1000, (a, t) => (msg.value = `Enviando as premissas… ${N(a)} de ${N(t)}`))
      out.push(['Premissas', r])
    }
    if (UP.banco) {
      const feitas = UP.banco.abas.filter(a => periodos[a.id])
      if (!feitas.length && !UP.batidas && !UP.premissas) throw new Error('informe a data de fechamento de pelo menos uma aba do banco de horas')
      for (const a of feitas) {
        const per = periodos[a.id]
        const r = await enviarTipo(a.tipo || 'banco', UP.banco.arquivo + ' · ' + a.aba, a.linhas, 1000, (x, t) => (msg.value = `Enviando o banco de horas (${a.aba}, fechamento ${dbr(per)})… ${N(x)} de ${N(t)}`), per)
        out.push([`Banco de horas ${dbr(per)}`, r])
      }
    }
    if (UP.batidas) {
      const r = await enviarTipo('batidas', UP.batidas.arquivo, UP.batidas.linhas, 1000, (a, t) => (msg.value = `Enviando as batidas… ${N(a)} de ${N(t)}`))
      out.push(['Batidas', r])
    }
    msg.value = ''
    resultado.value = out
    UP = { batidas: null, banco: null }
    temArquivos.value = false
    lidos.value = false
    mensagens.value = []
    limparPrevia()
    emit('aplicada') // a análise recarrega os dados quando a pessoa voltar a ela
    await carregarCarga()
  } catch (e) {
    msg.value = 'Falha no envio: ' + e.message + '. O que já foi enviado fica gravado; pode enviar o arquivo de novo (linhas iguais não mudam nada).'
  } finally {
    enviando.value = false
  }
}

async function baixarModelo(tipo) {
  const X = await carregarXLSX()
  const { wb, arquivo } = montarModelo(X, tipo)
  X.writeFile(wb, arquivo)
}

// ---- o que o banco tem
const dados = ref(null)
const erroCarga = ref('')
const ajBanco = ref(null)
const erroBanco = ref('')

const CAMPO_AJ = { batidas: 'p', previsto: 's', HTRAB: 'ht', HBASE: 'hb', 'EXTRA ENTRADA': 'xe', 'EXTRA ALMOÇO': 'xa', 'EXTRA SAIDA': 'xs', 'EXTRA ENTRADA2': 'xe2', 'EXTRA SAIDA2': 'xs2' }
const vAj = (c, o) => {
  const v = o[CAMPO_AJ[c]]
  return Array.isArray(v) ? v.map(fmt).join(' · ') || '—' : v == null ? '—' : fmt(v)
}
const ROT = { EXTRA_ANT: 'ea', FALTA_ANT: 'fa', ATRASO_ANT: 'aa', SALDOANT: 'sa', EXTRA_ATU: 'ee', FALTA_ATU: 'fe', ATRASO_ATU: 'ae', SALDO: 's', CCUSTO: 'ccusto', SECAO: 'secao', PERC_RAT: 'perc', ANT_REALIZADAS: 'ea', ANT_ATRASOS: 'aa', ANT_SALDO: 'sa', ATUAL_REALIZADAS: 'ee', ATUAL_ATRASOS: 'ae', ATUAL_SALDO: 's', POSITIVAS: 'pos', NEGATIVAS: 'neg' }
const vBanco = (c, o) => {
  const x = o[ROT[c]]
  return typeof x === 'number' && c !== 'PERC_RAT' ? (x < 0 ? '−' + fmt(-x) : fmt(x)) : x == null ? '—' : String(x)
}

async function carregarCarga() {
  try {
    const [res, aj] = await Promise.all([apiHE('/api/he-dados?tipo=resumo'), apiHE('/api/he-dados?tipo=ajustes')])
    dados.value = { res, aj }
    erroCarga.value = ''
  } catch (e) {
    erroCarga.value = 'Não foi possível carregar: ' + e.message
  }
  try {
    ajBanco.value = (await apiHE('/api/he-dados?tipo=ajustes_banco')).ajustes
    erroBanco.value = ''
  } catch (e) {
    erroBanco.value = 'Não foi possível carregar: ' + e.message
  }
}

onMounted(carregarCarga)
</script>
