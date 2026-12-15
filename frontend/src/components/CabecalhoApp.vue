<template>
  <q-header class="topo text-white">
    <q-toolbar class="topo__barra">
      <q-btn
        flat
        class="topo__btn"
        icon="menu"
        :aria-label="menuAberto && !recolhidoEfetivo ? 'Recolher menu' : 'Abrir menu'"
        @click.stop="alternarMenu"
      />

      <img class="topo__logo" src="/icons/logo-cabecalho.png" alt="CGB Energia" />

      <div class="topo__titulo">
        <p>Gerenciador de Equipes</p>
        <h1>{{ titulo }}</h1>
      </div>

      <q-space />

      <q-btn flat class="topo__btn" icon="refresh" aria-label="Atualizar" :loading="carregando" @click="emit('atualizar')">
        <q-tooltip>Atualizar</q-tooltip>
      </q-btn>

      <q-btn
        flat
        class="topo__btn"
        :icon="modoNoturno ? 'light_mode' : 'dark_mode'"
        :aria-label="modoNoturno ? 'Ativar modo claro' : 'Ativar modo noturno'"
        @click="alternarModoNoturno"
      >
        <q-tooltip>{{ modoNoturno ? 'Modo claro' : 'Modo noturno' }}</q-tooltip>
      </q-btn>

      <!-- ============================================== -->
      <!-- USUÁRIO LOGADO -->
      <!-- ============================================== -->

      <q-btn-dropdown
        v-if="usuario"
        flat
        no-caps
        auto-close
        class="topo__btn"
        :label="$q.screen.gt.xs ? usuario.usuario : undefined"
        icon="account_circle"
        aria-label="Conta"
      >
        <q-list>
          <q-item>
            <q-item-section>
              <q-item-label class="text-weight-medium">
                {{ usuario.nome }}
              </q-item-label>
              <q-item-label caption>{{ usuario.nivel_rotulo }}</q-item-label>
            </q-item-section>
          </q-item>

          <q-separator />

          <q-item v-close-popup clickable @click="abrirAjuda">
            <q-item-section avatar>
              <q-icon name="help_outline" />
            </q-item-section>
            <q-item-section>Ajuda</q-item-section>
          </q-item>

          <q-separator />

          <q-item v-close-popup clickable @click="abrirTrocaSenha">
            <q-item-section avatar>
              <q-icon name="key" />
            </q-item-section>
            <q-item-section>Trocar minha senha</q-item-section>
          </q-item>

          <q-item v-close-popup clickable @click="encerrar">
            <q-item-section avatar>
              <q-icon name="logout" />
            </q-item-section>
            <q-item-section>Sair</q-item-section>
          </q-item>
        </q-list>
      </q-btn-dropdown>
    </q-toolbar>
  </q-header>

  <!-- 68 px recolhido, 292 px aberto; até 1000 px vira gaveta por cima -->
  <q-drawer
    v-model="menuAberto"
    show-if-above
    side="left"
    :width="292"
    :mini="recolhidoEfetivo && !espiando"
    :mini-width="68"
    :mini-to-overlay="recolhidoEfetivo"
    :breakpoint="LARGURA_MENU_FIXO - 1"
    class="menu-lateral"
  >
    <MenuLateral
      :mini="recolhidoEfetivo && !espiando"
      :recolhido="recolhido"
      :pode-fixar="$q.screen.width >= LARGURA_MENU_FIXO"
      @navegar="navegar"
      @fixar="fixar"
      @espiar="espiando = true"
      @fechar="espiando = false"
    />
  </q-drawer>

  <!-- ================================================== -->
  <!-- TROCA DE SENHA -->
  <!-- ================================================== -->

  <q-dialog v-model="dialogSenha">
    <q-card style="width: 100%; max-width: 380px">
      <q-card-section class="row items-center q-pb-sm">
        <div class="text-h6">Trocar minha senha</div>
        <q-space />
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>

      <q-separator />

      <q-card-section class="q-gutter-md">
        <q-banner v-if="erroSenha" dense class="bg-red-1 text-negative" rounded>
          {{ erroSenha }}
        </q-banner>

        <q-banner v-if="okSenha" dense class="bg-green-1 text-positive" rounded>
          {{ okSenha }}
        </q-banner>

        <q-input
          v-model="senhaAtual"
          outlined
          dense
          type="password"
          autocomplete="current-password"
          label="Senha atual"
        />

        <q-input
          v-model="senhaNova"
          outlined
          dense
          type="password"
          autocomplete="new-password"
          label="Nova senha"
          hint="Mínimo de 6 caracteres"
        />

        <q-input
          v-model="senhaConfirma"
          outlined
          dense
          type="password"
          autocomplete="new-password"
          label="Repita a nova senha"
        />
      </q-card-section>

      <q-separator />

      <q-card-actions align="right">
        <q-btn v-close-popup flat label="Cancelar" />
        <q-btn
          color="primary"
          label="Salvar"
          :loading="salvandoSenha"
          :disable="!senhaAtual || !senhaNova || !senhaConfirma"
          @click="salvarSenha"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useQuasar } from 'quasar'
