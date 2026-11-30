"""Camada de acesso a dados: só SQLAlchemy, nada de interface."""

from app.repository import (
    clientes,
    eventos,
    lembrancinhas,
    logs,
    recorrencias,
    socios,
    solicitantes,
    tipos_endereco,
    tipos_servico,
    usuarios,
)

__all__ = [
    "clientes",
    "eventos",
    "lembrancinhas",
    "logs",
    "recorrencias",
    "socios",
    "solicitantes",
    "tipos_endereco",
    "tipos_servico",
    "usuarios",
]
