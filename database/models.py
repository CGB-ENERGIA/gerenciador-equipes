from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import backref, relationship, validates

from database.base import Base


class Colaborador(Base):
    __tablename__ = "colaboradores"

    id = Column(Integer, primary_key=True, index=True)

    CHAPA = Column(String, unique=True, nullable=False, index=True)
    NOME = Column(String, nullable=False)
    RATEIO_FUNCIONARIO = Column(String)
    GRPCCUSTO = Column(String)
    FUNÇÃO = Column(String)
    ADMISSÃO = Column(Date)
    SEÇÃO = Column(String)
    SITUAÇÃO = Column(String)
    # "F" ou "M", e o último dia para gozar as férias em aberto -- migrations/033
    SEXO = Column(String)
    DATA_LIMITE_FERIAS = Column(Date)

    # "DIRETO" ou "INDIRETO" -- so colaboradores DIRETO entram no conjunto
    # de disponiveis para alocacao (ver rotas/colaboradores.py: obter_colaboradores e
    # obter_pessoas_nao_alocadas). Pode vir da planilha de cadastro ou ser
    # trocado na tela Banco de Dados > Colaboradores (rota
    # /api/colaboradores/tipo-funcao), que registra quem mudou e quando.
    TIPO_FUNÇÃO = Column(String)
    TIPO_FUNÇÃO_ALTERADO_POR = Column(String)
    TIPO_FUNÇÃO_ALTERADO_EM = Column(DateTime(timezone=True))

    # Calculados a partir do de-para importado uma unica vez de uma
    # planilha do RH (ver database/depara.py) -- persistidos (nao so
    # calculados na hora de exibir) pra tela e exportacao sempre baterem,
    # mas recalculaveis a qualquer momento (recalcular_secao_tipo_ccusto.py
    # ou a cada nova importacao de colaboradores/rateios).
    #
    # SEÇÃO_TRATADA: nome de base tratado pra SEÇÃO (BACABAL, PRES DUTRA...).
    # TIPO_CCUSTO: tipo de ccusto tratado (CONSTRUÇÃO, PODA, TRANSPORTE...)
    # de TODOS os rateios do colaborador, juntos (" / " quando ele tem mais
    # de um) -- e so uma classificacao de cadastro/custeio, NUNCA restringe
    # em qual equipe o colaborador pode ser alocado operacionalmente.
    SEÇÃO_TRATADA = Column(String)
    TIPO_CCUSTO = Column(String)

    # Status de afastamento -- independe de alocacao (base/equipe/vaga):
    # marcado na tela Banco de Dados > Colaboradores, exige justificativa.
    AFASTADO = Column(Boolean, nullable=False, default=False)
    JUSTIFICATIVA_AFASTAMENTO = Column(String)
    # quem marcou o afastamento (login como texto, nao id: sobrevive a
    # exclusao do usuario) e quando — migrations/014
    AFASTADO_POR = Column(String)
    AFASTADO_EM = Column(DateTime(timezone=True))
    # "Fora de operacao" tem dois motivos: afastamento (com justificativa) e
    # desligamento. No desligamento AFASTADO fica True (a pessoa sai das vagas
    # e das listas de disponiveis do mesmo jeito) e esta data diz que o motivo
    # e o desligamento -- migrations/027
    DATA_DESLIGAMENTO = Column(Date)

    # Observacao livre (ex.: ferias de X a Y), sem mudar status nem vaga;
    # quem escreveu (login) e quando — migrations/019
    OBSERVACAO = Column(String)
    OBSERVACAO_POR = Column(String)
    OBSERVACAO_EM = Column(DateTime(timezone=True))

    rateios = relationship(
        "Rateio",
        back_populates="colaborador",
        cascade="all, delete-orphan"
    )


class Rateio(Base):
    __tablename__ = "rateios"

    id = Column(Integer, primary_key=True, index=True)

    CHAPA = Column(
        String,
        ForeignKey("colaboradores.CHAPA"),
        nullable=False,
        index=True
    )

    RATEIO_FUNCIONARIO = Column(String)
    GRPCCUSTO = Column(String)

    colaborador = relationship(
        "Colaborador",
        back_populates="rateios"
    )


