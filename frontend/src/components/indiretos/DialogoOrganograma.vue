<!-- Organograma do setor e o que se edita nele. -->
<template>
  <q-dialog v-model="organograma.aberto" full-width>
    <q-card class="cartao-organograma">
      <q-card-section class="row items-center no-wrap">
        <q-icon name="account_tree" color="primary" size="26px" class="q-mr-sm" />
        <div v-if="naVisaoGeral">
          <div class="text-h6">Organograma geral</div>
          <div class="text-caption">
            {{ gruposDaVisaoGeral.length }} setores · {{ alocados.length }} pessoas. Clique
            num setor ou numa base para abrir o organograma dele
          </div>
        </div>
        <div v-else>
          <div class="text-h6">{{ tituloOrganograma }}</div>
          <div v-if="grupoOrganograma" class="text-caption">
            {{ totalDoOrganograma }}
            {{ totalDoOrganograma === 1 ? 'pessoa' : 'pessoas' }}
            <template v-if="!organograma.bases.length && !organograma.topos.length">
              · {{ grupoOrganograma.bases.length }}
              {{ grupoOrganograma.bases.length === 1 ? 'base' : 'bases' }}
            </template>
          </div>
        </div>
        <q-space />
        <div class="org-zoom-barra" role="group" aria-label="Zoom do organograma">
          <q-btn flat dense round icon="remove" aria-label="Reduzir zoom" :disable="zoomOrg <= ZOOM_MIN" @click="mudarZoom(-ZOOM_PASSO)">
            <q-tooltip>Reduzir (Ctrl + roda do mouse)</q-tooltip>
          </q-btn>
          <q-btn flat dense no-caps class="org-zoom-valor" :label="Math.round(zoomOrg * 100) + '%'" @click="definirZoom(1)">
            <q-tooltip>Voltar para 100%</q-tooltip>
          </q-btn>
          <q-btn flat dense round icon="add" aria-label="Ampliar zoom" :disable="zoomOrg >= ZOOM_MAX" @click="mudarZoom(ZOOM_PASSO)">
            <q-tooltip>Ampliar (Ctrl + roda do mouse)</q-tooltip>
          </q-btn>
          <q-btn flat dense round icon="fit_screen" aria-label="Ajustar à tela" @click="ajustarZoom">
            <q-tooltip>Ajustar à tela</q-tooltip>
          </q-btn>
        </div>
        <template v-if="naVisaoGeral && podeEditar">
          <q-btn
            flat
            no-caps
            color="primary"
            label="Adicionar gerente"
            class="q-mr-sm"
            @click="abrirAdicionarNoSetor(SETOR_GERENCIA)"
          />
          <q-btn
            v-if="gerentes.length"
            outline
            no-caps
            color="primary"
            label="Editar gerentes"
            class="q-mr-sm"
            @click="abrirDaVisaoGeral(SETOR_GERENCIA, [])"
          />
        </template>
        <q-btn
          v-if="!naVisaoGeral && podeEditar"
          outline
          no-caps
          color="primary"
          label="Vagas (BID)"
          class="q-mr-sm"
          @click="abrirVagasDoSetor(organograma.setor)"
        />
        <q-btn
          class="btn-exportar q-mr-sm"
          color="positive"
          text-color="white"
          no-caps
          label="Exportar imagem"
          :loading="exportandoOrganograma"
          @click="exportarOrganograma"
        >
          <q-tooltip>
            PNG 4K (3840 × 2160). Se não ficar legível numa imagem só, divide em partes
          </q-tooltip>
        </q-btn>
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>

      <q-separator />

      <div v-if="podeEditar && naVisaoGeral && gerentes.length" class="dica-arraste">
        <q-icon name="pan_tool" size="16px" />
        Arraste um setor ou um gerente sobre um gerente: no lado direito da caixa, vira apoio
        dele; no resto, fica abaixo dele, com todas as bases. O nome de um responsável leva só
        ele e quem está abaixo dele. Um gerente solto na parte de cima da caixa fica acima do
        outro.
        <q-spinner v-if="salvandoOrganograma" size="16px" color="primary" class="q-ml-sm" />
      </div>

      <div v-if="podeEditar && !naVisaoGeral" class="dica-arraste">
        <q-icon name="pan_tool" size="16px" />
        Arraste uma pessoa sobre outra: no meio ou embaixo da caixa, passa a
        responder a ela; em cima, fica acima dela; no lado direito, vira
        assessoria dela; na caixa da base, volta ao nível da base. Clique na pessoa
        para mudar o subsetor ou as bases dela. Vaga vazia (azul): arraste para alguém
        (fica abaixo dela) ou para uma base; solte uma pessoa nela para ocupar; clique
        para escolher quem ocupa.
        <q-spinner v-if="salvandoOrganograma" size="16px" color="primary" class="q-ml-sm" />
      </div>

      <q-banner
        v-if="avisoOrganograma.texto"
        dense
        :class="avisoOrganograma.tipo === 'erro' ? 'bg-red-1 text-negative' : 'bg-green-1 text-positive'"
        class="q-mx-md q-mt-sm"
        rounded
      >
        {{ avisoOrganograma.texto }}
        <template #action>
          <q-btn flat dense round icon="close" @click="avisoOrganograma = { tipo: '', texto: '' }" />
        </template>
      </q-banner>

      <q-card-section v-if="naVisaoGeral" ref="areaOrg" class="area-organograma" @wheel="rodaNoOrganograma" @pointerdown="comecarArrasto">
        <div ref="desenhoOrganograma" class="org-raizes" :style="{ zoom: zoomOrg }">
          <div class="org-legenda">
            <span class="org-legenda__item">
              <span class="org-legenda__cor org-legenda__cor--geral" />
              Gerência
            </span>
            <span v-for="grupo in gruposDaVisaoGeral" :key="grupo.nome" class="org-legenda__item">
              <span
                class="org-legenda__cor"
                :style="{
                  '--sub-fundo': coresDosSetores[grupo.nome].fundo,
                  '--sub-borda': coresDosSetores[grupo.nome].borda,
                  '--sub-fundo-escuro': coresDosSetores[grupo.nome].fundoEscuro,
                  '--sub-borda-escura': coresDosSetores[grupo.nome].bordaEscura
                }"
              />
              {{ grupo.nome }}
            </span>
          </div>
          <div class="org-topos">
            <div v-for="raiz in arvoreDaVisaoGeral" :key="raiz.id" class="org-topos__ramo">
              <OrganogramaNo :no="raiz" />
            </div>
          </div>
        </div>
      </q-card-section>

      <q-card-section v-else ref="areaOrg" class="area-organograma" @wheel="rodaNoOrganograma" @pointerdown="comecarArrasto">
        <div class="org-navegacao">
        <!-- nível mais alto: volta para a visão geral (fora da imagem exportada) -->
        <button type="button" class="org-voltar" @click="abrirVisaoGeral">
          <q-icon name="arrow_upward" size="16px" />
          <span>{{ tituloOrganograma }}</span>
          <q-tooltip>Voltar para o organograma geral</q-tooltip>
        </button>
        <div class="org-voltar__linha" />
        <div ref="desenhoOrganograma" class="org-raizes" :style="{ zoom: zoomOrg }">
          <div v-if="subsetoresDoOrganograma.length" class="org-legenda">
            <span class="org-legenda__item">
              <span class="org-legenda__cor org-legenda__cor--geral" />
              Geral
            </span>
            <span v-for="nome in subsetoresDoOrganograma" :key="nome" class="org-legenda__item">
              <span
                class="org-legenda__cor"
                :style="{
                  '--sub-fundo': coresDosSubsetores[nome].fundo,
                  '--sub-borda': coresDosSubsetores[nome].borda,
                  '--sub-fundo-escuro': coresDosSubsetores[nome].fundoEscuro,
                  '--sub-borda-escura': coresDosSubsetores[nome].bordaEscura
                }"
              />
              {{ nome }}
            </span>
          </div>
          <div class="org-topos">
            <div v-for="raiz in arvoreOrganograma" :key="raiz.id" class="org-topos__ramo">
              <OrganogramaNo :no="raiz" />
            </div>
          </div>
        </div>
        </div>
      </q-card-section>
    </q-card>
  </q-dialog>

  <!-- A QUEM DO GRUPO RESPONDE (soltar sobre um cartão agrupado) -->
  <q-dialog v-model="escolhaDoChefe.aberto">
    <q-card style="width: 420px; max-width: 94vw">
      <q-card-section class="row items-center">
        <q-icon name="account_tree" color="primary" size="26px" class="q-mr-sm" />
        <div class="text-h6">Onde fica?</div>
        <q-space />
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>
      <q-separator />
      <q-card-section v-if="escolhaDoChefe.origem">
        <div class="text-body2 q-mb-sm">
          Onde fica <strong>{{ escolhaDoChefe.origem.nome }}</strong>? Abaixo do bloco
          {{ escolhaDoChefe.cargo }} todo, ou de uma pessoa dele?
        </div>
        <q-option-group v-model="escolhaDoChefe.chapa" :options="opcoesEscolhaDoChefe" dense />
        <div class="text-caption q-mt-sm">
          Dica: soltar direto sobre um nome dentro do cartão já escolhe a pessoa.
        </div>
      </q-card-section>
      <q-card-actions align="right">
        <q-btn v-close-popup flat label="Cancelar" />
        <q-btn
          color="primary"
          label="Confirmar"
          :disable="!escolhaDoChefe.chapa"
          :loading="salvandoOrganograma"
          @click="confirmarEscolhaDoChefe"
        />
      </q-card-actions>
    </q-card>
  </q-dialog>

  <!-- EDITAR NO ORGANOGRAMA (clicar na pessoa): subsetor e bases -->
  <q-dialog v-model="basesDaPessoa.aberto">
    <q-card style="width: 440px; max-width: 94vw">
      <q-card-section class="row items-center">
        <q-icon name="account_tree" color="primary" size="26px" class="q-mr-sm" />
        <div>
          <div class="text-h6">Editar no organograma</div>
          <div class="text-caption">{{ basesDaPessoa.nome }} · {{ organograma.setor || SETOR_GERENCIA }}</div>
        </div>
        <q-space />
        <q-btn v-close-popup flat round dense icon="close" />
      </q-card-section>
      <q-separator />
      <q-card-section class="q-gutter-md">
        <q-select
          v-model="basesDaPessoa.subsetor"
          outlined
          dense
          use-input
          hide-selected
          fill-input
          clearable
          input-debounce="0"
          new-value-mode="add-unique"
          label="Subsetor"
          :hint="dicaSubsetorDaPessoa"
          :options="opcoesSubsetorOrganograma"
          @filter="filtrarSubsetoresOrganograma"
          @input-value="valor => digitarSubsetor(basesDaPessoa, valor)"
          @clear="digitarSubsetor(basesDaPessoa, '')"
        >
        </q-select>

        <q-select
          v-model="basesDaPessoa.bases"
          outlined
          dense
          multiple
          use-chips
          clearable
          options-dense
          label="Responsável pelas bases"
          :hint="
            marcandoBasesDeGerente
              ? 'Os setores destas bases aparecem abaixo dele no organograma geral.'
              : 'Uma base: a caixa dele vira a da base. Várias: ele em cima e as bases abaixo.'
          "
          :options="basesDoSetorOrganograma"
        >
        </q-select>

        <div v-if="!marcandoBasesDeGerente" class="text-caption">
          Ao marcar uma base, quem dela respondia ao chefe dele passa a responder
          a ele; ao desmarcar, volta para o chefe.
        </div>
      </q-card-section>
      <q-card-actions align="right">
        <q-btn v-close-popup flat label="Cancelar" />
        <q-btn color="primary" label="Salvar" :loading="salvandoOrganograma" @click="salvarBasesDaPessoa" />
      </q-card-actions>
    </q-card>
  </q-dialog>
