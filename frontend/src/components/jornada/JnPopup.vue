<template>
  <!-- justificativa ao reconfirmar uma escala já confirmada -->
  <div v-if="p && p.tipo === 'justificar'" id="cfJus" class="jus-fundo" @click.self="fechar">
    <div role="dialog" aria-modal="true" aria-label="Justificar alteração da escala" class="jus-caixa" @keydown.esc="fechar">
      <h3 style="margin:0 0 4px">Reconfirmar escala</h3>
      <p class="note" style="margin:0 0 10px">{{ p.k }}{{ jus.r.em ? ' · confirmada em ' + M.br(jus.r.em) : '' }}. Para confirmar de novo, descreva o motivo da alteração.</p>
      <div v-if="jus.alt" class="scroll" style="max-height:210px;overflow:auto;margin-bottom:10px">
        <table class="stack">
          <thead><tr><th>Pessoa</th><th>Dia</th><th>Antes</th><th>Agora</th></tr></thead>
          <tbody>
            <tr v-for="(a, i) in jus.alt" :key="i">
              <template v-if="a[0]">
                <td>{{ M.nomeDe(a[0]) }}</td><td>{{ a[1] ? M.br(a[1]) : '—' }}</td><td>{{ a[2] }}</td><td>{{ a[3] }}</td>
              </template>
              <td v-else colspan="4">{{ a[3] }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="note">A confirmação anterior não guardou a lista de alterações; fica registrada só a justificativa.</p>
      <label style="display:block;font-weight:600;margin-bottom:4px" for="cfJusTx">Justificativa (obrigatória)</label>
      <textarea id="cfJusTx" ref="areaJus" v-model="jus.txt" rows="4" style="width:100%;resize:vertical" placeholder="Explique por que a escala foi alterada depois de confirmada" />
      <div id="cfJusM" class="note" style="margin:4px 0 10px">{{ jus.txt.trim().length < J.JUS_MIN ? 'Faltam ' + (J.JUS_MIN - jus.txt.trim().length) + ' caractere(s) para liberar o botão Confirmar novamente.' : '' }}</div>
      <div style="display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap">
        <button id="cfJusN" type="button" @click="fechar">Cancelar</button>
        <button id="cfJusS" type="button" :disabled="jus.txt.trim().length < J.JUS_MIN || jus.salvando" @click="confirmarJus">Confirmar novamente</button>
      </div>
    </div>
  </div>

  <div v-else-if="p" id="pop" class="pop" role="dialog" aria-label="Editar dia">
    <!-- um dia de uma pessoa -->
    <template v-if="p.tipo === 'dia' && dia">
      <div class="pcab"><div><b>{{ dia.e.nome }}</b><br><span class="note">{{ M.WDN[M.wd(p.n)] }} {{ M.br(dia.s) }} · escala prevista: {{ M.COD[dia.b] || dia.b }}</span></div><button class="lnk" @click="fechar">Fechar</button></div>
      <p style="margin:8px 0 0">Situação: <b>{{ M.COD[M.codVis(dia.e, p.n, dia.c)] || dia.c }}</b>{{ dia.aj && dia.aj.c ? (M.ehTroca(dia.aj) ? ` (troca de folga com ${M.br(dia.aj.par)})` : ' (ajuste manual)') : '' }}{{ dia.d && dia.d.de != null ? ' · compensa o repouso trabalhado em ' + M.brs(dia.d.de) : '' }}{{ dia.d && dia.d.folga != null ? ' · folga obrigatória em ' + M.brs(dia.d.folga) : '' }}</p>
      <p class="note" style="margin:12px 0 0">Mudar o dia desta pessoa:</p>
      <div class="codes">
        <button v-for="k in CODS" :key="k" :data-k="k" :title="M.COD[k]" :class="'c-' + k" @click="mudaDia(k)">{{ k }}</button>
        <template v-if="M.turCic(dia.e) && !M.turAsk(dia.e)">
          <button v-for="t in turnosDe(dia.e)" :key="t.k" type="button" :data-k="'T@' + t.k" class="c-T" :title="t.titulo" style="width:auto;padding:0 10px" @click="mudaDia('T@' + t.k)">{{ t.rotulo }}</button>
        </template>
      </div>
      <div v-if="M.temST(dia.e, p.n, dia.c)"><button id="pSt" type="button" title="O dia continua de trabalho, com o mesmo horário" @click="J.saveAj(dia.e.mat, dia.s, M.tiraST(dia.aj)); fechar()">Tirar o sobreaviso</button></div>
      <div v-if="dia.aj && dia.aj.c"><button id="pRm" @click="J.saveAj(dia.e.mat, dia.s, dia.aj.em ? { em: true } : null); fechar()">Voltar à escala</button></div>
      <div><button id="pLimpa" type="button" title="Deixa este dia em branco, sem escala lançada" @click="limparDia">{{ confLimpa ? 'Confirmar: deixar o dia em branco' : 'Limpar escala' }}</button></div>
      <p v-if="dia.alertas.length" class="note" style="margin:12px 0 0"><b>Alertas deste dia</b><br><template v-for="(a, i) in dia.alertas" :key="i">{{ a.txt }} ({{ a.cl }})<br></template></p>
    </template>

    <!-- um dia de uma equipe inteira -->
    <template v-else-if="p.tipo === 'grupo' && grupo">
      <div class="pcab"><div><b>{{ p.k }}</b><br><span class="note">{{ M.WDN[M.wd(p.n)] }} {{ M.br(grupo.s) }} · {{ grupo.M.length }} pessoa(s): {{ grupo.resumo }}</span></div><button class="lnk" @click="fechar">Fechar</button></div>
      <p class="note" style="margin:12px 0 0">Mudar o dia de toda a equipe:</p>
      <div class="codes">
        <button v-for="c in CODS" :key="c" :data-k="c" :title="M.COD[c]" :class="'c-' + c" @click="mudaGrupo(c)">{{ c }}</button>
        <template v-if="grupo.M.some(M.turCic) && !grupo.M.some(M.turAsk)">
          <button v-for="t in turnosDe(grupo.M.find(M.turCic))" :key="t.k" type="button" :data-k="'T@' + t.k" class="c-T" :title="t.titulo" style="width:auto;padding:0 10px" @click="mudaGrupo('T@' + t.k)">{{ t.rotulo }}</button>
        </template>
      </div>
      <p class="note" style="margin:8px 0 0"><b>ST</b> (sobreaviso trabalhado) marca só quem já trabalha no dia; folgas e férias ficam como estão.</p>
      <div><button id="pRm" @click="voltaGrupo">Voltar à escala (toda a equipe)</button></div>
      <div><button id="pLimpa" type="button" title="Deixa este dia em branco para toda a equipe" @click="limparGrupo">{{ confLimpa ? 'Confirmar: deixar o dia em branco (' + grupo.M.length + ' pessoa(s))' : 'Limpar escala' }}</button></div>
    </template>

    <!-- editar vários blocos (equipes) de uma vez -->
    <template v-else-if="p.tipo === 'blocos' && blocos">
      <div class="pcab"><div><b>Editar {{ p.chaves.length }} equipe(s) de uma vez</b><br><span class="note">{{ blocos.M.length }} pessoa(s) nas equipes selecionadas</span></div><button class="lnk" @click="fechar">Fechar</button></div>
      <div class="row" style="margin-top:8px">
        <label>De<input id="gdI" v-model="bl.de" type="date" :min="blocos.a" :max="blocos.b"></label>
        <label>Até<input id="gdF" v-model="bl.ate" type="date" :min="blocos.a" :max="blocos.b"></label>
      </div>
      <p class="note" style="margin:12px 0 0">Mudar os dias de todas as pessoas selecionadas para:</p>
      <div class="codes"><button v-for="c in CODS" :key="c" :data-k="c" :title="M.COD[c]" :class="'c-' + c" @click="aplicaBlocos(c)">{{ c }}</button></div>
      <p class="note" style="margin:8px 0 0"><b>ST</b> (sobreaviso trabalhado) marca só quem já trabalha no dia; folgas e férias ficam como estão.</p>
      <div><button id="pRm" @click="aplicaBlocos(null)">Voltar à escala (todos)</button> <span id="gdM" class="note">{{ bl.msg }}</span></div>
      <div><button id="pLimpa" type="button" title="Deixa em branco os dias do período para todas as pessoas selecionadas" @click="limparBlocos">{{ confLimpa ? 'Confirmar: deixar o período em branco (' + blocos.M.length + ' pessoa(s))' : 'Limpar escala do período' }}</button></div>
    </template>

    <!-- pessoa(s): Definir folga, horário e regime -->
    <template v-else-if="p.tipo === 'emp' && emp">
      <div class="pcab">
        <div><b>{{ emp.um ? emp.e.nome : emp.L.length + ' pessoas selecionadas' }}</b><br><span class="note">{{ emp.um ? emp.e.mat + ' · ' + (emp.e.ciclo || '') : emp.L.slice(0, 4).map(x => x.nome.split(' ')[0]).join(', ') + (emp.L.length > 4 ? '…' : '') }}</span></div>
        <button id="pX" class="lnk" @click="fechar">Fechar</button>
      </div>
      <p class="note" style="margin:10px 0">Quem não bate ponto sai da grade e vai para a tabela Definir folga, com no mínimo 2 folgas por semana.</p>
      <div><button id="pFora" class="pri" @click="foraEmp">Definir folga</button> <span id="pFm" class="note" /></div>
      <hr style="margin:12px 0;border:0;border-top:1px solid var(--line)">
      <b>Horário (quadro de horários)</b>
      <p class="note" style="margin:4px 0 8px">{{ emp.nota }}</p>
      <label>Horário
        <select id="pHq" v-model="ef.hq">
          <option value="">sugerido</option>
          <option v-for="q in M.HQL()" :key="q.id" :value="q.id">{{ q.nome }}</option>
          <option value="-">do tipo de equipe</option>
        </select>
      </label>
      <div style="margin-top:8px"><button id="pHqOk" class="pri" @click="aplicaHq">Aplicar horário</button> <span id="pHqM" class="note" /></div>
      <hr style="margin:12px 0;border:0;border-top:1px solid var(--line)">
      <template v-if="emp.V.length">
        <b>Turno do 12x36</b>
        <p class="note" style="margin:4px 0 8px">Vale para todos os dias de trabalho {{ emp.um ? 'desta pessoa' : 'das ' + emp.V.length + ' pessoa(s) em 12x36 desta seleção' }}. Para trocar um dia só, clique no dia e escolha o turno.</p>
        <div class="codes" role="group" aria-label="Turno do 12x36" style="display:flex;flex-wrap:wrap;gap:8px">
          <button v-for="t in emp.turnos" :key="t.k" type="button" :data-tv="t.k" class="btn-turno" :class="{ 'turno-atual': emp.tu === t.k }" :aria-pressed="emp.tu === t.k" @click="aplicaTurno(t.k)">{{ t.nome }}<br>{{ t.h }}</button>
        </div>
        <p class="note" style="margin:6px 0 0">{{ emp.tu === undefined ? 'As pessoas selecionadas estão em turnos diferentes.' : emp.tu ? 'Turno atual: ' + (emp.tu === 'A' ? 'Dia' : 'Noite') + '.' : 'Turno ainda não definido: o sistema considera ' + emp.turnos[0].h + '.' }} <button v-if="emp.tu !== ''" type="button" class="lnk" @click="aplicaTurno('')">Tirar o turno</button></p>
        <hr style="margin:12px 0;border:0;border-top:1px solid var(--line)">
      </template>
      <b>{{ emp.um ? 'Regime desta pessoa' : 'Regime das selecionadas' }}</b>
      <p class="note" style="margin:4px 0 8px">Troca o ciclo só dela (ex.: 12x36) e o dia em que ele começa. O dia de início é um dia em que ela trabalha.</p>
      <label>Ciclo
        <select id="pRgC" v-model="ef.c" @change="aoCiclo">
          <option value="">do tipo de equipe</option>
          <option v-for="c in X.S.cic" :key="c.id" :value="c.id">{{ c.id }} · {{ c.nome || '' }}</option>
        </select>
      </label>
      <label>Começa a trabalhar em<input id="pRgI" v-model="ef.ini" type="date"></label>
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px">
        <label>Entrada<input id="pRh1" v-model="ef.h1" type="time"></label>
        <label>Saída int.<input id="pRh2" v-model="ef.h2" type="time"></label>
        <label>Volta int.<input id="pRh3" v-model="ef.h3" type="time"></label>
        <label>Saída<input id="pRh4" v-model="ef.h4" type="time"></label>
      </div>
      <div style="margin-top:8px"><button id="pRgOk" class="pri" @click="aplicaRg">Aplicar regime</button> <span id="pRgM" class="note">{{ ef.msg }}</span></div>
    </template>

    <!-- inconformidades de uma pessoa ou de uma equipe -->
    <template v-else-if="p.tipo === 'sit' && sit">
      <div class="pcab"><div><b>{{ p.titulo }}</b><br><span class="note">{{ sit.nv ? sit.nv + (sit.nv > 1 ? ' violações' : ' violação') : '' }}{{ sit.nv && sit.na ? ' · ' : '' }}{{ sit.na ? sit.na + (sit.na > 1 ? ' atenções' : ' atenção') : '' }}</span></div><button id="pX" class="lnk" type="button" @click="fechar">Fechar</button></div>
      <div style="max-height:60vh;overflow:auto;margin-top:8px">
        <div v-for="(x, i) in sit.A.slice(0, 60)" :key="i" style="border-top:1px solid var(--line);padding:10px 0">
          <span class="pill" :class="x.sev">{{ x.sev === 'v' ? 'Violação' : 'Atenção' }}</span> <b>{{ p.grupo ? x.o.e.nome + ' · ' : '' }}{{ x.quando }}</b>
          <p style="margin:6px 0 0"><b>O que o painel viu</b><br>{{ x.txt }}</p>
          <p style="margin:6px 0 0"><b>Regra</b><span v-if="x.cl" class="note"> ({{ x.cl }})</span><br>{{ regraDe(x)[1] }}</p>
          <p style="margin:6px 0 0"><b>Como corrigir</b><br>{{ regraDe(x)[2] }}</p>
          <div v-if="x.dia != null" style="margin-top:6px"><button type="button" @click="J.abrirPop({ tipo: 'dia', mat: x.o.e.mat, n: x.dia })">Abrir o dia</button></div>
        </div>
        <p v-if="sit.A.length > 60" class="note">Mostrando 60 de {{ sit.A.length }}.</p>
      </div>
    </template>

    <!-- um alerta da lista: regra e como corrigir -->
    <template v-else-if="p.tipo === 'alerta'">
      <div class="pcab">
        <div><span class="pill" :class="p.x.sev">{{ p.x.sev === 'v' ? 'Violação' : p.x.sev === 'a' ? 'Atenção' : 'Info' }}</span><br><b>{{ p.x.o.e.nome }}</b><br><span class="note">{{ p.x.o.e.equipe }} · {{ p.x.quando }}</span></div>
        <button id="pX" class="lnk" type="button" @click="fechar">Fechar</button>
      </div>
      <p style="margin:10px 0 0"><b>O que o painel viu</b><br>{{ p.x.txt }}</p>
      <p style="margin:10px 0 0"><b>Regra</b><span v-if="p.x.cl" class="note"> ({{ p.x.cl }})</span><br>{{ regraDe(p.x)[1] }}</p>
      <p style="margin:10px 0 0"><b>Como corrigir</b><br>{{ regraDe(p.x)[2] }}</p>
      <div v-if="p.x.dia != null" style="margin-top:10px"><button id="pDia" type="button" @click="J.abrirPop({ tipo: 'dia', mat: p.x.o.e.mat, n: p.x.dia })">Abrir o dia</button></div>
    </template>

    <!-- qual horário do quadro (folguista) -->
    <template v-else-if="p.tipo === 'horario'">
      <div class="pcab"><div><b>Qual horário? (opcional)</b><br><span class="note">{{ p.titulo }}</span></div><button id="pX" class="lnk" @click="fechar">Fechar</button></div>
      <div style="margin-top:12px;display:grid"><button type="button" data-hq="-" class="btn-esc" @click="p.ok('-')">Não exibir horário<br><span class="note" style="font-weight:400">O dia fica só com T e vale o horário do cadastro da pessoa</span></button></div>
      <div style="margin-top:12px;display:grid;gap:6px;max-height:50vh;overflow:auto">
        <button v-for="b in opcoesHorario" :key="b[0]" type="button" :data-hq="b[0]" class="c-T btn-esc" @click="p.ok(b[0])">{{ b[1] }}<br><span class="note">{{ b[2] }}</span></button>
      </div>
      <div v-if="p.volta"><button id="pVolta" @click="p.volta">Voltar</button></div>
    </template>

    <!-- qual turno (plantão 16h, vigia 12x36) -->
    <template v-else-if="p.tipo === 'turno'">
      <div class="pcab"><div><b>Qual turno?</b><br><span class="note">{{ p.titulo }}</span></div><button id="pX" class="lnk" @click="fechar">Fechar</button></div>
      <div class="codes" style="margin-top:12px;display:flex;flex-wrap:wrap;gap:8px">
        <button type="button" data-tu="A" class="c-T btn-turno" @click="p.ok('A')">{{ turnoRot.vg ? 'Dia' : 'Manhã' }}<br>{{ turnoRot.A }}</button>
        <button type="button" data-tu="B" class="c-T btn-turno" @click="p.ok('B')">{{ turnoRot.vg ? 'Noite' : 'Tarde' }}<br>{{ turnoRot.B }}</button>
      </div>
      <div v-if="p.volta"><button id="pVolta" @click="p.volta">Voltar</button></div>
    </template>
  </div>
</template>

<script setup>
import { computed, inject, nextTick, reactive, ref, watch } from 'vue'

const J = inject('jornada')
const { M, X } = J
const CODS = ['T', 'ST', 'F', 'SA', 'FC', 'FB', 'FE', 'FER', 'AF', 'FJ', 'FI']

const p = computed(() => J.popup.value)
const fechar = () => J.fecharPop()
const regraDe = x => M.REGRAS.find(r => r[0].test && r[0].test(x.txt)) || [null, x.cl ? 'Base legal: ' + x.cl + '.' : 'Sem regra cadastrada para este alerta.', 'Confira o dia e a escala da pessoa.']
const turnosDe = e => {
  const h = M.turHs(e)
  return ['A', 'B'].filter(k => h[k]).map(k => ({
    k,
    rotulo: (k === 'A' ? 'Manhã' : 'Tarde') + ' ' + h[k][0].slice(0, 2) + '–' + h[k][h[k].length - 1].slice(0, 2),
    titulo: 'Trabalho no turno da ' + (k === 'A' ? 'manhã' : 'tarde') + ' (' + h[k][0] + '–' + h[k][h[k].length - 1] + ')'
  }))
}

// limpar escala: o primeiro clique pede confirmação, o segundo executa
const confLimpa = ref(false)
watch(p, () => { confLimpa.value = false })
const pedeConfirmar = () => {
  if (confLimpa.value) return true
  confLimpa.value = true
  return false
}

// ---- dia de uma pessoa ----
const dia = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  if (!p.value || p.value.tipo !== 'dia') return null
  const e = M.empOf(p.value.mat)
  if (!e) return null
  const n = p.value.n
  const o = J.EV.value.find(x => x.e.mat === p.value.mat)
  const d = o && o.D[n]
  const s = M.ds(n)
  const b = M.base(e, n)
  return { e, o, d, s, b, c: d ? d.c : b, aj: X.S.aj[p.value.mat]?.[s], alertas: o ? o.al.filter(a => a.dia === n) : [] }
})
function mudaDia(k) {
  const { e, s, aj } = dia.value
  const n = p.value.n
  const volta = () => J.abrirPop({ tipo: 'dia', mat: e.mat, n })
  const nome = e.nome + ' · ' + M.WDN[M.wd(n)] + ' ' + M.br(s)
  const pede = M.perguntaT(e, n, k)
  if (pede && M.horAsk(e)) {
    J.abrirPop({ tipo: 'horario', titulo: nome, volta, ok: hq => { J.saveAj(e.mat, s, M.ajVal(e, n, k + '#' + hq, aj)); fechar() } })
    return
  }
  if (pede && M.turAsk(e)) {
    J.abrirPop({ tipo: 'turno', titulo: nome, lista: [e], volta, ok: tu => { J.saveAj(e.mat, s, M.ajVal(e, n, k + '@' + tu, aj)); fechar() } })
    return
  }
  J.saveAj(e.mat, s, M.ajVal(e, n, k, aj))
  fechar()
}

