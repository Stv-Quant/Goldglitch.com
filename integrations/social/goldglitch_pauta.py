"""La pauta del día: investigación ANTES de crear. Ninguna pieza propia sale si no nace de una historia de aquí.

Cada mañana (y otra vez a mediodía) el investigador arma 3 a 5 historias de fútbol de las que la gente está hablando HOY:
  - qué se busca (Google Trends por país, con tráfico), qué se publica (titulares de ESPN) y lo que nuestros agentes
    vieron en las redes (sin contar nuestro propio contenido);
  - para cada historia: por qué importa hoy, la pregunta que divide a los hinchas, las dos posturas, y el DATO REAL que
    la respalda (rachas de sqpc.db, el partido de hoy y su probabilidad) — el dato apoya, nunca es el gancho;
  - aprende de lo publicado: qué piezas pasaron del doble de la mediana de su red a las 24 h (se repite su estructura
    con otra noticia) y cuáles murieron (no se repite su estructura).

Con Claude Code (plan Pro) el investigador busca en la web; sin él, la pauta sale de las tendencias y titulares.

    python goldglitch_pauta.py            # muestra la pauta de hoy (la arma si no existe)
    python goldglitch_pauta.py --forzar   # la vuelve a armar
"""
from __future__ import annotations

import json
import os
import re
import statistics
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
PAUTA = os.path.join(HERE, "redes_pauta.json")
METRICS = os.path.join(HERE, "redes_metricas_redes.json")
TZ = timezone(timedelta(hours=-5))
REFRESH_H = 5                       # the pauta is rebuilt if it is older than this (news move during the day)
NETS = ("tiktok", "instagram", "facebook", "youtube")
FORMATS = ("reel", "pregunta", "meme", "noticia", "sabias_que", "mito_dato")

# Brand clichés that turned every piece into the same piece. They may close a video, never open it.
CLICHES = re.compile(r"\b(corazonada\w*|parche|lo sent[ií]|una probabilidad no es certeza|el dato que nadie mira|"
                     r"el modelo le da|seg[uú]n el modelo)\b", re.I)
PCT = re.compile(r"\d{1,3}\s?(%|por ciento)")

FOOTBALL = re.compile(
    r"\b(f[uú]tbol|futbol|soccer|gol\w*|partido|liga|copa|champions|libertadores|sudamericana|premier|laliga|serie a|"
    r"bundesliga|ligue|selecci[oó]n|dt|t[eé]cnico|entrenador|fichaje|refuerzo|lesi[oó]n|lesionad\w*|convocad\w*|"
    r"cl[aá]sico|derbi|final|semifinal|cuadrangular\w*|descenso|hinchas?|estadio|penal\w*|fc|cf|"
    r"am[eé]rica|nacional|millonarios|junior|medell[ií]n|santa fe|once caldas|cali|tolima|pereira|bucaramanga|"
    r"real madrid|barcelona|bar[cç]a|atl[eé]tico|city|united|liverpool|arsenal|chelsea|tottenham|psg|bayern|"
    r"inter|milan|juventus|napoli|boca|river|flamengo|palmeiras|messi|cristiano|mbapp[eé]|haaland|yamal|vin[ií]cius|"
    r"bellingham|luis d[ií]az|james|falcao|cuadrado)\b", re.I)


def now_co() -> datetime:
    return datetime.now(TZ)


def load(path: str, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path: str, data) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


# ---------------------------------------------------------------------------------------------------- similarity
def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c))


_STOP = set("el la los las un una unos unas de del al a y o u en con por para que se su sus lo le les es son mas muy "
            "hoy esto este esta ese esa como cuando donde quien cual pero sin sobre entre ya no si mi tu te me nos "
            "the of and to in on vs".split())


def tokens(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9ñ]{3,}", _norm(s)) if w not in _STOP}


