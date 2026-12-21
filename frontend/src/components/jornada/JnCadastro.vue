<template>
  <section id="v-cadastro" class="sec">
    <p v-if="!X.CAD && J.cadErro.value" class="msg">{{ J.cadErro.value }}</p>

    <!-- lista completa de colaboradores -->
    <div v-if="X.CAD" id="colTab" style="margin-bottom: 16px">
      <details open>
        <summary>Lista completa de colaboradores ({{ todos.length }})</summary>
        <p class="note">
          Todos os colaboradores do cadastro. Marque um ou vários para mandar para Definir folga. Férias e afastamentos são
          lançados em Folgas e Férias (Afastamentos). O vínculo (equipe, tipo, base, coordenador, supervisor) vem do Gerenciador
          de Equipes. Clique no título da coluna para ordenar.
        </p>
        <div id="colFil" class="row" style="margin-bottom: 8px">
          <label>Buscar<input id="colQ" v-model="colQ" placeholder="Nome, chapa ou função" autocomplete="off" @input="colMax = 150" /></label>
          <div v-for="f in FILTROS" :key="f.id" class="msw">
            <span class="lb">{{ f.lab }}</span>
            <details class="ms" :open="aberto === f.id" @toggle="aoAbrir(f.id, $event)">
              <summary :class="{ on: colF[f.id].length }">{{ resumo(f.id) }}</summary>
              <div class="msl">
                <label v-for="v in opcoes(f)" :key="v" class="mi">
                  <input type="checkbox" :checked="marcado(f.id, v)" @change="alterna(f.id, v, $event.target.checked)" /> <span>{{ v }}</span>
                </label>
                <button v-if="colF[f.id].length" type="button" class="lnk" @click="colF[f.id] = []">Limpar este filtro</button>
              </div>
            </details>
          </div>
          <div class="msw"><span class="lb">&nbsp;</span><button id="colLimpa" type="button" @click="limparFiltros">Limpar filtros</button></div>
        </div>
        <div id="colBar" style="display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 8px">
          <span class="note"><b>{{ lista.length }}</b> listado(s)<template v-if="sel.size"> · <b>{{ sel.size }}</b> marcado(s)</template><template v-if="colMsg"> · {{ colMsg }}</template></span>
          <button type="button" :disabled="!sel.size" @click="acao('fora', [...sel])">Definir folga</button>
          <button type="button" :disabled="!sel.size" @click="acao('volta', [...sel])">Voltar à escala</button>
          <button v-if="sel.size" class="lnk" type="button" @click="sel.clear()">Limpar seleção</button>
        </div>
        <div id="colBox">
          <template v-if="visiveis.length">
            <div class="scroll">
              <table class="stack">
                <thead>
                  <tr>
                    <th><input id="colAll" type="checkbox" title="Marcar todos os listados" :checked="visiveis.every(x => sel.has(x.chapa))" @change="marcaTodos($event.target.checked)" /></th>
                    <th v-for="c in COLUNAS" :key="c.k" style="cursor: pointer" :aria-sort="colOrd.k === c.k ? (colOrd.d > 0 ? 'ascending' : 'descending') : 'none'" @click="ordena(c.k)">{{ c.t }}{{ colOrd.k === c.k ? (colOrd.d > 0 ? ' ▲' : ' ▼') : '' }}</th>
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="x in visiveis" :key="x.chapa">
                    <td><input type="checkbox" :checked="sel.has(x.chapa)" @change="marca(x.chapa, $event.target.checked)" /></td>
                    <td>{{ x.chapa }}</td><td>{{ x.nome }}</td><td>{{ x.funcao }}</td><td>{{ x.base }}</td>
                    <td>{{ x.eq || x.resp }}</td><td>{{ String(x.tipo).toUpperCase() }}</td><td>{{ x.coord }}</td><td>{{ x.sup }}</td>
                    <td>
                      <span v-if="x.sit === 'Na escala'" class="st i">Na escala</span>
                      <span v-else-if="x.sit === 'Inativo'" class="st">Inativo</span>
                      <span v-else-if="x.sit === 'Definir folga'" class="st a">Definir folga</span>
                      <span v-else class="st v">{{ x.sit }}</span>
                    </td>
                    <td><template v-if="x.fer"><b v-if="x.fer.cur">Agora</b><template v-if="x.fer.cur"> · </template>{{ M.br(x.fer.ini) }} a {{ M.br(x.fer.fim) }}</template></td>
                    <td style="white-space: nowrap">
                      <button v-if="x.sit === 'Definir folga'" class="lnk" @click="acao('volta', [x.chapa])">Voltar à escala</button>
                      <button v-else-if="x.sit !== 'Inativo'" class="lnk" @click="acao('fora', [x.chapa])">Definir folga</button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p v-if="lista.length > colMax" class="note">Mostrando {{ colMax }} de {{ lista.length }}. <button class="lnk" type="button" @click="colMax += 150">Mostrar mais</button></p>
          </template>
          <p v-else class="empty">Nenhum colaborador com esses filtros.</p>
        </div>
      </details>
    </div>

    <!-- pendências -->
    <div v-if="X.CAD" id="pend" style="margin-bottom: 16px">
      <div class="two">
        <details open>
          <summary>Equipes incompletas ({{ incompletas.length }})</summary>
          <p class="note">Equipe com menos pessoas que o definido em Tipos de equipe. Para completar, aloque no <b>Banco de Dados</b>: a escala se atualiza sozinha.</p>
          <div v-if="incompletas.length" class="scroll">
            <table class="stack">
              <thead><tr><th>Tipo</th><th>Base · equipe</th><th class="n">Pessoas</th></tr></thead>
              <tbody>
                <tr v-for="x in incompletas" :key="x.t + x.g">
                  <td>{{ x.t.toUpperCase() }}</td><td>{{ M.vazio(x.g) }}</td><td class="n"><span class="st a">{{ x.tem }} de {{ x.n }}</span></td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-else class="empty">Nenhuma equipe incompleta.</p>
        </details>
        <details open>
          <summary>Sem vínculo ({{ semv.length }})</summary>
          <p class="note">Colaboradores sem equipe nem responsável. A alocação é feita no <b>Banco de Dados</b> (equipes) ou em <b>Indiretos</b>. Clique no título da coluna para ordenar.</p>
          <div style="margin-bottom: 8px; display: flex; gap: 8px; flex-wrap: wrap; align-items: center">
            <input id="svQ" v-model="svQ" placeholder="Filtrar por nome, chapa ou função" style="max-width: 260px" />
          </div>
          <div id="svBox">
            <div v-if="svLista.length" class="scroll">
              <table class="stack">
                <thead>
                  <tr>
                    <th v-for="c in SVCOL" :key="c.k" style="cursor: pointer" :aria-sort="svOrd.k === c.k ? (svOrd.d > 0 ? 'ascending' : 'descending') : 'none'" @click="svOrdena(c.k)">{{ c.t }}{{ svOrd.k === c.k ? (svOrd.d > 0 ? ' ▲' : ' ▼') : '' }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="x in svLista" :key="x.chapa"><td>{{ x.chapa }}</td><td>{{ x.nome }}</td><td>{{ x.funcao || '' }}</td><td>{{ x.grupo }}</td></tr>
                </tbody>
              </table>
            </div>
            <p v-else class="empty">Ninguém sem vínculo.</p>
          </div>
        </details>
      </div>
    </div>

    <!-- Definir folga -->
    <div v-if="X.CAD" id="fora" style="margin-bottom: 16px">
      <details open>
        <summary>Definir folga ({{ fora.length }})</summary>
        <p class="note">
          Quem não faz escala de ciclo (coordenadores, gerentes, administrativos) sai da grade das equipes e passa para a tabela
          Definir folga, abaixo da Escala do mês, onde precisa ter ao menos 2 repousos por semana.
        </p>
        <div class="row">
          <label>Colaborador (chapa ou nome)<input id="foEmp" v-model="foEmp" list="foList" placeholder="ex.: 23847 ou Afonso" autocomplete="off" /></label>
          <label>Motivo
            <select id="foMot" v-model="foMot">
              <option>Coordenação</option><option>Gerência</option><option>Administrativo sem escala</option><option>Outro</option>
            </select>
          </label>
        </div>
        <datalist id="foList"><option v-for="c in foSug" :key="c" :value="c" /></datalist>
        <div style="display: flex; gap: 8px; flex-wrap: wrap; margin: 8px 0">
          <button id="foAdd" class="pri" type="button" @click="foAdd">Definir folga</button>
          <button v-if="coordenadores.length" id="foSugB" type="button" title="Função com coordenador, supervisor, gerente, diretor ou presidente" @click="confirma('sug')">
            {{ conf === 'sug' ? 'Confirmar: marcar ' + coordenadores.length + ' pessoa(s)' : 'Marcar quem tem função de coordenação (' + coordenadores.length + ')' }}
          </button>
          <span id="foMsg" class="note">{{ foMsg }}</span>
        </div>
        <div class="row" style="margin: 8px 0">
          <label>Marcar todos de uma função
            <select id="foFun" v-model="foFun" @change="conf = ''">
              <option value="">Escolha a função…</option>
              <option v-for="[f, n] in funcoes" :key="f" :value="f">{{ f }} ({{ n }})</option>
            </select>
          </label>
          <div style="align-self: end">
            <button id="foFunB" type="button" :disabled="!foFun" @click="confirma('fun')">{{ conf === 'fun' ? 'Confirmar: ' + daFuncao.length + ' pessoa(s) de ' + foFun : 'Definir folga da função' }}</button>
          </div>
        </div>
        <div v-if="fora.length" class="scroll">
          <table class="stack">
            <thead><tr><th>Chapa</th><th>Nome</th><th>Função</th><th>Motivo</th><th></th></tr></thead>
            <tbody>
              <tr v-for="x in fora" :key="x.chapa">
                <td>{{ x.chapa }}</td><td>{{ x.nome }}</td><td>{{ x.funcao }}</td><td>{{ x.motivo }}</td>
                <td><button class="lnk" @click="J.setFora([x.chapa], false)">Voltar à escala</button></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-else class="empty">Ninguém marcado como fora de escala.</p>
      </details>
    </div>

    <!-- empregados + formulário -->
    <div class="two">
      <div>
        <details id="dEmp" ref="dEmp" style="margin-top: 12px">
          <summary>Dados de escala de um empregado (clique na linha da lista)</summary>
          <form id="fEmp" class="f" @submit.prevent="salvarEmp">
            <h3 id="empTit">{{ editando ? 'Editar empregado' : 'Escolha uma linha da lista' }}</h3>
            <div class="row">
              <label>Matrícula<input id="eMat" :value="form.mat" readonly required /></label>
              <label>Sexo<select id="eSexo" v-model="form.sexo"><option value="M">Masculino</option><option value="F">Feminino</option></select></label>
            </div>
            <label>Nome<input id="eNome" :value="form.nome" readonly required /></label>
            <div class="row">
              <label>Base<select id="eBase" disabled><option>{{ form.base }}</option></select></label>
              <label>Equipe<input id="eEq" :value="form.equipe" readonly placeholder="BAC-01" required /></label>
            </div>
            <label>Dias de trabalho (ciclo de 4 semanas)
              <select id="eCic" v-model="form.ciclo"><option v-for="c in X.S.cic" :key="c.id" :value="c.id">{{ c.id }}</option></select>
            </label>
            <div class="row"><label>Dia inicial no ciclo<input id="eDes" v-model.number="form.des" type="number" min="1" /></label></div>
            <div class="row">
              <label>Entrada<input id="eH1" v-model="form.h1" type="time" /></label>
              <label>Saída intervalo<input id="eH2" v-model="form.h2" type="time" /></label>
            </div>
            <div class="row">
              <label>Retorno<input id="eH3" v-model="form.h3" type="time" /></label>
              <label>Saída<input id="eH4" v-model="form.h4" type="time" /></label>
            </div>
            <p id="eCalc" class="note" style="margin: 0" v-html="calc"></p>
            <div style="display: flex; gap: 8px; flex-wrap: wrap"><button class="pri" type="submit" :disabled="!editando">Salvar</button></div>
          </form>
        </details>
      </div>
      <div>
        <h2 style="margin-top: 18px">Empregados</h2>
        <p id="exNote" class="note">
          <template v-if="nEx">Os {{ nEx }} empregados marcados com * são exemplo. <button id="exDel" class="lnk" @click="excluirExemplos">{{ conf === 'ex' ? 'Confirmar: excluir todos os exemplos' : 'Excluir exemplos' }}</button></template>
        </p>
        <div class="scroll">
          <table id="empTab" class="stack">
            <thead><tr><th>Matrícula</th><th>Nome</th><th>Sexo</th><th>Equipe</th><th>Ciclo</th><th>Horário</th><th class="n">Média semanal</th><th>Horas a mais</th></tr></thead>
            <tbody>
              <template v-if="emps.length">
                <tr v-for="x in emps" :key="x.e.mat" style="cursor: pointer" @click="abrirEmp(x.e)">
                  <td>{{ x.e.mat }}</td><td>{{ x.e.nome }}{{ x.e.ex ? ' *' : '' }}</td><td>{{ x.e.sexo }}</td>
                  <td>{{ x.e.base }} · {{ x.e.equipe }}{{ x.e.regime === 'EQ' ? ' · Equatorial' : '' }}</td>
                  <td>{{ x.e.ciclo }}{{ x.cicOk ? '' : ' (inexistente)' }} · dia {{ x.dia }}</td>
                  <td style="white-space: nowrap">{{ x.e.h1 || '07:00' }}–{{ x.e.h2 || '12:00' }} / {{ x.e.h3 || '14:00' }}–{{ x.e.h4 || '17:24' }}</td>
                  <td class="n" :style="x.cs && x.cs.wk > 42.01 ? 'color:var(--pink)' : ''">{{ x.cs ? M.hm(x.cs.wk) : '–' }}</td>
                  <td>{{ x.e.dest === 'banco' ? 'Banco' : 'Pagar 50%' }}</td>
                </tr>
              </template>
              <tr v-else><td colspan="8">Nenhum empregado.</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, inject, reactive, ref } from 'vue'

