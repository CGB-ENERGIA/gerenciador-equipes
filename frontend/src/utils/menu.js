import {
  PODE_GERENCIAR_COLABORADORES,
  PODE_GERENCIAR_USUARIOS,
  PODE_VER_VAGAS,
  PODE_VER_EQUIPES,
  PODE_VER_HORAS_EXTRAS,
  PODE_VER_INDIRETOS,
  PODE_VER_JORNADA,
  PODE_VER_RESUMO
} from '../composables/useSessao'

// ícones de traço, 24×24
export const ICONES = {
  home: '<path d="M3 11l9-8 9 8M5 10v10h14V10"/>',
  banco: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  pessoas: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0113 0M16 4.6a3.5 3.5 0 010 6.8M17.5 14a6.5 6.5 0 014 6"/>',
  vaga: '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M9 11h6M9 15h4"/>',
  calendario: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4M9 15l2 2 4-4"/>',
  grade: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M3 15h18M9 4v16M15 4v16"/>',
  trocas: '<path d="M4 8h13M14 5l3 3-3 3M20 16H7M10 13l-3 3 3 3"/>',
  ajustes: '<path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/>',
  guardasol: '<path d="M22 12a10.06 10.06 0 0 0-20 0Z"/><path d="M12 12v8a2 2 0 0 0 4 0"/><path d="M12 2v1"/>',
  relogio: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  cracha: '<rect x="4" y="5" width="16" height="15" rx="2"/><circle cx="12" cy="11" r="2.5"/><path d="M8 17a4 4 0 018 0M10 3h4v4h-4z"/>',
  chave: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M16 7l3 3"/>',
  seta: '<path d="M6 9l6 6 6-6"/>',
  recolher: '<path d="M17 6l-6 6 6 6M7 5v14"/>',
  expandir: '<path d="M7 6l6 6-6 6M17 5v14"/>'
}

// o menu só esconde o que o nível não alcança; quem restringe é o servidor.
// { sec } abre uma área; { paginas } vira grupo em sanfona
export const MENU = [
  { nome: 'Resumo', sub: 'Visão geral das equipes', icone: 'home', rota: '/', caminhos: ['/', '/resumo'], permissao: PODE_VER_RESUMO },
  { sec: 'Equipes' },
  { nome: 'Banco de Dados', sub: 'Equipes e composição', icone: 'banco', rota: '/banco-dados', permissao: PODE_VER_EQUIPES },
  { nome: 'Indiretos', sub: 'Alocação dos indiretos', icone: 'pessoas', rota: '/alocacao-indiretos', permissao: PODE_VER_INDIRETOS },
  { nome: 'Vagas', sub: 'Cadastro de vagas', icone: 'vaga', rota: '/cadastro-vagas', permissao: PODE_VER_VAGAS },
  { sec: 'Jornada' },
  {
    nome: 'Jornada',
    sub: 'Escala e configuração',
    icone: 'calendario',
    permissao: PODE_VER_JORNADA,
    paginas: [
      { nome: 'Escala', sub: 'Grade e alertas do mês', icone: 'grade', rota: '/jornada', permissao: PODE_VER_JORNADA },
      { nome: 'Mudanças da Escala', sub: 'Previsto congelado e o que mudou', icone: 'trocas', rota: '/mudancas-escala', permissao: PODE_VER_JORNADA },
      { nome: 'Ponto Diário', sub: 'Batidas contra a escala, dia a dia', icone: 'relogio', rota: '/ponto-diario', permissao: PODE_VER_JORNADA },
      { nome: 'Configuração', sub: 'Feriados, ciclos e pessoas', icone: 'ajustes', rota: '/jornada?aba=configuracao', permissao: PODE_VER_JORNADA }
    ]
  },
  { nome: 'Folgas e Férias', sub: 'Férias e baixada', icone: 'guardasol', rota: '/folgas', permissao: PODE_VER_JORNADA },
  { nome: 'Horas Extras', sub: 'Onde as horas são geradas', icone: 'relogio', rota: '/horas-extras', permissao: PODE_VER_HORAS_EXTRAS },
  { sec: 'Administração' },
  { nome: 'Colaboradores', sub: 'Cadastro e planilha', icone: 'cracha', rota: '/cadastro-colaboradores', permissao: PODE_GERENCIAR_COLABORADORES },
  { nome: 'Usuários', sub: 'Acessos e vínculos', icone: 'chave', rota: '/usuarios', permissao: PODE_GERENCIAR_USUARIOS }
]