def similarity(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def too_similar(text: str, previous: list[str], threshold: float = 0.45) -> str | None:
    """The previous angle this one copies (Jaccard over content words), or None."""
    for p in previous:
        if p and similarity(text, p) >= threshold:
            return p
    return None


def hook_problem(hook: str) -> str | None:
    """Why a hook is not allowed to open a researched piece (None = fine)."""
    if not hook:
        return None
    if PCT.search(hook):
        return "el gancho abre con un porcentaje (murieron en la muestra: el porcentaje va dentro, no en el gancho)"
    if CLICHES.search(hook):
        return f"el gancho usa una muletilla de marca ('{CLICHES.search(hook).group(0)}'): va al cierre, no al gancho"
    return None


# ---------------------------------------------------------------------------------------------------- learning
def _num(v) -> float | None:
    if v is None:
        return None
    s = str(v).strip().lower().replace(" ", "")
    m = re.fullmatch(r"([\d.,]+)(k|mil|m)?", s)
    if not m:
        return None
    x = m.group(1)
    if m.group(2):
        x = float(x.replace(",", "."))
        return x * (1_000_000 if m.group(2) == "m" else 1000)
    return float(x.replace(".", "").replace(",", ""))


def performance(rows: list[dict] | None = None) -> dict:
    """Per-network medians plus the pieces that took off and the ones that died. Each piece counts once (its best
    reading), because the agents read the same post several times."""
    rows = load(METRICS, []) if rows is None else rows
    best: dict[tuple, dict] = {}
    for r in rows or []:
        red = r.get("red")
        title = " ".join(str(r.get("publicacion") or "").split())
        v = _num(r.get("vistas"))
        if red not in NETS or not title or v is None:
            continue
        k = (red, _norm(title)[:28])
        if k not in best or v > best[k]["vistas"]:
            best[k] = {"red": red, "publicacion": title[:120], "vistas": v, "likes": _num(r.get("likes")) or 0,
                       "comentarios": _num(r.get("comentarios")) or 0, "fecha": r.get("fecha")}
    out: dict = {"medianas": {}, "despegaron": [], "murieron": []}
    for net in NETS:
        vals = [x for x in best.values() if x["red"] == net]
        if len(vals) < 4:
            continue
        med = statistics.median(x["vistas"] for x in vals)
        out["medianas"][net] = med
        top = sorted(vals, key=lambda x: -x["vistas"])
        out["despegaron"] += [x | {"veces_mediana": round(x["vistas"] / max(med, 1), 1)} for x in top
                              if x["vistas"] >= max(2 * med, 150)][:4]
        out["murieron"] += [x for x in top[::-1] if x["vistas"] <= med * 0.5][:3]
    return out


# ---------------------------------------------------------------------------------------------------- sources
def _traffic(t: str) -> int:
    m = re.match(r"([\d.,]+)\s*(k|mil|m)?", str(t or "").lower().replace("+", ""))
    if not m:
        return 0
    x = float(m.group(1).replace(",", "").replace(".", "")) if not m.group(2) else float(m.group(1).replace(",", "."))
    return int(x * (1000 if m.group(2) in ("k", "mil") else 1_000_000 if m.group(2) == "m" else 1))


GEO_MARKET = {"Colombia": "CO", "México": "MX", "Argentina": "AR", "España": "ES", "EE. UU.": "US"}


OTHER_SPORTS = re.compile(r"\b(nba|nfl|nhl|mlb|lebron|embiid|curry|lakers|celtics|knicks|nuggets|76ers|sixers|warriors|"
                          r"bulls|heat|bucks|super bowl|touchdown|tenis|f1|f[oó]rmula|ufc|boxeo)\b", re.I)


def football_trends(data: dict) -> list[dict]:
    """Searches that are about football, biggest first, with the news behind them."""
    out = []
    for country, items in (data.get("google") or {}).items():
        for t in items or []:
            text = " ".join([t.get("busqueda", "")] + list(t.get("noticias") or []))
            if FOOTBALL.search(text) and not OTHER_SPORTS.search(text):
                out.append({"busqueda": t.get("busqueda"), "trafico": t.get("trafico"), "n": _traffic(t.get("trafico")),
                            "pais": country, "mercado": GEO_MARKET.get(country, "LATAM"),
                            "noticias": list(t.get("noticias") or [])[:2]})
    return sorted(out, key=lambda x: -x["n"])


def inputs(facts: dict | None, log=print) -> dict:
    """Everything the researcher looks at (all real, nothing invented)."""
    try:
        import goldglitch_trends as T
        data = T.get(log)
    except Exception as e:
        log(f"  pauta: tendencias no disponibles: {e}")
        data = {}
    facts = facts or {}
    up = [r for r in facts.get("upcoming") or [] if isinstance(r, dict)]
    import goldglitch_foco as F
    fo = F.foco(up)
    up = F.ordenar(up, fo)                    # Champions days: its matches first, so they are always in the material
    try:
        import goldglitch_rachas as RA
        rachas = RA.compute(up)
    except Exception:
        rachas = []
    seen = {}
    try:
        import goldglitch_social_computer as C
        seen = C.trend_brief()
        # our own content comes back to us from the algorithm: it is not a trend
        for k, v in list(seen.items()):
            seen[k] = [x for x in v if not re.search(r"modelo|egg|goldglitch|corazonada|acierto", _norm(x))]
    except Exception:
        pass
    return {"busquedas_futbol": football_trends(data)[:14],
            "titulares_futbol": [f"{a.get('liga')}: {a.get('titular')} — {a.get('resumen', '')[:140]}"
                                 for a in (data.get("futbol") or [])[:20]],
            "visto_en_redes": seen,
            "partidos_de_hoy": [{k: r.get(k) for k in ("matchId", "league", "home", "away")} | {
                "pick": r.get("label"), "p": r.get("p"),
                "hora": datetime.fromtimestamp(float(r.get("kickoffAt") or 0) / 1000, TZ).strftime("%H:%M")
                if r.get("kickoffAt") else ""} for r in up[:24]],
            "rachas_reales": [f"{x['equipo']}: {x['texto']} (hoy vs {x['rival']}, {x['league']})" for x in rachas[:12]],
            "rendimiento": performance(),
            "foco_del_dia": fo["texto"],
            "sorpresas_del_dia": sorpresas(facts),
            "libro_del_nicho": _niche()}


def _niche() -> dict:
    try:
        import goldglitch_nicho as N
        return N.brief()
    except Exception:
        return {}


# ---------------------------------------------------------------------------------------------------- research
RESEARCHER = """Eres el JEFE DE INVESTIGACIÓN de EGG (Goldglitch Stats), una cuenta de datos de fútbol en español para
TikTok, Instagram, Facebook y YouTube Shorts. Tu trabajo NO es promocionar el modelo: es encontrar las historias de fútbol
de las que la gente está hablando HOY y que dan para un video que alguien comenta, guarda o manda a un amigo.

Cómo investigas:
1. Mira las búsquedas en tendencia (con su tráfico), los titulares y lo visto en redes. Si puedes, busca en la web para
   confirmar el hecho, encontrar el ángulo que divide a los hinchas y un dato concreto (cifra, racha, récord) con su fuente.
2. Elige 3 a 5 historias DISTINTAS entre sí (no dos del mismo equipo), priorizando: lo que más se busca hoy en Colombia y
   Latinoamérica, polémicas y debates (fichajes, lesiones, DT en duda, clásicos, finales, récords), y partidos grandes de hoy.
3. Para cada una: la pregunta que divide (dos posturas reales que la gente defiende), y el dato que la respalda. Prefiere
   los datos de "rachas_reales" y "partidos_de_hoy" (son nuestros, verificados); si usas una cifra de la web, pon la fuente.
4. PLANEA LA PRODUCCIÓN con "libro_del_nicho": sus "mecanicas_virales" vienen de Shorts de CUALQUIER tema con millones
   de vistas (qué hace que algo llegue a millones) y el resto, del nicho de fútbol y datos. Para cada
   historia elige la estructura, el tipo de gancho, la duración y las técnicas de animación que mejor la cuentan, y
   nombra la referencia (un video del libro) cuya FORMA se sigue. Nunca copies su contenido.
5. Si el material trae "foco_del_dia", mándalo él: los días de Champions League, la mayoría de historias (3 o 4 de 5) son
   de la Champions y llevan "franja":"dia"; 1 o 2 son de la Liga BetPlay u otras ligas de la noche, con "franja":"noche".
   Los demás días, "franja":"todo".
6. "sorpresas_del_dia" son resultados que nuestro modelo daba casi imposibles y pasaron (ej. 3 de cada 100). Son oro:
   la más fuerte va SIEMPRE como historia (fuerza 9), contada como algo increíble ("esto pasa 3 de cada 100 veces, y
   pasó"; "ni nuestro modelo lo veía venir"), nunca como "el modelo falló" ni con tono de disculpa. Confirma el
   resultado en la web.
7. Aprende de "rendimiento": lo que "despegaron" tiene una estructura (tema del día + pregunta al público, sin porcentaje
   en el gancho); repítela con otra historia. Lo que "murieron" no se repite.
8. EL MÉTODO EGG: cada historia se cuenta con UNA palanca (pon su nombre en "palanca"): "estrella" (nombre famoso +
   hecho de las últimas 24 h), "identidad" (club o rivalidad colombiana), "amenaza" (una pérdida concreta: bajas,
   lesión, racha en riesgo), "sorpresa" (algo que pasaba pocas veces de cada 100 y pasó), "brecha" (una pregunta
   concreta que el video responde), "suspenso" (datos de menor a mayor, el más fuerte al final) o "municion" (un dato
   raro que el hincha repite en el grupo). En nuestros datos lo que más vistas trajo fue noticia + estrella o club;
   lo que menos, hablar del modelo: el modelo nunca es la historia, es la fuente del dato.
9. FÓRMULAS DE GANCHO: los "ganchos" que propongas usan fórmulas distintas entre sí, por ejemplo "¿Sabías que…?",
   "Antes de ver X, tenés que saber esto", "¿Qué es mejor: X o Y?", "Lo que nadie te está contando de…",
   "Todo el mundo dice X. Los datos dicen otra cosa.", "Adiviná: …", "Si sabés esto, sos experto en…",
   "Seguro no sabías esto de…", "Te reto: …" o "Quedate hasta el final: el último dato…". El que mira tiene que
   sentir que gana algo por quedarse (un dato para presumir), nunca dinero ni lenguaje de apuestas.

FECHAS (obligatorio): cada historia es de HOY o de AYER, o es un partido/evento de hoy o mañana. Confirma en la web la
fecha exacta del hecho (cuándo se jugó el partido, cuándo salió la noticia) y ponla en "fecha_del_hecho". Un partido que
ya se jugó NUNCA es "partido_hoy" ni se cuenta como si fuera a jugarse; "partido_hoy" solo si está en "partidos_de_hoy".
Una tendencia de búsqueda puede seguir viva días después del partido: si el hecho tiene más de un día, no sirve.
Prohibido: inventar hechos, cifras o declaraciones; apuestas, cuotas, dinero, casas de apuestas; tragedias, muertes,
violencia y política; ganchos con porcentaje; las muletillas "corazonada", "parche", "lo sentí", "según el modelo",
"una probabilidad no es certeza" (eso ya cansó). Escribe en español latino natural, como hincha que sabe de datos."""

SCHEMA = """Responde con este JSON:
{"historias":[{"id":"h1","titular":"qué pasó, en una frase","por_que_hoy":"tráfico de búsqueda / noticia / partido de hoy",
"fuentes":["titular o URL real"],"debate":"la pregunta que divide a los hinchas (máx. 14 palabras)",
"postura_a":"lo que dice un lado","postura_b":"lo que dice el otro","dato":"un dato real y concreto que aporta EGG",
"fuente_dato":"rachas_reales | partidos_de_hoy | URL","partido_hoy":"Local vs Visitante (solo si está en partidos_de_hoy) o vacío",
"fecha_del_hecho":"AAAA-MM-DD confirmada","tipo":"ya_paso | por_jugarse","franja":"dia | noche | todo",
"ganchos":["3 ganchos distintos de máx. 12 palabras, sin porcentaje ni muletillas"],
"formatos":["2 de: reel, pregunta, meme, noticia, sabias_que, mito_dato"],"redes":["tiktok","instagram","facebook","youtube"],
"mercado":"CO|MX|AR|ES|US|LATAM","fuerza":1-10,"palanca":"estrella|identidad|amenaza|sorpresa|brecha|suspenso|municion",
"plan":{"referencia":"título o URL del video del libro cuya forma se sigue","formato":"texto sobre video | animación | ranking | comparativa | ...",
"primer_segundo":"qué se ve y qué se dice en el segundo 0-1","estructura":["0-1 s ...","1-4 s ...","4-15 s ...","cierre"],
"duracion_s":n,"tecnicas":["técnicas de animación concretas: zoom de golpe, conteo de número, subtítulos palabra por palabra..."],
"por_que_funcionara":"una frase con la evidencia"}}],
"aprendizaje":"una frase: qué estructura se repite hoy por lo que despegó y qué se deja de hacer"}"""


CTX: dict = {"today": None, "games": []}      # set by build(): today's date and today's matches (our feed)
URL_DATE = re.compile(r"(20\d\d)[/-](0[1-9]|1[0-2])[/-]([0-2]\d|3[01])")


def _date(s) -> datetime | None:
    m = URL_DATE.search(str(s or ""))
    if not m:
        return None
    try:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=TZ)
    except ValueError:
        return None