class Equipe(Base):
    __tablename__ = "equipes"
    __table_args__ = (
        UniqueConstraint("BASE", "PREFIXO", name="uq_equipes_base_prefixo"),
    )

    id = Column(Integer, primary_key=True, index=True)

    BASE = Column(String, nullable=False, index=True)

    PREFIXO = Column(
        String,
        nullable=False,
        index=True
    )

    # Equipe extra: as vagas dela não entram no previsto do Resumo, só no
    # realizado (como a vaga de Folguista Extra) — migrations/029
    EXTRA = Column(Boolean, nullable=False, default=False, server_default="false")

    # Equipe inativa: some das listas e do Resumo, não recebe alocação e, ao ser
    # inativada, os colaboradores dela ficam livres — migrations/029
    ATIVA = Column(Boolean, nullable=False, default=True, server_default="true")

    composicoes = relationship(
        "ComposicaoEquipe",
        back_populates="equipe",
        cascade="all, delete-orphan"
    )


class ComposicaoEquipe(Base):
    __tablename__ = "composicoes_equipes"

    id = Column(Integer, primary_key=True, index=True)

    equipe_id = Column(
        Integer,
        ForeignKey("equipes.id"),
        nullable=False,
        index=True
    )

    FUNÇÃO_ER = Column(String, nullable=False)

    # disciplina da vaga (TIPO EQUIPE). Gravada sempre em maiúsculas: havia
    # "Construção" e "CONSTRUÇÃO" convivendo — ver migrations/023
    ESTRUTURA = Column(String, nullable=False)

    # informados por disciplina (equipe + TIPO EQUIPE), nao por equipe inteira.
    # servem para escopar os futuros usuarios de alocacao.
    SETOR = Column(String, nullable=True)
    SUPERVISOR = Column(String, nullable=True)
    COORDENADOR = Column(String, nullable=True)
    # conta de usuário dona do nome acima, quando há uma com esse nome
    # (preenchido sozinho: ver database/responsaveis_vaga.py) — migrations/024
    SUPERVISOR_ID = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    COORDENADOR_ID = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    # gerente da disciplina (nome e conta), como supervisor e coordenador —
    # migrations/030. Vazio = vale o gerente da hierarquia do coordenador
    GERENTE = Column(String, nullable=True)
    GERENTE_ID = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)

    # None/"PADRAO" = vaga padrao (conta nas vagas da equipe/disciplina).
    # "EXTRA" = Folguista Extra: colaborador alocado sem aumentar a
    # quantidade padrao de vagas (ver ORIGEM_EXTRA em nucleo/equipes.py).
    ORIGEM = Column(String, nullable=True)

    equipe = relationship(
        "Equipe",
        back_populates="composicoes"
    )

    membro = relationship(
        "MembroEquipe",
        back_populates="composicao",
        uselist=False,
        cascade="all, delete-orphan"
    )

    @validates("ESTRUTURA")
    def _estrutura_em_maiusculas(self, _chave, valor):
        return str(valor).strip().upper() if valor is not None else valor


class MembroEquipe(Base):
    __tablename__ = "membros_equipes"
    __table_args__ = (
        UniqueConstraint("CHAPA", name="uq_membros_chapa"),
        UniqueConstraint("composicao_id", name="uq_membros_composicao_id"),
    )

    id = Column(Integer, primary_key=True, index=True)

    composicao_id = Column(
        Integer,
        ForeignKey("composicoes_equipes.id"),
        nullable=False
    )

    CHAPA = Column(
        String,
        ForeignKey("colaboradores.CHAPA"),
        nullable=False
    )

    composicao = relationship(
        "ComposicaoEquipe",
        back_populates="membro"
    )

    colaborador = relationship(
        "Colaborador"
    )


