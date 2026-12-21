import { computed, onBeforeUnmount, ref, watch } from 'vue'

// As regras de largura do estilo da Jornada eram da janela do quadro antigo; aqui valem para o espaço da tela.
// Devolve as classes (jn-min-601, jn-max-600...) conforme a largura do elemento informado.
export function useLarguraRaiz(raiz) {
  const largura = ref(0)
  let observador = null
  const mede = () => {
    if (raiz.value) largura.value = Math.round(raiz.value.getBoundingClientRect().width)
  }
  watch(
    raiz,
    el => {
      observador?.disconnect()
      if (!el) return
      mede()
      if (typeof ResizeObserver !== 'undefined') {
        observador = new ResizeObserver(mede)
        observador.observe(el)
      }
      window.addEventListener('resize', mede)
    },
    { immediate: true, flush: 'post' }
  )
  onBeforeUnmount(() => {
    observador?.disconnect()
    window.removeEventListener('resize', mede)
  })
  return computed(() => {
    const w = largura.value
    return !w ? [] : [w >= 601 ? 'jn-min-601' : '', w <= 600 ? 'jn-max-600' : '', w <= 760 ? 'jn-max-760' : '', w <= 900 ? 'jn-max-900' : '']
  })
}