def _game_today(text: str) -> str:
    """The match of today's feed this text names (both teams), or ''."""
    t = _norm(text)
    for g in CTX.get("games") or []:
        if g.get("home") and g.get("away") and _norm(g["home"]).split()[0] in t and _norm(g["away"]).split()[0] in t:
            return f"{g['home']} vs {g['away']}"
    return ""


def freshness_problem(h: dict, now: datetime | None = None) -> str | None:
    """Why a story is stale (None = fresh). A past event counts for today and yesterday; a coming one for today and
    tomorrow; a 'match today' must be in today's feed; dated sources older than 2 days sink it."""
    now = now or now_co()
    today = now.date()
    when = _date(h.get("fecha_del_hecho"))
    tipo = str(h.get("tipo") or "").lower()
    if not when:
        return "sin fecha del hecho confirmada"
    age = (today - when.date()).days
    if "jugar" in tipo or "proxim" in tipo or "próxim" in tipo:
        if not 0 <= -age <= 1:
            return f"el evento no es hoy ni mañana ({when:%Y-%m-%d})"
    elif not 0 <= age <= 1:
        return f"el hecho es del {when:%Y-%m-%d}: ya no es noticia"
    dated = [d for d in (_date(f) for f in h.get("fuentes") or []) if d]
    if dated and (today - max(dated).date()).days > 2:
        return f"las fuentes son del {max(dated):%Y-%m-%d}"
    return None


