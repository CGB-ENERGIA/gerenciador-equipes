<template>
  <!-- o período da pessoa em semanas, com o previsto e o batido no mesmo dia; ao lado, o dia escolhido -->
  <div class="ps">
    <div class="ps__semanas">
      <span v-for="s in ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom']" :key="s" class="ps__sem" aria-hidden="true">{{ s }}</span>
      <template v-for="(sem, i) in semanas" :key="i">
        <template v-for="(d, j) in sem" :key="j">
          <span v-if="!d" class="ps__vazio" />
          <button
            v-else
            type="button"
            class="ps-dia"
            :class="[`c-${classe(d)}`, { escolhido: d.data === selecionado, 'na-folga': trabalhouNaFolga(d) }]"
            :aria-pressed="d.data === selecionado"
            :aria-label="`${porExtenso(d.data)}. ${previsto(d)}. ${batidas(d)}. ${rotuloAlertas(d)}`"
            @click="$emit('escolher', d.data)"
          >
            <span class="ps-dia__topo">
              <b>{{ d.data.slice(8) }}<small>{{ i === 0 && j === primeiro || d.data.endsWith('-01') ? `/${d.data.slice(5, 7)}` : '' }}</small></b>
              <span class="ps-dia__sem">{{ semana(d.data) }}</span>
              <q-icon v-if="nivel(d)" :name="nivel(d) === 'grave' ? 'error' : 'warning'" size="15px" :class="`marca--${nivel(d)}`" :title="rotuloAlertas(d)" />
            </span>
            <span class="ps-dia__previsto">{{ previsto(d) }}</span>
            <span v-if="d.batidas.length" class="ps-dia__batidas">{{ batidas(d) }}</span>
            <span v-else-if="faltou(d)" class="ps-dia__falta">Sem batida</span>
          </button>
        </template>
      </template>
    </div>

    <div class="ps__lado">
      <section v-if="dia" class="ps__dia" aria-live="polite">
        <div class="ps__titulo">{{ porExtenso(dia.data) }}</div>
        <dl>
          <div><dt>Previsto</dt><dd>{{ previsto(dia) }}<template v-if="dia.hb"> ({{ duracao(dia.hb) }})</template></dd></div>
          <div><dt>Batido</dt><dd>{{ dia.batidas.length ? batidas(dia) : faltou(dia) ? 'Sem batida' : '—' }}</dd></div>
          <div v-if="dia.batidas.length"><dt>Trabalhado</dt><dd>{{ duracao(dia.ht || 0) }}</dd></div>
        </dl>
        <ul v-if="dia.alertas.length" class="ps__alertas">
          <li v-for="a in dia.alertas" :key="a.codigo">
            <q-icon :name="!ehProblema(a) ? 'info' : a.nivel === 'grave' ? 'error' : 'warning'" size="17px" :class="`marca--${ehProblema(a) ? a.nivel : 'info'}`" aria-hidden="true" />
            <span><b>{{ artigos?.[a.codigo] || a.codigo }}</b><br />{{ a.detalhe }}</span>
          </li>
        </ul>
        <div v-else-if="dia.batidas.length" class="text-caption">Nenhum alerta neste dia.</div>
      </section>
      <p v-else class="text-caption">Clique num dia para ver as batidas e os alertas dele.</p>
      <slot />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { nomeCod, semanasDe } from '../../utils/jornada/semanas'
import { ehProblema, trabalhouNaFolga } from '../../utils/ponto/folga'

const props = defineProps({
  dias: { type: Array, required: true }, // os da pessoa no calendário (utils/ponto/calendario.js)
  selecionado: { type: String, default: '' },
  ultimo: { type: String, default: '' }, // último dia com ponto carregado: dali em diante só há o previsto
  artigos: { type: Object, default: () => ({}) }
})
defineEmits(['escolher'])

const SEMANA = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb']
const semana = iso => SEMANA[new Date(`${iso}T12:00:00Z`).getUTCDay()]
const porExtenso = iso => `${semana(iso)} ${iso.slice(8)}/${iso.slice(5, 7)}`
const hm = m => `${String(Math.floor((m % 1440) / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`
const duracao = m => `${Math.floor(m / 60)}h${String(m % 60).padStart(2, '0')}`

const semanas = computed(() => semanasDe(props.dias.map(d => ({ ...d, s: d.data, turnos: d.s }))))
const primeiro = computed(() => semanas.value[0]?.findIndex(Boolean))
const dia = computed(() => semanas.value.flat().find(d => d?.data === props.selecionado))
const previsto = d => (d.hb && d.turnos?.[0] ? `${hm(d.turnos[0])}–${hm(d.turnos[3] || d.turnos[1])}` : nomeCod(d.cod))
const batidas = d => d.batidas.map(m => hm(m) + (m >= 1440 ? ' (+1)' : '')).join(' · ')
const faltou = d => Boolean(d.hb) && !d.batidas.length && d.data <= props.ultimo && d.alertas.some(a => a.codigo === 'sem_batida')
const classe = d => (d.batidas.length ? 'batida' : d.cod)
const nivel = d => (d.alertas.some(a => a.nivel === 'grave') ? 'grave' : d.alertas.some(ehProblema) ? 'atencao' : '')
const rotuloAlertas = d => d.alertas.map(a => props.artigos?.[a.codigo] || a.codigo).join('; ')
</script>

