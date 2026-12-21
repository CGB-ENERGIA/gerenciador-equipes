<template>
  <!-- Configuração da Jornada: feriados, início das equipes, tipos de equipe e colaboradores na escala -->
  <q-layout v-if="configurando" view="hHh Lpr lFf">
    <CabecalhoApp titulo="Configuração da Jornada" :carregando="false" @atualizar="versao += 1" />
    <q-page-container>
      <q-page>
        <ConfiguracaoJornada :key="versao" :inicial="route.query.aba === 'pessoas' ? 'pessoas' : 'feriados'" />
      </q-page>
    </q-page-container>
  </q-layout>

  <!-- Controle de Jornada: a Escala do mês, o Sobreaviso e as regras aplicadas -->
  <JnEscalaPagina v-else />
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import CabecalhoApp from '../components/CabecalhoApp.vue'
import ConfiguracaoJornada from '../components/jornada/ConfiguracaoJornada.vue'
import JnEscalaPagina from '../components/jornada/JnEscalaPagina.vue'
import { PODE_VER_JORNADA } from '../composables/useSessao'

definePage({ meta: { permissao: PODE_VER_JORNADA } })

const route = useRoute()
// a escala e a configuração são as duas subpáginas da Jornada no menu
const configurando = computed(() => ['configuracao', 'pessoas'].includes(route.query.aba))
const versao = ref(0)
</script>
