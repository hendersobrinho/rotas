"""Relatório das lembrancinhas em PDF, para imprimir.

Sai a lista que está na tela (com a busca e o filtro aplicados), numa folha A4
deitada: nome da empresa, a quem entregar, telefone, presente, endereço, a
situação no ano e uma coluna em branco para quem entregar assinar ou anotar.
Cabeçalho e rodapé são os mesmos do PDF da rota (app/ui/relatorio_pdf.py).
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QMarginsF, QRectF, QSizeF
from PySide6.QtGui import (
    QFont,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QTextDocument,
)

from app.models import DestinatarioLembrancinha, SituacaoLembrancinha
from app.repository import lembrancinhas as repo
from app.ui.estilo import CORES_CLARAS as CORES
from app.ui.estilo import FONTE_UI
from app.ui.relatorio_pdf import (
    ESCALA,
    RESOLUCAO,
    _desenhar_cabecalho,
    _desenhar_rodape,
    _escapar,
    _mm,
)

NOME_DO_RELATORIO = "Lembrancinhas de fim de ano"
MARGEM_MM = 11.0
CORPO = 7.0
ALTO_CABECALHO_MM = 17.0
ALTO_RODAPE_MM = 9.0

COR_SITUACAO = {
    SituacaoLembrancinha.A_ENTREGAR: ("#B4471B", "#FBE7DC"),
    SituacaoLembrancinha.ENTREGUE: ("#1F7A4D", "#DDF2E6"),
    SituacaoLembrancinha.NAO_ENVIAR: ("#5B6475", "#ECEEF2"),
}


def _situacao(destinatario: DestinatarioLembrancinha, ano: int) -> tuple[str, str, str]:
    """Texto, cor e fundo da situação; quem saiu da lista aparece como tal."""
    if not destinatario.ativo:
        return "Fora da lista", "#5B6475", "#ECEEF2"
    situacao = destinatario.situacao_no_ano(ano)
    cor, fundo = COR_SITUACAO[situacao]
    texto = situacao.value
    entrega = destinatario.entrega_do_ano(ano)
    if situacao is SituacaoLembrancinha.ENTREGUE and entrega and entrega.entregue_em:
        texto += f" {entrega.entregue_em.strftime('%d/%m')}"
    return texto, cor, fundo


def _endereco(destinatario: DestinatarioLembrancinha) -> str:
    rua = destinatario.logradouro or ""
    if rua and destinatario.numero:
        rua = f"{rua}, {destinatario.numero}"
    if rua and destinatario.complemento:
        rua = f"{rua} · {destinatario.complemento}"
    lugar = " · ".join(p for p in (destinatario.bairro, destinatario.cidade) if p)
    if destinatario.cep:
        lugar = f"{lugar} · CEP {destinatario.cep}" if lugar else f"CEP {destinatario.cep}"
    if not rua and not lugar:
        return f'<span style="color:{CORES["tinta_fraca"]};">Sem endereço</span>'
    linhas = [_escapar(rua)] if rua else []
    if lugar:
        linhas.append(
            f'<span style="color:{CORES["tinta_media"]};">{_escapar(lugar)}</span>'
        )
    return "<br>".join(linhas)


def montar_html(
    destinatarios: list[DestinatarioLembrancinha], ano: int, descricao: str
) -> str:
    del descricao  # vai no cabeçalho (ver gerar_pdf)
    b = CORPO * ESCALA
    fio = f"{max(1, round(ESCALA * 0.35))}px"
    pad = round(b * 0.45)
    resumo = repo.resumo_do_ano(destinatarios, ano)

    def pastilha(texto: str, cor: str, fundo: str) -> str:
        return (
            f'<span style="background:{fundo}; color:{cor}; font-weight:700;">'
            f"&nbsp;{_escapar(texto)}&nbsp;</span>"
        )

    contagem = "&nbsp;&nbsp;".join(
        pastilha(f"{situacao.value}: {resumo[situacao]}", *COR_SITUACAO[situacao])
        for situacao in SituacaoLembrancinha
    )
    partes = [
        "<html><body>",
        # Título e filtro já vão no cabeçalho da página; aqui, só a contagem.
        f'<div style="font-size:{b * 0.95:.2f}pt;">{contagem}</div>',
        f'<div style="margin-top:{round(b * 0.8)}px;"></div>',
        f'<table width="100%" cellspacing="0" cellpadding="{pad}"'
        f' style="border-collapse:collapse;">',
    ]
    cabecalho = (
        ("#", "3%"), ("Empresa / destinatário", "22%"), ("A quem entregar", "12%"),
        ("Telefone", "10%"), ("Presente", "10%"), ("Endereço", "24%"),
        ("Situação", "8%"), ("Recebido por", "11%"),
    )
    partes.append("<thead><tr>")
    for titulo, largura in cabecalho:
        partes.append(
            f'<th width="{largura}" align="left" style="background:{CORES["marca"]};'
            f' color:#FFFFFF; font-size:{b * 0.78:.2f}pt; font-weight:700;">'
            f"{titulo.upper()}</th>"
        )
    partes.append("</tr></thead>")

    for numero, d in enumerate(destinatarios, start=1):
        fundo = CORES["papel_suave"] if numero % 2 == 0 else "#FFFFFF"
        texto, cor, fundo_pastilha = _situacao(d, ano)
        celula = (
            f'style="background:{fundo}; border-bottom:{fio} solid {CORES["pauta"]};'
            f' font-size:{b * 0.88:.2f}pt;" valign="top"'
        )
        nome = f"<b>{_escapar(d.nome)}</b>"
        if d.observacao:
            nome += (
                f'<br><span style="color:{CORES["tinta_media"]};'
                f' font-size:{b * 0.76:.2f}pt;">{_escapar(d.observacao)}</span>'
            )
        partes.append(
            "<tr>"
            f'<td {celula}><span style="color:{CORES["tinta_fraca"]};">{numero}</span></td>'
            f"<td {celula}>{nome}</td>"
            f"<td {celula}>{_escapar(d.contato or '—')}</td>"
            f"<td {celula}>{_escapar(d.telefone or '—').replace(' ', '&nbsp;')}</td>"
            f"<td {celula}>{_escapar(d.presente or '—')}</td>"
            f"<td {celula}>{_endereco(d)}</td>"
            f"<td {celula}>{pastilha(texto, cor, fundo_pastilha)}</td>"
            f"<td {celula}>&nbsp;</td>"
            "</tr>"
        )
    partes.append("</table>")
    partes.append(
        f'<div style="margin-top:{round(b * 0.8)}px; font-size:{b * 0.78:.2f}pt;'
        f' color:{CORES["tinta_fraca"]};">Fim da lista · {len(destinatarios)}'
        " destinatário(s)</div></body></html>"
    )
    return "".join(partes)


def gerar_pdf(
    caminho: str | Path,
    destinatarios: list[DestinatarioLembrancinha],
    ano: int,
    descricao: str = "Todos da lista",
) -> Path:
    """A4 deitado, com o mesmo cabeçalho e rodapé do PDF da rota."""
    destino = Path(caminho)
    escritor = QPdfWriter(str(destino))
    escritor.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    escritor.setPageOrientation(QPageLayout.Orientation.Landscape)
    escritor.setPageMargins(QMarginsF(*([MARGEM_MM] * 4)), QPageLayout.Unit.Millimeter)
    escritor.setResolution(RESOLUCAO)
    escritor.setTitle(f"{NOME_DO_RELATORIO} · {ano}")
    escritor.setCreator("Rotas")

    largura = escritor.width()
    altura = escritor.height()
    alto_cabecalho = _mm(ALTO_CABECALHO_MM)
    alto_rodape = _mm(ALTO_RODAPE_MM)
    folga = _mm(2.5)
    alto_miolo = altura - alto_cabecalho - alto_rodape - 2 * folga

    documento = QTextDocument()
    documento.setDefaultFont(QFont(FONTE_UI, round(CORPO * ESCALA)))
    documento.setDocumentMargin(0)
    documento.setHtml(montar_html(destinatarios, ano, descricao))
    documento.setPageSize(QSizeF(largura, alto_miolo))
    paginas = max(1, documento.pageCount())

    subtitulo = f"Lista de {ano} · {descricao}"
    resumo = f"{len(destinatarios)} destinatário(s)"

    pintor = QPainter(escritor)
    pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
    pintor.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    try:
        for indice in range(paginas):
            if indice:
                escritor.newPage()
            _desenhar_cabecalho(
                pintor, largura, alto_cabecalho, subtitulo, resumo, False,
                NOME_DO_RELATORIO,
            )
            pintor.save()
            pintor.translate(0, alto_cabecalho + folga - indice * alto_miolo)
            documento.drawContents(
                pintor, QRectF(0, indice * alto_miolo, largura, alto_miolo)
            )
            pintor.restore()
            _desenhar_rodape(
                pintor, altura - alto_rodape, largura, alto_rodape,
                indice + 1, paginas, False,
            )
    finally:
        pintor.end()
    return destino
