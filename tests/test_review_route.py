"""Rota da página de review: /review/<id>, /review/ e o redirecionamento antigo."""

import os

import pytest

import app as app_mod


@pytest.fixture()
def client(tmp_path):
    app_mod.DB = os.path.join(tmp_path, "chess.db")
    app_mod.init()
    app_mod.app.config["TESTING"] = True
    app_mod.app.config["PROPAGATE_EXCEPTIONS"] = False
    with app_mod.app.test_client() as c:
        yield c


def test_review_com_id_numerico_serve_a_pagina(client):
    r = client.get("/review/145507077440")
    assert r.status_code == 200
    assert b"<html" in r.data.lower()


def test_review_sem_id_serve_a_pagina(client):
    r = client.get("/review/")
    assert r.status_code == 200
    assert b"<html" in r.data.lower()


@pytest.mark.parametrize("ruim", ["abc", "12a", "../etc", "1234567890123456789012"])
def test_review_com_id_invalido_da_400(client, ruim):
    r = client.get("/review/" + ruim)
    assert r.status_code in (400, 404)


def test_analysis_redireciona_301_para_review(client):
    r = client.get("/analysis/145507077440")
    assert r.status_code == 301
    assert r.headers["Location"].endswith("/review/145507077440")


def test_analysis_com_id_invalido_continua_400(client):
    r = client.get("/analysis/abc")
    assert r.status_code == 400
    assert "error" in r.get_json()


def test_review_tem_os_cabecalhos_de_isolamento(client):
    r = client.get("/review/1")
    assert r.headers["Cross-Origin-Opener-Policy"] == "same-origin"
    assert r.headers["Cross-Origin-Embedder-Policy"] == "require-corp"
