// Relatório em PDF das folgas marcadas: a página é montada aqui e o navegador salva como PDF
// na janela de impressão, como os relatórios da Escala (utils/jornada/exporta.js).
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
const dataBR = iso => iso.split('-').reverse().join('/')
const semana = iso => ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'][new Date(`${iso}T12:00:00Z`).getUTCDay()]

const etiqueta = (texto, classe) => `<span class="et ${classe}">${texto}</span>`
const troca = (data, antes, depois) => `<b class="dia">${dataBR(data)}</b> <span class="sem">${semana(data)}</span><div>${antes} <span class="seta">→</span> ${depois}</div>`

export function htmlDasFolgas({ mes, marcadas, filtros = '', gerado }) {
  const linhas = marcadas.map((m, i) => `<tr><td class="n">${i + 1}</td>
<td><b>${esc(m.nome)}</b><small>${[m.chapa, m.funcao, m.equipe].filter(Boolean).map(esc).join(' · ')}</small></td>
<td>${esc(m.supervisor) || '—'}</td>
<td>${troca(m.de, etiqueta(m.feriado ? 'Feriado' : 'Folga', 'folga antes'), etiqueta('Trabalho', 'trabalho'))}</td>
<td>${troca(m.para, etiqueta('Trabalho', 'trabalho antes'), etiqueta('Folga', 'folga'))}${m.motivo ? '<small class="obs">Este dia foi alterado na Escala depois da marcação.</small>' : ''}</td></tr>`).join('')
  const pessoas = new Set(marcadas.map(m => m.chapa)).size
  return `<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Folgas marcadas ${esc(mes)}</title><style>
@page{size:A4 landscape;margin:10mm}*{box-sizing:border-box}
body{font:11px/1.35 Arial,Helvetica,sans-serif;color:#1c1c1c;margin:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
header{border-bottom:3px solid #711622;margin-bottom:8px;padding-bottom:5px}header b{font-size:15px;color:#711622}header span{display:block;color:#555;margin-top:2px}
table{border-collapse:collapse;width:100%;table-layout:fixed}thead{display:table-header-group}tr{page-break-inside:avoid}
th,td{border:1px solid #bbb;padding:5px 7px;vertical-align:middle;text-align:left;overflow-wrap:break-word}th{background:#711622;color:#fff}
.n{width:32px;text-align:center}small{display:block;color:#555;font-size:9.5px;margin-top:1px}.dia{font-size:12px}.sem{color:#555}td div{margin-top:3px}
.et{display:inline-block;padding:2px 8px;border-radius:4px;font-weight:bold}.folga{background:#fbd95f;color:#5c4600}.trabalho{background:#a9d8fb;color:#0a2540}
.et.antes{background:#fff;color:#555;border:1px solid #bbb;font-weight:normal;text-decoration:line-through}.seta{font-weight:bold}.obs{color:#b3261e}
</style></head><body><header><b>CGB Energia · Relatório de folgas marcadas — ${esc(mes.split('-').reverse().join('/'))}</b>
<span>${esc(filtros || 'Sem filtros')} · ${marcadas.length} folga(s) de ${pessoas} colaborador(es) · gerado em ${esc(gerado)}</span></header>
<table><thead><tr><th class="n">Nº</th><th style="width:31%">Colaborador</th><th style="width:21%">Supervisor</th><th>Dia trabalhado</th><th>Nova folga</th></tr></thead><tbody>${linhas}</tbody></table></body></html>`
}

export function imprimir(html) {
  const f = document.createElement('iframe')
  f.style.cssText = 'position:fixed;left:-20000px;top:0;width:1047px;height:800px;border:0'
  document.body.appendChild(f)
  const d = f.contentWindow.document
  d.open()
  d.write(html)
  d.close()
  setTimeout(() => {
    f.contentWindow.focus()
    f.contentWindow.print()
    setTimeout(() => f.remove(), 60000)
  }, 300)
}