</template>

<script setup>
import { computed, nextTick, reactive, ref } from 'vue'
import { toCanvas } from 'html-to-image'
import OrganogramaNo from '../../components/OrganogramaNo.vue'

const props = defineProps({ tela: { type: Object, required: true } })

// o que a tela empresta a este diálogo (refs continuam refs)
const {
  BLOCO,
  SETOR_GERENCIA,
  abrirAdicionarNoSetor,
  abrirVagasDoSetor,
  abrirVisaoGeral,
  alocadoPorChapa,
  alocados,
  avisoOrganograma,
  bases,
  carregar,
  chamarApi,
  desenhoOrganograma,
  digitarSubsetor,
  ehExtra,
  escolhaDoChefe,
  funcaoExibida,
  gruposSetor,
  montarGruposSetor,
  nomeCurto,
  ordemBid,
  organograma,
  podeEditar,
  posicaoNoBid,
  responsavelPorChapa,
  salvandoOrganograma,
  salvarOrganograma,
  setoresGerencia,
  soltarNoOrganograma,
  subsetorEfetivo,
  topoDaCadeia,
  vagaDe,
  vagasVaziasDoSetor
} = props.tela

const naVisaoGeral = computed(() => !organograma.setor)

const tituloOrganograma = computed(() =>
  [
    organograma.setor || 'Geral',
    ...(organograma.topos.length && organograma.topos.length <= 2
      ? [organograma.topos.map(c => nomeCurto(responsavelPorChapa(c)?.nome || c)).join(', ')]
      : []),
    ...(organograma.bases.length ? [organograma.bases.join(', ')] : [])
  ].join(' · ')
)

// no organograma, irmãos na ordem do BID (depois o nome)
const posicaoDoNo = no => no.ordemNoBid ?? ordemBid(no.chapa)

const porCargoENome = (a, b) =>
  posicaoDoNo(a) - posicaoDoNo(b) || a.nomeCompleto.localeCompare(b.nomeCompleto, 'pt-BR')

// a visão geral mostra todo mundo, independente dos filtros da página
const gruposCompletos = computed(() => montarGruposSetor(alocados.value))

const grupoOrganograma = computed(() =>
  (organograma.completo ? gruposCompletos : gruposSetor).value.find(g => g.nome === organograma.setor)
)

function estaNoRecorteDoOrganograma(pessoa) {
  const { bases: asBases, topos } = organograma
  return (
    (!asBases.length || asBases.includes(pessoa.alocacao.base)) &&
    (!topos.length || topos.includes(topoDaCadeia(pessoa)))
  )
}

const pessoasDoOrganograma = computed(() => {
  const grupo = grupoOrganograma.value
  if (!grupo) return []
  const todas = grupo.bases.flatMap(s => s.responsaveis.flatMap(t => t.pessoas))
  if (!organograma.bases.length && !organograma.topos.length) return todas
  // só uma parte: quem está nela e a cadeia acima, para não perder os níveis de cima
  const porChapa = new Map(todas.map(p => [p.chapa, p]))
  const escolhidas = new Set()
  for (const pessoa of todas.filter(estaNoRecorteDoOrganograma)) {
    let atual = pessoa
    while (atual && !escolhidas.has(atual)) {
      escolhidas.add(atual)
      atual = porChapa.get(atual.alocacao.responsavel_chapa)
    }
  }
  return todas.filter(p => escolhidas.has(p))
})

const totalDoOrganograma = computed(() => {
  const grupo = grupoOrganograma.value
  if (!grupo) return 0
  return pessoasDoOrganograma.value.filter(estaNoRecorteDoOrganograma).length
})

