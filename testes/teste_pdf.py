"""Verifica o PDF: cabeçalho e rodapé, cores da marca, atrasados, folha deitada
e versão celular."""

from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

from comum import RAIZ, preparar_ambiente, semear

preparar_ambiente()

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication([])

from app.ui.datas import inicio_da_semana  # noqa: E402
from app.ui.estilo import CORES  # noqa: E402
from app.ui.relatorio_pdf import (  # noqa: E402
    FORMATOS,
    FormatoPdf,
    carregar_atrasados,
    carregar_dias,
    gerar_pdf,
    montar_html,
)

SAIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "testes" / ".saida"
SAIDA.mkdir(parents=True, exist_ok=True)

dados = semear()
hoje = dados["hoje"]
dia = carregar_dias(hoje, hoje)
inicio = inicio_da_semana(hoje)
semana = carregar_dias(inicio, inicio + timedelta(days=6))

# ---- conteúdo ------------------------------------------------------------
html_tabela = montar_html("Teste", dia, 9.5, "tabela")
html_lista = montar_html("Teste", dia, 8.0, "lista")
# O logotipo e a faixa tricolor saem no cabeçalho desenhado em cada página;
# o miolo abre com o título e os números da rota.
assert "SERVIÇOS" in html_tabela and "MANHÃ" in html_tabela, "resumo no topo"
assert "#203461" in html_tabela, "azul da marca no resumo"
assert "PENDENTES DE DIAS ANTERIORES" not in html_tabela, "sem atrasados, sem seção"

# Atrasados escolhidos para ir junto: seção própria, antes do dia, com a data
# de origem em cada serviço.
levar = dia[0][1][:2]
html_atrasos = montar_html("Teste", dia, 9.5, "tabela", atrasados=levar)
assert "PENDENTES DE DIAS ANTERIORES" in html_atrasos
assert html_atrasos.index("PENDENTES DE DIAS") < html_atrasos.rindex("PANIFICADORA")
assert "ATRASADOS SEM BAIXA" in html_atrasos, "contagem no resumo"
assert carregar_atrasados(hoje) == [] or all(
    e.data < hoje for e in carregar_atrasados(hoje)
)
print("ok atrasados: seção própria antes do dia e contagem no resumo")

# o fio é imagem: confere as três cores direto nos pixels
from app.ui import marca  # noqa: E402

fio = marca.fio_imagem(1000, 6)
# Âmbar 25% · ciano 33% · marinho 42%, nessa ordem.
cores = [fio.pixelColor(x, 3).name().upper() for x in (100, 400, 900)]
assert cores == ["#F9B259", "#4BBDCD", "#203461"], cores
print("ok fio tricolor:", ", ".join(sorted(cores)))

logotipo = marca.imagem(120)
assert logotipo.width() > logotipo.height(), "logotipo deitado, proporção mantida"
assert marca.imagem(64, simbolo=True).width() < logotipo.width()
assert "PANIFICADORA ESTRELA DO ORIENTE LTDA" in html_tabela
assert "Tratar por <b>PADARIA DA ANA</b>" in html_tabela
assert "Obs.: FALAR COM A ANA" in html_tabela
assert "maps/search" in html_tabela and "↗ mapa" in html_tabela
assert "QUEM PEDIU" in html_tabela, "cabeçalho de colunas só no modo tabela"
assert "QUEM PEDIU" not in html_lista
print("ok html: logotipo, cores da marca, colunas e vínculos")

# ---- agrupamento por cidade e bairro ------------------------------------
from app.ui.relatorio_pdf import SEM_CIDADE, agrupar_por_local  # noqa: E402

eventos_do_dia = dia[0][1]
grupos = agrupar_por_local(eventos_do_dia)
nomes = [cidade for cidade, _ in grupos]
assert nomes == sorted(
    nomes, key=lambda n: (1 if n == SEM_CIDADE else 0, n.casefold())
), nomes
assert nomes[-1] == SEM_CIDADE, "quem não tem endereço fica por último"
for cidade, bairros in grupos:
    rotulos = [bairro for bairro, _ in bairros]
    assert rotulos == sorted(rotulos, key=str.casefold) or "Sem bairro" in rotulos[-1]
    for _bairro, lista in bairros:
        periodos = [e.periodo.name for e in lista]
        assert periodos == sorted(periodos), "manhã antes da tarde dentro do bairro"
