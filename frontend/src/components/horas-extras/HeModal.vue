<template>
  <div v-if="modal.aberto" id="modal" style="display: flex" @click.self="fechar" @keydown.esc="fechar">
    <div class="card">
      <div class="cab">
        <div v-if="pessoa" class="quem">
          <h2>{{ pessoa.nome }}</h2>
          <div class="note">{{ [pessoa.chapa, pessoa.funcao, pessoa.ci.base, pessoa.ci.setor, pessoa.ci.eq && `equipe ${pessoa.ci.eq}`].filter(Boolean).join(' · ') }}</div>
          <div class="note">{{ [pessoa.ci.sup && `Supervisor: ${pessoa.ci.sup}`, pessoa.ci.coord && `Coordenador: ${pessoa.ci.coord}`].filter(Boolean).join(' · ') }}</div>
        </div>
        <h2 v-else class="quem">{{ modal.titulo }}</h2>
        <button v-if="pessoa && podeVerEscala" type="button" @click="irParaEscala">Ver na Escala</button>
        <button v-if="pessoa" type="button" @click="irParaBanco(pessoa.chapa)">Ver no banco de horas</button>
        <button ref="botaoFechar" type="button" @click="fechar">Fechar</button>
      </div>
      <dl v-if="pessoa" class="numeros">
        <div class="principal"><dt>HE considerada</dt><dd><HeHora :m="pessoa.total || 0" /></dd></div>
        <div v-if="!he.periodo" title="Gerada − compensada, a conta do banco de horas do RM. É o que se compara com a meta"><dt>Saldo do banco</dt><dd><HeHora :m="pessoa.saldo || 0" /></dd></div>
        <div v-if="metaPessoa"><dt>Meta do período</dt><dd>{{ fmt(metaPessoa.meta) }} <span class="tag" :class="situacaoDaMeta(metaPessoa.pct)">{{ rotuloPct(metaPessoa.pct) }} usada</span></dd></div>
        <div v-for="[nome, k, cor] in PARTES" :key="k"><dt><span class="dot" :style="{ background: `var(${cor})` }" />{{ nome }}</dt><dd><HeHora :m="pessoa[k] || 0" /></dd></div>
      </dl>
      <div class="tbl" style="margin-top: 10px; max-height: min(62vh, 640px)">
        <table id="dt" :class="modal.tipo">
          <tbody v-if="modal.carregando">
            <tr><td>{{ modal.tipo === 'detalhe' ? 'Carregando o detalhe…' : 'Carregando…' }}</td></tr>
          </tbody>
          <tbody v-else-if="modal.erro">
            <tr><td>{{ modal.erro }}</td></tr>
          </tbody>

          <template v-else-if="modal.tipo === 'detalhe'">
            <thead>
              <tr>
                <th>Data</th><th>Dia</th><th>Previstas</th><th>Batidas</th>
                <th class="num">HTRAB</th><th class="num">HBASE</th><th class="num">Abono</th><th class="num">Entrada</th><th class="num">Almoço</th><th class="num">Saída</th><th class="num">Falta</th>
                <th class="num">HE considerada</th><th>Situação</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="r in modal.dias" :key="r.data">
                <td>{{ dbr(r.data) }}</td>
                <td>{{ DIAS[dtD(r.data).getDay()] }}</td>
                <td class="zero">{{ previstas(r.s) }}</td>
                <td>{{ realizadas(r.p) }}</td>
                <td class="num">{{ r.ht == null ? '—' : fmt(r.ht) }}</td>
                <td class="num">{{ r.hb == null ? '—' : fmt(r.hb) }}</td>
                <td class="num" :class="{ zero: !r.ab }">{{ r.ab ? fmt(r.ab) : '—' }}</td>
                <td class="num" :class="{ zero: !r.s_ent }"><HeHora :m="r.s_ent || 0" /></td>
                <td class="num" :class="{ zero: !r.s_alm }"><HeHora :m="r.s_alm || 0" /></td>
                <td class="num" :class="{ zero: !r.s_sai }"><HeHora :m="r.s_sai || 0" /></td>
                <td class="num" :class="{ zero: !r.fal }"><HeHora :m="r.fal || 0" /></td>
                <td class="num"><b><HeHora :m="r.tot" /></b></td>
                <td>
                  <span v-if="situacao(r)" class="tag" :class="situacao(r).ruim ? 'bad' : ''">{{ situacao(r).texto }}</span>
                </td>
              </tr>
            </tbody>
            <tfoot v-if="modal.dias.length">
              <tr class="total">
                <td colspan="11" class="num"><b>Total de HE considerada</b></td>
                <td class="num"><b><HeHora :m="totalConsiderada" /></b></td>
                <td></td>
              </tr>
            </tfoot>
          </template>

          <template v-else>
            <thead>
              <tr><th v-for="(h, i) in modal.cab" :key="h" :class="{ num: i > 2 && i < 8 }">{{ h }}</th></tr>
            </thead>
            <tbody>
              <tr v-if="!modal.linhas.length"><td colspan="9">Nada neste recorte.</td></tr>
              <tr v-for="(l, n) in modal.linhas" :key="n" class="cl" tabindex="0" @click="$emit('detalhe', l.chapa)" @keydown.enter.prevent="$emit('detalhe', l.chapa)">
                <td v-for="(c, i) in l.celulas" :key="i" :class="{ num: i > 2 && i < 8 }">
                  <template v-if="c !== null && typeof c === 'object'">
                    <span v-if="c.dot" class="dot" :style="{ background: `var(${c.dot})` }" />
                    <span :class="{ neg: c.neg, sub: c.sub }"><b v-if="c.b">{{ c.t }}</b><template v-else>{{ c.t }}</template></span>
                  </template>
                  <template v-else>{{ c }}</template>
                </td>
              </tr>
            </tbody>
            <tfoot v-if="modal.nota"><tr><td colspan="9" class="note">{{ modal.nota }}</td></tr></tfoot>
          </template>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, nextTick, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { PODE_VER_JORNADA, useSessao } from '../../composables/useSessao'
