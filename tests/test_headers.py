"""Cabeçalhos de isolamento cross-origin (COOP/COEP).

Sem os dois o navegador não entrega SharedArrayBuffer e o Stockfish fica preso
a uma thread. Valem para a página e para a API, que são da mesma origem.
"""

import os

import pytest

import app

COOP = "Cross-Origin-Opener-Policy"
COEP = "Cross-Origin-Embedder-Policy"


@pytest.fixture
def client(tmp_path):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    app.app.config["TESTING"] = True
    app.app.config["PROPAGATE_EXCEPTIONS"] = False
    return app.app.test_client()


def test_pagina_tem_coop_e_coep(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.headers.get(COOP) == "same-origin"
    assert r.headers.get(COEP) == "require-corp"


def test_api_tem_coop_e_coep(client):
    r = client.get("/api/opponents?user=alguem")
    assert r.headers.get(COOP) == "same-origin"
    assert r.headers.get(COEP) == "require-corp"


def test_erro_tambem_tem_os_cabecalhos(client):
    """Resposta de erro continua isolada: senão a aba perde o isolamento."""
    r = client.get("/analysis/abc")
    assert r.status_code == 400
    assert r.headers.get(COOP) == "same-origin"
    assert r.headers.get(COEP) == "require-corp"
