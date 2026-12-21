import { onBeforeUnmount, onMounted } from 'vue'

// Barra de rolagem horizontal espelhada acima de cada tabela larga (.scroll) dentro da raiz informada:
// quem rola a lista não precisa descer até o fim para achar a barra.
export function useEspelhoRolagem(raiz) {
  let observador = null
  let timer = 0
  function ajustar() {
    timer = 0
    const el = raiz.value
    if (!el) return
    for (const sc of el.querySelectorAll('.scroll')) {
      const precisa = sc.scrollWidth > sc.clientWidth + 2
      let barra = sc.previousElementSibling
      const tem = barra && barra.classList.contains('tsb')
      if (!precisa) {
        if (tem) barra.remove()
        continue
      }
      if (!tem) {
        barra = document.createElement('div')
        barra.className = 'tsb'
        barra.innerHTML = '<div></div>'
        sc.parentNode.insertBefore(barra, sc)
        let trava = 0
        barra.addEventListener('scroll', () => {
          if (trava) {
            trava = 0
            return
          }
          if (sc.scrollLeft !== barra.scrollLeft) {
            trava = 1
            sc.scrollLeft = barra.scrollLeft
          }
        })
        sc.addEventListener('scroll', () => {
          if (trava) {
            trava = 0
            return
          }
          if (barra.scrollLeft !== sc.scrollLeft) {
            trava = 1
            barra.scrollLeft = sc.scrollLeft
          }
        })
      }
      barra.firstChild.style.width = sc.scrollWidth + 'px'
    }
  }
  const agenda = () => {
    if (!timer) timer = setTimeout(ajustar, 60)
  }
  onMounted(() => {
    if (!raiz.value || typeof MutationObserver === 'undefined') return
    observador = new MutationObserver(agenda)
    observador.observe(raiz.value, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'hidden'] })
    window.addEventListener('resize', agenda)
    agenda()
  })
  onBeforeUnmount(() => {
    if (observador) observador.disconnect()
    window.removeEventListener('resize', agenda)
    clearTimeout(timer)
  })
}
