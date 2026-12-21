<template>
  <section id="v-tipos" class="sec">
    <details id="dHq" open style="margin-bottom: 16px">
      <summary>Horários das jornadas</summary>
      <p class="note">
        Um horário por linha: entrada, saída para o intervalo, retorno e saída. Se na sexta a saída for mais cedo, preencha
        <b>Sexta sai</b>. <b>Dias</b>: Seg a sex (sábado e domingo de folga), Conforme o ciclo (plantão: o ciclo da equipe decide
        os dias de trabalho e de folga) ou 12x36. <b>Formato</b>: dois períodos (com intervalo) ou dois turnos (1º e 2º turno). O
        horário sai no PDF e no Excel e vale no cálculo das horas.<br />Os administrativos recebem o horário pelo
        <b>setor</b> e pela <b>função</b> (a regra mais específica vence: setor + função, depois só função, depois só setor;
        separe por vírgula; na função basta um trecho do nome, ex.: MECANIC). Quem não se encaixa fica com o horário marcado como
        <b>Padrão</b>. As outras equipes usam o horário escolhido no tipo de equipe, logo abaixo. Para uma pessoa só, clique no
        nome dela na Escala do mês.
      </p>
      <div class="scroll">
        <table id="hqList" style="min-width: 1300px; white-space: nowrap">
          <thead>
            <tr>
              <th>Nome</th><th>Dias</th><th>Formato</th><th>Horário de trabalho</th>
              <th title="Preencha só se na sexta a saída for mais cedo">Sexta sai</th>
              <th>Carga</th><th>Setores</th><th>Funções (trecho)</th>
              <th title="Horário de quem não se encaixa em nenhum setor ou função">Padrão</th>
              <th class="n">Pessoas</th><th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(q, i) in horarios" :key="q.id">
              <td><input :value="q.nome" style="width: 260px" @change="hq(i, 'nome', $event.target.value)" /></td>
              <td>
                <select :value="q.k" @change="hq(i, 'k', $event.target.value)">
                  <option value="s">Seg a sex</option>
                  <option value="c">Conforme o ciclo</option>
                  <option value="r">12x36</option>
                </select>
              </td>
              <td>
                <select :value="q.tu ? '1' : ''" :disabled="q.k === 'r'" @change="hq(i, 'tu', $event.target.value)">
                  <option value="">Dois períodos</option>
                  <option value="1">Dois turnos</option>
                </select>
              </td>
              <td class="hqt2">
                <template v-if="q.tu">
                  1º <input type="time" :value="q.h[0]" @change="hq(i, 'h0', $event.target.value)" />–<input type="time" :value="q.h[1]" @change="hq(i, 'h1', $event.target.value)" />
                  &nbsp; 2º <input type="time" :value="q.h[2]" @change="hq(i, 'h2', $event.target.value)" />–<input type="time" :value="q.h[3]" @change="hq(i, 'h3', $event.target.value)" />
                </template>
                <template v-else>
                  <input type="time" :value="q.h[0]" @change="hq(i, 'h0', $event.target.value)" />–<input type="time" :value="q.h[1]" @change="hq(i, 'h1', $event.target.value)" />
                  / <input type="time" :value="q.h[2]" @change="hq(i, 'h2', $event.target.value)" />–<input type="time" :value="q.h[3]" @change="hq(i, 'h3', $event.target.value)" />
                </template>
              </td>
              <td class="hqt2">
                <input v-if="q.k === 's' && !q.tu" type="time" :value="q.sx || ''" @change="hq(i, 'sx', $event.target.value)" />
                <span v-else class="note">–</span>
              </td>
              <td><small>{{ M.hqCarga(q) }}</small></td>
              <td><input :value="q.set || ''" placeholder="ex.: FROTA" style="width: 110px" @change="hq(i, 'set', $event.target.value)" /></td>
              <td><input :value="q.fun || ''" placeholder="ex.: MECANIC" style="width: 150px" @change="hq(i, 'fun', $event.target.value)" /></td>
              <td style="text-align: center"><input type="radio" name="hqPad" :checked="!!q.pad" @change="hq(i, 'pad', '1')" /></td>
              <td class="n">{{ pessoasHq[q.id] || 0 }}</td>
              <td><button class="lnk" type="button" @click="excluirHq(i)">Excluir</button></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div style="margin-top: 10px; display: flex; gap: 8px; flex-wrap: wrap; align-items: center">
        <button id="hqAdd" class="pri" type="button" @click="novoHq">Novo horário</button><span id="hqMsg" class="note">{{ hqMsg }}</span>
      </div>
    </details>

    <details id="dTipos" open style="margin-bottom: 16px">
      <summary>Tipos de equipe: ciclo e horário</summary>
      <p class="note">
        Para cada tipo de equipe: a escala de folga (ciclo), quantas pessoas a equipe deve ter e o horário (do quadro acima).
        Depois, na aba seguinte, escolha em que dia cada equipe começa a contar o ciclo.
      </p>
      <div class="scroll">
        <table id="tpTab" style="min-width: 820px; white-space: nowrap">
          <thead>
            <tr>
              <th>Tipo de equipe</th><th class="n">No cadastro</th><th class="n">Na escala</th>
              <th class="n" title="Pessoas que a equipe deve ter; menos que isso gera alerta de equipe incompleta">Pessoas por equipe</th>
              <th>Escala de folga (ciclo)</th><th>Horário (quadro)</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in tipos" :key="t.t">
              <td>{{ t.t.toUpperCase() }}<span v-if="t.f.pad" class="note"> (padrão)</span></td>
              <td class="n">{{ t.n }}</td>
              <td class="n">{{ t.a }}</td>
              <td class="n"><input type="number" min="0" max="30" :value="t.tam || ''" placeholder="–" style="width: 64px" @change="tp(t.t, 'n', $event.target.value)" /></td>
              <td>
                <select :value="t.f.ciclo" style="width: 118px" :title="t.cicloNome" @change="tp(t.t, 'ciclo', $event.target.value)">
                  <option v-for="c in X.S.cic" :key="c.id" :value="c.id" :title="c.nome">{{ c.id }}</option>
                </select>
              </td>
              <td>
                <select :value="t.hq" style="width: 330px" @change="tp(t.t, 'hq', $event.target.value)">
                  <option v-if="t.adm" value="">pelo setor e pela função</option>
                  <option v-for="q in horarios" :key="q.id" :value="q.id">{{ q.nome }}</option>
                </select>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p id="tpLeg" class="note">
        <b>Legenda dos ciclos:</b>
        <template v-for="(c, i) in X.S.cic" :key="c.id"><template v-if="i"> · </template><b>{{ c.id }}</b> = {{ c.nome }}</template>.<br />
        <b>Siglas:</b> SD = sábado e domingo de repouso · SEG = domingo e segunda de repouso · DS = descanso · SS = cobre o domingo
        · ROD = domingo livre em rodízio (1 vez a cada 4 semanas) · QZ = domingo livre quinzenal · 5x2, 4x2, 2x1 = dias de
        trabalho x dias de folga · PL16 / PL8 = plantão de 16h / de 8h · 6S = ciclo de 6 semanas.
      </p>
    </details>

    <div class="two">
      <div>
        <h2>Regimes de escala (ciclos)</h2>
        <p class="note">
          Clique nos dias para alternar trabalho (T), repouso (F) e, nos plantões, os turnos A e B. O dia 1 de todo ciclo é a
          segunda 14/12/2026. O dia inicial do empregado escolhe onde ele entra no ciclo: num ciclo de 28 dias, 1, 8, 15 e 22
          escalonam as semanas; no plantão 4x2, 1, 3 e 5 formam as três duplas.
        </p>
        <div style="display: flex; gap: 8px; margin-top: 10px; flex-wrap: wrap">
          <input id="cNovo" v-model="cNovo" placeholder="Código do novo ciclo" />
          <input id="cTam" v-model.number="cTam" type="number" min="2" max="56" style="width: 6em" aria-label="Dias no ciclo" />
          <button id="cAdd" type="button" @click="criarCiclo">Criar ciclo</button>
        </div>
      </div>
      <div id="cicList" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 18px">
        <div v-for="c in ciclos" :key="c.id">
          <h3>{{ c.id }}</h3>
          <p class="note" style="margin: 0 0 8px">{{ c.nome || '' }}<template v-if="c.tn"> · {{ c.tn }}</template><template v-if="c.ferT"> · trabalha nos feriados</template></p>
          <div class="cyc">
            <span></span>
            <template v-if="c.w7"><span v-for="x in M.WDN" :key="x" style="text-align: center">{{ x }}</span></template>
            <span v-else style="grid-column: span 7">{{ c.L }} dias, repete continuamente</span>
            <template v-for="(w, wi) in c.rows" :key="wi">
              <span>{{ c.w7 ? 'Sem ' + (wi + 1) : 'Dia ' + (wi * 7 + 1) }}</span>
              <button
                v-for="(x, di) in w"
                :key="di"
                class="cell"
                :class="'c-' + (x === 'A' || x === 'B' ? 'T' : x)"
                :aria-label="'Dia ' + (wi * 7 + di + 1) + ': ' + x"
                @click="alternaDia(c.id, wi * 7 + di)"
              >{{ x }}</button>
            </template>
          </div>
          <p class="note">
            Média de {{ c.k.med.toFixed(1).replace('.', ',') }} repousos por semana (mínimo {{ c.k.minw }} em qualquer 7 dias) · até
            {{ c.k.mx }} dias seguidos · até {{ c.k.dom }} domingo(s) seguido(s) de trabalho ·
            <span class="st" :class="c.k.okM ? 'o' : c.k.okB ? 'a' : 'v'">{{ c.k.okM ? 'atende' : c.k.okB ? 'atende, mas domingo livre só a cada ' + (c.k.dom + 1) + ' semanas' : 'não atende' }}</span> ·
            <span class="st" :class="c.k.okF ? 'o' : 'v'">{{ c.k.okF ? 'serve para empregadas' : 'não serve para empregadas' }}</span>
          </p>
          <button class="lnk" type="button" @click="excluirCiclo(c.id)">Excluir ciclo</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, inject, ref } from 'vue'

