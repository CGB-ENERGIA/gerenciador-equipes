import { defineRouter } from '#q-app'
import { Dialog } from 'quasar'
import { routes, handleHotUpdate } from 'vue-router/auto-routes'
import {
  createMemoryHistory,
  createRouter,
  createWebHashHistory,
  createWebHistory
} from 'vue-router'

import { useSessao } from '../composables/useSessao'
import { deveRecarregar, telaNaoCarregou } from '../utils/versao'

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

    return true
  })

  // O sistema foi publicado com esta aba aberta: recarrega já na tela que a pessoa pediu
  Router.onError((erro, destino) => {
    if (!telaNaoCarregou(erro)) return
    if (deveRecarregar(window.sessionStorage, Date.now(), navigator.onLine)) {
      window.history.replaceState(null, '', Router.resolve(destino.fullPath).href)
      window.location.reload()
      return
    }
    Dialog.create({
      title: 'A tela não abriu',
      message: 'Confira a internet e atualize a página (tecla F5). O que você salvou continua salvo.'
    })
  })

  return Router
})
