import json
import math
import os
import random
import re
import sqlite3
import time
from collections import defaultdict
from contextlib import contextmanager
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

import requests
from flask import Flask, jsonify, redirect, request, send_from_directory
from werkzeug.exceptions import HTTPException

try:
    # python-chess é opcional: sem ele a árvore de aberturas vem sem FEN e o
    # botão Train fica desativado no front, em vez de o endpoint falhar.
    import chess
except ImportError:
    chess = None

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("CHESS_DB", os.path.join(BASE, "chess.db"))
# Base de puzzles do Lichess (CC0), gerada por scripts/importar_puzzles.py.
PUZZLES_DB = os.environ.get("PUZZLES_DB", os.path.join(BASE, "puzzles.db"))
# Cache das análises do Stockfish, gravado pelo próprio front. Arquivo à parte:
# chess.db (partidas sincronizadas) não é tocado por este caminho.
ANALISES_DB = os.environ.get("ANALISES_DB", os.path.join(BASE, "analises.db"))
# Base de aberturas do Lichess (CC0), gerada por scripts/importar_aberturas.py.
ABERTURAS_DB = os.environ.get("ABERTURAS_DB", os.path.join(BASE, "aberturas.db"))
#: Build do motor que produziu os números guardados; entra na chave do cache.
MOTOR_BUILD = "stockfish-19-lite-single"
#: Teto do JSON de uma análise guardada (uma partida longa dá ~60 KB).
ANALISE_MAX_BYTES = 400_000
#: Posições aceitas numa consulta ao book de aberturas.
BOOK_MAX_POSICOES = 400
PUZZLE_RATING_MIN = 400
PUZZLE_RATING_MAX = 2800
# Whitelist de temas: só estes entram na consulta, sempre por parâmetro ligado.
PUZZLE_THEMES = frozenset({
    "advancedPawn", "advantage", "anastasiaMate", "arabianMate", "attackingF2F7",
    "attraction", "backRankMate", "balestraMate", "bishopEndgame", "blindSwineMate",
    "bodenMate", "capturingDefender", "castling", "clearance", "collinearMove",
    "cornerMate", "crushing", "defensiveMove", "deflection", "discoveredAttack",
    "discoveredCheck", "doubleBishopMate", "doubleCheck", "dovetailMate",
    "enPassant", "endgame", "epauletteMate", "equality", "exposedKing", "fork",
    "hangingPiece", "hookMate", "interference", "intermezzo", "killBoxMate",
    "kingsideAttack", "knightEndgame", "long", "master", "masterVsMaster", "mate",
    "mateIn1", "mateIn2", "mateIn3", "mateIn4", "mateIn5", "middlegame",
    "morphysMate", "oneMove", "opening", "operaMate", "pawnEndgame",
    "pillsburysMate", "pin", "promotion", "queenEndgame", "queenRookEndgame",
    "queensideAttack", "quietMove", "rookEndgame", "sacrifice", "short", "skewer",
    "smotheredMate", "superGM", "swallowstailMate", "trappedPiece", "triangleMate",
    "underPromotion", "veryLong", "vukovicMate", "xRayAttack", "zugzwang",
})
HEADERS = {
    "User-Agent": "Mozilla/5.0 (chess-dashboard projeto pessoal local)",
    "Accept": "application/json",
}
DRAWS = {"agreed", "repetition", "stalemate", "insufficient", "50move", "timevsinsufficient"}
FAMILY = r"^(.*?\b(?:Defense|Opening|Gambit|Game|Attack|System|Countergambit)\b)"

VARIANT_TO_FAMILY = {
    "Giuoco Piano Game": "Italian Game",
    "Evans Gambit": "Italian Game",
    "Two Knights Defense": "Italian Game",
    "Hungarian Defense": "Italian Game",
    "Italian Game": "Italian Game",
    "Closed Sicilian Defense": "Sicilian Defense",
    "Alapin Sicilian Defense": "Sicilian Defense",
    "Sicilian Defense": "Sicilian Defense",
    "Tarrasch Defense": "Queens Gambit",
    "Queens Gambit Declined": "Queens Gambit",
    "Queens Gambit Accepted": "Queens Gambit",
    "Slav Defense": "Queens Gambit",
    "Queens Gambit": "Queens Gambit",
    "Berlin Defense": "Ruy Lopez Opening",
    "Marshall Attack": "Ruy Lopez Opening",
    "Ruy Lopez Opening": "Ruy Lopez Opening",
    "Advance French Defense": "French Defense",
    "Winawer French Defense": "French Defense",
    "Exchange French Defense": "French Defense",
    "French Defense": "French Defense",
    "Petrovs Defense": "Petrovs Defense",
    "Scotch Game": "Scotch Game",
    "Four Knights Game": "Four Knights Game",
    "Vienna Game": "Vienna Game",
    "Kings Gambit": "Kings Gambit",
    "Kings Gambit Accepted": "Kings Gambit",
    "Caro Kann Defense": "Caro Kann Defense",
    "Pirc Defense": "Pirc Defense",
    "Modern Defense": "Modern Defense",
    "Scandinavian Defense": "Scandinavian Defense",
    "Philidor Defense": "Philidor Defense",
    "English Opening": "English Opening",
    "Reti Opening": "Reti Opening",
}


def get_family(opening_name_str):
    return VARIANT_TO_FAMILY.get(opening_name_str, opening_name_str)