const J = inject('jornada')
const { M, X } = J
const tk = () => J.tick.value // dependência de redesenho

// ---------- lista completa ----------
const COLUNAS = [
  { k: 'chapa', t: 'Chapa' }, { k: 'nome', t: 'Nome' }, { k: 'funcao', t: 'Função' }, { k: 'base', t: 'Base' },
  { k: 'eq', t: 'Equipe / responsável' }, { k: 'tipo', t: 'Tipo' }, { k: 'coord', t: 'Coordenador' }, { k: 'sup', t: 'Supervisor' },
  { k: 'sit', t: 'Situação' }, { k: 'fer', t: 'Férias' }
]
const FILTROS = [
  { id: 'sit', lab: 'Situação', fixo: ['Na escala', 'Definir folga', 'De férias', 'Sem vínculo', 'Não alocado', 'Inativo'] },
  { id: 'base', lab: 'Base' }, { id: 'funcao', lab: 'Função' }, { id: 'setor', lab: 'Setor' }, { id: 'ger', lab: 'Gerente' },
  { id: 'coord', lab: 'Coordenador' }, { id: 'sup', lab: 'Supervisor' }, { id: 'tipo', lab: 'Tipo' }, { id: 'eq', lab: 'Equipe' }
]
const colQ = ref('')
const colF = reactive({ sit: [], base: [], funcao: [], setor: [], ger: [], coord: [], sup: [], tipo: [], eq: [] })
const colOrd = ref({ k: 'nome', d: 1 })
const colMax = ref(150)
const colMsg = ref('')
const aberto = ref('')
const sel = reactive(new Set())

