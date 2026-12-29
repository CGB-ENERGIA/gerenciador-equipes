<template>
  <div class="fundo" @click.self="emit('fechar')">
    <!-- o mesmo motivo para vários dias -->
    <form v-if="caixa.tipo === 'motivo'" class="caixa" role="dialog" aria-modal="true" aria-label="Informar motivo" @submit.prevent="motivo" @keydown.esc="emit('fechar')">
      <h3>Informar motivo</h3>
      <p class="note">O mesmo motivo vai para {{ caixa.itens.length === 1 ? 'o dia' : 'os ' + caixa.itens.length + ' dias' }} sem motivo das pessoas selecionadas.</p>
      <label for="meMotivo">Motivo</label>
      <textarea id="meMotivo" ref="campo" v-model="texto" rows="4" />
      <p v-if="erro" class="erro" role="alert">{{ erro }}</p>
      <div class="acoes">
        <button type="button" @click="emit('fechar')">Cancelar</button>
        <button type="submit" class="pri" :disabled="!texto.trim() || salvando">{{ salvando ? 'Salvando…' : 'Salvar motivo' }}</button>
      </div>
    </form>

    <!-- congelar o mês (Administrador) -->
    <form v-else class="caixa" role="dialog" aria-modal="true" aria-label="Congelar escala" @submit.prevent="congelar" @keydown.esc="emit('fechar')">
      <h3>Congelar escala</h3>
      <label for="meMes">Qual mês congelar?</label>
      <select id="meMes" ref="campo" v-model="mes" :disabled="salvando">
        <option v-for="m in meses" :key="m.v" :value="m.v">{{ m.t }}{{ congelados[m.v] ? ' (congelado em ' + br(congelados[m.v]) + ')' : '' }}</option>
      </select>
      <p v-if="!previa && !erro" class="note">Conferindo a escala de {{ nomeMes }}…</p>
      <template v-if="previa">
        <p>A escala de <b>{{ mil(previa.pessoas) }}</b> pessoas, como está agora, passa a ser o previsto de {{ nomeMes }}. Dali em diante, toda alteração conta como mudança.</p>
        <p v-if="refaz" class="aviso">Este mês já foi congelado em {{ brHora(previa.versoes[0].em) }}. O previsto será trocado e a contagem de mudanças recomeça. A versão anterior fica guardada para consulta.</p>
        <p v-if="mes <= hoje.slice(0, 7)" class="aviso">{{ nomeMes }} já começou. O que mudou antes de agora entra no previsto e não aparece como mudança.</p>
        <p v-if="!previa.falta.length" class="pronto">Todas as escalas de {{ nomeMes }} estão preenchidas.</p>
        <template v-else>
          <p v-if="emBranco" class="aviso">Ainda há {{ mil(emBranco) }}{{ emBranco === 1 ? ' dia em branco' : ' dias em branco' }}. Se forem preenchidos depois do congelamento, contam como mudança.</p>
          <p v-if="semEscala" class="aviso">{{ semEscala }}{{ semEscala === 1 ? ' pessoa está' : ' pessoas estão' }} sem escala montada. A primeira escala que receberem vira o previsto delas.</p>
          <div class="scroll lista">
            <table>
              <thead><tr><th>Equipe</th><th>Pessoas com dia em branco</th><th>Dias em branco</th><th>Sem escala</th></tr></thead>
              <tbody><tr v-for="x in previa.falta" :key="x.equipe"><td>{{ x.equipe }}</td><td class="n">{{ x.pessoas || '–' }}</td><td class="n">{{ x.dias || '–' }}</td><td class="n">{{ x.sem_escala || '–' }}</td></tr></tbody>
            </table>
          </div>
        </template>
        <template v-if="refaz">
          <label for="meMotivo">Justificativa</label>
          <textarea id="meMotivo" v-model="texto" rows="3" />
        </template>
      </template>
      <p v-if="erro" class="erro" role="alert">{{ erro }}</p>
      <div class="acoes">
        <button type="button" @click="emit('fechar')">Cancelar</button>
        <button type="submit" class="pri" :disabled="!previa || salvando || (refaz && !texto.trim())">{{ salvando ? 'Congelando…' : (refaz ? 'Congelar de novo ' : 'Congelar ') + nomeMes }}</button>
      </div>
    </form>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { br, brHora, mesSugerido, salvarMotivo } from '../../utils/jornada/mudancas.js'

