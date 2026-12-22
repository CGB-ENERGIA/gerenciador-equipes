import { defineRouter } from '#q-app'
import { routes, handleHotUpdate } from 'vue-router/auto-routes'
import {
  createMemoryHistory,
  createRouter,
  createWebHashHistory,
  createWebHistory
} from 'vue-router'

import { useSessao } from '../composables/useSessao'

export const ROTA_LOGIN = '/login'
export const ROTA_SEM_ACESSO = '/sem-acesso'
export const ROTA_NOVA_SENHA = '/nova-senha'

/*
 * If not building with SSR mode, you can
 * directly export the Router instantiation;
 *
 * The function below can be async too; either use
 * async/await or return a Promise which resolves
 * with the Router instance.
 */

export default defineRouter((/* { store, ssrContext } */) => {
  const createHistory = import.meta.env.QUASAR_SERVER
    ? createMemoryHistory
    : import.meta.env.QUASAR_VUE_ROUTER_MODE === 'history'
      ? createWebHistory
      : createWebHashHistory

  const Router = createRouter({
    scrollBehavior: () => ({ left: 0, top: 0 }),
    routes,

    // Leave this as is and make changes in quasar.conf.js instead!
    // quasar.conf.js -> build -> vueRouterMode
    // quasar.conf.js -> build -> publicPath
    history: createHistory(import.meta.env.QUASAR_VUE_ROUTER_BASE)
  })

  // enable HMR for it
  if (import.meta.hot) {
    handleHotUpdate(Router)
  }

  // Sem sessão, só a tela de login abre. Com sessão, /login redireciona para
  // o início — não faz sentido ver o formulário já logado.
  Router.beforeEach(async destino => {
    const { garantirSessao, temPermissao } = useSessao()
    const usuario = await garantirSessao()

    if (destino.path === ROTA_LOGIN) {
      return usuario ? { path: '/' } : true
    }

    if (!usuario) {
      // guarda o destino para voltar até ele depois de entrar
      return { path: ROTA_LOGIN, query: { destino: destino.fullPath } }
    }

    // senha temporária (reset pelo Administrador): só abre a tela de cadastrar a nova
    if (usuario.trocar_senha) {
      return destino.path === ROTA_NOVA_SENHA ? true : { path: ROTA_NOVA_SENHA }
    }
    if (destino.path === ROTA_NOVA_SENHA) {
      return { path: '/' }
    }

    const exigida = destino.meta?.permissao

    if (exigida && !temPermissao(exigida)) {
      // o início também exige permissão: mandar para ele de novo não teria fim
      if (destino.path === '/') {
        // sem Resumo, mas com os Indiretos (conta Direta ainda sem vínculo)
        return { path: temPermissao('ver_indiretos') ? '/alocacao-indiretos' : ROTA_SEM_ACESSO }
      }
      return { path: '/' }
    }

    // página ainda em liberação gradual: só o Administrador (nível que ignora
    // vínculos) abre, independente das permissões do nível
    if (destino.meta?.somenteAdministrador && !usuario.ignora_vinculos) {
      return { path: '/' }
    }

    return true
  })

  return Router
})
