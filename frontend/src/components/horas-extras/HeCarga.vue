<template>
  <section id="vCarga">
    <div class="card">
      <h2>Importar arquivos</h2>
      <div
        id="drop"
        :class="{ over: sobre }"
        tabindex="0"
        role="button"
        aria-label="Selecionar arquivos para importar"
        @click="entrada.click()"
        @keydown.enter.prevent="entrada.click()"
        @keydown.space.prevent="entrada.click()"
        @dragover.prevent="sobre = true"
        @dragenter.prevent="sobre = true"
        @dragleave.prevent="sobre = false"
        @drop.prevent="soltou"
      >
        <b>Clique aqui ou arraste as planilhas (.xlsx) ou o arquivo do relógio (.zip ou .txt)</b><br />
        <span class="note">Pode selecionar vários arquivos ao mesmo tempo. O sistema reconhece sozinho o que é cada um: ponto tratado (Batidas), Banco Dinâmica ou arquivo do relógio exportado do Genyos.</span>
      </div>
      <input ref="entrada" type="file" accept=".xlsx,.xlsm,.xls,.zip,.txt,.afd,.aftd" multiple class="hidden" @change="escolheu" />

      <div v-if="lidos" id="prev" class="etapa">
        <h3>Planilhas lidas</h3>
        <div id="prevtxt">
          <div v-if="lendo">Lendo os arquivos… (planilhas grandes levam alguns segundos)</div>
          <div v-for="(m, i) in mensagens" :key="i" style="margin-bottom: 6px">
            <span v-if="m.erro" class="bad-txt">{{ m.nome }}: {{ m.erro }}</span>
            <template v-else-if="m.tipo === 'batidas'">
              <b>Batidas</b> · {{ m.nome }} · {{ N(m.linhas) }} registros de {{ N(m.colabs) }} colaboradores · {{ dbr(m.de) }} a {{ dbr(m.ate) }}<template v-if="m.ignoradas"> · <span class="bad-txt">{{ N(m.ignoradas) }} linhas sem data foram ignoradas</span></template><div v-if="m.semAbono" class="bad-txt">Esta planilha não tem a coluna HABONO1: os dias abonados vão contar como falta ou atraso.</div>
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

      <div v-if="resultado.length" id="resul" class="etapa">
        <h3 class="ok-txt">Planilha importada</h3>
        <div v-for="[n, r] in resultado" :key="n">
          <b>{{ n }}</b> · {{ r.arquivo }}: {{ N(r.linhas) }} linhas · <b>{{ N(r.novas) }} novas</b> · <b>{{ N(r.alteradas) }} alteradas</b> · {{ N(r.iguais) }} iguais<template v-if="r.periodo_ini"> · período {{ dbr(r.periodo_ini) }} a {{ dbr(r.periodo_fim) }}</template>
        </div>
      </div>

      <div id="pontoBruto" class="etapa">
        <h3>Ponto do relógio</h3>
        <div v-if="brutoLido" class="note" style="margin-top: 6px">
          Arquivo: <b>{{ N(brutoLido.marcacoes.length) }}</b> marcações de <b>{{ N(brutoLido.funcionarios.length) }}</b> pessoas, de {{ dbr(brutoFaixa[0]) }} a {{ dbr(brutoFaixa[1]) }}<template v-if="brutoLido.invalidas"> · <span class="bad-txt">{{ N(brutoLido.invalidas) }} linha(s) ilegível(is) ignorada(s)</span></template>.
        </div>
        <div v-if="brutoLido || brutoMsg" class="row" style="margin-top: 6px; align-items: center; gap: 8px; flex-wrap: wrap">
          <button v-if="brutoLido" class="pri" type="button" :disabled="brutoOcupado" @click="importarBruto">Importar arquivo do relógio</button>
          <span class="note" role="status">{{ brutoMsg }}</span>
        </div>
        <div v-if="brutoResultado" class="fi info" style="margin-top: 8px; --k: var(--pos)">
          <b>Importado.</b>
          <div class="d">
            {{ N(brutoResultado.novas) }} marcações novas · {{ N(brutoResultado.dias_novos) }} dias provisórios criados · {{ N(brutoResultado.dias_atualizados) }} atualizados · {{ N(brutoResultado.dias_tratados_mantidos) }} dias mantidos porque o tratado já fechou<template v-if="brutoResultado.marcacoes_com_data_futura"> · {{ N(brutoResultado.marcacoes_com_data_futura) }} marcação(ões) com data depois da gravação ignorada(s)</template>.
          </div>
        </div>
        <div v-if="brutoStatus" class="note" style="margin-top: 8px">
          No banco: {{ N(brutoStatus.marcacoes) }} marcações<template v-if="brutoStatus.marcacoes_ate"> até {{ dbr(brutoStatus.marcacoes_ate) }}</template>.
          Dias provisórios: {{ N(brutoStatus.dias_bruto) }}<template v-if="brutoStatus.bruto_ate"> ({{ dbr(brutoStatus.bruto_de) }} a {{ dbr(brutoStatus.bruto_ate) }})</template>.
          Ponto tratado até {{ brutoStatus.tratado_ate ? dbr(brutoStatus.tratado_ate) : '—' }}.
        </div>
        <div v-if="brutoStatus && brutoStatus.marcacoes && !brutoLido" class="row" style="margin-top: 6px; align-items: center; gap: 8px"><button type="button" :disabled="brutoOcupado" @click="reaplicarBruto">Recalcular dias provisórios</button><span class="note">Use depois de cadastrar uma pessoa nova em Colaboradores. Ao importar ou ligar alguém, isso já é feito sozinho.</span></div>
        <div v-if="aConferir" id="aConferir" style="margin-top: 12px">
          <h4>Pessoas para conferir ({{ N(aConferir) }})</h4>
          <div class="note"><b>Sem chapa:</b> as batidas do relógio só entram depois de ligar. <b>Troca de chapa:</b> o mesmo nome tem duas chapas no ponto tratado; se for a mesma pessoa, a nova vale desde o primeiro dia em que aparece lá.</div>
          <div class="tbl" style="margin-top: 6px; max-height: 420px">
            <table>
              <thead><tr><th>Nome</th><th>Situação</th><th>Encontrado no sistema</th><th>Chapa</th><th /></tr></thead>
              <tbody>
                <tr v-for="x in brutoStatus.pendentes" :key="x.cpf">
                  <td>{{ x.nome }}<br /><span class="note">CPF ***.{{ x.cpf.slice(3, 6) }}.***-{{ x.cpf.slice(9) }}</span></td>
                  <td>Sem chapa</td>
                  <td><template v-if="x.sugestao"><b>{{ x.sugestao.chapa }}</b> · {{ x.sugestao.nome }}<br /><span class="note">{{ x.sugestao.motivo }}</span></template><span v-else class="note">nenhum nome parecido no ponto nem em Colaboradores</span></td>
                  <td><input v-model="chapasManuais[x.cpf]" type="text" maxlength="20" style="width: 110px" :aria-label="'Chapa de ' + x.nome" /><div v-if="errosLigar[x.cpf]" class="note bad-txt" style="max-width: 200px">{{ errosLigar[x.cpf] }}</div></td>
                  <td><button type="button" :disabled="brutoOcupado || !chapasManuais[x.cpf]" @click="ligarCpf(x.cpf)">Ligar</button></td>
                </tr>
                <tr v-for="x in brutoStatus.trocas" :key="x.cpf + x.antiga + x.nova">
                  <td>{{ x.nome }}</td>
                  <td>Troca de chapa</td>
                  <td><b>{{ x.antiga }}</b> até {{ dbr(x.antiga_ate) }} · <b>{{ x.nova }}</b> desde {{ dbr(x.desde) }}<template v-if="x.juntas"><br /><span class="note">as duas têm ponto nos mesmos dias: confira se não é outra pessoa</span></template></td>
                  <td><b>{{ x.nova }}</b></td>
                  <td>
                    <div class="acoes">
                      <button type="button" :disabled="brutoOcupado" @click="responderTroca(x, 'trocar')">É a mesma pessoa</button>
                      <button type="button" :disabled="brutoOcupado" @click="responderTroca(x, 'recusar_troca')">É outra pessoa</button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="brutoStatus.total_pendentes" class="row" style="margin-top: 6px"><button class="pri" type="button" :disabled="brutoOcupado || !preenchidas.length" @click="ligarTodas">Ligar todas as preenchidas ({{ N(preenchidas.length) }})</button></div>
        </div>
        <details class="note" style="margin-top: 10px"><summary>Como o relógio e o ponto tratado se combinam</summary>O ponto tratado tem prioridade: o relógio só vale nos dias em que o tratado ainda não fechou (sem nenhuma batida, ou com a saída faltando), e esses dias ficam como <b>provisórios</b>. Quando o tratado fechar o dia, ele substitui o provisório e a diferença fica em "Últimos ajustes". O turno que passa da meia-noite fica no dia em que começou. Reenviar o mesmo arquivo não duplica nada.</details>
      </div>
    </div>

    <div v-if="erroCarga || !dados" class="card"><h2>O que o banco tem</h2><div class="note">{{ erroCarga || 'Carregando…' }}</div></div>
    <div v-else id="resumo" class="bases">
      <div v-for="b in BASES" :key="b.id" class="card">
        <h2>{{ b.titulo }}</h2>
        <div v-if="!dados.bases[b.id].total?.registros" class="note">Ainda está vazio.</div>
        <template v-else>
          <div class="note">
            <b>{{ dbr(dados.bases[b.id].total.de) }} a {{ dbr(dados.bases[b.id].total.ate) }}</b> · {{ N(dados.bases[b.id].total.registros) }} {{ b.registros }} de {{ N(dados.bases[b.id].total.pessoas) }} pessoas.
          </div>
          <div class="tbl" style="margin-top: 8px; max-height: 300px">
            <table>
              <thead><tr><th>Mês</th><th>Período</th><th class="num">Dias</th><th class="num">Pessoas</th><th class="num">{{ b.coluna }}</th></tr></thead>
              <tbody>
                <tr v-for="m in dados.bases[b.id].meses" :key="m.mes"><td>{{ m.mes.slice(5) }}/{{ m.mes.slice(0, 4) }}</td><td>{{ dbr(m.de) }} a {{ dbr(m.ate) }}</td><td class="num">{{ N(m.dias) }}</td><td class="num">{{ N(m.pessoas) }}</td><td class="num">{{ N(m.registros) }}</td></tr>
              </tbody>
            </table>
          </div>
        </template>
      </div>
    </div>

    <div class="card" id="metasHE">
      <h2>Meta de horas extras por coordenador</h2>
      <div class="note" style="margin-bottom: 8px">
        Informe a meta mensal de horas extras de cada coordenador. Ela é dividida igualmente entre as pessoas dele, e o indicador de meta do Resumo compara com o realizado. Mês sem meta própria usa a do mês anterior.
      </div>
      <div v-if="!he.pronta" class="note">Disponível quando a análise estiver carregada (é preciso ter batidas no banco).</div>
      <template v-else>
        <div class="barra-meta">
          <div class="mes-meta" role="group" aria-label="Mês da meta">
            <span class="rot">Mês da meta</span>
            <div class="mes-linha">
              <button type="button" aria-label="Mês anterior" title="Mês anterior" @click="irParaMes(mesMais(mesMeta, -1))">‹</button>
              <select :value="mesMeta" aria-label="Mês da meta" @change="irParaMes($event.target.value, $event.target)">
                <option v-for="m in mesesMeta" :key="m" :value="m">{{ nomeMes(m) }}{{ mesesComMeta.has(m) ? ' · com meta' : '' }}</option>
              </select>
              <button type="button" aria-label="Próximo mês" title="Próximo mês" @click="irParaMes(mesMais(mesMeta, 1))">›</button>
              <button v-if="mesMeta !== mesAtual" type="button" @click="irParaMes(mesAtual)">Mês atual</button>
            </div>
          </div>
          <label v-for="[campo, rotulo] in FILTROS_META" :key="campo">{{ rotulo }}
            <select v-model="filtroMeta[campo]">
              <option value="">Todos</option>
              <option v-for="v in opcoesMeta[campo]" :key="v" :value="v">{{ v }}</option>
            </select>
          </label>
          <button v-if="metaFiltrada" type="button" @click="limparFiltroMeta">Limpar filtros</button>
        </div>
        <div class="note" style="margin-top: 6px">
          {{ nomeMes(mesMeta) }} vai de {{ dbr(periodoMeta[0]) }} a {{ dbr(periodoMeta[1]) }}.
          <template v-if="metaParcial">A meta é do coordenador inteiro; <b>Meta no filtro</b> é a parte das pessoas filtradas.</template>
        </div>
        <div class="tbl" style="margin-top: 8px">
          <table>
            <thead><tr><th>Coordenador</th><th class="num">Pessoas</th><th class="num">Meta do mês (horas)</th><th v-if="metaParcial" class="num">Meta no filtro</th><th class="num">Por pessoa</th></tr></thead>
            <tbody>
              <tr v-if="!linhasVisiveis.length"><td :colspan="metaParcial ? 5 : 4">Nenhum coordenador com pessoas {{ metaFiltrada ? 'neste filtro' : 'na análise' }}.</td></tr>
              <tr v-for="l in linhasVisiveis" :key="l.coord">
                <td>{{ l.coord }}<span v-if="l.herdada" class="note"> · valor de {{ l.herdada }}</span></td>
                <td class="num">{{ N(l.noFiltro) }}<span v-if="l.noFiltro !== l.pessoas" class="note"> de {{ N(l.pessoas) }}</span></td>
                <td class="num"><input :value="l.horas" type="number" min="0" max="99999" step="0.5" inputmode="decimal" style="width: 110px; text-align: right" :aria-label="'Meta de ' + l.coord" @input="digitarMeta(l.coord, $event.target.value)" /></td>
                <td v-if="metaParcial" class="num">{{ minutosDaMeta(l) == null ? '—' : fmt(Math.round((minutosDaMeta(l) * l.noFiltro) / l.pessoas)) }}</td>
                <td class="num">{{ porPessoa(l) }}</td>
              </tr>
            </tbody>
            <tfoot v-if="linhasVisiveis.length">
              <tr class="subtotal">
                <td>{{ metaFiltrada ? 'Subtotal do filtro' : 'Total' }} · {{ N(linhasVisiveis.length) }} coordenador(es)<span v-if="subtotal.semMeta" class="note"> · {{ N(subtotal.semMeta) }} sem meta</span></td>
                <td class="num">{{ N(subtotal.pessoas) }}</td>
                <td class="num">{{ fmt(subtotal.meta) }}</td>
                <td v-if="metaParcial" class="num">{{ fmt(subtotal.parte) }}</td>
                <td class="num">{{ subtotal.comMeta ? fmt(Math.round(subtotal.parte / subtotal.comMeta)) : '—' }}</td>
              </tr>
            </tfoot>
          </table>
        </div>
        <div class="row" style="margin-top: 8px; align-items: center; gap: 8px">
          <button class="pri" type="button" :disabled="gravandoMeta || !linhasMeta.length" @click="gravarMetas">Salvar metas</button>
          <span class="note" role="status">{{ msgMeta || (metaAlterada ? 'Há metas alteradas e ainda não salvas.' : '') }}</span>
        </div>
      </template>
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
import { computed, inject, onMounted, reactive, ref, watch } from 'vue'
import { apiHE } from '../../composables/useAnaliseHE'
import { infoDe } from '../../utils/he/analise'
import { N, dbr, fmt, quando } from '../../utils/he/formato'
import { faixaDe, lerAFD, textoAFD } from '../../utils/he/afd'
import { faixaDoMes, mesMais, metaDoMes, minutosDaMeta, periodosDaMeta, pessoasPorCoord, subtotalDaMeta } from '../../utils/he/metas'
import { carregarXLSX, lerWorkbook } from '../../utils/he/planilhas'

