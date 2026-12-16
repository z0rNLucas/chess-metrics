"""Puzzles: /api/puzzles (faixas válidas e inválidas) e o esquema de puzzles.db.

A rota é testada contra uma base temporária; o esquema da base real só é lido
(somente leitura) e o teste é pulado quando o arquivo não existe na máquina.
"""

import os
import sqlite3

import pytest

import app as app_mod

COLUNAS = ["id", "fen", "moves", "rating", "themes", "opening"]

PUZZLES = [
    # (id, fen, moves, rating, themes, opening)
    ("aaaaa", "8/8/8/8/8/5k2/6q1/7K w - - 0 1", "h1h2 g2g3", 800, "mateIn1 endgame", ""),
    ("bbbbb", "8/8/8/8/8/5k2/6q1/7K w - - 0 1", "h1h2 g2g3 h2h1", 1500, "fork middlegame", "Sicilian_Defense"),
    ("ccccc", "8/8/8/8/8/5k2/6q1/7K w - - 0 1", "h1h2 g2g3", 2400, "pin endgame", ""),
]


@pytest.fixture()
def client(tmp_path):
    caminho = os.path.join(tmp_path, "puzzles.db")
    c = sqlite3.connect(caminho)
    c.execute(
        "CREATE TABLE puzzles(id TEXT PRIMARY KEY, fen TEXT, moves TEXT, "
        "rating INTEGER, themes TEXT, opening TEXT)"
    )
    c.executemany("INSERT INTO puzzles VALUES(?,?,?,?,?,?)", PUZZLES)
    c.commit()
    c.close()
    app_mod.PUZZLES_DB = caminho
    app_mod.app.config["TESTING"] = True
    with app_mod.app.test_client() as cli:
        yield cli


def test_faixa_valida_devolve_puzzle_com_todos_os_campos(client):
    r = client.get("/api/puzzles?rating_min=1000&rating_max=2000&limit=5")
    assert r.status_code == 200
    j = r.get_json()
    assert j["count"] == 1
    p = j["puzzles"][0]
    assert sorted(p) == sorted(COLUNAS)
    assert p["id"] == "bbbbb"
    assert len(p["moves"].split()) >= 2


def test_faixa_sem_puzzles_devolve_lista_vazia(client):
    r = client.get("/api/puzzles?rating_min=2600&rating_max=2800")
    assert r.status_code == 200
    assert r.get_json() == {"puzzles": [], "count": 0}


def test_tema_filtra_como_palavra_inteira(client):
    r = client.get("/api/puzzles?rating_min=400&rating_max=2800&limit=20&theme=fork")
    assert r.status_code == 200
    ids = [p["id"] for p in r.get_json()["puzzles"]]
    assert ids == ["bbbbb"]


@pytest.mark.parametrize(
    "query",
    [
        "rating_min=abc",
        "rating_max=abc",
        "rating_min=2000&rating_max=1000",
        "limit=0",
        "limit=21",
        "limit=abc",
        "theme=naoExiste",
    ],
)
def test_parametros_invalidos_devolvem_400(client, query):
    r = client.get(f"/api/puzzles?{query}")
    assert r.status_code == 400
    assert "error" in r.get_json()


def test_sem_base_devolve_503(client, tmp_path):
    app_mod.PUZZLES_DB = os.path.join(tmp_path, "nao_existe.db")
    r = client.get("/api/puzzles")
    assert r.status_code == 503
    assert "error" in r.get_json()


def test_sorteio_nao_repete_e_varia(tmp_path):
    """O sorteio por rowid devolve puzzles distintos e muda entre chamadas."""
    caminho = os.path.join(tmp_path, "muitos.db")
    c = sqlite3.connect(caminho)
    c.execute(
        "CREATE TABLE puzzles(id TEXT PRIMARY KEY, fen TEXT, moves TEXT, "
        "rating INTEGER, themes TEXT, opening TEXT)"
    )
    c.executemany(
        "INSERT INTO puzzles VALUES(?,?,?,?,?,?)",
        [
            (f"p{i:04d}", "8/8/8/8/8/5k2/6q1/7K w - - 0 1", "h1h2 g2g3",
             1000 + i, "fork middlegame" if i % 50 else "mateIn3", "")
            for i in range(400)
        ],
    )
    c.commit()
    c.close()
    app_mod.PUZZLES_DB = caminho
    app_mod.app.config["TESTING"] = True
    with app_mod.app.test_client() as cli:
        r = cli.get("/api/puzzles?rating_min=1000&rating_max=1400&limit=20")
        assert r.status_code == 200
        ids = [p["id"] for p in r.get_json()["puzzles"]]
        assert len(ids) == 20
        assert len(set(ids)) == 20                      # sem repetição
        outros = [p["id"] for p in cli.get(
            "/api/puzzles?rating_min=1000&rating_max=1400&limit=20"
        ).get_json()["puzzles"]]
        assert set(ids) != set(outros)                  # sorteio de fato
        # Tema raro (8 linhas em 400): a varredura de reserva ainda acha.
        raro = cli.get("/api/puzzles?rating_min=1000&rating_max=1400&theme=mateIn3&limit=5")
        assert raro.status_code == 200
        achados = raro.get_json()["puzzles"]
        assert achados and all("mateIn3" in p["themes"] for p in achados)


def test_esquema_da_base_real(tmp_path):
    caminho = os.environ.get("PUZZLES_DB") or os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(app_mod.__file__))), "puzzles.db"
    )
    caminho = caminho if os.path.exists(caminho) else os.path.join(
        os.path.dirname(os.path.abspath(app_mod.__file__)), "puzzles.db"
    )
    if not os.path.exists(caminho):
        pytest.skip("puzzles.db não está nesta máquina")
    c = sqlite3.connect(f"file:{caminho}?mode=ro", uri=True)
    try:
        cols = [r[1] for r in c.execute("PRAGMA table_info(puzzles)")]
        assert sorted(cols) == sorted(COLUNAS)
        total = c.execute("SELECT COUNT(*) FROM puzzles").fetchone()[0]
        assert total > 0
        linha = c.execute(
            "SELECT fen, moves FROM puzzles WHERE moves LIKE '% %' LIMIT 1"
        ).fetchone()
        assert linha is not None
        assert len(linha[0].split()) >= 4          # FEN com campos suficientes
        assert len(linha[1].split()) >= 2          # lance do oponente + solução
    finally:
        c.close()