// Gerência: um setor como os outros, com a mesma cadeia de responsáveis e
// "Responsável pelas bases". Não entra como setor na cascata: é o topo dela.
const gruposDaVisaoGeral = computed(() =>
  gruposCompletos.value.filter(g => g.nome !== SETOR_GERENCIA)
)

const gerentes = computed(() => alocados.value.filter(p => p.alocacao.setor === SETOR_GERENCIA))

// parte de um setor: só estas bases (null = todas) e estes topos da cadeia
// (null = todos). Sem ninguém nesse recorte: null.
function noDoSetor(grupo, bases, prefixo, topos = null, toposLigados = null) {
  const secoes = grupo.bases
    .filter(b => !bases || bases.includes(b.base))
    .map(b => {
      const times = b.responsaveis.filter(t => !topos || topos.includes(t.chapa))
      return { base: b.base, times, total: times.reduce((soma, t) => soma + t.pessoas.length, 0) }
    })
    .filter(b => b.total)
  if (!secoes.length) return null
  const chapas = [...new Set(secoes.flatMap(b => b.times.map(t => t.chapa)).filter(Boolean))]
  const todosOsTopos = new Set(grupo.bases.flatMap(b => b.responsaveis.map(t => t.chapa)))
  return {
    tipo: 'setor',
    id: `${prefixo}-${grupo.nome}`,
    nome: grupo.nome,
    total: secoes.reduce((soma, b) => soma + b.total, 0),
    // todas as bases ou todos os topos: abre o setor sem aquele filtro
    filtroBases: bases && secoes.length < grupo.bases.length ? secoes.map(b => b.base) : [],
    filtroTopos: topos && topos.length < todosOsTopos.size ? topos : [],
    toposLigados,
    bases: secoes.map(b => ({ base: b.base, total: b.total })),
    responsaveis: chapas
      .map(chapa => {
        const dados = responsavelPorChapa(chapa)
        const dele = secoes
          .map(b => ({
            base: b.base,
            total: b.times.find(t => t.chapa === chapa)?.pessoas.length || 0
          }))
          .filter(b => b.total)
        return {
          chapa,
          nome: nomeCurto(dados?.nome || chapa),
          funcao: dados?.funcao || '',
          total: dele.reduce((soma, b) => soma + b.total, 0),
          bases: dele,
          // setor de uma base só mostra a base; em várias, "Todas as bases"
          todasAsBases: grupo.bases.length > 1 && dele.length === grupo.bases.length
        }
      })
      .sort(
        (a, b) =>
          ordemBid(a.chapa) - ordemBid(b.chapa) || a.nome.localeCompare(b.nome, 'pt-BR')
      )
  }
}

// Gerente geral > gerentes > setores > bases. Setor arrastado para um gerente
// fica inteiro com ele (abaixo ou como apoio); responsável arrastado sozinho
// leva só ele e quem está abaixo dele, em outro cartão do mesmo setor; o resto
// segue as bases marcadas em cada gerente. Quem está no topo sem base marcada fica acima de
// todos: os outros topos respondem a ele e o que nenhum gerente pegou fica
// direto abaixo dele. Sem ninguém assim, isso vai para "Sem gerente" (ninguém
// some da visão).
const cascataDaVisaoGeral = computed(() => {
  const grupos = gruposDaVisaoGeral.value
  if (!gerentes.value.length) return grupos.map(g => noDoSetor(g, null, 'geral'))

  // ligação para quem saiu da Gerência não vale: volta à regra das bases
  const ligacoes = setoresGerencia.value.filter(v =>
    gerentes.value.some(p => p.chapa === v.gerente_chapa)
  )
  // equipe de quem já está na Gerência fica sempre abaixo do nome dele: uma
  // ligação dessa parte a outro gerente repetiria a pessoa em dois lugares
  const daGerencia = new Set(gerentes.value.map(p => p.chapa))
  // cada setor: a ligação do setor todo, as partes ligadas e o resto
  const repartidos = grupos.map(grupo => {
    const todosOsTopos = [...new Set(grupo.bases.flatMap(b => b.responsaveis.map(t => t.chapa)))]
    const inteiro = ligacoes.find(v => v.setor === grupo.nome && !v.responsavel_chapa)
    const partes = ligacoes.filter(
      v =>
        v.setor === grupo.nome &&
        todosOsTopos.includes(v.responsavel_chapa) &&
        !daGerencia.has(v.responsavel_chapa) &&
        // no mesmo lugar do setor todo: não precisa de outro cartão
        !(inteiro && inteiro.gerente_chapa === v.gerente_chapa && inteiro.apoio === v.apoio)
    )
    const ligados = partes.map(v => v.responsavel_chapa)
    return { grupo, inteiro, partes, resto: todosOsTopos.filter(c => !ligados.includes(c)) }
  })
  const soltos = repartidos.filter(r => !r.inteiro && r.resto.length)
  const setoresDasBases = (bases, prefixo) =>
    bases.length
      ? soltos.map(r => noDoSetor(r.grupo, bases, prefixo, r.resto)).filter(Boolean)
      : []
  const nos = new Map(
    gerentes.value.map(p => {
      const bases = [...(p.alocacao.bases_responsavel || [])].sort((a, b) => a.localeCompare(b, 'pt-BR'))
      return [
        p.chapa,
        {
          tipo: 'gerente',
          id: p.chapa,
          nome: nomeCurto(p.nome),
          funcao: funcaoExibida(p),
          bases,
          responsavel: p.alocacao.responsavel_chapa,
          assessoria: Boolean(p.alocacao.assessoria),
          filhos: [],
          apoios: []
        }
      ]
    })
  )
  // Quem lidera uma equipe do setor e já está na Gerência é a mesma pessoa: a equipe
  // fica abaixo do nome dele (num quadro só), e não repetida no cartão do setor.
  const proprios = []
  for (const r of repartidos) {
    for (const chapa of r.resto.filter(c => nos.has(c))) proprios.push({ grupo: r.grupo, chapa })
    r.resto = r.resto.filter(c => !nos.has(c))
  }
  let raizes = []
  for (const no of nos.values()) {
    const chefe = no.responsavel !== no.id ? nos.get(no.responsavel) : null
    if (chefe) (no.assessoria ? chefe.apoios : chefe.filhos).push(no)
    else raizes.push(no)
  }
  const acimaDeTodos = raizes.filter(no => !no.bases.length)
  acimaDeTodos.forEach(no => {
    no.acimaDeTodos = true
  })
  if (acimaDeTodos.length) {
    acimaDeTodos[0].filhos.push(...raizes.filter(no => no.bases.length))
    raizes = acimaDeTodos
  }
  // ciclo não acontece (o backend recusa); os setores vêm depois dos gerentes
  for (const no of nos.values()) no.filhos.push(...setoresDasBases(no.bases, no.id))
  const pendurar = (chapa, apoio, cartao) => {
    if (cartao) (apoio ? nos.get(chapa).apoios : nos.get(chapa).filhos).push(cartao)
  }
  for (const { grupo, chapa } of proprios) {
    pendurar(chapa, false, noDoSetor(grupo, null, `proprio-${grupo.nome}-${chapa}`, [chapa], [chapa]))
  }
  for (const { grupo, inteiro, partes, resto } of repartidos) {
    if (inteiro) {
      const id = `ligado-${inteiro.gerente_chapa}-${inteiro.apoio}`
      pendurar(inteiro.gerente_chapa, inteiro.apoio, noDoSetor(grupo, null, id, resto))
    }
    // partes do setor no mesmo gerente e posição ficam num cartão só
    const destinos = new Map()
    for (const v of partes) {
      const chave = `${v.gerente_chapa}-${v.apoio}`
      if (!destinos.has(chave)) destinos.set(chave, { ...v, topos: [] })
      destinos.get(chave).topos.push(v.responsavel_chapa)
    }
    for (const [chave, v] of destinos) {
      const cartao = noDoSetor(grupo, null, `parte-${chave}`, v.topos, v.topos)
      pendurar(v.gerente_chapa, v.apoio, cartao)
    }
  }

  const cobertas = new Set([...nos.values()].flatMap(no => no.bases))
  const basesDosSoltos = soltos.flatMap(
    r => noDoSetor(r.grupo, null, '', r.resto)?.bases.map(b => b.base) || []
  )
  const semGerente = [...new Set(basesDosSoltos)].filter(
    base => !cobertas.has(base)
  )
  const sobras = setoresDasBases(semGerente, acimaDeTodos[0]?.id || 'sem-gerente')
  if (sobras.length && acimaDeTodos.length) {
    acimaDeTodos[0].filhos.push(...sobras)
  } else if (sobras.length) {
    const noSem = {
      tipo: 'gerente',
      id: 'sem-gerente',
      semGerente: true,
      nome: 'Sem gerente',
      funcao: '',
      bases: semGerente,
      filhos: sobras,
      apoios: []
    }
    // abaixo do gerente geral quando existe um só no topo
    if (raizes.length === 1) raizes[0].filhos.push(noSem)
    else raizes.push(noSem)
  }
  return raizes.map(raiz => unirGerenteComSeuSetor(raiz, null))
})

