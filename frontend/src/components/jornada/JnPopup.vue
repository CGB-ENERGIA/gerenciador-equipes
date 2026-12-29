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
      <div id="cfJusM" class="note" style="margin:4px 0 10px">{{ jus.txt.trim() ? '' : 'Escreva a justificativa para liberar o botão Confirmar novamente.' }}</div>
      <div style="display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap">
        <button id="cfJusN" type="button" @click="fechar">Cancelar</button>
        <button id="cfJusS" type="button" :disabled="!jus.txt.trim() || jus.salvando" @click="confirmarJus">Confirmar novamente</button>
      </div>
    </div>
  </div>

  <!-- a janela de uma pessoa é o EscalaPessoa -->
  <div v-else-if="p && p.tipo !== 'pessoa'" id="pop" class="pop" role="dialog" aria-label="Editar escala">
    <!-- um dia de uma equipe inteira -->
    <template v-if="p.tipo === 'grupo' && grupo">
      <div class="pcab"><div><b>{{ p.k }}</b><br><span class="note">{{ M.WDN[M.wd(p.n)] }} {{ M.br(grupo.s) }} · {{ grupo.M.length }} pessoa(s): {{ grupo.resumo }}</span></div><button class="lnk" @click="fechar">Fechar</button></div>
      <p class="note" style="margin:12px 0 0">Mudar o dia de toda a equipe:</p>
      <div class="codes">
        <button v-for="c in CODS" :key="c" :data-k="c" :title="M.COD[c]" :class="'c-' + c" @click="mudaGrupo(c)">{{ c }}</button>
        <template v-if="grupo.M.some(M.turCic) && !grupo.M.some(M.turAsk)">
          <button v-for="t in turnosDe(M, grupo.M.find(M.turCic))" :key="t.k" type="button" :data-k="'T@' + t.k" class="c-T" :title="t.titulo" style="width:auto;padding:0 10px" @click="mudaGrupo('T@' + t.k)">{{ t.rotulo }}</button>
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

    <!-- pessoa(s): dias de trabalho e horário -->
    <JnPessoa v-else-if="p.tipo === 'emp'" :key="p.mats.join()" :mats="p.mats" />

    <!-- inconformidades de uma pessoa ou de uma equipe -->
    <template v-else-if="p.tipo === 'sit' && sit">
      <div class="pcab"><div><b>{{ p.titulo }}</b><br><span class="note">{{ sit.nv ? sit.nv + (sit.nv > 1 ? ' violações' : ' violação') : '' }}{{ sit.nv && sit.na ? ' · ' : '' }}{{ sit.na ? sit.na + (sit.na > 1 ? ' atenções' : ' atenção') : '' }}</span></div><button id="pX" class="lnk" type="button" @click="fechar">Fechar</button></div>
      <div style="max-height:60vh;overflow:auto;margin-top:8px">
        <div v-for="(x, i) in sit.A.slice(0, 60)" :key="i" style="border-top:1px solid var(--line);padding:10px 0">
          <span class="pill" :class="x.sev">{{ x.sev === 'v' ? 'Violação' : 'Atenção' }}</span> <b>{{ p.grupo ? x.o.e.nome + ' · ' : '' }}{{ x.quando }}</b>
          <p style="margin:6px 0 0"><b>O que o painel viu</b><br>{{ x.txt }}</p>
          <p style="margin:6px 0 0"><b>Regra</b><span v-if="x.cl" class="note"> ({{ x.cl }})</span><br>{{ regraDe(M, x)[1] }}</p>
          <p style="margin:6px 0 0"><b>Como corrigir</b><br>{{ regraDe(M, x)[2] }}</p>
          <div v-if="x.dia != null" style="margin-top:6px"><button type="button" @click="J.abrirPop({ tipo: 'pessoa', mat: x.o.e.mat, n: x.dia })">Abrir o dia</button></div>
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
      <p style="margin:10px 0 0"><b>Regra</b><span v-if="p.x.cl" class="note"> ({{ p.x.cl }})</span><br>{{ regraDe(M, p.x)[1] }}</p>
      <p style="margin:10px 0 0"><b>Como corrigir</b><br>{{ regraDe(M, p.x)[2] }}</p>
      <div v-if="p.x.dia != null" style="margin-top:10px"><button id="pDia" type="button" @click="J.abrirPop({ tipo: 'pessoa', mat: p.x.o.e.mat, n: p.x.dia })">Abrir o dia</button></div>
    </template>

    <!-- qual horário do quadro (folguista) -->
    <template v-else-if="p.tipo === 'horario'">
      <div class="pcab"><div><b>Qual horário? (opcional)</b><br><span class="note">{{ p.titulo }}</span></div><button id="pX" class="lnk" @click="fechar">Fechar</button></div>
      <div style="margin-top:12px;display:grid"><button type="button" data-hq="-" class="btn-esc" @click="p.ok('-')">Não exibir horário<br><span class="note" style="font-weight:400">O dia fica só com T e vale o horário do cadastro da pessoa</span></button></div>
      <div style="margin-top:12px;display:grid;gap:6px;max-height:50vh;overflow:auto">
        <button v-for="b in horarios" :key="b[0]" type="button" :data-hq="b[0]" class="c-T btn-esc" @click="p.ok(b[0])">{{ b[1] }}<br><span class="note">{{ b[2] }}</span></button>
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
import JnPessoa from './JnPessoa.vue'
import { CODS, opcoesHorario, regraDe, turnosDaLista, turnosDe } from '../../utils/jornada/semanas.js'

const J = inject('jornada')
const { M, X } = J

const p = computed(() => J.popup.value)
const fechar = () => J.fecharPop()
// limpar escala: o primeiro clique pede confirmação, o segundo executa
const confLimpa = ref(false)
watch(p, () => { confLimpa.value = false })
const pedeConfirmar = () => {
  if (confLimpa.value) return true
  confLimpa.value = true
  return false
}

// ---- dia de uma equipe ----
const grupo = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  if (!p.value || p.value.tipo !== 'grupo') return null
  const Mem = J.VIS.value.filter(o => M.gk(o.e) === p.value.k).map(o => o.e)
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
  const Mem = J.VIS.value.filter(o => p.value.chaves.includes(M.gk(o.e))).map(o => o.e)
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
const horarios = computed(() => (p.value?.tipo === 'horario' ? opcoesHorario(M) : []))
const turnoRot = computed(() => (p.value?.tipo === 'turno' ? turnosDaLista(M, p.value.lista) : {}))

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
</style>