assert sum(len(l) for _c, bs in grupos for _b, l in bs) == len(eventos_do_dia)
print("ok agrupamento:", " | ".join(
    f"{cidade}: {', '.join(b for b, _ in bairros)}" for cidade, bairros in grupos))

for texto in (html_tabela, html_lista):
    assert "BELO HORIZONTE" in texto, "faixa da cidade"
    assert "SAVASSI" in texto and "FLORESTA" in texto, "faixa do bairro"
    assert "MANHÃ" in texto and "TARDE" in texto, "período virou etiqueta"
posicao_cidade = html_tabela.index("BELO HORIZONTE")
assert posicao_cidade < html_tabela.index("SAVASSI") < html_tabela.index("PADARIA")
print("ok relatório: cidade, depois bairro, depois os serviços")

# ---- páginas -------------------------------------------------------------
assert FORMATOS["A4"]["deitada"] is True and FORMATOS["A4"]["modo"] == "tabela"
assert FORMATOS["Celular"]["deitada"] is False
assert FORMATOS["Celular"]["base"] < FORMATOS["A4"]["base"], "celular com corpo menor"
print("ok formatos: A4 deitado em tabela, celular em pé e com letra menor")

for nome, conteudo, formato, atrasados in (
    ("dia_a4", dia, FormatoPdf.A4, None),
    ("semana_a4", semana, FormatoPdf.A4, None),
    ("dia_a4_atrasados", dia, FormatoPdf.A4, levar),
    ("dia_celular", dia, FormatoPdf.CELULAR, None),
    ("semana_celular", semana, FormatoPdf.CELULAR, levar),
):
    destino = gerar_pdf(
        SAIDA / f"{nome}.pdf", "Agenda do motoboy", conteudo, formato, atrasados
    )
    bruto = destino.read_bytes()
    assert b"/URI" in bruto and b"/Link" in bruto, f"{nome}: link do mapa"
    assert b"/Image" in bruto, f"{nome}: logotipo embutido"
    print(f"ok pdf {nome:<16} {len(bruto)/1024:6.1f} KB")


# ---- relatório das lembrancinhas ------------------------------------------
from datetime import date  # noqa: E402

from app.db import session_scope  # noqa: E402
from app.models import SituacaoLembrancinha  # noqa: E402
from app.repository import lembrancinhas as repo_lembrancinhas  # noqa: E402
from app.schemas import DadosDestinatario  # noqa: E402
from app.ui.relatorio_lembrancinhas import (  # noqa: E402
    gerar_pdf as gerar_pdf_lembrancinhas,
    montar_html as html_lembrancinhas,
)

ano = date.today().year
with session_scope() as sessao:
    for indice in range(45):  # passa de uma página
        destinatario = repo_lembrancinhas.criar(sessao, DadosDestinatario(
            nome=f"Empresa {indice:02d} & Filhos LTDA", contato="Recepção",
            telefone="(31) 3333-0000", logradouro="Rua A", numero=str(indice),
            bairro="Centro", cidade="Belo Horizonte", presente="Cesta"))
        if indice % 3 == 0:
            repo_lembrancinhas.definir_situacao(
                sessao, destinatario.id, ano, SituacaoLembrancinha.ENTREGUE)
    lista = repo_lembrancinhas.listar(sessao)

html = html_lembrancinhas(lista, ano, "Todos da lista")
assert "EMPRESA 00 &amp; FILHOS LTDA" in html, "nome escapado"
assert "Entregue" in html and "A entregar" in html
destino = gerar_pdf_lembrancinhas(SAIDA / "lembrancinhas.pdf", lista, ano)
bruto = destino.read_bytes()
assert b"/Image" in bruto, "logotipo embutido"
print(f"ok pdf lembrancinhas    {len(bruto)/1024:6.1f} KB")
print("TESTE PDF OK")