// Quem é da Gerência e também o único responsável de um setor é uma pessoa só:
// o cartão do setor, quando está junto dela (abaixo dela ou ao lado, no mesmo
// gerente), vira o próprio quadro dela, em vez de repetir o nome em dois.
function unirGerenteComSeuSetor(no, pai) {
  const juntarCom = (gerente, lugar) => {
    if (!lugar || gerente.setorUnido) return
    for (const lista of ['filhos', 'apoios']) {
      const i = lugar[lista].findIndex(
        cartao =>
          cartao.tipo === 'setor' &&
          cartao.responsaveis.length === 1 &&
          cartao.responsaveis[0].chapa === gerente.id
      )
      if (i >= 0) {
        gerente.setorUnido = lugar[lista].splice(i, 1)[0]
        return
      }
    }
  }
  if (no.tipo !== 'gerente') return no
  juntarCom(no, no)
  juntarCom(no, pai)
  // primeiro une os filhos (que podem tirar cartões da lista deste nó), depois desce
  const gerentesAbaixo = [...no.filhos, ...no.apoios].filter(f => f.tipo === 'gerente')
  gerentesAbaixo.forEach(g => juntarCom(g, no))
  gerentesAbaixo.forEach(g => unirGerenteComSeuSetor(g, no))
  return no
}

// Desenho da visão geral: os mesmos nós do organograma do setor. Gerente é
// uma pessoa. Setor com um responsável só é um cartão único (o setor na faixa,
// como "a caixa da base e a dele viram uma só" no organograma do setor). Com
// vários, setor é uma pílula e cada responsável um cartão na cor do setor.
function detalheDoResponsavel(responsavel) {
  const bases = responsavel.todasAsBases
    ? 'Todas as bases'
    : responsavel.bases.map(b => b.base).join(' · ')
  return `${bases} · ${responsavel.total} ${responsavel.total === 1 ? 'pessoa' : 'pessoas'}`
}

function noDeResponsavel(setor, responsavel) {
  return {
    id: `${setor.id}-${responsavel.chapa}`,
    tipo: 'pessoa',
    chapa: responsavel.chapa,
    cargo: responsavel.funcao,
    nome: responsavel.nome,
    detalhe: detalheDoResponsavel(responsavel),
    cor: coresDosSetores.value[setor.nome],
    externo: false,
    naoRecebe: true,
    arrastarComo: { setor: setor.nome, nome: responsavel.nome, responsaveis: [responsavel.chapa] },
    aoClicar: () => abrirDaVisaoGeral(setor.nome, setor.filtroBases, [responsavel.chapa]),
    filhos: [],
    assessores: []
  }
}

function noDaVisaoGeral(no) {
  if (no.tipo === 'setor') {
    const arrastarComo = { setor: no.nome, nome: no.nome, responsaveis: no.toposLigados || [] }
    const aoClicar = () => abrirDaVisaoGeral(no.nome, no.filtroBases, no.filtroTopos)
    if (no.responsaveis.length === 1) {
      return {
        ...noDeResponsavel(no, no.responsaveis[0]),
        id: no.id,
        baseTitulo: no.nome,
        iconeFaixa: 'apartment',
        arrastarComo,
        aoClicar
      }
    }
    return {
      id: no.id,
      tipo: 'base',
      icone: 'apartment',
      titulo: no.nome,
      subtitulo: `${no.total} ${no.total === 1 ? 'pessoa' : 'pessoas'}`,
      naoRecebe: true,
      // cartão com só parte do setor, ligada a um gerente: leva só essa parte
      arrastarComo,
      aoClicar,
      filhos: no.responsaveis.map(r => noDeResponsavel(no, r)),
      assessores: []
    }
  }
  if (no.semGerente) {
    return {
      id: no.id,
      tipo: 'base',
      icone: 'help_outline',
      titulo: no.nome,
      subtitulo: '',
      semGerente: true,
      filhos: no.filhos.map(noDaVisaoGeral),
      assessores: []
    }
  }
  const pessoa = {
    id: no.id,
    tipo: 'pessoa',
    chapa: no.id,
    cargo: no.funcao,
    nome: no.nome,
    externo: false,
    acimaDeTodos: no.acimaDeTodos,
    apoioDosDoisLados: true,
    filhos: no.filhos.map(noDaVisaoGeral),
    assessores: no.apoios.map(noDaVisaoGeral)
  }
  if (!no.setorUnido) return pessoa
  // um quadro só: a pessoa e o setor que ela responde (faixa, total e clique do setor)
  return {
    ...noDaVisaoGeral(no.setorUnido),
    id: no.id,
    chapa: no.id,
    naoRecebe: false,
    acimaDeTodos: no.acimaDeTodos,
    apoioDosDoisLados: true,
    filhos: pessoa.filhos,
    assessores: pessoa.assessores
  }
}

const arvoreDaVisaoGeral = computed(() => {
  const nos = cascataDaVisaoGeral.value.map(noDaVisaoGeral)
  if (gerentes.value.length) return nos
  return [
    {
      id: 'gerencia',
      tipo: 'base',
      icone: 'corporate_fare',
      titulo: 'Gerência',
      subtitulo: '',
      naoRecebe: true,
      filhos: nos,
      assessores: []
    }
  ]
})

// Paleta discreta, uma cor por subsetor do organograma aberto: os tons são
// espalhados igualmente no círculo de cores, então crescem ou diminuem com a
// quantidade de subsetores. "Geral" (sem subsetor) fica neutro, sem cor.
const subsetoresDoOrganograma = computed(() =>
  [...new Set(pessoasDoOrganograma.value.map(subsetorEfetivo).filter(Boolean))].sort(
    (a, b) => a.localeCompare(b, 'pt-BR')
  )
)

function paletaDe(nomes) {
  const cores = {}
  nomes.forEach((nome, i) => {
    const matiz = Math.round((200 + (i * 360) / nomes.length) % 360)
    cores[nome] = {
      fundo: `hsl(${matiz} 60% 97%)`,
      borda: `hsl(${matiz} 45% 62%)`,
      fundoEscuro: `hsl(${matiz} 22% 19%)`,
      bordaEscura: `hsl(${matiz} 40% 55%)`
    }
  })
  return cores
}

const coresDosSubsetores = computed(() => paletaDe(subsetoresDoOrganograma.value))

const coresDosSetores = computed(() => paletaDe(gruposDaVisaoGeral.value.map(g => g.nome)))

// subsetores juntos (Geral primeiro), depois cargo e nome
const porSubsetorCargoENome = (a, b) =>
  (a.subsetor || '').localeCompare(b.subsetor || '', 'pt-BR') || porCargoENome(a, b)