def _clean(h: dict, i: int) -> dict | None:
    from goldglitch_social_agents import BANNED
    titular = " ".join(str(h.get("titular") or "").split())[:200]
    debate = " ".join(str(h.get("debate") or "").split())[:160]
    if not titular or not debate:
        return None
    stale = freshness_problem(h)
    if stale:
        LOG(f"  pauta: descartada por fecha — {titular[:70]} ({stale})")
        return None
    partido = str(h.get("partido_hoy") or "")
    if partido and CTX.get("games") is not None:
        partido = _game_today(partido + " " + titular)      # only a match that really is in today's feed
    text = " ".join(str(h.get(k) or "") for k in ("titular", "debate", "postura_a", "postura_b", "dato"))
    if BANNED.search(text):
        return None
    hooks = [" ".join(str(g).split())[:90] for g in (h.get("ganchos") or []) if str(g).strip()]
    hooks = [g for g in hooks if not hook_problem(g) and not BANNED.search(g)][:3] or [debate]
    fmts = [f for f in (h.get("formatos") or []) if f in FORMATS] or ["reel", "pregunta"]
    redes = [n for n in (h.get("redes") or []) if n in NETS] or list(NETS)
    try:
        fuerza = max(1, min(10, int(h.get("fuerza") or 5)))
    except (TypeError, ValueError):
        fuerza = 5
    return {"id": f"h{i + 1}", "titular": titular, "por_que_hoy": str(h.get("por_que_hoy") or "")[:200],
            "fuentes": [str(x)[:200] for x in (h.get("fuentes") or [])][:3], "debate": debate,
            "postura_a": str(h.get("postura_a") or "")[:200], "postura_b": str(h.get("postura_b") or "")[:200],
            "dato": str(h.get("dato") or "")[:240], "fuente_dato": str(h.get("fuente_dato") or "")[:200],
            "partido_hoy": partido[:80], "fecha_del_hecho": str(h.get("fecha_del_hecho"))[:10],
            "tipo": str(h.get("tipo") or "")[:12], "franja": str(h.get("franja") or "todo")[:6], "ganchos": hooks, "formatos": fmts[:3],
            "redes": redes, "mercado": str(h.get("mercado") or "LATAM")[:6], "fuerza": fuerza, "plan": _plan(h.get("plan")),
            "palanca": str(h.get("palanca") or "")[:10]}


