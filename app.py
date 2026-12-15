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

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("CHESS_DB", os.path.join(BASE, "chess.db"))
# Base de puzzles do Lichess (CC0), gerada por scripts/importar_puzzles.py.
PUZZLES_DB = os.environ.get("PUZZLES_DB", os.path.join(BASE, "puzzles.db"))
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
            }
            for name, v in variants.items()
        ],
        key=lambda x: -x["n"],
    )
    total = stats(rows)
    return jsonify(family=family, variants=variant_list, stats=total)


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

    sql = "SELECT id, fen, moves, rating, themes, opening FROM puzzles WHERE rating BETWEEN ? AND ?"
    params = [rating_min, rating_max]
    if theme:
        # Tema casado como palavra inteira na lista separada por espaços.
        sql += " AND (' ' || themes || ' ') LIKE ?"
        params.append(f"% {theme} %")
    sql += " ORDER BY RANDOM() LIMIT ?"
    params.append(limit)
    with puzzles_db() as c:
        rows = c.execute(sql, params).fetchall()
    return jsonify(puzzles=[dict(r) for r in rows], count=len(rows))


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
