<template>
  <section id="v-grade" class="sec">
    <div>
      <div id="gPend">
        <p v-if="pendencias.i || pendencias.v" class="msg" style="padding:8px 12px;margin:0 0 8px">
          <template v-if="pendencias.i"><b>{{ pendencias.i }}</b> equipe(s) incompleta(s)</template>
          <template v-if="pendencias.i && pendencias.v"> · </template>
          <template v-if="pendencias.v"><b>{{ pendencias.v }}</b> colaborador(es) sem vínculo</template>:
          <router-link :to="{ path: '/jornada', query: { aba: 'pessoas' } }">resolver na Configuração</router-link>
        </p>
      </div>
      <div class="gbarra">
        <div>
          <button id="gExp" type="button" @click="abrirTodas">Abrir todas as equipes</button>
          <button id="gRec" type="button" @click="recolherTodas">Recolher todas</button>
          <button id="gSelAll" type="button" @click="selecionarTodas">Selecionar todas</button>
        </div>
        <details class="gleg">
          <summary>Legenda e como usar</summary>
        <div id="leg" class="leg">
          <span v-for="(v, k) in M.COD" :key="k"><i class="cell" :class="'c-' + k">{{ k }}</i>{{ v }}</span>
          <span><i class="cell c-T" style="font-size:8px;line-height:1">07:00<br>15:00</i>Plantão: o horário do turno aparece dentro da célula (manhã 07:00–15:00, tarde 15:00–23:00)</span>
          <span><i class="leg-fer" />Fundo verde: feriado na base da equipe</span>
        </div>
        <p class="note">Clique na linha de uma pessoa para ver e ajustar a escala dela por semana. Arraste sobre os dias para mudar vários de uma vez. Clique no nome da equipe para abrir a mesma janela com a lista das pessoas; a seta ao lado mostra a equipe na grade. No cabeçalho da equipe, clicar num dia muda esse dia para todos. Ponto no canto = dia com batidas; traço escuro = ajuste manual; contorno rosa = regra violada. Batida em dia de repouso vira AR e o painel agenda sozinho a folga obrigatória (FO) no primeiro dia de trabalho disponível dentro do prazo, recalculando o resto do mês.</p>
        </details>
      </div>

      <div class="scroll gridbox">
        <table id="grid" ref="tabela" class="grid" :class="{ 'sel-mode': dMode }" @mousedown.capture="aoPressionar" @click.capture="aoClicarSelecao">
          <thead>
            <tr>
              <th class="nm" style="text-align:left">Empregado</th>
              <th class="hrc">Horário</th>
              <th v-for="n in days" :key="n" :class="M.dhCls(n)" :data-dh="n" :title="M.dhTit(n)">{{ M.WDN[M.wd(n)] }}<br>{{ M.dhLbl(n) }}</th>
              <th class="n" style="padding:0 8px">Trab.</th>
              <th class="n" style="padding:0 8px">Rep./mín.</th>
              <th class="n" style="padding:0 8px">Dom.</th>
              <th class="n" style="padding:0 8px">Seq.</th>
              <th style="padding:0 8px">Situação</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="l in linhas.out" :key="l.t === 'g' ? 'g' + l.k : 'p' + l.o.e.mat">
              <tr v-if="l.t === 'g'" class="grp" :data-g="l.k" style="cursor:pointer" @click="abreEquipe(l)">
                <td class="nm" style="text-align:left">
                  <b :title="l.k + ' · clique para ver a escala de cada pessoa'">
                    <input type="checkbox" :data-gs="l.k" title="Selecionar para editar várias equipes de uma vez" :checked="gSel.has(l.k)" @click.stop @change="marcaGrupo(l.k, $event.target.checked)"><button type="button" class="abre" :aria-expanded="l.op" :aria-label="(l.op ? 'Recolher ' : 'Mostrar na grade as pessoas de ') + l.k" :title="l.op ? 'Recolher a equipe' : 'Mostrar as pessoas na grade'" @click.stop="alternaGrupo(l.k)"><JnSeta :lado="l.op ? 'baixo' : 'dir'" /></button><span role="button" tabindex="0" @keydown.enter.prevent="abreEquipe(l)">{{ tituloGrupo(l) }}</span>
                  </b>
                  <small>{{ cabGrupo(l).tp }}{{ cabGrupo(l).ciclos }} · {{ l.L.length }} pessoa(s)</small>
                  <small v-if="cabGrupo(l).mostraIni" style="display:flex;gap:6px;align-items:center;flex-wrap:wrap" title="Dia em que o ciclo da equipe começa a contar. Define a partir de qual dia o padrão de trabalho/folga se repete.">
                    <span>Início</span>
                    <input type="date" :data-ini="cabGrupo(l).gi" :value="cabGrupo(l).ini" style="width:130px;min-height:0;padding:2px 4px" :disabled="!cabGrupo(l).gi" @click.stop @change="J.eqGrava([cabGrupo(l).gi], $event.target.value)">
                    <button v-if="cabGrupo(l).ini && cabGrupo(l).temBranco" type="button" class="lnk" :data-reg="cabGrupo(l).gi" title="Preenche os dias em branco da equipe com o regime automático, a partir do Início informado" style="font-size:12px" @click.stop="J.eqGrava([cabGrupo(l).gi], cabGrupo(l).ini)">Aplicar regime</button>
                  </small>
                </td>
                <td class="hrc" />
                <td v-for="n in days" :key="n" :class="{ fer: l.L.some(o => feriado(o.e.base, n)) }" @click.stop="clicaCelulaGrupo(l.k, n)">
                  <button
                    type="button"
                    class="cell"
                    :class="[cabGrupo(l).uni ? 'c-' + l.L[0].codes[n] : '', { pre: n < R.a || n > R.b, sel: l.L.every(o => cSel.has(o.e.mat + '|' + n)), sob: l.L.some(o => M.sobHas(o.e.mat, M.ds(n))) }]"
                    :data-gd="l.k"
                    :data-d="n"
                    :title="tituloCelulaGrupo(l, n)"
                  >{{ cabGrupo(l).uni ? l.L[0].codes[n] : '·' }}</button>
                </td>
                <td colspan="4" class="sum" />
                <td style="padding:0 8px;white-space:nowrap">
                  <button type="button" :data-cf="l.k" :title="cfInfo(l.k).titulo" class="cf" :class="cfInfo(l.k).s" @click.stop="aoConfirmar(l.k)">{{ cfInfo(l.k).texto }}</button><br>
                  <template v-if="cabGrupo(l).ns || cabGrupo(l).na">
                    <button type="button" class="st" :class="cabGrupo(l).ns ? 'v' : 'a'" title="Ver as inconformidades da equipe" style="cursor:pointer;background:none;border:0;padding:0;font:inherit;text-decoration:underline" @click.stop="J.abrirPop({ tipo: 'sit', lista: l.L, titulo: l.k, grupo: true })">{{ cabGrupo(l).ns ? cabGrupo(l).ns + ' c/ violação' : cabGrupo(l).na + ' c/ atenção' }}</button>
                  </template>
                  <span v-else class="st o">Conforme</span>
                  <button type="button" class="lnk" title="Deixa a escala do mês de toda a equipe em branco" style="font-size:12px" @click.stop="limpar('g' + l.k, () => J.limpaAj(l.L.map(o => o.e)))">{{ conf['g' + l.k] ? 'Confirmar' : 'Limpar escala' }}</button>
                </td>
              </tr>
              <tr v-else class="pessoa" @click="abrePessoa(l.o.e.mat)">
                <td class="nm">
                  <input type="checkbox" class="psk" :data-ps="l.o.e.mat" title="Selecionar para mudar os dias e o horário de várias pessoas" :checked="pSel.has(l.o.e.mat)" @click.stop @change="marcaPessoa(l.o.e.mat, $event.target.checked)">
                  <b :data-nm="l.o.e.mat" :title="l.o.e.nome + ' · Equipe ' + l.o.e.equipe + ' · ' + M.noMes(l.o.e).ciclo + (l.o.e.regime === 'EQ' ? ' · Equatorial' : '') + ' · clique para ver e ajustar a escala por semana'" role="button" tabindex="0" @keydown.enter.prevent="abrePessoa(l.o.e.mat)"><span class="mt">{{ l.o.e.mat }}</span> {{ l.o.e.nome }}{{ l.o.e.ex ? ' *' : '' }}</b>
                  <small>{{ l.o.e.funcao || '' }}</small>
                </td>
                <td class="hrc" v-html="M.horPdf(l.o.e)" />
                <td v-for="n in days" :key="n" :class="{ fer: feriado(l.o.e.base, n) }" @click.stop="abrePessoa(l.o.e.mat, n)">
                  <button
                    class="cell"
                    :class="celulaClasse(l.o, n)"
                    :data-m="l.o.e.mat"
                    :data-d="n"
                    :title="celulaTitulo(l.o, n)"
                  >
                    <i v-if="turno(l.o, n)" class="hh">{{ turno(l.o, n).txt.split('–')[0] }}<b>{{ turno(l.o, n).txt.split('–')[1] }}</b></i>
                    <template v-else>{{ M.codVis(l.o.e, n, l.o.codes[n]) }}</template>
                  </button>
                </td>
                <td class="sum n">{{ l.o.trab }}</td>
                <td class="sum n" :style="l.o.rep < (R.full ? l.o.min : l.o.minP || 0) ? 'color:var(--pink);font-weight:800' : ''">{{ l.o.rep }}/{{ R.full ? l.o.min : l.o.minP ?? '–' }}</td>
                <td class="sum n">{{ l.o.dom }}</td>
                <td class="sum n" :style="l.o.seq > 6 ? 'color:var(--pink);font-weight:800' : ''">{{ l.o.seq }}</td>
                <td style="padding:0 8px;white-space:nowrap">
                  <button v-if="nViol(l.o) || nAten(l.o)" type="button" class="st" :class="l.o.sev" title="Ver a inconformidade" style="cursor:pointer;background:none;border:0;padding:0;font:inherit;text-decoration:underline" @click.stop="abrePessoa(l.o.e.mat)">{{ nViol(l.o) ? nViol(l.o) + (nViol(l.o) > 1 ? ' violações' : ' violação') : nAten(l.o) + ' atenção' }}</button>
                  <span v-else class="st o">Conforme</span>
                </td>
              </tr>
            </template>
            <tr v-if="linhas.oculto">
              <td :colspan="days.length + 7" style="padding:14px;text-align:center">
                Mostrando {{ linhas.shown - linhas.oculto }} de {{ linhas.shown }} pessoas das equipes abertas.
                <button type="button" class="pri" data-more @click="ROWMAX += 300">Mostrar mais {{ Math.min(ROWMAX, linhas.oculto) }}</button>
              </td>
            </tr>
            <tr v-if="!show.length">
              <td :colspan="days.length + 7" style="padding:24px">{{ X.S.emps.length ? 'Nenhum empregado neste filtro.' : 'Nenhum empregado cadastrado. A escala vem das alocações do Banco de Dados.' }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- ficam presas no pé da tela enquanto há seleção: a grade não sai do lugar -->
      <div v-if="pSel.size || gSel.size || cSel.size" class="barras">
        <div v-if="pSel.size" id="pBar" class="barra-sel">
          <b>{{ pSel.size }}{{ pSel.size === 1 ? ' pessoa selecionada' : ' pessoas selecionadas' }}</b>
          <button id="pbHor" type="button" class="pri" @click="J.abrirPop({ tipo: 'emp', mats: [...pSel] })">Dias e horário</button>
          <button id="pbLimpa" type="button" class="lnk" @click="pSel.clear()">Limpar seleção</button>
        </div>

        <div v-if="gSel.size" id="gBar" class="barra-sel">
          <b>{{ gSel.size }}{{ gSel.size === 1 ? ' equipe selecionada' : ' equipes selecionadas' }}</b>
          <button type="button" :disabled="!membrosSel().length" @click="J.abrirPop({ tipo: 'blocos', chaves: [...gSel] })">Editar dias</button>
          <button type="button" :disabled="!membrosSel().length" @click="J.abrirPop({ tipo: 'emp', mats: membrosSel().map(e => e.mat) })">Dias e horário</button>
          <label style="display:flex;gap:6px;align-items:center;font-size:13px">Início da contagem <input id="gbIni" v-model="inicioSel" type="date" style="min-height:32px;width:150px"></label>
          <button type="button" @click="aplicarInicio">Aplicar início</button>
          <button type="button" @click="confirmarSel">Confirmar escala</button>
          <button type="button" title="Deixa em branco todos os dias do mês das equipes marcadas, para lançar a escala do zero" @click="zerarSel">{{ conf.zera ? 'Confirmar: limpar ' + membrosSel().length + ' pessoa(s)' : 'Limpar escala' }}</button>
          <button type="button" title="Tira as pessoas das equipes marcadas da escala e leva para a tabela Definir folga (quem não bate ponto), com no mínimo 2 folgas" @click="foraSel">{{ conf.fora ? 'Confirmar: ' + membrosSel().length + ' pessoa(s) para Definir folga' : 'Definir folga' }}</button>
          <button type="button" class="lnk" @click="gSel.clear()">Limpar seleção</button>
          <span id="gbM" class="note">{{ msgSel }}</span>
        </div>

        <div v-if="cSel.size" id="dBar" class="barra-sel barra-dia">
          <b>{{ cSel.size }}{{ cSel.size === 1 ? ' dia selecionado' : ' dias selecionados' }}</b>
          <span class="note">mudar para:</span>
          <span class="codes" style="display:inline-flex;gap:4px;flex-wrap:wrap">
            <button v-for="c in CODS" :key="c" type="button" :title="M.COD[c]" :class="'c-' + c" @click="aplicaSel(c)">{{ c }}</button>
            <template v-if="turnosBarra">
              <button v-for="t in turnosBarra" :key="t.k" type="button" class="c-T" :title="t.titulo" style="width:auto;padding:0 10px" @click="aplicaSel('T@' + t.k)">{{ t.rotulo }}</button>
            </template>
          </span>
          <button type="button" @click="aplicaSel('BR')">Em branco</button>
          <button type="button" @click="aplicaSel('_ciclo')">Voltar à escala</button>
          <button type="button" class="lnk" @click="cSel.clear()">Limpar seleção</button>
        </div>
      </div>

      <section v-show="fg.visivel" id="fgSec" style="margin-top:18px">
        <h3 style="margin:0 0 4px">Definir folga</h3>
        <p id="fgNote" class="note">{{ fg.nota }}</p>
        <div class="scroll">
          <table id="fgGrid" class="grid" @mousedown="fgPressiona">
            <thead>
              <tr>
                <th class="nm" style="text-align:left">Colaborador</th>
                <th v-for="n in fgDays" :key="n" :class="M.dhCls(n)" :title="M.dhTit(n)">{{ M.WDN[M.wd(n)] }}<br>{{ M.dhLbl(n) }}</th>
                <th class="n" style="padding:0 8px">Folgas/mín.</th>
                <th style="padding:0 8px">Situação</th>
                <th style="padding:0 8px" />
              </tr>
            </thead>
            <tbody>
              <tr v-for="x in fg.linhas" :key="x.c.chapa">
                <td class="nm">
                  <b>{{ x.c.nome }}</b>
                  <small>{{ x.c.chapa }} · {{ x.c.funcao || '' }}{{ x.base ? ' · ' + x.base : '' }} · <button type="button" class="lnk" :data-fgvolta="x.c.chapa" title="Volta para a escala de ciclo" @click.stop="J.setFora([x.c.chapa], false)">voltar à escala</button></small>
                </td>
                <td v-for="n in fgDays" :key="n" :class="{ fer: feriado(x.base, n) }">
                  <button
                    type="button"
                    class="cell"
                    :class="{ 'c-F': x.dias[n], pre: n < R.a || n > R.b }"
                    :data-fg="x.c.chapa"
                    :data-d="n"
                    :title="M.brs(n) + (x.dias[n] ? ' · Folga (clique para desmarcar)' : ' · clique para marcar folga')"
                  >{{ x.dias[n] ? 'F' : '·' }}</button>
                </td>
                <td class="sum n" :style="x.st.rep < x.st.min ? 'color:var(--pink);font-weight:800' : ''">{{ x.st.rep }}/{{ x.st.min }}</td>
                <td style="padding:0 8px;white-space:nowrap">
                  <span v-if="x.st.ok" class="st o">Conforme</span>
                  <span v-else class="st v" :title="x.st.sem.length ? 'Semanas com menos de 2 repousos: ' + x.st.sem.join(', ') : ''">{{ x.st.rep < x.st.min ? 'Faltam ' + (x.st.min - x.st.rep) + ' folga(s)' : 'Semana com menos de 2' }}</span>
                </td>
                <td style="padding:0 8px;white-space:nowrap">
                  <button type="button" title="Tira da tabela Definir folga e volta para a escala da equipe" style="min-height:0;padding:2px 10px;font-size:12px" @click.stop="J.setFora([x.c.chapa], false)">Voltar à escala</button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

    </div>

    <div>
      <h2 id="alTit">{{ alertas.length ? 'Alertas do mês (' + alertas.length + ')' : 'Alertas do mês' }}</h2>
      <div class="scroll">
        <table id="alerts" class="stack">
          <thead><tr><th>Nível</th><th>Empregado</th><th>Quando</th><th>Situação</th><th>Base legal</th></tr></thead>
          <tbody>
            <template v-if="alertas.length">
              <tr v-for="(x, i) in alertas.slice(0, 400)" :key="i" tabindex="0" style="cursor:pointer" title="Clique para ver a regra e como corrigir" @click="J.abrirPop({ tipo: 'alerta', x })" @keydown.enter.prevent="J.abrirPop({ tipo: 'alerta', x })" @keydown.space.prevent="J.abrirPop({ tipo: 'alerta', x })">
                <td><span class="pill" :class="x.sev">{{ x.sev === 'v' ? 'Violação' : x.sev === 'a' ? 'Atenção' : 'Info' }}</span></td>
                <td>{{ x.o.e.nome }}<br><small class="note">{{ x.o.e.equipe }}</small></td>
                <td style="white-space:nowrap">{{ x.quando }}</td>
                <td>{{ x.txt }}</td>
                <td>{{ x.cl }}</td>
              </tr>
            </template>
            <tr v-else><td colspan="5">Nenhum alerta para o filtro e o mês escolhidos.</td></tr>
          </tbody>
        </table>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, inject, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import JnSeta from './JnSeta.vue'
import { CODS } from '../../utils/jornada/semanas.js'

const J = inject('jornada')
const { M, X } = J

const tabela = ref(null)
const gOpen = ref(new Set())
const ROWMAX = ref(300)
const gSel = ref(new Set())
const pSel = ref(new Set())
const cSel = ref(new Set())
const dMode = ref(false)
const inicioSel = ref('')
const msgSel = ref('')
const conf = reactive({}) // botões que pedem um segundo clique para confirmar

const R = computed(() => (J.tick.value, M.rng(X.mes)))
const show = computed(() => (J.tick.value, J.VIS.value))
const days = computed(() => {
  const L = []
  for (let n = R.value.ma; n <= R.value.mb; n++) L.push(n)
  return L
})
// os feriados de cada base, inclusive os que são só dela: pintam a coluna do dia
const feriado = computed(() => {
  const porBase = (J.tick.value, new Map())
  return (base, n) => {
    if (!porBase.has(base)) porBase.set(base, new Map())
    const dias = porBase.get(base)
    if (!dias.has(n)) dias.set(n, M.isFer(n, base))
    return dias.get(n)
  }
})
const forced = computed(() => !!String(X.f.busca || '').trim() || X.f.soAl)
const GR = computed(() => {
  const g = new Map()
  for (const o of show.value) {
    const k = M.gk(o.e)
    ;(g.get(k) || g.set(k, []).get(k)).push(o)
  }
  return g
})
const linhas = computed(() => {
  const out = []
  let g = ''
  let shown = 0
  let oculto = 0
  for (const o of show.value) {
    const k = M.gk(o.e)
    const op = forced.value || gOpen.value.has(k)
    if (k !== g) {
      g = k
      out.push({ t: 'g', k, L: GR.value.get(k), op })
    }
    if (!op) continue
    if (++shown > ROWMAX.value) {
      oculto++
      continue
    }
    out.push({ t: 'p', o })
  }
  return { out, shown, oculto }
})
const chavesGrupos = computed(() => [...GR.value.keys()])

// ---- cabeçalho da equipe ----
function cabGrupo(l) {
  const e0 = l.L[0].e
  const gi = M.grupoEmp(e0)
  const U = [...new Set(l.L.map(o => M.noMes(o.e).ciclo))]
  const ini = X.S.tp['ini|' + gi]?.ini || ''
  return {
    gi,
    ini,
    tp: e0.tpe ? String(e0.tpe).toUpperCase() + ' · ' : '',
    ciclos: U.join(', '),
    uni: l.L.every(o => days.value.every(n => o.codes[n] === l.L[0].codes[n])),
    ns: l.L.filter(o => o.sev === 'v').length,
    na: l.L.filter(o => o.sev === 'a').length,
    mostraIni: U.some(c => !/^(5x2-SD|DS-SEG)$/.test(c)) || !!ini,
    temBranco: l.L.some(o => days.value.some(n => o.codes[n] === 'BR'))
  }
}
function tituloGrupo(l) {
  const e0 = l.L[0].e
  const k = l.k
  return M.ehAdm(e0) && k.includes(' · ') ? k.split(' · ')[0] + ' · ' + M.nomeCurto(k.split(' · ').slice(1).join(' · ')) : k
}
function tituloCelulaGrupo(l, n) {
  const s = M.ds(n)
  const com = l.L.filter(o => M.sobHas(o.e.mat, s))
  return 'Editar este dia para toda a equipe' + (com.length ? ' · Sobreaviso: ' + com.map(o => o.e.nome).join(', ') : '')
}
function cfInfo(k) {
  const e = M.cfEstado(k)
  return {
    titulo:
      e.s === 'c'
        ? 'Escala confirmada em ' + M.br(e.em) + '. Clique para desfazer (para confirmar de novo será preciso justificar).'
        : e.s === 'x'
          ? 'Alterada depois de confirmada. Clique para justificar e confirmar de novo.'
          : 'Pendente de confirmação. Clique para confirmar a escala.',
    s: e.s,
    texto: e.s === 'c' ? 'Confirmada' : e.s === 'x' ? 'Justificar e reconfirmar' : 'Confirmar escala'
  }
}
function aoConfirmar(k) {
  const r = J.confirmarEquipe(k)
  if (r === 'justificar') J.abrirPop({ tipo: 'justificar', k })
}

// ---- célula da pessoa ----
const nViol = o => o.al.filter(x => x.sev === 'v').length
const nAten = o => o.al.filter(x => x.sev === 'a').length
function turno(o, n) {
  return M.turDia(o.e, n, o.codes[n])
}
function celulaClasse(o, n) {
  const e = o.e
  const c = o.codes[n]
  const d = o.D[n]
  const tu = turno(o, n)
  return [
    'c-' + M.codVis(e, n, c),
    {
      sth: !!tu && M.temST(e, n, c),
      aj: !!(d && d.aj && d.aj.c),
      pt: !!(d && d.wk),
      bad: o.bad.has(n),
      sob: M.sobHas(e.mat, M.ds(n)),
      pre: n < R.value.a || n > R.value.b,
      semtu: !tu && !d?.aj?.sh && M.WORK.has(c) && M.turObrig(M.noDia(e, n)),
      sel: cSel.value.has(e.mat + '|' + n)
    }
  ]
}
function celulaTitulo(o, n) {
  const e = o.e
  const c = o.codes[n]
  const d = o.D[n]
  const sb = M.sobHas(e.mat, M.ds(n))
  const tu = turno(o, n)
  return (
    M.brs(n) + ' · ' + (M.COD[M.codVis(e, n, c)] || c) +
    (tu ? (tu.nome ? ' · ' + tu.nome + ' ' + tu.txt : (tu.m === 'dia' ? ' · turno do ' : ' · turno da ') + tu.m + ' ' + tu.txt) : d?.aj?.sh ? ' · horário não exibido' : M.WORK.has(c) && M.turObrig(M.noDia(e, n)) ? ' · sem turno: clique e escolha Manhã ou Tarde' : '') +
    (sb ? ' · Sobreaviso previsto' : '') +
    (d && d.P.length ? ' · batidas ' + d.P.map(M.tt).join(' ') : '') +
    (d && d.de != null ? ' · compensa ' + M.brs(d.de) : '') +
    (d && d.folga != null ? ' · folga em ' + M.brs(d.folga) : '')
  )
}
// a linha inteira abre a janela da pessoa; clicando num dia, ela já vem com ele escolhido
function abrePessoa(mat, n) {
  if (dMode.value) return
  J.abrirPop({ tipo: 'pessoa', mat, n })
}
// o cabeçalho da equipe abre a mesma janela com a lista das pessoas; a seta é que abre a equipe na grade
function abreEquipe(l) {
  if (dMode.value) return
  J.abrirPop({ tipo: 'pessoa', mat: l.L[0].e.mat, lista: true })
}
function clicaCelulaGrupo(k, n) {
  if (dMode.value) return
  J.abrirPop({ tipo: 'grupo', k, n })
}
function alternaGrupo(k) {
  if (dMode.value) return
  const s = gOpen.value
  if (s.has(k)) s.delete(k)
  else s.add(k)
  J.render()
}
function abrirTodas() {
  chavesGrupos.value.forEach(k => gOpen.value.add(k))
  J.render()
}
function recolherTodas() {
  gOpen.value.clear()
  ROWMAX.value = 300
  J.render()
}
function selecionarTodas() {
  for (const k of chavesGrupos.value) gSel.value.add(k)
}
function marcaGrupo(k, on) {
  if (on) gSel.value.add(k)
  else gSel.value.delete(k)
}
function marcaPessoa(m, on) {
  if (on) pSel.value.add(m)
  else pSel.value.delete(m)
}
function limpar(chave, fn) {
  if (!conf[chave]) {
    conf[chave] = true
    setTimeout(() => delete conf[chave], 5000)
    return
  }
  delete conf[chave]
  fn()
}

// ---- barra das equipes selecionadas ----
const membrosSel = () => J.VIS.value.filter(o => gSel.value.has(M.gk(o.e))).map(o => o.e)
function aplicarInicio() {
  const ch = [...new Set([...gSel.value].map(k => {
    const e = X.S.emps.find(x => M.gk(x) === k)
    return e && M.grupoEmp(e)
  }).filter(Boolean))]
  if (!inicioSel.value) {
    msgSel.value = 'Escolha a data de início.'
    return
  }
  if (!ch.length) {
    msgSel.value = 'Nenhuma das equipes tem início de contagem.'
    return
  }
  J.eqGrava(ch, inicioSel.value).then(() => (msgSel.value = 'Início aplicado em ' + ch.length + ' equipe(s).'))
}
function confirmarSel() {
  const { n, j } = J.confirmarVarias([...gSel.value])
  msgSel.value = (n ? n + ' escala(s) confirmada(s).' : 'Nenhuma escala nova para confirmar.') + (j ? ' ' + j + ' já confirmada(s) antes e alterada(s) precisam de justificativa: use o botão da própria equipe.' : '')
}
function zerarSel() {
  if (!conf.zera) {
    conf.zera = true
    setTimeout(() => delete conf.zera, 6000)
    return
  }
  delete conf.zera
  const n = J.limpaAj(membrosSel())
  msgSel.value = n ? n + ' dia(s) deixados em branco. Para voltar ao ciclo, use Aplicar regime na equipe (com o Início informado) ou Editar dias > Voltar à escala.' : 'Nada a limpar.'
}
function foraSel() {
  const Mem = membrosSel()
  if (!Mem.length) return
  if (!conf.fora) {
    conf.fora = true
    setTimeout(() => delete conf.fora, 6000)
    return
  }
  delete conf.fora
  gSel.value.clear()
  J.setFora(Mem.map(e => e.mat), true, 'Definir folga')
}

// ---- seleção de vários dias (arrastar, Shift+clique, cabeçalho do dia, nome da pessoa) ----
const turnosBarra = computed(() => {
  const emps = X.S.emps
  if (!(emps.some(M.turCic) && !emps.some(M.turAsk))) return null
  const h = M.turHs({})
  if (!h.A && !h.B) return null
  return ['A', 'B'].filter(k => h[k]).map(k => ({
    k,
    rotulo: (k === 'A' ? 'Manhã' : 'Tarde') + ' ' + h[k][0].slice(0, 2) + '–' + h[k][h[k].length - 1].slice(0, 2),
    titulo: 'Trabalho no turno da ' + (k === 'A' ? 'manhã' : 'tarde') + ' (' + h[k][0] + '–' + h[k][h[k].length - 1] + ')'
  }))
})
// o vão em volta do dia também conta como o dia
const celDe = t => t.closest && (t.closest('#grid .cell') || t.closest('#grid tbody td')?.querySelector(':scope > .cell'))
const dPos = c => {
  const tr = c.closest('tr')
  return { r: [...tr.parentNode.children].indexOf(tr), d: +c.dataset.d }
}
let dDrag = null
let dPend = null
function dRect(a, b, on, snap) {
  const r1 = Math.min(a.r, b.r)
  const r2 = Math.max(a.r, b.r)
  const d1 = Math.min(a.d, b.d)
  const d2 = Math.max(a.d, b.d)
  const s = new Set(snap)
  const tb = tabela.value
  for (const c of tb.querySelectorAll('.cell[data-m]')) {
    const p = dPos(c)
    if (c.classList.contains('pre')) continue
    if (p.r >= r1 && p.r <= r2 && p.d >= d1 && p.d <= d2) {
      const k = c.dataset.m + '|' + c.dataset.d
      if (on) s.add(k)
      else s.delete(k)
    }
  }
  for (const c of tb.querySelectorAll('.cell[data-gd]')) {
    const p = dPos(c)
    if (c.classList.contains('pre') || !(p.r >= r1 && p.r <= r2 && p.d >= d1 && p.d <= d2)) continue
    // linha da equipe: marca o dia para todos os membros (mesmo com a equipe recolhida)
    for (const o of J.VIS.value)
      if (M.gk(o.e) === c.dataset.gd) {
        const k = o.e.mat + '|' + c.dataset.d
        if (on) s.add(k)
        else s.delete(k)
      }
  }
  cSel.value = s
  if (!s.size && !dDrag) dMode.value = false
}
function aoPressionar(ev) {
  if (ev.button !== 0) return
  const c0 = celDe(ev.target)
  const okc = c0 && (c0.dataset.m != null || c0.dataset.gd != null) && !c0.classList.contains('pre')
  if (!dMode.value) {
    if (ev.shiftKey && okc) dMode.value = true
    else {
      dPend = okc ? { c: c0 } : null
      return
    }
  }
  const c = c0
  if (!c) return
  ev.preventDefault()
  ev.stopPropagation()
  const p = dPos(c)
  const gm = c.dataset.gd != null ? J.VIS.value.filter(o => M.gk(o.e) === c.dataset.gd).map(o => o.e.mat) : null
  const on = gm ? !gm.every(m => cSel.value.has(m + '|' + c.dataset.d)) : !cSel.value.has(c.dataset.m + '|' + c.dataset.d)
  const snap = new Set(cSel.value)
  dDrag = { on, snap, a: p }
  dRect(p, p, on, snap)
}
function aoMover(ev) {
  if (dPend && ev.buttons & 1) {
    const el = document.elementFromPoint(ev.clientX, ev.clientY)
    const c = el && celDe(el)
    if (c && c !== dPend.c && (c.dataset.m != null || c.dataset.gd != null)) {
      const p = dPos(dPend.c)
      const snap = new Set(cSel.value)
      dMode.value = true
      dDrag = { on: true, snap, a: p }
      dPend = null
      window.getSelection?.()?.removeAllRanges()
      dRect(p, dPos(c), true, snap)
      return
    }
  }
  if (!dDrag) return
  if (!(ev.buttons & 1)) {
    dDrag = null
    return
  }
  const el = document.elementFromPoint(ev.clientX, ev.clientY)
  const c = el && celDe(el)
  if (!c || (c.dataset.m == null && c.dataset.gd == null)) return
  dRect(dDrag.a, dPos(c), dDrag.on, dDrag.snap)
}
function aoSoltar() {
  dDrag = null
  dPend = null
  if (!cSel.value.size) dMode.value = false
}
function aoClicarSelecao(ev) {
  if (!dMode.value) return
  const th = ev.target.closest('th[data-dh]')
  const tb = tabela.value
  if (th) {
    ev.stopPropagation()
    const n = th.dataset.dh
    const cs = [...tb.querySelectorAll('.cell[data-m][data-d="' + n + '"]')].filter(b => !b.classList.contains('pre'))
    const all = cs.every(b => cSel.value.has(b.dataset.m + '|' + n))
    const s = new Set(cSel.value)
    for (const b of cs) {
      const k = b.dataset.m + '|' + n
      if (all) s.delete(k)
      else s.add(k)
    }
    cSel.value = s
    if (!s.size) dMode.value = false
    return
  }
  const nm = ev.target.closest('td.nm')
  if (nm && !nm.closest('tr.grp') && !ev.target.closest('.psk')) {
    ev.stopPropagation()
    const cs = [...nm.closest('tr').querySelectorAll('.cell[data-m]')].filter(b => !b.classList.contains('pre'))
    const all = cs.length && cs.every(b => cSel.value.has(b.dataset.m + '|' + b.dataset.d))
    const s = new Set(cSel.value)
    for (const b of cs) {
      const k = b.dataset.m + '|' + b.dataset.d
      if (all) s.delete(k)
      else s.add(k)
    }
    cSel.value = s
    if (!s.size) dMode.value = false
    return
  }
  if (celDe(ev.target)) {
    ev.stopPropagation()
    ev.preventDefault()
  }
}
function aplicaSel(k) {
  if (!cSel.value.size) return
  if (k === 'T' || k === 'ST') {
    // no ST, quem já trabalha no dia só recebe o sinal: não precisa escolher horário nem turno
    const mem = [...new Set([...cSel.value].map(x => x.split('|')).filter(([m, n]) => (e => e && M.perguntaT(e, +n, k))(M.empOf(m))).map(x => x[0]))].map(M.empOf)
    const L = mem.filter(M.turAsk)
    const F = mem.filter(M.horAsk)
    if (F.length) {
      J.abrirPop({ tipo: 'horario', titulo: cSel.value.size + ' dia(s) · ' + mem.length + ' pessoa(s)' + (F.length < mem.length ? ' · só os folguistas recebem o horário escolhido' : ''), ok: hq => { J.fecharPop(); dAplica(k, 'H:' + hq) } })
      return
    }
    if (L.length) {
      J.abrirPop({ tipo: 'turno', titulo: cSel.value.size + ' dia(s) · ' + mem.length + ' pessoa(s)' + (L.length < mem.length ? ' · quem não é de turno recebe T comum' : ''), lista: L, ok: tu => { J.fecharPop(); dAplica(k, tu) } })
      return
    }
  }
  dAplica(k)
}
function dAplica(c, tu) {
  const por = new Map()
  for (const k of cSel.value) {
    const [m, n] = k.split('|')
    ;(por.get(m) || por.set(m, []).get(m)).push(+n)
  }
  for (const [mat, L] of por) {
    const e = M.empOf(mat)
    if (!e) continue
    for (const n of L) {
      const s = M.ds(n)
      const a = X.S.aj[mat]?.[s]
      let v
      if (c === '_ciclo') v = a && a.em ? { em: true } : null
      else {
        const pede = tu && M.perguntaT(e, n, c)
        v = M.ajVal(e, n, pede && tu.startsWith('H:') ? (M.horAsk(e) ? c + '#' + tu.slice(2) : c) : pede && M.turAsk(e) ? c + '@' + tu : c, a)
      }
      ;(X.S.aj[mat] = X.S.aj[mat] || {})[s] = v
    }
    J.ajFila(mat)
  }
  cSel.value = new Set()
  dMode.value = false
  J.render()
}

// ---- pendências do cadastro (aviso acima da grade) ----
const pendencias = computed(() => (J.tick.value, { i: X.CAD ? M.incompletas().length : 0, v: X.CAD ? X.SEMV.length : 0 }))

// ---- Definir folga (tabela abaixo da escala) ----
const fgDays = computed(() => days.value)
const fg = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  const r = R.value
  const t = String(X.f.busca || '').trim().toLowerCase()
  const L = !X.CAD
    ? []
    : [...X.CAD.values()]
        .filter(c => c.ativo !== false && M.ehFora(c.chapa))
        .map(c => ({ c, base: c.base ? M.baseDe(c) : '', coord: c.coordenador || '', sup: c.supervisor || '' }))
        .filter(x => M.fOk('fBase', x.base) && M.fOk('fGer', x.c.gerente || '') && (!M.FV('fCoord').length || M.fOk('fCoord', x.coord) || M.fOk('fCoord', x.c.responsavel)) && M.fOk('fSup', x.sup) && M.fOk('fSetor', x.c.setor || '') && (!t || ((x.c.nome || '') + ' ' + x.c.chapa).toLowerCase().includes(t)))
        .sort((x, y) => (x.base + x.c.nome).localeCompare(y.base + y.c.nome, 'pt'))
  const linhasFg = L.map(x => {
    const dias = {}
    for (const n of days.value) dias[n] = M.fgIs(x.c.chapa, n)
    return { ...x, dias, st: M.fgStat(x.c.chapa, r) }
  })
  const pend = linhasFg.filter(x => !x.st.ok).length
  const min = Math.ceil((2 * (r.b - r.a + 1)) / 7)
  return {
    linhas: linhasFg,
    visivel: !!(L.length || (X.CAD && Object.keys(X.S.tp).some(k => k.startsWith('fora|') && X.S.tp[k]))),
    nota: L.length
      ? L.length + ' colaborador(es) sem ciclo de escala. Clique (ou arraste) nos dias para marcar a folga (F). Obrigatório: ao menos 2 repousos por semana e ' + min + ' no período.' + (pend ? ' Pendentes: ' + pend + '.' : ' Todos conformes.')
      : 'Ninguém em Definir folga no filtro.'
  }
})
let fgDrag = null
function fgPaint(b) {
  const k = b.dataset.fg + '|' + b.dataset.d
  if (!fgDrag || fgDrag.seen.has(k) || b.classList.contains('pre')) return
  fgDrag.seen.add(k)
  J.fgSet(b.dataset.fg, +b.dataset.d, fgDrag.on)
  b.classList.toggle('c-F', fgDrag.on)
  b.textContent = fgDrag.on ? 'F' : '·'
}
function fgPressiona(ev) {
  const b = ev.target.closest('.cell[data-fg]')
  if (!b || b.classList.contains('pre') || ev.button) return
  ev.preventDefault()
  fgDrag = { on: !b.classList.contains('c-F'), mat: b.dataset.fg, seen: new Set() }
  fgPaint(b)
}
function fgMover(ev) {
  if (!fgDrag) return
  if (!(ev.buttons & 1)) {
    fgDrag = null
    return
  }
  const e = document.elementFromPoint(ev.clientX, ev.clientY)
  const b = e && e.closest && e.closest('#fgGrid .cell[data-fg]')
  if (b && b.dataset.fg === fgDrag.mat) fgPaint(b)
}
function fgSoltar() {
  if (fgDrag) {
    fgDrag = null
    J.render()
  }
}

// ---- alertas do mês ----
const alertas = computed(() => {
  const rk = { v: 0, a: 1, i: 2 }
  return show.value.flatMap(o => o.al.map(x => ({ ...x, o }))).sort((x, y) => rk[x.sev] - rk[y.sev] || (x.dia ?? 0) - (y.dia ?? 0))
})

onMounted(() => {
  document.addEventListener('mousemove', aoMover)
  document.addEventListener('mouseup', aoSoltar)
  document.addEventListener('mousemove', fgMover)
  document.addEventListener('mouseup', fgSoltar)
})
onBeforeUnmount(() => {
  document.removeEventListener('mousemove', aoMover)
  document.removeEventListener('mouseup', aoSoltar)
  document.removeEventListener('mousemove', fgMover)
  document.removeEventListener('mouseup', fgSoltar)
})

defineExpose({ gSel, cSel, pSel, dAplica, ajBlocosSel: () => gSel.value })
</script>