class Usuario(Base):
    """Quem entra no sistema.

    A senha nunca e guardada: fica so o hash gerado pelo werkzeug. NIVEL define
    o que a pessoa pode fazer (ver auth.py, NIVEIS); os vinculos definem sobre
    quais equipes ela pode fazer.
    """

    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)

    USUARIO = Column(String, unique=True, nullable=False, index=True)
    NOME = Column(String, nullable=False)
    SENHA_HASH = Column(String, nullable=False)
    NIVEL = Column(String, nullable=False)
    ATIVO = Column(Boolean, nullable=False, default=True)

    # Conta criada pela propria pessoa na tela de login (POST /api/cadastro) e
    # ainda nao aprovada por um administrador. Enquanto True, ATIVO e False e a
    # conta nao entra — migrations/026
    PENDENTE = Column(Boolean, nullable=False, default=False, server_default="false")

    # Superior direto na hierarquia Gerente -> Coordenador -> Supervisor (o
    # Coordenador de um Supervisor, o Gerente de um Coordenador). O escopo de
    # dados de Gerente/Coordenador e calculado em auth.py somando os vinculos
    # dos Supervisores abaixo dele nesta arvore — nao ha nada gravado aqui
    # alem do proprio elo.
    RESPONSAVEL_ID = Column(Integer, ForeignKey("usuarios.id"), nullable=True)

    # chapa da pessoa no cadastro de colaboradores (opcional): liga a conta ao
    # cadastro e aos Indiretos — migrations/024
    CHAPA = Column(String, nullable=True)

    # perfil da conta: DIRETO (so as equipes do vinculo) ou INDIRETO (le tudo,
    # nao altera a operacao e aloca so no proprio setor de indiretos) — migrations/028
    PERFIL = Column(String, nullable=False, default="DIRETO", server_default="DIRETO")

    CRIADO_EM = Column(DateTime(timezone=True), server_default=func.now())
    ULTIMO_ACESSO = Column(DateTime(timezone=True), nullable=True)

    vinculos = relationship(
        "VinculoUsuario",
        back_populates="usuario",
        cascade="all, delete-orphan"
    )

    subordinados = relationship(
        "Usuario",
        foreign_keys=[RESPONSAVEL_ID],
        backref=backref("responsavel", remote_side=[id]),
    )


class NivelPermissao(Base):
    """Personalizacao das permissoes de um nivel, feita pelo Administrador na
    tela de Usuarios. Ausencia de linhas para um NIVEL = usa o padrao do
    codigo (auth.NIVEIS); a primeira vez que o Administrador salva mudancas
    para aquele nivel, o conjunto completo desejado e gravado aqui.
    """

    __tablename__ = "niveis_permissoes"
    __table_args__ = (
        UniqueConstraint("NIVEL", "PERMISSAO", name="uq_nivel_permissao"),
    )

    id = Column(Integer, primary_key=True, index=True)

    NIVEL = Column(String, nullable=False, index=True)
    PERMISSAO = Column(String, nullable=False)