const todos = computed(() => {
  tk()
  return M.colRows()
})
function opcoes(f) {
  if (f.fixo) return f.fixo
  const m = new Map(todos.value.map(x => x[f.id]).filter(Boolean).map(v => [M.nrm(v), v]))
  return [...m.values()].sort((a, b) => a.localeCompare(b, 'pt', { numeric: true }))
}
const marcado = (id, v) => colF[id].some(a => M.nrm(a) === M.nrm(v))
function alterna(id, v, on) {
  colF[id] = on ? [...colF[id], v] : colF[id].filter(a => M.nrm(a) !== M.nrm(v))
  colMax.value = 150
}
function resumo(id) {
  const A = colF[id]
  return A.length ? (A.length === 1 ? A[0] : A.length + ' selecionados') : 'Todos'
}
function aoAbrir(id, ev) {
  if (ev.target.open) aberto.value = id
  else if (aberto.value === id) aberto.value = ''
}
function limparFiltros() {
  for (const k of Object.keys(colF)) colF[k] = []
  colQ.value = ''
  aberto.value = ''
  colMax.value = 150
}
const lista = computed(() => {
  const q = M.nrm(colQ.value)
  const hoje = x => x.fer && x.fer.cur
  const { k, d } = colOrd.value
  return todos.value
    .filter(
      x =>
        (!q || M.nrm(x.chapa + ' ' + x.nome + ' ' + x.funcao).includes(q)) &&
        (!colF.sit.length || colF.sit.some(v => (v === 'De férias' ? hoje(x) : x.sit === v))) &&
        ['base', 'funcao', 'setor', 'ger', 'coord', 'sup', 'tipo', 'eq'].every(c => !colF[c].length || colF[c].some(v => M.nrm(x[c]) === M.nrm(v)))
    )
    .sort((a, b) => String(M.colVal(a, k)).localeCompare(String(M.colVal(b, k)), 'pt', { numeric: true }) * d || a.nome.localeCompare(b.nome, 'pt'))
})
const visiveis = computed(() => lista.value.slice(0, colMax.value))
const ordena = k => {
  colOrd.value = colOrd.value.k === k ? { k, d: -colOrd.value.d } : { k, d: 1 }
}
const marca = (ch, on) => {
  colMsg.value = ''
  if (on) sel.add(ch)
  else sel.delete(ch)
}
const marcaTodos = on => {
  for (const x of visiveis.value) {
    if (on) sel.add(x.chapa)
    else sel.delete(x.chapa)
  }
}
function acao(tipo, chs) {
  if (!chs.length) return
  if (tipo === 'fora') {
    const ok = chs.filter(c => {
      const x = X.CAD.get(M.chp(c))
      return x && x.ativo !== false && !M.ehFora(c)
    })
    const ig = chs.length - ok.length
    colMsg.value = ig ? ig + ' ignorado(s): já estavam em Definir folga, sem vínculo ou inativos.' : ''
    J.setFora(ok, true, 'Definir folga')
  } else {
    colMsg.value = ''
    J.setFora(chs.filter(c => M.ehFora(c)), false)
  }
  sel.clear()
}