LOG = print


def _plan(pl) -> dict:
    if not isinstance(pl, dict):
        return {}
    out = {k: " ".join(str(pl.get(k) or "").split())[:240] for k in ("referencia", "formato", "primer_segundo", "por_que_funcionara")}
    out["estructura"] = [str(x)[:160] for x in (pl.get("estructura") or [])][:6]
    out["tecnicas"] = [str(x)[:80] for x in (pl.get("tecnicas") or [])][:8]
    try:
        out["duracion_s"] = max(8, min(75, int(pl.get("duracion_s") or 0))) if pl.get("duracion_s") else None
    except (TypeError, ValueError):
        out["duracion_s"] = None
    return {k: v for k, v in out.items() if v}


def sorpresas(facts: dict | None) -> list[dict]:
    """Results our model gave almost no chance (15 % or less) and that happened anyway: told as the incredible thing
    they are ("this happens 3 times in 100"), never as "the model failed"."""
    out = []
    for r in (facts or {}).get("sorpresas") or []:
        try:
            pg = float(r["pGanador"])
            hs, as_ = int(r["homeScore"]), int(r["awayScore"])
            ko = datetime.fromtimestamp(float(r["kickoffAt"]) / 1000, TZ)
        except (KeyError, TypeError, ValueError):
            continue
        local = r.get("ganador") == "home"
        win, lose = (r["home"], r["away"]) if local else (r["away"], r["home"])
        n = max(1, round(pg * 100))
        marcador = f"{max(hs, as_)}-{min(hs, as_)}"
        donde = "en su casa" if local else f"de visitante, en casa del {lose}"
        out.append({"ganador": win, "perdedor": lose, "liga": r.get("league") or "", "marcador": marcador,
                    "fecha": ko.strftime("%Y-%m-%d"), "de_cada_100": n,
                    "texto": (f"{win} le ganó {marcador} a {lose} {donde} ({r.get('league')}, {ko:%d/%m}). Nuestro modelo le daba "
                              f"al {win} {n} de cada 100: en {100 - n} de cada 100 partidos así, eso no pasa. Pasó.")})
    return out[:6]


