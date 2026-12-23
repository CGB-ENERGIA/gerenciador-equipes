<template>
  <div>
    <div class="rolagem">
      <table class="tabela">
        <thead>
          <tr>
            <th scope="col" class="fixa">{{ titulo }}</th>
            <th v-for="c in colunas" :key="c.chave" scope="col" class="numero" :class="c.cor" :aria-sort="ordem.por === c.chave ? (ordem.sobe ? 'ascending' : 'descending') : 'none'">
              <button type="button" :class="{ ativa: ordem.por === c.chave }" :title="c.inteiro" @click="ordenarPor(c.chave)">
                {{ c.rotulo }}<q-icon :name="ordem.por === c.chave && ordem.sobe ? 'arrow_upward' : 'arrow_downward'" size="14px" aria-hidden="true" />
              </button>
            </th>
            <th scope="col" class="tendencia">Por dia</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(l, i) in visiveis" :key="l.chave">
            <th scope="row" class="fixa">
              <component :is="l.chave ? 'button' : 'span'" :type="l.chave ? 'button' : undefined" class="nome" @click="l.chave && $emit('abrir', l)">
                <span class="posicao">{{ i + 1 }}</span>
                <span>{{ l.nome }}<small v-if="porPessoa">chapa {{ l.chave }}</small></span>
              </component>
            </th>
            <td class="numero total">
              <b>{{ milhar(l.n) }}</b>
              <span class="trilho" aria-hidden="true"><span :style="{ width: l.largura + '%' }" /></span>
            </td>
            <td class="numero">{{ l.parte || '&lt;1' }}%</td>
            <td v-if="!porPessoa" class="numero">{{ milhar(l.pessoas) }}</td>
            <td v-for="m in motivos" :key="m.codigo" class="numero calor" :class="{ outro: !m.grave }" :style="{ '--forca': forca(l, m.codigo) }">{{ l.motivos[m.codigo] ? milhar(l.motivos[m.codigo]) : '–' }}</td>
            <td class="tendencia"><MiniLinha :valores="l.serie" /></td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="rodape">
      <span>Os artigos da CLT vêm primeiro. Vinho é motivo grave, amarelo são os outros. Quanto mais forte a cor, maior o número dentro da coluna. Clique no título da coluna para ordenar.</span>
      <q-btn v-if="linhas.length > POR_VEZ" flat dense no-caps color="primary" class="tabela__acao" :label="todas ? `Mostrar só ${POR_VEZ}` : `Mostrar todos (${milhar(linhas.length)})`" @click="todas = !todas" />
    </div>
  </div>
</template>

<script setup>
// Quem mais gera alerta, com cada motivo numa coluna pintada pela intensidade
import { computed, reactive, ref } from 'vue'
import MiniLinha from './MiniLinha.vue'

const POR_VEZ = 10
const props = defineProps({
  titulo: { type: String, required: true },
  linhas: { type: Array, required: true },
  motivos: { type: Array, required: true }, // [{ codigo, curto, nome, grave }]
  porPessoa: { type: Boolean, default: false }
})
defineEmits(['abrir'])