// ---------- pendências ----------
const incompletas = computed(() => {
  tk()
  return M.incompletas()
})
const semv = computed(() => {
  tk()
  return X.SEMV || []
})
const svQ = ref('')
const svOrd = ref({ k: 'nome', d: 1 })
const SVCOL = [{ k: 'chapa', t: 'Chapa' }, { k: 'nome', t: 'Nome' }, { k: 'funcao', t: 'Função' }, { k: 'grupo', t: 'Situação' }]
const svLista = computed(() => {
  const q = M.nrm(svQ.value)
  const { k, d } = svOrd.value
  return semv.value
    .filter(x => !q || M.nrm(x.chapa + ' ' + x.nome + ' ' + (x.funcao || '')).includes(q))
    .sort((a, b) => String(a[k] || '').localeCompare(String(b[k] || ''), 'pt', { numeric: true }) * d)
})
const svOrdena = k => {
  svOrd.value = svOrd.value.k === k ? { k, d: -svOrd.value.d } : { k, d: 1 }
}

// ---------- Definir folga ----------
const foEmp = ref('')
const foMot = ref('Coordenação')
const foFun = ref('')
const foMsg = ref('')
const conf = ref('')
const fora = computed(() => {
  tk()
  if (!X.CAD) return []
  return Object.keys(X.S.tp)
    .filter(k => k.startsWith('fora|') && X.S.tp[k])
    .map(k => {
      const c = X.CAD.get(k.slice(5)) || {}
      return { chapa: k.slice(5), nome: c.nome || '(fora do cadastro)', funcao: c.funcao || '', motivo: X.S.tp[k].m || '' }
    })
    .sort((a, b) => a.nome.localeCompare(b.nome, 'pt'))
})
const funcoes = computed(() => {
  tk()
  const fc = {}
  for (const c of X.CAD.values()) if (c.ativo !== false && c.funcao && !M.ehFora(c.chapa)) fc[c.funcao] = (fc[c.funcao] || 0) + 1
  return Object.entries(fc).sort((a, b) => a[0].localeCompare(b[0], 'pt'))
})
const coordenadores = computed(() => {
  tk()
  return [...X.CAD.values()].filter(c => c.ativo !== false && M.FUNC_COORD.test(c.funcao || '') && !M.ehFora(c.chapa))
})
const daFuncao = computed(() => {
  tk()
  return [...X.CAD.values()].filter(c => c.ativo !== false && c.funcao === foFun.value && !M.ehFora(c.chapa))
})
const foSug = computed(() => {
  const q = M.nrm(foEmp.value)
  if (q.length < 2) return []
  return [...X.CAD.values()].filter(c => c.ativo !== false && M.nrm(c.nome + ' ' + c.chapa).includes(q)).slice(0, 30).map(c => c.chapa + ' · ' + c.nome)
})
function foAdd() {
  const ch = M.chp(foEmp.value.split(' · ')[0])
  if (!ch || !X.CAD.get(ch)) {
    foMsg.value = 'Escolha o colaborador na lista.'
    return
  }
  foMsg.value = ''
  J.setFora([ch], true, foMot.value)
}
function confirma(tipo) {
  if (conf.value !== tipo) {
    conf.value = tipo
    return
  }
  conf.value = ''
  if (tipo === 'fun') J.setFora(daFuncao.value.map(c => c.chapa), true, foFun.value)
  else J.setFora(coordenadores.value.map(c => c.chapa), true, 'Coordenação')
}