const emit = defineEmits(['aplicada'])
const he = inject('he')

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

// O arquivo do relógio solto na área das planilhas é lido como ponto bruto; o resto segue como planilha
async function separarAFD(files) {
  const planilhas = []
  for (const f of files) {
    if (/\.(zip|txt|afd|aftd|p7s)$/i.test(f.name)) {
      await lerBruto(f)
    } else planilhas.push(f)
  }
  return planilhas
}

async function lerArquivos(escolhidos) {
  const files = await separarAFD(escolhidos)
  if (!files.length) return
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
          msgs.push({ nome: f.name, tipo: 'batidas', linhas: r.linhas.length, colabs: new Set(r.linhas.map(x => x.chapa)).size, de: ds[0], ate: ds[ds.length - 1], ignoradas: r.ignoradas, semAbono: r.semAbono })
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
    await Promise.all([carregarCarga(), carregarBruto()])
  } catch (e) {
    msg.value = 'Falha no envio: ' + e.message + '. O que já foi enviado fica gravado; pode enviar o arquivo de novo (linhas iguais não mudam nada).'
  } finally {
    enviando.value = false
  }
}

// ---- o que o banco tem
const dados = ref(null)
const erroCarga = ref('')
const BASES = [
  { id: 'bruto', titulo: 'Banco bruto (relógio)', registros: 'marcações', coluna: 'Marcações' },
  { id: 'tratado', titulo: 'Banco tratado', registros: 'dias de ponto', coluna: 'Dias de ponto' }
]

