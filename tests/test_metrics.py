"""Testes de métricas: stats, by_color, by_time_class e rating.delta (Prompt 6)."""

import os

import pytest

import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    app.app.config["TESTING"] = True
    app.app.config["PROPAGATE_EXCEPTIONS"] = False
    return app.app.test_client()


def _row(result, color, rating, time_class="rapid"):
    return {
        "url": "u",
        "user": "z0rnlucas",
        "end_time": 1,
        "time_class": time_class,
        "color": color,
        "result": result,
        "code": "win",
        "rating": rating,
        "opp_rating": 1500,
        "opening": "x",
    }


def test_stats_zero():
    assert app.stats([]) == {"games": 0, "wins": 0, "draws": 0, "losses": 0, "wr": 0}


def test_stats_somente_vitorias():
    rows = [_row("win", "white", 1500), _row("win", "white", 1600)]
    assert app.stats(rows) == {"games": 2, "wins": 2, "draws": 0, "losses": 0, "wr": 100.0}


def test_stats_somente_derrotas():
    rows = [_row("loss", "black", 1400), _row("loss", "black", 1300)]
    assert app.stats(rows) == {"games": 2, "wins": 0, "draws": 0, "losses": 2, "wr": 0.0}


def test_stats_mistura():
    rows = [_row("win", "white", 1500), _row("draw", "white", 1500), _row("loss", "black", 1400)]
    assert app.stats(rows) == {"games": 3, "wins": 1, "draws": 1, "losses": 1, "wr": 33.3}


def test_api_data_by_color_e_time_class_somam_games(client):
    rows = [
        _row("win", "white", 1500, "rapid"),
        _row("loss", "black", 1400, "blitz"),
    ]
    with app.db() as c:
        for r in rows:
            c.execute(
                "INSERT OR IGNORE INTO games(url,user,end_time,time_class,color,result,code,rating,opp_rating,opening) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    r["url"],
                    r["user"],
                    r["end_time"],
                    r["time_class"],
                    r["color"],
                    r["result"],
                    r["code"],
                    r["rating"],
                    r["opp_rating"],
                    r["opening"],
                ),
            )
    resp = client.get("/api/data?user=z0rnlucas&days=30")
    assert resp.status_code == 200
    body = resp.get_json()
    bc = body["summary"]["by_color"]
    bt = body["summary"]["by_time_class"]
    assert bc["white"]["games"] + bc["black"]["games"] == body["summary"]["games"]
    assert sum(v["stats"]["games"] for v in bt.values()) == body["summary"]["games"]
    assert {"white", "black"}.issubset(bc.keys())
    assert {"rapid", "blitz", "bullet", "daily"}.issubset(bt.keys())


def test_api_data_zero_partidas_sem_divisao_por_zero(client):
    resp = client.get("/api/data?user=z0rnlucas&days=30")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["summary"]["games"] == 0
    assert body["summary"]["wr"] == 0
    assert body["summary"]["by_color"]["white"] == {
        "games": 0,
        "wins": 0,
        "draws": 0,
        "losses": 0,
        "wr": 0,
    }
    assert body["summary"]["by_color"]["black"] == {
        "games": 0,
        "wins": 0,
        "draws": 0,
        "losses": 0,
        "wr": 0,
    }
    for tc in ("rapid", "blitz", "bullet", "daily"):
        assert body["summary"]["by_time_class"][tc]["stats"] == {
            "games": 0,
            "wins": 0,
            "draws": 0,
            "losses": 0,
            "wr": 0,
        }
        assert body["summary"]["by_time_class"][tc]["rating"] == {
            "first": None,
            "current": None,
            "delta": None,
        }


def test_api_data_rating_delta(client):
    with app.db() as c:
        c.execute(
            "INSERT OR IGNORE INTO games(url,user,end_time,time_class,color,result,code,rating,opp_rating,opening) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            ("u1", "z0rnlucas", 1000, "rapid", "white", "win", "win", 1500, 1400, "x"),
        )
        c.execute(
            "INSERT OR IGNORE INTO games(url,user,end_time,time_class,color,result,code,rating,opp_rating,opening) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            ("u2", "z0rnlucas", 2000, "rapid", "white", "win", "win", 1600, 1400, "x"),
        )
    resp = client.get("/api/data?user=z0rnlucas&days=0")
    assert resp.status_code == 200
    rating = resp.get_json()["summary"]["by_time_class"]["rapid"]["rating"]
    assert rating == {"first": 1500, "current": 1600, "delta": 100}