const J = inject('jornada')
const { M, X } = J
const hqMsg = ref('')
const cNovo = ref('')
const cTam = ref(28)

const horarios = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  return M.HQL()
})
const pessoasHq = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  const n = {}
  for (const e of X.S.emps) if (e.hq) n[e.hq] = (n[e.hq] || 0) + 1
  return n
})
const copia = () => JSON.parse(JSON.stringify(M.HQL()))

function hq(i, f, v) {
  const L = copia()
  const q = L[i]
  if (!q) return
  if (f === 'nome') {
    if (!v.trim()) {
      hqMsg.value = 'O nome não pode ficar vazio.'
      J.render()
      return
    }
    q.nome = v.trim().toUpperCase()
  } else if (f === 'set' || f === 'fun') q[f] = v.toUpperCase()
  else if (f === 'pad') L.forEach((x, j) => (j === i ? (x.pad = true) : delete x.pad))
  else if (f === 'k') {
    q.k = v
    if (v === 'r') {
      q.tu = true
      if (q.h[1] === q.h[0]) q.h = ['07:00', '19:00', '19:00', '07:00']
    }
    if (v !== 's') delete q.sx
  } else if (f === 'tu') {
    if (v) {
      q.tu = true
      delete q.sx
    } else delete q.tu
  } else if (f === 'sx') {
    if (v) q.sx = v
    else delete q.sx
  } else if (/^h\d$/.test(f)) {
    if (!v) {
      hqMsg.value = 'Preencha o horário.'
      J.render()
      return
    }
    q.h[+f[1]] = v
  }
  hqMsg.value = ''
  J.hqSalva(L)
}
function excluirHq(i) {
  const L = copia()
  const x = L[i]
  if (!x || !confirm('Excluir o horário ' + x.nome + '? Quem estiver nele volta para o horário sugerido ou do tipo de equipe.')) return
  L.splice(i, 1)
  J.hqSalva(L)
}
function novoHq() {
  const L = copia()
  L.push({ id: 'h' + Date.now().toString(36), nome: 'NOVO HORÁRIO', k: 's', h: ['08:00', '12:00', '14:00', '18:00'] })
  J.hqSalva(L)
}

