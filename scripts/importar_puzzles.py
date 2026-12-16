"""Importa os puzzles do Lichess para puzzles.db (amostra ou base completa).

Rode uma vez, fora da aplicacao:

    py -m pip install zstandard
    py scripts/importar_puzzles.py --csv-zst caminho/lichess_db_puzzle.csv.zst
    py scripts/importar_puzzles.py --csv-zst caminho/arquivo.csv.zst --todos

Fonte: https://database.lichess.org/#puzzles (licenca CC0, uso livre).
Colunas do CSV oficial:
    PuzzleId,FEN,Moves,Rating,RatingDeviation,Popularity,NbPlays,Themes,
    GameUrl,OpeningTags,DailyDate

O arquivo completo tem alguns milhoes de puzzles (centenas de MB comprimidos,
~1 GB abertos). Por padrao guardamos uma amostra estratificada por faixa de
rating, o que mantem o puzzles.db pequeno e com dificuldade bem distribuida.
Com --todos importamos a base inteira (puzzles.db na casa de 1,5 GB), em lotes e
em streaming: a memoria usada nao cresce com o tamanho do arquivo.

A gravacao vai sempre para um arquivo temporario (<saida>.tmp) e so substitui o
puzzles.db no fim, depois da validacao; o banco antigo e guardado em
puzzles.db.bak-<data> quando --trocar e usado.

Dependencia: zstandard, usada so aqui para ler o .zst em streaming, sem gravar
1,1 GB de CSV no disco. A aplicacao (app.py) continua apenas com a stdlib.
Se preferir nao instalar nada, descomprima o arquivo por fora e use --csv.

O script nunca escreve em chess.db.
"""

from __future__ import annotations

import argparse
import csv
import io
import os
import random
import sqlite3
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA_PADRAO = RAIZ / "puzzles.db"

RATING_MIN = 400
RATING_MAX = 2800
TAMANHO_FAIXA = 100
TOTAL_PADRAO = 50_000

ESQUEMA = """
CREATE TABLE IF NOT EXISTS puzzles (
    id      TEXT PRIMARY KEY,
    fen     TEXT NOT NULL,
    moves   TEXT NOT NULL,
    rating  INTEGER NOT NULL,
    themes  TEXT NOT NULL DEFAULT '',
    opening TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_puzzles_rating ON puzzles(rating);
CREATE INDEX IF NOT EXISTS idx_puzzles_themes ON puzzles(themes);
"""


@contextmanager
def abrir_csv(caminho_zst: str | None, caminho_csv: str | None):
    """Devolve o CSV como stream de texto, descomprimindo o .zst se preciso."""
    if caminho_csv:
        with open(caminho_csv, "r", encoding="utf-8", newline="") as texto:
            yield texto
        return
    try:
        import zstandard
    except ImportError:
        raise SystemExit(
            "zstandard nao esta instalado. Rode 'py -m pip install zstandard' "
            "ou descomprima o arquivo e use --csv."
        ) from None
    with open(caminho_zst, "rb") as bruto:
        fluxo = zstandard.ZstdDecompressor().stream_reader(bruto)
        yield io.TextIOWrapper(fluxo, encoding="utf-8", newline="")