// ---------- empregados ----------
const dEmp = ref(null)
const editando = ref('')
const form = reactive({ mat: '', nome: '', sexo: 'M', base: '', equipe: '', ciclo: '', des: 1, h1: '07:00', h2: '12:00', h3: '14:00', h4: '17:24' })
const emps = computed(() => {
  tk()
  return M.filtered().map(e => ({ e, cs: M.cicStats(e), cicOk: !!M.cicOf(e), dia: M.offOf(e) + 1 }))
})
const nEx = computed(() => {
  tk()
  return X.S.emps.filter(e => e.ex).length
})
const calc = computed(() => {
  const f = { h1: form.h1, h2: form.h2, h3: form.h3, h4: form.h4, ciclo: form.ciclo }
  const H = M.hor(f)
  const cs = M.cicStats(f)
  const wk = cs ? cs.wk : (5 * H.pm) / 60
  return (
    `Jornada de <b>${M.hm(H.pm / 60)}</b> por dia, intervalo de ${M.hm(H.int / 60)}, <b>${M.hm(wk)}</b> por semana` +
    (H.pm > 540 ? ' · <span class="st v">acima de 9h por dia</span>' : '') +
    (wk > 42.01 ? ' · <span class="st v">acima de 42h semanais</span>' : '') +
    (H.int < 60 && H.pm > 360 ? ' · <span class="st v">intervalo menor que 1h</span>' : '')
  )
})
function abrirEmp(e) {
  editando.value = e.mat
  Object.assign(form, {
    mat: e.mat, nome: e.nome || '', sexo: e.sexo || 'M', base: e.base || '', equipe: e.equipe || '', ciclo: e.ciclo || X.S.cic[0]?.id || '',
    des: M.offOf(e) + 1, h1: e.h1 || '07:00', h2: e.h2 || '12:00', h3: e.h3 || '14:00', h4: e.h4 || '17:24'
  })
  if (dEmp.value) {
    dEmp.value.open = true
    dEmp.value.scrollIntoView({ block: 'start', behavior: 'smooth' })
  }
}
function salvarEmp() {
  const old = editando.value && X.S.emps.find(e => e.mat === editando.value)
  if (!old) return
  J.saveEmp({
    ...old, sexo: form.sexo, regime: 'CC', ciclo: form.ciclo, off: Math.max(0, (+form.des || 1) - 1),
    h1: form.h1, h2: form.h2, h3: form.h3, h4: form.h4, dest: old.dest || 'pagar', ex: old.ex || false
  })
  J.render()
  editando.value = ''
  Object.assign(form, { mat: '', nome: '', sexo: 'M', base: '', equipe: '', ciclo: '', des: 1 })
}
function excluirExemplos() {
  if (conf.value !== 'ex') {
    conf.value = 'ex'
    return
  }
  conf.value = ''
  for (const e of X.S.emps.filter(e => e.ex)) J.delEmp(e.mat)
  J.render()
}
</script>