function limparDia() {
  if (!pedeConfirmar()) return
  const { e, s, aj } = dia.value
  J.saveAj(e.mat, s, M.ajVal(e, p.value.n, 'BR', aj))
  fechar()
}

// ---- dia de uma equipe ----
const grupo = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  if (!p.value || p.value.tipo !== 'grupo') return null
  const Mem = J.EV.value.filter(o => M.gk(o.e) === p.value.k).map(o => o.e)
  if (!Mem.length) return null
  const s = M.ds(p.value.n)
  const cnt = new Map()
  for (const e of Mem) {
    const c = M.codVis(e, p.value.n, M.previsto(e, p.value.n))
    cnt.set(c, (cnt.get(c) || 0) + 1)
  }
  return { M: Mem, s, resumo: [...cnt].map(([c, q]) => q + ' ' + (M.COD[c] || c)).join(', ') }
})
function mudaGrupo(c) {
  const { M: Mem, s } = grupo.value
  const { k, n } = p.value
  const volta = () => J.abrirPop({ tipo: 'grupo', k, n })
  const rotulo = k + ' · ' + M.WDN[M.wd(n)] + ' ' + M.br(s) + ' · ' + Mem.length + ' pessoa(s)'
  if (c === 'ST') {
    J.ajLote(Mem.filter(e => !M.perguntaT(e, n, c)).map(e => e.mat), s, m => M.ajVal(M.empOf(m), n, c, X.S.aj[m]?.[s]))
    fechar()
    return
  }
  if (c === 'T' && Mem.some(M.horAsk)) {
    J.abrirPop({
      tipo: 'horario',
      titulo: rotulo + (Mem.some(e => !M.horAsk(e)) ? ' · só os folguistas recebem o horário escolhido' : ''),
      volta,
      ok: hq => {
        J.ajLote(Mem.map(e => e.mat), s, m => {
          const e = M.empOf(m)
          return M.ajVal(e, n, M.horAsk(e) ? 'T#' + hq : 'T', X.S.aj[m]?.[s])
        })
        fechar()
      }
    })
    return
  }
  if (c === 'T' && Mem.some(M.turAsk)) {
    J.abrirPop({
      tipo: 'turno',
      titulo: rotulo,
      lista: Mem,
      volta,
      ok: tu => {
        J.ajLote(Mem.map(e => e.mat), s, m => {
          const e = M.empOf(m)
          return M.ajVal(e, n, M.turAsk(e) ? 'T@' + tu : 'T', X.S.aj[m]?.[s])
        })
        fechar()
      }
    })
    return
  }
  J.ajLote(Mem.map(e => e.mat), s, m => M.ajVal(M.empOf(m), n, c, X.S.aj[m]?.[s]))
  fechar()
}
function limparGrupo() {
  if (!pedeConfirmar()) return
  const { M: Mem, s } = grupo.value
  J.ajLote(Mem.map(e => e.mat), s, m => M.ajVal(M.empOf(m), p.value.n, 'BR', X.S.aj[m]?.[s]))
  fechar()
}
function voltaGrupo() {
  const { M: Mem, s } = grupo.value
  J.ajLote(Mem.map(e => e.mat), s, m => {
    const a = X.S.aj[m]?.[s]
    return a && a.em ? { em: true } : null
  })
  fechar()
}