const CAMPO_AJ = { batidas: 'p', previsto: 's', HTRAB: 'ht', HBASE: 'hb', 'EXTRA ENTRADA': 'xe', 'EXTRA ALMOÇO': 'xa', 'EXTRA SAIDA': 'xs', 'EXTRA ENTRADA2': 'xe2', 'EXTRA SAIDA2': 'xs2', ABONO: 'ab' }
const vAj = (c, o) => {
  const v = o[CAMPO_AJ[c]]
  return Array.isArray(v) ? v.map(fmt).join(' · ') || '—' : v == null ? '—' : fmt(v)
}
async function carregarCarga() {
  try {
    const [bases, aj] = await Promise.all([apiHE('/api/he-dados?tipo=bases'), apiHE('/api/he-dados?tipo=ajustes')])
    dados.value = { bases, aj }
    erroCarga.value = ''
  } catch (e) {
    erroCarga.value = 'Não foi possível carregar: ' + e.message
  }
}

// ---- ponto bruto (AFD do relógio)
const brutoLido = ref(null)
const brutoFaixa = ref(['', ''])
const brutoMsg = ref('')
const brutoOcupado = ref(false)
const brutoResultado = ref(null)
const brutoStatus = ref(null)
const chapasManuais = reactive({})
const errosLigar = ref({})
const aConferir = computed(() => (brutoStatus.value ? brutoStatus.value.total_pendentes + brutoStatus.value.trocas.length : 0))
const preenchidas = computed(() => (brutoStatus.value?.pendentes || [])
  .map(x => ({ cpf: x.cpf, chapa: (chapasManuais[x.cpf] || '').trim() })).filter(x => x.chapa))

