<template>
  <div ref="raiz" class="jn-raiz jn-config" :class="larguras">
    <main class="band">
      <div v-if="J.aviso.value" id="conn" class="msg">{{ J.aviso.value }}</div>
      <p v-if="!J.carregou.value" class="note">Carregando…</p>
      <JnTipos v-if="vista === 'tipos'" />
      <JnCadastro v-else-if="vista === 'cadastro'" />
    </main>
    <div v-if="J.pendentes.value" id="salvando" role="status" class="salvando">Salvando… aguarde antes de sair</div>
  </div>
</template>

<script setup>
// Tipos de equipe, horários, ciclos e colaboradores na escala: as mesmas tabelas da Jornada, dentro da Configuração
import { computed, onBeforeUnmount, onMounted, provide, ref } from 'vue'
import { useLarguraRaiz } from '../../composables/useLarguraRaiz'
import { useEspelhoRolagem } from '../../composables/useEspelhoRolagem'
import { criarJornada } from '../../composables/useJornada'
import JnCadastro from './JnCadastro.vue'
import JnTipos from './JnTipos.vue'

defineProps({ vista: { type: String, default: 'tipos' } })

const J = criarJornada()
provide('jornada', J)

const raiz = ref(null)
useEspelhoRolagem(raiz)
const larguras = useLarguraRaiz(raiz)
onMounted(() => {
  J.render()
  J.conectar()
})
onBeforeUnmount(() => {
  J.encerrar()
})
</script>

<style src="../../css/paginas/jornada.css"></style>
<style scoped>
.salvando {
  position: fixed;
  right: 16px;
  bottom: 16px;
  z-index: 999;
  padding: 8px 14px;
  border-radius: 8px;
  background: #333;
  color: #fff;
  font-weight: 600;
  box-shadow: 0 2px 8px #0006;
}
</style>