// Bases separadas: quando os subordinados de alguém estão em bases
// diferentes da base em que ele já está desenhado, eles vão para caixas de
// base (BCB, BDC...) logo abaixo dele. Equipe toda na mesma base: sem caixa.
// Responsável por UMA base: a caixa dele já é a da base (faixa no topo).
// Responsável por VÁRIAS: ele em cima, as bases dele abaixo, a equipe em
// cada base.
function separarPorBase(no, baseAtual) {
  // com filtro de bases, só as caixas das bases que estão no desenho
  const minhas = (no.basesResponsavel || []).filter(
    b => !organograma.bases.length || organograma.bases.includes(b)
  )
  if (minhas.length === 1) {
    no.baseTitulo = minhas[0]
    baseAtual = minhas[0]
  }
  const forcar = minhas.length > 1
  // quem responde por várias bases fica direto abaixo do chefe (as bases
  // dele aparecem abaixo dele), sem ir para a caixa da base em que está
  const variosLideres = no.filhos.filter(f => (f.basesResponsavel || []).length > 1)
  // vaga vazia sem base (chefe sem base própria): direto abaixo dele
  const vagasSemBase = no.filhos.filter(f => f.tipo === 'vaga' && !f.base)
  const demais = no.filhos.filter(f => !variosLideres.includes(f) && !vagasSemBase.includes(f))
  variosLideres.forEach(f => separarPorBase(f, null))
  const bases = [...new Set(demais.map(f => f.base))]
  if (!forcar && (!bases.length || (bases.length === 1 && bases[0] === baseAtual))) {
    demais.forEach(f => separarPorBase(f, baseAtual))
    return
  }
  const lista = forcar ? [...new Set([...minhas, ...bases])] : bases
  no.filhos = [
    ...variosLideres,
    ...vagasSemBase,
    ...lista
      .sort((a, b) => a.localeCompare(b, 'pt-BR'))
      .flatMap(base => caixaDaBase(no, base, demais, forcar))
  ]
}

// Para economizar espaço: irmãos com a mesma função que não lideram ninguém
// (sem subordinados, sem assessoria, sem base própria) viram um cartão só,
// com o cargo e a lista de nomes. chefe = a pessoa acima (uma caixa de base
// no meio não muda o chefe).
// mesma função E mesmo subsetor (a base já vem separada pelas caixas),
// sem subordinados: viram um cartão de grupo. assessoria = grupo ao lado
// da linha (soltar alguém da mesma função nele também vira assessoria)
function agruparFolhas(lista, prefixo, chefe, assessoria) {
  const folha = f =>
    f.tipo === 'pessoa' && !f.filhos.length && !f.assessores.length && !f.baseTitulo && !f.externo
  const chave = f => `${f.cargo}|${f.subsetor}`
  const porCargo = new Map()
  for (const f of lista.filter(folha)) {
    if (!porCargo.has(chave(f))) porCargo.set(chave(f), [])
    porCargo.get(chave(f)).push(f)
  }
  const emitidos = new Set()
  return lista.flatMap(f => {
    const iguais = folha(f) ? porCargo.get(chave(f)) : null
    if (!iguais || iguais.length < 2) return [f]
    if (emitidos.has(chave(f))) return []
    emitidos.add(chave(f))
    return [
      {
        id: `grupo-${prefixo}-${chave(f)}`,
        tipo: 'grupo',
        cargo: f.cargo,
        subsetor: f.subsetor,
        cor: f.cor,
        assessoria,
        chefe: chefe.chapa || '',
        chefeNome: chefe.nome || '',
        pessoas: iguais
          .map(i => ({ chapa: i.chapa, nome: i.nome, nomeCompleto: i.nomeCompleto, extra: i.extra, detalhe: i.detalhe }))
          .sort((a, b) => a.nomeCompleto.localeCompare(b.nomeCompleto, 'pt-BR')),
        filhos: [],
        assessores: []
      }
    ]
  })
}

function agruparMesmaFuncao(no, chefe) {
  const chefeDosFilhos = no.tipo === 'base' ? chefe : no
  // quem foi pendurado abaixo de um bloco de função (abaixoDeFuncao =
  // "CARGO" ou "CARGO|SUBSETOR") sai da lista agora e entra abaixo daquele
  // bloco exato — pode haver dois blocos da mesma função (subsetores
  // diferentes, ou um cartão individual e um agrupado)
  const casaComBloco = (o, f) => {
    const [cargo, subsetor] = f.abaixoDeFuncao.split('|')
    return (
      o !== f &&
      !o.abaixoDeFuncao &&
      o.cargo === cargo &&
      (subsetor === undefined || (o.subsetor || '') === subsetor)
    )
  }
  const temBloco = f => f.abaixoDeFuncao && no.filhos.some(o => casaComBloco(o, f))
  const pendurados = no.filhos.filter(temBloco)
  no.filhos = no.filhos.filter(f => !pendurados.includes(f))
  no.filhos = agruparFolhas(no.filhos, `${no.id}`, chefeDosFilhos, false)
  // a assessoria também junta quem tem a mesma função num cartão só
  no.assessores = agruparFolhas(no.assessores, `${no.id}-assessoria`, no, true)
  // pendura cada um abaixo do bloco da função escolhida; entre eles, quem
  // tiver a mesma função vira um cartão só (agrupado no passo recursivo)
  for (const f of pendurados) {
    // o cartão agrupado tem preferência sobre um cartão individual do mesmo cargo
    const bloco =
      no.filhos.find(o => o.tipo === 'grupo' && casaComBloco(o, f)) ||
      no.filhos.find(o => casaComBloco(o, f))
    bloco.filhos.push(f)
  }
  no.filhos.forEach(f => agruparMesmaFuncao(f, chefeDosFilhos))
  no.assessores.forEach(f => agruparMesmaFuncao(f, no))
}

// caixa de uma base com os subordinados daquela base
function caixaDaBase(no, base, filhos, forcar) {
  const daBase = filhos.filter(f => f.base === base)
  daBase.forEach(f => separarPorBase(f, base))
  // quem responde só por esta base já é a caixa dela
  if (!forcar && daBase.length && daBase.every(f => f.baseTitulo === base)) return daBase
  const total = daBase.reduce((soma, f) => soma + contarPessoas(f), 0)
  return [
    {
      id: `base-${no.id}-${base}`,
      tipo: 'base',
      titulo: base,
      // soltar alguém na caixa da base = responder a quem está acima dela
      chefe: no.chapa || '',
      chefeNome: no.nome || '',
      subtitulo: `${total} ${total === 1 ? 'pessoa' : 'pessoas'}`,
      filhos: daBase,
      assessores: []
    }
  ]
}

function contarPessoas(no) {
  if (no.tipo === 'grupo') return no.pessoas.length
  const propria = no.tipo === 'pessoa' && !no.externo ? 1 : 0
  return propria + [...no.filhos, ...no.assessores].reduce((soma, f) => soma + contarPessoas(f), 0)
}

