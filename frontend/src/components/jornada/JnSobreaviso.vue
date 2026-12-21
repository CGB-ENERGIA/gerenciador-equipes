<template>
  <section id="v-sobreaviso" class="sec">
    <h2>Sobreaviso</h2>
    <p class="note">Indique quem fica de sobreaviso e em quais datas. Não tem confirmação: nesses dias aparece o símbolo <b>S</b> na Escala do mês (ao passar o mouse, a pessoa prevista) e no PDF. Mostra as datas do mês de apuração escolhido.</p>
    <div class="row">
      <label>Equipe / prefixo (marca a equipe toda)
        <JnCombo :opcoes="opcoesEquipe" :modelo="eq" rotulo="Equipe / prefixo" @update:modelo="eq = $event" />
      </label>
      <label>ou Colaborador (chapa ou nome)<input id="sbEmp" v-model="emp" list="sbList" placeholder="ex.: 12918 ou Wallyson" autocomplete="off"></label>
      <label>De<input id="sbIni" v-model="ini" type="date"></label>
      <label>Até<input id="sbFim" v-model="fim" type="date"></label>
    </div>
    <datalist id="sbList"><option v-for="c in sugestoes" :key="c" :value="c" /></datalist>
    <div style="margin:8px 0"><button id="sbAdd" class="pri" type="button" @click="marcar">Marcar sobreaviso</button> <span id="sbMsg" class="note">{{ msg }}</span></div>
    <div class="scroll">
      <table id="sbTab" class="stack">
        <thead><tr><th>Chapa</th><th>Colaborador</th><th>Equipe</th><th>Datas de sobreaviso</th></tr></thead>
        <tbody>
          <template v-if="lista.length">
            <tr v-for="x in lista" :key="x.ch">
              <td>{{ x.ch }}</td>
              <td>{{ x.c.nome || '(fora do cadastro)' }}</td>
              <td>{{ x.c.equipe || x.c.responsavel || '' }}</td>
              <td>
                <span v-for="f in M.sbFaixas(x.datas)" :key="f.ini" class="faixa">
                  {{ f.ini === f.fim ? M.br(f.ini) : M.br(f.ini) + ' a ' + M.br(f.fim) }}
                  <button type="button" class="lnk" title="Remover este período" aria-label="Remover este período" @click="remover(x.ch, f)">✕</button>
                </span>
              </td>
            </tr>
          </template>
          <tr v-else><td colspan="4">Ninguém marcado para sobreaviso neste mês.</td></tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { computed, inject, ref } from 'vue'
import JnCombo from './JnCombo.vue'

const J = inject('jornada')
const { M, X } = J
const eq = ref('')
const emp = ref('')
const ini = ref('')
const fim = ref('')
const msg = ref('')

const opcoesEquipe = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  const m = new Map()
  for (const e of X.S.emps) {
    if (M.ehFolg(e.equipe) || M.ehAdm(e)) continue
    const p = M.gk(e) // mesmo nome das equipes da Escala do mês (com M/T; plantão 16h junto: M/T)
    m.set(p, (m.get(p) || 0) + 1)
  }
  return [
    { v: '', t: '— nenhum —' },
    ...[...m.keys()].sort((a, b) => a.localeCompare(b, 'pt')).map(p => ({ v: p, t: p.split(' · ').slice(1).join(' · ') + ' · ' + p.split(' · ')[0] + ' (' + m.get(p) + ')' }))
  ]
})
const sugestoes = computed(() => {
  const q = M.nrm(emp.value)
  if (q.length < 2 || !X.CAD) return []
  return [...X.CAD.values()].filter(c => c.ativo !== false && M.nrm(c.nome + ' ' + c.chapa).includes(q)).slice(0, 30).map(c => c.chapa + ' · ' + c.nome)
})
const lista = computed(() => {
  J.tick.value // eslint-disable-line no-unused-expressions
  if (!X.CAD) return []
  const R = M.rng(X.mes)
  const a = M.ds(R.ma)
  const b = M.ds(R.mb)
  return [...M.sobBuild().entries()]
    .map(([ch, set]) => ({ ch, c: X.CAD.get(ch) || {}, datas: new Set([...set].filter(d => d >= a && d <= b)) }))
    .filter(x => x.datas.size)
    .sort((x, y) => String(x.c.nome || x.ch).localeCompare(String(y.c.nome || y.ch), 'pt'))
})
function marcar() {
  const ch = M.chp(emp.value.split(' · ')[0])
  const i = ini.value
  const f = fim.value || i
  const chs = eq.value ? X.S.emps.filter(e => M.gk(e) === eq.value && !M.ehFolg(e.equipe)).map(e => e.mat) : ch && X.CAD && X.CAD.get(ch) ? [ch] : []
  if (!chs.length) {
    msg.value = 'Escolha o prefixo da equipe ou o colaborador na lista.'
    return
  }
  if (!i || f < i) {
    msg.value = 'Informe o período (de / até).'
    return
  }
  if (M.dn(f) - M.dn(i) > 92) {
    msg.value = 'Período de mais de 93 dias: faça em partes.'
    return
  }
  const L = []
  for (let n = M.dn(i); n <= M.dn(f); n++) L.push(M.ds(n))
  J.sobSet(chs, L, true)
  msg.value = chs.length + ' pessoa(s) · ' + L.length + ' dia(s) marcados.'
  emp.value = ''
  eq.value = ''
}
function remover(ch, f) {
  const L = []
  for (let n = M.dn(f.ini); n <= M.dn(f.fim); n++) L.push(M.ds(n))
  J.sobSet([ch], L, false)
}
</script>

<style scoped>
.faixa {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  margin: 2px 6px 2px 0;
  padding: 2px 8px;
  border: 1px solid var(--line);
  border-radius: 999px;
  white-space: nowrap;
}
</style>
