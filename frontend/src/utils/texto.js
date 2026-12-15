// Ajudantes de texto e data usados por várias telas.

// sem acento e em minúsculas, para comparar o que se digita com o que está na lista
export const semAcento = texto =>
  String(texto ?? '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()

// 2027-03-31 -> 31/03/2027 (vazio continua vazio)
export const dataBR = iso => (iso ? iso.split('-').reverse().join('/') : '')
