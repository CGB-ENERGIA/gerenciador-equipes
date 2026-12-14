<template>
  <nav ref="raiz" class="rail" :class="{ 'rail--mini': mini }" aria-label="Páginas">
    <div class="rail__lista">
      <template v-for="m in itens" :key="m.sec || m.nome">
        <div v-if="m.sec" class="rail__sec">{{ m.sec }}</div>

        <div v-else-if="m.paginas" class="grupo" :class="{ aberto: aberto === m.nome, atual: m.paginas.some(ehAtual) }">
          <button
            type="button"
            class="item grupo__topo"
            :title="m.nome"
            :aria-expanded="aberto === m.nome"
            @click.stop="abrirGrupo(m.nome)"
          >
            <span class="item__icone"><svg viewBox="0 0 24 24" aria-hidden="true" v-html="ICONES[m.icone]" /></span>
            <span class="item__texto"><b>{{ m.nome }}</b><small>{{ m.sub }}</small></span>
            <svg class="seta" viewBox="0 0 24 24" aria-hidden="true" v-html="ICONES.seta" />
          </button>
          <div v-show="aberto === m.nome && !mini" class="grupo__paginas">
            <button
              v-for="p in m.paginas"
              :key="p.rota"
              type="button"
              class="item item--sub"
              :aria-current="ehAtual(p) ? 'page' : undefined"
              @click="emit('navegar', p)"
            >
              <span class="item__icone"><svg viewBox="0 0 24 24" aria-hidden="true" v-html="ICONES[p.icone]" /></span>
              <span class="item__texto"><b>{{ p.nome }}</b><small>{{ p.sub }}</small></span>
            </button>
          </div>
        </div>

        <button
          v-else
          type="button"
          class="item"
          :title="m.nome"
          :aria-current="ehAtual(m) ? 'page' : undefined"
          @click="emit('navegar', m)"
        >
          <span class="item__icone"><svg viewBox="0 0 24 24" aria-hidden="true" v-html="ICONES[m.icone]" /></span>
          <span class="item__texto"><b>{{ m.nome }}</b><small>{{ m.sub }}</small></span>
        </button>
      </template>
    </div>

    <button v-if="podeFixar" type="button" class="item rail__fixar" @click.stop="emit('fixar')">
      <span class="item__icone">
        <svg viewBox="0 0 24 24" aria-hidden="true" v-html="recolhido ? ICONES.expandir : ICONES.recolher" />
      </span>
      <span class="item__texto"><b>{{ recolhido ? 'Expandir menu' : 'Recolher menu' }}</b></span>
    </button>
  </nav>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useSessao } from '../composables/useSessao'
import { ICONES, MENU } from '../utils/menu'

const props = defineProps({
  mini: { type: Boolean, default: false },
  recolhido: { type: Boolean, default: false },
  podeFixar: { type: Boolean, default: false }
})
const emit = defineEmits(['navegar', 'fixar', 'espiar', 'fechar'])

const route = useRoute()
const { temPermissao } = useSessao()

// só o que o nível alcança; área sem nenhuma página não mostra o título
const itens = computed(() => {
  const visiveis = MENU.filter(m => m.sec || temPermissao(m.permissao))
  return visiveis.filter((m, i) => !m.sec || (visiveis[i + 1] && !visiveis[i + 1].sec))
})

function ehAtual(pagina) {
  const [caminho, consulta] = pagina.rota.split('?')
  if (pagina.caminhos) return pagina.caminhos.includes(route.path)
  if (route.path !== caminho) return false
  if (caminho !== '/jornada') return true
  const naConfiguracao = ['configuracao', 'pessoas'].includes(route.query.aba)
  return naConfiguracao === Boolean(consulta)
}

const aberto = ref(MENU.find(m => m.paginas?.some(ehAtual))?.nome || '')
watch(
  () => route.fullPath,
  () => {
    const grupo = MENU.find(m => m.paginas?.some(ehAtual))
    if (grupo) aberto.value = grupo.nome
  }
)