const tipos = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  if (!X.CAD) return []
  const act = [...X.CAD.values()].filter(c => c.ativo !== false)
  return M.tiposCad().map(t => {
    const f = M.cfgTipo(t)
    const cy = X.S.cic.find(c => c.id === f.ciclo) || {}
    return {
      t,
      f,
      n: act.filter(c => M.tipoDe(c) === t).length,
      a: X.S.emps.filter(e => e.tpe === t).length,
      tam: M.tamEsp(t),
      cicloNome: cy.nome || '',
      hq: M.tipoHq(t, f),
      adm: M.semAc(t) === 'ADMINISTRATIVO'
    }
  })
})
function tp(t, campo, v) {
  const k = M.tkey(t)
  const f = { ...M.cfgTipo(t) }
  delete f.pad
  const mt = /^t([AB])([01])$/.exec(campo)
  if (mt) {
    const cy = X.S.cic.find(c => c.id === f.ciclo) || {}
    const a = [...(f['t' + mt[1]] || cy['t' + mt[1]] || ['07:00', '15:00'])]
    a[+mt[2]] = v
    f['t' + mt[1]] = a
  } else f[campo] = campo === 'n' ? (v === '' ? null : Math.max(0, Math.min(30, +v || 0))) : v
  X.S.tp[k] = f
  J.gravaTp('tp/' + k, { [k]: f })
  J.render()
}