async function carregarBruto() {
  try {
    brutoStatus.value = await apiHE('/api/he-bruto', 'POST', { acao: 'status' })
    // a sugestão já vem no campo; só liga quando a pessoa clica
    for (const x of brutoStatus.value.pendentes) if (x.sugestao && chapasManuais[x.cpf] === undefined) chapasManuais[x.cpf] = x.sugestao.chapa
  } catch (e) {
    brutoStatus.value = null
    brutoMsg.value = 'Ponto bruto indisponível: ' + e.message
  }
}
async function lerBruto(f) {
  brutoResultado.value = null
  brutoMsg.value = 'Lendo o arquivo…'
  brutoOcupado.value = true
  try {
    const texto = await textoAFD(new Uint8Array(await lerArq(f)), f.name)
    if (texto === null) throw new Error('este não é o arquivo AFD do relógio. Escolha o .zip ou o .txt exportado do Genyos.')
    const r = lerAFD(texto)
    if (!r.marcacoes.length) throw new Error('o arquivo é do relógio, mas não tem nenhuma marcação.')
    brutoLido.value = r
    brutoFaixa.value = faixaDe(r.marcacoes)
    brutoMsg.value = 'Arquivo reconhecido. Agora clique em "Importar arquivo do relógio".'
  } catch (e) {
    brutoLido.value = null
    brutoMsg.value = 'Não foi possível ler: ' + e.message
  } finally {
    brutoOcupado.value = false
  }
}
async function derivarBruto(de, ate) {
  brutoMsg.value = 'Atualizando os dias provisórios…'
  return apiHE('/api/he-bruto', 'POST', { acao: 'derivar', de, ate })
}
async function importarBruto() {
  const r = brutoLido.value
  const [de, ate] = brutoFaixa.value
  if ((new Date(ate) - new Date(de)) / 864e5 > 62) {
    brutoMsg.value = 'O arquivo cobre mais de 62 dias. Exporte um período menor do Genyos.'
    return
  }
  brutoOcupado.value = true
  brutoResultado.value = null
  try {
    const TAM = 3000
    let novas = 0
    const total = Math.max(r.marcacoes.length, r.funcionarios.length)
    for (let i = 0; i < total; i += TAM) {
      const x = await apiHE('/api/he-bruto', 'POST', { acao: 'lote', funcionarios: r.funcionarios.slice(i, i + TAM), marcacoes: r.marcacoes.slice(i, i + TAM) })
      novas += x.novas
      brutoMsg.value = `Enviando… ${N(Math.min(i + TAM, r.marcacoes.length))} de ${N(r.marcacoes.length)} marcações`
    }
    const d = await derivarBruto(de, ate)
    brutoResultado.value = { ...d, novas }
    brutoLido.value = null
    brutoMsg.value = ''
    emit('aplicada')
    await Promise.all([carregarBruto(), carregarCarga()])
  } catch (e) {
    brutoMsg.value = 'Falha no envio: ' + e.message + '. O que já foi enviado fica gravado; pode enviar o arquivo de novo (marcações repetidas não duplicam).'
  } finally {
    brutoOcupado.value = false
  }
}
async function ligarCpf(cpf) {
  brutoOcupado.value = true
  try {
    await apiHE('/api/he-bruto', 'POST', { acao: 'ligar', cpf, chapa: chapasManuais[cpf] })
    delete chapasManuais[cpf]
    if (await reaplicarBruto()) brutoMsg.value = 'Ligada, e os dias já foram recalculados.'
  } catch (e) {
    brutoMsg.value = e.message
  } finally {
    brutoOcupado.value = false
  }
}
async function ligarTodas() {
  brutoOcupado.value = true
  try {
    const r = await apiHE('/api/he-bruto', 'POST', { acao: 'ligar_varios', pares: preenchidas.value })
    errosLigar.value = r.erros
    if (r.ligadas) await reaplicarBruto()
    const n = Object.keys(r.erros).length
    brutoMsg.value = `${N(r.ligadas)} ligada(s)` + (n ? `; ${N(n)} não: veja o motivo ao lado da chapa.` : '.')
  } catch (e) {
    brutoMsg.value = e.message
  } finally {
    brutoOcupado.value = false
  }
}
async function responderTroca(x, acao) {
  brutoOcupado.value = true
  try {
    await apiHE('/api/he-bruto', 'POST', { acao, cpf: x.cpf, antiga: x.antiga, nova: x.nova })
    // os dias que saíram da chapa errada voltam na certa
    if (acao === 'trocar') await reaplicarBruto()
    else await carregarBruto()
  } catch (e) {
    brutoMsg.value = e.message
  } finally {
    brutoOcupado.value = false
  }
}
async function reaplicarBruto() {
  const st = brutoStatus.value
  if (!st || !st.marcacoes_ate) return
  const ate = st.marcacoes_ate
  const de = new Date(new Date(ate).getTime() - 61 * 864e5).toISOString().slice(0, 10)
  brutoOcupado.value = true
  try {
    brutoResultado.value = { ...(await derivarBruto(de, ate)), novas: 0 }
    brutoMsg.value = ''
    emit('aplicada')
    await carregarBruto()
    return true
  } catch (e) {
    brutoMsg.value = e.message
  } finally {
    brutoOcupado.value = false
  }
}

