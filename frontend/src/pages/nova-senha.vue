<template>
  <q-layout view="hHh Lpr lFf">
    <q-page-container>
      <q-page class="flex flex-center q-pa-md">
        <q-card bordered class="cartao">
          <q-card-section class="text-center q-pb-none">
            <img src="/icons/logo-login.png" alt="CGB Energia" class="logo" />
            <h1 class="text-h6 q-my-sm">Cadastre a sua nova senha</h1>
            <p class="text-body2 text-grey-7 q-mb-none">
              {{ usuario?.nome }}, você entrou com uma senha temporária. Escolha uma senha sua para continuar.
            </p>
          </q-card-section>

          <q-card-section>
            <q-form @submit="salvar">
              <q-input
                v-model="senha"
                outlined
                dense
                autofocus
                class="q-mb-sm"
                label="Nova senha"
                autocomplete="new-password"
                :type="mostrar ? 'text' : 'password'"
                :hint="`Pelo menos ${SENHA_MINIMA} caracteres`"
              >
                <template #append>
                  <q-btn flat round dense :icon="mostrar ? 'visibility_off' : 'visibility'" :aria-label="mostrar ? 'Ocultar senha' : 'Mostrar senha'" @click="mostrar = !mostrar" />
                </template>
              </q-input>
              <q-input
                v-model="confirmacao"
                outlined
                dense
                class="q-mb-md"
                label="Repita a nova senha"
                autocomplete="new-password"
                :type="mostrar ? 'text' : 'password'"
                :error="Boolean(confirmacao) && confirmacao !== senha"
                error-message="As senhas não são iguais"
              />
              <q-banner v-if="erro" role="alert" class="bg-red-1 text-negative q-mb-md" rounded>{{ erro }}</q-banner>
              <q-btn type="submit" color="primary" class="full-width" label="Salvar senha" :loading="salvando" :disable="senha.length < SENHA_MINIMA || senha !== confirmacao" />
              <q-btn flat no-caps class="full-width q-mt-sm" label="Sair" @click="voltar" />
            </q-form>
          </q-card-section>
        </q-card>
      </q-page>
    </q-page-container>
  </q-layout>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ROTA_LOGIN } from '../router'
import { useModoNoturno } from '../composables/useModoNoturno'
import { useSessao } from '../composables/useSessao'

const SENHA_MINIMA = 6 // igual a auth.py
const router = useRouter()
const { usuario, buscarSessao, sair } = useSessao()
const { restaurarModoNoturno } = useModoNoturno()
onMounted(restaurarModoNoturno)

const senha = ref('')
const confirmacao = ref('')
const mostrar = ref(false)
const erro = ref('')
const salvando = ref(false)

async function salvar() {
  erro.value = ''
  salvando.value = true
  try {
    const resposta = await fetch('/api/minha-senha', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ senha_nova: senha.value })
    })
    const dados = await resposta.json().catch(() => ({}))
    if (!resposta.ok || dados.erro) throw new Error(dados.erro || 'Não foi possível salvar a senha.')
    await buscarSessao()
    await router.replace('/')
  } catch (e) {
    erro.value = e.message
  } finally {
    salvando.value = false
  }
}

async function voltar() {
  await sair()
  await router.replace(ROTA_LOGIN)
}
</script>

<style scoped>
.cartao {
  width: 100%;
  max-width: 400px;
}
.logo {
  max-width: 140px;
}
</style>