# Linha principal de cada variante, em SAN. É a mesma tabela que o front usa em
# MAIN_LINES (primeira linha de cada variante); serve de "livro" para a árvore de
# aberturas e para o FEN do botão Train. O banco guarda só o nome da abertura de
# cada partida, não os lances, então a árvore sai daqui e as contagens (n, wr)
# vêm das partidas de cada variante que passa pelo nó.
OPENING_LINES = {
    "Advance French Defense": "e4 e6 d4 d5 e5 c5 c3 Nc6 Nf3 Qb6 Bd3 cxd4 cxd4 Bd7 O-O",
    "Alapin Sicilian Defense": "e4 c5 c3 d5 exd5 Qxd5 d4 Nf6 Nf3 e6 Be2 Nc6 O-O cxd4 cxd4 Be7",
    "Alekhine Defense": "e4 Nf6 e5 Nd5 d4 d6 Nf3 g6 Bc4 Nb6 Bb3 Bg7 Qe2 O-O",
    "Anderssen Opening": "a3 e5 c4 Nf6 Nc3 d5 cxd5 Nxd5 e3 Nxc3",
    "Benoni Defense": "d4 Nf6 c4 c5 d5 e6 Nc3 exd5 cxd5 d6 e4 g6 Nf3 Bg7 Be2 O-O",
    "Berlin Defense": "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Nd6 Bxc6 dxc6 dxe5 Nf5 Qxd8+ Kxd8",
    "Bird Opening": "f4 d5 Nf3 Nf6 e3 g6 Be2 Bg7 O-O O-O d3 c5",
    "Bishops Opening": "e4 e5 Bc4 Nf6 d3 c6 Nf3 d5 Bb3 Bd6 Nc3 dxe4",
    "Caro Kann Defense": "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3 Bg6 h4 h6 Nf3 Nd7 h5 Bh7 Bd3 Bxd3 Qxd3",
    "Center Game": "e4 e5 d4 exd4 Qxd4 Nc6 Qe3 Nf6 Nc3 Bb4 Bd2 O-O",
    "Clemenz Opening": "h3 d5 d4 Nf6 Bf4 e6 e3 Bd6 Bg3 O-O",
    "Closed Sicilian Defense": "e4 c5 Nc3 Nc6 g3 g6 Bg2 Bg7 d3 d6 Be3 Rb8 Qd2 b5",
    "Colle System": "d4 d5 Nf3 Nf6 e3 e6 Bd3 c5 c3 Nc6 Nbd2 Bd6 O-O O-O",
    "Danish Gambit": "e4 e5 d4 exd4 c3 dxc3 Bc4 cxb2 Bxb2 d5 Bxd5 Nf6",
    "Dutch Defense": "d4 f5 g3 Nf6 Bg2 g6 Nf3 Bg7 O-O O-O c4 d6 Nc3 Qe8",
    "English Opening": "c4 e5 Nc3 Nf6 Nf3 Nc6 g3 d5 cxd5 Nxd5 Bg2 Nb6 O-O Be7",
    "Englund Gambit": "d4 e5 dxe5 Nc6 Nf3 Qe7 Bf4 Qb4+ Bd2 Qxb2 Bc3 Bb4",
    "Evans Gambit": "e4 e5 Nf3 Nc6 Bc4 Bc5 b4 Bxb4 c3 Ba5 d4 exd4 O-O Nf6",
    "Exchange French Defense": "e4 e6 d4 d5 exd5 exd5 Nf3 Nf6 Bd3 Bd6 O-O O-O Bg5 Bg4",
    "Four Knights Game": "e4 e5 Nf3 Nc6 Nc3 Nf6 Bb5 Bb4 O-O O-O d3 d6 Bg5 Bxc3 bxc3 Qe7",
    "French Defense": "e4 e6 d4 d5 Nc3 Nf6 Bg5 Be7 e5 Nfd7 Bxe7 Qxe7 f4 O-O",
    "Giuoco Piano Game": "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d4 exd4 cxd4 Bb4+ Nc3 Nxe4 O-O Bxc3 d5",
    "Grob Opening": "g4 d5 Bg2 Bxg4 c4 c6 cxd5 cxd5 Qb3 Nc6",
    "Grunfeld Defense": "d4 Nf6 c4 g6 Nc3 d5 cxd5 Nxd5 e4 Nxc3 bxc3 Bg7 Nf3 c5 Rb1 O-O",
    "Hungarian Defense": "e4 e5 Nf3 Nc6 Bc4 Be7 d4 exd4 Nxd4 Nf6 Nc3 O-O",
    "Indian Game": "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7",
    "Italian Game": "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O O-O",
    "Kings Fianchetto Opening": "g3 d5 Bg2 e5 d3 Nf6 Nf3 Nc6 O-O Be7",
    "Kings Gambit": "e4 e5 f4 exf4 Nf3 g5 h4 g4 Ne5 Nf6 d4 d6",
    "Kings Gambit Accepted": "e4 e5 f4 exf4 Nf3 d5 exd5 Nf6 Bc4 Nxd5 O-O Be7",
    "Kings Indian Attack": "Nf3 d5 g3 Nf6 Bg2 e6 O-O Be7 d3 O-O Nbd2 c5 e4 Nc6 Re1",
    "Kings Indian Defense": "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5 O-O Nc6 d5 Ne7 Ne1 Nd7",
    "Kings Pawn Opening": "e4 e5 Nf3 Nc6 Bc4 Bc5",
    "London System": "d4 d5 Bf4 Nf6 e3 e6 Nf3 c5 c3 Nc6 Nbd2 Bd6 Bg3 O-O Bd3",
    "Marshall Attack": (
        "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 O-O c3 d5 "
        "exd5 Nxd5 Nxe5 Nxe5 Rxe5 c6 d4 Bd6"
    ),
    "Mieses Opening": "d3 e5 Nf3 Nc6 g3 d5 Bg2 Nf6 O-O Be7",
    "Modern Defense": "e4 g6 d4 Bg7 Nc3 d6 Nf3 a6 a4 Nf6 Bd3 O-O",
    "Nimzo Indian Defense": "d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5 Nf3 c5 O-O Nc6",
    "Nimzowitsch Defense": "e4 Nc6 d4 d5 Nc3 dxe4 d5 Ne5 Qd4 Ng6",
    "Nimzowitsch Larsen Attack": "b3 e5 Bb2 Nc6 e3 Nf6 Bb5 Bd6 Na3 O-O",
    "Old Benoni Defense": "d4 c5 d5 e5 e4 d6 Nc3 Be7 Nf3 Bg4",
    "Owen Defense": "e4 b6 d4 Bb7 Bd3 e6 Nf3 c5 c3 Nf6",
    "Petrovs Defense": "e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4 d4 d5 Bd3 Be7 O-O Nc6 Re1 Bg4",
    "Philidor Defense": "e4 e5 Nf3 d6 d4 Nf6 Nc3 Nbd7 Bc4 Be7 O-O O-O Re1 c6",
    "Pirc Defense": "e4 d6 d4 Nf6 Nc3 g6 Nf3 Bg7 Be2 O-O O-O c6",
    "Polish Opening": "b4 e5 Bb2 Bxb4 Bxe5 Nf6 Nf3 O-O e3 d5",
    "Ponziani Opening": "e4 e5 Nf3 Nc6 c3 Nf6 d4 Nxe4 d5 Ne7",
    "Queens Gambit": "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6 Bh4 b6",
    "Queens Gambit Accepted": "d4 d5 c4 dxc4 Nf3 Nf6 e3 e6 Bxc4 c5 O-O a6 a4 Nc6 Qe2 cxd4 Rd1",
    "Queens Gambit Declined": "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 Nbd7 Rc1 c6 Bd3 dxc4 Bxc4 Nd5",
    "Queens Pawn Opening": "d4 d5 Bf4 Nf6 e3 e6 Nf3 Bd6 Bg3 O-O Bd3 c5",
    "Reti Opening": "Nf3 d5 c4 e6 g3 Nf6 Bg2 Be7 O-O O-O b3 c5 Bb2 Nc6",
    "Richter Veresov Attack": "d4 d5 Nc3 Nf6 Bg5 Nbd7 Nf3 e6 e3 Be7 Bd3 O-O",
    "Ruy Lopez Opening": "e4 e5 Nf3 Nc6 Bb5 a6 Ba4 Nf6 O-O Be7 Re1 b5 Bb3 d6 c3 O-O h3 Na5",
    "Saragossa Opening": "c3 d5 d4 Nf6 Bf4 e6 e3 Bd6 Bg3 O-O",
    "Scandinavian Defense": "e4 d5 exd5 Qxd5 Nc3 Qa5 d4 Nf6 Nf3 c6 Bc4 Bf5 Bd2 e6",
    "Scotch Game": "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Bc5 Be3 Qf6 c3 Nge7 Bc4 O-O",
    "Sicilian Defense": "e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6 Nc3 a6 Be3 e5 Nb3 Be6",
    "Slav Defense": "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6 Bxc4 Bb4 O-O",
    "Tarrasch Defense": "d4 d5 c4 e6 Nc3 c5 cxd5 exd5 Nf3 Nc6 g3 Nf6 Bg2 Be7 O-O O-O",
    "Three Knights Opening": "e4 e5 Nf3 Nc6 Nc3 g6 d4 exd4 Nxd4 Bg7 Be3 Nf6",
    "Torre Attack": "d4 Nf6 Nf3 e6 Bg5 c5 e3 Be7 Nbd2 b6 Bd3 Bb7 c3 O-O",
    "Two Knights Defense": "e4 e5 Nf3 Nc6 Bc4 Nf6 Ng5 d5 exd5 Na5 Bb5+ c6 dxc6 bxc6 Be2 h6 Nf3 e4",
    "Van Geet Opening": "Nc3 d5 e4 d4 Nce2 e5 Ng3 Be6 Nf3 f6",
    "Van t Kruijs Opening": "e3 e5 c4 Nf6 Nc3 d5 cxd5 Nxd5 Qc2 Nc6",
    "Vienna Game": "e4 e5 Nc3 Nf6 f4 d5 fxe5 Nxe4 Nf3 Be7 d4 O-O",
    "Winawer French Defense": "e4 e6 d4 d5 Nc3 Bb4 e5 c5 a3 Bxc3+ bxc3 Ne7 Qg4 Qc7 Qxg7 Rg8 Qxh7 cxd4",
}
# Famílias conhecidas: as da tabela de variantes mais as que só têm a si mesmas.
OPENING_FAMILIES = frozenset(VARIANT_TO_FAMILY.values()) | {
    get_family(nome) for nome in OPENING_LINES
}
# SAN aceito no parâmetro `path` da árvore (lance comum, roque ou promoção).
SAN_RE = re.compile(r"^(?:O-O(?:-O)?|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?)[+#]?$")
MAX_PATH_PLIES = 40
USER_RE = re.compile(r"^[a-z0-9_-]{1,50}$")
# Id de partida aceito pela página /analysis/<id>: só dígitos.
ANALISE_ID_RE = re.compile(r"^[0-9]{1,20}$")
TIME_CLASSES = ("all", "rapid", "blitz", "bullet", "daily")
TERMINATION_LABELS = {
    "timeout": "Tempo esgotado",
    "resigned": "Desistência",
    "checkmated": "Xeque-mate",
    "abandoned": "Abandono",
    "agreed": "Empate acordado",
    "repetition": "Repetição",
    "stalemate": "Afogamento",
    "insufficient": "Material insuficiente",
    "50move": "Regra dos 50 lances",
    "timevsinsufficient": "Tempo x material",
}


def termination_label(code):
    return TERMINATION_LABELS.get(code, "Outro")


RETRY_STATUSES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 4
BACKOFF_BASE = 2
MAX_SLEEP = 30
CURRENT_MONTH_RE = re.compile(r"^https://api\.chess\.com/pub/player/[^/]+/games/(\d{4})/(\d{2})$")
# mês atual baixado por usuário (evita rebaixar dentro de 60 s)
LAST_CURRENT_SYNC = {}

