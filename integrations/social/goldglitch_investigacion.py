"""INVESTIGACIÓN ANTES DE HABLAR — cada pieza sale de un expediente de hechos comprobados, o no sale.

Para una historia de la pauta (o un partido) arma un expediente:
  1. hechos calculados  de la base propia de SQPC (data/sqpc.db: football-data, ESPN, Understat): forma de los últimos
                        partidos, goles a favor y en contra, local y visitante, rachas, porterías a cero, tiros y
                        posesión, goleador reciente, xG contra goles, historial entre los dos. Números exactos con su
                        periodo, calculados aquí: no los inventa ningún modelo.
  2. hechos de la web   un investigador (Claude Code con búsqueda web) trae noticias recientes con su enlace, fecha y
                        cita textual; ESTE módulo abre cada enlace y solo acepta el hecho si la página dice lo que se cita
                        (los números y los nombres tienen que estar en la página). Lo que no se comprueba se descarta.
  3. compuerta          una historia con menos de MIN_HECHOS hechos comprobados no se convierte en video.
Después de escribir, `sin_respaldo()` revisa que cada número del guion esté en el expediente o en los datos.

Guarda los expedientes en redes_dossiers.json (6 h de vigencia).
    python goldglitch_investigacion.py "Millonarios vs Santa Fe"     → expediente de prueba
"""
from __future__ import annotations

import html
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, "data", "sqpc.db")
CACHE = os.path.join(HERE, "redes_dossiers.json")
TZ = timezone(timedelta(hours=-5))
MIN_HECHOS = int(os.environ.get("REDES_MIN_HECHOS", "4"))
VIGENCIA_H = 6

FUENTES_OK = ("espn.", "bbc.", "marca.com", "as.com", "mundodeportivo.com", "sport.es", "eltiempo.com", "elespectador.com",
              "semana.com", "futbolred.com", "winsports.co", "dimayor.com.co", "transfermarkt.", "fbref.com", "uefa.com",
              "fifa.com", "premierleague.com", "laliga.com", "legaseriea.it", "bundesliga.com", "ligue1.com", "conmebol.com",
              "nytimes.com/athletic", "theathletic.com", "reuters.com", "apnews.com", "goal.com", "ole.com.ar", "record.com.mx",
              "mediotiempo.com", "skysports.com", "theguardian.com", "theanalyst.com", "optaanalyst.com", "elcolombiano.com",
              "infobae.com", "tycsports.com", "besoccer.com", "sofascore.com", "flashscore.", "whoscored.com", "rcnradio.com",
              "caracoltv.com", "bluradio.com", "antena2.com", "lfp.fr", "corrieredellosport.it", "gazzetta.it", "kicker.de",
              "estadiodeportivo.com", "abc.es", "elpais.com", "eluniversal.com", "milenio.com", "foxsports.", "dsports.",
              "x.com/", "twitter.com/")