// ---- várias equipes ----
const bl = reactive({ de: '', ate: '', msg: '' })
const blocos = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  if (!p.value || p.value.tipo !== 'blocos') return null
  const Mem = J.EV.value.filter(o => p.value.chaves.includes(M.gk(o.e))).map(o => o.e)
  if (!Mem.length) return null
  const R = M.rng(X.mes)
  return { M: Mem, a: M.ds(R.ma), b: M.ds(R.mb) }
})
watch(
  () => p.value && p.value.tipo === 'blocos',
  on => {
    if (!on || !blocos.value) return
    const { a, b } = blocos.value
    const d0 = M.HOJE >= a && M.HOJE <= b ? M.HOJE : a
    bl.de = d0
    bl.ate = d0
    bl.msg = ''
  },
  { immediate: true }
)
function aplicaBlocos(c) {
  const { M: Mem, a, b } = blocos.value
  const i = bl.de
  const f = bl.ate
  if (!i || !f || f < i || i < a || f > b) {
    bl.msg = 'Informe um período dentro do mês de apuração (' + M.br(a) + ' a ' + M.br(b) + ').'
    return
  }
  if (M.dn(f) - M.dn(i) > 59) {
    bl.msg = 'Período de mais de 60 dias: faça em partes.'
    return
  }
  J.ajBlocos(Mem, i, f, c)
  fechar()
}