import { LARGURA_MENU_FIXO, useMenuLateral } from '../composables/useMenuLateral'
import MenuLateral from './MenuLateral.vue'

import { useRouter } from 'vue-router'
import { useModoNoturno } from '../composables/useModoNoturno'
import { useSessao } from '../composables/useSessao'

defineProps({
  titulo: {
    type: String,
    required: true
  },
  carregando: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['atualizar'])

const $q = useQuasar()
const { menuAberto, recolhido } = useMenuLateral()

// recolher (só ícones) vale para o computador; no celular o menu abre inteiro
const recolhidoEfetivo = computed(() => recolhido.value && $q.screen.width >= LARGURA_MENU_FIXO)

// recolhida, clicar num grupo abre por cima até clicar fora
const espiando = ref(false)

function fixar() {
  espiando.value = false
  recolhido.value = !recolhido.value
}

function alternarMenu() {
  espiando.value = false
  if ($q.screen.width >= LARGURA_MENU_FIXO) {
    if (!menuAberto.value) {
      menuAberto.value = true
      recolhido.value = false
    } else {
      recolhido.value = !recolhido.value
    }
  } else {
    menuAberto.value = !menuAberto.value
  }
}

const router = useRouter()
const { modoNoturno, alternarModoNoturno, restaurarModoNoturno } = useModoNoturno()
const { usuario, sair } = useSessao()

function navegar(pagina) {
  espiando.value = false
  if ($q.screen.width < LARGURA_MENU_FIXO) {
    menuAberto.value = false
  }
  router.push(pagina.rota)
}

async function encerrar() {
  await sair()
  router.replace('/login')
}

function abrirAjuda() {
  window.open('/ajuda.html', '_blank', 'noopener')
}

// ============================================================
// TROCA DE SENHA
// ============================================================

const dialogSenha = ref(false)
const senhaAtual = ref('')
const senhaNova = ref('')
const senhaConfirma = ref('')
const salvandoSenha = ref(false)
const erroSenha = ref('')
const okSenha = ref('')

function abrirTrocaSenha() {
  senhaAtual.value = ''
  senhaNova.value = ''
  senhaConfirma.value = ''
  erroSenha.value = ''
  okSenha.value = ''
  dialogSenha.value = true
}

async function salvarSenha() {
  erroSenha.value = ''
  okSenha.value = ''

  if (senhaNova.value !== senhaConfirma.value) {
    erroSenha.value = 'A nova senha e a repetição não conferem.'
    return
  }

  salvandoSenha.value = true

  try {
    const resposta = await fetch('/api/minha-senha', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        senha_atual: senhaAtual.value,
        senha_nova: senhaNova.value
      })
    })

    const dados = await resposta.json()

    if (!resposta.ok || dados.erro) {
      throw new Error(dados.erro || 'Não foi possível alterar a senha.')
    }

    okSenha.value = 'Senha alterada.'
    senhaAtual.value = ''
    senhaNova.value = ''
    senhaConfirma.value = ''
  } catch (e) {
    erroSenha.value = e.message || 'Não foi possível alterar a senha.'
  } finally {
    salvandoSenha.value = false
  }
}

