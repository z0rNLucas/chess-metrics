"""Testes da rota /analysis/<game_id> (aba de análise em janela própria).

Usa banco temporário em tmp_path, nunca o chess.db real.
"""

import os

import pytest

import app


@pytest.fixture
def client(tmp_path):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    app.app.config["TESTING"] = True
    app.app.config["PROPAGATE_EXCEPTIONS"] = False
    return app.app.test_client()


def test_analysis_id_valido_vai_para_review(client):
    """O endereço antigo virou um 301 para /review/<id>."""
    r = client.get("/analysis/12345678")
    assert r.status_code == 301
    assert r.headers["Location"].endswith("/review/12345678")
    seguido = client.get("/analysis/12345678", follow_redirects=True)
    assert seguido.status_code == 200
    assert b"an-board" in seguido.data


def test_analysis_id_com_letras_responde_400(client):
    r = client.get("/analysis/abc")
    assert r.status_code == 400
    assert "Id de partida" in r.get_json()["error"]


def test_analysis_id_vazio_nao_existe(client):
    assert client.get("/analysis/").status_code == 404