import HeHora from './HeHora.vue'
import { situacaoDoDia as situacao } from '../../utils/he/analise'
import { DIAS, dbr, dtD, fmt } from '../../utils/he/formato'
import { pctDaMeta, rotuloPct, situacaoDaMeta } from '../../utils/he/metas'

const modalCtl = inject('modalHE')
const modal = modalCtl.modal
const fechar = modalCtl.fechar
const he = inject('he')
const emit = defineEmits(['detalhe', 'banco'])
const botaoFechar = ref(null)
const pessoa = computed(() => (modal.tipo === 'detalhe' ? modal.colab : null))
const PARTES = [['Entrada', 'ent', '--ent'], ['Almoço', 'alm', '--alm'], ['Saída', 'sai', '--sai'], ['Faltas', 'fal', '--bad']]
// soma da coluna HE considerada (dia negativo abate), igual à HE do título
const totalConsiderada = computed(() => modal.dias.reduce((t, r) => t + (r.tot || 0), 0))
const metaPessoa = computed(() => {
  const c = modal.colab
  if (!c || he.periodo || !he.partesMeta.has(c.chapa)) return null
  const meta = Math.round(he.partesMeta.get(c.chapa))
  return { meta, pct: pctDaMeta(c.saldo, meta) }
})

watch(
  () => modal.aberto,
  a => {
    if (a) nextTick(() => botaoFechar.value?.focus())
  }
)

// a Escala abre no mês do fim do período, já na janela da pessoa
const router = useRouter()
const { temPermissao } = useSessao()
const podeVerEscala = computed(() => temPermissao(PODE_VER_JORNADA))
function irParaEscala() {
  const { chapa } = pessoa.value
  const ate = modal.dias.at(-1)?.data || he.d2
  fechar()
  router.push({ path: '/jornada', query: ate ? { mes: ate.slice(0, 7) } : {}, state: { pessoa: chapa } })
}

function irParaBanco(ch) {
  fechar()
  emit('banco', ch)
}

// batidas do dia; a que passou da meia-noite leva (+1)
const realizadas = p => {
  const virada = p.findIndex((x, i) => i > 0 && x < p[i - 1])
  return p.map((x, i) => (virada > 0 && i >= virada ? `${fmt(x)} (+1)` : fmt(x))).join(' · ') || '—'
}

// batidas previstas do dia (ENT1 · SAI1 · ENT2 · SAI2); sábado costuma ter só as duas primeiras
const previstas = s => {
  const a = [...(s || [])]
  while (a.length && !a[a.length - 1]) a.pop()
  return a.length ? a.map(fmt).join(' · ') : '—'
}
</script>

<style scoped>
.cab {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 8px;
}
.quem {
  flex: 1 1 320px;
  min-width: 0;
}
.cab h2 {
  margin: 0 0 2px;
  font-size: 18px;
}
.numeros {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 12px 0 0;
}
.numeros > div {
  flex: 1 1 130px;
  padding: 8px 12px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--card);
}
.numeros dt {
  font-size: 12px;
  color: var(--mut);
}
.numeros dd {
  margin: 0;
  font-size: 19px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}
.numeros .tag {
  display: inline-block;
  white-space: nowrap;
  vertical-align: 3px;
}
/* previstas e batidas numa linha só, quando couber */
.he-raiz #dt.detalhe td:nth-child(3),
.he-raiz #dt.detalhe td:nth-child(4) {
  min-width: 206px;
}
/* na tabela, cor suave: o vermelho cheio fica para quem passou da meta, no alto */
.he-raiz #dt .tag.bad {
  color: color-mix(in srgb, var(--bad) 80%, var(--ink));
  background: color-mix(in srgb, var(--bad) 11%, var(--card));
}
/* o total fica sempre à vista, mesmo com a lista de dias rolando */
.total td {
  position: sticky;
  bottom: 0;
  z-index: 1;
  background: var(--card);
  box-shadow: inset 0 2px 0 var(--accent);
}
</style>