def _n(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def _now() -> datetime:
    return datetime.now(TZ)


# ------------------------------------------------------------------------------------------------ team detection
_TEAMS: dict | None = None
ALIAS = {"inter milan": "inter", "internazionale": "inter", "bayern munich": "bayern munich", "bayern munchen": "bayern munich",
         "psg": "paris saint germain", "paris sg": "paris saint germain", "man united": "manchester united",
         "man utd": "manchester united", "man city": "manchester city", "atletico madrid": "atletico madrid",
         "atletico de madrid": "atletico madrid", "barca": "barcelona", "dim": "independiente medellin",
         "medellin": "independiente medellin", "america de cali": "america de cali", "santa fe": "independiente santa fe",
         "nacional": "atletico nacional", "atl nacional": "atletico nacional", "junior": "atletico junior",
         "tolima": "deportes tolima", "bucaramanga": "atletico bucaramanga", "pereira": "deportivo pereira",
         "pasto": "deportivo pasto", "chico": "boyaca chico fc", "aguilas": "aguilas doradas", "envigado": "envigado fc"
         }


def _teams(c: sqlite3.Connection) -> dict:
    """normalized name → (display name, table) for every team seen in the last ~400 days."""
    global _TEAMS
    if _TEAMS is not None:
        return _TEAMS
    since = (_now() - timedelta(days=400)).strftime("%Y-%m-%d")
    out: dict = {}
    for tbl, h, a in (("es_events", "home", "away"), ("matches", "home", "away")):
        try:
            for (name,) in c.execute(f"SELECT {h} FROM {tbl} WHERE date >= ? UNION SELECT {a} FROM {tbl} WHERE date >= ?", (since, since)):
                k = _n(name)
                if len(k) >= 3 and k not in out:
                    out[k] = (name, tbl)
        except sqlite3.Error:
            continue
    _TEAMS = out
    return out


def equipos(texto: str, c: sqlite3.Connection, maximo: int = 2) -> list[tuple[str, str]]:
    """The teams a text talks about, longest name first (so 'Manchester City' is not read as 'City')."""
    t = " " + _n(texto) + " "
    for a, b in sorted(ALIAS.items(), key=lambda kv: -len(kv[0])):
        if f" {b} " not in t:
            t = t.replace(f" {a} ", f" {b} ")
    found, used = [], []
    for k in sorted(_teams(c), key=len, reverse=True):
        if len(k) < 4 and k not in ("psv", "roma", "lazio"):
            continue
        if f" {k} " in t and not any(k in u for u in used):
            found.append(_teams(c)[k])
            used.append(k)
            if len(found) >= maximo:
                break
    return found


# ------------------------------------------------------------------------------------------------ computed facts
def _games(c: sqlite3.Connection, team: str, tbl: str, n: int = 40) -> list[dict]:
    if tbl == "es_events":
        rows = c.execute("SELECT date, home, away, hg, ag, league, event_id FROM es_events WHERE completed = 1 AND "
                         "hg IS NOT NULL AND (home = ? OR away = ?) ORDER BY date DESC LIMIT ?", (team, team, n)).fetchall()
    else:
        rows = c.execute("SELECT date, home, away, hg, ag, league, NULL, hs, as_, hst, ast FROM matches WHERE hg IS NOT NULL "
                         "AND (home = ? OR away = ?) ORDER BY date DESC LIMIT ?", (team, team, n)).fetchall()
    out = []
    for r in rows:
        home = r[1] == team
        gf, ga = (int(r[3]), int(r[4])) if home else (int(r[4]), int(r[3]))
        g = {"fecha": str(r[0])[:10], "rival": r[2] if home else r[1], "local": home, "gf": gf, "ga": ga, "liga": r[5],
             "event": r[6]}
        if tbl == "matches" and r[7] is not None:
            g["tiros"], g["tiros_rival"] = (r[7], r[8]) if home else (r[8], r[7])
            g["al_arco"], g["al_arco_rival"] = (r[9], r[10]) if home else (r[10], r[9])
        out.append(g)
    return out


def _pl(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def _wdl(gs: list[dict]) -> tuple[int, int, int]:
    return (sum(g["gf"] > g["ga"] for g in gs), sum(g["gf"] == g["ga"] for g in gs), sum(g["gf"] < g["ga"] for g in gs))


def _racha(gs: list[dict]) -> str | None:
    def run(pred):
        k = 0
        for g in gs:
            if not pred(g):
                break
            k += 1
        return k
    sin_perder, sin_ganar, marcando, ganando = run(lambda g: g["gf"] >= g["ga"]), run(lambda g: g["gf"] <= g["ga"]), \
        run(lambda g: g["gf"] > 0), run(lambda g: g["gf"] > g["ga"])
    if ganando >= 3:
        return f"lleva {ganando} victorias seguidas"
    if sin_perder >= 5:
        return f"lleva {sin_perder} partidos seguidos sin perder"
    if sin_ganar >= 4:
        return f"lleva {sin_ganar} partidos seguidos sin ganar"
    if marcando >= 6:
        return f"marcó en sus últimos {marcando} partidos seguidos"
    return None


def hechos_equipo(c: sqlite3.Connection, team: str, tbl: str) -> list[dict]:
    gs = _games(c, team, tbl)
    if len(gs) < 5:
        return []
    src = "base SQPC (ESPN)" if tbl == "es_events" else "base SQPC (football-data)"
    out = []
    u = gs[:10]
    w, d, l = _wdl(u)
    per = f"del {u[-1]['fecha']} al {u[0]['fecha']}"
    out.append({"dato": f"{team}: {_pl(w, 'victoria', 'victorias')}, {_pl(d, 'empate', 'empates')} y "
                        f"{_pl(l, 'derrota', 'derrotas')} en sus últimos {len(u)} partidos registrados",
                "contexto": per, "fuente": src, "tipo": "calculado"})
    gf, ga = sum(g["gf"] for g in u), sum(g["ga"] for g in u)
    out.append({"dato": f"{team} marcó {gf} goles y recibió {ga} en esos {len(u)} partidos "
                        f"({gf / len(u):.1f} a favor y {ga / len(u):.1f} en contra por partido)",
                "contexto": per, "fuente": src, "tipo": "calculado"})
    loc = [g for g in gs if g["local"]][:8]
    vis = [g for g in gs if not g["local"]][:8]
    if len(loc) >= 5 and len(vis) >= 5:
        wl, dl, ll = _wdl(loc)
        wv, dv, lv = _wdl(vis)
        out.append({"dato": f"{team} de local: {wl}-{dl}-{ll} (G-E-P) en sus últimos {len(loc)}; de visitante: "
                            f"{wv}-{dv}-{lv} en sus últimos {len(vis)}", "contexto": "últimos partidos registrados",
                    "fuente": src, "tipo": "calculado"})
    r = _racha(gs)
    if r:
        out.append({"dato": f"{team} {r}", "contexto": f"hasta el {gs[0]['fecha']}", "fuente": src, "tipo": "calculado"})
    cs = sum(g["ga"] == 0 for g in u)
    bt = sum(g["gf"] > 0 and g["ga"] > 0 for g in u)
    out.append({"dato": f"{team}: {cs} partidos sin recibir gol y {bt} con goles de ambos equipos en sus últimos {len(u)}",
                "contexto": per, "fuente": src, "tipo": "calculado"})
    # shots / possession
    try:
        if tbl == "es_events":
            ev = [g["event"] for g in u if g.get("event")]
            q = ",".join("?" * len(ev))
            rows = c.execute(f"SELECT AVG(possession), AVG(shots), AVG(sot) FROM es_team WHERE team = ? AND event_id IN ({q})",
                             [team] + ev).fetchone() if ev else None
            if rows and rows[1]:
                pos = f", {rows[0]:.0f}% de posesión" if rows[0] else ""
                out.append({"dato": f"{team} promedia {rows[1]:.1f} remates ({rows[2]:.1f} al arco){pos} en sus últimos "
                                    f"{len(ev)} partidos con estadística", "contexto": per, "fuente": src, "tipo": "calculado"})
            top = c.execute(f"SELECT player, SUM(goals) g FROM es_players WHERE team = ? AND event_id IN ({q}) GROUP BY player "
                            f"HAVING g > 0 ORDER BY g DESC LIMIT 2", [team] + ev).fetchall() if ev else []
            if top:
                out.append({"dato": f"Goleador de {team} en ese tramo: {top[0][0]} con {int(top[0][1])} goles"
                                    + (f" (le sigue {top[1][0]} con {int(top[1][1])})" if len(top) > 1 else ""),
                            "contexto": per, "fuente": src, "tipo": "calculado"})
        else:
            sh = [g for g in u if g.get("tiros") is not None]
            if len(sh) >= 5:
                t_, a_ = sum(g["tiros"] for g in sh) / len(sh), sum(g["al_arco"] or 0 for g in sh) / len(sh)
                conv = sum(g["gf"] for g in sh) / max(1, sum(g["tiros"] for g in sh)) * 100
                out.append({"dato": f"{team} promedia {t_:.1f} remates ({a_:.1f} al arco) por partido y convierte el "
                                    f"{conv:.0f}% de sus remates", "contexto": f"últimos {len(sh)} partidos", "fuente": src,
                            "tipo": "calculado"})
    except sqlite3.Error:
        pass
    # xG (Understat covers only the big-5 leagues: never for other teams, a namesake would sneak in)
    try:
        top5 = {"E0", "SP1", "I1", "D1", "F1", "eng.1", "esp.1", "ita.1", "ger.1", "fra.1"}
        k = _n(team)
        rows = []
        if any(g["liga"] in top5 for g in u):
            rows = [r for r in c.execute("SELECT date, us_home, us_away, hg, ag, xg_h, xg_a FROM us_matches WHERE "
                                         "is_result = 1 ORDER BY date DESC LIMIT 4000")
                    if k in (_n(r[1]), _n(r[2])) or (len(k) > 5 and (k in _n(r[1]) or k in _n(r[2])))][:10]
        if len(rows) >= 6:
            g = xg = 0.0
            for r in rows:
                home = k == _n(r[1]) or k in _n(r[1])
                g += (r[3] if home else r[4]) or 0
                xg += (r[5] if home else r[6]) or 0
            out.append({"dato": f"{team}: {g:.0f} goles con {xg:.1f} de xG en sus últimos {len(rows)} partidos de liga "
                                f"({'por encima' if g > xg else 'por debajo'} de lo esperado)",
                        "contexto": "goles esperados", "fuente": "Understat (en la base SQPC)", "tipo": "calculado"})
    except sqlite3.Error:
        pass
    return out


def hechos_cara_a_cara(c: sqlite3.Connection, a: tuple[str, str], b: tuple[str, str]) -> list[dict]:
    if a[1] != b[1]:
        return []
    gs = [g for g in _games(c, a[0], a[1], 400) if g["rival"] == b[0]][:8]
    if len(gs) < 2:
        return []
    w, d, l = _wdl(gs)
    last = gs[0]
    res = f"{last['gf']}-{last['ga']}" if last["local"] else f"{last['ga']}-{last['gf']}"
    return [{"dato": f"Entre {a[0]} y {b[0]}: {w} victorias de {a[0]}, {d} empates y {l} de {b[0]} en los últimos "
                     f"{len(gs)} cruces registrados; el último, el {last['fecha']}, terminó {res}",
             "contexto": "historial directo", "fuente": "base SQPC", "tipo": "calculado"}]


# ------------------------------------------------------------------------------------------------ web facts
RESEARCHER = """Eres el investigador de un medio serio de análisis de fútbol. Antes de que alguien escriba un guion,
reúnes HECHOS comprobables sobre la historia que te dan: lesiones y bajas, sanciones, cambios de DT, declaraciones,
récords, contexto del torneo, resultados recientes. Reglas:
- Busca en la web (WebSearch) y abre las páginas (WebFetch). Solo medios serios o sitios oficiales (ESPN, BBC, Marca,
  AS, El Tiempo, El Espectador, Win Sports, Dimayor, UEFA, ligas y clubes oficiales, Transfermarkt, FBref, Opta Analyst).
- Cada hecho lleva: el enlace exacto de la página donde lo leíste, la fecha de publicación y una CITA TEXTUAL corta
  (copiada tal cual de la página, en su idioma) que lo demuestre. Si no lo leíste en una página, no lo incluyas.
- Nada de rumores, nada de apuestas ni cuotas, nada de opiniones sin respaldo, nada de páginas de pronósticos.
- Prefiere lo de los últimos 7 días. Máximo 8 hechos.
Responde: {"hechos": [{"dato": "el hecho en español, con su número si lo tiene", "url": "...", "fecha": "AAAA-MM-DD",
"cita": "texto literal de la página"}], "resumen": "en 2 frases, qué está pasando de verdad"}"""


def _fetch(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers={"user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131 Safari/537.36",
                                               "accept-language": "es,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(3_000_000).decode("utf-8", "ignore")
    raw = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw)
    return _n(html.unescape(re.sub(r"<[^>]+>", " ", raw)))


def comprobar(h: dict) -> tuple[bool, str]:
    """Open the page and check that it says what is quoted: the quote (most of its words, in order) or every number
    of the fact plus a proper name. Returns (ok, why)."""
    url = str(h.get("url") or "")
    if not url.startswith("http"):
        return False, "sin enlace"
    if not any(d in url.lower() for d in FUENTES_OK) and not re.search(r"\.(club|com|co|es)/", url.lower()):
        return False, "fuente no reconocida"
    try:
        page = _fetch(url)
    except Exception as e:
        return False, f"no abre ({str(e)[:60]})"
    cita = _n(h.get("cita"))
    if len(cita) >= 25:
        words = cita.split()
        for size in (len(words), max(6, int(len(words) * 0.6))):
            for i in range(0, len(words) - size + 1):
                if " ".join(words[i:i + size]) in page:
                    return True, "cita encontrada"
    nums = re.findall(r"\d+(?:[.,]\d+)?", str(h.get("dato") or ""))
    names = [w for w in re.findall(r"\b[A-ZÁÉÍÓÚÑ][\wáéíóúñ]{3,}", str(h.get("dato") or ""))]
    if nums and all(_n(x) in page for x in nums) and any(_n(x) in page for x in names):
        return True, "números y nombre en la página"
    return False, "la página no dice lo citado"


def hechos_web(hist: dict, teams: list[tuple[str, str]], log=print) -> tuple[list[dict], list[dict]]:
    try:
        import goldglitch_claude_cli as CLI
        if not CLI.available():
            return [], []
        task = (f"Hoy es {_now():%Y-%m-%d}. Historia: {hist.get('titular')}\nPor qué hoy: {hist.get('por_que_hoy') or ''}\n"
                f"Equipos: {', '.join(t[0] for t in teams) or '—'}\nFuentes que ya trae: {json.dumps(hist.get('fuentes') or [], ensure_ascii=False)}")
        r = CLI.ask_json_web(RESEARCHER, task, timeout=600)
    except Exception as e:
        log(f"  investigación web no disponible ({str(e)[:120]})")
        return [], []
    ok, bad = [], []
    for h in (r.get("hechos") or [])[:8]:
        good, why = comprobar(h)
        (ok if good else bad).append({"dato": str(h.get("dato") or "")[:300], "contexto": str(h.get("fecha") or ""),
                                      "fuente": str(h.get("url") or ""), "tipo": "web comprobado" if good else "descartado",
                                      "motivo": why})
    return ok, bad


# ------------------------------------------------------------------------------------------------ the dossier
def _load() -> dict:
    try:
        return json.load(open(CACHE, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def expediente(hist: dict | None, texto: str = "", log=print, web: bool = True) -> dict:
    """The facts a piece may state. ok=False means: not enough checked facts, do not make this video."""
    hist = hist or {"titular": texto}
    key = _n((hist.get("id") or "") + " " + (hist.get("titular") or texto))[:120]
    cache = _load()
    hit = cache.get(key)
    if hit and time.time() - hit.get("ts", 0) < VIGENCIA_H * 3600:
        return hit
    hechos, teams = [], []
    if os.path.exists(DB):
        c = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=20)
        try:
            blob = " ".join(str(hist.get(k) or "") for k in ("titular", "partido_hoy", "debate", "dato")) + " " + texto
            teams = equipos(blob, c)
            for t in teams:
                hechos += hechos_equipo(c, *t)
            if len(teams) == 2:
                hechos += hechos_cara_a_cara(c, teams[0], teams[1])
        except sqlite3.Error as e:
            log(f"  investigación: base SQPC no disponible ({e})")
        finally:
            c.close()
    web_ok, web_bad = hechos_web(hist, teams, log) if web else ([], [])
    hechos += web_ok
    exp = {"ts": time.time(), "titular": hist.get("titular") or texto, "equipos": [t[0] for t in teams],
           "hechos": hechos, "descartados": web_bad, "ok": len(hechos) >= MIN_HECHOS,
           "regla": ("Estos son los ÚNICOS hechos que el guion puede afirmar (además de los números del modelo que vienen "
                     "en los datos). Cada número que digas tiene que estar aquí, con su contexto. Si un hecho no está, no "
                     "lo digas. Nada de opiniones de hincha: análisis.")}
    cache[key] = exp
    cache = dict(sorted(cache.items(), key=lambda kv: kv[1].get("ts", 0))[-80:])
    try:
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
    log(f"  investigación: {len(hechos)} hechos comprobados ({len(web_ok)} de la web, {len(web_bad)} descartados)"
        f" sobre {', '.join(exp['equipos']) or 'la historia'}")
    return exp


IGNORAR = {"18", "90", "100", "2025", "2026", "2027", "1", "2", "3"}


def _variantes(n: str) -> set[str]:
    """Ways the same figure can be written: 0.934 → 93, 93.4, 93,4; 1029 → 1.029; 90.9 → 91."""
    out = {n, n.replace(".", ","), n.replace(",", ".")}
    try:
        x = float(n.replace(",", "."))
    except ValueError:
        return out
    vals = [x]
    if 0 < x < 1:
        vals.append(x * 100)                       # model probabilities are fractions, scripts say percent
    for v in vals:
        for r in (str(int(round(v))), str(int(v)), f"{v:.1f}", f"{v:.1f}".replace(".", ",")):
            out.add(r)
        if v >= 1000 and v == int(v):
            out.add(f"{int(v):,}".replace(",", "."))
    return out


def sin_respaldo(texto: str, *fuentes) -> list[str]:
    """Numbers in the script that appear nowhere in the dossier or the data (small counts and years excepted)."""
    blob = json.dumps(fuentes, ensure_ascii=False, default=str)
    pool: set[str] = set()
    for n in re.findall(r"\d+(?:[.,]\d+)?", blob):
        pool |= _variantes(n)
    clean = re.sub(r"https?://\S+|#\w+|\b\d{1,2}:\d{2}\b", " ", texto)
    falt = []
    for n in set(re.findall(r"\b\d{1,3}(?:\.\d{3})+\b|\b\d+(?:[.,]\d+)?\b", clean)):
        if n in IGNORAR:
            continue
        cands = {n, n.replace(".", "")} if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", n) else {n}
        if not any(c in pool or c in IGNORAR for c in cands):
            falt.append(n)
    return sorted(falt)


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "Millonarios vs Santa Fe"
    e = expediente({"titular": q}, log=print, web="--web" in sys.argv)
    print(json.dumps(e, ensure_ascii=False, indent=1))