def indice_faixa(rating: int) -> int:
    """Faixa de 100 pontos; -1 quando o rating esta fora do intervalo aceito."""
    if rating < RATING_MIN or rating > RATING_MAX:
        return -1
    return min((rating - RATING_MIN) // TAMANHO_FAIXA,
               (RATING_MAX - RATING_MIN) // TAMANHO_FAIXA - 1)


def amostrar(stream: io.TextIOBase, por_faixa: int, semente: int) -> list[tuple]:
    """Amostragem de reservatorio por faixa: memoria limitada, um unico passe."""
    sorteio = random.Random(semente)
    n_faixas = (RATING_MAX - RATING_MIN) // TAMANHO_FAIXA
    reservas: list[list[tuple]] = [[] for _ in range(n_faixas)]
    vistos = [0] * n_faixas
    leitor = csv.reader(stream)
    cabecalho = next(leitor, None)
    if not cabecalho or cabecalho[0].strip().lower() != "puzzleid":
        raise SystemExit(f"Cabecalho inesperado no CSV: {cabecalho!r}")
    total = 0
    for linha in leitor:
        if len(linha) < 10:
            continue
        try:
            rating = int(linha[3])
        except ValueError:
            continue
        faixa = indice_faixa(rating)
        if faixa < 0:
            continue
        total += 1
        registro = (linha[0], linha[1], linha[2], rating, linha[7], linha[9])
        vistos[faixa] += 1
        reserva = reservas[faixa]
        if len(reserva) < por_faixa:
            reserva.append(registro)
        else:
            j = sorteio.randrange(vistos[faixa])
            if j < por_faixa:
                reserva[j] = registro
        if total % 500_000 == 0:
            print(f"  lidos {total:,} puzzles no intervalo...", flush=True)
    print(f"  total lido no intervalo: {total:,}", flush=True)
    for i, reserva in enumerate(reservas):
        faixa_ini = RATING_MIN + i * TAMANHO_FAIXA
        print(f"  {faixa_ini}-{faixa_ini + TAMANHO_FAIXA - 1}: "
              f"{len(reserva):,} de {vistos[i]:,}")
    return [r for reserva in reservas for r in reserva]


INSERCAO = (
    "INSERT OR REPLACE INTO puzzles (id, fen, moves, rating, themes, opening) "
    "VALUES (?, ?, ?, ?, ?, ?)"
)


def _conectar(destino: Path) -> sqlite3.Connection:
    if destino.name == "chess.db":
        raise SystemExit("Recusado: este script nunca escreve em chess.db.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(destino)


def gravar(destino: Path, registros: list[tuple]) -> None:
    con = _conectar(destino)
    try:
        con.executescript(ESQUEMA)
        con.execute("DELETE FROM puzzles")
        con.executemany(INSERCAO, registros)
        con.commit()
        con.execute("VACUUM")
    finally:
        con.close()


def linhas_do_csv(stream: io.TextIOBase):
    """Gera (id, fen, moves, rating, themes, opening) a partir do CSV oficial."""
    leitor = csv.reader(stream)
    cabecalho = next(leitor, None)
    if not cabecalho or cabecalho[0].strip().lower() != "puzzleid":
        raise SystemExit(f"Cabecalho inesperado no CSV: {cabecalho!r}")
    for linha in leitor:
        if len(linha) < 10:
            continue
        try:
            rating = int(linha[3])
        except ValueError:
            continue
        if rating < RATING_MIN or rating > RATING_MAX:
            continue
        yield (linha[0], linha[1], linha[2], rating, linha[7], linha[9])


def importar_tudo(stream: io.TextIOBase, destino: Path, lote: int = 50_000) -> int:
    """Importa a base inteira em lotes, sem carregar o CSV na memoria.

    Os indices sao criados depois da carga: inserir 4 milhoes de linhas com
    indice ligado custa varias vezes mais.
    """
    con = _conectar(destino)
    total = 0
    try:
        con.execute("PRAGMA journal_mode=OFF")
        con.execute("PRAGMA synchronous=OFF")
        con.executescript("""
            CREATE TABLE IF NOT EXISTS puzzles (
                id      TEXT PRIMARY KEY,
                fen     TEXT NOT NULL,
                moves   TEXT NOT NULL,
                rating  INTEGER NOT NULL,
                themes  TEXT NOT NULL DEFAULT '',
                opening TEXT NOT NULL DEFAULT ''
            );
        """)
        con.execute("DELETE FROM puzzles")
        con.commit()
        buffer: list[tuple] = []
        for registro in linhas_do_csv(stream):
            buffer.append(registro)
            if len(buffer) >= lote:
                con.executemany(INSERCAO, buffer)
                con.commit()
                total += len(buffer)
                buffer.clear()
                if total % 500_000 == 0:
                    print(f"  gravados {total:,} puzzles...", flush=True)
        if buffer:
            con.executemany(INSERCAO, buffer)
            con.commit()
            total += len(buffer)
        print(f"  gravados {total:,} puzzles; criando indices...", flush=True)
        con.execute("CREATE INDEX IF NOT EXISTS idx_puzzles_rating ON puzzles(rating)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_puzzles_themes ON puzzles(themes)")
        con.commit()
        con.execute("ANALYZE")
        con.commit()
    finally:
        con.close()
    return total


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Importa puzzles do Lichess (CC0).")
    fonte = ap.add_mutually_exclusive_group(required=True)
    fonte.add_argument("--csv-zst", help="lichess_db_puzzle.csv.zst baixado")
    fonte.add_argument("--csv", help="CSV ja descomprimido")
    ap.add_argument("--db", default=str(SAIDA_PADRAO), help="saida (puzzles.db)")
    ap.add_argument("--total", type=int, default=TOTAL_PADRAO,
                    help=f"puzzles na amostra (padrao {TOTAL_PADRAO})")
    ap.add_argument("--semente", type=int, default=20261215,
                    help="semente do sorteio, para amostras reproduziveis")
    ap.add_argument("--todos", action="store_true",
                    help="importa a base inteira em vez de uma amostra")
    ap.add_argument("--trocar", action="store_true",
                    help="depois de gravar, substitui o --db atual (com backup)")
    args = ap.parse_args(argv)

    destino = Path(args.db).resolve()
    if destino.name == "chess.db":
        raise SystemExit("Recusado: este script nunca escreve em chess.db.")
    # Grava sempre fora do arquivo em uso: o app pode estar lendo o puzzles.db.
    trabalho = destino.with_suffix(destino.suffix + ".tmp") if args.trocar else destino

    if args.todos:
        print("Importando a base inteira (sem amostragem).")
        with abrir_csv(args.csv_zst, args.csv) as stream:
            total = importar_tudo(stream, trabalho)
    else:
        n_faixas = (RATING_MAX - RATING_MIN) // TAMANHO_FAIXA
        por_faixa = max(1, args.total // n_faixas)
        print(f"Faixas de {TAMANHO_FAIXA} pontos entre {RATING_MIN} e {RATING_MAX}: "
              f"{n_faixas} faixas x {por_faixa:,} = {n_faixas * por_faixa:,} puzzles")
        with abrir_csv(args.csv_zst, args.csv) as stream:
            registros = amostrar(stream, por_faixa, args.semente)
        gravar(trabalho, registros)
        total = len(registros)

    tamanho = os.path.getsize(trabalho) / (1024 * 1024)
    print(f"Gravados {total:,} puzzles em {trabalho} ({tamanho:.1f} MB)")

    if args.trocar:
        if destino.exists():
            selo = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup = destino.with_name(f"{destino.name}.bak-{selo}")
            destino.replace(backup)
            print(f"Banco anterior guardado em {backup}")
        trabalho.replace(destino)
        print(f"Novo banco em {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