function limparBlocos() {
  if (!pedeConfirmar()) return
  aplicaBlocos('BR')
}

// ---- pessoa(s): folga, horário e regime ----
const ef = reactive({ hq: '', c: '', ini: '', h1: '', h2: '', h3: '', h4: '', msg: '' })
const emp = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  if (!p.value || p.value.tipo !== 'emp') return null
  const L = p.value.mats.map(m => X.S.emps.find(x => x.mat === m)).filter(Boolean)
  if (!L.length) return null
  const um = L.length === 1
  let nota = 'Aplica o mesmo horário a todas as selecionadas. "sugerido" volta cada uma ao horário sugerido pelo setor e pela função.'
  if (um) {
    const c = X.CAD && X.CAD.get(M.chp(L[0].mat))
    const g = c && M.HQL().find(x => x.id === M.hqSug(c))
    nota = g ? 'Sugerido pelo setor e pela função: ' + g.nome + '.' : 'Sem sugestão: vale o horário do tipo de equipe.'
  }
  const V = L.filter(e => M.cicOf(e)?.reg12)
  const tus = [...new Set(V.map(e => e.tu || ''))]
  const q = M.HQL().find(x => x.k === 'r' && x.tu)
  const h = q ? q.h : ['07:00', '19:00', '19:00', '07:00']
  const turnos = [{ k: 'A', nome: 'Dia', h: h[0] + ' – ' + h[1] }, { k: 'B', nome: 'Noite', h: h[2] + ' – ' + h[3] }]
  return { L, e: L[0], um, nota, V, tu: tus.length === 1 ? tus[0] : undefined, turnos }
})
watch(
  () => (p.value && p.value.tipo === 'emp' ? p.value.mats.join() : null),
  k => {
    if (k == null || !emp.value) return
    const { L, e } = emp.value
    const mesmo = f => {
      const v = L.map(f)
      return v.every(x => x === v[0]) ? v[0] : undefined
    }
    const igual = h => L.every(x => x[h] === e[h])
    const hq0 = mesmo(x => (X.S.tp['hq|' + M.chp(x.mat)] || {}).q)
    const rg0 = mesmo(x => JSON.stringify(X.S.tp['rg|' + M.chp(x.mat)] || {}))
    const rgo = rg0 === undefined ? {} : JSON.parse(rg0)
    Object.assign(ef, { hq: hq0 || '', c: rgo.c || '', ini: rgo.ini || '', h1: igual('h1') ? e.h1 || '' : '', h2: igual('h2') ? e.h2 || '' : '', h3: igual('h3') ? e.h3 || '' : '', h4: igual('h4') ? e.h4 || '' : '', msg: '' })
  },
  { immediate: true }
)
function aoCiclo() {
  const c = X.S.cic.find(x => x.id === ef.c)
  if (c && c.reg12) Object.assign(ef, { h1: '07:00', h2: '12:00', h3: '13:00', h4: '20:00' })
}
function foraEmp() {
  const mats = emp.value.L.map(x => x.mat)
  fechar()
  J.setFora(mats, true, 'Definir folga')
}
async function aplicaHq() {
  await J.hqGravaV(emp.value.L, ef.hq)
  fechar()
}
async function aplicaTurno(tu) {
  await J.turGravaV(emp.value.V, tu)
}
async function aplicaRg() {
  if (ef.c && !ef.ini) {
    ef.msg = 'Escolha o dia em que começa a trabalhar.'
    return
  }
  await J.rgGravaV(emp.value.L, ef.c ? { c: ef.c, ini: ef.ini, h1: ef.h1, h2: ef.h2, h3: ef.h3, h4: ef.h4 } : null)
  fechar()
}