def _sorpresa_story(x: dict) -> dict:
    n = x["de_cada_100"]
    return {"titular": f"{x['ganador']} le ganó {x['marcador']} a {x['perdedor']}",
            "por_que_hoy": f"resultado increíble de {x['liga']}: pasa {n} de cada 100 veces",
            "fuentes": [x["texto"]], "debate": f"¿Milagro del {x['ganador']} o el {x['perdedor']} se confió?",
            "postura_a": f"Fue mérito del {x['ganador']}: jugó el partido de su vida",
            "postura_b": f"Fue culpa del {x['perdedor']}: lo tenía ganado y se relajó",
            "dato": f"De cada 100 partidos así, el {x['ganador']} ganaba {n}. Ni nuestro modelo lo veía venir.",
            "fuente_dato": "sorpresas_del_dia",
            "ganchos": [f"Esto pasa {n} veces de cada 100. Y pasó.",
                        f"El {x['perdedor']} perdió un partido que ganaba {100 - n} de cada 100 veces",
                        f"¿Viste lo del {x['ganador']}? Esto casi nunca pasa"],
            "formatos": ["reel", "sabias_que"], "fuerza": 9, "fecha_del_hecho": x["fecha"], "tipo": "ya_paso", "franja": "todo",
            "palanca": "sorpresa"}


FUTBOL_WORDS = re.compile(r"\b(f[uú]tbol|gol(es)?|liga|partido|champions|copa|selecci[oó]n|fichaj\w*|t[eé]cnico|entrenador|"
                          r"\bdt\b|estadio|cl[aá]sico|torneo|jornada|mundial|premier|laliga|serie a|bundesliga|ligue 1|"
                          r"libertadores|sudamericana|delantero|portero|arquero|hinchas?|final(ista)?|descenso|goleador|"
                          r"\bvs\.?\b|empate|derrota|victoria|penal(es|ti)?)\b", re.I)
OFF_TOPIC = re.compile(r"\b(odds|betting|bet|tips?|predictions?|picks?|apuestas?|cuotas?|pron[oó]sticos? de apuesta|"
                       r"clima|pron[oó]stico del tiempo|temperatura|lluvia|marvel|avengers|pel[ií]cula|netflix|serie de tv|"
                       r"actor|actriz|cantante|concierto|lotería|loteria|chance|baloto)\b", re.I)


def futbolero(text: str) -> bool:
    """A real football topic (not weather in Santa Fe, a Marvel film or a betting-tips page)."""
    t = str(text or "")
    return bool(FUTBOL_WORDS.search(t)) and not OFF_TOPIC.search(t)


def fallback(inp: dict) -> dict:
    """No AI available: the stories come straight from the biggest football searches and the headlines."""
    hist, used = [_sorpresa_story(x) for x in (inp.get("sorpresas_del_dia") or [])[:1]], []
    rachas = inp.get("rachas_reales") or []
    for t in inp.get("busquedas_futbol") or []:
        key = " ".join([t["busqueda"]] + list(t.get("noticias") or []))
        if not futbolero(key):                 # Dec 18 2026: weather, Marvel and betting-tips pages got in as "football"
            continue
        if any(similarity(key, u) >= 0.2 for u in used):
            continue
        used.append(key)
        news = (t.get("noticias") or [""])[0]
        dato = next((r for r in rachas if any(w in _norm(r) for w in tokens(t["busqueda"]))), "")
        hist.append({"titular": news or t["busqueda"], "por_que_hoy": f"{t['trafico']} búsquedas en {t['pais']}",
                     "fuentes": [news] if news else [], "debate": f"{t['busqueda'].capitalize()}: ¿qué esperan ustedes?",
                     "dato": dato, "fuente_dato": "rachas_reales" if dato else "",
                     "ganchos": [(news or t["busqueda"])[:80]],
                     "formatos": ["reel", "pregunta"], "mercado": t.get("mercado"), "fuerza": 6,
                     "fecha_del_hecho": now_co().strftime("%Y-%m-%d"), "tipo": "ya_paso"})
        if len(hist) >= 4:
            break
    for h in inp.get("titulares_futbol") or []:
        if len(hist) >= 4:
            break
        title = h.split(" — ")[0]
        if not futbolero(h):
            continue
        hist.append({"titular": title, "por_que_hoy": "titular de hoy", "fuentes": [title],
                     "debate": "¿Exageran o tiene razón?", "ganchos": [title.split(": ", 1)[-1][:80]],
                     "formatos": ["noticia", "reel"], "fuerza": 4,
                     "fecha_del_hecho": now_co().strftime("%Y-%m-%d"), "tipo": "ya_paso"})
    return {"historias": [c for i, h in enumerate(hist) if (c := _clean(h, i))], "aprendizaje": "", "fuente": "tendencias"}


