"""Testes de sync resiliente e payload hostil (Prompt 4).

Rede sempre mockada; banco temporário em tmp_path, nunca o chess.db real.
"""

import os

import pytest
import requests

import app


class Resposta:
    def __init__(self, status_code=200, json_data=None, exc=None, headers=None):
        self.status_code = status_code
        self._json = json_data
        self._exc = exc
        self.headers = headers or {}

    def json(self):
        if self._exc:
            raise self._exc
        return self._json if self._json is not None else {}


@pytest.fixture
def client(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    app.LAST_CURRENT_SYNC.clear()
    app.app.config["TESTING"] = True
    app.app.config["PROPAGATE_EXCEPTIONS"] = False
    return app.app.test_client()


def _armazenar_tempo_sleep(monkeypatch):
    gravado = []

    def falso_sleep(segundos):
        gravado.append(segundos)

    monkeypatch.setattr(app.time, "sleep", falso_sleep)
    return gravado


def _mock_get(monkeypatch, respostas):
    ordem = {"i": 0}

    def falso_get(url, **kwargs):
        r = respostas[ordem["i"]]
        ordem["i"] += 1
        return r

    monkeypatch.setattr(app.requests, "get", falso_get)
    return ordem


def test_429_retry_after_espera_1s(client, monkeypatch):
    gravado = _armazenar_tempo_sleep(monkeypatch)
    arquivo = Resposta(
        200, {"archives": ["https://api.chess.com/pub/player/z0rnlucas/games/2024/01"]}
    )
    mes = Resposta(200, {"games": []})
    primeiro = Resposta(429, None, headers={"Retry-After": "1"})
    _mock_get(monkeypatch, [primeiro, arquivo, mes])
    r = client.get("/api/sync?user=z0rnlucas")
    assert r.status_code == 200
    assert 1 in gravado, f"esperava espera de 1s (Retry-After), gravado={gravado}"


def test_500_depois_200_tenta_novamente(client, monkeypatch):
    _armazenar_tempo_sleep(monkeypatch)
    arquivo = Resposta(
        200, {"archives": ["https://api.chess.com/pub/player/z0rnlucas/games/2024/01"]}
    )
    mes = Resposta(200, {"games": []})
    primeiro = Resposta(500)
    _mock_get(monkeypatch, [primeiro, arquivo, mes])
    r = client.get("/api/sync?user=z0rnlucas")
    assert r.status_code == 200


def test_json_invalido_retorna_502(client, monkeypatch):
    _armazenar_tempo_sleep(monkeypatch)
    arquivo = Resposta(200, exc=requests.exceptions.JSONDecodeError("es", "doc", 0))
    _mock_get(monkeypatch, [arquivo])
    r = client.get("/api/sync?user=z0rnlucas")
    assert r.status_code == 502, r.status_code
    assert r.get_json()["error"] == "Resposta inválida do chess.com."


def test_sem_end_time_e_sem_username_skipped(client, monkeypatch):
    arquivo = Resposta(
        200, {"archives": ["https://api.chess.com/pub/player/z0rnlucas/games/2024/01"]}
    )
    bom = {
        "url": "u1",
        "end_time": 1000,
        "time_class": "rapid",
        "rules": "chess",
        "white": {"username": "z0rnlucas", "result": "win", "rating": 1500},
        "black": {"username": "oponente", "result": "loss", "rating": 1400},
    }
    sem_tempo = {
        "url": "u2",
        "time_class": "rapid",
        "rules": "chess",
        "white": {"username": "z0rnlucas", "result": "loss"},
        "black": {"username": "oponente", "result": "win"},
    }
    sem_correspondencia = {
        "url": "u3",
        "end_time": 1001,
        "time_class": "rapid",
        "rules": "chess",
        "white": {"username": "outro", "result": "win"},
        "black": {"username": "outro2", "result": "loss"},
    }
    mes = Resposta(200, {"games": [bom, sem_tempo, sem_correspondencia]})
    _mock_get(monkeypatch, [arquivo, mes])
    r = client.get("/api/sync?user=z0rnlucas")
    assert r.status_code == 200
    body = r.get_json()
    assert body["added"] == 1, body
    assert body["skipped"] == 2, body


def test_arquivos_404_retorna_404(client, monkeypatch):
    _mock_get(monkeypatch, [Resposta(404)])
    r = client.get("/api/sync?user=usuario-que-nao-existe-xyz")
    assert r.status_code == 404


def test_nao_toca_chess_db_real(tmp_path, monkeypatch):
    real = os.path.join(app.BASE, "chess.db")
    tamanho = os.path.getsize(real) if os.path.exists(real) else 0
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    arquivo = Resposta(
        200, {"archives": ["https://api.chess.com/pub/player/z0rnlucas/games/2024/01"]}
    )
    mes = Resposta(200, {"games": []})
    _mock_get(monkeypatch, [arquivo, mes])
    client = app.app.test_client()
    client.get("/api/sync?user=z0rnlucas")
    assert os.path.getsize(real) == tamanho


def test_force_1_baixa_mes_atual_novamente(client, monkeypatch):
    from datetime import UTC, datetime

    current = datetime.now(UTC).strftime("%Y/%m")
    url_mes = f"https://api.chess.com/pub/player/z0rnlucas/games/{current}"
    arquivo = Resposta(200, {"archives": [url_mes]})
    mes = Resposta(200, {"games": []})
    ordem = _mock_get(monkeypatch, [arquivo, mes, arquivo, arquivo, mes])
    c = app.app.test_client()
    r1 = c.get("/api/sync?user=z0rnlucas")
    assert r1.get_json()["months"] == 1
    # mês atual em cache: segunda chamada em < 60 s não processa o mês
    r2 = c.get("/api/sync?user=z0rnlucas")
    assert r2.get_json()["months"] == 0
    # force=1 ignora o cache
    r3 = c.get("/api/sync?user=z0rnlucas&force=1")
    assert r3.get_json()["months"] == 1
    assert ordem["i"] == 5
