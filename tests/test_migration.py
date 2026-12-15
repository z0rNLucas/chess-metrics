"""Testes da migração p/ user_version=2 (Prompt 8): opponent/opponent_rating.

Desvio documentado do prompt: a migração NÃO limpa a tabela months. O backfill
é explícito (?backfill=1 em /api/sync) para nunca rebaixar 40 meses sem pedido.
Banco temporário em tmp_path, nunca o chess.db real.
"""

import os
import sqlite3

import pytest

import app


def _criar_banco_v1(caminho):
    c = sqlite3.connect(caminho)
    c.executescript("""
        CREATE TABLE games(
          url TEXT PRIMARY KEY, user TEXT, end_time INT, time_class TEXT,
          color TEXT, result TEXT, code TEXT, rating INT, opp_rating INT, opening TEXT);
        CREATE TABLE months(user TEXT, month TEXT, PRIMARY KEY(user, month));
        INSERT INTO games VALUES
          ('u1','z0rnlucas',1000,'rapid','white','win','win',1500,1400,'x'),
          ('u2','z0rnlucas',2000,'blitz','black','loss','resigned',1600,1500,'y');
        INSERT INTO months VALUES('z0rnlucas','2024/01');
        PRAGMA user_version=1;
        """)
    c.commit()
    c.close()


@pytest.fixture
def banco_v1(tmp_path, monkeypatch):
    caminho = os.path.join(tmp_path, "chess.db")
    _criar_banco_v1(caminho)
    app.DB = caminho
    return caminho


def test_migracao_v1_para_v2(banco_v1):
    app.init()
    with app.db() as c:
        uv = c.execute("PRAGMA user_version").fetchone()[0]
        cols = {r[1] for r in c.execute("PRAGMA table_info(games)")}
        idx = {r[1] for r in c.execute("PRAGMA index_list('games')")}
        total = c.execute("SELECT count(*) FROM games").fetchone()[0]
        meses = c.execute("SELECT count(*) FROM months").fetchone()[0]
    assert uv == 2
    assert {"opponent", "opponent_rating"} <= cols
    assert "idx_games_user_opponent" in idx
    assert total == 2
    assert meses == 1  # preservado: backfill é explícito, não automático


def test_migracao_idempotente(banco_v1):
    app.init()
    app.init()
    with app.db() as c:
        uv = c.execute("PRAGMA user_version").fetchone()[0]
        total = c.execute("SELECT count(*) FROM games").fetchone()[0]
        cols = [r[1] for r in c.execute("PRAGMA table_info(games)")]
    assert uv == 2
    assert total == 2
    assert cols.count("opponent") == 1


def test_banco_novo_ja_nasce_na_v2(tmp_path, monkeypatch):
    app.DB = os.path.join(tmp_path, "novo.db")
    app.init()
    with app.db() as c:
        uv = c.execute("PRAGMA user_version").fetchone()[0]
        cols = {r[1] for r in c.execute("PRAGMA table_info(games)")}
    assert uv == 2
    assert {"opponent", "opponent_rating"} <= cols