// ---- inconformidades ----
const sit = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  if (!p.value || p.value.tipo !== 'sit') return null
  const A = p.value.lista
    .flatMap(o => o.al.filter(x => x.sev !== 'i').map(x => ({ ...x, o })))
    .sort((a, b) => ({ v: 0, a: 1 })[a.sev] - ({ v: 0, a: 1 })[b.sev] || (a.dia ?? 0) - (b.dia ?? 0))
  if (!A.length) return null
  const nv = A.filter(x => x.sev === 'v').length
  return { A, nv, na: A.length - nv }
})

// ---- escolha de horário e de turno ----
const opcoesHorario = computed(() => {
  if (!p.value || p.value.tipo !== 'horario') return []
  const f = (a, b) => a + ' – ' + b
  const B = []
  const pri = ['gstc_16h', 'gstc_8h', 'gstc_8h_t', 'campo']
  const ord = q => (i => (i < 0 ? 9 : i))(pri.indexOf(q.id))
  for (const q of [...M.HQL()].sort((a, b) => ord(a) - ord(b))) {
    if (q.tu) {
      B.push([q.id + '@A', M.hqNome(q, 'A'), f(q.h[0], q.h[1])])
      B.push([q.id + '@B', M.hqNome(q, 'B'), f(q.h[2], q.h[3])])
    } else B.push([q.id, q.nome, f(q.h[0], q.h[3])])
  }
  return B
})
const turnoRot = computed(() => {
  if (!p.value || p.value.tipo !== 'turno') return {}
  const L = p.value.lista
  const h = M.turHs(L.find(M.turAsk) || L[0])
  const f = t => (t ? t[0] + ' – ' + t[t.length - 1] : '')
  return { A: f(h.A), B: f(h.B), vg: !L.some(M.turObrig) }
})