// ---- meta de HE por coordenador
const mesMeta = ref('')
const linhasMeta = ref([])
const gravandoMeta = ref(false)
const msgMeta = ref('')
const metaAlterada = ref(false)

// o mês da meta vai do dia 16 do anterior ao dia 15 dele
const HOJE = new Date().toLocaleDateString('sv-SE')
const mesAtual = periodosDaMeta(HOJE, HOJE)[0].mes
const periodoMeta = computed(() => faixaDoMes(mesMeta.value))
const mesesComMeta = computed(() => new Set((he.metas || []).map(m => m[0])))
const mesesMeta = computed(() => {
  const l = new Set([...mesesComMeta.value, mesMeta.value])
  for (let i = -12; i <= 3; i++) l.add(mesMais(mesAtual, i))
  return [...l].filter(Boolean).sort().reverse()
})
const nomeMes = m => {
  if (!m) return ''
  const s = new Date(m + '-15T12:00:00').toLocaleDateString('pt-BR', { month: 'long' })
  return s[0].toUpperCase() + s.slice(1) + '/' + m.slice(0, 4)
}
function irParaMes(m, campo) {
  if (metaAlterada.value && !window.confirm('Há metas alteradas e ainda não salvas neste mês. Trocar de mês e descartar?')) {
    if (campo) campo.value = mesMeta.value
    return
  }
  mesMeta.value = m
  montarLinhasMeta()
}