class VinculoUsuario(Base):
    """Recorte de dados que um usuario enxerga.

    Guardado como pares TIPO/VALOR (BASE=BACABAL, SETOR=Setor Leste,
    SUPERVISOR=Joao...) em vez de colunas fixas, porque um usuario pode ter
    varios vinculos do mesmo tipo e porque os valores sao texto livre,
    cadastrados junto com as vagas.
    """

    __tablename__ = "usuarios_vinculos"
    __table_args__ = (
        UniqueConstraint(
            "usuario_id", "TIPO", "VALOR", name="uq_vinculo_usuario_tipo_valor"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    usuario_id = Column(
        Integer,
        ForeignKey("usuarios.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    TIPO = Column(String, nullable=False)
    VALOR = Column(String, nullable=False)

    usuario = relationship("Usuario", back_populates="vinculos")


class TentativaLogin(Base):
    """Uma tentativa de login que falhou. Serve so para limitar forca bruta
    (ver rotas/acesso.py, limite_de_tentativas_atingido); nao e historico de acesso.
    """

    __tablename__ = "tentativas_login"

    id = Column(Integer, primary_key=True, index=True)

    USUARIO = Column(String, nullable=False)
    IP = Column(String, nullable=True)
    CRIADO_EM = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SetorGerencia(Base):
    """Setor ligado a um gerente no organograma geral dos Indiretos: abaixo
    dele ou, com APOIO, ao lado da linha. RESPONSAVEL_CHAPA vazio = o setor
    inteiro; preenchido = só esse responsável e sua equipe — ver migrations/022."""

    __tablename__ = "setores_gerencia"

    SETOR = Column(String, primary_key=True)
    RESPONSAVEL_CHAPA = Column(String, primary_key=True, default="", server_default="")
    GERENTE_CHAPA = Column(String, nullable=False)
    APOIO = Column(Boolean, nullable=False, default=False, server_default="false")
    ALOCADO_POR = Column(String, nullable=True)
    ALOCADO_EM = Column(DateTime(timezone=True), nullable=True)


class AlocacaoIndireto(Base):
    """Onde um colaborador INDIRETO trabalha: setor, base e responsável.

    Controle nominal (sem vagas): uma linha por indireto. O responsável é por
    pessoa e fica como CHAPA em texto — ver migrations/018.
    """

    __tablename__ = "alocacoes_indiretos"

    id = Column(Integer, primary_key=True, index=True)

    CHAPA = Column(
        String,
        ForeignKey("colaboradores.CHAPA", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    SETOR = Column(String, nullable=False)
    BASE = Column(String, nullable=False)
    RESPONSAVEL_CHAPA = Column(String, nullable=True)
    OBSERVACAO = Column(String, nullable=True)
    # função mostrada na página (uma das do cadastro); NULL = a do cadastro
    # — migrations/020
    FUNCAO = Column(String, nullable=True)
    # organograma: assessoria do responsável (ao lado da linha dele, fora da
    # cadeia principal) — migrations/021
    ASSESSORIA = Column(Boolean, nullable=False, default=False, server_default="false")
    # subdivisão opcional do setor (maiúsculas) — migrations/021
    SUBSETOR = Column(String, nullable=True)
    # bases pelas quais responde no organograma ("BCB,BDC") — migrations/021
    BASES_RESPONSAVEL = Column(String, nullable=True)
    # no organograma, abaixo do bloco desta função (mesmo chefe) — migrations/021
    ABAIXO_DE_FUNCAO = Column(String, nullable=True)
    # vaga do BID que ocupa; vazio = EXTRA no setor — migrations/025
    VAGA_ID = Column(
        Integer,
        ForeignKey("vagas_indiretos.id", ondelete="SET NULL"),
        unique=True,
        nullable=True,
    )
    ALOCADO_POR = Column(String, nullable=True)
    ALOCADO_EM = Column(DateTime(timezone=True), server_default=func.now())


class VagaIndireto(Base):
    """Uma vaga prevista (BID) de indireto: SETOR + FUNÇÃO, uma linha por
    vaga. Quem a ocupa é a alocação com VAGA_ID dela; a função real da pessoa
    pode ser outra. Sem ocupante = vaga vazia — ver migrations/025."""

    __tablename__ = "vagas_indiretos"

    id = Column(Integer, primary_key=True, index=True)

    SETOR = Column(String, nullable=False)
    FUNCAO = Column(String, nullable=False)
    # posição da função no BID do setor (as vagas da mesma função têm a mesma)
    ORDEM = Column(Integer, nullable=False, default=0, server_default="0")
    # onde a vaga fica no organograma (opcional): base e chefe. Vazios = na
    # caixa "Vagas vazias", fora da cadeia
    BASE = Column(String, nullable=True)
    RESPONSAVEL_CHAPA = Column(String, nullable=True)
    CRIADO_POR = Column(String, nullable=True)
    CRIADO_EM = Column(DateTime(timezone=True), server_default=func.now())