const props = defineProps({
  caixa: { type: Object, required: true }, // { tipo: 'motivo', itens } | { tipo: 'congelar' }
  meses: { type: Array, required: true }, // [{ v: 'AAAA-MM', t: nome }]
  hoje: { type: String, required: true }
})
const emit = defineEmits(['fechar', 'salvo'])

const texto = ref('')
const erro = ref('')
const salvando = ref(false)
const campo = ref(null)
const previa = ref(null)
const refaz = computed(() => !!previa.value?.versoes.length)
const mil = n => n.toLocaleString('pt-BR')
const soma = campo => previa.value.falta.reduce((s, x) => s + x[campo], 0)
const emBranco = computed(() => soma('dias'))
const semEscala = computed(() => soma('sem_escala'))
const mes = ref('')
const congelados = ref({})
const nomeMes = computed(() => props.meses.find(m => m.v === mes.value)?.t || '')

async function chamar(url, corpo) {
  const r = await fetch(url, corpo ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(corpo) } : { cache: 'no-store' })
  const d = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(d.erro || 'Não foi possível concluir. Tente de novo.')
  return d
}
async function enviar(fn, texto, mesNovo) {
  salvando.value = true
  erro.value = ''
  try {
    emit('salvo', texto(await fn()), mesNovo)
  } catch (e) {
    erro.value = e.message
  } finally {
    salvando.value = false
  }
}
const motivo = () => enviar(() => salvarMotivo(texto.value, props.caixa.itens), () => 'Motivo salvo.')
const congelar = () => enviar(
  () => chamar('/api/mudancas-escala/congelar', { mes: mes.value, versao: previa.value.versoes[0]?.versao || 0, justificativa: texto.value }),
  d => nomeMes.value + ' congelado: ' + d.pessoas + ' pessoas.', mes.value)

// trocou o mês: confere de novo antes de liberar o botão
watch(mes, async m => {
  previa.value = null
  erro.value = ''
  try {
    const d = await chamar('/api/mudancas-escala/previa?mes=' + m)
    if (m === mes.value) previa.value = d
  } catch (e) {
    if (m === mes.value) erro.value = e.message
  }
})

onMounted(async () => {
  if (props.caixa.tipo === 'congelar') {
    try {
      congelados.value = (await chamar('/api/mudancas-escala/meses')).congelados
      mes.value = mesSugerido(props.hoje, props.meses.map(m => m.v), congelados.value)
    } catch (e) {
      erro.value = e.message
    }
  }
  await nextTick()
  campo.value?.focus()
})
</script>

<style scoped>
.caixa label {
  display: block;
  margin: 12px 0 4px;
  font-weight: 700;
}
textarea {
  width: 100%;
  resize: vertical;
}
.fundo {
  position: fixed;
  inset: 0;
  z-index: 6000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(0, 0, 0, 0.45);
}
.caixa {
  width: min(560px, 100%);
  max-height: 92vh;
  overflow: auto;
  padding: 18px;
  border-radius: 12px;
  background: var(--surface);
  color: var(--ink);
}
.caixa p {
  margin: 8px 0;
}
.lista {
  max-height: 210px;
  overflow: auto;
}
.lista table {
  width: 100%;
}
.lista .n {
  text-align: center;
}
.caixa select {
  width: 100%;
}
.pronto {
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--panel);
  font-weight: 700;
}
.aviso {
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--par-soft);
  color: var(--par);
}
.erro {
  color: var(--nao);
  font-weight: 700;
}
.pri:not(:disabled) {
  background: var(--accent-bg) !important;
  border-color: var(--accent-bg) !important;
  color: #fff !important;
}
.acoes {
  display: flex;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
}
</style>
