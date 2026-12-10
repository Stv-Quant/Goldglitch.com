"""LA PREVIA COMPLETA: un partido explicado en datos, capítulo por capítulo (el formato de @elprepartido, a lo EGG).

Encabezado fijo con los dos equipos; capítulos numerados como tableros: la tabla, la forma de cada uno (racha V/E/D y
curva de puntos), el factor campo (en casa vs fuera), goles, remates y posesión, cara a cara, la clave de cada equipo
(su goleador) y lo que calcula el modelo. Subtítulo abajo con las cifras resaltadas y voz pausada. Todo sale de la base
local (data/sqpc.db, tablas de ESPN): nada se inventa; si no hay datos suficientes de los dos equipos, no hay previa.

Fotos de jugadores: solo si tú las pones (con permiso de uso) en redes_fotos/, con el nombre del jugador o del equipo
(p. ej. redes_fotos/nico-williams.jpg, redes_fotos/athletic.png). Sin foto va el escudo del club (redes_escudos/, que
puso el dueño); sin escudo, la camiseta.
El sistema no descarga fotos de jugadores de internet.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sqlite3
import unicodedata
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
FOTOS = os.path.join(HERE, "redes_fotos")
TZ = timezone(timedelta(hours=-5))
CUPS = {"UCL", "UEL", "UECL", "UCLQ", "UELQ", "UECLQ", "LIB", "SUD", "CWC", "FAC", "CDR", "DFB", "CIT", "CDF"}
LEAGUE_NAME = {"SP1": "LaLiga", "SP2": "LaLiga 2", "E0": "Premier League", "E1": "Championship", "I1": "Serie A",
               "I2": "Serie B", "D1": "Bundesliga", "D2": "2. Bundesliga", "F1": "Ligue 1", "F2": "Ligue 2",
               "P1": "Liga Portugal", "N1": "Eredivisie", "B1": "Pro League", "T1": "Süper Lig", "SC0": "Premiership",
               "G1": "Super League", "COL": "Liga BetPlay", "ARG": "Liga Profesional", "BRA": "Brasileirão",
               "MEX": "Liga MX", "USA": "MLS", "UCL": "Champions League", "UEL": "Europa League",
               "UECL": "Conference League", "LIB": "Libertadores", "SUD": "Sudamericana", "PER": "Liga 1 Perú",
               "ECU": "LigaPro", "CHI": "Primera Chile", "URU": "Primera Uruguay", "PAR": "Primera Paraguay"}
GOLD, LIME, INK = "#d4af37", "#e7c25a", "#050403"


# ---------------------------------------------------------------------------------------------------- data
def _db() -> str | None:
    for p in (os.environ.get("SQPC_DB") or "", os.path.join(HERE, "data", "sqpc.db"),
              os.path.join(HERE, "..", "..", "data", "sqpc.db")):
        if p and os.path.exists(p):
            return p
    return None


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(w for w in re.sub(r"[^a-z0-9]+", " ", s).split()
                    if w not in ("fc", "cf", "cd", "sc", "ac", "club", "de", "the", "afc", "ca", "se", "cr", "cp"))


def _resolve(c, name: str) -> str | None:
    """The ESPN name of a team (exact, then by words)."""
    names = [r[0] for r in c.execute("SELECT DISTINCT home FROM es_events WHERE date > ?",
                                     ((datetime.now() - timedelta(days=400)).strftime("%Y-%m-%d"),))]
    if name in names:                         # exact first: "Barcelona" (Spain) is not "Barcelona SC" (Ecuador)
        return name
    want = norm(name)
    by: dict[str, list[str]] = {}
    for n in names:
        by.setdefault(norm(n), []).append(n)
    if want in by and len(by[want]) == 1:
        return by[want][0]
    ws = set(want.split())
    best = max(names, key=lambda n: (len(ws & set(norm(n).split())), -abs(len(norm(n)) - len(want))), default=None)
    if best and ws & set(norm(best).split()) and len(ws & set(norm(best).split())) >= max(1, len(ws) // 2):
        return best
    return None


def _games(c, team: str, since: str, league: str | None = None) -> list[dict]:
    q = ("SELECT league, phase, date, home, away, hg, ag, event_id FROM es_events WHERE completed = 1 AND hg IS NOT NULL "
         "AND (home = ? OR away = ?) AND date >= ?" + (" AND league = ?" if league else "") + " ORDER BY date")
    args = (team, team, since) + ((league,) if league else ())
    out = []
    for lg, ph, d, h, a, hg, ag, eid in c.execute(q, args):
        home = h == team
        gf, ga = (int(hg), int(ag)) if home else (int(ag), int(hg))
        out.append({"league": lg, "phase": ph or "", "date": d, "home": home, "rival": a if home else h, "gf": gf, "ga": ga,
                    "res": "V" if gf > ga else "E" if gf == ga else "D", "pts": 3 if gf > ga else 1 if gf == ga else 0,
                    "event_id": eid})
    return out


def _domestic(games: list[dict]) -> str | None:
    cnt: dict[str, int] = {}
    for g in games:
        if g["league"] not in CUPS:
            cnt[g["league"]] = cnt.get(g["league"], 0) + 1
    return max(cnt, key=cnt.get) if cnt else None


def _regular_phase(c, league: str, since: str) -> str:
    rows = c.execute("SELECT phase, COUNT(*) FROM es_events WHERE league = ? AND completed = 1 AND date >= ? "
                     "GROUP BY phase ORDER BY 2 DESC", (league, since)).fetchall()
    return rows[0][0] if rows else ""


def _table(c, league: str, phase: str, since: str) -> list[dict]:
    teams: dict[str, dict] = {}
    for h, a, hg, ag in c.execute("SELECT home, away, hg, ag FROM es_events WHERE league = ? AND phase IS ? AND completed = 1 "
                                  "AND hg IS NOT NULL AND date >= ?", (league, phase or None, since)):
        for t, gf, ga in ((h, hg, ag), (a, ag, hg)):
            r = teams.setdefault(t, {"team": t, "pj": 0, "v": 0, "e": 0, "d": 0, "gf": 0, "gc": 0, "pts": 0})
            r["pj"] += 1
            r["gf"] += int(gf)
            r["gc"] += int(ga)
            k = "v" if gf > ga else "e" if gf == ga else "d"
            r[k] += 1
            r["pts"] += {"v": 3, "e": 1, "d": 0}[k]
    rows = sorted(teams.values(), key=lambda r: (-r["pts"], -(r["gf"] - r["gc"]), -r["gf"]))
    for i, r in enumerate(rows):
        r["pos"] = i + 1
    return rows


def _team_stats(c, league: str, team: str, since: str) -> dict:
    row = c.execute("SELECT AVG(t.possession), AVG(t.shots), AVG(t.sot), AVG(t.corners), COUNT(*) FROM es_team t JOIN es_events e "
                    "ON e.event_id = t.event_id AND e.league = t.league WHERE t.league = ? AND t.team = ? AND e.date >= ? "
                    "AND e.completed = 1", (league, team, since)).fetchone()
    return {"posesion": row[0], "remates": row[1], "a_puerta": row[2], "corners": row[3], "n": row[4] or 0}


def _scorers(c, league: str, team: str, since: str) -> list[dict]:
    rows = c.execute("SELECT p.player, SUM(p.goals) g, SUM(p.assists) a, COUNT(*) n FROM es_players p JOIN es_events e "
                     "ON e.event_id = p.event_id AND e.league = p.league WHERE p.league = ? AND p.team = ? AND e.date >= ? "
                     "AND e.completed = 1 GROUP BY p.player HAVING g > 0 ORDER BY g DESC, a DESC LIMIT 3",
                     (league, team, since)).fetchall()
    return [{"jugador": r[0], "goles": int(r[1] or 0), "asist": int(r[2] or 0), "pj": int(r[3] or 0)} for r in rows]


def _split(games: list[dict], home: bool) -> dict:
    g = [x for x in games if x["home"] == home]
    n = len(g) or 1
    return {"pj": len(g), "v": sum(x["res"] == "V" for x in g), "e": sum(x["res"] == "E" for x in g),
            "d": sum(x["res"] == "D" for x in g), "ppg": sum(x["pts"] for x in g) / n,
            "gf": sum(x["gf"] for x in g) / n, "gc": sum(x["ga"] for x in g) / n}


def season_start(now: datetime, league: str) -> str:
    """European seasons start in July/August; calendar-year leagues are split by phase (taken from the data)."""
    calendar = league in {"COL", "ARG", "BRA", "MEX", "USA", "PER", "ECU", "CHI", "URU", "PAR", "BOL", "VEN", "JPN", "SWE", "NOR"}
    if calendar:
        return (now - timedelta(days=200)).strftime("%Y-%m-%d")
    y = now.year if now.month >= 7 else now.year - 1
    return f"{y}-07-01"


def build(home: str, away: str, kickoff_ms: float | None = None, now: datetime | None = None) -> dict | None:
    """Everything the previa shows, from real data only. None if either team lacks enough data."""
    path = _db()
    if not path:
        return None
    now = now or datetime.now(TZ)
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=20)
    try:
        H, A = _resolve(c, home), _resolve(c, away)
        if not H or not A:
            return None
        far = (now - timedelta(days=400)).strftime("%Y-%m-%d")
        fx = c.execute("SELECT league, phase FROM es_events WHERE home = ? AND away = ? AND completed = 0 AND date >= ? "
                       "ORDER BY date LIMIT 1", (H, A, (now - timedelta(days=1)).strftime("%Y-%m-%d"))).fetchone()
        comp = fx[0] if fx else None
        out = {"home": home, "away": away, "espn": [H, A], "competicion": LEAGUE_NAME.get(comp or "", comp or ""),
               "fase": (fx[1] if fx else "") or "", "equipos": []}
        ALIAS.update({norm(home): H, norm(away): A})
        for team in (H, A):
            allg = _games(c, team, far)
            lg = comp if comp and comp not in CUPS else _domestic(allg)
            if not lg:
                return None
            since = season_start(now, lg)
            phase = _regular_phase(c, lg, since)
            season = [g for g in allg if g["league"] == lg and g["date"] >= since]
            regular = [g for g in season if g["phase"] == phase]
            if len(regular) < 5:
                return None
            table = _table(c, lg, phase, since)
            row = next((r for r in table if r["team"] == team), None)
            out["equipos"].append({
                "nombre": home if team == H else away, "espn": team, "liga": LEAGUE_NAME.get(lg, lg), "liga_id": lg,
                "fila": row, "lider": table[0] if table else None, "n_tabla": len(table),
                "forma": [g["res"] for g in season[-10:]], "forma_rivales": [g["rival"] for g in season[-10:]],
                "curva": [sum(g["pts"] for g in regular[:i + 1]) for i in range(len(regular))][-19:],
                "casa": _split(regular, True), "fuera": _split(regular, False),
                "gf": sum(g["gf"] for g in regular) / len(regular), "gc": sum(g["ga"] for g in regular) / len(regular),
                "vallas": sum(g["ga"] == 0 for g in regular), "pj": len(regular),
                "ult5_gf": sum(g["gf"] for g in season[-5:]), "stats": _team_stats(c, lg, team, since),
                "goleadores": _scorers(c, lg, team, since), "tabla": table})
        h, a = out["equipos"]
        if h["liga_id"] == a["liga_id"]:                      # expected goals: attack × defence vs the league average
            tb = h["tabla"]
            gpg = sum(r["gf"] for r in tb) / max(1, sum(r["pj"] for r in tb))
            hh, aa = h["casa"], a["fuera"]
            shrink = lambda v, n: (v * n + gpg * 5) / (n + 5)
            lh = gpg * shrink(hh["gf"], hh["pj"]) / gpg * shrink(aa["gc"], aa["pj"]) / gpg * 1.1
            la = gpg * shrink(aa["gf"], aa["pj"]) / gpg * shrink(hh["gc"], hh["pj"]) / gpg * 0.9
            out["xg"] = [round(lh, 2), round(la, 2)]
        h2h = []
        for d, hm, aw, hg, ag in c.execute("SELECT date, home, away, hg, ag FROM es_events WHERE completed = 1 AND hg IS NOT NULL AND "
                                            "((home = ? AND away = ?) OR (home = ? AND away = ?)) ORDER BY date DESC LIMIT 5",
                                            (H, A, A, H)):
            h2h.append({"fecha": d[:10], "local": home if hm == H else away, "visita": away if aw == A else home,
                        "marcador": f"{int(hg)}-{int(ag)}"})
        out["h2h"] = h2h
        for e in out["equipos"]:
            e.pop("tabla", None)
        if kickoff_ms:
            out["hora"] = datetime.fromtimestamp(float(kickoff_ms) / 1000, TZ).strftime("%H:%M")
        return out
    finally:
        c.close()


# ---------------------------------------------------------------------------------------------------- look
def pl(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


ORD = ["", "primero", "segundo", "tercero", "cuarto", "quinto", "sexto", "séptimo", "octavo", "noveno", "décimo",
       "undécimo", "duodécimo", "decimotercero", "decimocuarto", "decimoquinto", "decimosexto", "decimoséptimo",
       "decimoctavo", "decimonoveno", "vigésimo"]


def ordn(n: int) -> str:
    """Position as it is said ("1º" is read badly by the voice)."""
    return ORD[n] if 0 < n < len(ORD) else f"puesto {n}"


def _s(x, d=1) -> str:
    """A number as it is SAID: 2,00 → 2 · 1,50 → 1,5 · 0,79 → 0,8 (one decimal is enough out loud)."""
    if not isinstance(x, (int, float)):
        return str(x)
    t = f"{round(x, d):.{d}f}".rstrip("0").rstrip(".")
    return t.replace(".", ",")


def _f(x, d=1) -> str:
    return f"{x:.{d}f}".replace(".", ",") if isinstance(x, (int, float)) else str(x)


CREDITS: list[str] = []     # photo credits used in the scene being drawn (shown small at the bottom)
ALIAS: dict[str, str] = {}   # shown name → ESPN name, so redes_fotos/ files can use either spelling


def foto(name: str, carpeta: str | None = None) -> str | None:
    """A photo the person placed in redes_fotos/ (player or team), as a data URI. If a .txt with the same name sits
    next to it (author and licence, e.g. "Foto: Jane Doe / CC BY-SA 4.0"), that credit is shown on the scene."""
    carpeta = carpeta or FOTOS
    if not name or not os.path.isdir(carpeta):
        return None
    slug = re.sub(r"\s+", "-", norm(name))
    for fn in os.listdir(carpeta):
        base, ext = os.path.splitext(fn)
        if ext.lower() in (".jpg", ".jpeg", ".png", ".webp") and re.sub(r"[\s_-]+", "-", norm(base).replace(" ", "-")) == slug:
            cred = os.path.join(carpeta, base + ".txt")
            if os.path.exists(cred):
                with open(cred, encoding="utf-8", errors="ignore") as f:
                    c = " ".join(f.read().split())[:120]
                if c and c not in CREDITS:
                    CREDITS.append(c)
            with open(os.path.join(carpeta, fn), "rb") as f:
                mime = "png" if ext.lower() == ".png" else "webp" if ext.lower() == ".webp" else "jpeg"
                return f"data:image/{mime};base64," + base64.b64encode(f.read()).decode()
    return None


def foto_del_equipo(equipo: str, jugador: str | None = None) -> str | None:
    """Elige la variante del jugador que corresponde a este equipo."""
    alias = ALIAS.get(norm(equipo), "")
    def nombre_equipo(valor):
        letras = unicodedata.normalize("NFKD", valor).encode("ascii", "ignore").decode().lower()
        return " ".join(re.findall(r"[a-z0-9]+", letras))

    nombres = {nombre_equipo(equipo), nombre_equipo(alias)} - {""}
    traducciones = {"france": "francia", "brazil": "brasil", "spain": "espana",
                    "germany": "alemania", "norway": "noruega", "belgium": "belgica",
                    "sweden": "suecia", "egypt": "egipto", "united states": "estados unidos",
                    "ivory coast": "costa de marfil", "los angeles football club": "lafc",
                    "los angeles fc": "lafc", "inter miami": "inter miami cf",
                    "fc barcelona": "barcelona", "bayern munchen": "bayern munich"}
    nombres.update(traducciones[n] for n in tuple(nombres) if n in traducciones)
    try:
        with open(os.path.join(FOTOS, "catalogo.json"), encoding="utf-8") as f:
            catalogo = json.load(f)
    except FileNotFoundError:
        catalogo = []
    candidatos = [r for r in catalogo if nombre_equipo(r["equipo"]) in nombres]
    def retrato(r):
        ruta = os.path.join(FOTOS, r["archivo"])
        return foto(os.path.splitext(os.path.basename(ruta))[0], os.path.dirname(ruta))
    if jugador:
        for r in candidatos:
            if norm(r["jugador"]) == norm(jugador):
                return retrato(r)
        if not any(norm(r["jugador"]) == norm(jugador) for r in catalogo):
            personal = foto(jugador)
            if personal:
                return personal
    return foto(equipo) or foto(alias) or next((src for r in candidatos if (src := retrato(r))), None)


def _V():
    import goldglitch_social_render2 as V
    return V


def _cutout(uri: str) -> bool:
    """A PNG/WebP with transparency: a player cut out from his background (pops out of the circle)."""
    if not uri.startswith(("data:image/png", "data:image/webp")):
        return False
    try:
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(base64.b64decode(uri.split(",", 1)[1])))
        return im.mode in ("RGBA", "LA", "PA") and im.getchannel("A").getextrema()[0] < 250
    except Exception:
        return False


ESCUDOS = os.path.join(HERE, "redes_escudos")
_ESC: dict[str, str] | None = None


def escudo(name: str) -> str | None:
    """The club's crest from redes_escudos/ (inventario_equipos.csv: equipo → escudo), as a data URI. The owner put
    the crests there to be used in the videos."""
    global _ESC
    if not name:
        return None
    if _ESC is None:
        _ESC = {}
        try:
            import csv
            with open(os.path.join(ESCUDOS, "inventario_equipos.csv"), encoding="utf-8-sig") as f:
                for r in csv.DictReader(f):
                    if r.get("escudo"):
                        _ESC.setdefault(norm(r["equipo"]), r["escudo"])
        except OSError:
            pass
    keys = [norm(name), norm(ALIAS.get(norm(name), ""))]
    path = next((_ESC[k] for k in keys if k and k in _ESC), None)
    if not path:
        n = keys[0]
        cands = [(len(k), v) for k, v in _ESC.items() if n and (n in k or k in n) and min(len(n), len(k)) >= 4]
        path = min(cands)[1] if cands else None
    if not path:
        return None
    full = os.path.join(HERE, path.replace("/", os.sep))
    if not os.path.exists(full):
        return None
    mime = "image/svg+xml" if full.lower().endswith(".svg") else "image/png"
    with open(full, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def crest_disc(name: str, size: int, ring: str) -> str | None:
    src = escudo(name)
    if not src:
        return None
    bw = max(4, size // 28)
    return (f"<div style='width:{size}px;height:{size}px;border-radius:50%;border:{bw}px solid {ring};box-shadow:0 0 40px {ring}55;"
            f"background:radial-gradient(circle at 50% 35%,#ffffff,#e9ecef 70%,#c9ced3);display:flex;align-items:center;"
            f"justify-content:center'><img src='{src}' style='width:68%;height:68%;object-fit:contain;"
            f"filter:drop-shadow(0 {max(2, size // 60)}px {max(3, size // 30)}px #0006)'></div>")


def circle(name: str, size: int, ring: str, person: str | None = None, crest_first: bool = False) -> str:
    """A player's photo if the person provided one, else the club's crest (redes_escudos/), else its shirt. A cut-out
    PNG (transparent background) pops out over the top of the circle, like the big preview accounts; a normal photo
    fills the circle. Small header badges go crest-first: a crest reads at 100 px, a face does not."""
    if crest_first and (cd := crest_disc(name, size, ring)):
        return cd
    src = foto_del_equipo(name, person)
    if not src and (cd := crest_disc(name, size, ring)):
        return cd
    c1, _c2 = _V().club_colors(name)
    bw = max(4, size // 28)
    disc = (f"background:radial-gradient(circle at 50% 35%,{c1}cc,{c1}55 70%,#0b0a08);border:{bw}px solid {ring};"
            f"box-shadow:0 0 40px {ring}55;border-radius:50%")
    if src and _cutout(src):
        top = int(size * .3)
        mask = (f"radial-gradient(circle at 50% {top + size / 2:.0f}px,#000 {size / 2 - bw:.0f}px,transparent {size / 2 - bw + 1:.0f}px),"
                f"linear-gradient(#000,#000) top/100% {top + size // 2}px no-repeat")
        return (f"<div style='position:relative;width:{size}px;height:{size + top}px;margin-top:-{top}px'>"
                f"<div style='position:absolute;left:0;bottom:0;width:{size}px;height:{size}px;{disc}'></div>"
                f"<img src='{src}' style='position:absolute;left:50%;bottom:{bw}px;transform:translateX(-50%);height:{size + top - bw}px;"
                f"width:auto;max-width:{int(size * 1.15)}px;object-fit:contain;object-position:bottom;"
                f"-webkit-mask:{mask};mask:{mask}'></div>")
    inner = (f"<img src='{src}' style='width:100%;height:100%;object-fit:cover'>" if src
             else f"<div style='transform:scale(.78)'>{_V().badge(name, size)}</div>")
    return (f"<div style='width:{size}px;height:{size}px;overflow:hidden;display:flex;align-items:center;"
            f"justify-content:center;{disc}'>{inner}</div>")


CSS = """*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;height:1920px;overflow:hidden;background:#07100c;color:#f3f1ea;font-family:Inter,sans-serif}
.bg{position:absolute;inset:0;background:radial-gradient(900px 900px at 50% -10%,#1b2a22,transparent 70%),
 radial-gradient(700px 700px at 100% 100%,#d4af3714,transparent 60%),#07100c}
.dots{position:absolute;inset:0;background-image:radial-gradient(rgba(255,255,255,.05) 1.2px,transparent 1.4px);background-size:22px 22px}
.hdr{position:absolute;top:0;left:0;right:0;height:190px;display:flex;align-items:center;justify-content:space-between;
 padding:0 50px;background:linear-gradient(180deg,#0b1712,#0b171200);z-index:3}
.hdr .t{display:flex;align-items:center;gap:20px;font-weight:800;font-size:34px;text-transform:uppercase;letter-spacing:.02em}
.logo{width:92px;height:92px;border-radius:50%;border:5px solid #d4af37;display:flex;align-items:center;justify-content:center;
 font-family:'Big Shoulders Display',Anton,sans-serif;font-weight:900;font-size:40px;color:#f3f1ea;box-shadow:0 0 30px #d4af3766}
.panel{position:absolute;top:220px;left:60px;width:960px;height:1340px;transform-origin:50% 30%}
.inner{zoom:1.24}
.kick{font-family:'JetBrains Mono',monospace;color:#d4af37;font-size:30px;letter-spacing:.12em;text-transform:uppercase;font-weight:700}
.h1{font-family:'Big Shoulders Display',Anton,sans-serif;font-weight:900;font-size:100px;line-height:.95;text-transform:uppercase;margin-top:10px}
.rule{height:6px;width:56%;background:linear-gradient(90deg,#d4af37,#d4af3700);margin:18px 0 34px;border-radius:9px}
.card{background:#101a15;border:2px solid #1f2c25;border-radius:28px;padding:28px 30px}
.row{display:flex;gap:24px}
.big{font-family:'Big Shoulders Display',Anton,sans-serif;font-weight:900;line-height:.9}
.lbl{color:#9aa69e;font-size:28px;font-weight:600}
.bar{height:22px;border-radius:99px;background:#1c2822;overflow:hidden;display:flex}
.chip{width:64px;height:64px;border-radius:14px;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:32px}
.V{background:#d4af37;color:#07100c}.E{background:#5d6863;color:#f3f1ea}.D{background:#e5484d;color:#fff}
.note{display:flex;align-items:center;gap:22px;background:#101a15;border-left:8px solid var(--c);border-radius:16px;padding:22px 26px;
 font-size:32px;font-weight:600;margin-top:18px}
.verdict{background:#d4af37;color:#07100c;border-radius:22px;padding:26px;text-align:center;font-size:36px;font-weight:800;margin-top:26px}
.cap{position:absolute;left:70px;right:70px;bottom:150px;text-align:center;font-size:52px;font-weight:800;line-height:1.25;
 text-shadow:0 6px 30px #000;z-index:4}
.cap b{color:#e7c25a}
.foot{position:absolute;left:60px;right:60px;bottom:50px;display:flex;justify-content:space-between;color:#6f7a74;font-size:28px;
 font-family:'JetBrains Mono',monospace}
"""

# Deterministic animation, driven by the renderer's clock (window.__egg(t, duration) each frame):
#   data-a="in" fade+rise · "pop" scale in · "grow" bar width to data-w% · "count" number to data-v (data-dec, data-suf)
#   "draw" an SVG path drawing itself · data-d delay · data-u duration. Plus a slow push-in and the caption fading in.
RUNTIME = """<script>
// Motion vocabulary (find-animation-opportunities / emil-design-eng): ease-out expo for entrances, a damped spring for
// pops, staggered kinetic titles, blur-in, clip-path wipes for cards, a ticker for numbers, a sheen on the verdict,
// slow ambient drift in the background and a quick exit so scenes cut on motion. All driven by the frame clock.
(function(){
 const h1=document.querySelector('.h1');
 if(h1&&!h1.dataset.split){h1.dataset.split='1';const ws=h1.textContent.trim().split(/\\s+/);
  h1.innerHTML=ws.map((w,i)=>'<span class="w" style="display:inline-block;will-change:transform" data-i="'+i+'">'+w+'</span>').join(' ');
  h1.style.opacity=1;h1.removeAttribute('data-a')}
})();
window.__egg=function(t,d){
 const cl=x=>Math.min(1,Math.max(0,x)), ez=x=>{x=cl(x);return x===1?1:1-Math.pow(2,-10*x)},
  spring=x=>{x=Math.max(0,x);return 1-Math.exp(-7*x)*Math.cos(10*x)};
 document.querySelectorAll('[data-a]').forEach(el=>{
  const dl=parseFloat(el.dataset.d||0),du=parseFloat(el.dataset.u||.7),r=(t-dl)/du,p=ez(r),a=el.dataset.a;
  if(a==='in'){el.style.opacity=cl(r*1.6);el.style.transform='translateY('+((1-p)*56)+'px)';el.style.filter='blur('+((1-p)*10).toFixed(2)+'px)'}
  else if(a==='pop'){const s=r<=0?0:spring(r*1.4);el.style.opacity=cl(r*3);el.style.transform='scale('+(0.6+0.4*s)+')'}
  else if(a==='grow'){el.style.width=(ez(r)*parseFloat(el.dataset.w))+'%'}
  else if(a==='count'){const v=parseFloat(el.dataset.v),dec=parseInt(el.dataset.dec||0),q=ez((t-dl)/1.1);
    el.style.fontVariantNumeric='tabular-nums';el.textContent=(v*q).toFixed(dec).replace('.',',')+(el.dataset.suf||'');
    const land=t-dl-1.1;el.style.transform=land>0&&land<.5?'scale('+(1+.12*Math.exp(-land*9)*Math.cos(land*22))+')':''}
  else if(a==='draw'){const L=el.getTotalLength();el.style.strokeDasharray=L;el.style.strokeDashoffset=L*(1-p)}
  else if(a==='wipe'){el.style.clipPath='inset(0 '+((1-p)*100).toFixed(2)+'% 0 0 round 28px)'}
 });
 document.querySelectorAll('.h1 .w').forEach(w=>{const r=(t-.08-.07*(+w.dataset.i))/.55,p=ez(r);
  w.style.opacity=cl(r*2);w.style.transform='translateY('+((1-p)*80)+'px) rotateX('+((1-p)*-70)+'deg)'});
 document.querySelectorAll('.card').forEach((c,i)=>{if(!c.dataset.a&&!c.closest('[data-a=wipe]')){const r=(t-.15-.08*i)/.6;c.style.clipPath='inset(0 '+((1-ez(r))*100).toFixed(2)+'% 0 0 round 28px)'}});
 document.querySelectorAll('.verdict').forEach(v=>{const x=((t*.55)%1.6)*160-30;
  v.style.backgroundImage='linear-gradient(105deg,transparent '+(x-12)+'%,rgba(255,255,255,.55) '+x+'%,transparent '+(x+12)+'%)';
  v.style.boxShadow='0 0 '+(30+18*Math.sin(t*3))+'px #d4af3766'});
 document.querySelectorAll('.hdr .t').forEach((e,i)=>{e.style.transform='translateY('+(Math.sin(t*1.6+i*1.3)*5).toFixed(2)+'px)'});
 const bg=document.querySelector('.bg');if(bg)bg.style.transform='scale(1.08) translate('+(Math.sin(t*.35)*24).toFixed(1)+'px,'+(Math.cos(t*.3)*18).toFixed(1)+'px)';
 const dots=document.querySelector('.dots');if(dots)dots.style.backgroundPosition='0 '+(t*22).toFixed(1)+'px';
 const pn=document.querySelector('.panel'),out=cl((t-(d-.22))/.22);
 if(pn){pn.style.transform='scale('+(1+.03*Math.min(1,t/Math.max(d,1))+.04*out)+')';pn.style.opacity=1-out*.85;pn.style.filter='blur('+(out*8).toFixed(2)+'px)'}
 const cap=document.querySelector('.cap');if(cap){const p=ez((t-.25)/.5);cap.style.opacity=p*(1-out);cap.style.transform='translateY('+((1-p)*20)+'px)'}
};
</script>"""


def _hl(text: str) -> str:
    """Caption with every number highlighted."""
    from html import escape
    return re.sub(r"(\d[\d.,]*%?)", r"<b>\1</b>", escape(text))


def page(home: str, away: str, kicker: str, title: str, body: str, caption: str, safe: bool = False) -> str:
    V = _V()
    used = list(CREDITS)
    CREDITS.clear()
    hdr = (f"<div class='hdr'><div class='t'>{circle(home, 112, V.club_colors(home)[0], crest_first=True)}<span>{V.esc(home)[:16]}</span></div>"
           f"<div class='logo'>EGG</div><div class='t'><span>{V.esc(away)[:16]}</span>{circle(away, 112, V.club_colors(away)[0], crest_first=True)}</div></div>")
    head = (f"<div data-a='in' class='kick'>{V.esc(kicker)}</div><div data-a='in' data-d='.1' class='h1'>{V.esc(title)}</div>"
            f"<div data-a='grow' data-w='56' data-d='.25' class='rule' style='width:0'></div>") if title else ""
    foot = ("<span>@easygoldglitch</span><span>datos de fútbol</span>" if safe
            else "<span>easygoldglitch.com</span><span>analizamos, no recomendamos</span>")
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{V.FONTS}{CSS}</style></head><body>"
            f"<div class='bg'></div><div class='dots'></div>{hdr}<div class='panel'><div class='inner'>{head}{body}</div></div>"
            f"<div class='cap'>{_hl(caption)}</div>"
            + (f"<div style='position:absolute;left:60px;right:60px;bottom:100px;text-align:center;color:#6f7a74;font-size:20px'>"
               f"{V.esc(' · '.join(used))}</div>" if used else "")
            + f"<div class='foot'>{foot}</div>{RUNTIME}</body></html>")


def thumb(home: str, away: str, kicker: str, headline: str, center: str = "VS", tag: str = "", safe: bool = False) -> str:
    """First frame = the thumbnail Instagram, Facebook and YouTube show in the grid. Built like covers that get clicks:
    one idea in 2-4 huge words, two big faces/shirts, one number or VS in the middle, max contrast, nothing animated
    (frame 0 must already be complete)."""
    V = _V()
    ch, ca = V.club_colors(home)[0], V.club_colors(away)[0]
    size = 112 if len(headline) <= 12 else 92 if len(headline) <= 18 else 76
    tagh = (f"<div style='display:inline-block;margin-top:34px;background:#ff2e4d;color:#fff;font-weight:900;font-size:46px;"
            f"padding:14px 34px;border-radius:16px;letter-spacing:.04em;transform:rotate(-2deg)'>{V.esc(tag)}</div>") if tag else ""
    CREDITS.clear()
    body = (f"<div style='position:absolute;top:250px;left:0;right:0;text-align:center'>"
            f"<div class='kick' style='font-size:36px'>{V.esc(kicker)}</div>"
            f"<div style='display:flex;justify-content:center;align-items:center;gap:30px;margin-top:70px'>"
            f"<div style='text-align:center'>{circle(home, 330, ch)}<div style='font-weight:900;font-size:44px;margin-top:22px;text-transform:uppercase'>{V.esc(home)[:14]}</div></div>"
            f"<div class='big' style='font-size:{150 if len(center) > 3 else 170}px;color:#d4af37;white-space:nowrap;flex:none;"
            f"text-shadow:0 0 50px #d4af3788'>{V.esc(center)}</div>"
            f"<div style='text-align:center'>{circle(away, 330, ca)}<div style='font-weight:900;font-size:44px;margin-top:22px;text-transform:uppercase'>{V.esc(away)[:14]}</div></div></div>"
            f"<div class='h1' data-split='1' style='font-size:{size}px;margin:80px 50px 0;color:#fff;text-shadow:0 10px 40px #000'>{V.esc(headline)}</div>"
            f"{tagh}</div>")
    foot = "<span>@easygoldglitch</span><span>datos de fútbol</span>" if safe else "<span>easygoldglitch.com</span><span>datos de fútbol</span>"
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{V.FONTS}{CSS}</style></head><body>"
            f"<div class='bg'></div><div class='dots'></div>{body}<div class='foot'>{foot}</div>{RUNTIME}</body></html>")


def _vsbar(label: str, a: float, b: float, ca: str, cb: str, d: float, dec: int = 2) -> str:
    tot = (a + b) or 1
    return (f"<div data-a='in' data-d='{d}' style='margin-top:30px'><div style='display:flex;justify-content:space-between;align-items:end'>"
            f"<span class='big' style='font-size:62px' data-a='count' data-v='{a}' data-dec='{dec}' data-d='{d}'>0</span>"
            f"<span class='lbl'>{label}</span>"
            f"<span class='big' style='font-size:62px' data-a='count' data-v='{b}' data-dec='{dec}' data-d='{d}'>0</span></div>"
            f"<div class='bar' style='margin-top:12px'><div style='width:{a / tot * 100:.1f}%;display:flex;justify-content:flex-end'>"
            f"<div data-a='grow' data-w='100' data-d='{d + .1}' style='width:0;height:100%;background:{ca};border-radius:99px'></div></div>"
            f"<div style='width:{b / tot * 100:.1f}%'><div data-a='grow' data-w='100' data-d='{d + .1}' "
            f"style='width:0;height:100%;background:{cb};border-radius:99px'></div></div></div></div>")


def _curve(points: list[int], color: str) -> str:
    if len(points) < 2:
        return ""
    w, h, mx = 700, 250, max(points) or 1
    xs = [i * w / (len(points) - 1) for i in range(len(points))]
    ys = [h - p / mx * (h - 20) for p in points]
    path = "M" + " L".join(f"{x:.0f} {y:.0f}" for x, y in zip(xs, ys))
    return (f"<div class='card' data-a='in' data-d='.6' style='margin-top:30px'><div class='lbl'>Puntos acumulados</div>"
            f"<svg width='{w}' height='{h + 20}' style='margin-top:14px;overflow:visible'><path data-a='draw' data-d='.8' data-u='1.6' "
            f"d='{path}' fill='none' stroke='{color}' stroke-width='8' stroke-linecap='round' stroke-linejoin='round'/>"
            f"<circle cx='{xs[-1]:.0f}' cy='{ys[-1]:.0f}' r='14' fill='{color}' data-a='pop' data-d='2.3'/></svg></div>")


def _pick(seed: str, options: list[str]) -> str:
    """Same match → same wording (re-renders match), different matches → different wording."""
    import hashlib
    return options[int(hashlib.md5(seed.encode()).hexdigest(), 16) % len(options)]


def _hablado(x: float, uno: str = "gol", varios: str = "goles") -> str:
    """A rate said the way people say it: 1.44 → "casi un gol y medio", 2.1 → "dos goles", 0.6 → "medio gol"."""
    n = round(float(x) * 2) / 2
    pre = "casi " if x < n - 0.07 else "algo más de " if x > n + 0.12 else ""
    w = {0: f"ningún {uno}", 0.5: f"medio {uno}", 1: f"un {uno}", 1.5: f"un {uno} y medio"}.get(n)
    if w is None:
        num = ["", "", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez"]
        e = int(n)
        w = f"{num[e] if e < len(num) else e} {varios}" + (" y medio" if n != e else "")
    return pre + w


def _goles(x: float) -> str:
    return f"{_s(x, 1)} {'gol' if _s(x, 1) == '1' else 'goles'}"


def scenes(d: dict, x12: list | None = None, safe: bool = False) -> list[tuple[str, float, str, str]]:
    """(html, seconds, fx, voice line) per chapter. safe=True (TikTok): no model percentages, no expected goals."""
    V = _V()
    h, a = d["equipos"]
    H, A = d["home"], d["away"]
    ch, ca = V.club_colors(H)[0], V.club_colors(A)[0]
    if abs(int(ch[1:3], 16) - int(ca[1:3], 16)) < 30 and abs(int(ch[3:5], 16) - int(ca[3:5], 16)) < 30:
        ca = "#6fa8ff"
    P = lambda *x: page(H, A, *x, safe=safe)
    out = []
    comp = d.get("competicion") or h["liga"]
    hora = f" · {d['hora']}" if d.get("hora") else ""
    hf, af = h["fila"], a["fila"]
    k = norm(H + A)
    fase = (d.get("fase") or "").lower()
    instancia = ("la final" if "final" in fase and "semi" not in fase and "cuartos" not in fase and "quarter" not in fase
                 else "la semifinal" if "semi" in fase else "los cuartos de final" if "cuartos" in fase or "quarter" in fase else "")
    # hook: the most striking contrast in the data
    if instancia:
        hook = _pick(k + "h", [f"¡Ojo, parce, que esto es {instancia}! {H} contra {A}. ¿Quién da el primer golpe?",
                               f"¡Ave María, qué partidazo! {instancia.capitalize()}: {H} contra {A}. ¿Quién se rompe primero?",
                               f"{instancia.capitalize()} se juega hoy. {H} contra {A}. ¿Vos ya sabés quién llega mejor?"])
    elif a["fuera"]["pj"] >= 4 and a["fuera"]["v"] >= a["fuera"]["pj"] * .6:
        hook = (f"¡Uy! {A} ganó todos sus partidos de visitante, {a['fuera']['v']} de {a['fuera']['pj']}. ¿Será que {H} lo frena?"
                if a["fuera"]["v"] == a["fuera"]["pj"] else
                f"{A} ganó {a['fuera']['v']} de sus {a['fuera']['pj']} partidos de visitante. ¿Puede con {H}?")
    elif h["casa"]["pj"] >= 4 and h["casa"]["d"] == 0:
        hook = f"{H} no pierde en casa en toda la temporada. ¿Lo rompe {A}?"
    elif h["forma"].count("V") >= 8 or a["forma"].count("V") >= 8:
        e, o = (h, A) if h["forma"].count("V") >= a["forma"].count("V") else (a, H)
        hook = f"{e['nombre']} ganó {e['forma'].count('V')} de sus últimos {len(e['forma'])}. ¿Lo frena {o}?"
    elif hf and af and abs(hf["pos"] - af["pos"]) >= 6:
        hook = f"El {min(hf['pos'], af['pos'])}º contra el {max(hf['pos'], af['pos'])}º. ¿Hay partido?"
    else:
        hook = _pick(k + "h", [f"{H} contra {A}. Quedate, que te lo explico en datos antes del pitazo.",
                               f"¡Ey! {H} contra {A}. ¿Vos ya viste lo que dicen los números?",
                               f"{H} contra {A}. Pilas, que los datos dicen cosas que nadie te está contando."])
    out.append((thumb(H, A, f"La previa · {comp}{hora}", "¿Quién gana hoy?" if not instancia else f"¿Quién pasa a {instancia.replace('la ', '').replace('los ', '')}?",
                      "VS", "EN DATOS", safe), 0.7, "still", ""))
    big = lambda name: 104 if len(name) <= 10 else 84 if len(name) <= 15 else 66
    cover = (f"<div style='text-align:center;margin-top:30px'><div data-a='in' class='kick'>La previa completa · {V.esc(comp)}{hora}</div>"
             f"<div style='display:flex;justify-content:center;gap:40px;margin-top:70px'>"
             f"<div data-a='pop' data-d='.2'>{circle(H, 300, ch, (h['goleadores'] or [{}])[0].get('jugador'))}</div>"
             f"<div data-a='pop' data-d='.45'>{circle(A, 300, ca, (a['goleadores'] or [{}])[0].get('jugador'))}</div></div>"
             f"<div data-a='in' data-d='.7' class='big' style='font-size:{big(H)}px;margin-top:50px;text-transform:uppercase'>{V.esc(H)}</div>"
             f"<div data-a='in' data-d='.8' class='kick' style='font-size:44px;margin:10px 0'>vs</div>"
             f"<div data-a='in' data-d='.9' class='big' style='font-size:{big(A)}px;text-transform:uppercase'>{V.esc(A)}</div></div>")
    out.append((P("", "", cover, hook), 4.0, "punch", hook))
    n = 1
    # 01 la tabla (each in its own league when they play a cup)
    if hf and af and h["liga_id"] != a["liga_id"]:
        card = lambda e, f, c: (f"<div class='card' style='flex:1;text-align:center;border-color:{c}55'><div class='lbl'>{V.esc(e['nombre'])}</div>"
                                f"<div class='big' style='font-size:200px;color:{c}'><span data-a='count' data-v='{f['pos']}' data-d='.4'>0</span>º</div>"
                                f"<div class='lbl'>en {V.esc(e['liga'])} · {f['pts']} pts</div>"
                                f"<div style='margin-top:10px;font-size:30px'>{f['v']}V · {f['e']}E · {f['d']}D</div></div>")
        body = (f"<div class='row' data-a='in' data-d='.3'>{card(h, hf, ch)}{card(a, af, ca)}</div>"
                f"<div class='verdict' data-a='pop' data-d='1.2'>Cada uno, en su liga</div>")
        say = (f"En su liga, {H} va {ordn(hf['pos'])} con {hf['pts']} puntos y {A} va {ordn(af['pos'])} con {af['pts']}.")
        out.append((P(f"0{n} · cómo llegan", "Su liga", body, say), 6.0, "slide", say))
        n += 1
    if hf and af and h["liga_id"] == a["liga_id"]:
        gap = abs(hf["pts"] - af["pts"])
        lead = h["lider"]
        card = lambda e, f, c: (f"<div class='card' style='flex:1;text-align:center;border-color:{c}55'><div class='lbl'>{V.esc(e['nombre'])}</div>"
                                f"<div class='big' style='font-size:180px;color:{c}' data-a='count' data-v='{f['pts']}' data-d='.4'>0</div>"
                                f"<div class='lbl'>puntos · {f['pos']}º de {e['n_tabla']}</div>"
                                f"<div style='margin-top:10px;font-size:30px'>{f['v']}V · {f['e']}E · {f['d']}D</div></div>")
        body = (f"<div class='row' data-a='in' data-d='.3'>{card(h, hf, ch)}{card(a, af, ca)}</div>"
                + (f"<div class='note' data-a='in' data-d='.9' style='--c:{GOLD}'>Líder: {V.esc(lead['team'])} con {lead['pts']} puntos</div>" if lead else "")
                + f"<div class='verdict' data-a='pop' data-d='1.3'>{gap} puntos de distancia entre los dos</div>")
        say = _pick(k + "t", [f"Arranquemos por la tabla: {H} va {ordn(hf['pos'])}, con {hf['pts']} puntos, y {A} va {ordn(af['pos'])}, con {af['pts']}. "
                              f"{'O sea, están pegaditos.' if gap <= 3 else f'Hay {gap} puntos de diferencia, que no es poquito.'}",
                              f"¿Cómo están en la tabla? {H}, {ordn(hf['pos'])} con {hf['pts']}. {A}, {ordn(af['pos'])} con {af['pts']}. "
                              f"{'Nada los separa, prácticamente.' if gap <= 3 else f'{gap} puntos de distancia, ojo.'}"])
        playoff = re.search(r"playoff|semifinal|final|cuadrangular|liguilla|quarter", d.get("fase") or "", re.I)
        if playoff:          # the regular-season table, said as such: today they play the knock-out phase
            say = _pick(k + "t", [f"Pa' que te ubiqués: en el todos contra todos, {H} terminó {ordn(hf['pos'])}, con {hf['pts']} puntos, y {A} {ordn(af['pos'])}, con {af['pts']}.",
                                  f"Repasemos cómo llegaron: {A} cerró el todos contra todos {ordn(af['pos'])}, con {af['pts']} puntos, y {H} {ordn(hf['pos'])}, con {hf['pts']}."])
        out.append((P(f"0{n} · la tabla" + (" · todos contra todos" if playoff else ""),
                      "Cómo llegaron" if playoff else "Qué se juegan", body, say), 6.5, "slide", say))
        n += 1
    # 02-03 la forma
    for e, c, side in ((h, ch, "casa"), (a, ca, "fuera")):
        f = e["forma"]
        chips = "".join(f"<div class='chip {r}' data-a='pop' data-d='{.3 + i * .08:.2f}'>{r}</div>" for i, r in enumerate(f))
        v, em, de = f.count("V"), f.count("E"), f.count("D")
        mood = ("en racha" if v >= 6 else "en crisis" if de >= 6 or v == 0 else "de empate en empate" if em >= 5 and v <= 3
                else "sólido" if v >= 4 and de <= 2 else "irregular")
        body = (f"<div class='lbl' data-a='in' data-d='.2'>Últimos {len(f)} partidos de liga</div>"
                f"<div style='display:flex;gap:12px;flex-wrap:wrap;margin-top:16px'>{chips}</div>{_curve(e['curva'], c)}")
        g, ee, dd = (pl(v, "victoria").replace("1 victoria", "una"), pl(em, "empate").replace("1 empate", "uno"),
                     pl(de, "derrota").replace("1 derrota", "una"))
        otro = side == "fuera"          # the second team gets other words, so the two scenes never sound the same
        say = {"en racha": (f"Y {e['nombre']} no se queda atrás: {v} victorias en los últimos {len(f)}. Está encendido."
                            if otro else f"¿Y cómo llega {e['nombre']}? Volando: de los últimos {len(f)}, ganó {v}. ¿Quién lo frena?"),
               "en crisis": f"{e['nombre']}, en cambio, viene golpeado: solo {g} en los últimos {len(f)}. Necesita reaccionar ya.",
               "de empate en empate": f"{e['nombre']} viene de empate en empate, ¿sí ves? {em} empates en los últimos {len(f)}. ¿Hoy se suelta?",
               "sólido": (f"{e['nombre']} también llega bien parado: ganó {v} de los últimos {len(f)} y perdió apenas {de}."
                          if otro else f"¿Y cómo llega {e['nombre']}? Bien, la verdad: de los últimos {len(f)} ganó {v} y solo perdió {de}."),
               }.get(mood, f"{e['nombre']} viene irregular: {g}, {ee} y {dd} en los últimos {len(f)}. Un día sí, otro no.")
        out.append((P(f"0{n} · su momento", f"{e['nombre']}: {mood}", body, say), 6.5, "slide", say))
        n += 1
    # 04 factor campo
    hc, af_ = h["casa"], a["fuera"]
    body = (f"<div class='row lbl' data-a='in' data-d='.2' style='justify-content:space-between'><span style='color:{ch}'>{V.esc(H)} en casa · "
            f"{hc['v']}V {hc['e']}E {hc['d']}D</span><span style='color:{ca}'>{V.esc(A)} fuera · {af_['v']}V {af_['e']}E {af_['d']}D</span></div>"
            + _vsbar("Puntos por partido", round(hc["ppg"], 2), round(af_["ppg"], 2), ch, ca, .4)
            + _vsbar("Goles a favor por partido", round(hc["gf"], 2), round(af_["gf"], 2), ch, ca, .7)
            + _vsbar("Goles en contra por partido", round(hc["gc"], 2), round(af_["gc"], 2), ch, ca, 1.0)
            + f"<div class='note' data-a='in' data-d='1.4' style='--c:{ca}'><span class='big' style='font-size:64px;color:{ca}'>"
              f"{af_['v']}/{af_['pj']}</span> {V.esc(A)} ganó {af_['v']} de sus {af_['pj']} salidas</div>")
    say = _pick(k + "c", [f"Mirá, ve: en su casa, {H} ganó {hc['v']} de {hc['pj']}. Y {A}, de visitante, ganó {af_['v']} de {af_['pj']}.",
                          f"Y aquí pesa la localía: {H} ganó {hc['v']} de sus {hc['pj']} partidos en casa, y {A} se trajo {af_['v']} victorias de {af_['pj']} salidas."])
    out.append((P(f"0{n} · casa vs fuera", "El factor campo", body, say), 7.0, "slide", say))
    n += 1
    # 05 goles
    body = (_vsbar("Goles a favor por partido", round(h["gf"], 2), round(a["gf"], 2), ch, ca, .3)
            + _vsbar("Goles en contra por partido", round(h["gc"], 2), round(a["gc"], 2), ch, ca, .6)
            + _vsbar("Partidos sin recibir gol", h["vallas"], a["vallas"], ch, ca, .9, 0))
    if d.get("xg") and not safe:
        xh, xa = d["xg"]
        body += (f"<div class='card' data-a='in' data-d='1.3' style='margin-top:30px;border-color:{GOLD}'>"
                 f"<div class='kick'>Nuestro cálculo: goles esperados hoy</div><div class='row' style='margin-top:14px;justify-content:space-around'>"
                 f"<div style='text-align:center'><div class='big' style='font-size:120px;color:{ch}' data-a='count' data-v='{xh}' data-dec='2' data-d='1.5'>0</div>"
                 f"<div class='lbl'>{V.esc(H)}</div></div><div style='text-align:center'><div class='big' style='font-size:120px;color:{ca}' "
                 f"data-a='count' data-v='{xa}' data-dec='2' data-d='1.6'>0</div><div class='lbl'>{V.esc(A)}</div></div></div>"
                 f"<div class='lbl' style='margin-top:10px;text-align:center'>Ataque de cada uno × defensa del rival × casa o fuera</div></div>")
        say = (f"{H} mete {_hablado(h['gf'])} por partido, y {A}, {_hablado(a['gf'])}. "
               + (f"Con eso, nuestro cálculo les da a los dos lo mismo: {_hablado(xh, 'gol esperado', 'goles esperados')} cada uno."
                  if _hablado(xh) == _hablado(xa) else
                  f"Con eso, nuestro cálculo le da a {H} {_hablado(xh, 'gol esperado', 'goles esperados')}, y a {A}, {_hablado(xa, 'gol esperado', 'goles esperados')}."))
    else:
        say = (f"{H} mete {_hablado(h['gf'])} por partido y le hacen {_hablado(h['gc'])}. "
               f"{A} mete {_hablado(a['gf'])} y recibe {_hablado(a['gc'])}.")
    out.append((P(f"0{n} · ataque y defensa", "Goles", body, say), 7.5, "slide", say))
    n += 1
    # 06 remates
    sh, sa = h["stats"], a["stats"]
    if sh.get("n", 0) >= 4 and sa.get("n", 0) >= 4 and sh.get("a_puerta") is not None and sa.get("a_puerta") is not None:
        body = (_vsbar("Remates a puerta por partido", round(sh["a_puerta"], 1), round(sa["a_puerta"], 1), ch, ca, .3, 1)
                + _vsbar("Remates por partido", round(sh["remates"] or 0, 1), round(sa["remates"] or 0, 1), ch, ca, .6, 1)
                + _vsbar("Posesión (%)", round(sh["posesion"] or 0), round(sa["posesion"] or 0), ch, ca, .9, 0)
                + _vsbar("Córners por partido", round(sh["corners"] or 0, 1), round(sa["corners"] or 0, 1), ch, ca, 1.2, 1))
        more = H if sh["a_puerta"] >= sa["a_puerta"] else A
        say = (_pick(k + "r", ["Pilas con este dato: ", "Ojo: ", "Ombe, mirá esto: "])
               + f"el que más llega es {more}, con {_hablado(max(sh['a_puerta'], sa['a_puerta']), 'tiro al arco', 'tiros al arco')} por partido.")
        out.append((P(f"0{n} · peligro real", "Remates", body, say), 6.5, "slide", say))
        n += 1
    # 07 cara a cara
    if d.get("h2h"):
        rows = "".join(f"<div class='note' data-a='in' data-d='{.3 + i * .18:.2f}' style='--c:{GOLD};justify-content:space-between'>"
                       f"<span class='lbl'>{g['fecha']}</span><span>{V.esc(g['local'])}</span>"
                       f"<span class='big' style='font-size:56px;color:{LIME};white-space:nowrap;flex:none'>{g['marcador']}</span><span>{V.esc(g['visita'])}</span></div>"
                       for i, g in enumerate(d["h2h"]))
        last = d["h2h"][0]
        say = (f"¿Y la última vez que se vieron? {last['local']} {last['marcador'].replace('-', ' a ')} {last['visita']}."
               + (" Ninguno se dejó." if last['marcador'].split('-')[0] == last['marcador'].split('-')[-1] else ""))
        out.append((P(f"0{n} · historial", "Cara a cara", rows, say), 6.0, "slide", say))
        n += 1
    # 08 la clave
    for e, c in ((h, ch), (a, ca)):
        g = e["goleadores"]
        if not g:
            continue
        top = g[0]
        rest = "".join(f"<div class='note' data-a='in' data-d='{1.0 + i * .2:.2f}' style='--c:{c}'>{V.esc(x['jugador'])}: "
                       f"{x['goles']} goles</div>" for i, x in enumerate(g[1:3]))
        body = (f"<div class='row' style='align-items:center' data-a='in' data-d='.2'>"
                f"<div data-a='pop' data-d='.3'>{circle(e['nombre'], 300, c, top['jugador'])}</div>"
                f"<div style='flex:1'><div class='lbl'>El goleador</div><div class='big' style='font-size:76px;text-transform:uppercase'>"
                f"{V.esc(top['jugador'])}</div><div style='display:flex;align-items:end;gap:16px;margin-top:8px'>"
                f"<span class='big' style='font-size:170px;color:{c}' data-a='count' data-v='{top['goles']}' data-d='.6'>0</span>"
                f"<span class='lbl' style='font-size:40px;margin-bottom:22px'>goles</span></div>"
                f"<div class='lbl'>{top['asist']} asistencias · {top['pj']} partidos</div></div></div>{rest}"
                f"<div class='verdict' data-a='pop' data-d='1.6'>{e['ult5_gf']} goles en sus últimos 5 partidos</div>")
        ng = pl(top['goles'], 'gol').replace('gols', 'goles')
        ng = 'un gol' if top['goles'] == 1 else ng
        say = (_pick(k + e["nombre"], [f"¿Y a quién hay que mirar en {e['nombre']}? A {top['jugador']}: lleva {ng} en la liga.",
                                      f"En {e['nombre']}, el que hay que cuidar es {top['jugador']}, con {ng}.",
                                      f"La figura de {e['nombre']} es {top['jugador']}: {ng} en la liga."])
               + (" ¡Qué nota!" if top["goles"] >= 8 else ""))
        out.append((P(f"0{n} · {e['nombre']}", "La clave", body, say), 6.5, "slide", say))
        n += 1
    # 09 el modelo (never on TikTok)
    parts = [p for p in (x12 or []) if p is not None]
    if not safe and len(parts) == 3:
        ph, pd, pa = [round(float(p) * 100) for p in parts]
        seg = lambda w, c, dl: f"<div data-a='grow' data-w='{w}' data-d='{dl}' style='width:0;height:100%;background:{c}'></div>"
        body = (f"<div class='card' data-a='in' data-d='.2' style='border-color:{GOLD}'><div class='kick'>De cada 100 partidos como este</div>"
                f"<div class='row' style='justify-content:space-around;margin-top:20px'>"
                + "".join(f"<div style='text-align:center'><div class='big' style='font-size:130px;color:{c}' data-a='count' data-v='{v}' "
                          f"data-d='{.4 + i * .2:.1f}'>0</div><div class='lbl'>{V.esc(lab)}</div></div>"
                          for i, (v, c, lab) in enumerate(((ph, ch, H), (pd, '#9aa69e', 'Empate'), (pa, ca, A))))
                + f"</div><div class='bar' style='height:36px;margin-top:26px'>{seg(ph, ch, 1.0)}{seg(pd, '#5d6863', 1.2)}{seg(pa, ca, 1.4)}</div></div>"
                f"<div class='verdict' data-a='pop' data-d='1.9'>Analizamos, no recomendamos. ¿Cómo lo ves tú?</div>")
        say = (f"¿Y qué dice nuestro modelo? Que de cada cien partidos así, {H} gana {ph}, empatan {pd} y {A} se lo lleva en {pa}. "
               + _pick(k + "m", ["Pero bueno, eso es el papel; la que manda es la cancha. ¿Y vos cómo lo ves? Contame.",
                                 "Eso dicen los números, pero el fútbol es fútbol. ¿Vos qué decís? Te leo en los comentarios.",
                                 "Ahora, vos sabés que en el fútbol todo puede pasar. ¿Quién gana para vos? Contame abajo."]))
        out.append((P(f"0{n} · el modelo", "Lo que espera", body, say), 8.0, "punch", say))
    else:
        q = f"¿Quién se lo lleva: {H} o {A}? Te leo en comentarios."
        body = f"<div class='verdict' data-a='pop' data-d='.3' style='font-size:60px;padding:60px'>{q}</div>"
        out.append((P(f"0{n} · tu turno", "¿Y tú?", body, q), 5.0, "punch", q))
    return out


def caption(d: dict, x12: list | None = None, safe: bool = False) -> str:
    """Post text in the same order as the video: hook question, the facts, the model, the question back."""
    h, a = d["equipos"]
    H, A = d["home"], d["away"]
    lines = [f"{H.upper()} - {A.upper()} | La previa completa", ""]
    if h["fila"] and a["fila"] and h["liga_id"] == a["liga_id"]:
        lines.append(f"{H} llega {h['fila']['pos']}º con {h['fila']['pts']} puntos; {A}, {a['fila']['pos']}º con {a['fila']['pts']}.")
    elif h["fila"] and a["fila"]:
        lines.append(f"En su liga, {H} va {h['fila']['pos']}º ({h['liga']}) y {A} {a['fila']['pos']}º ({a['liga']}).")
    lines.append(f"En casa, {H} suma {h['casa']['v']} victorias en {h['casa']['pj']}. Fuera, {A} ganó {a['fuera']['v']} de {a['fuera']['pj']}.")
    if h["goleadores"] and a["goleadores"]:
        lines.append(f"Goleadores: {h['goleadores'][0]['jugador']} ({h['goleadores'][0]['goles']}) y "
                     f"{a['goleadores'][0]['jugador']} ({a['goleadores'][0]['goles']}).")
    parts = [p for p in (x12 or []) if p is not None]
    if not safe and len(parts) == 3:
        ph, pd, pa = [round(float(p) * 100) for p in parts]
        lines += ["", f"Nuestro modelo: de cada 100 partidos como este, {H} gana {ph}, hay {pd} empates y {A} gana {pa}.",
                  "", "Analizamos, no recomendamos. ¿Cómo lo ves tú? 👇"]
    else:
        lines += ["", "¿Quién se lo lleva? Te leo en comentarios 👇"]
    return "\n".join(lines)


def prueba(home: str | None = None, away: str | None = None, safe: bool = False) -> str:
    """Renders a complete preview WITH the voice, without publishing anything. Today's most famous match (from the
    site's feed) or the one given. Returns the video path and opens it."""
    import shutil
    import time as _t
    import goldglitch_social as S
    S.load_env()
    now = datetime.now(TZ)
    facts = S.signed("/api/social/feed", {})
    if home and away:
        rows = [r for r in facts.get("upcoming") or [] if norm(r.get("home")) == norm(home) and norm(r.get("away")) == norm(away)]
        r = rows[0] if rows else {"home": home, "away": away}
        d = build(r["home"], r["away"], r.get("kickoffAt"), now)
        got = (r, d) if d else None
    else:
        got = S.previa_match(facts, now)
    if not got:
        raise SystemExit("No encontré un partido con datos suficientes para la previa.")
    r, d = got
    print(f"La previa completa (prueba, no se publica): {r['home']} vs {r['away']} — {d.get('competicion')}")
    V = _V()
    V.set_safe(safe)
    V.set_look("previa")
    x12 = None if safe else (r.get("x12") if isinstance(r.get("x12"), list) else None)
    tag = "prueba_previa_" + _t.strftime("%H%M%S")
    video = V.reel_video(scenes(d, x12, safe=safe), tag)
    out = os.path.join(HERE, "redes_salida", f"{tag}.mp4")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    shutil.copy(video, out)
    print("\nTexto del post:\n" + caption(d, x12, safe=safe))
    print(f"\nVideo: {out}")
    try:
        os.startfile(out)          # Windows: open it in the video player
    except Exception:
        pass
    return out


if __name__ == "__main__":
    import sys
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--prueba" in sys.argv:
        prueba(*(args[:2] if len(args) >= 2 else []), safe="--tiktok" in sys.argv)
    elif len(args) >= 2:
        print(json.dumps(build(args[0], args[1]), ensure_ascii=False, indent=1, default=str)[:6000])
