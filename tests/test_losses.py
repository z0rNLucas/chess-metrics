"""Testes de derrotas por tempo e motivo (Prompt 7)."""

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


_contador = {"i": 0}


def _proxima_url():
    _contador["i"] += 1
    return f"u{_contador['i']}"


def _row(result, color, code, rating, time_class="rapid"):
    return {
        "url": _proxima_url(),
        "user": "z0rnlucas",
        "end_time": 1,
        "time_class": time_class,
        "color": color,
        "result": result,
        "code": code,
        "rating": rating,
        "opp_rating": 1500,
        "opening": "x",
    }


def _inserir(rows):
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


def test_termination_label_mapa():
    assert app.termination_label("timeout") == "Tempo esgotado"
    assert app.termination_label("resigned") == "Desistência"
    assert app.termination_label("checkmated") == "Xeque-mate"
    assert app.termination_label("abandoned") == "Abandono"
    assert app.termination_label("agreed") == "Empate acordado"
    assert app.termination_label("repetition") == "Repetição"
    assert app.termination_label("stalemate") == "Afogamento"
    assert app.termination_label("insufficient") == "Material insuficiente"
    assert app.termination_label("50move") == "Regra dos 50 lances"
    assert app.termination_label("timevsinsufficient") == "Tempo x material"
    assert app.termination_label("desconhecido") == "Outro"


def test_contagem_somente_derrotas(client):
    _inserir(
        [
            _row("loss", "white", "timeout", 1500),
            _row("loss", "black", "resigned", 1400),
            _row("win", "white", "win", 1600),
            _row("draw", "black", "agreed", 1500),
        ]
    )
    resp = client.get("/api/data?user=z0rnlucas&days=0")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["summary"]["losses"] == 2
    assert body["summary"]["wins"] == 1
    assert body["summary"]["draws"] == 1
    assert sum(item["n"] for item in body["summary"]["losses_by_code"]) == 2
    assert sum(item["n"] for item in body["summary"]["losses_by_time_class"].values()) == 2


def test_soma_losses_igual_summary(client):
    _inserir(
        [
            _row("loss", "white", "timeout", 1500, "rapid"),
            _row("loss", "black", "resigned", 1400, "blitz"),
            _row("loss", "white", "checkmated", 1500, "rapid"),
        ]
    )
    resp = client.get("/api/data?user=z0rnlucas&days=0")
    body = resp.get_json()
    assert sum(i["n"] for i in body["summary"]["losses_by_code"]) == body["summary"]["losses"]
    assert (
        sum(i["n"] for i in body["summary"]["losses_by_time_class"].values())
        == body["summary"]["losses"]
    )


def test_zero_derrotas_sem_divisao_por_zero(client):
    _inserir([_row("win", "white", "win", 1500), _row("draw", "black", "agreed", 1500)])
    resp = client.get("/api/data?user=z0rnlucas&days=0")
    body = resp.get_json()
    assert body["summary"]["losses"] == 0
    assert body["summary"]["losses_by_code"] == []
    for tc in ("rapid", "blitz", "bullet", "daily"):
        assert body["summary"]["losses_by_time_class"][tc] == {"n": 0, "pct": 0}


def test_codigo_desconhecido_agrupado_em_outro(client):
    _inserir(
        [
            _row("loss", "white", "timeout", 1500),
            _row("loss", "black", "codigo_inventado", 1400),
            _row("loss", "white", "outro_codigo_qualquer", 1500),
        ]
    )
    resp = client.get("/api/data?user=z0rnlucas&days=0")
    body = resp.get_json()
    outros = [i for i in body["summary"]["losses_by_code"] if i["code"] == "other"]
    assert len(outros) == 1
    assert outros[0]["label"] == "Outro"
    assert outros[0]["n"] == 2
    assert sum(i["n"] for i in body["summary"]["losses_by_code"]) == 3


def test_modalidade_desconhecida_preservada(client):
    _inserir(
        [
            _row("loss", "white", "timeout", 1500, "variante"),
        ]
    )
    resp = client.get("/api/data?user=z0rnlucas&days=0")
    body = resp.get_json()
    assert "variante" in body["summary"]["losses_by_time_class"]
    assert body["summary"]["losses_by_time_class"]["variante"] == {"n": 1, "pct": 100.0}