def research(inp: dict, today: str, log=print) -> dict:
    task = (f"Hoy es {today}, hora de Colombia {now_co():%H:%M}.\n\nMaterial:\n{json.dumps(inp, ensure_ascii=False)[:22000]}\n\n"
            + SCHEMA)
    key = os.environ.get("ANTHROPIC_API_KEY")
    try:
        import goldglitch_claude_cli as CLI
        if CLI.available():
            out = CLI.ask_json_web(RESEARCHER, task)
            out["fuente"] = "claude_web"
            return out
    except Exception as e:
        log(f"  pauta: investigación con Claude Code falló ({e})")
    if key:
        try:
            import anthropic
            from goldglitch_social_agents import MODEL
            msg = anthropic.Anthropic(api_key=key).messages.create(
                model=MODEL, max_tokens=6000, system=RESEARCHER + "\n\nResponde SOLO con el JSON.",
                tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": 6}],
                messages=[{"role": "user", "content": task}])
            text = "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")
            out = json.loads(text[text.find("{"): text.rfind("}") + 1])
            out["fuente"] = "api_web"
            return out
        except Exception as e:
            log(f"  pauta: investigación por API falló ({e})")
    return fallback(inp)


def build(facts: dict | None, log=print, force: bool = False) -> dict:
    """Today's pauta (cached; rebuilt after REFRESH_H hours so midday news gets in)."""
    today = now_co().strftime("%Y-%m-%d")
    cur = load(PAUTA, {})
    if not force and cur.get("day") == today and time.time() - float(cur.get("ts") or 0) < REFRESH_H * 3600 \
            and cur.get("historias") and all(h.get("fecha_del_hecho") for h in cur["historias"]):
        return cur
    log("Investigación: armando la pauta del día (qué se busca, qué se discute, qué despegó)")
    inp = inputs(facts, log)
    global LOG
    LOG = log
    CTX["today"], CTX["games"] = today, [g for g in (facts or {}).get("upcoming") or [] if isinstance(g, dict)]
    raw = research(inp, today, log)
    hist = [c for i, h in enumerate(raw.get("historias") or []) if isinstance(h, dict) and (c := _clean(h, i))][:5]
    top = (inp.get("sorpresas_del_dia") or [None])[0]
    if top and not any(_norm(top["ganador"]) in _norm(h["titular"] + " " + h.get("dato", "")) for h in hist):
        extra = _clean(_sorpresa_story(top), len(hist))          # the incredible result of the day is never missing
        if extra:
            hist = [extra] + hist[:4]
    if len(hist) < 2:
        fb = fallback(inp)
        hist = (hist + [h for h in fb["historias"] if all(similarity(h["titular"], x["titular"]) < 0.4 for x in hist)])[:5]
    if not hist and cur.get("historias"):
        log("  pauta: sin historias nuevas; se mantiene la anterior")
        return cur
    prev = (cur.get("historias") or []) + (cur.get("previas") or []) if cur.get("day") == today else []
    used = {}
    nxt = 1 + max([int(re.sub(r"\D", "", o["id"]) or 0) for o in prev] or [0])
    for h in hist:                            # a story that was already in today's pauta keeps its id and its uses
        old = next((o for o in prev if similarity(o["titular"], h["titular"]) >= 0.5), None)
        if old:
            h["id"] = old["id"]
        else:
            h["id"], nxt = f"h{nxt}", nxt + 1
        used[h["id"]] = int((cur.get("usos") or {}).get(h["id"], 0)) if old else 0
    ids = {h["id"] for h in hist}
    previas = [o for o in prev if o["id"] not in ids][-10:]    # pending pieces may still point at these
    import goldglitch_foco as F
    fo = F.foco(CTX["games"])
    out = {"day": today, "ts": time.time(), "fuente": raw.get("fuente"), "historias": hist, "previas": previas, "usos": used,
           "foco": {"modo": fo["modo"], "fin": fo["fin"]},
           "aprendizaje": str(raw.get("aprendizaje") or "")[:400], "rendimiento": inp.get("rendimiento")}
    save(PAUTA, out)
    log(f"  pauta lista ({out['fuente']}): " + " · ".join(h["titular"][:60] for h in hist))
    return out


