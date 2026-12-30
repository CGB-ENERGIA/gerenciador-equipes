<template>
  <!-- quantas pessoas têm cada alerta: quatro grupos fixos, lado a lado, e clicar num alerta filtra a tela -->
  <div class="alertas">
    <button type="button" class="alertas__titulo" :aria-expanded="aberto" @click="alternar">
      <q-icon name="expand_more" size="22px" class="alertas__seta" :class="{ fechada: !aberto }" aria-hidden="true" />
      {{ titulo }}
      <small>{{ aberto ? 'clique num alerta para ver só quem tem' : 'mostrar' }}</small>
    </button>
    <div v-if="aberto" class="grupos">
      <div v-for="g in grupos" :key="g.titulo" class="grupo" :class="`grupo--${g.tom}`" role="group" :aria-label="g.titulo">
        <span class="grupo__titulo">{{ g.titulo }}</span>
        <button
          v-for="c in g.itens"
          :key="c.codigo"
          type="button"
          class="alerta"
          :class="{ escolhido: c.n && combina(c.codigo), apagado: escolhido && !combina(c.codigo) }"
          :disabled="!c.n"
          :aria-pressed="combina(c.codigo)"
          :title="artigos?.[c.codigo]"
          @click="$emit('escolher', escolhido === c.codigo ? '' : c.codigo)"
        >
          <span>{{ nome(c.codigo) }}</span>
          <b>{{ c.n }}</b>
        </button>
      </div>
    </div>
    <!-- recolhido, o que está filtrando a tela continua à vista -->
    <q-chip v-else-if="escolhido" removable color="primary" text-color="white" @remove="$emit('escolher', '')">
      {{ escolhido === 'graves' ? 'Alertas graves' : nome(escolhido) }}
    </q-chip>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { gruposDeAlerta, NOMES_CURTOS } from '../../utils/ponto/folga'

const props = defineProps({
  codigos: { type: Array, required: true }, // [{ codigo, n }]
  escolhido: { type: String, default: '' },
  artigos: { type: Object, default: () => ({}) },
  graves: { type: Set, required: true },
  titulo: { type: String, default: 'Alertas' }
})
defineEmits(['escolher'])

const CHAVE = 'ponto-diario-alertas-fechados'
const aberto = ref(true)
try {
  aberto.value = localStorage.getItem(CHAVE) !== '1'
} catch { /* navegador sem localStorage: começa aberto */ }
function alternar() {
  aberto.value = !aberto.value
  try {
    localStorage.setItem(CHAVE, aberto.value ? '0' : '1')
  } catch { /* só não fica guardado */ }
}

const nome = c => NOMES_CURTOS[c] || props.artigos?.[c] || c
const combina = c => (props.escolhido === 'graves' ? props.graves.has(c) : c === props.escolhido)
const grupos = computed(() => gruposDeAlerta(props.codigos))
</script>

<style scoped>
.alertas__titulo {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px 4px 0;
  border: 0;
  background: none;
  font: inherit;
  font-weight: 700;
  text-align: left;
  color: var(--tinta);
  cursor: pointer;
}
.alertas__titulo small {
  margin-left: 4px;
  font-size: 12px;
  font-weight: 400;
  color: var(--tinta-fraca);
}
.alertas__seta {
  transition: transform 250ms cubic-bezier(0.22, 1, 0.36, 1);
}
.alertas__seta.fechada {
  transform: rotate(-90deg);
}
.grupos {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(205px, 1fr));
  gap: 12px 20px;
  padding: 4px 0 6px;
}
.grupo {
  --tom: #a0620c;
  --fundo: #ffe0b2;
  --texto: #7a3500;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.grupo--grave {
  --tom: #b3261e;
  --fundo: #ffcdd2;
  --texto: #9b1414;
}
.grupo--info {
  --tom: #1f5f8b;
  --fundo: #bbdefb;
  --texto: #0d47a1;
}
body.body--dark .grupo {
  --fundo: #5a3a0a;
  --texto: #ffe0b2;
}
body.body--dark .grupo--grave {
  --fundo: #6b1c1c;
  --texto: #ffdadd;
}
body.body--dark .grupo--info {
  --fundo: #173f66;
  --texto: #d3e9fd;
}
.grupo__titulo {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 0 8px 5px;
  margin-bottom: 3px;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--tinta-fraca);
  border-bottom: 1px solid rgba(128, 128, 128, 0.28);
}
.grupo__titulo::before {
  content: '';
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--tom);
}
.alerta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-height: 29px;
  padding: 2px 8px;
  /* a borda invisível separa uma cor da outra sem mudar a altura da linha */
  border: solid transparent;
  border-width: 1px 0;
  border-radius: 7px;
  background: var(--fundo) padding-box;
  font: inherit;
  font-size: 13.5px;
  text-align: left;
  color: var(--texto);
  cursor: pointer;
}
.alerta b {
  font-variant-numeric: tabular-nums;
}
.alerta:hover:not(:disabled) {
  background-color: color-mix(in srgb, var(--tom) 22%, var(--fundo));
}
.alerta:focus-visible,
.alertas__titulo:focus-visible {
  outline: 2px solid var(--marca-texto);
  outline-offset: 1px;
}
.alerta:disabled {
  opacity: 0.55;
  cursor: default;
}
.alerta:disabled b {
  font-weight: 400;
}
.alerta.apagado {
  opacity: 0.55;
}
.alerta.escolhido,
.alerta.escolhido:hover {
  background-color: var(--tom);
  color: #fff;
}
@media (max-width: 599px) {
  .alertas__titulo small {
    display: none;
  }
  .grupos {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
  }
  .alerta {
    min-height: 40px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .alertas__seta {
    transition: none;
  }
}
</style>
