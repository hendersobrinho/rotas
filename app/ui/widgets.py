"""Peças de interface reaproveitadas pelas telas."""

from __future__ import annotations

from contextlib import contextmanager
from enum import Enum
from typing import Any, Iterable, Iterator, Type

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.models import Endereco, TipoEndereco
from app.schemas import DadosEndereco
from app.ui.estilo import CORES, marcar


def combo_enum(
    enum_cls: Type[Enum],
    incluir_vazio: bool = False,
    texto_vazio: str = "Todos",
) -> QComboBox:
    """Combo com um item por membro do enum; o dado do item é o próprio membro."""
    combo = QComboBox()
    if incluir_vazio:
        combo.addItem(texto_vazio, None)
    for membro in enum_cls:
        combo.addItem(membro.value, membro)
    return combo


def selecionar_dado(combo: QComboBox, valor: Any) -> None:
    """Seleciona o item cujo `userData` é igual a `valor`."""
    indice = combo.findData(valor)
    combo.setCurrentIndex(indice if indice >= 0 else 0)


def rotulo(texto: str, papel: str = "apoio") -> QLabel:
    """Atalho para um QLabel já marcado com seu papel na folha de estilo."""
    etiqueta = QLabel(texto)
    marcar(etiqueta, papel=papel)
    return etiqueta


def linha_divisoria(horizontal: bool = True) -> QFrame:
    divisor = QFrame()
    if horizontal:
        divisor.setFixedHeight(1)
    else:
        divisor.setFixedWidth(1)
    marcar(divisor, separador=True)
    return divisor


def cartao(plano: bool = False) -> QFrame:
    """Container branco de cantos arredondados usado como bloco de conteúdo."""
    quadro = QFrame()
    marcar(quadro, cartao="plano" if plano else True)
    return quadro


