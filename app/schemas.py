"""Estruturas simples usadas para levar dados da interface até o repository.

A UI monta um destes objetos a partir dos campos do formulário; o repository
recebe apenas dados, sem saber que existe PySide6.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.models import (
    FrequenciaRecorrencia,
    Periodo,
    StatusEvento,
    TipoCliente,
)


def _limpar(texto: str | None) -> str | None:
    """Converte string vazia/espaços em None e remove sobras nas pontas."""
    if texto is None:
        return None
    texto = texto.strip()
    return texto or None


def maiusculo(texto: str | None) -> str | None:
    """Limpa e passa para maiúsculas — o padrão do cadastro de clientes.

    Usa o upper do Python, e não o do banco, porque o do PostgreSQL depende da
    configuração de idioma do servidor e pode deixar “josé” como “JOSé”.
    """
    texto = _limpar(texto)
    return texto.upper() if texto else None


@dataclass
class DadosEndereco:
    # "Residencial", "Comercial", "Virtual" ou um tipo cadastrado (TipoEndereco).
    tipo: str
    # Preenchido quando o endereço já existe; None quando é um novo.
    id: int | None = None
    rotulo: str | None = None
    logradouro: str | None = None
    numero: str | None = None
    complemento: str | None = None
    bairro: str | None = None
    cidade: str | None = None
    cep: str | None = None
    observacao: str | None = None
    lembrancinha: bool = False

    def normalizado(self) -> "DadosEndereco":
        return DadosEndereco(
            tipo=self.tipo,
            id=self.id,
            rotulo=maiusculo(self.rotulo),
            logradouro=maiusculo(self.logradouro),
            numero=maiusculo(self.numero),
            complemento=maiusculo(self.complemento),
            bairro=maiusculo(self.bairro),
            cidade=maiusculo(self.cidade),
            cep=maiusculo(self.cep),
            observacao=maiusculo(self.observacao),
            lembrancinha=bool(self.lembrancinha),
        )

    def esta_vazio(self) -> bool:
        dados = self.normalizado()
        return not any(
            (
                dados.rotulo,
                dados.logradouro,
                dados.numero,
                dados.complemento,
                dados.bairro,
                dados.cidade,
                dados.cep,
                dados.observacao,
            )
        )


@dataclass
class DadosContato:
    """Quem recebe no cliente e o telefone dela."""

    responsavel: str | None = None
    telefone: str | None = None
    # Preenchido quando o contato já existe; None quando é novo.
    id: int | None = None

    def normalizado(self) -> "DadosContato":
        return DadosContato(
            responsavel=maiusculo(self.responsavel),
            telefone=maiusculo(self.telefone),
            id=self.id,
        )

    def esta_vazio(self) -> bool:
        dados = self.normalizado()
        return not (dados.responsavel or dados.telefone)


@dataclass
class DadosCliente:
    tipo: TipoCliente
    nome: str
    apelido: str | None = None
    # Só um telefone, sem responsável: é o que a planilha traz. A tela manda
    # a lista inteira em `contatos`; None ali quer dizer "não mexer".
    telefone: str | None = None
    observacao: str | None = None
    enderecos: list[DadosEndereco] = field(default_factory=list)
    contatos: list[DadosContato] | None = None

    def normalizado(self) -> "DadosCliente":
        return DadosCliente(
            tipo=self.tipo,
            nome=maiusculo(self.nome) or "",
            apelido=maiusculo(self.apelido),
            telefone=maiusculo(self.telefone),
            observacao=maiusculo(self.observacao),
            enderecos=[e.normalizado() for e in self.enderecos],
            contatos=(
                None if self.contatos is None
                else [c.normalizado() for c in self.contatos]
            ),
        )


@dataclass
class DadosTipoServico:
    nome: str
    estilo: str = "azul"
    ativo: bool = True

    def normalizado(self) -> "DadosTipoServico":
        return DadosTipoServico(
            nome=(self.nome or "").strip(),
            estilo=(self.estilo or "azul").strip(),
            ativo=self.ativo,
        )


@dataclass
class DadosSolicitante:
    nome: str
    setor: str | None = None
    ativo: bool = True

    def normalizado(self) -> "DadosSolicitante":
        return DadosSolicitante(
            nome=(self.nome or "").strip(),
            setor=_limpar(self.setor),
            ativo=self.ativo,
        )


@dataclass
class DadosRecorrencia:
    """Regra de um serviço fixo, como a tela a descreve."""

    cliente_id: int
    tipo_servico_id: int
    frequencia: FrequenciaRecorrencia
    periodo: Periodo = Periodo.MANHA
    endereco_id: int | None = None
    solicitante_id: int | None = None
    contato_id: int | None = None
    dia_semana: int | None = None
    ordinal: int | None = None
    dia_mes: int | None = None
    apenas_util: bool = True
    ativo: bool = True

    def normalizado(self) -> "DadosRecorrencia":
        return DadosRecorrencia(
            cliente_id=self.cliente_id,
            tipo_servico_id=self.tipo_servico_id,
            frequencia=self.frequencia,
            periodo=self.periodo,
            endereco_id=self.endereco_id,
            solicitante_id=self.solicitante_id,
            contato_id=self.contato_id,
            dia_semana=self.dia_semana,
            ordinal=self.ordinal,
            dia_mes=self.dia_mes,
            apenas_util=self.apenas_util,
            ativo=self.ativo,
        )


@dataclass
class DadosUsuario:
    nome: str
    login: str
    senha: str | None = None   # vazio ao editar = mantém a senha atual
    ativo: bool = True

    def normalizado(self) -> "DadosUsuario":
        return DadosUsuario(
            nome=(self.nome or "").strip(),
            login=(self.login or "").strip().lower(),
            senha=self.senha or None,
            ativo=self.ativo,
        )


@dataclass
class DadosEvento:
    cliente_id: int
    tipo_servico_id: int
    data: date
    periodo: Periodo
    endereco_id: int | None = None
    solicitante_id: int | None = None
    status: StatusEvento = StatusEvento.PENDENTE
    motivo: str | None = None
    contato_id: int | None = None

    def normalizado(self) -> "DadosEvento":
        return DadosEvento(
            cliente_id=self.cliente_id,
            tipo_servico_id=self.tipo_servico_id,
            data=self.data,
            periodo=self.periodo,
            endereco_id=self.endereco_id,
            solicitante_id=self.solicitante_id,
            status=self.status,
            motivo=_limpar(self.motivo),
            contato_id=self.contato_id,
        )


@dataclass
class DadosRemarcacao:
    """O que a tela informa ao dizer que um serviço não deu para fazer."""

    motivo: str | None = None
    nova_data: date | None = None
    novo_periodo: Periodo | None = None

    def normalizado(self) -> "DadosRemarcacao":
        return DadosRemarcacao(
            motivo=_limpar(self.motivo),
            nova_data=self.nova_data,
            novo_periodo=self.novo_periodo,
        )


@dataclass
class FiltroEventos:
    """Filtros opcionais da listagem de eventos."""

    cliente_id: int | None = None
    status: StatusEvento | None = None
    tipo_servico_id: int | None = None
    solicitante_id: int | None = None
    data_inicio: date | None = None
    data_fim: date | None = None


@dataclass
class DadosDestinatario:
    """Destinatário de lembrancinha — gravado em maiúsculas, como os clientes."""

    nome: str
    contato: str | None = None
    telefone: str | None = None
    logradouro: str | None = None
    numero: str | None = None
    complemento: str | None = None
    bairro: str | None = None
    cidade: str | None = None
    cep: str | None = None
    presente: str | None = None
    observacao: str | None = None
    cliente_id: int | None = None
    ativo: bool = True

    CAMPOS_DE_TEXTO = (
        "nome", "contato", "telefone", "logradouro", "numero", "complemento",
        "bairro", "cidade", "cep", "presente", "observacao",
    )

    def normalizado(self) -> "DadosDestinatario":
        textos = {campo: maiusculo(getattr(self, campo)) for campo in self.CAMPOS_DE_TEXTO}
        textos["nome"] = textos["nome"] or ""
        return DadosDestinatario(
            **textos, cliente_id=self.cliente_id, ativo=self.ativo
        )
