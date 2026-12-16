"""Sons locais: arquivos presentes em static/sounds e nenhuma busca de áudio em CDN."""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
HTML = RAIZ / "index.html"
SONS = RAIZ / "static" / "sounds"

# Nomes do contrato com o frontend visual.
CONTRATO = ["move", "capture", "check", "castle", "promote", "game-start", "game-end"]
# Nomes internos antigos, ainda usados pelo código em português.
INTERNOS = ["illegal", "correct", "wrong", "tick"]


def test_os_sete_sons_do_contrato_existem_em_mp3_e_ogg():
    faltando = [
        f"{nome}.{ext}"
        for nome in CONTRATO + INTERNOS
        for ext in ("mp3", "ogg")
        if not (SONS / f"{nome}.{ext}").is_file()
    ]
    assert not faltando, f"sons ausentes em static/sounds: {faltando}"


def test_arquivos_de_som_nao_estao_vazios():
    pequenos = [
        p.name for p in SONS.glob("*.*") if p.suffix in (".mp3", ".ogg") and p.stat().st_size < 1000
    ]
    assert not pequenos, f"arquivos de som pequenos demais (link simbólico?): {pequenos}"


def test_som_base_e_local_e_sem_cdn():
    html = HTML.read_text(encoding="utf-8")
    assert 'const SOM_BASE = "/static/sounds/"' in html
    # Nenhuma referência a som vindo de CDN continua no arquivo.
    for linha in html.splitlines():
        if "cdn.jsdelivr" in linha or "raw.githubusercontent" in linha:
            assert "sound" not in linha.lower(), f"som ainda vem de CDN: {linha.strip()}"


def test_mapa_de_sons_cobre_o_contrato_e_os_nomes_antigos():
    html = HTML.read_text(encoding="utf-8")
    bloco = re.search(r"const SOM_ARQ = \{(.+?)\n\};", html, re.DOTALL)
    assert bloco, "SOM_ARQ não encontrado"
    corpo = bloco.group(1)
    for nome in CONTRATO:
        assert f'"{nome}"' in corpo or re.search(rf"\b{nome}\s*:", corpo), f"evento ausente: {nome}"
    for antigo in ("lance", "captura", "xeque", "mate", "ilegal", "certo", "erro", "tique"):
        assert re.search(rf"\b{antigo}\s*:", corpo), f"nome antigo removido: {antigo}"


def test_mudo_e_liberacao_de_autoplay_continuam():
    html = HTML.read_text(encoding="utf-8")
    for token in ("function somLiberar()", "function somAlternar()", 'localStorage.setItem("chess_som"'):
        assert token in html, f"controle de som ausente: {token}"
