"""Teste estático de segurança do frontend (Prompt 1).

Lê index.html e falha se houver interpolação de dados externos via innerHTML.
Critério de aceite: nenhuma linha com innerHTML pode conter ${ junto de o.name, t, j. ou error.
"""

import re
from pathlib import Path

HTML = Path(__file__).resolve().parents[1] / "index.html"
# Interpolações perigosas: ${o.name, ${t}, ${j. ou ${error dentro de innerHTML.
DANGEROUS = ("${o.name", "${t}", "${j.", "${error")
# <script src="https://..."> e <link href="https://..."> no HTML (não em JS).
EXTERNO_RE = re.compile(
    r"<(script|link)\b[^>]*\b(?:src|href)\s*=\s*\"https://[^\"]+\"[^>]*>",
    re.IGNORECASE,
)


def test_index_nao_tem_innerhtml_com_dados_externos():
    assert HTML.exists(), "index.html não encontrado"
    for line in HTML.read_text(encoding="utf-8").splitlines():
        if "innerHTML" in line and "${" in line and any(tok in line for tok in DANGEROUS):
            raise AssertionError(f"innerHTML interpola dado externo sem escape: {line.strip()}")


def test_controles_do_grafico_e_estados_existem():
    """O gráfico tem filtros próprios e não fica silenciosamente vazio."""
    html = HTML.read_text(encoding="utf-8")
    for token in (
        'id="chart-period"',
        'id="chart-tc"',
        'id="chart-msg"',
        "async function loadChart()",
        "Não há partidas nesse período",
    ):
        assert token in html, f"controle/estado ausente no gráfico: {token}"


def test_recursos_externos_pedem_crossorigin():
    """COEP require-corp: recurso externo sem modo CORS é bloqueado.

    Exceção: `rel="preconnect"`, que só abre a conexão e não baixa nada.
    """
    html = HTML.read_text(encoding="utf-8")
    for m in EXTERNO_RE.finditer(html):
        trecho = m.group(0)
        if "preconnect" in trecho.lower():
            continue
        assert "crossorigin" in trecho.lower(), (
            f"recurso externo sem crossorigin (COEP bloqueia): {trecho}"
        )