// filtros do card: só mudam o que aparece; salvar grava todos os coordenadores
const FILTROS_META = [['setor', 'Processo (setor)'], ['base', 'Base'], ['coord', 'Coordenador']]
const filtroMeta = reactive({ setor: '', base: '', coord: '' })
const metaFiltrada = computed(() => FILTROS_META.some(([c]) => filtroMeta[c]))
const metaParcial = computed(() => linhasVisiveis.value.some(l => l.noFiltro !== l.pessoas))
const limparFiltroMeta = () => FILTROS_META.forEach(([c]) => (filtroMeta[c] = ''))
const passaMeta = (chapa, menos) => {
  const ci = infoDe(he.cad, chapa)
  return FILTROS_META.every(([c]) => c === menos || !filtroMeta[c] || ci[c] === filtroMeta[c])
}
// cada filtro só oferece o que existe com os outros dois já escolhidos
const opcoesMeta = computed(() => Object.fromEntries(FILTROS_META.map(([campo]) => {
  const v = new Set(he.colabs.filter(c => infoDe(he.cad, c[0]).coord !== '—' && passaMeta(c[0], campo)).map(c => infoDe(he.cad, c[0])[campo]))
  if (filtroMeta[campo]) v.add(filtroMeta[campo])
  return [campo, [...v].filter(Boolean).sort((a, b) => a.localeCompare(b, 'pt-BR'))]
})))
const linhasVisiveis = computed(() => {
  const n = pessoasPorCoord(he.colabs.filter(c => passaMeta(c[0])), he.cad)
  return linhasMeta.value.filter(l => n.has(l.coord)).map(l => ({ ...l, noFiltro: n.get(l.coord) }))
})
const subtotal = computed(() => subtotalDaMeta(linhasVisiveis.value))
function digitarMeta(coord, valor) {
  const l = linhasMeta.value.find(x => x.coord === coord)
  l.horas = valor
  l.herdada = ''
  metaAlterada.value = true
  msgMeta.value = ''
}