const arvoreOrganograma = computed(() => {
  const grupo = grupoOrganograma.value
  if (!grupo) return []
  // a Gerência não se divide em caixas: as bases dos gerentes são as que eles
  // cuidam nos outros setores, não onde eles estão
  const variasBases =
    grupo.nome !== SETOR_GERENCIA &&
    new Set(pessoasDoOrganograma.value.filter(estaNoRecorteDoOrganograma).map(p => p.alocacao.base)).size > 1
  const nos = new Map()

  for (const pessoa of pessoasDoOrganograma.value) {
    // cargo do cartão: o da vaga do BID que ocupa; só o extra mostra a função real
    const funcao = vagaDe(pessoa)?.funcao || funcaoExibida(pessoa) || 'SEM FUNÇÃO'
    nos.set(pessoa.chapa, {
      id: pessoa.chapa,
      chapa: pessoa.chapa,
      funcao,
      tipo: 'pessoa',
      base: pessoa.alocacao.base,
      basesResponsavel: pessoa.alocacao.bases_responsavel || [],
      cargo: funcao,
      abaixoDeFuncao: pessoa.alocacao.abaixo_de_funcao || '',
      subsetor: subsetorEfetivo(pessoa),
      cor: coresDosSubsetores.value[subsetorEfetivo(pessoa)] || null,
      nome: nomeCurto(pessoa.nome),
      nomeCompleto: pessoa.nome,
      assessoria: Boolean(pessoa.alocacao.assessoria),
      externo: false,
      responsavel: pessoa.alocacao.responsavel_chapa || '',
      // BID: sem vaga = extra (selo laranja)
      extra: ehExtra(pessoa),
      filhos: [],
      assessores: []
    })
  }
  // chefe que não está no desenho, no topo: tracejado se estiver alocado em
  // OUTRO setor ("fora do setor") ou escondido pelos filtros ("fora do
  // filtro"); normal se não estiver alocado em lugar nenhum (lidera o setor)
  for (const no of nos.values()) {
    const chapa = no.responsavel
    if (!chapa || chapa === no.chapa || nos.has(chapa)) continue
    const dados = responsavelPorChapa(chapa)
    const setorDele = alocadoPorChapa.value.get(chapa)?.alocacao.setor
    const externo = !setorDele ? false : setorDele === grupo.nome ? 'fora do filtro' : 'fora do setor'
    nos.set(chapa, {
      id: chapa,
      chapa,
      funcao: dados?.funcao || '',
      tipo: 'pessoa',
      base: '',
      basesResponsavel: [],
      semAlocacao: !setorDele,
      cargo: dados?.funcao || '',
      subsetor: '',
      cor: null,
      nome: nomeCurto(dados?.nome || chapa),
      nomeCompleto: dados?.nome || chapa,
      assessoria: false,
      externo,
      responsavel: '',
      filhos: [],
      assessores: []
    })
  }

  // liga cada um ao chefe; ciclo (A responde a B e B a A) vira topo
  const chefe = no => (no.responsavel && no.responsavel !== no.chapa ? nos.get(no.responsavel) : null)
  const raizes = []
  for (const no of nos.values()) {
    let acima = chefe(no)
    const vistos = new Set([no])
    while (acima && !vistos.has(acima)) {
      vistos.add(acima)
      acima = chefe(acima)
    }
    const pai = acima ? null : chefe(no)
    if (!pai) raizes.push(no)
    else (no.assessoria ? pai.assessores : pai.filhos).push(no)
  }
  // vagas vazias arrastadas para alguém (ou só para uma base): entram na
  // cadeia, na base delas; as outras (ou as de quem está fora do desenho)
  // ficam na caixa "Vagas vazias"
  const naCaixa = []
  if (!organograma.topos.length) {
    for (const lista of vagasVaziasAgrupadas(grupo.nome)) {
      const [vaga] = lista
      if (organograma.bases.length && vaga.base && !organograma.bases.includes(vaga.base)) continue
      const chefeDaVaga = vaga.responsavel_chapa ? nos.get(vaga.responsavel_chapa) : null
      const pai =
        chefeDaVaga ||
        (vaga.base && !vaga.responsavel_chapa
          ? raizes.find(r => r.base === vaga.base) || raizes.find(r => r.tipo === 'pessoa')
          : null)
      if (pai) pai.filhos.push(noDeVagas(lista, vaga.base || pai.base))
      else naCaixa.push(...lista)
    }
  }
  const ordenar = lista => {
    lista.sort(porSubsetorCargoENome)
    lista.forEach(no => {
      ordenar(no.filhos)
      ordenar(no.assessores)
    })
    return lista
  }
  ordenar(raizes)
  // um setor de base única não precisa da caixa da base
  if (variasBases) raizes.forEach(raiz => separarPorBase(raiz, raiz.base || null))
  raizes.forEach(raiz => agruparMesmaFuncao(raiz, raiz))
  const caixa = organograma.topos.length ? null : caixaDasVagasVazias(naCaixa)
  return caixa ? [...raizes, caixa] : raizes
})

// vagas vazias do setor juntas por função e lugar no desenho (chefe + base),
// na ordem do BID
function vagasVaziasAgrupadas(setor) {
  const grupos = new Map()
  for (const vaga of vagasVaziasDoSetor(setor)) {
    const chave = `${vaga.funcao}|${vaga.responsavel_chapa}|${vaga.base}`
    if (!grupos.has(chave)) grupos.set(chave, [])
    grupos.get(chave).push(vaga)
  }
  return [...grupos.values()]
}

// cartão de vagas vazias da mesma função ("2 vagas vazias")
function noDeVagas(lista, base) {
  const [vaga] = lista
  return {
    id: `vaga-${vaga.id}`,
    tipo: 'vaga',
    cargo: vaga.funcao,
    vagaIds: lista.map(v => v.id),
    quantidade: lista.length,
    base: base || '',
    subsetor: '',
    nomeCompleto: '',
    ordemNoBid: posicaoNoBid.value.get(vaga.id),
    filhos: [],
    assessores: []
  }
}

// Vagas do BID sem lugar no desenho: uma caixa ao lado do organograma, com
// um cartão por função. Arraste o cartão para alguém (fica abaixo dela) ou
// para uma base; solte uma pessoa do setor nele para pôr na vaga. A caixa
// aparece também vazia quando o setor tem vagas posicionadas, para receber
// de volta as que forem tiradas da cadeia.
function caixaDasVagasVazias(lista) {
  const temPosicionadas = vagasVaziasDoSetor(organograma.setor).length > lista.length
  if (!lista.length && !(temPosicionadas && podeEditar.value)) return null
  const porFuncao = new Map()
  for (const vaga of lista) {
    if (!porFuncao.has(vaga.funcao)) porFuncao.set(vaga.funcao, [])
    porFuncao.get(vaga.funcao).push(vaga)
  }
  return {
    id: 'vagas-vazias',
    tipo: 'base',
    titulo: 'Vagas vazias',
    icone: 'event_seat',
    subtitulo: lista.length
      ? `${lista.length} ${lista.length === 1 ? 'vaga' : 'vagas'} sem lugar`
      : 'solte aqui para tirar da cadeia',
    naoRecebe: true,
    recebeVagas: true,
    filhos: [...porFuncao.values()].map(vagasDaFuncao => noDeVagas(vagasDaFuncao, '')),
    assessores: []
  }
}

function abrirDaVisaoGeral(setor, basesDoSetor, topos = []) {
  avisoOrganograma.value = { tipo: '', texto: '' }
  Object.assign(organograma, { aberto: true, setor, bases: basesDoSetor, topos, completo: true })
}

// ---------- responsável por base (clicar na pessoa)

const basesDaPessoa = reactive({
  aberto: false,
  chapa: '',
  nome: '',
  bases: [],
  basesOriginais: [],
  subsetor: null,
  subsetorDigitado: '',
  subsetorOriginal: ''
})

// todas as bases do setor (sem filtro): as que dá para marcar
const marcandoBasesDeGerente = computed(
  () => naVisaoGeral.value || organograma.setor === SETOR_GERENCIA
)

const basesDoSetorOrganograma = computed(() =>
  marcandoBasesDeGerente.value
    ? bases.value
    : [...new Set(alocados.value.filter(p => p.alocacao.setor === organograma.setor).map(p => p.alocacao.base))]
        .sort((a, b) => a.localeCompare(b, 'pt-BR'))
)

// subsetores que já existem no setor (pode digitar um novo)
const termoSubsetorOrganograma = ref('')