<style scoped>
.ps {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 372px;
  gap: 18px;
  align-items: start;
}
.ps__semanas {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 6px;
}
.ps__sem {
  text-align: center;
  font-size: 12px;
  font-weight: 600;
  color: var(--tinta-fraca);
}
.ps-dia {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 3px;
  min-height: 86px;
  padding: 6px 8px;
  text-align: left;
  color: inherit;
  background: var(--superficie);
  border: 1px solid rgba(128, 128, 128, 0.32);
  border-radius: 10px;
  font: inherit;
  font-size: 12px;
  line-height: 1.3;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
}
.ps-dia:hover {
  border-color: rgba(128, 128, 128, 0.75);
}
.ps-dia.escolhido {
  outline: 2px solid var(--marca-texto);
  outline-offset: 0;
}
.ps-dia:focus-visible {
  outline: 3px solid #1e6fd9;
  outline-offset: 1px;
}
.ps-dia__topo {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
}
.ps-dia__topo .q-icon {
  margin-left: auto;
}
.ps-dia__sem {
  display: none;
}
.ps-dia__previsto {
  color: var(--tinta-fraca);
}
.ps-dia__batidas {
  font-weight: 600;
}
.ps-dia__falta {
  font-weight: 600;
  color: #9a4b00;
}
/* mesmas cores dos códigos na grade do Calendário */
.c-batida {
  color: #14532d;
  background-color: #e3f5e9;
  border-color: #b5dfc3;
}
.c-F,
.c-FO,
.c-SA {
  color: #5c4600;
  background-color: #fdf3cd;
  border-color: #efdc96;
}
.c-FE {
  color: #4b3a99;
  background-color: #efeafc;
  border-color: #d5cbf5;
}
.c-FC,
.c-FB {
  color: #0a2540;
  background-color: #d3edfd;
  border-color: #a5d5f3;
}
.c-batida .ps-dia__previsto,
.c-F .ps-dia__previsto,
.c-FO .ps-dia__previsto,
.c-SA .ps-dia__previsto,
.c-FE .ps-dia__previsto,
.c-FC .ps-dia__previsto,
.c-FB .ps-dia__previsto {
  color: inherit;
}
.na-folga {
  background-image: linear-gradient(225deg, #d99a00 11px, transparent 11.5px);
}
.na-folga .ps-dia__topo .q-icon {
  margin-right: 8px;
}
.marca--grave {
  color: #b3261e;
}
.marca--atencao {
  color: #a85f00;
}
.marca--info {
  color: #1f5f8b;
}
.ps__lado {
  display: grid;
  gap: 12px;
  min-width: 0;
}
.ps__titulo {
  font-size: 16px;
  font-weight: 700;
}
dl {
  display: grid;
  gap: 3px;
  margin: 6px 0;
}
dl > div {
  display: grid;
  grid-template-columns: 84px minmax(0, 1fr);
  gap: 8px;
}
dt {
  color: var(--tinta-fraca);
}
dd {
  margin: 0;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.ps__alertas {
  display: grid;
  gap: 8px;
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
  font-size: 13px;
}
.ps__alertas li {
  display: grid;
  grid-template-columns: 17px minmax(0, 1fr);
  gap: 7px;
}
.ps__alertas .q-icon {
  margin-top: 1px;
}
.body--dark .ps__lado .marca--grave {
  color: #ff9d95;
}
.body--dark .ps__lado .marca--atencao,
.body--dark .ps-dia__falta {
  color: #ffb870;
}
.body--dark .c-T .marca--atencao {
  color: #ffb870;
}
.body--dark .ps__lado .marca--info {
  color: #8ec5f0;
}
@media (max-width: 1023px) {
  .ps {
    grid-template-columns: minmax(0, 1fr);
  }
  .ps__lado {
    order: -1;
  }
}
/* no celular, um dia por linha */
@media (max-width: 699px) {
  .ps__semanas {
    grid-template-columns: minmax(0, 1fr);
    gap: 4px;
  }
  .ps__sem,
  .ps__vazio {
    display: none;
  }
  .ps-dia {
    display: grid;
    grid-template-columns: 84px minmax(0, 1fr);
    gap: 0 8px;
    min-height: 44px;
    align-items: center;
  }
  .ps-dia__topo {
    grid-row: 1 / span 2;
  }
  .ps-dia__sem {
    display: inline;
    font-size: 12px;
  }
  .ps-dia__previsto,
  .ps-dia__batidas,
  .ps-dia__falta {
    grid-column: 2;
  }
}
</style>
