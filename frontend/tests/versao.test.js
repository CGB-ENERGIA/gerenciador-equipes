import test from 'node:test'
import assert from 'node:assert/strict'
import { deveRecarregar, telaNaoCarregou } from '../src/utils/versao.js'

test('reconhece a tela que não carregou em cada navegador, e só ela', () => {
  for (const m of [
    'Failed to fetch dynamically imported module: https://x/assets/a.js', // Chrome e Edge
    'error loading dynamically imported module: https://x/assets/a.js', // Firefox
    'Importing a module script failed.', // Safari
    'Unable to preload CSS for /assets/horas-extras-Yx5NPngQ.css'
  ]) assert.equal(telaNaoCarregou(new Error(m)), true, m)
  assert.equal(telaNaoCarregou(new Error('Sem conexão com o servidor.')), false)
  assert.equal(telaNaoCarregou(undefined), false)
})

test('recarrega uma vez só, e nunca sem internet', () => {
  const dados = {}
  const guarda = { getItem: k => dados[k] ?? null, setItem: (k, v) => (dados[k] = v) }
  assert.equal(deveRecarregar(guarda, 1e12, false), false)
  assert.equal(deveRecarregar(guarda, 1e12), true)
  assert.equal(deveRecarregar(guarda, 1e12 + 3000), false) // acabou de recarregar: não insiste
  assert.equal(deveRecarregar(guarda, 1e12 + 60000), true) // outra publicação, mais tarde
  assert.equal(deveRecarregar({ getItem() { throw new Error('bloqueado') } }, 1e12), false)
})
