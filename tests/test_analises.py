"""Cache de análise no servidor, base de aberturas e ordem das classificações.

Tudo roda contra bancos temporários (`tmp_path`): nem chess.db nem analises.db
nem aberturas.db da máquina são tocados. Nenhum teste chama o Stockfish.
"""

import os
import re
import sqlite3
from pathlib import Path

import pytest

import app as app_mod

HTML = Path(__file__).resolve().parents[1] / "index.html"

#: Posição inicial e depois de 1. e4, já na forma de chave (FEN sem contadores).
INICIAL = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq"
DEPOIS_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq"
FEN_INICIAL = INICIAL + " - 0 1"
FEN_E4 = DEPOIS_E4 + " e3 0 1"
FEN_E5 = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2"


@pytest.fixture()
def client(tmp_path):
    originais = (app_mod.ANALISES_DB, app_mod.ABERTURAS_DB, app_mod.DB)
    app_mod.ANALISES_DB = os.path.join(tmp_path, "analises.db")
    app_mod._ANALISES_PRONTAS.clear()
    app_mod.ABERTURAS_DB = os.path.join(tmp_path, "aberturas.db")
    app_mod.DB = os.path.join(tmp_path, "chess.db")
    app_mod.init()
    app_mod.app.config["TESTING"] = True
    with app_mod.app.test_client() as cli:
        yield cli
    # Devolve os caminhos reais: outro teste não herda os temporários.
    app_mod.ANALISES_DB, app_mod.ABERTURAS_DB, app_mod.DB = originais
    app_mod._ANALISES_PRONTAS.clear()


@pytest.fixture()
def book(tmp_path):
    """aberturas.db mínima: 1. e4 e 1... e5 são teoria, 1. a3 não."""
    caminho = os.path.join(tmp_path, "aberturas.db")
    c = sqlite3.connect(caminho)
    c.execute("CREATE TABLE book(chave TEXT, uci TEXT, PRIMARY KEY(chave, uci))")
    c.execute("CREATE TABLE abertura(chave TEXT PRIMARY KEY, eco TEXT, nome TEXT)")
    c.executemany(
        "INSERT INTO book VALUES(?,?)",
        [(INICIAL, "e2e4"), (DEPOIS_E4, "e7e5")],
    )
    c.execute(
        "INSERT INTO abertura VALUES(?,?,?)",
        (" ".join(FEN_E5.split(" ")[:3]), "C20", "King's Pawn Game"),
    )
    c.commit()
    c.close()
    app_mod.ABERTURAS_DB = caminho
    return caminho


ANALISE = {"cps": [12, 20, 8, -5], "bests": ["e2e4", "e7e5", "g1f3", ""]}
CFG = {"depth": 16, "tempo": 0, "threads": 2}


# ---------------------------------------------------------------- motor_chave

def test_motor_chave_muda_com_cada_parametro():
    base = app_mod.motor_chave(16, 0, 2)
    assert base and app_mod.MOTOR_BUILD in base
    assert app_mod.motor_chave(18, 0, 2) != base      # profundidade
    assert app_mod.motor_chave(16, 0.5, 2) != base    # tempo por lance
    assert app_mod.motor_chave(16, 0, 4) != base      # threads
    assert app_mod.motor_chave(16, 0, 2, "outro-build") != base
    assert app_mod.motor_chave(16, 0, 2) == base      # estável


@pytest.mark.parametrize("args", [(-1, 0, 2), (99, 0, 2), (16, -1, 2), (16, 0, 99), ("x", 0, 2)])
def test_motor_chave_recusa_valores_fora_da_faixa(args):
    assert app_mod.motor_chave(*args) is None


# ------------------------------------------------------------ cache de análise

def test_cache_ausente_devolve_404(client):
    r = client.get("/api/analise-cache/189200441034?depth=16&tempo=0&threads=2")
    assert r.status_code == 404
    assert "error" in r.get_json()


def test_grava_e_le_a_mesma_analise(client):
    corpo = dict(CFG, resultado=ANALISE)
    r = client.post("/api/analise-cache/189200441034", json=corpo)
    assert r.status_code == 200
    assert r.get_json()["posicoes"] == 4
    r = client.get("/api/analise-cache/189200441034?depth=16&tempo=0&threads=2")
    assert r.status_code == 200
    j = r.get_json()
    assert j["resultado"] == ANALISE
    assert j["criado_em"] > 0


def test_chave_de_motor_diferente_devolve_404(client):
    client.post("/api/analise-cache/189200441034", json=dict(CFG, resultado=ANALISE))
    for query in (
        "depth=12&tempo=0&threads=2",
        "depth=16&tempo=1&threads=2",
        "depth=16&tempo=0&threads=4",
    ):
        r = client.get(f"/api/analise-cache/189200441034?{query}")
        assert r.status_code == 404, query


