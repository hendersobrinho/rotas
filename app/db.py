"""Conexão com o PostgreSQL e gerenciamento de sessões do SQLAlchemy."""

from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator
from urllib.parse import quote_plus

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def database_url() -> str:
    """Monta a URL de conexão a partir das variáveis de ambiente.

    Use ROTAS_DATABASE_URL para informar a URL completa ou, alternativamente,
    as variáveis separadas (ROTAS_DB_HOST, ROTAS_DB_PORT, ...).
    """
    url = os.getenv("ROTAS_DATABASE_URL")
    if url:
        return url

    usuario = quote_plus(os.getenv("ROTAS_DB_USER", "postgres"))
    senha = quote_plus(os.getenv("ROTAS_DB_PASSWORD", ""))
    host = os.getenv("ROTAS_DB_HOST", "localhost")
    porta = os.getenv("ROTAS_DB_PORT", "5432")
    banco = os.getenv("ROTAS_DB_NAME", "rotas")

    credenciais = usuario if not senha else f"{usuario}:{senha}"
    return f"postgresql+psycopg://{credenciais}@{host}:{porta}/{banco}"


def url_mascarada() -> str:
    """Mesma URL, com a senha escondida — segura para mensagens e logs."""
    return make_url(database_url()).render_as_string(hide_password=True)


# Quanto esperar por um servidor que não responde. Sem isto, um banco fora do
# ar numa rede que engole o pacote (firewall que descarta em vez de recusar)
# deixa o programa preso no connect do sistema operacional — no Windows isso
# passa de vinte segundos, e antes da primeira janela: o processo abre e não
# aparece nada na tela. Com o limite, o erro chega rápido e a tela de Conexão
# assume. O libpq não aceita menos de 2 segundos.
ESPERA_CONEXAO = max(2, int(os.getenv("ROTAS_DB_TIMEOUT", "5")))


def get_engine() -> Engine:
    """Engine único da aplicação, criado na primeira chamada."""
    global _engine
    if _engine is None:
        _engine = create_engine(
            database_url(),
            echo=os.getenv("ROTAS_SQL_ECHO") == "1",
            pool_pre_ping=True,
            connect_args={"connect_timeout": ESPERA_CONEXAO},
        )
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _session_factory
    if _session_factory is None:
        # expire_on_commit=False permite ler os atributos dos objetos depois de
        # a sessão ser fechada, o que simplifica muito o uso nas telas.
        _session_factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _session_factory


@contextmanager
def session_scope() -> Iterator[Session]:
    """Abre uma sessão, faz commit no fim e rollback em caso de erro."""
    sessao = get_session_factory()()
    try:
        yield sessao
        sessao.commit()
    except Exception:
        sessao.rollback()
        raise
    finally:
        sessao.close()


