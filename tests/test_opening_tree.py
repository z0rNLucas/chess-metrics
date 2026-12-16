"""Árvore de aberturas: /api/opening-tree e os campos fen/line em /api/opening-family."""

import os

import pytest

import app as app_mod

PARTIDAS = [
    # (url, abertura, resultado)
    ("https://x/1", "Giuoco Piano Game", "win"),
    ("https://x/2", "Giuoco Piano Game", "loss"),
    ("https://x/3", "Giuoco Piano Game", "draw"),
    ("https://x/4", "Evans Gambit", "win"),
    ("https://x/5", "Two Knights Defense", "loss"),
    ("https://x/6", "Sicilian Defense", "win"),
]


@pytest.fixture()
def client(tmp_path):
    app_mod.DB = os.path.join(tmp_path, "chess.db")
    app_mod.init()
    with app_mod.db() as c:
        for url, abertura, resultado in PARTIDAS:
            c.execute(
                "INSERT INTO games(url,user,end_time,time_class,color,result,code,"
                "rating,opp_rating,opening) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (url, "zorn", 1700000000, "blitz", "white", resultado, resultado, 1200, 1200, abertura),
            )
    app_mod.app.config["TESTING"] = True
    with app_mod.app.test_client() as c:
        yield c


def arvore(client, family, path=""):
    return client.get(f"/api/opening-tree?user=zorn&family={family}&path={path}")


def test_raiz_da_familia_traz_o_primeiro_lance_com_as_partidas(client):
    r = arvore(client, "Italian+Game")
    assert r.status_code == 200
    j = r.get_json()
    assert j["family"] == "Italian Game"
    assert j["path"] == []
    filhos = j["children"]
    assert [f["san"] for f in filhos] == ["e4"]
    # As 5 partidas italianas passam por 1.e4; a siciliana não entra na família.
    assert filhos[0]["n"] == 5
    assert filhos[0]["wins"] == 2
    assert filhos[0]["wr"] == app_mod.pct(2, 5)


def test_caminho_abre_so_os_filhos_do_no(client):
    j = arvore(client, "Italian+Game", "e4%20e5%20Nf3%20Nc6%20Bc4").get_json()
    sans = sorted(f["san"] for f in j["children"])
    # Bc4 Bc5 (Giuoco/Evans/Italian), Bc4 Nf6 (Two Knights), Bc4 Be7 (Hungarian).
    assert sans == ["Bc5", "Be7", "Nf6"]
    por_san = {f["san"]: f for f in j["children"]}
    assert por_san["Nf6"]["n"] == 1
    assert por_san["Bc5"]["n"] == 4
    # Ordenação por n desc.
    assert j["children"][0]["san"] == "Bc5"


def test_cada_filho_traz_fen_e_linha(client):
    j = arvore(client, "Italian+Game").get_json()
    filho = j["children"][0]
    assert filho["line"] == ["e4"]
    if app_mod.chess:
        assert filho["fen"].startswith("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b")
    else:
        assert filho["fen"] is None


def test_caminho_sem_continuacao_devolve_lista_vazia(client):
    linha = app_mod.OPENING_LINES["Italian Game"].replace(" ", "%20")
    r = arvore(client, "Italian+Game", linha)
    assert r.status_code == 200
    assert r.get_json()["children"] == []


def test_caminho_fora_do_livro_devolve_lista_vazia(client):
    r = arvore(client, "Italian+Game", "e4%20e5%20Qh5")
    assert r.status_code == 200
    assert r.get_json()["children"] == []


def test_familia_inexistente_da_404(client):
    r = arvore(client, "Abertura+Que+Nao+Existe")
    assert r.status_code == 404
    assert "error" in r.get_json()


def test_familia_vazia_da_400(client):
    r = client.get("/api/opening-tree?user=zorn&family=")
    assert r.status_code == 400


def test_sem_usuario_traz_o_livro_com_n_zero(client):
    r = client.get("/api/opening-tree?family=Italian+Game")
    assert r.status_code == 200
    filhos = r.get_json()["children"]
    assert [f["san"] for f in filhos] == ["e4"]
    assert filhos[0]["n"] == 0


def test_usuario_invalido_da_400(client):
    r = client.get("/api/opening-tree?user=Z%20orn!&family=Italian+Game")
    assert r.status_code == 400


@pytest.mark.parametrize("ruim", ["e4%20%3Cscript%3E", "e4%20e9", "e4%20'%20OR%201=1"])
def test_caminho_invalido_da_400(client, ruim):
    r = arvore(client, "Italian+Game", ruim)
    assert r.status_code == 400
    assert "error" in r.get_json()


def test_caminho_longo_demais_da_400(client):
    longo = "%20".join(["e4"] * (app_mod.MAX_PATH_PLIES + 1))
    r = arvore(client, "Italian+Game", longo)
    assert r.status_code == 400


def test_opening_family_traz_fen_e_line(client):
    j = client.get("/api/opening-family?user=zorn&family=Italian Game").get_json()
    por_nome = {v["name"]: v for v in j["variants"]}
    gp = por_nome["Giuoco Piano Game"]
    assert gp["line"][:4] == ["e4", "e5", "Nf3", "Nc6"]
    if app_mod.chess:
        assert gp["fen"] and gp["fen"].count("/") == 7
    assert gp["n"] == 3


def test_variante_sem_linha_cadastrada_vem_com_null(client):
    with app_mod.db() as c:
        c.execute(
            "INSERT INTO games(url,user,end_time,time_class,color,result,code,"
            "rating,opp_rating,opening) VALUES(?,?,?,?,?,?,?,?,?,?)",
            ("https://x/9", "zorn", 1700000001, "blitz", "white", "win", "win", 1200, 1200, "Desconhecida"),
        )
    j = client.get("/api/opening-family?user=zorn&family=Desconhecida").get_json()
    por_nome = {v["name"]: v for v in j["variants"]}
    assert por_nome["Desconhecida"]["line"] is None
    assert por_nome["Desconhecida"]["fen"] is None


def test_todas_as_linhas_do_livro_sao_legais():
    if not app_mod.chess:
        pytest.skip("python-chess não instalado")
    for nome, linha in app_mod.OPENING_LINES.items():
        assert app_mod.fen_da_linha(linha.split()), f"linha ilegal em {nome}"