function abrirGrupo(nome) {
  if (props.mini) {
    // recolhida: abre por cima do conteúdo
    aberto.value = nome
    emit('espiar')
  } else {
    aberto.value = aberto.value === nome ? '' : nome
  }
}

// clicar fora fecha o que abriu por cima
const raiz = ref(null)
const aoClicar = evento => {
  if (raiz.value && !raiz.value.contains(evento.target)) emit('fechar')
}
onMounted(() => document.addEventListener('click', aoClicar))
onBeforeUnmount(() => document.removeEventListener('click', aoClicar))
</script>

<style scoped>
.rail {
  display: flex;
  flex-direction: column;
  gap: 6px;
  height: 100%;
  padding: 12px 10px 10px;
}
.rail__lista {
  flex: 1;
  min-height: 0;
  display: grid;
  gap: 2px;
  align-content: start;
  overflow: hidden auto;
  scrollbar-width: thin;
  scrollbar-color: rgba(255, 255, 255, 0.18) transparent;
}
.item {
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr) auto;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 46px;
  padding: 5px 8px 5px 4px;
  border: 1px solid transparent;
  border-radius: 14px;
  background: none;
  color: #fff;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: background 0.18s;
}
.item:hover {
  background: rgba(255, 255, 255, 0.08);
}
.item__icone {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  display: grid;
  place-items: center;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.14);
}
svg {
  width: 19px;
  height: 19px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.8;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.item__texto {
  min-width: 0;
  white-space: nowrap;
}
.item__texto b,
.item__texto small {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
}
.item__texto b {
  font-size: 13.5px;
  font-weight: 700;
  line-height: 1.25;
}
.item__texto small {
  font-size: 11.5px;
  line-height: 1.3;
  color: rgba(255, 228, 234, 0.62);
}
.rail__sec {
  margin: 8px 0 2px;
  padding: 12px 8px 4px;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(255, 228, 234, 0.55);
  white-space: nowrap;
}
.seta {
  width: 16px;
  height: 16px;
  color: rgba(255, 255, 255, 0.55);
  transition: transform 0.2s;
}
.grupo.aberto .seta {
  transform: rotate(180deg);
}
.grupo.atual > .grupo__topo .item__icone,
.grupo.aberto > .grupo__topo .item__icone {
  background: linear-gradient(135deg, #b0283f, #8d1d31);
  border-color: rgba(255, 255, 255, 0.25);
  box-shadow: 0 6px 16px rgba(176, 40, 63, 0.35);
}
.grupo__paginas {
  display: grid;
  gap: 2px;
  margin: 2px 0 6px 18px;
  padding-left: 10px;
  border-left: 2px solid rgba(255, 255, 255, 0.14);
}
.item--sub {
  grid-template-columns: 30px minmax(0, 1fr) auto;
  min-height: 40px;
}
.item--sub .item__icone {
  width: 30px;
  height: 30px;
}
.item[aria-current='page'] {
  background: rgba(255, 255, 255, 0.14);
  border-color: rgba(255, 255, 255, 0.16);
  box-shadow:
    inset 3px 0 0 #ff9fb3,
    0 8px 20px rgba(0, 0, 0, 0.18);
}
.item[aria-current='page'] .item__icone {
  background: #fff;
  color: #711424;
  border-color: #fff;
}
.rail__fixar {
  flex: none;
  background: rgba(255, 255, 255, 0.08);
  border-color: rgba(255, 255, 255, 0.14);
}

/* recolhida: só os ícones */
.rail--mini {
  padding-inline: 8px;
}
.rail--mini .item__texto,
.rail--mini .seta {
  display: none;
}
.rail--mini .item {
  grid-template-columns: 36px;
  justify-content: center;
  padding: 5px 0;
}
.rail--mini .rail__sec {
  font-size: 0;
  padding: 0;
  margin: 8px 8px 6px;
}
</style>