// ---- justificativa ----
const areaJus = ref(null)
const jus = reactive({ txt: '', r: {}, alt: null, salvando: false })
watch(
  () => (p.value && p.value.tipo === 'justificar' ? p.value.k : null),
  async k => {
    if (!k) return
    const r = X.S.tp[M.cfKey(k)] || {}
    jus.r = r
    jus.alt = M.cfDiff(k, r.snap, r.des)
    jus.txt = ''
    jus.salvando = false
    await nextTick()
    areaJus.value?.focus()
  },
  { immediate: true }
)
async function confirmarJus() {
  jus.salvando = true
  const ok = await J.reconfirmar(p.value.k, jus.txt)
  jus.salvando = false
  if (ok) fechar()
}
</script>

<style scoped>
.pcab {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}
.jus-fundo {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  z-index: 6000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
}
.jus-caixa {
  background: var(--bg);
  color: var(--ink);
  border: 1px solid var(--line);
  border-radius: 12px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
  padding: 18px;
  width: min(640px, 100%);
  max-height: 92vh;
  overflow: auto;
}
.btn-esc {
  width: auto !important;
  height: auto !important;
  min-height: 44px !important;
  padding: 6px 14px !important;
  text-align: left;
  line-height: 1.3 !important;
  white-space: normal;
}
.btn-turno {
  width: auto !important;
  min-width: 150px !important;
  height: auto !important;
  min-height: 52px !important;
  padding: 6px 16px !important;
  line-height: 1.35 !important;
  white-space: nowrap;
  overflow: visible;
}
.turno-atual {
  background: var(--q-primary) !important;
  border-color: var(--q-primary) !important;
  color: #fff !important;
}
</style>
