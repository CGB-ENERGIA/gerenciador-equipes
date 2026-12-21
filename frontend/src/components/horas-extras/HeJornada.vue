<template>
  <div id="s6" class="card">
    <h2>6. Alertas de jornada</h2>
    <div class="note" style="margin-bottom: 8px">
      Jornada média diária de cada colaborador, calculada pelas batidas (2 batidas: saída − entrada; 4 ou mais: soma dos turnos). Dias com número ímpar de batidas ficam de fora e são contados à parte.
    </div>
    <div class="row">
      <label>Jornada excessiva acima de (h)<input v-model.number="jx" type="number" min="1" max="24" step="0.5" style="width: 90px" /></label>
      <label>Jornada alarmante acima de (h)<input v-model.number="ja" type="number" min="1" max="24" step="0.5" style="width: 90px" /></label>
      <label>Almoço curto abaixo de (min)<input v-model.number="jl" type="number" min="0" max="240" style="width: 90px" /></label>
    </div>
    <div id="jcards" class="kpis" style="margin-top: 10px">
      <div v-for="s in ['Alarmante', 'Excessiva', 'Normal']" :key="s" class="kpi cl" title="Clique para ver os colaboradores" :style="{ '--k': `var(${COR[s]})` }" tabindex="0" @click="abrirGrupo(s)" @keydown.enter.prevent="abrirGrupo(s)">
        <div class="l"><b>Jornada {{ s.toLowerCase() }}</b></div>
        <div class="v">{{ N(a.n[s]) }}</div>
        <div class="l">{{ pc(a.n[s], a.J.length) }} dos {{ N(a.J.length) }} colaboradores com jornada medida</div>
      </div>
      <div class="kpi cl" data-imp="1" title="Clique para ver os dias" tabindex="0" @click="modal.impares()" @keydown.enter.prevent="modal.impares()">
        <div class="v">{{ N(a.imp) }}</div>
        <div class="l">Dias com batidas ímpares<br />a ajustar, fora da média</div>
      </div>
    </div>
    <div class="two" style="margin-top: 12px">
      <div>
        <div class="note" style="margin-bottom: 4px"><b>Jornadas excessivas e alarmantes</b> (maiores primeiro, até 40)</div>
        <div class="tbl" style="max-height: 420px">
          <table>
            <thead><tr><th>Colaborador</th><th>Base</th><th class="num">Jornada média</th><th class="num">Dias</th><th>Status</th></tr></thead>
            <tbody>
              <tr v-for="x in a.longas" :key="x.c.chapa" tabindex="0" :data-ch="x.c.chapa" @click="modal.detalhe(x.c.chapa)" @keydown.enter.prevent="modal.detalhe(x.c.chapa)">
                <td>{{ x.c.nome }}<br /><span class="sub">{{ x.c.funcao }}</span></td><td>{{ x.c.ci.base }}</td>
                <td class="num"><b>{{ x.texto }}</b></td><td class="num">{{ x.c.jN }}</td>
                <td><span class="dot" :style="{ background: `var(${COR[x.st]})` }" />{{ x.st }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <div>
        <div class="note" style="margin-bottom: 4px"><b>Almoço curto</b> (menores médias primeiro, até 40)</div>
        <div class="tbl" style="max-height: 420px">
          <div v-if="!a.almocos.length" class="note" style="padding: 8px">Ninguém abaixo do limite no recorte atual.</div>
          <table v-else>
            <thead><tr><th>Colaborador</th><th>Base</th><th class="num">Almoço médio</th><th class="num">Dias</th></tr></thead>
            <tbody>
              <tr v-for="x in a.almocos" :key="x.c.chapa" tabindex="0" :data-ch="x.c.chapa" @click="modal.detalhe(x.c.chapa)" @keydown.enter.prevent="modal.detalhe(x.c.chapa)">
                <td>{{ x.c.nome }}<br /><span class="sub">{{ x.c.funcao }}</span></td><td>{{ x.c.ci.base }}</td>
                <td class="num"><b>{{ hm(x.m) }}</b></td><td class="num">{{ x.c.aN }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, ref } from 'vue'
import { alertasJornada } from '../../utils/he/analise'
import { N, hm, pc } from '../../utils/he/formato'

const he = inject('he')
const modal = inject('modalHE')
const jx = ref(8), ja = ref(10), jl = ref(60)
const COR = { Alarmante: '--bad', Excessiva: '--alm', Normal: '--sai' }
const a = computed(() => alertasJornada(he.view, jx.value, ja.value, jl.value))

function abrirGrupo(s) {
  const { J, st } = a.value
  const L = J.filter(x => st(x.m) === s).sort((x, y) => y.m - x.m)
  modal.lista(
    `Jornada ${s.toLowerCase()} · ${N(L.length)} colaboradores`,
    ['Chapa', 'Colaborador', 'Base', 'Jornada média', 'Horas somadas', 'Dias medidos', 'Status'],
    L.map(x => ({ chapa: x.c.chapa, celulas: [x.c.chapa, x.c.nome, x.c.ci.base, { t: hm(x.m), b: true }, hm(x.c.jS), x.c.jN, { t: s, dot: COR[s] }] })),
    'Jornada média = horas somadas ÷ dias medidos (pelas batidas). Clique num colaborador para ver o dia a dia.'
  )
}
</script>