app = Flask(__name__)


@app.after_request
def isolamento_cross_origin(resp):
    """Liga o isolamento cross-origin, exigido pelo SharedArrayBuffer.

    Sem `crossOriginIsolated` o navegador não entrega SharedArrayBuffer e o
    Stockfish só roda em thread única. Os dois cabeçalhos valem para todas as
    respostas (página e API): tudo aqui é da mesma origem.

    O `require-corp` bloquearia recurso de outra origem sem CORS nem
    Cross-Origin-Resource-Policy. Os CDNs usados (cdnjs, unpkg, jsDelivr,
    fonts.googleapis, fonts.gstatic) enviam `cross-origin`, e os `<script>` e
    `<link>` do index.html pedem `crossorigin="anonymous"`.
    """
    resp.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    resp.headers.setdefault("Cross-Origin-Embedder-Policy", "require-corp")
    return resp


@contextmanager
def db():
    """Conexão SQLite que fecha sempre (commit no sucesso, rollback na exceção)."""
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=30000")
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


@contextmanager
def puzzles_db():
    """Conexão somente leitura com a base de puzzles, separada do chess.db."""
    c = sqlite3.connect(f"file:{PUZZLES_DB}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        yield c
    finally:
        c.close()


#: Caminhos cujo esquema de análises já foi criado nesta execução.
_ANALISES_PRONTAS = set()


@contextmanager
def analises_db():
    """Conexão com o cache de análises, criando o esquema na primeira vez."""
    c = sqlite3.connect(ANALISES_DB, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=30000")
    try:
        if ANALISES_DB not in _ANALISES_PRONTAS:
            c.execute("""
                CREATE TABLE IF NOT EXISTS analise(
                  game_id TEXT, motor_chave TEXT, resultado_json TEXT, criado_em INT,
                  PRIMARY KEY(game_id, motor_chave))
                """)
            c.commit()
            _ANALISES_PRONTAS.add(ANALISES_DB)
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


@contextmanager
def aberturas_db():
    """Conexão somente leitura com a base de aberturas (estática)."""
    c = sqlite3.connect(f"file:{ABERTURAS_DB}?mode=ro", uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        yield c
    finally:
        c.close()


def _inteiro(valor, padrao):
    """Converte para int; devolve o padrão se vier vazio e None se vier inválido."""
    if valor is None or valor == "":
        return padrao
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def init():
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript("""
            CREATE TABLE IF NOT EXISTS games(
              url TEXT PRIMARY KEY, user TEXT, end_time INT, time_class TEXT,
              color TEXT, result TEXT, code TEXT, rating INT, opp_rating INT, opening TEXT);
            CREATE TABLE IF NOT EXISTS months(user TEXT, month TEXT, PRIMARY KEY(user, month));
            """)
        colunas = {row[1] for row in c.execute("PRAGMA table_info(games)")}
        if "opponent" not in colunas:
            c.execute("ALTER TABLE games ADD COLUMN opponent TEXT")
        if "opponent_rating" not in colunas:
            c.execute("ALTER TABLE games ADD COLUMN opponent_rating INT")
        version = c.execute("PRAGMA user_version").fetchone()[0]
        if version < 1:
            c.execute("CREATE INDEX IF NOT EXISTS idx_games_user_end_time ON games(user, end_time)")
            c.execute(
                "CREATE INDEX IF NOT EXISTS idx_games_user_time_class_end_time "
                "ON games(user, time_class, end_time)"
            )
            c.execute("PRAGMA user_version = 1")
        if version < 2:
            c.execute("CREATE INDEX IF NOT EXISTS idx_games_user_opponent ON games(user, opponent)")
            c.execute("PRAGMA user_version = 2")


class UserNotFound(Exception):
    """O usuário não existe no chess.com."""


class ChessAPIError(Exception):
    """Resposta inválida ou incompleta do chess.com."""


def outcome(code):
    return "win" if code == "win" else "draw" if code in DRAWS else "loss"


def opening_name(pgn):
    m = re.search(r'\[ECOUrl "[^"]*/openings/([^"]+)"\]', pgn or "")
    if not m:
        return "Desconhecida"
    words = []
    for w in m.group(1).split("-"):
        if re.search(r"\d", w) or "..." in w:
            break
        words.append(w)
    name = " ".join(words) or "Desconhecida"
    f = re.match(FAMILY, name)
    return f.group(1) if f else name


def _backoff(attempt):
    return min(MAX_SLEEP, (BACKOFF_BASE**attempt) + random.uniform(0, 0.5))


def _retry_after_seconds(r):
    ra = r.headers.get("Retry-After")
    if not ra:
        return None
    try:
        return min(MAX_SLEEP, max(0, int(ra)))
    except ValueError:
        pass
    try:
        dt = parsedate_to_datetime(ra)
        if dt is None:
            return None
        delta = (dt - datetime.now(UTC)).total_seconds()
        return min(MAX_SLEEP, max(0, int(delta)))
    except (ValueError, TypeError, AttributeError, OverflowError):
        return None


def get(url, timeout=30):
    """GET com retry (máx. 4 tentativas) em 429/5xx e falhas de rede.

    Retorna a última resposta HTTP; em falha de rede após esgotar tentativas,
    levanta a última exceção. O chamador mapeia ambos para 502.
    """
    ultima_resposta = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
        except (requests.Timeout, requests.ConnectionError) as e:
            app.logger.warning(
                "rede falhou url=%s tentativa=%d erro=%s", url, attempt, type(e).__name__
            )
            if attempt == MAX_ATTEMPTS:
                raise
            time.sleep(_backoff(attempt))
            continue
        ultima_resposta = r
        if r.status_code in RETRY_STATUSES:
            app.logger.warning("http %s url=%s tentativa=%d", r.status_code, url, attempt)
            if attempt == MAX_ATTEMPTS:
                return r
            time.sleep(_retry_after_seconds(r) or _backoff(attempt))
            continue
        return r
    return ultima_resposta


def _game_valido(game, user):
    if not isinstance(game, dict):
        return False
    if not game.get("url"):
        return False
    end_time = game.get("end_time")
    if not isinstance(end_time, int):
        return False
    if not game.get("time_class"):
        return False
    white = game.get("white") or {}
    black = game.get("black") or {}
    if not white.get("username") or not black.get("username"):
        return False
    if white["username"].lower() != user and black["username"].lower() != user:
        return False  # não assume que o usuário jogou de pretas
    me = white if white["username"].lower() == user else black
    return me.get("result") is not None


def sync(user, force=False, backfill_opponents=False):
    r = get(f"https://api.chess.com/pub/player/{user}/games/archives", 20)
    if r.status_code == 404:
        raise UserNotFound("Usuário não encontrado no chess.com")
    if r.status_code >= 400:
        raise requests.RequestException(f"HTTP {r.status_code}")
    try:
        data = r.json()
    except (ValueError, requests.exceptions.JSONDecodeError):
        raise ChessAPIError("Resposta inválida do chess.com (arquivos).")
    archives = data.get("archives")
    if archives is None:
        raise ChessAPIError("Resposta do chess.com sem a chave 'archives'.")
    current = datetime.now(UTC).strftime("%Y/%m")
    added = 0
    updated = 0
    skipped = 0
    months_count = 0
    with db() as c:
        done = {x["month"] for x in c.execute("SELECT month FROM months WHERE user=?", (user,))}
    for url in archives:
        if not isinstance(url, str) or not CURRENT_MONTH_RE.match(url):
            app.logger.warning("url de arquivo ignorada: %s", url)
            continue
        month = "/".join(url.split("/")[-2:])
        if not backfill_opponents:
            if month in done:
                continue
            if month == current and not force:
                agora = time.monotonic()
                ultimo = LAST_CURRENT_SYNC.get(user)
                if ultimo is not None and (agora - ultimo) < 60:
                    continue  # mês atual já baixado recentemente (cache)
        g = get(url)  # rede fora de conexão aberta
        if g.status_code >= 400:
            raise requests.RequestException(f"HTTP {g.status_code}")
        try:
            payload = g.json()
        except (ValueError, requests.exceptions.JSONDecodeError):
            raise ChessAPIError("Resposta inválida do chess.com (mês).")
        games = payload.get("games")
        if games is None:
            raise ChessAPIError("Resposta do chess.com sem a chave 'games'.")
        with db() as c:  # conexão curta só para gravar este mês
            for game in games:
                rules = game.get("rules")
                if rules is not None and rules != "chess":
                    continue  # ignorado silenciosamente, sem contar como erro
                if not _game_valido(game, user):
                    skipped += 1
                    continue
                w, b = game["white"], game["black"]
                me, opp = (w, b) if w["username"].lower() == user else (b, w)
                color = "white" if w["username"].lower() == user else "black"
                opponent = opp["username"].lower()
                opponent_rating = opp.get("rating")
                cur = c.execute(
                    "INSERT OR IGNORE INTO games(url,user,end_time,time_class,color,result,code,rating,opp_rating,opening,opponent,opponent_rating) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        game["url"],
                        user,
                        game["end_time"],
                        game["time_class"],
                        color,
                        outcome(me["result"]),
                        me["result"],
                        me.get("rating"),
                        opp.get("rating"),
                        opening_name(game.get("pgn")),
                        opponent,
                        opponent_rating,
                    ),
                )
                if cur.rowcount == 1:
                    added += 1
                elif backfill_opponents:
                    c.execute(
                        "UPDATE games SET opponent=?, opponent_rating=?, rating=?, result=?, code=?, opening=? WHERE url=? AND user=?",
                        (
                            opponent,
                            opponent_rating,
                            me.get("rating"),
                            outcome(me["result"]),
                            me["result"],
                            opening_name(game.get("pgn")),
                            game["url"],
                            user,
                        ),
                    )
                    updated += 1
            if month != current:
                c.execute("INSERT OR IGNORE INTO months VALUES(?,?)", (user, month))
        months_count += 1
    LAST_CURRENT_SYNC[user] = time.monotonic()  # somente após sucesso
    return {"added": added, "updated": updated, "skipped": skipped, "months": months_count}


def pct(a, b):
    return round(100 * a / b, 1) if b else 0


def stats(rows):
    """Agrega vitórias/empates/derrotas de uma lista de partidas."""
    games = len(rows)
    wins = sum(r["result"] == "win" for r in rows)
    draws = sum(r["result"] == "draw" for r in rows)
    losses = games - wins - draws
    return {"games": games, "wins": wins, "draws": draws, "losses": losses, "wr": pct(wins, games)}


def _time_class_stats(rows):
    s = stats(rows)
    ratings = [r["rating"] for r in rows if r["rating"] is not None]
    if ratings:
        delta = ratings[-1] - ratings[0] if len(ratings) > 1 else 0
        rating = {"first": ratings[0], "current": ratings[-1], "delta": delta}
    else:
        rating = {"first": None, "current": None, "delta": None}
    return {"stats": s, "rating": rating}


def insights(rows, openings):
    out = []
    if not rows:
        return out
    ranked = sorted(openings, key=lambda o: -o["n"])
    top = ranked[0]
    out.append(
        f"Sua abertura mais jogada é {top['name']} ({top['n']} partidas, {top['wr']}% de vitórias)."
    )
    solid = [o for o in openings if o["n"] >= 5]
    if len(solid) >= 2:
        worst = min(solid, key=lambda o: o["wr"])
        best = max(solid, key=lambda o: o["wr"])
        out.append(
            f"Melhor desempenho: {best['name']}, com {best['wr']}% em {best['n']} partidas. Vale jogá-la mais."
        )
        if worst["wr"] < 45:
            out.append(
                f"Ponto fraco: {worst['name']}, só {worst['wr']}% em {worst['n']} partidas. "
                "Revise as primeiras jogadas dessas partidas e estude as linhas principais."
            )
    for color, label in (("white", "brancas"), ("black", "pretas")):
        sub = [r for r in rows if r["color"] == color]
        out.append(
            f"Com as {label}: {pct(sum(r['result'] == 'win' for r in sub), len(sub))}% de vitórias em {len(sub)} partidas."
        )
    losses = [r for r in rows if r["result"] == "loss"]
    timeouts = sum(r["code"] == "timeout" for r in losses)
    if len(losses) >= 10 and timeouts / len(losses) > 0.25:
        out.append(
            f"{pct(timeouts, len(losses))}% das derrotas foram por tempo. "
            "Treinar velocidade nas aberturas ou escolher um ritmo mais longo pode ajudar."
        )
    return out


def usuario_invalido(user):
    """Retorna a resposta de erro (400) quando o usuário é inválido, ou None."""
    if not user:
        return jsonify(error="Informe o usuário."), 400
    if not USER_RE.match(user):
        return jsonify(error="Usuário inválido. Use letras, números, _ ou - (máx. 50)."), 400
    return None


@app.get("/")
def index():
    for folder in (os.path.join(BASE, "static"), BASE):
        if os.path.exists(os.path.join(folder, "index.html")):
            return send_from_directory(folder, "index.html")
    return "index.html não encontrado: coloque-o na pasta static, ao lado do app.py.", 404


@app.get("/review/")
def review_home():
    """Página de review sem id: pede a URL ou o id da partida."""
    return index()


@app.get("/review/<game_id>")
def review_page(game_id):
    """Mesma página de `/`, aberta só para rever uma partida.

    O id vem da URL do chess.com (.../game/live/12345678) e precisa ser
    numérico; a página decide sozinha o que fazer quando ele não existe no
    histórico do jogador.
    """
    if not ANALISE_ID_RE.match(game_id):
        return jsonify(error="Id de partida inválido. Use só números."), 400
    return index()


@app.get("/analysis/<game_id>")
def analysis_page(game_id):
    """Endereço antigo da análise: redireciona em definitivo para /review/<id>.

    Links já compartilhados continuam funcionando, e o 301 faz o navegador
    guardar o endereço novo.
    """
    if not ANALISE_ID_RE.match(game_id):
        return jsonify(error="Id de partida inválido. Use só números."), 400
    return redirect("/review/" + game_id, code=301)


@app.get("/api/opponents")
def api_opponents():
    user = request.args.get("user", "").strip().lower()
    invalido = usuario_invalido(user)
    if invalido:
        return invalido
    with db() as c:
        rows = c.execute(
            "SELECT opponent AS name, count(*) AS games FROM games WHERE user=? AND opponent IS NOT NULL "
            "GROUP BY opponent ORDER BY games DESC, name ASC",
            (user,),
        ).fetchall()
    return jsonify(
        opponents=[{"name": r["name"], "games": r["games"]} for r in rows], total=len(rows)
    )


@app.get("/api/sync")
def api_sync():
    user = request.args.get("user", "").strip().lower()
    invalido = usuario_invalido(user)
    if invalido:
        return invalido
    force = request.args.get("force", "0") == "1"
    backfill = request.args.get("backfill", "0") == "1"
    try:
        return jsonify(sync(user, force=force, backfill_opponents=backfill))
    except UserNotFound:
        return jsonify(error="Usuário não encontrado no chess.com."), 404
    except ChessAPIError:
        return jsonify(error="Resposta inválida do chess.com."), 502
    except requests.exceptions.JSONDecodeError:
        return jsonify(error="Resposta inválida do chess.com."), 502
    except requests.RequestException:
        return jsonify(error="Falha ao falar com o chess.com. Tente novamente."), 502


@app.get("/api/data")
def api_data():
    user = request.args.get("user", "").strip().lower()
    invalido = usuario_invalido(user)
    if invalido:
        return invalido
    opponent = request.args.get("opponent")
    if opponent:
        opponent = opponent.strip().lower()
        if not opponent:
            return jsonify(error="Informe o oponente."), 400
        if not USER_RE.match(opponent):
            return jsonify(error="Oponente inválido. Use letras, números, _ ou - (máx. 50)."), 400
    days_raw = request.args.get("days", "30")
    try:
        days = int(days_raw)
    except (TypeError, ValueError):
        return jsonify(error="days deve ser um inteiro entre 0 e 3650."), 400
    if days < 0 or days > 3650:
        return jsonify(error="days deve ser um inteiro entre 0 e 3650."), 400
    tc = request.args.get("time_class", "all")
    if tc not in TIME_CLASSES:
        return jsonify(error="time_class inválido. Use all, rapid, blitz, bullet ou daily."), 400
    offset_raw = request.args.get("offset_days", "0")
    try:
        offset_days = int(offset_raw)
    except (TypeError, ValueError):
        return jsonify(error="offset_days deve ser um inteiro entre 0 e 3650."), 400
    if offset_days < 0 or offset_days > 3650:
        return jsonify(error="offset_days deve ser um inteiro entre 0 e 3650."), 400
    q, p = "SELECT * FROM games WHERE user=?", [user]
    if days > 0:
        agora = int(time.time())
        q += " AND end_time>=? AND end_time<?"
        p.extend([agora - (days + offset_days) * 86400, agora - offset_days * 86400])
    if tc != "all":
        q += " AND time_class=?"
        p.append(tc)
    if opponent:
        q += " AND opponent=?"
        p.append(opponent)
    with db() as c:
        rows = c.execute(q + " ORDER BY end_time", p).fetchall()

    series = defaultdict(dict)
    for r in rows:
        day = datetime.fromtimestamp(r["end_time"], UTC).strftime("%Y-%m-%d")
        series[r["time_class"]][day] = r["rating"]
    series = {k: [{"x": d, "y": v} for d, v in sorted(m.items())] for k, m in series.items()}

    agg = defaultdict(lambda: {"n": 0, "w": 0, "d": 0, "l": 0, "wn": 0, "ww": 0, "bn": 0, "bw": 0})
    for r in rows:
        a = agg[r["opening"]]
        a["n"] += 1
        a[{"win": "w", "draw": "d", "loss": "l"}[r["result"]]] += 1
        k = "w" if r["color"] == "white" else "b"
        a[k + "n"] += 1
        a[k + "w"] += r["result"] == "win"
    openings = [
        {
            "name": n,
            "n": a["n"],
            "wr": pct(a["w"], a["n"]),
            "draws": a["d"],
            "losses": a["l"],
            "white_n": a["wn"],
            "white_wr": pct(a["ww"], a["wn"]),
            "black_n": a["bn"],
            "black_wr": pct(a["bw"], a["bn"]),
        }
        for n, a in agg.items()
    ]
    totais = stats(rows)

    by_color = {
        "white": stats([r for r in rows if r["color"] == "white"]),
        "black": stats([r for r in rows if r["color"] == "black"]),
    }

    tc_rows = defaultdict(list)
    for r in rows:
        tc_rows[r["time_class"]].append(r)
    by_time_class = {}
    for tc in TIME_CLASSES:
        by_time_class[tc] = _time_class_stats(tc_rows.get(tc, []))
    for tc, rs in tc_rows.items():
        if tc not in by_time_class:
            by_time_class[tc] = _time_class_stats(rs)

    total_derrotas = totais["losses"]
    contagem_codigo = defaultdict(int)
    for r in rows:
        if r["result"] != "loss":
            continue
        codigo = r["code"]
        if codigo in TERMINATION_LABELS:
            contagem_codigo[codigo] += 1
        else:
            contagem_codigo["other"] += 1
    losses_by_code = [
        {
            "code": codigo,
            "label": termination_label(codigo),
            "n": n,
            "pct": round(100 * n / total_derrotas, 1) if total_derrotas else 0,
        }
        for codigo, n in contagem_codigo.items()
    ]
    losses_by_code.sort(key=lambda x: (-x["n"], x["label"]))

    tc_losses = defaultdict(int)
    for r in rows:
        if r["result"] != "loss":
            continue
        tc_losses[r["time_class"]] += 1
    losses_by_time_class = {}
    for tc in TIME_CLASSES:
        n = tc_losses.get(tc, 0)
        losses_by_time_class[tc] = {
            "n": n,
            "pct": round(100 * n / total_derrotas, 1) if total_derrotas else 0,
        }
    for tc, n in tc_losses.items():
        if tc not in losses_by_time_class:
            losses_by_time_class[tc] = {
                "n": n,
                "pct": round(100 * n / total_derrotas, 1) if total_derrotas else 0,
            }

    families = defaultdict(lambda: {"n": 0, "w": 0, "d": 0, "l": 0, "variants": set()})
    for r in rows:
        fam = get_family(r["opening"])
        f = families[fam]
        f["n"] += 1
        f[{"win": "w", "draw": "d", "loss": "l"}[r["result"]]] += 1
        if r["opening"] != fam:
            f["variants"].add(r["opening"])
    opening_families = sorted(
        [
            {
                "family": fam,
                "n": f["n"],
                "wr": pct(f["w"], f["n"]),
                "wins": f["w"],
                "draws": f["d"],
                "losses": f["l"],
                "variants": sorted(f["variants"]),
            }
            for fam, f in families.items()
        ],
        key=lambda o: -o["n"],
    )[:10]

    hour_buckets = defaultdict(lambda: {"n": 0, "w": 0})
    for r in rows:
        h = datetime.fromtimestamp(r["end_time"], UTC).hour
        hour_buckets[h]["n"] += 1
        hour_buckets[h]["w"] += r["result"] == "win"
    hour_stats = [
        {"hour": h, "games": b["n"], "wr": pct(b["w"], b["n"])}
        for h, b in sorted(hour_buckets.items())
    ]

    day_activity = defaultdict(lambda: {"n": 0, "w": 0})
    for r in rows:
        day = datetime.fromtimestamp(r["end_time"], UTC).strftime("%Y-%m-%d")
        day_activity[day]["n"] += 1
        day_activity[day]["w"] += r["result"] == "win"
    heatmap = [
        {"date": d, "games": v["n"], "wr": pct(v["w"], v["n"])}
        for d, v in sorted(day_activity.items())
    ]

    dow_buckets = defaultdict(lambda: {"n": 0, "w": 0})
    for r in rows:
        wd = datetime.fromtimestamp(r["end_time"], UTC).weekday()
        dow_buckets[wd]["n"] += 1
        dow_buckets[wd]["w"] += r["result"] == "win"
    dow_names = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
    dow_stats = [
        {"day": dow_names[d], "games": dow_buckets[d]["n"], "wr": pct(dow_buckets[d]["w"], dow_buckets[d]["n"])}
        for d in range(7)
    ]

    current_streak_type, current_streak_n = None, 0
    best_win_streak, best_loss_streak = 0, 0
    for r in rows:
        if r["result"] == current_streak_type:
            current_streak_n += 1
        else:
            current_streak_type = r["result"]
            current_streak_n = 1
        if current_streak_type == "win":
            best_win_streak = max(best_win_streak, current_streak_n)
        elif current_streak_type == "loss":
            best_loss_streak = max(best_loss_streak, current_streak_n)
    streaks = {
        "current": {"type": current_streak_type, "n": current_streak_n},
        "best_win": best_win_streak,
        "best_loss": best_loss_streak,
    }

    return jsonify(
        summary={
            "games": totais["games"],
            "wins": totais["wins"],
            "draws": totais["draws"],
            "losses": totais["losses"],
            "wr": totais["wr"],
            "by_color": by_color,
            "by_time_class": by_time_class,
            "losses_by_code": losses_by_code,
            "losses_by_time_class": losses_by_time_class,
        },
        games=[{
            "date": r["end_time"], "time_class": r["time_class"], "color": r["color"],
            "result": r["result"], "code": r["code"], "rating": r["rating"],
            "opponent": r["opponent"], "opening": r["opening"],
            "url": r["url"],
        } for r in rows],
        series=series,
        openings=sorted(openings, key=lambda o: -o["n"]),
        opening_families=opening_families,
        hour_stats=hour_stats,
        heatmap=heatmap,
        dow_stats=dow_stats,
        streaks=streaks,
        insights=insights(rows, openings),
    )


_FEN_CACHE = {}


def fen_da_linha(sans):
    """FEN depois dos lances em SAN. None se a linha for ilegal ou sem biblioteca."""
    if not chess or not sans:
        return None
    chave = " ".join(sans)
    if chave in _FEN_CACHE:
        return _FEN_CACHE[chave]
    board = chess.Board()
    try:
        for san in sans:
            board.push_san(san)
        fen = board.fen()
    except ValueError:
        # Linha mal cadastrada: vale como "sem FEN", não como erro da requisição.
        fen = None
    _FEN_CACHE[chave] = fen
    return fen


def linha_da_variante(nome):
    """Lista de lances em SAN da linha principal da variante, ou None."""
    linha = OPENING_LINES.get(nome)
    return linha.split() if linha else None


def variantes_da_familia(family):
    """Nomes de variante que pertencem à família, inclusive a própria família."""
    nomes = {k for k, v in VARIANT_TO_FAMILY.items() if v == family}
    nomes |= {n for n in OPENING_LINES if get_family(n) == family}
    nomes.add(family)
    return sorted(nomes)


def contagem_por_variante(user, nomes):
    """{variante: {n, w, d, l}} das partidas do usuário nessas variantes."""
    saida = defaultdict(lambda: {"n": 0, "w": 0, "d": 0, "l": 0})
    if not nomes:
        return saida
    placeholders = ",".join("?" * len(nomes))
    with db() as c:
        rows = c.execute(
            f"SELECT opening, result, COUNT(*) AS n FROM games "
            f"WHERE user=? AND opening IN ({placeholders}) GROUP BY opening, result",
            [user] + list(nomes),
        ).fetchall()
    for r in rows:
        v = saida[r["opening"]]
        v["n"] += r["n"]
        v[{"win": "w", "draw": "d", "loss": "l"}[r["result"]]] += r["n"]
    return saida


@app.get("/api/opening-tree")
def api_opening_tree():
    """Filhos de um nó da árvore de aberturas, a partir do livro de linhas.

    `path` é a sequência de lances em SAN já percorrida (separada por espaços).
    Cada filho traz o lance, quantas partidas do usuário passam por ele, o win
    rate e o FEN da posição. Caminho sem continuação devolve lista vazia.
    """
    # Sem usuário a árvore ainda vale: vem o livro de linhas com n = 0.
    user = request.args.get("user", "").strip().lower()
    if user and not USER_RE.match(user):
        return jsonify(error="Usuário inválido. Use letras, números, _ ou - (máx. 50)."), 400
    family = request.args.get("family", "").strip()
    if not family:
        return jsonify(error="Informe a família de abertura."), 400
    if family not in OPENING_FAMILIES:
        return jsonify(error="Família de abertura desconhecida."), 404
    path = request.args.get("path", "").split()
    if len(path) > MAX_PATH_PLIES:
        return jsonify(error=f"Caminho longo demais (máx. {MAX_PATH_PLIES} lances)."), 400
    if any(not SAN_RE.match(san) for san in path):
        return jsonify(error="Caminho inválido: use lances em notação SAN."), 400

    nomes = variantes_da_familia(family)
    contagem = contagem_por_variante(user, nomes) if user else {}
    filhos = {}
    for nome in nomes:
        sans = linha_da_variante(nome)
        if not sans or len(sans) <= len(path) or sans[: len(path)] != path:
            continue
        san = sans[len(path)]
        f = filhos.setdefault(san, {"n": 0, "w": 0, "d": 0, "l": 0, "variants": []})
        c = contagem.get(nome)
        if c:
            f["n"] += c["n"]
            f["w"] += c["w"]
            f["d"] += c["d"]
            f["l"] += c["l"]
        f["variants"].append(nome)
    saida = [
        {
            "san": san,
            "n": f["n"],
            "wr": pct(f["w"], f["n"]),
            "wins": f["w"],
            "draws": f["d"],
            "losses": f["l"],
            "fen": fen_da_linha(path + [san]),
            "line": path + [san],
            "variants": sorted(f["variants"]),
        }
        for san, f in filhos.items()
    ]
    saida.sort(key=lambda x: (-x["n"], x["san"]))
    return jsonify(family=family, path=path, children=saida)


@app.get("/api/opening-family")
def api_opening_family():
    user = request.args.get("user", "").strip().lower()
    invalido = usuario_invalido(user)
    if invalido:
        return invalido
    family = request.args.get("family", "").strip()
    if not family:
        return jsonify(error="Informe a família de abertura."), 400
    variant_names = [k for k, v in VARIANT_TO_FAMILY.items() if v == family]
    if not variant_names:
        variant_names = [family]
    placeholders = ",".join("?" * len(variant_names))
    with db() as c:
        rows = c.execute(
            f"SELECT * FROM games WHERE user=? AND opening IN ({placeholders}) ORDER BY end_time",
            [user] + variant_names,
        ).fetchall()
    variants = defaultdict(lambda: {"n": 0, "w": 0, "d": 0, "l": 0})
    for r in rows:
        v = variants[r["opening"]]
        v["n"] += 1
        v[{"win": "w", "draw": "d", "loss": "l"}[r["result"]]] += 1
    variant_list = sorted(
        [
            {
                "name": name,
                "n": v["n"],
                "wr": pct(v["w"], v["n"]),
                "wins": v["w"],
                "draws": v["d"],
                "losses": v["l"],
                "study": _study_links(name),
                # Linha principal cadastrada e posição ao fim dela: alimentam o
                # botão Train. Variante sem linha vem com os dois em null.
                "line": linha_da_variante(name),
                "fen": fen_da_linha(linha_da_variante(name)),
            }
            for name, v in variants.items()
        ],
        key=lambda x: -x["n"],
    )
    total = stats(rows)
    return jsonify(family=family, variants=variant_list, stats=total)


PUZZLE_SORTEIO_LOTE = 500      # candidatos por rodada de sorteio
PUZZLE_SORTEIO_RODADAS = 12    # rodadas antes de desistir do sorteio por rowid


def _sortear_puzzles(c, rating_min, rating_max, theme, limit):
    """Sorteia puzzles sem ORDER BY RANDOM().

    Com a base inteira do Lichess (6,2 milhões de linhas) o ORDER BY RANDOM()
    passava de 9 s porque ordena a faixa inteira. Aqui o sorteio é feito em
    rowids aleatórios (busca direta na árvore) e o filtro é aplicado neles.
    """
    filtro = "rating BETWEEN ? AND ?"
    extra = [rating_min, rating_max]
    if theme:
        # Tema casado como palavra inteira na lista separada por espaços.
        filtro += " AND (' ' || themes || ' ') LIKE ?"
        extra.append(f"% {theme} %")
    colunas = "SELECT id, fen, moves, rating, themes, opening FROM puzzles"

    maior = c.execute("SELECT MAX(rowid) FROM puzzles").fetchone()[0] or 0
    achados, vistos = [], set()
    if maior:
        for _ in range(PUZZLE_SORTEIO_RODADAS):
            sorteio = [random.randint(1, maior) for _ in range(PUZZLE_SORTEIO_LOTE)]
            marcas = ",".join("?" * len(sorteio))
            sql = f"{colunas} WHERE rowid IN ({marcas}) AND {filtro}"
            for r in c.execute(sql, sorteio + extra):
                if r["id"] in vistos:
                    continue
                vistos.add(r["id"])
                achados.append(dict(r))
                if len(achados) >= limit:
                    return achados
            if len(achados) >= limit:
                return achados
    if achados:
        return achados
    # Filtro muito raro: varredura pelo índice de rating, que para no limite.
    rows = c.execute(f"{colunas} WHERE {filtro} LIMIT ?", extra + [limit]).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/puzzles")
def api_puzzles():
    """Puzzles sorteados da base do Lichess (CC0) importada por scripts/importar_puzzles.py."""
    rating_min = _inteiro(request.args.get("rating_min"), PUZZLE_RATING_MIN)
    rating_max = _inteiro(request.args.get("rating_max"), PUZZLE_RATING_MAX)
    limit = _inteiro(request.args.get("limit"), 1)
    if rating_min is None or rating_max is None:
        return jsonify(error="Ratings devem ser números inteiros."), 400
    if rating_min > rating_max:
        return jsonify(error="rating_min não pode ser maior que rating_max."), 400
    if limit is None or limit < 1 or limit > 20:
        return jsonify(error="limit deve estar entre 1 e 20."), 400
    theme = request.args.get("theme", "").strip()
    if theme and theme not in PUZZLE_THEMES:
        return jsonify(error="Tema desconhecido."), 400
    if not os.path.exists(PUZZLES_DB):
        return jsonify(error="Base de puzzles não encontrada. Rode scripts/importar_puzzles.py."), 503

    with puzzles_db() as c:
        achados = _sortear_puzzles(c, rating_min, rating_max, theme, limit)
    return jsonify(puzzles=achados, count=len(achados))


def _study_links(opening_name_str):
    slug = opening_name_str.replace(" ", "-")
    slug_plus = opening_name_str.replace(" ", "+")
    slug_underscore = opening_name_str.replace(" ", "_")
    return {
        "youtube": f"https://www.youtube.com/results?search_query=chess+{slug_plus}+tutorial",
        "lichess": f"https://lichess.org/opening/{slug_underscore}",
        "chesscom": f"https://www.chess.com/openings/{slug}",
        "wikipedia": f"https://en.wikipedia.org/wiki/{slug_underscore}_(chess)",
    }


@app.get("/api/player-profile")
def api_player_profile():
    user = request.args.get("user", "").strip().lower()
    invalido = usuario_invalido(user)
    if invalido:
        return invalido
    try:
        r = get(f"https://api.chess.com/pub/player/{user}", 15)
    except (requests.Timeout, requests.ConnectionError):
        return jsonify(error="Falha ao falar com o chess.com."), 502
    if r.status_code == 404:
        return jsonify(error="Usuário não encontrado no chess.com."), 404
    if r.status_code >= 400:
        return jsonify(error=f"chess.com retornou HTTP {r.status_code}."), 502
    try:
        data = r.json()
    except (ValueError, requests.exceptions.JSONDecodeError):
        return jsonify(error="Resposta inválida do chess.com."), 502
    return jsonify(
        username=data.get("username", user),
        avatar=data.get("avatar"),
        name=data.get("name"),
        title=data.get("title"),
        country=data.get("country"),
        joined=data.get("joined"),
        last_online=data.get("last_online"),
        followers=data.get("followers", 0),
        status=data.get("status"),
    )


@app.get("/api/player-stats")
def api_player_stats():
    user = request.args.get("user", "").strip().lower()
    invalido = usuario_invalido(user)
    if invalido:
        return invalido
    try:
        r = get(f"https://api.chess.com/pub/player/{user}/stats", 15)
    except (requests.Timeout, requests.ConnectionError):
        return jsonify(error="Falha ao falar com o chess.com."), 502
    if r.status_code == 404:
        return jsonify(error="Usuário não encontrado no chess.com."), 404
    if r.status_code >= 400:
        return jsonify(error=f"chess.com retornou HTTP {r.status_code}."), 502
    try:
        data = r.json()
    except (ValueError, requests.exceptions.JSONDecodeError):
        return jsonify(error="Resposta inválida do chess.com."), 502

    TC_KEYS = ["chess_rapid", "chess_blitz", "chess_bullet", "chess_daily"]
    TC_LABELS = {
        "chess_rapid": "Rápidas", "chess_blitz": "Blitz",
        "chess_bullet": "Bullet", "chess_daily": "Diárias",
    }
    modalities = []
    for key in TC_KEYS:
        tc_data = data.get(key)
        if not tc_data:
            continue
        last = tc_data.get("last", {})
        best = tc_data.get("best", {})
        record = tc_data.get("record", {})
        modalities.append({
            "key": key.replace("chess_", ""),
            "label": TC_LABELS[key],
            "current_rating": last.get("rating"),
            "best_rating": best.get("rating"),
            "best_game": best.get("game"),
            "wins": record.get("win", 0),
            "losses": record.get("loss", 0),
            "draws": record.get("draw", 0),
        })

    tactics = data.get("tactics", {})
    puzzle_rush = data.get("puzzle_rush", {})
    best_pr = puzzle_rush.get("best", {})

    with db() as c:
        best_wins_rows = c.execute(
            "SELECT opponent, opponent_rating, time_class, end_time, url "
            "FROM games WHERE user=? AND result='win' AND opponent_rating IS NOT NULL "
            "ORDER BY opponent_rating DESC LIMIT 10",
            (user,),
        ).fetchall()
    best_wins = [
        {
            "opponent": row["opponent"],
            "rating": row["opponent_rating"],
            "time_class": row["time_class"],
            "date": row["end_time"],
            "url": row["url"],
        }
        for row in best_wins_rows
    ]

    return jsonify(
        modalities=modalities,
        tactics={
            "highest": tactics.get("highest", {}).get("rating"),
            "lowest": tactics.get("lowest", {}).get("rating"),
        },
        puzzle_rush={
            "best_score": best_pr.get("score"),
            "best_attempts": best_pr.get("total_attempts"),
        },
        best_wins=best_wins,
    )


#: Caracteres aceitos numa URL/ID de partida vindos do cliente.
JOGO_RE = re.compile(r"^[A-Za-z0-9\-/:._]{1,200}$")
#: Último segmento de uma URL do chess.com (id numérico) ou um UUID.
JOGO_ID_RE = re.compile(r"^[0-9]{3,20}$|^[0-9a-fA-F-]{20,40}$")
#: Cache em memória dos arquivos mensais: (user, ano, mes) -> (timestamp, lista).
_ARQUIVO_CACHE = {}
ARQUIVO_TTL = 600
ARQUIVOS_FALLBACK = 3


def _arquivo_mes(user, ano, mes):
    """Devolve a lista de partidas do mês, usando cache em memória (TTL curto)."""
    chave = (user, ano, mes)
    agora = time.time()
    em_cache = _ARQUIVO_CACHE.get(chave)
    if em_cache and agora - em_cache[0] < ARQUIVO_TTL:
        return em_cache[1]
    r = get(
        f"https://api.chess.com/pub/player/{user}/games/{ano:04d}/{mes:02d}",
        timeout=30,
    )
    if r is None or r.status_code == 404:
        jogos = []
    elif r.status_code != 200:
        raise ChessAPIError(f"http {r.status_code}")
    else:
        dados = r.json()
        jogos = dados.get("games") or []
        if not isinstance(jogos, list):
            jogos = []
    _ARQUIVO_CACHE[chave] = (agora, jogos)
    return jogos


def _casa_com(game, alvo_url, alvo_id):
    """Diz se a partida do arquivo mensal corresponde à URL ou ao ID pedido."""
    if not isinstance(game, dict):
        return False
    url = (game.get("url") or "").rstrip("/")
    if alvo_url and url == alvo_url:
        return True
    if alvo_id:
        if (game.get("uuid") or "").lower() == alvo_id.lower():
            return True
        if url and url.rsplit("/", 1)[-1] == alvo_id:
            return True
    return False


@app.get("/api/game-pgn")
def api_game_pgn():
    """Devolve o PGN de uma partida, procurando-a no arquivo mensal do jogador."""
    user = request.args.get("user", "").strip().lower()
    invalido = usuario_invalido(user)
    if invalido:
        return invalido

    bruto = (request.args.get("url") or request.args.get("game") or "").strip()
    if not bruto:
        return jsonify(error="Informe a url ou o id da partida."), 400
    if not JOGO_RE.match(bruto):
        return jsonify(error="Partida inválida. Informe uma URL ou id do chess.com."), 400

    alvo_url = ""
    alvo_id = ""
    if bruto.lower().startswith(("http://", "https://")):
        if "chess.com/" not in bruto.lower():
            return jsonify(error="Informe uma URL de partida do chess.com."), 400
        alvo_url = bruto.rstrip("/")
        alvo_id = alvo_url.rsplit("/", 1)[-1]
        if not JOGO_ID_RE.match(alvo_id):
            alvo_id = ""
    else:
        alvo_id = bruto.strip("/").rsplit("/", 1)[-1]
        if not JOGO_ID_RE.match(alvo_id):
            return jsonify(error="Partida inválida. Informe uma URL ou id do chess.com."), 400

    meses = []
    with db() as c:
        if alvo_url:
            linha = c.execute(
                "SELECT end_time FROM games WHERE user=? AND url=?", (user, alvo_url)
            ).fetchone()
        else:
            linha = c.execute(
                "SELECT end_time FROM games WHERE user=? AND url LIKE ?",
                (user, f"%/{alvo_id}"),
            ).fetchone()
    if linha and linha["end_time"]:
        dt = datetime.fromtimestamp(linha["end_time"], UTC)
        meses.append((dt.year, dt.month))

    try:
        if not meses:
            r = get(f"https://api.chess.com/pub/player/{user}/games/archives", timeout=30)
            if r is None or r.status_code == 404:
                return jsonify(error="Usuário não encontrado no chess.com."), 404
            if r.status_code != 200:
                return jsonify(error="Falha ao falar com o chess.com. Tente novamente."), 502
            for link in (r.json().get("archives") or [])[-ARQUIVOS_FALLBACK:][::-1]:
                partes = str(link).rstrip("/").split("/")
                if len(partes) >= 2 and partes[-1].isdigit() and partes[-2].isdigit():
                    meses.append((int(partes[-2]), int(partes[-1])))

        for ano, mes in meses:
            for game in _arquivo_mes(user, ano, mes):
                if _casa_com(game, alvo_url, alvo_id):
                    pgn = game.get("pgn")
                    if not pgn:
                        return jsonify(error="Esta partida não tem PGN disponível."), 404
                    return jsonify(pgn=pgn, url=(game.get("url") or alvo_url))
    except ChessAPIError:
        return jsonify(error="Resposta inválida do chess.com."), 502
    except requests.exceptions.JSONDecodeError:
        return jsonify(error="Resposta inválida do chess.com."), 502
    except requests.RequestException:
        return jsonify(error="Falha ao falar com o chess.com. Tente novamente."), 502

    return jsonify(error="Partida não encontrada no histórico deste usuário."), 404


#: Chave FEN do book: peças, lado a jogar e roques (igual a anBookChave() no front).
def _chave_fen(fen):
    return " ".join(str(fen or "").split(" ")[:3])


def motor_chave(depth, tempo, threads, build=None):
    """Identidade da configuração do motor.

    Sem isto, uma análise feita em profundidade 12 voltaria como se fosse de 18.
    Entram a profundidade, o tempo por lance, as threads e o build do WASM.
    """
    try:
        d = int(depth or 0)
        t = float(tempo or 0)
        th = int(threads or 1)
    except (TypeError, ValueError, OverflowError):
        return None
    if d < 0 or d > 60 or t < 0 or t > 3600 or th < 1 or th > 64:
        return None
    return f"{build or MOTOR_BUILD}|d{d}|t{t:g}|th{th}"


def _chave_do_pedido(args):
    """Monta a motor_chave a partir da query string (build fixo no servidor)."""
    return motor_chave(
        args.get("depth"), args.get("tempo"), args.get("threads", 1), MOTOR_BUILD
    )


@app.get("/api/analise-cache/<game_id>")
def api_analise_cache_ler(game_id):
    """Análise já guardada para esta partida e esta configuração de motor, ou 404."""
    if not JOGO_ID_RE.match(game_id):
        return jsonify(error="Partida inválida."), 400
    chave = _chave_do_pedido(request.args)
    if not chave:
        return jsonify(error="Configuração de motor inválida."), 400
    if not os.path.exists(ANALISES_DB):
        return jsonify(error="Sem análise guardada."), 404
    with analises_db() as c:
        linha = c.execute(
            "SELECT resultado_json, criado_em FROM analise WHERE game_id=? AND motor_chave=?",
            (game_id, chave),
        ).fetchone()
    if not linha:
        return jsonify(error="Sem análise guardada."), 404
    try:
        resultado = json.loads(linha["resultado_json"])
    except ValueError:
        return jsonify(error="Sem análise guardada."), 404
    return jsonify(
        game_id=game_id, motor_chave=chave, criado_em=linha["criado_em"], resultado=resultado
    )


@app.post("/api/analise-cache/<game_id>")
def api_analise_cache_gravar(game_id):
    """Guarda uma análise completa. Análise parcial (cps com buraco) é recusada."""
    if not JOGO_ID_RE.match(game_id):
        return jsonify(error="Partida inválida."), 400
    corpo = request.get_json(silent=True)
    if not isinstance(corpo, dict):
        return jsonify(error="Corpo deve ser um objeto JSON."), 400
    chave = motor_chave(
        corpo.get("depth"), corpo.get("tempo"), corpo.get("threads", 1), MOTOR_BUILD
    )
    if not chave:
        return jsonify(error="Configuração de motor inválida."), 400
    resultado = corpo.get("resultado")
    if not isinstance(resultado, dict):
        return jsonify(error="Resultado ausente."), 400
    cps = resultado.get("cps")
    if not isinstance(cps, list) or len(cps) < 2:
        return jsonify(error="Resultado sem avaliações."), 400
    if any(not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) for v in cps):
        return jsonify(error="Análise parcial não entra no cache."), 400
    texto = json.dumps(resultado, separators=(",", ":"))
    if len(texto.encode("utf-8")) > ANALISE_MAX_BYTES:
        return jsonify(error="Resultado grande demais."), 413
    with analises_db() as c:
        c.execute(
            "INSERT OR REPLACE INTO analise(game_id, motor_chave, resultado_json, criado_em) "
            "VALUES(?,?,?,?)",
            (game_id, chave, texto, int(time.time())),
        )
    return jsonify(ok=True, game_id=game_id, motor_chave=chave, posicoes=len(cps))


@app.post("/api/book")
def api_book():
    """Marca quais lances da partida são teoria, pela base de aberturas do Lichess.

    Recebe as FENs da partida (uma por posição) e os lances em UCI; devolve os
    índices dos lances que estão na base e o nome da abertura mais profunda
    reconhecida. O cliente manda tudo de uma vez: uma chamada por partida.
    """
    corpo = request.get_json(silent=True)
    if not isinstance(corpo, dict):
        return jsonify(error="Corpo deve ser um objeto JSON."), 400
    fens = corpo.get("fens")
    ucis = corpo.get("ucis")
    if not isinstance(fens, list) or not isinstance(ucis, list):
        return jsonify(error="Informe fens e ucis."), 400
    if not ucis or len(fens) < len(ucis) or len(ucis) > BOOK_MAX_POSICOES:
        return jsonify(error="Lista de posições inválida."), 400
    if any(not isinstance(f, str) or len(f) > 120 for f in fens):
        return jsonify(error="FEN inválida."), 400
    if any(not isinstance(u, str) or len(u) > 6 for u in ucis):
        return jsonify(error="Lance inválido."), 400
    if not os.path.exists(ABERTURAS_DB):
        return jsonify(error="Base de aberturas não encontrada. Rode scripts/importar_aberturas.py."), 503

    book = []
    abertura = None
    with aberturas_db() as c:
        for i, uci in enumerate(ucis):
            chave = _chave_fen(fens[i])
            achou = c.execute(
                "SELECT 1 FROM book WHERE chave=? AND uci=?", (chave, uci)
            ).fetchone()
            if not achou:
                continue
            book.append(i)
            if i + 1 < len(fens):
                nome = c.execute(
                    "SELECT eco, nome FROM abertura WHERE chave=?", (_chave_fen(fens[i + 1]),)
                ).fetchone()
                if nome:
                    abertura = {"eco": nome["eco"], "nome": nome["nome"], "ply": i + 1}
    return jsonify(book=book, abertura=abertura)


#: Perfis públicos do chess.com em memória: user -> (timestamp, dict|None).
_PERFIL_CACHE = {}
PERFIL_TTL = 3600


def _perfil_publico(user):
    """País e título do jogador, ou None. Nunca levanta: perfil é dado extra."""
    user = str(user or "").strip().lower()
    if not user or not USER_RE.match(user):
        return None
    agora = time.time()
    em_cache = _PERFIL_CACHE.get(user)
    if em_cache and agora - em_cache[0] < PERFIL_TTL:
        return em_cache[1]
    dados = None
    try:
        r = get(f"https://api.chess.com/pub/player/{user}", 15)
        if r is not None and r.status_code == 200:
            j = r.json()
            pais = ""
            m = re.search(r"/country/([A-Za-z]{2})$", str(j.get("country") or ""))
            if m:
                pais = m.group(1).upper()
            dados = {
                "username": j.get("username") or user,
                "title": j.get("title"),
                "avatar": j.get("avatar"),
                "country": j.get("country"),
                "pais": pais or None,
            }
    except (requests.RequestException, ValueError):
        dados = None
    _PERFIL_CACHE[user] = (agora, dados)
    return dados


@app.get("/api/analysis-meta/<game_id>")
def api_analysis_meta(game_id):
    """Nome, Elo e país de cada lado da partida, para o cabeçalho do tabuleiro.

    O Elo sai do histórico já sincronizado (chess.db, somente leitura) quando a
    partida está lá; o país vem do perfil público do chess.com. Campo que não dá
    para preencher volta como null — partida antiga não vira erro.
    """
    if not JOGO_ID_RE.match(game_id):
        return jsonify(error="Partida inválida."), 400
    brancas = {"username": None, "elo": None, "pais": None, "country": None, "title": None, "avatar": None}
    pretas = dict(brancas)
    nomes = {}
    with db() as c:
        linha = c.execute(
            "SELECT user, color, rating, opp_rating, opponent FROM games "
            "WHERE url LIKE ? ORDER BY end_time DESC LIMIT 1",
            (f"%/{game_id}",),
        ).fetchone()
    if linha:
        eu = {"username": linha["user"], "elo": linha["rating"]}
        ele = {"username": linha["opponent"], "elo": linha["opp_rating"]}
        nomes = {"w": eu, "b": ele} if linha["color"] == "white" else {"w": ele, "b": eu}
    # Nomes vindos do cliente (cabeçalho do PGN) completam o que o banco não tem.
    for lado, arg in (("w", "white"), ("b", "black")):
        pedido = (request.args.get(arg) or "").strip().lower()
        if pedido and USER_RE.match(pedido):
            nomes.setdefault(lado, {"username": pedido, "elo": None})
            nomes[lado]["username"] = nomes[lado].get("username") or pedido
    for lado, alvo in (("w", brancas), ("b", pretas)):
        info = nomes.get(lado) or {}
        alvo["username"] = info.get("username")
        alvo["elo"] = info.get("elo")
        perfil = _perfil_publico(info.get("username"))
        if perfil:
            alvo["pais"] = perfil["pais"]
            alvo["country"] = perfil["country"]
            alvo["title"] = perfil["title"]
            alvo["avatar"] = perfil["avatar"]
    return jsonify(game_id=game_id, white=brancas, black=pretas)


@app.errorhandler(HTTPException)
def on_http_error(e):
    return jsonify(error=e.description), e.code


@app.errorhandler(Exception)
def on_error(e):
    app.logger.exception(e)
    return jsonify(error="Erro interno. Tente novamente."), 500


if __name__ == "__main__":
    init()
    app.run(port=5000)