def test_analise_parcial_nao_entra(client):
    parcial = {"cps": [12, None, 8], "bests": []}
    r = client.post("/api/analise-cache/189200441034", json=dict(CFG, resultado=parcial))
    assert r.status_code == 400
    assert client.get(
        "/api/analise-cache/189200441034?depth=16&tempo=0&threads=2"
    ).status_code == 404


@pytest.mark.parametrize("corpo", [
    {},
    {"depth": 16, "tempo": 0, "threads": 2},
    {"depth": 16, "tempo": 0, "threads": 2, "resultado": {"cps": []}},
    {"depth": 16, "tempo": 0, "threads": 2, "resultado": "nao e objeto"},
    {"depth": 99, "tempo": 0, "threads": 2, "resultado": {"cps": [1, 2]}},
])
def test_corpo_invalido_devolve_400(client, corpo):
    r = client.post("/api/analise-cache/189200441034", json=corpo)
    assert r.status_code == 400
    assert "error" in r.get_json()


def test_id_invalido_devolve_400(client):
    assert client.get("/api/analise-cache/abc?depth=16&tempo=0&threads=2").status_code == 400
    assert client.post("/api/analise-cache/abc", json=dict(CFG, resultado=ANALISE)).status_code == 400


def test_resultado_grande_demais_devolve_413(client):
    grande = {"cps": [1] * 2, "lixo": "x" * (app_mod.ANALISE_MAX_BYTES + 10)}
    r = client.post("/api/analise-cache/189200441034", json=dict(CFG, resultado=grande))
    assert r.status_code == 413


def test_regravar_substitui_a_analise(client):
    client.post("/api/analise-cache/189200441034", json=dict(CFG, resultado=ANALISE))
    novo = {"cps": [1, 2, 3, 4], "bests": []}
    client.post("/api/analise-cache/189200441034", json=dict(CFG, resultado=novo))
    j = client.get("/api/analise-cache/189200441034?depth=16&tempo=0&threads=2").get_json()
    assert j["resultado"] == novo


# ---------------------------------------------------------------------- book

def test_book_marca_so_a_teoria(client, book):
    r = client.post("/api/book", json={
        "fens": [FEN_INICIAL, FEN_E4, FEN_E5],
        "ucis": ["e2e4", "e7e5"],
    })
    assert r.status_code == 200
    j = r.get_json()
    assert j["book"] == [0, 1]
    assert j["abertura"]["nome"] == "King's Pawn Game"


def test_book_nao_marca_lance_fora_da_base(client, book):
    r = client.post("/api/book", json={"fens": [FEN_INICIAL, FEN_E4], "ucis": ["a2a3"]})
    assert r.status_code == 200
    assert r.get_json()["book"] == []


@pytest.mark.parametrize("corpo", [
    {},
    {"fens": FEN_INICIAL, "ucis": ["e2e4"]},
    {"fens": [FEN_INICIAL], "ucis": []},
    {"fens": [], "ucis": ["e2e4"]},
    {"fens": [FEN_INICIAL, FEN_E4], "ucis": ["e2e4" * 3]},
    {"fens": ["x" * 200, FEN_E4], "ucis": ["e2e4"]},
])
def test_book_corpo_invalido_devolve_400(client, book, corpo):
    assert client.post("/api/book", json=corpo).status_code == 400


def test_book_sem_base_devolve_503(client, tmp_path):
    app_mod.ABERTURAS_DB = os.path.join(tmp_path, "nao_existe.db")
    r = client.post("/api/book", json={"fens": [FEN_INICIAL, FEN_E4], "ucis": ["e2e4"]})
    assert r.status_code == 503
    assert "error" in r.get_json()


# -------------------------------------------------------------- analysis-meta

def test_meta_de_partida_desconhecida_volta_com_nulls(client):
    """Partida fora do histórico: campos nulos, não erro."""
    r = client.get("/api/analysis-meta/189200441034")
    assert r.status_code == 200
    j = r.get_json()
    assert j["white"]["username"] is None
    assert j["white"]["elo"] is None
    assert j["black"]["pais"] is None


def test_meta_usa_o_historico_quando_existe(client, monkeypatch):
    monkeypatch.setattr(app_mod, "_perfil_publico", lambda _u: None)
    with app_mod.db() as c:
        c.execute(
            "INSERT INTO games(url, user, end_time, time_class, color, result, code, "
            "rating, opp_rating, opening, opponent, opponent_rating) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            ("https://www.chess.com/game/live/189200441034", "z0rnlucas", 1, "blitz",
             "white", "win", "win", 1234, 1300, "Italian Game", "rival", 1300),
        )
    j = client.get("/api/analysis-meta/189200441034").get_json()
    assert j["white"]["username"] == "z0rnlucas"
    assert j["white"]["elo"] == 1234
    assert j["black"]["username"] == "rival"
    assert j["black"]["elo"] == 1300


