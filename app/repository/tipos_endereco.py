"""Tipos de endereço: os que vêm prontos e os que a casa cadastra."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Endereco, TipoEndereco, TipoEnderecoExtra

LIMITE_NOME = 40


def listar(sessao: Session) -> list[str]:
    """Residencial, Comercial e Virtual primeiro; depois os da casa, em ordem
    alfabética. Um tipo que só existe gravado num endereço (entrou por fora)
    também aparece, para a ficha conseguir mostrá-lo."""
    extras = set(sessao.scalars(select(TipoEnderecoExtra.nome)))
    extras.update(sessao.scalars(select(Endereco.tipo).distinct()))
    padrao = {nome.casefold() for nome in TipoEndereco.PADRAO}
    vistos: set[str] = set()
    outros: list[str] = []
    for nome in sorted(extras, key=str.casefold):
        chave = nome.casefold()
        if chave in padrao or chave in vistos:
            continue
        vistos.add(chave)
        outros.append(nome)
    return [*TipoEndereco.PADRAO, *outros]


def normalizar_nome(nome: str | None) -> str:
    """"  escritório  virtual " -> "Escritório virtual"."""
    limpo = " ".join((nome or "").split())
    return limpo[:1].upper() + limpo[1:]


def criar(sessao: Session, nome: str) -> str:
    """Cadastra um tipo novo e devolve o nome como ficou gravado.

    Se já existe um igual (sem olhar maiúsculas), devolve o existente em vez
    de duplicar."""
    nome = normalizar_nome(nome)
    if not nome:
        raise ValueError("Digite o nome do tipo de endereço.")
    if len(nome) > LIMITE_NOME:
        raise ValueError(f"O nome pode ter até {LIMITE_NOME} letras.")
    for existente in listar(sessao):
        if existente.casefold() == nome.casefold():
            return existente
    sessao.add(TipoEnderecoExtra(nome=nome))
    sessao.flush()
    return nome


def existe(sessao: Session, nome: str) -> bool:
    return any(t.casefold() == (nome or "").casefold() for t in listar(sessao))


def contar_uso(sessao: Session, nome: str) -> int:
    return int(
        sessao.scalar(
            select(func.count(Endereco.id)).where(Endereco.tipo == nome)
        )
        or 0
    )
