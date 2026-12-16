"""Importa a base de aberturas do Lichess (CC0) para aberturas.db.

Fonte: https://github.com/lichess-org/chess-openings — arquivos a.tsv … e.tsv
(colunas eco, name, pgn), domínio público (CC0 1.0). A base é estática: baixa
uma vez, importa e o app passa a consultar o arquivo local, sem depender de rede
nem de limite de uso de API.

Duas tabelas:
  book(chave, uci)        -> o lance `uci` é teoria na posição `chave`
  abertura(chave, eco, nome) -> nome da abertura cuja linha termina nessa posição

`chave` é a FEN sem os contadores de lance (peças, lado a jogar e roques), a
mesma chave usada por `anBookChave()` no front.

Uso:
    py -I scripts/importar_aberturas.py --baixar
    py -I scripts/importar_aberturas.py --tsv-dir C:/tmp/aberturas
"""

import argparse
import os
import re
import sqlite3
import sys
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PADRAO = os.path.join(BASE, "aberturas.db")
VOLUMES = ("a", "b", "c", "d", "e")
URL = "https://raw.githubusercontent.com/lichess-org/chess-openings/master/{}.tsv"
#: Números de lance e anotações do PGN ("1.", "1...", "$1").
LIXO_RE = re.compile(r"\d+\.(\.\.)?|\$\d+")


def baixar(destino):
    """Baixa os cinco TSVs para `destino` (criado se preciso)."""
    os.makedirs(destino, exist_ok=True)
    for v in VOLUMES:
        alvo = os.path.join(destino, f"{v}.tsv")
        with urllib.request.urlopen(URL.format(v), timeout=60) as r, open(alvo, "wb") as f:
            f.write(r.read())
        print(f"{v}.tsv: {os.path.getsize(alvo) / 1024:.0f} KB")
    return destino


def linhas_do_tsv(caminho):
    """Gera (eco, nome, [san, ...]) para cada linha do TSV, pulando o cabeçalho."""
    with open(caminho, encoding="utf-8") as f:
        for n, linha in enumerate(f):
            if n == 0 or not linha.strip():
                continue
            partes = linha.rstrip("\n").split("\t")
            if len(partes) < 3:
                continue
            eco, nome, pgn = partes[0], partes[1], partes[2]
            sans = LIXO_RE.sub(" ", pgn).split()
            if sans:
                yield eco, nome, sans


def chave(fen):
    """FEN sem contadores: peças, lado a jogar e roques."""
    return " ".join(str(fen).split(" ")[:3])


def importar(tsv_dir, caminho_db):
    import chess  # local: o script só precisa dele aqui

    book = set()
    aberturas = {}
    total_linhas = 0
    for v in VOLUMES:
        tsv = os.path.join(tsv_dir, f"{v}.tsv")
        if not os.path.exists(tsv):
            print(f"faltando: {tsv}", file=sys.stderr)
            return None
        for eco, nome, sans in linhas_do_tsv(tsv):
            tabuleiro = chess.Board()
            ok = True
            for san in sans:
                try:
                    lance = tabuleiro.parse_san(san)
                except ValueError:
                    ok = False
                    break
                book.add((chave(tabuleiro.fen()), lance.uci()))
                tabuleiro.push(lance)
            if ok:
                total_linhas += 1
                # A linha mais longa que chega nesta posição fica com o nome: é a
                # mais específica (ex.: "Italian Game: Giuoco Piano").
                k = chave(tabuleiro.fen())
                anterior = aberturas.get(k)
                if anterior is None or len(sans) > anterior[2]:
                    aberturas[k] = (eco, nome, len(sans))

    tmp = caminho_db + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    c = sqlite3.connect(tmp)
    try:
        c.execute("PRAGMA journal_mode=OFF")
        c.execute("PRAGMA synchronous=OFF")
        c.execute("CREATE TABLE book(chave TEXT, uci TEXT, PRIMARY KEY(chave, uci))")
        c.execute("CREATE TABLE abertura(chave TEXT PRIMARY KEY, eco TEXT, nome TEXT)")
        c.executemany("INSERT OR IGNORE INTO book VALUES(?,?)", sorted(book))
        c.executemany(
            "INSERT OR REPLACE INTO abertura VALUES(?,?,?)",
            [(k, v[0], v[1]) for k, v in aberturas.items()],
        )
        c.commit()
        c.execute("ANALYZE")
        c.commit()
    finally:
        c.close()
    if os.path.exists(caminho_db):
        os.remove(caminho_db)
    os.rename(tmp, caminho_db)
    print(
        f"{total_linhas} linhas · {len(book)} lances de teoria · "
        f"{len(aberturas)} aberturas nomeadas · "
        f"{os.path.getsize(caminho_db) / 1024 / 1024:.1f} MB"
    )
    return caminho_db


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tsv-dir", help="pasta com a.tsv … e.tsv")
    p.add_argument("--baixar", action="store_true", help="baixa os TSVs antes de importar")
    p.add_argument("--db", default=DB_PADRAO, help="arquivo de saída (padrão: aberturas.db)")
    args = p.parse_args()
    destino = args.tsv_dir or os.path.join(
        os.environ.get("TEMP") or "/tmp", "lichess_aberturas"
    )
    if args.baixar:
        baixar(destino)
    if not os.path.isdir(destino):
        print("sem TSVs: use --baixar ou --tsv-dir", file=sys.stderr)
        return 1
    return 0 if importar(destino, args.db) else 1


if __name__ == "__main__":
    sys.exit(main())