const opcoesSubsetorOrganograma = computed(() => {
  const termo = termoSubsetorOrganograma.value.toLowerCase()
  return [
    ...new Set(
      alocados.value
        .filter(p => p.alocacao.setor === organograma.setor && p.alocacao.subsetor)
        .map(p => p.alocacao.subsetor)
    )
  ]
    .sort((a, b) => a.localeCompare(b, 'pt-BR'))
    .filter(nome => !termo || nome.toLowerCase().includes(termo))
})

function filtrarSubsetoresOrganograma(termo, atualizar) {
  atualizar(() => {
    termoSubsetorOrganograma.value = termo || ''
  })
}

const subsetorDaPessoaEscolhido = computed(() =>
  String(basesDaPessoa.subsetor || basesDaPessoa.subsetorDigitado || '')
    .trim()
    .replace(/\s+/g, ' ')
    .toUpperCase()
)

// vazio: mostra o que herda do chefe
const dicaSubsetorDaPessoa = computed(() => {
  const pessoa = alocadoPorChapa.value.get(basesDaPessoa.chapa)
  const chefe = pessoa ? alocadoPorChapa.value.get(pessoa.alocacao.responsavel_chapa) : null
  const herdado =
    chefe && chefe !== pessoa && chefe.alocacao.setor === pessoa.alocacao.setor
      ? subsetorEfetivo(chefe)
      : ''
  if (subsetorDaPessoaEscolhido.value) return 'Quem estiver abaixo dele também passa a ser deste subsetor.'
  return herdado
    ? `Vazio: herda de ${nomeCurto(chefe.nome)} (${herdado}).`
    : 'Vazio: setor geral. Escolha um ou digite um novo.'
})

function abrirBasesDaPessoa(chapa) {
  const pessoa = alocadoPorChapa.value.get(chapa)
  if (!pessoa) return
  termoSubsetorOrganograma.value = ''
  const bases = [...(pessoa.alocacao.bases_responsavel || [])]
  Object.assign(basesDaPessoa, {
    aberto: true,
    chapa,
    nome: nomeCurto(pessoa.nome),
    bases,
    basesOriginais: [...bases],
    subsetor: pessoa.alocacao.subsetor || null,
    subsetorDigitado: '',
    subsetorOriginal: pessoa.alocacao.subsetor || ''
  })
}

// grava só o que mudou: subsetor (pela alocação) e/ou bases
async function salvarBasesDaPessoa() {
  const pessoa = alocadoPorChapa.value.get(basesDaPessoa.chapa)
  if (!pessoa) return
  const subsetor = subsetorDaPessoaEscolhido.value
  const mudouSubsetor = subsetor !== basesDaPessoa.subsetorOriginal
  const mudouBases =
    [...basesDaPessoa.bases].sort().join(',') !== [...basesDaPessoa.basesOriginais].sort().join(',')
  if (!mudouSubsetor && !mudouBases) {
    basesDaPessoa.aberto = false
    return
  }
  salvandoOrganograma.value = true
  avisoOrganograma.value = { tipo: '', texto: '' }
  const avisos = []
  try {
    if (mudouSubsetor) {
      const a = pessoa.alocacao
      await chamarApi(
        '/api/indiretos/alocar',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            chapa: pessoa.chapa,
            setor: a.setor,
            base: a.base,
            responsavel_chapa: a.responsavel_chapa,
            observacao: a.observacao,
            subsetor
          })
        },
        'Não foi possível salvar o subsetor.'
      )
      avisos.push(subsetor ? `subsetor ${subsetor}` : 'subsetor removido')
    }
    if (mudouBases) {
      const dados = await chamarApi(
        '/api/indiretos/responsavel-base',
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ chapa: basesDaPessoa.chapa, bases: basesDaPessoa.bases })
        },
        'Não foi possível salvar o responsável pela base.'
      )
      const bases = basesDaPessoa.bases
      avisos.push(
        bases.length
          ? `responde por ${bases.join(', ')} (${dados.movidos} ${dados.movidos === 1 ? 'pessoa passou' : 'pessoas passaram'} a responder a ele)`
          : 'não responde mais por nenhuma base'
      )
    }
    avisoOrganograma.value = { tipo: 'ok', texto: `${basesDaPessoa.nome}: ${avisos.join('; ')}.` }
    basesDaPessoa.aberto = false
    await carregar()
  } catch (e) {
    avisoOrganograma.value = { tipo: 'erro', texto: e.message }
    await carregar()
  } finally {
    salvandoOrganograma.value = false
  }
}

const opcoesEscolhaDoChefe = computed(() => [
  { label: `Abaixo do bloco ${escolhaDoChefe.cargo} (todos)`, value: BLOCO },
  ...escolhaDoChefe.pessoas.map(p => ({ label: p.nomeCompleto, value: p.chapa }))
])

function confirmarEscolhaDoChefe() {
  if (escolhaDoChefe.chapa === BLOCO) {
    escolhaDoChefe.aberto = false
    pendurarNoBloco(escolhaDoChefe.origem, escolhaDoChefe)
    return
  }
  const escolhido = escolhaDoChefe.pessoas.find(p => p.chapa === escolhaDoChefe.chapa)
  if (!escolhido) return
  escolhaDoChefe.aberto = false
  soltarNoOrganograma(escolhaDoChefe.origem, { chapa: escolhido.chapa, nome: escolhido.nome }, 'abaixo')
}

// abaixo do bloco: responde ao chefe do bloco e aparece pendurado nele
function pendurarNoBloco(origem, bloco) {
  if (!bloco.chefe) return
  const chapas = origem.chapas || [origem.chapa]
  salvarOrganograma(
    chapas.map(chapa => ({
      chapa,
      responsavel_chapa: bloco.chefe,
      assessoria: false,
      // guarda o bloco exato: função e, se tiver, subsetor
      abaixo_de_funcao: bloco.subsetor ? `${bloco.cargo}|${bloco.subsetor}` : bloco.cargo
    })),
    `${origem.nome} agora ${chapas.length > 1 ? 'ficam' : 'fica'} abaixo do bloco ${bloco.cargo}.`
  )
}

const exportandoOrganograma = ref(false)

const LARGURA_EXPORTACAO = 1920

const ALTURA_EXPORTACAO = 1080

const MARGEM_EXPORTACAO = 40

const TOPO_EXPORTACAO = 96

const LEITURA_MINIMA = 0.85

const ESCALA_SAIDA = 2

const ESPACO_L = LARGURA_EXPORTACAO - MARGEM_EXPORTACAO * 2

const ESPACO_A = ALTURA_EXPORTACAO - TOPO_EXPORTACAO - MARGEM_EXPORTACAO

const escalaDoDesenho = elemento =>
  Math.min(ESPACO_L / elemento.scrollWidth, ESPACO_A / elemento.scrollHeight)

// a linha de galhos que divide as páginas: os vários topos, ou os galhos
// logo abaixo do topo quando ele é um só
function linhaDosGalhos(elemento) {
  const topos = elemento.querySelector('.org-topos')
  if (topos && topos.children.length > 1) return topos
  return elemento.querySelector('.org-ramos')
}

// grupos de galhos por imagem; [null] = tudo numa imagem só
function paginasDoOrganograma(elemento) {
  const linha = linhaDosGalhos(elemento)
  const ramos = linha ? [...linha.children] : []
  if (ramos.length < 2 || escalaDoDesenho(elemento) >= LEITURA_MINIMA) return [null]

  const paginas = []
  let atual = []
  for (const ramo of ramos) {
    const tentativa = [...atual, ramo]
    mostrarSoEstes(linha, tentativa)
    if (atual.length && escalaDoDesenho(elemento) < LEITURA_MINIMA) {
      paginas.push(atual)
      atual = [ramo]
    } else {
      atual = tentativa
    }
  }
  paginas.push(atual)
  mostrarSoEstes(linha, null)
  return paginas
}