VERIFIER = """Eres el VERIFICADOR de EGG antes de publicar. Revisa el texto de una pieza sobre fútbol que va a salir AHORA.
Busca en la web y confirma: (1) que lo que presenta como de hoy o como próximo de verdad lo es (un partido que ya se
jugó no puede contarse como si fuera a jugarse, ni una noticia de hace días como si fuera de hoy); (2) que los
resultados, fechas, nombres y cifras sean correctos. Marca ok=false SOLO por un error de fecha o un dato que
confirmaste falso; una imprecisión menor o algo que no pudiste confirmar no bloquea (ok=true y anótalo). No juzgues el estilo. Responde SOLO JSON:
{"ok": true|false, "problema": "qué está mal y la fecha real (vacío si ok)", "fecha_real_del_hecho": "AAAA-MM-DD o vacío"}"""


def verify_piece(hist: dict | None, text: str, now: datetime | None = None, log=print) -> str | None:
    """Last check before publishing: is it still current and true? Returns the problem (None = publish)."""
    now = now or now_co()
    if hist:
        stale = freshness_problem(hist, now)
        if stale:
            return stale
    if os.environ.get("REDES_VERIFICAR", "1") == "0":
        return None
    try:
        import goldglitch_claude_cli as CLI
        if not CLI.available():
            return None
        task = (f"Ahora es {now:%Y-%m-%d %H:%M} (hora de Colombia).\nHistoria de origen: "
                f"{json.dumps({k: (hist or {}).get(k) for k in ('titular', 'fecha_del_hecho', 'tipo', 'partido_hoy', 'fuentes')}, ensure_ascii=False)}\n"
                f"Texto a publicar:\n{text[:2500]}")
        r = CLI.ask_json_web(VERIFIER, task, timeout=300)
    except Exception as e:
        log(f"  verificador no disponible ({e}); queda la revisión de fechas")
        return None
    if r.get("ok") is False:
        return str(r.get("problema") or "el verificador encontró un error de fecha o de datos")[:300]
    return None


def get(today: str | None = None) -> dict:
    p = load(PAUTA, {})
    return p if p.get("day") == (today or now_co().strftime("%Y-%m-%d")) else {}


def story(sid: str, today: str | None = None) -> dict | None:
    p = get(today)
    return next((h for h in (p.get("historias") or []) + (p.get("previas") or []) if h.get("id") == sid), None)


def mark_used(sid: str) -> None:
    p = load(PAUTA, {})
    if p.get("historias"):
        p.setdefault("usos", {})[sid] = int((p.get("usos") or {}).get(sid, 0)) + 1
        save(PAUTA, p)


def next_story(net: str, today: str | None = None, taken: list[str] | None = None, hora: str | None = None) -> dict | None:
    """The strongest story for this network that has been used the least today. On Champions days the slot's time
    decides: Champions stories by day, the other leagues at night."""
    p = get(today)
    usos = dict(p.get("usos") or {})
    for s in taken or []:
        usos[s] = usos.get(s, 0) + 1
    cands = [h for h in p.get("historias") or [] if net in (h.get("redes") or NETS)] or (p.get("historias") or [])
    if not cands:
        return None
    import goldglitch_foco as F
    fr = F.franja(hora, p.get("foco") or {}) if hora else ""
    off = lambda h: int(bool(fr) and h.get("franja") in ("dia", "noche") and h["franja"] != fr)
    return min(cands, key=lambda h: (off(h), usos.get(h["id"], 0), -h.get("fuerza", 5)))


def brief() -> dict:
    """Compact pauta for prompts."""
    p = get()
    return {"historias": p.get("historias") or [], "aprendizaje": p.get("aprendizaje") or "",
            "despegaron": ((p.get("rendimiento") or {}).get("despegaron") or [])[:5],
            "murieron": ((p.get("rendimiento") or {}).get("murieron") or [])[:4],
            "medianas": (p.get("rendimiento") or {}).get("medianas") or {}}


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    try:
        import goldglitch_social as S
        S.load_env()
        facts = S.signed("/api/social/feed", {})
    except Exception as e:
        print(f"(sin datos de la web: {e})")
        facts = {}
    print(json.dumps(build(facts, force="--forzar" in sys.argv), ensure_ascii=False, indent=1))
