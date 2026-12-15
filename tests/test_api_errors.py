"""Testes de validação de entrada e erros HTTP (Prompt 2).

Usa banco temporário em tmp_path, nunca o chess.db real.
"""

import os

import pytest
import requests

import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    app.app.config["TESTING"] = True
    app.app.config["PROPAGATE_EXCEPTIONS"] = False
    return app.app.test_client()


def test_import_sem_init_nao_toca_chess_db(tmp_path, monkeypatch):
    real = os.path.join(app.BASE, "chess.db")
    tamanho_antes = os.path.getsize(real) if os.path.exists(real) else 0
    import importlib

    importlib.reload(app)
    assert os.path.getsize(real) == tamanho_antes


def test_days_nao_numerico(client):
    r = client.get("/api/data?user=z0rnlucas&days=abc")
    assert r.status_code == 400
    assert r.get_json()["error"] == "days deve ser um inteiro entre 0 e 3650."


def test_days_negativo(client):
    r = client.get("/api/data?user=z0rnlucas&days=-1")
    assert r.status_code == 400


def test_days_acima_limite(client):
    r = client.get("/api/data?user=z0rnlucas&days=3651")
    assert r.status_code == 400


def test_user_ausente(client):
    r = client.get("/api/data?days=30")
    assert r.status_code == 400
    assert r.get_json()["error"] == "Informe o usuário."


def test_user_com_barra(client):
    r = client.get("/api/data?user=a/b")
    assert r.status_code == 400


def test_time_class_invalido(client):
    r = client.get("/api/data?user=z0rnlucas&time_class=foo")
    assert r.status_code == 400


def test_rota_inexistente_404_json(client):
    r = client.get("/api/nao-existe")
    assert r.status_code == 404
    assert "error" in r.get_json()


def test_excecao_interna_500_sem_detalhe(client, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("algo quebrou internamente")

    monkeypatch.setattr(app, "db", boom)
    r = client.get("/api/data?user=z0rnlucas&days=30")
    assert r.status_code == 500
    body = r.get_json()
    assert body["error"] == "Erro interno. Tente novamente."
    assert "RuntimeError" not in body["error"]
    assert "algo quebrou" not in body["error"]


def test_api_data_valido_retorna_chaves(client):
    r = client.get("/api/data?user=z0rnlucas&days=30")
    assert r.status_code == 200
    body = r.get_json()
    assert {"summary", "series", "openings", "insights"}.issubset(body.keys())


def test_sync_usuario_inexistente_404(monkeypatch):
    class Resposta:
        status_code = 404

    monkeypatch.setattr(app.requests, "get", lambda *a, **k: Resposta())
    with app.app.test_client() as c:
        r = c.get("/api/sync?user=usuario-que-nao-existe-xyz")
        assert r.status_code == 404


def test_sync_json_invalido_502(monkeypatch):
    class Resposta:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            raise requests.exceptions.JSONDecodeError("es", "doc", 0)

    monkeypatch.setattr(app.requests, "get", lambda *a, **k: Resposta())
    with app.app.test_client() as c:
        r = c.get("/api/sync?user=z0rnlucas")
        assert r.status_code == 502
        assert r.get_json()["error"] == "Resposta inválida do chess.com."