// esconde os outros galhos (e a linha horizontal que os ligaria); null = todos
function mostrarSoEstes(linha, ramos) {
  linha.classList.toggle('org-quebra', Boolean(ramos))
  for (const ramo of linha.children) {
    ramo.style.display = !ramos || ramos.includes(ramo) ? '' : 'none'
  }
}

function baixarImagem(tela, nome) {
  const link = document.createElement('a')
  link.download = nome
  link.href = tela.toDataURL('image/png')
  link.click()
}

async function desenharPagina(elemento, cores, legenda) {
  const largura = elemento.scrollWidth
  const altura = elemento.scrollHeight
  const escala = escalaDoDesenho(elemento) * ESCALA_SAIDA
  // nitidez: já desenha no tamanho final, sem ampliar nem reduzir depois
  const desenho = await toCanvas(elemento, {
    backgroundColor: cores.fundo,
    width: largura,
    height: altura,
    pixelRatio: escala
  })

  const tela = document.createElement('canvas')
  tela.width = LARGURA_EXPORTACAO * ESCALA_SAIDA
  tela.height = ALTURA_EXPORTACAO * ESCALA_SAIDA
  const ctx = tela.getContext('2d')
  ctx.fillStyle = cores.fundo
  ctx.fillRect(0, 0, tela.width, tela.height)
  ctx.scale(ESCALA_SAIDA, ESCALA_SAIDA)

  ctx.textBaseline = 'top'
  ctx.fillStyle = cores.titulo
  ctx.font = "700 36px 'Barlow Semi Condensed', 'Segoe UI', sans-serif"
  ctx.fillText(`Organograma · ${tituloOrganograma.value}`, MARGEM_EXPORTACAO, 28)
  ctx.fillStyle = cores.fraca
  ctx.font = "400 18px 'Inter', 'Segoe UI', sans-serif"
  ctx.textAlign = 'right'
  ctx.fillText(
    [legenda, new Date().toLocaleDateString('pt-BR')].filter(Boolean).join('   ·   '),
    LARGURA_EXPORTACAO - MARGEM_EXPORTACAO,
    40
  )

  ctx.setTransform(1, 0, 0, 1, 0, 0)
  const x = (tela.width - desenho.width) / 2
  const y = (TOPO_EXPORTACAO + (ESPACO_A - altura * escala / ESCALA_SAIDA) / 2) * ESCALA_SAIDA
  ctx.drawImage(desenho, Math.round(x), Math.round(y))
  return tela
}

// ---------- zoom da tela (a imagem exportada não depende dele) ----------
const ZOOM_MIN = 0.3
const ZOOM_MAX = 2
const ZOOM_PASSO = 0.1
const zoomOrg = ref(1)
const areaOrg = ref(null)

function areaEl() {
  const a = areaOrg.value
  return a?.$el ?? a ?? null
}

function limitarZoom(z) {
  return Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, Math.round(z * 100) / 100))
}

// muda o zoom mantendo parado o ponto sob (px, py), em coordenadas da área
function definirZoom(novo, px, py) {
  const area = areaEl()
  const z1 = zoomOrg.value
  const z2 = limitarZoom(novo)
  if (!area || z1 === z2) {
    zoomOrg.value = z2
    return
  }
  const x = px ?? area.clientWidth / 2
  const y = py ?? area.clientHeight / 2
  const cx = (area.scrollLeft + x) / z1
  const cy = (area.scrollTop + y) / z1
  zoomOrg.value = z2
  nextTick(() => {
    area.scrollLeft = cx * z2 - x
    area.scrollTop = cy * z2 - y
  })
}

function mudarZoom(delta) {
  definirZoom(zoomOrg.value + delta)
}

function rodaNoOrganograma(evento) {
  if (!evento.ctrlKey) return // sem Ctrl a roda continua rolando
  evento.preventDefault()
  const area = areaEl()
  const caixa = area.getBoundingClientRect()
  const fator = evento.deltaY < 0 ? 1.1 : 1 / 1.1
  definirZoom(zoomOrg.value * fator, evento.clientX - caixa.left, evento.clientY - caixa.top)
}

async function ajustarZoom() {
  const area = areaEl()
  const desenho = desenhoOrganograma.value
  if (!area || !desenho) return
  zoomOrg.value = 1
  await nextTick()
  const largura = desenho.scrollWidth
  const altura = desenho.scrollHeight
  if (!largura || !altura) return
  const z = Math.min(1, (area.clientWidth - 24) / largura, (area.clientHeight - 24) / altura)
  zoomOrg.value = limitarZoom(z)
  await nextTick()
  area.scrollLeft = 0
  area.scrollTop = 0
}

// arrastar o fundo move o organograma; pessoas e setores seguem arrastáveis
let arrasto = null
function comecarArrasto(evento) {
  if (evento.button !== 0) return
  const area = areaEl()
  const alvo = evento.target
  const fundo =
    alvo === area ||
    alvo.classList?.contains('org-raizes') ||
    alvo.classList?.contains('org-topos') ||
    alvo.classList?.contains('org-legenda')
  if (!fundo) return
  arrasto = { x: evento.clientX, y: evento.clientY, l: area.scrollLeft, t: area.scrollTop }
  area.setPointerCapture?.(evento.pointerId)
  const mover = e => {
    if (!arrasto) return
    area.scrollLeft = arrasto.l - (e.clientX - arrasto.x)
    area.scrollTop = arrasto.t - (e.clientY - arrasto.y)
  }
  const soltar = () => {
    arrasto = null
    area.removeEventListener('pointermove', mover)
    area.removeEventListener('pointerup', soltar)
    area.removeEventListener('pointercancel', soltar)
  }
  area.addEventListener('pointermove', mover)
  area.addEventListener('pointerup', soltar)
  area.addEventListener('pointercancel', soltar)
}

async function exportarOrganograma() {
  const elemento = desenhoOrganograma.value
  if (!elemento) return
  const zoomAntes = zoomOrg.value
  if (zoomAntes !== 1) {
    zoomOrg.value = 1
    await nextTick()
  }
  exportandoOrganograma.value = true
  avisoOrganograma.value = { tipo: '', texto: '' }
  const linha = linhaDosGalhos(elemento)
  try {
    const estilo = getComputedStyle(document.body)
    const cores = {
      fundo: estilo.getPropertyValue('--superficie').trim() || '#ffffff',
      titulo: estilo.getPropertyValue('--titulo').trim() || '#4f1723',
      fraca: estilo.getPropertyValue('--tinta-fraca').trim() || '#6d5f63'
    }
    const nomeBase = `organograma-${tituloOrganograma.value.toLowerCase().replace(/[\s·,]+/g, '-')}`
    const paginas = paginasDoOrganograma(elemento)

    for (const [indice, ramos] of paginas.entries()) {
      if (ramos) mostrarSoEstes(linha, ramos)
      const legenda = paginas.length > 1 ? `Página ${indice + 1} de ${paginas.length}` : ''
      const tela = await desenharPagina(elemento, cores, legenda)
      baixarImagem(
        tela,
        paginas.length > 1 ? `${nomeBase}-${indice + 1}-de-${paginas.length}.png` : `${nomeBase}.png`
      )
    }
    if (paginas.length > 1) {
      avisoOrganograma.value = {
        tipo: 'ok',
        texto: `Organograma exportado em ${paginas.length} imagens para o texto ficar legível.`
      }
    }
  } catch (e) {
    avisoOrganograma.value = { tipo: 'erro', texto: 'Não foi possível exportar o organograma.' }
    console.error(e)
  } finally {
    if (linha) mostrarSoEstes(linha, null)
    exportandoOrganograma.value = false
    if (zoomOrg.value !== zoomAntes) zoomOrg.value = zoomAntes
  }
}

defineExpose({ abrirBasesDaPessoa })
</script>

<style scoped src="../../css/paginas/alocacao-indiretos.css"></style>