def test_meta_id_invalido_devolve_400(client):
    assert client.get("/api/analysis-meta/nao-e-id").status_code == 400


# ----------------------------------------------------- ordem das classificações

ORDEM_ESPERADA = [
    "bril", "great", "excel", "best", "good", "book", "impr", "erro", "miss", "grave",
]


def test_an_ordem_segue_a_hierarquia_combinada():
    """Brilliant, Great, Excellent, Best, Good, Book, Inaccuracy, Mistake, Missed win, Blunder."""
    html = HTML.read_text(encoding="utf-8")
    m = re.search(r"const AN_ORDEM = \[([^\]]*)\]", html)
    assert m, "AN_ORDEM não encontrada em index.html"
    ids = re.findall(r'"([a-z]+)"', m.group(1))
    assert ids == ORDEM_ESPERADA


def test_legenda_e_resumo_usam_an_ordem():
    html = HTML.read_text(encoding="utf-8")
    assert "el.innerHTML = AN_ORDEM" in html          # legenda
    assert "const colunas = AN_ORDEM;" in html        # tabela de contagem do resumo


# ------------------------------------------------- home sem "Continue as XXX"


def test_home_nao_tem_mais_o_botao_continuar():
    """O botão saiu do HTML e nenhum código ficou apontando para ele."""
    html = HTML.read_text(encoding="utf-8")
    assert "landing-continue" not in html
    assert "atualizarContinuar" not in html
    assert "continuar.disabled" not in html
    # o atalho para analisar uma partida continua na home
    assert 'id="landing-review"' in html


# ------------------------------------------- tempo por lance em milissegundos


def test_tempo_por_lance_em_milissegundos():
    html = HTML.read_text(encoding="utf-8")
    m = re.search(
        r"const EN_TEMPO_MIN = (\d+), EN_TEMPO_MAX = (\d+), EN_TEMPO_PASSO = (\d+)", html
    )
    assert m, "limites de tempo não encontrados em index.html"
    menor, maior, passo = (int(g) for g in m.groups())
    assert (menor, maior, passo) == (50, 5000, 50)
    # o movetime do UCI já está em ms: nada de multiplicar por 1000
    assert 'go movetime " + c.tempo :' in html
    assert "c.tempo * 1000" not in html
    # rótulos da tela em ms
    assert "${engCfg.tempo} ms per move" in html
    assert 'engCfg.tempo + " ms"' in html
    faixa = re.search(r'<input type="range" id="an-cfg-tempo"([^>]*)>', html)
    assert faixa, "controle de tempo não encontrado"
    assert 'min="50"' in faixa.group(1)
    assert 'max="5000"' in faixa.group(1)
    assert 'step="50"' in faixa.group(1)


def test_presets_de_velocidade():
    """Rápido 100 ms, Equilibrado 200 ms (padrão) e Máximo por profundidade."""
    html = HTML.read_text(encoding="utf-8")
    assert 'modo: nome === "maximo" ? "tempo" : "prof"' not in html
    assert 'modo: nome === "maximo" ? "prof" : "tempo"' in html
    assert 'tempo: nome === "rapido" ? 100 : nome === "maximo" ? 1000 : 200' in html
    assert 'prof: nome === "rapido" ? 12 : 16,' in html   # Máximo = profundidade 16
    # o padrão é o preset Equilibrado, que agora é um preset de tempo
    assert 'const EN_PADRAO = enPreset("equilibrado");' in html


def test_configuracao_salva_tem_versao_e_migracao():
    html = HTML.read_text(encoding="utf-8")
    assert "const EN_VERSAO = 2;" in html
    assert "function enMigrar(bruto)" in html
    # a versão viaja junto no localStorage, então a conversão roda uma vez só
    assert "JSON.stringify({versao: EN_VERSAO, modo, tempo" in html
    assert "if (enPrecisaRegravar) enGravar();" in html


# ------------------------------------------------ aviso de análise parcial


def test_evento_de_analise_parcial():
    html = HTML.read_text(encoding="utf-8")
    assert 'new CustomEvent("tb:analise-parcial"' in html
    assert "function tbEmitirParcial(fen, info)" in html
    assert "const TB_PARCIAL_MS = 100;" in html
    # só multipv 1 a 3, e o guardador da análise viva segue intocado
    assert "info.multipv >= 1 && info.multipv <= 3" in html
    assert "cmGuardarAnaliseViva(fen, st.linhas, st.depth);" in html
    # o recado está documentado no topo do bloco do motor
    assert 'Recado "tb:analise-parcial"' in html