const milhar = n => n.toLocaleString('pt-BR')
const todas = ref(false)
const ordem = reactive({ por: 'n', sobe: false })
const colunas = computed(() => [
  { chave: 'n', rotulo: 'Total', inteiro: 'Total de ocorrências' },
  { chave: 'parte', rotulo: '%', inteiro: 'Parte do total de ocorrências' },
  ...(props.porPessoa ? [] : [{ chave: 'pessoas', rotulo: 'Pessoas', inteiro: 'Pessoas com alerta' }]),
  ...props.motivos.map(m => ({ chave: `m:${m.codigo}`, rotulo: m.curto, inteiro: m.nome, cor: ['motivo', { outro: !m.grave }] }))
])
const valor = (l, chave) => (chave.startsWith('m:') ? l.motivos[chave.slice(2)] || 0 : l[chave])
// a coluna escolhida pode sumir ao trocar o agrupamento: aí vale o total
const por = computed(() => (colunas.value.some(c => c.chave === ordem.por) ? ordem.por : 'n'))
const visiveis = computed(() => {
  const lista = [...props.linhas].sort((a, b) => (valor(b, por.value) - valor(a, por.value)) * (ordem.sobe ? -1 : 1) || b.n - a.n)
  return todas.value ? lista : lista.slice(0, POR_VEZ)
})
function ordenarPor(chave) {
  ordem.sobe = ordem.por === chave && !ordem.sobe
  ordem.por = chave
}
const maiores = computed(() => Object.fromEntries(props.motivos.map(m => [m.codigo, Math.max(1, ...props.linhas.map(l => l.motivos[m.codigo] || 0))])))
const forca = (l, codigo) => {
  const n = l.motivos[codigo] || 0
  return n ? `${Math.round(8 + (42 * n) / maiores.value[codigo])}%` : '0%'
}
</script>

<style scoped>
.rolagem {
  max-height: 620px;
  overflow: auto;
}
.tabela {
  width: 100%;
  border-collapse: separate;
  border-spacing: 2px;
  font-size: 13.5px;
}
th,
td {
  height: 44px;
  padding: 4px 6px;
}
thead th {
  position: sticky;
  z-index: 2;
  top: 0;
  background: var(--superficie);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.2;
  color: var(--tinta-fraca);
  text-align: left;
  vertical-align: bottom;
}
thead button {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 1px;
  min-height: 36px;
  padding: 0;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: right;
  cursor: pointer;
}
thead button .q-icon {
  opacity: 0;
}
thead button:hover .q-icon {
  opacity: 0.5;
}
thead button.ativa {
  color: var(--tinta);
}
thead button.ativa .q-icon {
  opacity: 1;
}
/* o título do motivo tem a cor do indicador: vinho nos graves, amarelo nos outros */
thead .motivo {
  border-radius: 6px;
  background: #a3283f;
  color: #fff;
}
thead .motivo.outro {
  background: var(--outro);
  color: #241500;
}
thead .motivo button {
  width: 100%;
  color: inherit;
}
.fixa {
  position: sticky;
  z-index: 1;
  left: 0;
  min-width: 170px;
  max-width: 260px;
  background: var(--superficie);
  text-align: left;
  font-weight: 500;
}
thead .fixa {
  z-index: 3;
}
.nome {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 36px;
  padding: 0;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  line-height: 1.25;
  text-align: left;
}
button.nome {
  cursor: pointer;
}
button.nome:hover {
  text-decoration: underline;
}
.nome small {
  display: block;
  color: var(--tinta-fraca);
}
button:focus-visible {
  outline: 3px solid #1e6fd9;
  border-radius: 6px;
}
.posicao {
  flex: none;
  width: 22px;
  text-align: right;
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  color: var(--tinta-fraca);
}
.numero {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.total {
  min-width: 68px;
}
.trilho {
  display: block;
  height: 4px;
  margin-top: 3px;
  border-radius: 2px;
  background: var(--trilho);
}
.trilho span {
  display: block;
  height: 100%;
  border-radius: 2px;
  background: var(--tinta-fraca);
}
.calor {
  min-width: 50px;
  border-radius: 6px;
  background: color-mix(in srgb, var(--grave) var(--forca), transparent);
}
.calor.outro {
  background: color-mix(in srgb, var(--outro) var(--forca), transparent);
}
.tendencia {
  width: 90px;
  min-width: 76px;
}
tbody tr:hover .fixa,
tbody tr:hover td:not(.calor) {
  background: var(--superficie-2);
}
.rodape {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--tinta-fraca);
}
.body--dark .tabela__acao {
  color: var(--marca-texto) !important;
}
@media (max-width: 599px) {
  .fixa {
    min-width: 130px;
    max-width: 150px;
  }
}
</style>