function montarLinhasMeta() {
  msgMeta.value = ''
  metaAlterada.value = false
  if (!he.pronta || !mesMeta.value) {
    linhasMeta.value = []
    return
  }
  const n = pessoasPorCoord(he.colabs, he.cad)
  linhasMeta.value = [...n]
    .sort((a, b) => a[0].localeCompare(b[0], 'pt-BR'))
    .map(([coord, pessoas]) => {
      const m = metaDoMes(he.metas, mesMeta.value, coord)
      return { coord, pessoas, horas: m ? String(m.horas) : '', herdada: m && m.de !== mesMeta.value ? m.de.slice(5) + '/' + m.de.slice(0, 4) : '' }
    })
}
const porPessoa = l => {
  const m = minutosDaMeta(l)
  return m != null && l.pessoas ? fmt(Math.round(m / l.pessoas)) : '—'
}
async function gravarMetas() {
  gravandoMeta.value = true
  msgMeta.value = ''
  try {
    await apiHE('/api/he-metas', 'POST', { mes: mesMeta.value, metas: linhasMeta.value.map(l => ({ coord: l.coord, horas: l.horas === '' ? null : l.horas })) })
    await he.carregarMetas()
    montarLinhasMeta()
    msgMeta.value = 'Metas salvas.'
  } catch (e) {
    msgMeta.value = 'Não foi possível salvar: ' + e.message
  } finally {
    gravandoMeta.value = false
  }
}
watch(() => [he.pronta, he.metas, he.cad], montarLinhasMeta)

