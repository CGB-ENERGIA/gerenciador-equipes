// Contas do horizonte de férias: em que mês do ano cada pessoa entra em cada linha.

export const MESES = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez']

const noMes = (dia, ano, mes) => Boolean(dia) && dia.startsWith(`${ano}-${String(mes).padStart(2, '0')}`)

export const LINHAS = {
  saem: (p, ano, mes) => p.lancamentos.some(([saida]) => noMes(saida, ano, mes)),
  vencimento: (p, ano, mes) => noMes(p.ferias.limite, ano, mes)
}

// programação do mês: o total do grupo dividido pelos 12 meses (os doze somam o total)
export const cotaDoMes = (total, mes) => Math.round((total * mes) / 12) - Math.round((total * (mes - 1)) / 12)

// já tem férias marcadas dentro do prazo em aberto
export const marcada = p => p.ferias.situacao === 'programada' || p.ferias.situacao === 'em_ferias'

const AVISO = 30 // dias: antecedência mínima e folga antes da data limite
const somaDias = (dia, n) => {
  const d = new Date(`${dia}T12:00:00Z`)
  d.setUTCDate(d.getUTCDate() + n)
  return d.toISOString().slice(0, 10)
}
const chaveDoMes = (ano, mes) => `${ano}-${String(mes).padStart(2, '0')}`
const saidaNoMes = (p, chave) => p.lancamentos.find(([saida]) => saida.startsWith(chave))?.[0]

// a segunda-feira em que a pessoa pode sair naquele mês (null se o mês não serve):
// do período completo até 30 dias antes da data limite, com 30 dias de aviso
function dataPossivel(p, chave, hoje) {
  const limite = p.ferias.limite
  if (!limite) return null
  const completo = `${Number(limite.slice(0, 4)) - 1}${limite.slice(4)}`
  const de = [somaDias(hoje, AVISO), somaDias(completo, 1), `${chave}-01`].sort()[2]
  const ate = somaDias(limite, -AVISO)
  const falta = (8 - new Date(`${de}T12:00:00Z`).getUTCDay()) % 7
  const dia = somaDias(de, falta)
  return dia <= ate && dia.startsWith(chave) ? dia : null
}
const curta = dia => `${dia.slice(8)}/${dia.slice(5, 7)}`

/* O mês visto de perto: quem sai, quem dá para mover para equilibrar e quem ainda não tem data.
   O sistema só sugere; a data muda ao abrir a pessoa. */
export function comparativoDoMes(pessoas, ano, mes, necessidade, cota, hoje) {
  const chave = chaveDoMes(ano, mes)
  const sai = pessoas
    .filter(p => saidaNoMes(p, chave))
    .map(p => ({ ...p, dataNoMes: saidaNoMes(p, chave), noMes: 'Sai no mês' }))
  const saldo = sai.length - necessidade
  const lista = [...sai]

  if (saldo > 0) {
    // vagas nos outros meses do ano: necessidade ainda não coberta
    const vagas = MESES.map((_, i) => ({
      mes: i + 1,
      chave: chaveDoMes(ano, i + 1),
      falta: cota(i + 1) - pessoas.filter(p => saidaNoMes(p, chaveDoMes(ano, i + 1))).length
    })).filter(v => v.mes !== mes && v.falta > 0)
    vagas.sort((a, b) => Math.abs(a.mes - mes) - Math.abs(b.mes - mes) || a.mes - b.mes)
    let restam = saldo
    for (const p of sai) {
      if (!restam || p.dataNoMes <= hoje) continue
      const v = vagas.find(x => x.falta > 0 && dataPossivel(p, x.chave, hoje))
      if (!v) continue
      const verbo = v.mes < mes ? 'Adiantar' : 'Adiar'
      p.noMes = `${verbo} para ${MESES[v.mes - 1]} (${curta(dataPossivel(p, v.chave, hoje))})`
      v.falta--
      restam--
    }
  } else if (saldo < 0) {
    // os próximos da fila que cabem neste mês
    pessoas
      .map(p => [p, p.lancamentos.find(([saida]) => saida.slice(0, 7) > chave)?.[0]])
      .filter(([p, saida]) => saida && !saidaNoMes(p, chave) && dataPossivel(p, chave, hoje))
      .sort((a, b) => a[1].localeCompare(b[1]))
      .slice(0, -saldo * 3)
      .forEach(([p, saida]) =>
        lista.push({
          ...p,
          dataNoMes: saida,
          noMes: `Adiantar de ${MESES[Number(saida.slice(5, 7)) - 1]} para ${curta(dataPossivel(p, chave, hoje))}`
        })
      )
  }

  const semData = pessoas.filter(p => !marcada(p) && !saidaNoMes(p, chave))
  const presentes = new Set(lista.map(p => p.chapa))
  semData.filter(p => !presentes.has(p.chapa)).forEach(p => lista.push({ ...p, noMes: 'Sem data programada' }))
  return { lista, programados: sai.length, saldo }
}