class Etiqueta(QLabel):
    """Pastilha colorida para status e tipo de serviço."""

    def __init__(self, texto: str = "", parent: QWidget | None = None) -> None:
        super().__init__(texto, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.definir(texto, CORES["tinta_media"], CORES["cinza_claro"])

    def definir(self, texto: str, cor: str, fundo: str, riscado: bool = False) -> None:
        self.setText(texto)
        self.setStyleSheet(
            f"background: {fundo}; color: {cor}; border-radius: 6px;"
            "padding: 2px 8px; font-size: 11px; font-weight: 600;"
        )
        fonte = self.font()
        fonte.setStrikeOut(riscado)
        self.setFont(fonte)


class Segmentado(QFrame):
    """Alternativa aos combos para enums curtos: botões lado a lado."""

    mudou = Signal(object)

    def __init__(self, enum_cls: Type[Enum], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        marcar(self, grupo="segmentado")
        self._grupo = QButtonGroup(self)
        self._grupo.setExclusive(True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(3)

        for indice, membro in enumerate(enum_cls):
            botao = QPushButton(membro.value)
            botao.setCheckable(True)
            botao.setCursor(Qt.CursorShape.PointingHandCursor)
            marcar(botao, variante="segmento")
            # Largura do texto em negrito (o marcado engorda) mais o respiro
            # da folha de estilo: sem isto, o layout aperta e corta o rótulo.
            negrito = botao.font()
            negrito.setBold(True)
            botao.setMinimumWidth(
                QFontMetrics(negrito).horizontalAdvance(membro.value) + 34
            )
            self._grupo.addButton(botao, indice)
            layout.addWidget(botao)

        self._botoes = {
            membro: self._grupo.button(indice)
            for indice, membro in enumerate(enum_cls)
        }
        self._grupo.idClicked.connect(self._ao_clicar)
        self._membros = list(enum_cls)
        self.definir_valor(self._membros[0])

    def _ao_clicar(self, indice: int) -> None:
        self.mudou.emit(self._membros[indice])

    def valor(self) -> Any:
        for membro, botao in self._botoes.items():
            if botao.isChecked():
                return membro
        return self._membros[0]

    def definir_valor(self, valor: Any) -> None:
        botao = self._botoes.get(valor)
        (botao or self._botoes[self._membros[0]]).setChecked(True)

    def somente_leitura(self, valor: bool) -> None:
        """Mostra a opção escolhida sem deixar trocar."""
        for botao in self._botoes.values():
            botao.setEnabled(not valor)


def configurar_tabela(
    tabela: QTableWidget,
    colunas: Iterable[str],
    coluna_elastica: int | None = None,
) -> None:
    """Prepara a tabela: só leitura, seleção por linha e colunas ajustadas."""
    colunas = [c.upper() for c in colunas]
    tabela.setColumnCount(len(colunas))
    tabela.setHorizontalHeaderLabels(colunas)
    tabela.verticalHeader().setVisible(False)
    tabela.verticalHeader().setDefaultSectionSize(34)
    tabela.setShowGrid(False)
    tabela.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tabela.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tabela.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    cabecalho = tabela.horizontalHeader()
    cabecalho.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    cabecalho.setHighlightSections(False)
    # Título alinhado com o texto da coluna, e não solto no meio.
    cabecalho.setDefaultAlignment(
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    )
    if coluna_elastica is None:
        cabecalho.setStretchLastSection(True)
    else:
        cabecalho.setStretchLastSection(False)
        cabecalho.setSectionResizeMode(coluna_elastica, QHeaderView.ResizeMode.Stretch)


@contextmanager
def em_lote(tabela: QTableWidget) -> Iterator[None]:
    """Preenche a tabela de uma vez, medindo as colunas só no fim.

    Com as colunas em "ajustar ao conteúdo", cada célula escrita fazia o Qt
    medir a coluna inteira de novo: encher 1.500 linhas levava minutos. Aqui
    as colunas ficam paradas e a tela congelada enquanto se escreve, e no fim
    cada coluna é medida uma única vez.
    """
    cabecalho = tabela.horizontalHeader()
    ajustaveis = [
        coluna for coluna in range(tabela.columnCount())
        if cabecalho.sectionResizeMode(coluna) == QHeaderView.ResizeMode.ResizeToContents
    ]
    tabela.setUpdatesEnabled(False)
    for coluna in ajustaveis:
        cabecalho.setSectionResizeMode(coluna, QHeaderView.ResizeMode.Interactive)
    try:
        yield
    finally:
        for coluna in ajustaveis:
            cabecalho.setSectionResizeMode(coluna, QHeaderView.ResizeMode.ResizeToContents)
        tabela.setUpdatesEnabled(True)


def preencher_linha(
    tabela: QTableWidget, linha: int, textos: Iterable[str], dado: Any = None
) -> None:
    """Escreve uma linha na tabela, guardando `dado` na primeira coluna."""
    for coluna, texto in enumerate(textos):
        item = QTableWidgetItem(texto)
        if coluna == 0 and dado is not None:
            item.setData(Qt.ItemDataRole.UserRole, dado)
        tabela.setItem(linha, coluna, item)


def dado_da_linha(tabela: QTableWidget, linha: int) -> Any:
    item = tabela.item(linha, 0)
    return None if item is None else item.data(Qt.ItemDataRole.UserRole)


# O dado do último item da lista de tipos: não é um tipo, é o "+ Novo tipo".
NOVO_TIPO_ENDERECO = object()
TEXTO_NOVO_TIPO = "+  Novo tipo de endereço…"


def tipos_de_endereco() -> list[str]:
    """Os tipos para a lista: os prontos e os cadastrados. Sem banco, os prontos."""
    from app.db import session_scope
    from app.repository import tipos_endereco as repo_tipos

    try:
        with session_scope() as sessao:
            return repo_tipos.listar(sessao)
    except Exception:  # noqa: BLE001 - a ficha abre mesmo assim
        return list(TipoEndereco.PADRAO)


class ComboTipoEndereco(QComboBox):
    """Residencial, Comercial, Virtual, os tipos da casa e, por último,
    "+ Novo tipo de endereço…", que pergunta o nome e já cadastra."""

    tipo_criado = Signal(str)

    def __init__(self, tipos: list[str] | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._anterior = 0
        self.definir_tipos(tipos if tipos is not None else tipos_de_endereco())
        self.activated.connect(self._ao_escolher)

    def definir_tipos(self, tipos: list[str]) -> None:
        atual = self.valor()
        self.blockSignals(True)
        self.clear()
        for tipo in tipos:
            self.addItem(tipo, tipo)
        self.insertSeparator(self.count())
        self.addItem(TEXTO_NOVO_TIPO, NOVO_TIPO_ENDERECO)
        self.blockSignals(False)
        self.selecionar(atual or (tipos[0] if tipos else None))

    def acrescentar(self, tipo: str) -> None:
        """Um tipo criado em outro endereço da mesma ficha."""
        if self.findData(tipo) >= 0:
            return
        posicao = self.findData(NOVO_TIPO_ENDERECO) - 1  # antes do separador
        self.insertItem(max(posicao, 0), tipo, tipo)

    def valor(self) -> str | None:
        dado = self.currentData()
        return dado if isinstance(dado, str) else None

    def selecionar(self, tipo: str | None) -> None:
        if not tipo:
            return
        indice = self.findData(tipo)
        if indice < 0:  # gravado num endereço, mas fora da lista: mostra mesmo assim
            self.acrescentar(tipo)
            indice = self.findData(tipo)
        self.setCurrentIndex(indice)
        self._anterior = indice

    def _ao_escolher(self, indice: int) -> None:
        if self.itemData(indice) is not NOVO_TIPO_ENDERECO:
            self._anterior = indice
            return
        self.setCurrentIndex(self._anterior)
        nome, ok = QInputDialog.getText(
            self, "Novo tipo de endereço",
            "Nome do tipo (por exemplo: Escritório virtual, Caixa postal):",
        )
        if not ok or not nome.strip():
            return
        from app.db import session_scope
        from app.repository import tipos_endereco as repo_tipos
        from app.ui.mensagens import mostrar_erro

        try:
            with session_scope() as sessao:
                criado = repo_tipos.criar(sessao, nome)
        except Exception as erro:  # noqa: BLE001 - vira mensagem
            mostrar_erro(self, erro, "Não foi possível cadastrar o tipo")
            return
        self.selecionar(criado)
        self.tipo_criado.emit(criado)


class EnderecoForm(QFrame):
    """Um endereço do cliente, dentro da lista de endereços da ficha."""

    remocao_pedida = Signal(object)
    tipo_criado = Signal(str)

    def __init__(
        self, endereco: Endereco | None = None, parent: QWidget | None = None,
        tipos: list[str] | None = None,
    ) -> None:
        super().__init__(parent)
        marcar(self, cartao="plano")
        self.endereco_id: int | None = endereco.id if endereco else None

        self.campo_tipo = ComboTipoEndereco(tipos)
        self.campo_tipo.setMinimumWidth(130)
        self.campo_tipo.setMaximumWidth(220)
        self.campo_tipo.tipo_criado.connect(self.tipo_criado)
        self.rotulo_endereco = QLineEdit()
        self.rotulo_endereco.setPlaceholderText("Matriz, Loja 2, Depósito...")
        self.rotulo_endereco.setMaximumWidth(260)

        self.logradouro = QLineEdit()
        self.numero = QLineEdit()
        self.numero.setMinimumWidth(90)
        self.numero.setMaximumWidth(120)
        self.complemento = QLineEdit()
        self.bairro = QLineEdit()
        self.cidade = QLineEdit()
        self.cep = QLineEdit()
        self.cep.setMinimumWidth(110)
        self.cep.setMaximumWidth(140)
        self.cep.setMaxLength(9)
        self.cep.setPlaceholderText("00000-000")
        self.observacao = QPlainTextEdit()
        self.observacao.setMaximumHeight(56)

        self.lembrancinha = QCheckBox("🎁  Endereço das lembrancinhas")
        self.lembrancinha.setToolTip(
            "Marcado, o cliente entra na lista de lembrancinhas de fim de ano"
            " com este endereço — sem precisar cadastrar de novo."
        )

        self.btn_remover = QPushButton("Remover")
        marcar(self.btn_remover, variante="perigo")
        self.btn_remover.clicked.connect(lambda: self.remocao_pedida.emit(self))

        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(16, 12, 16, 14)
        coluna.setSpacing(10)

        topo = QHBoxLayout()
        topo.setSpacing(8)
        topo.addWidget(self.campo_tipo)
        topo.addWidget(self.rotulo_endereco, 1)
        topo.addStretch(1)
        topo.addWidget(self.lembrancinha)
        topo.addSpacing(8)
        topo.addWidget(self.btn_remover)
        coluna.addLayout(topo)

        grade = QGridLayout()
        grade.setHorizontalSpacing(12)
        grade.setVerticalSpacing(8)
        grade.addWidget(rotulo("Logradouro", "campo"), 0, 0)
        grade.addWidget(self.logradouro, 0, 1)
        grade.addWidget(rotulo("Número", "campo"), 0, 2)
        grade.addWidget(self.numero, 0, 3)
        grade.addWidget(rotulo("Complemento", "campo"), 1, 0)
        grade.addWidget(self.complemento, 1, 1)
        grade.addWidget(rotulo("Bairro", "campo"), 1, 2)
        grade.addWidget(self.bairro, 1, 3)
        grade.addWidget(rotulo("Cidade", "campo"), 2, 0)
        grade.addWidget(self.cidade, 2, 1)
        grade.addWidget(rotulo("CEP", "campo"), 2, 2)
        grade.addWidget(self.cep, 2, 3)
        grade.addWidget(rotulo("Observação", "campo"), 3, 0)
        grade.addWidget(self.observacao, 3, 1, 1, 3)
        grade.setColumnStretch(1, 3)
        grade.setColumnStretch(3, 1)
        coluna.addLayout(grade)

        if endereco is not None:
            self.preencher(endereco)

    def limpar(self) -> None:
        for campo in (
            self.rotulo_endereco,
            self.logradouro,
            self.numero,
            self.complemento,
            self.bairro,
            self.cidade,
            self.cep,
        ):
            campo.clear()
        self.observacao.clear()
        self.lembrancinha.setChecked(False)

    def preencher(self, endereco: Endereco | None) -> None:
        self.limpar()
        if endereco is None:
            return
        self.endereco_id = endereco.id
        self.campo_tipo.selecionar(endereco.tipo)
        self.rotulo_endereco.setText(endereco.rotulo or "")
        self.logradouro.setText(endereco.logradouro or "")
        self.numero.setText(endereco.numero or "")
        self.complemento.setText(endereco.complemento or "")
        self.bairro.setText(endereco.bairro or "")
        self.cidade.setText(endereco.cidade or "")
        self.cep.setText(endereco.cep or "")
        self.observacao.setPlainText(endereco.observacao or "")
        self.lembrancinha.setChecked(bool(endereco.lembrancinha))

    def somente_leitura(self, valor: bool) -> None:
        for campo in (
            self.rotulo_endereco,
            self.logradouro,
            self.numero,
            self.complemento,
            self.bairro,
            self.cidade,
            self.cep,
        ):
            campo.setReadOnly(valor)
            marcar(campo, leitura=valor)
        self.observacao.setReadOnly(valor)
        marcar(self.observacao, leitura=valor)
        self.campo_tipo.setEnabled(not valor)
        self.lembrancinha.setEnabled(not valor)
        self.btn_remover.setVisible(not valor)

    def dados(self) -> DadosEndereco:
        return DadosEndereco(
            tipo=self.campo_tipo.valor() or TipoEndereco.COMERCIAL,
            id=self.endereco_id,
            rotulo=self.rotulo_endereco.text(),
            logradouro=self.logradouro.text(),
            numero=self.numero.text(),
            complemento=self.complemento.text(),
            bairro=self.bairro.text(),
            cidade=self.cidade.text(),
            cep=self.cep.text(),
            observacao=self.observacao.toPlainText(),
            lembrancinha=self.lembrancinha.isChecked(),
        )