onMounted(() => {
  mesMeta.value = mesAtual
  montarLinhasMeta()
  carregarCarga()
  carregarBruto()
})
</script>

<style scoped>
.etapa { margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--linha-forte); }
.etapa h3 { margin: 0 0 6px; font-size: 14px; line-height: 1.4; font-weight: 700; }
.etapa h4 { margin: 0 0 2px; font-size: 14px; line-height: 1.4; font-weight: 700; }
#aConferir td { white-space: normal; }
#aConferir td:last-child { width: 1%; }
.acoes { display: flex; gap: 6px; white-space: nowrap; }
.etapa summary { cursor: pointer; }
.barra-meta { display: flex; flex-wrap: wrap; gap: 10px 12px; align-items: flex-end; }
.barra-meta label, .mes-meta { display: flex; flex-direction: column; gap: 3px; font-size: 12px; font-weight: 600; color: var(--mut); }
.barra-meta label select { min-width: 150px; max-width: 260px; }
.mes-linha { display: flex; flex-wrap: wrap; gap: 6px; }
.mes-linha select { min-width: 190px; }
.subtotal td { font-weight: 700; border-top: 2px solid var(--linha-forte); position: sticky; bottom: 0; background: var(--card); }
.bases { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 0 14px; align-items: stretch; }
</style>