const ciclos = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  return X.S.cic.map(c => {
    const L = c.p.length
    const rows = []
    for (let i = 0; i < L; i += 7) rows.push(c.p.slice(i, i + 7))
    const tn = ['A', 'B']
      .filter(x => c['t' + x])
      .map(x => 'turno ' + x + ' ' + c['t' + x].join('–'))
      .join(' · ')
    return { id: c.id, nome: c.nome, ferT: c.ferT, L, w7: L % 7 === 0, rows, tn, k: M.cicCheck(c) }
  })
})
function alternaDia(id, i) {
  const c = { ...X.S.cic.find(x => x.id === id) }
  const seq = ['T', 'F', ...['A', 'B'].filter(x => c['t' + x])]
  const nx = seq[(seq.indexOf(c.p[i]) + 1) % seq.length]
  c.p = c.p.slice(0, i) + nx + c.p.slice(i + 1)
  J.saveCic(c)
}
function criarCiclo() {
  const id = M.sid(cNovo.value.trim())
  if (!cNovo.value.trim() || X.S.cic.some(c => c.id === id)) return
  const L = Math.min(56, Math.max(2, +cTam.value || 28))
  J.saveCic({ id, nome: 'Novo ciclo', p: L % 7 === 0 ? 'TTTTTFF'.repeat(L / 7) : 'T'.repeat(L - Math.ceil((L * 2) / 7)) + 'F'.repeat(Math.ceil((L * 2) / 7)) })
  cNovo.value = ''
}
function excluirCiclo(id) {
  if (X.S.emps.some(e => e.ciclo === id)) {
    J.banner('O ciclo ' + id + ' está em uso; troque o ciclo desses empregados antes de excluir.')
    return
  }
  const pad = M.DEFC.some(c => c.id === id)
  X.S.cic = X.S.cic.filter(c => c.id !== id)
  J.render()
  J.gravaCic(id, pad)
}
</script>
