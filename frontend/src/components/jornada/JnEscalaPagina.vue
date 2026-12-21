<template>
  <q-layout view="hHh Lpr lFf">
    <CabecalhoApp titulo="Controle de Jornada" :carregando="!J.carregou.value" @atualizar="J.reativar()" />

    <q-page-container>
      <q-page class="jn-pagina">
        <q-banner v-if="usuario?.somente_leitura" dense class="bg-amber-2 text-black">
          Acesso somente de consulta: o que for mudado nesta tela não é salvo.
        </q-banner>

        <div ref="raiz" class="jn-raiz" :class="larguras">
          <JnCabecalho :vista="vista" @vista="mudaVista" @exportar="exportar" />

          <main class="band">
            <div v-if="J.aviso.value" id="conn" class="msg">{{ J.aviso.value }}</div>
            <JnGrade v-if="vista === 'grade'" />
            <JnSobreaviso v-else-if="vista === 'sobreaviso'" />
            <JnRegras v-else-if="vista === 'regras'" />
          </main>

          <JnPopup />
          <div v-if="J.pendentes.value" id="salvando" role="status" class="salvando">Salvando… aguarde antes de sair</div>
        </div>
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, provide, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import CabecalhoApp from '../CabecalhoApp.vue'
import JnCabecalho from './JnCabecalho.vue'
import JnGrade from './JnGrade.vue'
import JnPopup from './JnPopup.vue'
import JnRegras from './JnRegras.vue'
import JnSobreaviso from './JnSobreaviso.vue'
import { useLarguraRaiz } from '../../composables/useLarguraRaiz'
import { useEspelhoRolagem } from '../../composables/useEspelhoRolagem'
import { criarJornada } from '../../composables/useJornada'
import { criarExporta } from '../../utils/jornada/exporta'
import { useSessao } from '../../composables/useSessao'

const route = useRoute()
const router = useRouter()
const { usuario } = useSessao()

const J = criarJornada()
provide('jornada', J)

const vista = computed(() => (['grade', 'sobreaviso', 'regras'].includes(route.query.v) ? route.query.v : 'grade'))
const mudaVista = v => router.replace({ query: { ...route.query, v: v === 'grade' ? undefined : v } })
function exportar(tipo) {
  J.render() // dados do momento
  const ex = criarExporta(J.X, J.M, J.EV.value, J.banner)
  try {
    if (tipo === 'xlsx') ex.baixa(ex.xlsxMes(), 'controle-jornada-' + J.X.mes + (J.X.PER ? '-' + J.X.PER.ini.slice(8) + 'a' + J.X.PER.fim.slice(8) : '') + '.xlsx')
    else if (tipo === 'justificativas') ex.relatorioJust()
    else ex.relatorioPdf()
  } catch (e) {
    J.banner('Não foi possível gerar o arquivo: ' + (e.message || e))
  }
}

// as regras de largura do estilo eram da janela do quadro antigo (iframe); aqui valem para o espaço da tela
const raiz = ref(null)
useEspelhoRolagem(raiz)
const larguras = useLarguraRaiz(raiz)
const antesDeSair = ev => {
  if (J.pendentes.value) {
    ev.preventDefault()
    ev.returnValue = ''
  }
}
onMounted(() => {
  window.addEventListener('beforeunload', antesDeSair)
  J.render()
  J.conectar()
})
onBeforeUnmount(() => {
  window.removeEventListener('beforeunload', antesDeSair)
  J.encerrar()
})
</script>

<style src="../../css/paginas/jornada.css"></style>
<style scoped>
.jn-pagina {
  min-height: 100%;
}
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