def reiniciar() -> None:
    """Esquece a conexão atual — usado quando a configuração muda."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def init_db() -> None:
    """Cria as tabelas que ainda não existem e acerta os dados antigos."""
    from app.models import Base  # import local evita dependência circular

    Base.metadata.create_all(get_engine())
    _aplicar_migracoes()


def _aplicar_migracoes() -> None:
    """Roda, uma vez por banco, os acertos de dados que ainda não rodaram.

    A anotação em `migracoes_aplicadas` entra antes do acerto e na mesma
    transação: se outro computador abrir o programa ao mesmo tempo, o banco o
    faz esperar e, quando este terminar, ele encontra a anotação e não repete.
    Se o acerto falhar, a anotação some junto e a próxima abertura tenta de novo.
    Já aplicadas, cada uma custa só esta tentativa de inserir uma linha.
    """
    from sqlalchemy.dialects.postgresql import insert

    from app.models import MigracaoAplicada

    for nome, acerto in MIGRACOES:
        with session_scope() as sessao:
            anotada = sessao.execute(
                insert(MigracaoAplicada)
                .values(nome=nome)
                .on_conflict_do_nothing()
                .returning(MigracaoAplicada.nome)
            ).first()
            if anotada is not None:
                acerto(sessao)


# Os campos de texto que o cadastro de clientes grava em maiúsculas (ver
# app/schemas.py). Os nomes são os mesmos nos modelos e nos schemas.
CAMPOS_EM_MAIUSCULAS = {
    "Cliente": ("nome", "apelido", "telefone", "observacao"),
    "Endereco": (
        "rotulo", "logradouro", "numero", "complemento",
        "bairro", "cidade", "cep", "observacao",
    ),
}


def _clientes_em_maiusculas(sessao: Session) -> None:
    """Passa para maiúsculas o que foi gravado antes de existir essa regra."""
    from sqlalchemy import select, update

    from app import models
    from app.schemas import maiusculo

    for nome_modelo, campos in CAMPOS_EM_MAIUSCULAS.items():
        modelo = getattr(models, nome_modelo)
        colunas = [getattr(modelo, campo) for campo in campos]
        for linha in sessao.execute(select(modelo.id, *colunas)).all():
            mudancas = {
                campo: maiusculo(valor)
                for campo, valor in zip(campos, linha[1:])
                if valor is not None and valor != maiusculo(valor)
            }
            if mudancas:
                sessao.execute(
                    update(modelo).where(modelo.id == linha.id).values(**mudancas)
                )


def _endereco_da_lembrancinha(sessao: Session) -> None:
    """Coluna que marca o endereço das lembrancinhas (bancos criados antes dela)."""
    from sqlalchemy import text

    sessao.execute(text(
        "ALTER TABLE enderecos ADD COLUMN IF NOT EXISTS"
        " lembrancinha BOOLEAN NOT NULL DEFAULT false"
    ))


def _contatos_do_cliente(sessao: Session) -> None:
    """Quem recebe: coluna nos serviços e nas regras, e o telefone antigo vira
    o primeiro contato de cada cliente."""
    from sqlalchemy import text

    for tabela in ("eventos", "recorrencias"):
        sessao.execute(text(
            f"ALTER TABLE {tabela} ADD COLUMN IF NOT EXISTS contato_id INTEGER"
            " REFERENCES contatos_cliente(id) ON DELETE SET NULL"
        ))
    sessao.execute(text(
        "CREATE INDEX IF NOT EXISTS ix_eventos_contato_id ON eventos (contato_id)"
    ))
    sessao.execute(text(
        "INSERT INTO contatos_cliente (cliente_id, telefone)"
        " SELECT c.id, c.telefone FROM clientes c"
        " WHERE coalesce(trim(c.telefone), '') <> ''"
        " AND NOT EXISTS (SELECT 1 FROM contatos_cliente k WHERE k.cliente_id = c.id)"
    ))


def _tipo_de_endereco_em_texto(sessao: Session) -> None:
    """O tipo do endereço deixa de ser um enum do banco e vira texto, para a
    casa poder cadastrar tipos novos (Virtual e os que vierem).

    Nos bancos antigos a coluna é o enum `tipo_endereco`, que grava o nome do
    membro (COMERCIAL); passa a guardar o rótulo (Comercial). Nos criados já
    nesta versão a coluna nasce texto e só o acerto dos valores roda.
    """
    from sqlalchemy import text

    tipo_da_coluna = sessao.execute(text(
        "SELECT data_type FROM information_schema.columns"
        " WHERE table_schema = current_schema()"
        " AND table_name = 'enderecos' AND column_name = 'tipo'"
    )).scalar()
    if tipo_da_coluna == "USER-DEFINED":
        sessao.execute(text(
            "ALTER TABLE enderecos ALTER COLUMN tipo TYPE VARCHAR(40)"
            " USING tipo::text"
        ))
        sessao.execute(text("DROP TYPE IF EXISTS tipo_endereco"))
    sessao.execute(text(
        "UPDATE enderecos SET tipo = CASE tipo"
        " WHEN 'COMERCIAL' THEN 'Comercial'"
        " WHEN 'RESIDENCIAL' THEN 'Residencial' END"
        " WHERE tipo IN ('COMERCIAL', 'RESIDENCIAL')"
    ))


# Em ordem; o nome é a chave gravada no banco e não pode mudar depois de
# publicado. Um acerto novo entra no fim, com nome novo.
MIGRACOES = (
    ("2026-10-clientes-em-maiusculas", _clientes_em_maiusculas),
    ("2026-11-endereco-da-lembrancinha", _endereco_da_lembrancinha),
    ("2026-11-contatos-do-cliente", _contatos_do_cliente),
    ("2026-11-tipo-de-endereco-em-texto", _tipo_de_endereco_em_texto),
)