onMounted(restaurarModoNoturno)
</script>

<style>
/* sem scoped: o q-header e o q-drawer montam fora da raiz deste componente */
.q-header.topo {
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  box-shadow: 0 8px 28px rgba(61, 8, 18, 0.25);
  background:
    radial-gradient(900px 220px at 85% -80%, #b0283f 0%, transparent 60%),
    linear-gradient(135deg, #3d0812 0%, #6a1222 45%, #8d1d31 100%);
}
body.body--dark .q-header.topo {
  background:
    radial-gradient(900px 220px at 85% -80%, #7c1a2c 0%, transparent 60%),
    linear-gradient(135deg, #1c0408 0%, #3a0a14 50%, #5a0f1c 100%);
}
.q-header .q-toolbar.topo__barra {
  min-height: 64px;
  gap: 14px;
  padding: 8px 16px;
}
.topo__btn {
  min-width: 42px;
  min-height: 42px;
  padding: 0 12px;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.22);
  background: rgba(255, 255, 255, 0.1);
  font-weight: 700;
  font-size: 13px;
}
.topo__logo {
  height: 34px;
  display: block;
  flex: none;
}
.topo__titulo {
  min-width: 0;
  border-left: 1px solid rgba(255, 255, 255, 0.28);
  padding-left: 14px;
}
.topo__titulo p {
  margin: 0;
  font-size: 10px;
  line-height: 1.4;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(255, 255, 255, 0.75);
}
.topo__titulo h1 {
  margin: 0;
  font-size: 19px;
  line-height: 1.2;
  font-weight: 900;
  font-style: italic;
  letter-spacing: -0.01em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
@media (max-width: 599px) {
  .q-header .q-toolbar.topo__barra {
    gap: 6px;
    padding: 8px;
  }
  .topo__titulo {
    display: none;
  }
  .topo__logo {
    height: 26px;
  }
}

.q-drawer__content.menu-lateral {
  overflow: hidden;
  color: #fff;
  background:
    radial-gradient(420px 320px at 0% 0%, rgba(176, 40, 63, 0.55), transparent 70%),
    radial-gradient(380px 300px at 100% 100%, rgba(141, 29, 49, 0.45), transparent 70%),
    linear-gradient(180deg, #3d0812 0%, #55101d 55%, #6a1222 100%);
  box-shadow: 8px 0 30px rgba(61, 8, 18, 0.18);
}
body.body--dark .q-drawer__content.menu-lateral {
  background:
    radial-gradient(420px 320px at 0% 0%, rgba(124, 26, 44, 0.5), transparent 70%),
    linear-gradient(180deg, #1c0408 0%, #2c0710 55%, #3a0a14 100%);
  box-shadow: 8px 0 30px rgba(0, 0, 0, 0.45);
}
/* marca d'água do logo no pé do menu: grande quando aberto, pequena recolhido */
.q-drawer__content.menu-lateral {
  position: relative;
}
.q-drawer__content.menu-lateral::after {
  content: '';
  position: absolute;
  left: 50%;
  bottom: 70px;
  width: 180px;
  height: 180px;
  transform: translateX(-50%);
  background: url('/icons/logo-fundo.png') center / contain no-repeat;
  filter: brightness(0) invert(1);
  opacity: 0.06;
  pointer-events: none;
  transition:
    width 0.18s ease,
    height 0.18s ease;
}
.q-drawer--mini .menu-lateral::after {
  width: 44px;
  height: 44px;
}
.q-page-container > .q-page {
  max-width: 1800px;
  margin-inline: auto;
}
</style>
