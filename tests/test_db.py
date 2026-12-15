"""Testes de banco: conexão fechada, WAL, índices e sync sem rede aberta (Prompt 3)."""

import os
import sqlite3
from contextlib import contextmanager

import pytest

import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    app.app.config["TESTING"] = True
    app.app.config["PROPAGATE_EXCEPTIONS"] = False
    return app.app.test_client()


def test_db_fecha_conexao(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    conn = None
    with app.db() as c:
        conn = c
        c.execute("SELECT 1")
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")


def test_init_idempotente(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    with app.db() as c:
        v1 = c.execute("PRAGMA user_version").fetchone()[0]
    app.init()
    with app.db() as c:
        v2 = c.execute("PRAGMA user_version").fetchone()[0]
    assert v1 == 2 and v2 == 2


def test_journal_mode_wal(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    with app.db() as c:
        modo = c.execute("PRAGMA journal_mode").fetchone()[0]
        timeout = c.execute("PRAGMA busy_timeout").fetchone()[0]
    assert modo == "wal"
    assert timeout == 30000


def test_indices_existem(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    with app.db() as c:
        nomes = {row[1] for row in c.execute("PRAGMA index_list('games')")}
    assert "idx_games_user_end_time" in nomes
    assert "idx_games_user_time_class_end_time" in nomes


def test_query_plano_usa_indice(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    with app.db() as c:
        c.execute(
            "INSERT OR IGNORE INTO games(url,user,end_time,time_class,color,result,code,rating,opp_rating,opening) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            ("u1", "z0rnlucas", 1000, "rapid", "white", "win", "win", 1500, 1400, "x"),
        )
        plano = c.execute(
            "EXPLAIN QUERY PLAN SELECT * FROM games WHERE user=? AND end_time>=? ORDER BY end_time",
            ("z0rnlucas", 1),
        ).fetchall()
    texto = " ".join(str(dict(r)) for r in plano)
    assert "idx_games_user_end_time" in texto


def test_spy_nao_chama_rede_com_db_aberto(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "chess.db")
    app.init()
    app._db_open = 0
    orig_db = app.db

    @contextmanager
    def db_spy():
        app._db_open += 1
        try:
            with orig_db() as c:
                yield c
        finally:
            app._db_open -= 1

    monkeypatch.setattr(app, "db", db_spy)

    chamadas = []

    def get_spy(url, **k):
        chamadas.append(url)
        if app._db_open > 0:
            raise RuntimeError("rede com banco aberto")
        if "archives" in url:

            class Arq:
                status_code = 200

                def raise_for_status(self):
                    return None

                def json(self):
                    return {
                        "archives": ["https://api.chess.com/pub/player/z0rnlucas/games/2024/01"]
                    }

            return Arq()

        class Mes:
            status_code = 200

            def raise_for_status(self):
                return None

            def json(self):
                return {"games": []}

        return Mes()

    monkeypatch.setattr(app.requests, "get", get_spy)
    resultado = app.sync("z0rnlucas")
    assert resultado["added"] == 0
    assert any("archives" in u for u in chamadas)
