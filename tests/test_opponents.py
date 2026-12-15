"""Testes de oponente: backfill, /api/opponents e filtro em /api/data (Prompt 8).

Rede sempre mockada; banco temporário em tmp_path, nunca o chess.db real.
"""

import os

import pytest

import app


class Resposta:
    def __init__(self, status_code=200, json_data=None):
        self.status_code = status_code
        self._json = json_data or {}

    def json(self):
        return self._json


@pytest.fixture
def client(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    app.LAST_CURRENT_SYNC.clear()
    app.app.config["TESTING"] = True
    app.app.config["PROPAGATE_EXCEPTIONS"] = False
    return app.app.test_client()


def _inserir(url, opponent=None, end_time=1000):
    with app.db() as c:
        c.execute(
            "INSERT OR IGNORE INTO games(url,user,end_time,time_class,color,result,code,"
            "rating,opp_rating,opening,opponent,opponent_rating) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                url,
                "z0rnlucas",
                end_time,
                "rapid",
                "white",
                "win",
                "win",
                1500,
                1400,
                "x",
                opponent,
                1400 if opponent else None,
            ),
        )


def _jogo(url, opp="Oponente1", result="win"):
    return {
        "url": url,
        "end_time": 1000,
        "time_class": "rapid",
        "rules": "chess",
        "pgn": '[ECOUrl "https://www.chess.com/openings/Sicilian-Defense"]',
        "white": {"username": "z0rnlucas", "result": result, "rating": 1500},
        "black": {"username": opp, "result": "loss" if result == "win" else "win", "rating": 1400},
    }


def _mock_sync(monkeypatch, games):
    arquivo = Resposta(
        200, {"archives": ["https://api.chess.com/pub/player/z0rnlucas/games/2024/01"]}
    )
    mes = Resposta(200, {"games": games})

    def falso_get(url, **kwargs):
        return arquivo if "/archives" in url else mes

    monkeypatch.setattr(app.requests, "get", falso_get)


def test_backfill_atualiza_partida_existente(client, monkeypatch):
    _inserir("u1", opponent=None)
    _mock_sync(monkeypatch, [_jogo("u1")])
    r = client.get("/api/sync?user=z0rnlucas&backfill=1")
    assert r.status_code == 200
    body = r.get_json()
    assert body["added"] == 0, body
    assert body["updated"] == 1, body
    with app.db() as c:
        row = c.execute("SELECT opponent, result, code FROM games WHERE url='u1'").fetchone()
    assert row["opponent"] == "oponente1"
    assert row["result"] == "win"  # normalizado, não o resultado cru
    assert row["code"] == "win"


def test_backfill_resultado_cru_vira_outcome(client, monkeypatch):
    _inserir("u1", opponent=None)
    _mock_sync(monkeypatch, [_jogo("u1", result="resigned")])
    r = client.get("/api/sync?user=z0rnlucas&backfill=1")
    assert r.status_code == 200
    with app.db() as c:
        row = c.execute("SELECT result, code FROM games WHERE url='u1'").fetchone()
    assert row["result"] == "loss"
    assert row["code"] == "resigned"


def test_sync_normal_nao_atualiza_sem_backfill(client, monkeypatch):
    _inserir("u1", opponent=None)
    _mock_sync(monkeypatch, [_jogo("u1")])
    r = client.get("/api/sync?user=z0rnlucas&force=1")
    assert r.status_code == 200
    assert r.get_json()["updated"] == 0
    with app.db() as c:
        row = c.execute("SELECT opponent FROM games WHERE url='u1'").fetchone()
    assert row["opponent"] is None


def test_url_nova_conta_added_e_sem_duplicar(client, monkeypatch):
    _mock_sync(monkeypatch, [_jogo("u9")])
    r = client.get("/api/sync?user=z0rnlucas&force=1")
    assert r.get_json()["added"] == 1
    r2 = client.get("/api/sync?user=z0rnlucas&force=1")
    assert r2.get_json()["added"] == 0
    with app.db() as c:
        n = c.execute("SELECT count(*) FROM games WHERE url='u9'").fetchone()[0]
    assert n == 1


def test_api_opponents_conta_e_ordena(client):
    _inserir("u1", opponent="foo")
    _inserir("u2", opponent="foo", end_time=2000)
    _inserir("u3", opponent="bar", end_time=3000)
    _inserir("u4", opponent=None, end_time=4000)
    r = client.get("/api/opponents?user=z0rnlucas")
    assert r.status_code == 200
    body = r.get_json()
    assert body["total"] == 2
    assert body["opponents"][0] == {"name": "foo", "games": 2}
    assert client.get("/api/opponents").status_code == 400
    assert client.get("/api/opponents?user=a/b").status_code == 400


def test_api_data_filtra_por_oponente(client):
    _inserir("u1", opponent="foo")
    _inserir("u2", opponent="bar", end_time=2000)
    r = client.get("/api/data?user=z0rnlucas&days=0&opponent=FOO")
    assert r.status_code == 200
    assert r.get_json()["summary"]["games"] == 1
    r2 = client.get("/api/data?user=z0rnlucas&days=0&opponent=ninguem")
    assert r2.status_code == 200
    assert r2.get_json()["summary"]["games"] == 0
    assert client.get("/api/data?user=z0rnlucas&opponent=a/b").status_code == 400
