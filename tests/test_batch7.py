"""Batch 7: casos de borda (Bulbasaur). Só bancos temporários, sem rede e sem Stockfish.

Os testes `xfail(strict=True)` documentam defeitos abertos: quando o defeito for
corrigido eles passam, o pytest acusa XPASS e a marca deve ser removida.
"""

import os
import re
import sqlite3
from pathlib import Path

import pytest

import app as app_mod

RAIZ = Path(__file__).resolve().parents[1]
GID = "189200441034"
CFG = {"depth": 16, "tempo": 0, "threads": 2}
QUERY = "depth=16&tempo=0&threads=2"
FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app_mod, "ANALISES_DB", os.path.join(tmp_path, "analises.db"))
    monkeypatch.setattr(app_mod, "ABERTURAS_DB", os.path.join(tmp_path, "aberturas.db"))
    monkeypatch.setattr(app_mod, "DB", os.path.join(tmp_path, "chess.db"))
    monkeypatch.setattr(app_mod, "_perfil_publico", lambda _u: None)
    app_mod._ANALISES_PRONTAS.clear()
    app_mod.init()
    c = sqlite3.connect(app_mod.ABERTURAS_DB)
    c.execute("CREATE TABLE book(chave TEXT, uci TEXT)")
    c.execute("CREATE TABLE abertura(chave TEXT, eco TEXT, nome TEXT)")
    c.commit()
    c.close()
    monkeypatch.setitem(app_mod.app.config, "TESTING", False)
    with app_mod.app.test_client() as cli:
        yield cli
    app_mod._ANALISES_PRONTAS.clear()


# ------------------------------------------------------------- comportamento ok


def test_meta_tem_os_campos_do_perfil(client, monkeypatch):
    perfil = {
        "pais": "BR",
        "country": "https://api.chess.com/pub/country/BR",
        "title": "FM",
        "avatar": "https://images.chesscomfiles.com/a.png",
    }
    monkeypatch.setattr(app_mod, "_perfil_publico", lambda u: perfil if u else None)
    j = client.get(f"/api/analysis-meta/{GID}?white=Alice&black=bob").get_json()
    assert j["game_id"] == GID
    for lado, nome in (("white", "alice"), ("black", "bob")):
        assert j[lado]["username"] == nome
        assert j[lado]["pais"] == "BR"
        assert j[lado]["country"] == perfil["country"]
        assert j[lado]["title"] == "FM"
        assert j[lado]["avatar"] == perfil["avatar"]
        assert "elo" in j[lado]


def test_cache_aceita_resultado_logo_abaixo_do_teto(client):
    resultado = {"cps": [1, 2], "lixo": "x" * (app_mod.ANALISE_MAX_BYTES - 100)}
    r = client.post(f"/api/analise-cache/{GID}", json=dict(CFG, resultado=resultado))
    assert r.status_code == 200
    assert client.get(f"/api/analise-cache/{GID}?{QUERY}").status_code == 200


def test_book_body_realmente_vazio_devolve_400(client):
    assert client.post("/api/book").status_code == 400
    r = client.post("/api/book", data="{quebrado", content_type="application/json")
    assert r.status_code == 400


# -------------------------------------------------------------- defeitos abertos


@pytest.mark.parametrize("rota", ["/api/book", f"/api/analise-cache/{GID}"])
def test_corpo_json_nao_objeto_devolve_400(client, rota):
    assert client.post(rota, json=[1, 2]).status_code == 400


def test_depth_infinito_devolve_400(client):
    corpo = '{"depth": Infinity, "resultado": {"cps": [1, 2]}}'
    r = client.post(f"/api/analise-cache/{GID}", data=corpo, content_type="application/json")
    assert r.status_code == 400


def test_cps_nan_nao_entra_no_cache(client):
    corpo = '{"depth": 16, "tempo": 0, "threads": 2, "resultado": {"cps": [NaN, 1]}}'
    r = client.post(f"/api/analise-cache/{GID}", data=corpo, content_type="application/json")
    assert r.status_code == 400


def test_meta_sem_perfil_traz_avatar_null(client):
    j = client.get(f"/api/analysis-meta/{GID}").get_json()
    assert "avatar" in j["white"] and j["white"]["avatar"] is None


# ------------------------------------------------------------------------ HTML


def _front():
    arquivos = [RAIZ / "index.html", *(RAIZ / "static").rglob("*.js")]
    arquivos += list((RAIZ / "static").rglob("*.css"))
    return "\n".join(a.read_text(encoding="utf-8") for a in arquivos)


def test_an_resumo_existe_uma_unica_vez():
    html = (RAIZ / "index.html").read_text(encoding="utf-8")
    assert len(re.findall(r'id="an-resumo"', html)) == 1


@pytest.mark.parametrize("classe", ["rv-pbar", "top3-sk"])
def test_classe_pedida_no_batch7_existe(classe):
    assert re.search(rf"(?<![\w-]){classe}(?![\w-])", _front())


def test_gancho_das_barras_de_jogador_esta_definido():
    assert re.search(r"window\.chessBarrasReview\s*=", _front())
