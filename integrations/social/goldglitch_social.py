"""Agentes de redes de Goldglitch: Instagram, Facebook y TikTok en automático.

Uso (desde D:\\SoccerPrediction):
    python goldglitch_social.py tick            # lo corre la tarea programada cada 15 min: planea, publica, responde
    python goldglitch_social.py tick --dry-run  # todo menos publicar/responder (revisa redes_salida/ y redes.log)
    python goldglitch_social.py prueba          # arma piezas de ejemplo sin IA ni redes (para ver el diseño)
    python goldglitch_social.py conectar        # modo navegador: abre Chrome para iniciar sesión en las 3 redes (una vez)
    python goldglitch_social.py ensayo          # modo navegador: arma una pieza y recorre cada red SIN el clic final
    python goldglitch_social.py tiktok-login    # (solo modo API) conecta la cuenta de TikTok
    python goldglitch_social.py informe         # informe semanal ya (normalmente: lunes)

Dos formas de llegar a las redes:
    - Modo navegador (por defecto si no hay tokens de API): los agentes usan un Chrome con sesión iniciada por ti
      (`conectar`). No necesita Meta Developers, TikTok for Developers ni suscripciones.
    - Modo API: con los tokens de abajo (Graph API de Meta y Content Posting API de TikTok).

Configuración (líneas en el .env de esta carpeta, junto a GG_INGEST_URL y GG_INGEST_SECRET):
    ANTHROPIC_API_KEY=...       clave de la API de Anthropic (agentes Haiku 5.5: textos y agentes que miran la pantalla)
    REDES_AGENTE_PANTALLA=0     usa pasos automáticos en vez del agente que mira la pantalla
    REDES_MODO=navegador        fuerza el modo navegador aunque haya tokens (o =api para lo contrario)
    META_PAGE_ID=...            id de la página de Facebook
    META_PAGE_TOKEN=...         token de larga duración de la página
    IG_USER_ID=...              id de la cuenta profesional de Instagram vinculada
    TIKTOK_CLIENT_KEY=...       app de TikTok for Developers
    TIKTOK_CLIENT_SECRET=...
    TIKTOK_PRIVACY=PUBLIC_TO_EVERYONE   cuando TikTok apruebe la auditoría (antes queda SELF_ONLY = privado)
    REDES_PAUSA=1               detiene todo sin desinstalar nada
    REDES_PAUSAR=tiktok,…       pausa solo esas redes (también: una red por línea en redes_pausa_redes.txt)
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from goldglitch_social_agents import Agents  # noqa: E402
import goldglitch_social_render as R  # noqa: E402
from goldglitch_social_platforms import Meta, PlatformError, TikTok  # noqa: E402
import goldglitch_social_browser as B  # noqa: E402
import goldglitch_growth as G  # noqa: E402
import goldglitch_pauta as P  # noqa: E402
import goldglitch_social_render2 as V  # noqa: E402
import goldglitch_trends as T  # noqa: E402

TZ = timezone(timedelta(hours=-5))  # Colombia
STATE = os.path.join(HERE, "redes_estado.json")
MEMORY = os.path.join(HERE, "redes_memoria.md")
LOG = os.path.join(HERE, "redes.log")
TIKTOK_REDIRECT = "https://easygoldglitch.com/tiktok/callback"
COMMUNITY_EVERY_MIN = 30
MAX_TRIES = 3


# ------------------------------------------------------------------ basics
def load_env() -> None:
    path = os.path.join(HERE, ".env")
    try:
        with open(path, encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    k, v = k.strip(), v.strip().strip('"').strip("'")
                    if k == "CLAUDE_CODE_OAUTH_TOKEN" and v:      # the .env token wins over a stale Windows variable
                        os.environ[k] = v
                    else:
                        os.environ.setdefault(k, v)
    except OSError:
        pass


def log(msg: str) -> None:
    line = f"[{datetime.now(TZ):%Y-%m-%d %H:%M}] {msg}"
    try:
        print(line)
    except UnicodeEncodeError:      # Windows console (cp1252) can't print some symbols the agents quote (☰, emoji)
        enc = getattr(sys.stdout, "encoding", None) or "ascii"
        print(line.encode(enc, "replace").decode(enc, "replace"))
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(path: str, data) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def site() -> tuple[str, str]:
    url, secret = os.environ.get("GG_INGEST_URL"), os.environ.get("GG_INGEST_SECRET")
    if not url or not secret:
        raise SystemExit("Falta GG_INGEST_URL / GG_INGEST_SECRET en el .env (los mismos que usa SQPC).")
    u = urlsplit(url)
    return f"{u.scheme}://{u.netloc}", secret


def signed(path: str, body: dict, timeout: float = 60) -> dict:
    origin, secret = site()
    raw = json.dumps(body, separators=(",", ":"))
    ts = str(int(time.time() * 1000))
    sig = hmac.new(secret.encode(), f"{ts}.{raw}".encode(), hashlib.sha256).hexdigest()
    r = requests.post(origin + path, data=raw.encode(), timeout=timeout, headers={
        "content-type": "application/json", "x-gg-timestamp": ts, "x-gg-signature": sig, "user-agent": "goldglitch-social/1.0"})
    j = r.json()
    if not j.get("ok"):
        raise RuntimeError(f"La web respondió {r.status_code}: {j}")
    return j


def upload(path: str) -> str:
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode()
    return signed("/api/social/media", {"ct": "image/jpeg", "data": data})["url"]


def when(ms: int, now: datetime) -> str:
    d = datetime.fromtimestamp(ms / 1000, TZ)
    day = "Hoy" if d.date() == now.date() else "Mañana" if d.date() == (now + timedelta(days=1)).date() else d.strftime("%d/%m")
    return f"{day} {d:%H:%M}"


def same_day(r: dict, now: datetime) -> bool:
    """Only matches played on today's date in Colombia (picks of the 24th on the 24th, never tomorrow's)."""
    try:
        return datetime.fromtimestamp(float(r.get("kickoffAt") or 0) / 1000, TZ).date() == now.date()
    except (TypeError, ValueError, OSError):
        return False


# ------------------------------------------------------------------ pieces
SHOWN_HOURS = 24          # a match already shown in picks (feed or reel) is not shown again for 24 h
IG_HASHTAGS = int(os.environ.get("REDES_IG_HASHTAGS", "30") or 30)   # Instagram drops the whole text above 30


def match_key(r: dict) -> str:
    return f"{r.get('home', '')}|{r.get('away', '')}".lower()


def shown_recent(st: dict) -> set[str]:
    cut = time.time() - SHOWN_HOURS * 3600
    return {k for k, t in (st.get("shown") or {}).items() if t >= cut}


def remember_shown(st: dict, piece: dict) -> None:
    keep = {k: t for k, t in (st.get("shown") or {}).items() if t >= time.time() - 72 * 3600}
    for k in piece.get("shown") or []:
        keep[k] = time.time()
    st["shown"] = keep
    # the exact picks shown, so the results video reports on THOSE picks (same match, same market)
    rows = [r for r in st.get("shown_picks") or [] if r.get("ts", 0) >= time.time() - 72 * 3600]
    have = {(r.get("matchId"), r.get("label")) for r in rows}
    for r in piece.get("shown_rows") or []:
        if (r.get("matchId"), r.get("label")) not in have:
            rows.append({**r, "ts": time.time()})
    st["shown_picks"] = rows[-60:]


MAX_FOLLOW_UPS = 2      # follow-up reels a day (TikTok and Instagram, where the morning picks were shown)


PAUSE_FILE = os.path.join(HERE, "redes_pausa_redes.txt")
# TikTok blocked videos for its community guidelines (Dec 2026): it restricts anything that reads as gambling. In safe
# mode TikTok only gets researched stories, records and streaks: no picks, no "who wins" percentages, no results of
# predictions, no "+18", no site, no link, no sign-up. Set REDES_TIKTOK_SEGURO=0 to turn it off.
TIKTOK_SAFE = os.environ.get("REDES_TIKTOK_SEGURO", "1") != "0"
TT_SAFE_SIGN = ["¿Tú qué opinas? Te leo en comentarios.", "Guárdalo para la próxima discusión con tus amigos.",
                "Sígueme para más datos de fútbol.", "Mándaselo al que siempre dice lo contrario."]
TT_RISKY = re.compile(r"https?://|easygoldglitch\.com|\+\s?18|pron[oó]stic|\bpicks?\b|apuest|cuotas?\b|registr|"
                      r"enlace|\blink\b|\bbio\b|gratis|seg[uú]n el modelo|el modelo (le )?da|probabilidad|\d\s?%", re.I)


def tiktok_clean(body: str) -> str:
    """Drop every sentence that reads as betting or as an ad (whole sentences, so nothing is left half-cut)."""
    out = []
    for line in str(body or "").split("\n"):
        parts = re.split(r"(?<=[.!?…])\s+", line)
        kept = [p for p in parts if p.strip() and not TT_RISKY.search(p)]
        out.append(" ".join(kept))
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def tiktok_unsafe_piece(post: dict) -> bool:
    """Prediction pieces (picks, results of the model, follow-ups of a pick) never go to TikTok in safe mode."""
    topic = str(post.get("topic") or "").lower()
    return TIKTOK_SAFE and (post.get("type") in ("picks_dia", "resultados", "nba") or topic.startswith(("result", "seguimiento")))


def paused_nets() -> set[str]:
    """Networks on hold (nothing is published there and no agent opens them): REDES_PAUSAR or redes_pausa_redes.txt."""
    names = set(re.split(r"[,\s]+", os.environ.get("REDES_PAUSAR", "").lower()))
    try:
        with open(PAUSE_FILE, encoding="utf-8") as f:
            names |= {ln.strip().lower() for ln in f if ln.strip() and not ln.lstrip().startswith("#")}
    except OSError:
        pass
    return names & {"instagram", "facebook", "tiktok", "youtube"}


def plan_follow_ups(st: dict, now: datetime) -> int:
    """For the picks we showed whose matches have finished, add a reel 'how did that pick do?' to today's plan
    (at most one every 90 min and MAX_FOLLOW_UPS a day, on TikTok and Instagram). Each shown pick is followed up once."""
    pend = [r for r in st.get("shown_picks") or [] if not r.get("seguido") and r.get("ts", 0) >= time.time() - 36 * 3600
            and float(r.get("kickoffAt") or 0) / 1000 + 2.3 * 3600 < time.time()]
    if not pend:
        return 0
    last = st.get("seguimiento_ts") or 0
    if time.time() - last < 90 * 60:
        return 0
    if any(p.get("topic") == "seguimiento" and p.get("status") not in ("done", "skipped") for p in st.get("plan") or []):
        return 0
    if sum(p.get("topic") == "seguimiento" for p in st.get("plan") or []) >= MAX_FOLLOW_UPS:
        return 0                         # fewer, better pieces: the rest of the results go in the 22:00 summary
    facts = signed("/api/social/feed", {})
    res = shown_results({"shown_picks": pend}, facts.get("results") or []) or []
    if not res:
        return 0
    keys = sorted({f"{r.get('matchId')}|{(r.get('label') or '').lower()}" for r in res})
    for r in st.get("shown_picks") or []:
        if f"{r.get('matchId')}|{(r.get('label') or '').lower()}" in keys:
            r["seguido"] = True
    at = (now + timedelta(minutes=3)).strftime("%H:%M")
    st.setdefault("plan", []).append({"type": "reel", "time": at, "topic": "seguimiento", "redes": ["instagram"] if TIKTOK_SAFE else ["tiktok", "instagram"],
                                      "angle": "Te dimos este dato antes del partido: así le fue (acierto o fallo, sin esconder nada)",
                                      "seguimiento": keys, "obligatorio": "seguimiento"})
    st["seguimiento_ts"] = time.time()
    save_json(STATE, st)
    log(f"Seguimiento: reel de cómo le fue a {len(keys)} dato(s) que mostramos, a las {at}")
    return len(keys)


def shown_results(st: dict | None, results: list[dict]) -> list[dict] | None:
    """Results of the picks we showed in the last 36 h (None if nothing was shown, [] if none has finished yet)."""
    shown = [r for r in (st or {}).get("shown_picks") or [] if r.get("ts", 0) >= time.time() - 36 * 3600]
    if not shown:
        return None
    want = {(str(r.get("matchId")), (r.get("label") or "").lower()) for r in shown}
    keys = {match_key(r) + "|" + (r.get("label") or "").lower() for r in shown}
    return [r for r in results if (str(r.get("matchId")), (r.get("label") or "").lower()) in want
            or match_key(r) + "|" + (r.get("label") or "").lower() in keys]


SPORT_SCENES = {   # luxury, but about the sport — rotated so the feed is not always the same person with champagne
    "futbol": [
        "a football resting on wet grass in the centre circle of a huge empty stadium at night, golden floodlights, light rain, shallow depth of field",
        "silhouette of a striker striking a football mid-air, golden sparks around the ball, night stadium haze, dramatic backlight",
        "goalkeeper diving full stretch in the rain, golden rim light, water droplets frozen in the air, blurred floodlights",
        "black marble locker room with gold-trimmed lockers, a pair of football boots and a ball on a leather bench, warm spotlight",
        "players' tunnel leading to a bright pitch, golden light at the end, smoke, cinematic symmetry, no signage",
        "aerial drone view of a football stadium glowing at blue hour, city lights around, golden floodlight beams",
        "close-up of football boots on the white line of a pitch, morning dew, golden sunrise backlight",
        "corner flag fluttering at sunset in a premium stadium, golden hour, crowd softly blurred",
        "luxury VIP box overlooking a packed night stadium, leather seats and warm lamps, no people in focus",
        "supporters' silhouettes with golden flares and smoke in a stadium stand at night, epic atmosphere",
        "a golden-trimmed football on a black velvet pedestal under a single spotlight, dark museum ambience",
    ],
    "basket": [
        "basketball swishing through the net in a dark arena, golden spotlight, sparks of light, slow motion",
        "silhouette of a player dunking against bright arena lights, golden haze, dramatic low angle",
        "empty courtside leather seats beside polished hardwood, golden reflections, arena lights above",
        "basketball sneakers on glossy hardwood with a golden rim light, shallow depth of field",
        "a basketball on the free-throw line of an empty premium arena, single golden spotlight",
    ],
    "persona": [
        "a stylish young Colombian woman with long dark wavy hair with golden highlights and gold hoop earrings, cheering in a "
        "premium stadium seat at night, golden floodlights",
        "a well-dressed young man celebrating a goal with friends in a luxury rooftop sports lounge at night, golden light",
    ],
}


def scene_theme(post: dict, tag: str) -> str:
    """The theme of the background art for this piece: football or basketball scenes; people only once in a while."""
    h = int(hashlib.md5(tag.encode()).hexdigest()[:8], 16)
    if post["type"] == "nba":
        pool = SPORT_SCENES["basket"]
    elif post["type"] == "meme" or h % 5 == 0:
        pool = SPORT_SCENES["persona"] + SPORT_SCENES["futbol"][:3]
    else:
        pool = SPORT_SCENES["futbol"] + (SPORT_SCENES["basket"][:2] if h % 3 == 0 else [])
    return pool[(h // 7) % len(pool)]


ART_LIB = os.path.join(HERE, "redes_arte")
ART_INDEX = os.path.join(ART_LIB, "indice.json")


def _late(post: dict) -> bool:
    try:
        now = datetime.now(TZ)
        return (now.hour * 60 + now.minute) - G._mins(post.get("time") or "") > 20
    except Exception:
        return False


def _feed_from_reel(reel: str, out: str) -> str:
    """4:5 feed art cut from the 9:16 painting (one painting per piece instead of two: half the time)."""
    from PIL import Image
    im = Image.open(reel)
    w, h = im.size
    fh = int(w * 1.25)
    top = max(0, int((h - fh) * 0.42))
    im.crop((0, top, w, top + fh)).save(out, quality=92)
    return out


def illustrations(post: dict, tx: dict, tag: str) -> tuple[str | None, str | None]:
    """AI illustrations painted on this PC (feed 4:5 and reel 9:16, 4K) for the piece; (None, None) if not installed.
    Speed: one painting per piece (the feed is cut from it), and a library of past paintings by theme that is reused
    when the day is running late or the theme already has several (REDES_ARTE_REUSO=0.6 by default)."""
    import random
    import shutil
    try:
        import goldglitch_ilustrador as IL
        if not IL.available():
            return None, None
        theme = scene_theme(post, tag)
        key = hashlib.md5(f"{post['type'] == 'nba'}|{theme}".encode()).hexdigest()[:10]
        idx = load_json(ART_INDEX, {})
        lib = [e for e in idx.get(key, []) if os.path.exists(e.get("reel", "")) and os.path.exists(e.get("feed", ""))]
        reuse = float(os.environ.get("REDES_ARTE_REUSO", "0.6"))
        fresh = [e for e in lib if time.time() - float(e.get("used") or 0) > 36 * 3600]
        if lib and (_late(post) or (len(lib) >= 2 and random.random() < reuse)):
            e = min(fresh or lib, key=lambda e: float(e.get("used") or 0))
            e["used"] = time.time()
            idx[key] = lib
            save_json(ART_INDEX, idx)
            log("  [Valeria] Ilustrador: uso un arte de la biblioteca (mismo tema, sin esperar)")
            return e["feed"], e["reel"]
        base = str(tx.get("ilustracion") or "").strip() or theme
        log("  [Valeria] Ilustrador: pintando el arte de la pieza…")
        reel = IL.scene(post["type"], base, True, f"{tag}_reel")
        if not reel:
            return None, None
        if os.environ.get("REDES_ARTE_DOS") == "1":
            feed = IL.scene(post["type"], base, False, f"{tag}_feed") or _feed_from_reel(reel, f"{os.path.splitext(reel)[0]}_feed.jpg")
        else:
            feed = _feed_from_reel(reel, f"{os.path.splitext(reel)[0]}_feed.jpg")
        os.makedirs(ART_LIB, exist_ok=True)
        keep = {}
        for kind, path in (("reel", reel), ("feed", feed)):
            dst = os.path.join(ART_LIB, f"{key}_{tag[-20:]}_{kind}{os.path.splitext(path)[1]}")
            shutil.copy2(path, dst)
            keep[kind] = dst
        idx.setdefault(key, []).append({**keep, "used": time.time(), "tema": theme[:80]})
        idx[key] = idx[key][-8:]
        save_json(ART_INDEX, idx)
        return feed, reel
    except Exception as e:
        log(f"  Ilustrador no disponible: {e}")
        return None, None


STORY_KICKER = {"picks_dia": "Picks del día", "resultados": "Así le fue al modelo", "meme": "Meme del día",
                "sabias_que": "¿Sabías que…?", "noticia": "Noticia del día", "nba": "NBA", "pregunta": "Tu turno",
                "mito_dato": "Mito vs dato", "educativo": "Aprende a leer datos", "reel": "Nuevo reel"}


def story_of(post: dict, piece: dict, tag: str) -> str | None:
    """Instagram/Facebook story that announces the new post (1080×1920). Off with REDES_HISTORIAS=0."""
    if os.environ.get("REDES_HISTORIAS", "1") == "0" or not ({"instagram", "facebook"} & set(post.get("redes") or ["instagram", "facebook"])):
        return None
    try:
        tx, is_video = piece["texts"], bool(piece.get("reel")) or not piece.get("feed")
        thumb = V.video_frame(piece["video"]) if is_video and piece.get("video") else (piece.get("feed") or [None])[0]
        head = str(tx.get("story_title") or tx.get("cover_title") or tx.get("reel_hook") or "Nuevo dato")[:70]
        return R.render([V.story(thumb, head, STORY_KICKER.get(post["type"], ""), is_video)], 1080, 1920, f"{tag}_historia")[0]
    except Exception as e:
        log(f"  historia: no se pudo armar ({e})")
        return None


def build(post: dict, facts: dict, ag: Agents, now: datetime, tag: str, shown: set[str] | None = None,
          st: dict | None = None) -> dict:
    try:                                  # the cebo: an unrelated satisfying 3D opener that cuts into our hook
        import goldglitch_cebo as C
        import goldglitch_metodo as M
        post = {**post, "cebo": post.get("cebo") if "cebo" in post else M.cebo_para(post)}
        C.activar(post["cebo"])
        if C.ACTIVE:
            log("  método: con cebo de apertura")
    except Exception as e:
        log(f"  cebo: no disponible ({e})")
    try:
        piece = _build(post, facts, ag, now, tag, shown, st)
    finally:
        try:
            import goldglitch_cebo as C
            C.activar(False)
        except Exception:
            pass
    piece["story"] = story_of(post, piece, tag)
    try:                                  # the method: log the piece with its lever so its metrics can teach the bandit
        import goldglitch_metodo as M
        M.registrar(post, piece.get("texts") or {}, (piece.get("texts") or {}).get("palanca"), now,
                    (piece.get("texts") or {}).get("gancho"))
    except Exception as e:
        log(f"  método: no se pudo registrar ({e})")
    return piece


def previa_match(facts: dict, now: datetime, shown: set[str] | None = None) -> tuple[dict, dict] | None:
    """Today's most famous match that still has to be played and has enough real data for the complete preview."""
    import goldglitch_previa as PV
    up = [r for r in facts.get("upcoming") or [] if isinstance(r, dict) and r.get("sport", "football") == "football"
          and r.get("kickoffAt") and float(r["kickoffAt"]) / 1000 > now.timestamp() + 45 * 60
          and float(r["kickoffAt"]) / 1000 < now.timestamp() + 20 * 3600 and match_key(r) not in (shown or set())]
    # the previa goes out on match day: last night's slot must not use up today's big match (Arsenal–Real Madrid was
    # previewed the evening before, and the 11:30 previa of match day got a Championship game)
    today = [r for r in up if datetime.fromtimestamp(float(r["kickoffAt"]) / 1000, now.tzinfo).date() == now.date()]
    up = today or ([r for r in up if datetime.fromtimestamp(float(r["kickoffAt"]) / 1000, now.tzinfo).hour < 12]
                   if now.hour >= 20 else [])
    fame = lambda r: sum(f in (r["home"] + " " + r["away"]).lower() for f in V.FAMOUS)
    import goldglitch_foco as F
    fo = F.foco(facts.get("upcoming") or [], now)
    fr = F.franja(now.strftime("%H:%M"), fo)          # Champions days: Champions by day, BetPlay at night
    group = lambda r: 0 if (fr == "dia" and F.es_champions(r)) or (fr == "noche" and F.es_colombia(r)) else 1
    for r in sorted(up, key=lambda r: (group(r), -fame(r), float(r["kickoffAt"])))[:8]:
        d = PV.build(r["home"], r["away"], r["kickoffAt"], now)
        if d:
            return r, d
    return None


def _build_previa(post: dict, facts: dict, now: datetime, tag: str, shown: set[str] | None = None) -> dict:
    """LA PREVIA COMPLETA (the @elprepartido format): one match told in data chapters. Texts come straight from the
    data (no writer: nothing to invent); TikTok gets its own cut without the model's percentages."""
    import goldglitch_previa as PV
    got = previa_match(facts, now, shown)
    if not got:
        raise SkipPiece("hoy no hay un partido con datos suficientes para la previa completa")
    r, d = got
    x12 = r.get("x12") if isinstance(r.get("x12"), list) else None
    log(f"  La previa completa: {r['home']} vs {r['away']} ({d.get('competicion') or r.get('league')})")
    V.set_safe(False)
    V.set_look("previa")
    video = V.reel_video(PV.scenes(d, x12, safe=False), f"{tag}_previa")
    nets = post.get("redes") or ["instagram", "facebook", "tiktok", "youtube"]
    video_tt = None
    if "tiktok" in nets and TIKTOK_SAFE:
        V.set_safe(True)
        V.set_look("previa")
        video_tt = V.reel_video(PV.scenes(d, None, safe=True), f"{tag}_previa_tt")
        V.set_safe(False)
    text = PV.caption(d, x12)
    tags = ["LaPreviaEGG", re.sub(r"\W", "", r["home"]) + re.sub(r"\W", "", r["away"]), re.sub(r"\W", "", r["home"]),
            re.sub(r"\W", "", r["away"]), re.sub(r"\W", "", str(d.get("competicion") or "")), "DatosDeFutbol", "EstadisticasFutbol"]
    tx = {"ig": text, "fb": text, "yt": text, "tiktok": PV.caption(d, None, safe=True),
          "yt_title": f"{r['home']} vs {r['away']}: la previa completa en datos", "cover_title": f"{r['home']} vs {r['away']}",
          "reel_hook": f"{r['home']} vs {r['away']}", "hashtags": [t for t in tags if t]}
    key = match_key(r)
    return {"feed": [], "story": None, "video": video, "video_tiktok": video_tt, "reel": True, "texts": tx, "shown": [key],
            "shown_rows": [{k: r.get(k) for k in ("matchId", "league", "home", "away", "label", "p", "kickoffAt")}]}


def _build_asifue(post: dict, facts: dict, now: datetime, tag: str, shown: set[str] | None = None) -> dict:
    """ASÍ FUE EN DATOS: the big match that just ended, with the previa look (goals, dominance, the curious fact,
    what the model expected). Straight from ESPN's match data: nothing to invent."""
    import goldglitch_asifue as AF
    d = AF.pick(facts, now, shown)
    if not d:
        raise SkipPiece("ningún partido grande terminó en las últimas horas (o ya se contó)")
    log(f"  Así fue en datos: {d['home']} {d['hs']}-{d['as']} {d['away']} ({d['liga']})")
    V.set_safe(False)
    V.set_look("previa")
    video = V.reel_video(AF.scenes(d), f"{tag}_asifue")
    nets = post.get("redes") or ["instagram", "facebook", "tiktok", "youtube"]
    video_tt = None
    if "tiktok" in nets and TIKTOK_SAFE:
        V.set_safe(True)
        V.set_look("previa")
        video_tt = V.reel_video(AF.scenes(d, safe=True), f"{tag}_asifue_tt")
        V.set_safe(False)
    text = AF.caption(d)
    w = lambda s: re.sub(r"\W", "", s)
    tags = ["AsiFueEGG", w(d["home"]) + w(d["away"]), w(d["home"]), w(d["away"]), w(d["liga"]), "DatosDeFutbol", "EstadisticasFutbol"]
    tx = {"ig": text, "fb": text, "yt": text, "tiktok": AF.caption(d, safe=True),
          "yt_title": f"{d['home']} {d['hs']}-{d['as']} {d['away']}: así fue en datos", "cover_title": f"{d['home']} {d['hs']}-{d['as']} {d['away']}",
          "reel_hook": f"{d['home']} {d['hs']}-{d['as']} {d['away']}", "hashtags": [t for t in tags if t]}
    return {"feed": [], "story": None, "video": video, "video_tiktok": video_tt, "reel": True, "texts": tx,
            "shown": [f"asifue:{d['id']}"], "shown_rows": []}


def _build(post: dict, facts: dict, ag: Agents, now: datetime, tag: str, shown: set[str] | None = None,
           st: dict | None = None) -> dict:
    """Texts + images + video for one planned post. Returns {feed:[jpg], story:None, video:mp4, reel:bool, texts}.

    Picks come only from top first-division leagues of LATAM and Europe (and their continental cups)."""
    from goldglitch_lenguaje import nice_label
    facts = {k: ([{**r, "label": nice_label(r["label"])} if isinstance(r, dict) and r.get("label") else r for r in v]
                 if isinstance(v, list) else v) for k, v in (facts or {}).items()}     # statistics wording, not betting
    V.set_safe("tiktok" in (post.get("redes") or ["tiktok"]))
    t = post["type"]
    hist = None                            # the researched story this piece comes from (today's pauta)
    if post.get("historia") and not post.get("obligatorio"):
        hist = P.story(str(post["historia"])) or P.next_story((post.get("redes") or ["tiktok"])[0])
        if not hist:
            raise SkipPiece("la historia de la pauta ya no está y no hay otra")
        stale = P.freshness_problem(hist, now)
        if stale:
            raise SkipPiece(f"historia vencida: {stale}")
    try:
        import goldglitch_asifue as AF
        AF.remember(facts)                 # the model's pre-match numbers, for the "así fue" after the match
    except Exception:
        pass
    if t == "reel" and (str(post.get("obligatorio") or "").startswith("asi_fue") or str(post.get("topic") or "").lower().startswith("así fue")):
        return _build_asifue(post, facts, now, tag, shown)
    if t == "reel" and (post.get("obligatorio") == "previa" or str(post.get("topic") or "").lower().startswith("previa")):
        return _build_previa(post, facts, now, tag, shown)
    V.set_style(G.art_for(now.strftime("%Y-%m-%d")))       # Martina's art direction for today
    tt_safe = TIKTOK_SAFE and list(post.get("redes") or []) == ["tiktok"]
    V.set_safe(tt_safe)
    focus = (post.get("liga") or "").strip()
    seo = G.seo_for(now.strftime("%Y-%m-%d"))
    post = {**post, "seo": seo}
    soon = time.time() * 1000 + 20 * 60 * 1000        # never a match that already started (or starts in < 20 min)
    fresh = [r for r in facts.get("upcoming") or [] if match_key(r) not in (shown or set())
             and float(r.get("kickoffAt") or 0) > soon and same_day(r, now)]
    if post.get("obligatorio") == "manana" or (t == "picks_dia" and not focus):
        picks = V.famous_picks(fresh, 4)          # fewer than 5, famous teams of Europe, South America and liga colombiana
    else:
        picks = V.top_picks(fresh, 4, focus) or V.top_picks(fresh, 4)
    strong = [r for r in picks if float(r.get("p") or 0) >= ANCHOR_P]
    picks = strong or picks                       # videos show 85%+ picks whenever there are any
    anchor = None if hist else anchor_pick(facts, now, soon, shown, tag)   # a story is not wrapped around a pick
    try:                                   # real streaks of today's teams (local SQPC history)
        import goldglitch_rachas as RA
        rachas = facts.get("rachas") or RA.compute(fresh or facts.get("upcoming") or [])
    except Exception as e:
        log(f"  rachas no disponibles: {e}")
        rachas = []
    today_res = [r for r in facts.get("results") or [] if same_day(r, now)]      # tonight: only today's matches
    res = sorted([r for r in today_res if V.top_league(r.get("league"))],
                 key=lambda r: (r["status"] != "won", -r["p"])) or sorted(today_res, key=lambda r: (r["status"] != "won", -r["p"]))
    for r in res:
        lg = V.top_league(r.get("league"))
        if lg:
            r["_tag"] = lg[1]
    reel_of = "resultados" if (t == "reel" and (post.get("topic") or "").lower().startswith(("result", "seguimiento"))) else ("picks_dia" if t == "reel" else t)
    _topic = (post.get("topic") or "").lower()
    if t == "reel" and rachas and not hist and ("racha" in _topic or (not _topic and int(hashlib.md5(tag.encode()).hexdigest()[:4], 16) % 5 < 2)):
        reel_of = "rachas"
    if hist and t not in ("resultados", "picks_dia", "nba"):
        reel_of = "historia"
    if reel_of == "historia":            # researched story: the debate leads, our real data backs it up
        rows = []
        data = {"historia": hist, "historial": facts["record"], "enfoque": HISTORIA_ENFOQUE}
        if hist.get("plan"):
            data["plan_produccion"] = hist["plan"]
        if tt_safe:
            data.pop("partido_hoy", None)        # no "who wins" percentages on TikTok
            data["modo_tiktok"] = TIKTOK_SAFE_BRIEF       # how the niche's most-viewed videos tell this kind of story
        game = _story_match(hist, fresh or facts.get("upcoming") or [])
        if game:
            x12 = {n: round(q * 100) for n, q, _ in V.x12_parts(game)}
            data["partido_hoy"] = {k: game[k] for k in ("league", "home", "away")} | {
                "cuando": when(game["kickoffAt"], now), "quien_gana_pct_segun_EGG": x12 or None,
                "nota": "argumento de EGG dentro del video, nunca el gancho"}
        st_r = [x for x in rachas if _norm_team(x["equipo"]) in _norm_team(" ".join([hist.get("titular", ""), hist.get("debate", ""),
                                                                                  hist.get("partido_hoy", "")]))]
        if st_r:
            data["rachas_de_la_historia"] = [f"{x['equipo']}: {x['texto']} (hoy vs {x['rival']})" for x in st_r[:3]]
    elif reel_of == "resultados":
        mine = shown_results(st, today_res)
        if post.get("seguimiento"):          # follow-up reel: exactly the picks we showed, now settled
            want = set(post["seguimiento"])
            mine = [r for r in shown_results(st, facts["results"]) or []
                    if f"{r.get('matchId')}|{(r.get('label') or '').lower()}" in want] or []
            if not mine:
                raise SkipPiece("el resultado de esos datos todavía no está")
        if mine == []:
            raise SkipPiece("los picks que mostramos todavía no tienen resultado")
        if mine:            # how the engine did with the SAME picks shown earlier (hits and misses)
            res = sorted(mine, key=lambda r: (r["status"] != "won", -r["p"]))
            for r in res:
                lg = V.top_league(r.get("league"))
                if lg:
                    r["_tag"] = lg[1]
        rows = res
        data = {"won": sum(r["status"] == "won" for r in rows), "n": len(rows), "historial": facts["record"],
                "partidos": [f"{r['home']} vs {r['away']}" for r in rows[:6]]}
        if post.get("seguimiento"):
            data["enfoque"] = ("SEGUIMIENTO: antes del partido publicamos este dato; ahora cuenta cómo le fue, con el marcador "
                               "y sin esconder nada: si falló, se dice igual. Gancho tipo '¿Se cumplió el dato que te dimos?'.")
    elif t == "nba":            # international audience: NBA (and NHL) picks
        intl = [r for r in facts.get("intl") or [] if float(r.get("kickoffAt") or 0) > soon and same_day(r, now)
                and match_key(r) not in (shown or set())]
        rows = [r for r in intl if r.get("sport") == "basketball"][:4] or intl[:4]
        if not rows:
            raise SkipPiece("no quedan partidos de NBA/NHL hoy")
        for r in rows:
            r["_tag"] = "nba" if r.get("sport") == "basketball" else "nhl"
        reel_of = "nba"
        data = {"picks": [{k: r[k] for k in ("league", "home", "away", "label", "p")} | {"cuando": when(r["kickoffAt"], now)} for r in rows],
                "historial": facts["record"], "deporte": "NBA (baloncesto)" if rows[0].get("sport") == "basketball" else "NHL"}
    elif reel_of == "rachas":              # good and bad streaks of the teams that play today
        teams, rows = set(), []
        for x in sorted(rachas, key=lambda x: (not x["mala"], -x["n"])) [:1] + rachas:
            if x["equipo"] not in teams and len(rows) < 4:
                rows.append(x)
                teams.add(x["equipo"])
        rows = sorted(rows, key=lambda x: x["n"])          # the biggest streak last: payoff of the open loop
        data = {"rachas": [{k: x[k] for k in ("equipo", "rival", "league", "texto", "tipo", "mala")} | {"cuando": when(x["kickoffAt"], now)}
                           for x in rows], "historial": facts["record"],
                "enfoque": "REEL DE RACHAS: rachas REALES (buenas y malas) de equipos que juegan hoy; el gancho sale de la "
                           "racha más sorprendente; cierra preguntando si la racha sigue hoy. Usa los textos tal cual."}
    elif reel_of == "picks_dia":
        rows = picks
        data = {"picks": [{k: r[k] for k in ("league", "home", "away", "label", "p")} | {"cuando": when(r["kickoffAt"], now)} for r in rows],
                "historial": facts["record"]}
    else:
        rows, data = [], {"historial": facts["record"]}
        if t in ("sabias_que", "noticia"):       # real material only: today's headlines and the model's next big matches
            try:
                data["titulares_futbol"] = T.brief(n=6).get("titulares_futbol", [])
            except Exception:
                data["titulares_futbol"] = []
            data["proximos"] = [{k: r[k] for k in ("league", "home", "away", "label", "p")} | {"cuando": when(r["kickoffAt"], now)}
                                for r in V.famous_picks(fresh, 4)]
            if t == "noticia" and not data["titulares_futbol"]:
                raise SkipPiece("no hay titulares reales de fútbol para la noticia")
    if t in ("meme", "reel", "pregunta", "picks_dia") and not hist:        # ride what is happening right now
        try:
            data["tendencias_del_momento"] = T.brief(n=6)
            try:                                    # what our own agents saw trending inside each network
                import goldglitch_social_computer as _C
                seen = _C.trend_brief()
                if seen:
                    data["visto_en_redes_hoy"] = seen
            except Exception:
                pass
        except Exception:
            pass
    if t == "reel" and reel_of == "picks_dia" and not rows:     # no matches left today: a curiosity reel, not a skip
        reel_of = "texto"
        try:
            data["titulares_futbol"] = T.brief(n=6).get("titulares_futbol", [])
        except Exception:
            data.setdefault("titulares_futbol", [])
        data["formato_visual"] = "curiosidad sin partido: una pregunta '¿por qué…?' sobre el fútbol, respondida con el historial o un titular real"
        log("  sin partidos de hoy por mostrar: reel de curiosidad con el historial y los titulares")
    if t in ("picks_dia", "resultados") or (t == "reel" and reel_of not in ("texto", "historia")):
        if not rows:
            raise SkipPiece("no quedan partidos de hoy de ligas top sin mostrar (los de mañana se publican mañana)"
                            if reel_of == "picks_dia" else "no hay partidos de ligas top para esta pieza")
    if rachas and reel_of in ("picks_dia",):            # each pick carries the real streaks of its two teams
        for r in rows:
            r["datos"] = [x for x in rachas if x["equipo"] in (r.get("home"), r.get("away"))][:2]
    if rachas and reel_of not in ("rachas", "historia"):      # every piece can lean on a real streak of today's teams
        data["rachas_del_dia"] = [f"{x['equipo']}: {x['texto']} (hoy vs {x['rival']}, {x['league']})" for x in rachas[:6]]
    data["ahora"] = now.strftime("%Y-%m-%d %H:%M (hora de Colombia)")
    try:          # real search phrases (YouTube/Google autocomplete) for natural SEO
        seeds = ([hist["titular"][:50], hist.get("partido_hoy") or ""] if hist else
                 [f"{r['home']} vs {r['away']}" for r in rows[:2]] + list(dict.fromkeys(f"pronósticos {r['league']}" for r in rows[:3]))
                 + (["nba picks hoy", "pronósticos nba"] if t == "nba" else ["pronósticos fútbol hoy"]))
        data["busquedas_reales"] = T.search_phrases(seeds)
    except Exception:
        pass
    data["tema_ilustracion"] = scene_theme(post, tag)
    modo = piece_mode(post, tag)
    data["modo"] = modo
    _lk = choose_look(post, tag, st, "texto" if reel_of == "historia" else reel_of, _plan_style(hist))
    data["formato_visual"] = LOOK_BRIEF.get(_lk) or _fmt_brief(_lk)
    if anchor:          # every piece revolves around one 85%+ stat of today
        x12 = {n: round(q * 100) for n, q, _ in V.x12_parts(anchor)}
        data["pick_ancla"] = ({k: anchor[k] for k in ("league", "home", "away", "p")} | {"cuando": when(anchor["kickoffAt"], now),
                              "quien_gana_pct": x12 or None})
        if modo == "fomo":
            data["pick_ancla"] |= {"mercado": "OCULTO: no lo reveles, está en el enlace del perfil",
                                   "datos_extra_del_partido": max(0, int(anchor.get("more") or 0) - 1)}
        else:
            data["pick_ancla"]["mercado"] = anchor["label"]
    dossier = None                        # research before talking: the facts this piece may state, checked
    try:
        import goldglitch_investigacion as INV
        anchor_txt = " ".join(str((data.get("pick_ancla") or {}).get(k) or "") for k in ("home", "away", "partido", "match"))
        if hist or anchor_txt.strip() or post.get("angle"):
            dossier = INV.expediente(hist, texto=" ".join([str(post.get("angle") or ""), str(post.get("topic") or ""), anchor_txt]),
                                     log=log, web=bool(hist))
            if hist and not dossier.get("ok"):
                raise SkipPiece(f"investigación insuficiente sobre '{hist.get('titular', '')[:60]}': "
                                f"{len(dossier.get('hechos') or [])} hechos comprobados (mínimo {INV.MIN_HECHOS})")
            if dossier.get("hechos"):
                data["investigacion"] = {"regla": dossier["regla"],
                                         "hechos": [{k: h.get(k) for k in ("dato", "contexto", "fuente")} for h in dossier["hechos"]]}
    except SkipPiece:
        raise
    except Exception as e:
        log(f"  investigación: no disponible ({e})")
    try:                                  # the method: which lever this piece is built on (measured afterwards)
        import goldglitch_metodo as M
        _txt = " ".join(str(x or "") for x in (post.get("angle"), post.get("topic"), post.get("hook"), (hist or {}).get("titular"),
                                              (hist or {}).get("debate"), (hist or {}).get("dato"),
                                              json.dumps(data.get("pick_ancla") or {}, ensure_ascii=False)))
        post = {**post, "palanca": M.elegir_para(post, _txt, t, (hist or {}).get("palanca"))}
        post["gancho"] = M.gancho_para(post)
        post["cierre"] = M.cierre_para(post)
        post["estructura"] = M.estructura_para(post)
        post["marca"] = M.marca_para(post)
        log(f"  método: palanca '{post['palanca']}', gancho '{post['gancho']}', cierre '{post['cierre']}', "
            f"estructura '{post['estructura']}', marca {'sí' if post['marca'] else 'no'}")
    except Exception as e:
        log(f"  método: sin palanca ({e})")
    tx = ag.write(post, data)
    if post.get("palanca"):
        tx["palanca"] = post["palanca"]
    if post.get("gancho"):
        tx["gancho"] = post["gancho"]
    if post.get("cierre"):
        tx["cierre"] = post["cierre"]
    if data.get("investigacion"):         # every number said must be in the dossier or the data
        def _said(x: dict) -> str:
            return " ".join(str(x.get(k) or "") for k in ("reel_hook", "voz_hook", "voz_cierre", "tiktok", "ig", "fb", "yt_title",
                                                          "edu_body", "cover_title")) + " " + " ".join(
                str(e.get("voz") or "") for e in x.get("historia_escenas") or [] if isinstance(e, dict))
        falt = INV.sin_respaldo(_said(tx), data, facts)
        if falt:
            log(f"  investigación: números sin respaldo {falt[:8]} — se reescribe con el expediente")
            tx = ag.write(post, data | {"correccion_obligatoria": f"Estos números no están en la investigación ni en los datos: "
                                        f"{', '.join(falt[:12])}. Quítalos o usa solo los del expediente."})
            falt = INV.sin_respaldo(_said(tx), data, facts)
            if falt and hist:
                raise SkipPiece(f"el guion insiste en números sin respaldo: {falt[:6]}")
        for k in ("palanca", "gancho", "cierre"):
            if post.get(k):
                tx[k] = post[k]
    if t not in ("picks_dia", "resultados", "nba"):     # picks/results come from our own feed with real dates
        published = " ".join(str(tx.get(k) or "") for k in ("reel_hook", "voz_hook", "tiktok", "ig", "fb", "yt_title", "edu_body")) \
            + " " + " ".join(str(e.get("voz") or "") for e in tx.get("historia_escenas") or [] if isinstance(e, dict))
        wrong = P.verify_piece(hist, published, now, log)
        if wrong:            # a factual slip is corrected once with the verifier's note; only then is the piece dropped
            log(f"  verificador: {wrong[:160]} — se corrige y se revisa de nuevo")
            tx = ag.write(post, data | {"correccion_obligatoria": f"El verificador encontró esto y DEBES corregirlo "
                                        f"(o quitar esa afirmación): {wrong}"})
            published = " ".join(str(tx.get(k) or "") for k in ("reel_hook", "voz_hook", "tiktok", "ig", "fb", "yt_title", "edu_body")) \
                + " " + " ".join(str(e.get("voz") or "") for e in tx.get("historia_escenas") or [] if isinstance(e, dict))
            wrong = P.verify_piece(hist, published, now, log)
            if wrong:
                raise SkipPiece(f"no pasó la verificación antes de publicar: {wrong}")
    for k in ("cover_title", "cover_subtitle", "reel_hook", "reel_sub", "edu_title", "edu_body"):
        if isinstance(tx.get(k), str):
            tx[k] = V.strip_emoji(tx[k])
    if isinstance(tx.get("meme"), dict):
        tx["meme"] = {k: (V.strip_emoji(v) if isinstance(v, str) else [V.strip_emoji(x) if isinstance(x, str) else x for x in v]
                          if isinstance(v, list) else v) for k, v in tx["meme"].items()}
    # Hashtags: Daniela's SEO bank first, then leagues/teams of the real picks, then the writer's (Instagram allows 30).
    seen, tags = set(), []
    base_tags = (["memesdefutbol", "futbolmemes", "humorfutbolero"] if t == "meme" else []) \
        + (["nba", "nbapicks", "basketball", "baloncesto", "nbabasketball", "nbaenespañol", "nbalatam"] if t == "nba" else []) \
        + MARKET_TAGS.get((post.get("mercado") or "").upper(), [])
    for h in list(seo.get("hashtags") or [])[:10] + base_tags + V.hashtags_for(rows) + list(tx.get("hashtags") or []) + DEFAULT_TAGS:
        h = re.sub(r"[^\wñÑáéíóúÁÉÍÓÚüÜ]", "", str(h))
        k = h.lower()
        if h and k not in seen:
            seen.add(k)
            tags.append(h)
    tx["hashtags"] = tags[:30]
    # Tagged link so the web can tell which post brought each visit, account and payment.
    tx["fb"] = re.sub(r"https://easygoldglitch\.com(/[\w/-]*)?", lambda m: f"https://easygoldglitch.com{m.group(1) or '/'}?ref=fb_{tag}"[:120],
                      tx["fb"], count=1)
    if "easygoldglitch.com" not in tx["fb"]:
        tx["fb"] += f"\n\nhttps://easygoldglitch.com/?ref=fb_{tag}"

    wfn = lambda r: when(r["kickoffAt"], now) if r.get("kickoffAt") else ""
    tx["_ancla"] = anchor
    tx["_modo"] = modo
    V.set_stats(anchor, modo == "fomo")
    look = choose_look(post, tag, st, "texto" if reel_of == "historia" else reel_of, _plan_style(hist))
    V.set_look(look)
    tx["_redes"] = list(post.get("redes") or [])
    tx["_historia"] = bool(hist)
    tx["_tiktok_seguro"] = tt_safe
    V.set_bg(*illustrations(post, tx, tag))
    shown_keys = [match_key(r) for r in rows] if reel_of in ("picks_dia", "nba") else []
    shown_rows = [{k: r.get(k) for k in ("matchId", "league", "home", "away", "label", "p", "kickoffAt")}
                  for r in rows] if reel_of in ("picks_dia", "nba") else []
    if t == "reel":
        video = V.reel_video(V.reel_script(reel_of, rows, tx, wfn, facts.get("record")), f"{tag}_reel")
        return {"feed": [], "story": None, "video": video, "reel": True, "texts": tx, "shown": shown_keys, "shown_rows": shown_rows}
    if t == "meme":
        if tx.get("meme_formato") == "noticia" and not data.get("tendencias_del_momento"):   # never a news meme without real news
            tx["meme_formato"], tx["meme"] = "tweet", {"texto": (tx.get("meme") or {}).get("reaccion") or tx.get("cover_title", "")}
        feed = R.render([V.meme(tx.get("meme_formato") or "", tx.get("meme") or {}, 1080, 1350)], 1080, 1350, f"{tag}_feed")
        video = V.reel_video(V.reel_script("meme", [], tx, wfn), f"{tag}_reel")
        return {"feed": feed, "story": None, "video": video, "reel": False, "texts": tx, "shown": []}   # memes stay images

    def slides(w: int, h: int) -> list[str]:
        if t == "resultados":
            pages = [V.cover(tx["cover_title"], tx["cover_subtitle"], list(dict.fromkeys(r["league"] for r in rows)), w, h)]
            per = 6 if h > 1400 else 5
            for i in range(0, min(len(rows), per * 3), per):
                pages.append(V.results(rows[i:i + per], data["won"], data["n"], w, h))
            return pages + [V.cta(w, h)]
        if t in ("picks_dia", "nba"):
            pages = [V.cover(tx["cover_title"], tx["cover_subtitle"], list(dict.fromkeys(r["league"] for r in rows)), w, h)]
            pages += [V.pick(r, i + 1, len(rows), wfn(r), w, h) for i, r in enumerate(rows)]
            return pages + [V.cta(w, h)]
        eyebrow = {"pregunta": "Tu turno", "mito_dato": "Mito vs dato", "sabias_que": "¿Sabías que…?",
                   "noticia": "Noticia del día"}.get(t, "Aprende a leer datos")
        return [V.text_card(tx.get("edu_title") or tx["cover_title"], tx.get("edu_body") or tx["cover_subtitle"], eyebrow, w, h)] + (
            [V.cta(w, h)] if h > 1400 else [])

    feed = R.render(slides(1080, 1350), 1080, 1350, f"{tag}_feed")
    if feed and os.environ.get("REDES_IMG_ARTE", "0") != "0":     # the cover in one of the 23 animation art styles
        try:
            import goldglitch_arte as AR
            est = AR.estilo_para(tag, (st or {}).get("img_estilos") if isinstance(st, dict) else None)
            kick = {"picks_dia": "Picks del día", "nba": "NBA", "resultados": "Resultados"}.get(t) or \
                {"pregunta": "Tu turno", "mito_dato": "Mito vs dato", "sabias_que": "¿Sabías que…?", "noticia": "Noticia"}.get(t, "El dato")
            cov = AR.still(tx.get("edu_title") or tx.get("cover_title") or "", tx.get("cover_subtitle") or "", kick, est,
                           feed[0].replace(".jpg", f"_{est}.jpg"))
            if cov:
                feed[0] = cov
                if isinstance(st, dict):
                    st["img_estilos"] = ((st.get("img_estilos") or []) + [est])[-20:]
                log(f"  Portada en estilo {est}")
        except Exception as e:
            log(f"  portada con estilo: {e}")
    if feed and t not in ("meme",) and os.environ.get("REDES_PANTALLA", "1") != "0" and len(feed) < 10:
        try:                                   # last slide: the real system (public track record) on a phone
            import goldglitch_pantalla as PT
            lam = PT.lamina(os.path.join(R.OUT, f"{tag}_sistema.jpg"))
            if lam:
                feed = list(feed) + [lam]
        except Exception as e:
            log(f"  lámina del sistema: {e}")
    # TikTok gets the same piece as a fast reel
    video = V.reel_video(V.reel_script(reel_of if reel_of in ("picks_dia", "resultados", "nba", "historia") else "texto", rows, tx, wfn,
                                       facts.get("record")), f"{tag}_reel")
    return {"feed": feed, "story": None, "video": video, "reel": _as_reel(t, video), "texts": tx, "shown": shown_keys, "shown_rows": shown_rows}


ANCHOR_P = max(0.90, float(os.environ.get("REDES_ANCLA_P", "0.90")))   # picks are 90%+ since 2026-12-11
TIKTOK_SAFE_BRIEF = (
    "TIKTOK (normas estrictas sobre apuestas): nada de probabilidades de quién gana, pronósticos, picks, predicciones, "
    "aciertos del modelo, '+18', sitio web, enlaces ni registro. Solo la historia, datos históricos verificables (rachas, "
    "récords, goles, minutos) y la pregunta al público. Ganchos que más rompen en deportes: hablarle al espectador "
    "('tú'), adelantar una historia ('nadie te contó que...') o una afirmación que sorprenda, con movimiento desde el "
    "primer cuadro. Cierre: comenta y sigue la cuenta.")
HISTORIA_ENFOQUE = (
    "PIEZA DE INVESTIGACIÓN: la pieza ES la historia de 'historia' (algo que la gente está buscando y discutiendo hoy). "
    "Abre con el conflicto o la pregunta que divide (usa uno de historia.ganchos o uno mejor, sin porcentaje), cuenta "
    "qué pasó en 2 o 3 frases concretas, presenta las dos posturas (postura_a y postura_b) y LUEGO aporta el dato real de "
    "EGG (historia.dato, rachas_de_la_historia o partido_hoy) como argumento. Cierra devolviendo la pregunta al público "
    "para que comente su postura. Prohibido inventar: solo los hechos de la historia y los datos dados. Nada de "
    "'corazonada', 'parche', 'lo sentí' ni 'según el modelo' en el gancho.")


def _plan_style(hist: dict | None) -> str | None:
    """The production plan of a researched story as text (techniques + structure), to pick the matching format."""
    pl = (hist or {}).get("plan") or {}
    if not pl:
        return None
    return " ".join([str(pl.get("formato") or "")] + [str(x) for x in (pl.get("tecnicas") or [])]
                    + [str(x) for x in (pl.get("estructura") or [])])


def _norm_team(s: str) -> str:
    return P._norm(s)


def _story_match(hist: dict, games: list[dict]) -> dict | None:
    """Today's match the story is about (by team names), if any."""
    text = _norm_team(" ".join(str(hist.get(k) or "") for k in ("partido_hoy", "titular", "debate")))
    best = None
    for g in games:
        hits = sum(1 for side in ("home", "away") if g.get(side) and _norm_team(g[side]) in text)
        if hits and (best is None or hits > best[0]):
            best = (hits, g)
    return best[1] if best and best[1].get("kickoffAt") else None


def _as_reel(t: str, video: str | None) -> bool:
    """Instagram and Facebook get the video (reel) instead of the image carousel for almost every piece."""
    return bool(video) and os.environ.get("REDES_TODO_REEL", "1") != "0" and t not in ("meme", "pregunta")
FOMO_SHARE = {"tiktok": 0.7}        # TikTok: mostly curiosity pieces; elsewhere 35 %


LOOK_BRIEF = {   # one brand voice (a private members' data club), five rooms + the signal
    "senal": "SEÑAL (el estilo de la landing): polvo de partículas que pasa de ruido a dato; subtítulos palabra por "
             "palabra, ventana de terminal, sello y círculo a mano; ritmo tranquilo. Tono: una idea por escena, conversado y cercano, frases "
             "cortas que se leen al ritmo de la voz ('Puro ruido, ¿cierto? Y de pronto, mirá: un número.')",
    "toon": "DIBUJO ANIMADO: colores planos y vivos, rayos de sol, el Pibe (la mascota de EGG, un balón con cara) que "
            "reacciona y habla; letras que rebotan y globos de cómic. Tono: cercano, divertido y curioso, como contarle "
            "algo increíble a un amigo; frases cortas con ritmo ('¿Te cuento algo loco? Mira esto.')",
    "club": "EL SALÓN DEL CLUB: negro y oro, sello de socio; tono de quien entra sin hacer fila: pocas palabras, "
            "seguras pero de tú a tú ('Esta noche el dato es uno solo, ve.')",
    "stmoritz": "ST. MORITZ: crema, azul alpino y oro viejo, aire de temporada de invierno; tono sereno y elegante pero cálido, "
                "como invitación privada de un amigo ('Temporada de Champions. Reservado para quien mira los números.')",
    "esmeralda": "ESMERALDA: verde profundo con vetas de oro, mucho estilo y calle de lujo; tono con swagger, "
                 "confiado, juvenil, con personalidad propia ('El verde es el color del que ya lo sabía.')",
    "bbc": "CLUB DE MILLONARIOS: azul noche, diamantes y oro; tono de conversación entre socios, ambición sin "
           "gritar ('Los que ganan no adivinan: leen.')",
    "noche": "NOCHE PRIVADA: negro terciopelo y luz de oro, cierre de jornada; tono íntimo, de confidencia "
             "('Te cuento algo antes de que empiece.')",
}


def _fmt_brief(fid: str) -> str:
    try:
        import goldglitch_formatos as FM
        return FM.brief(fid)
    except Exception:
        return ""


def choose_look(post: dict, tag: str, st: dict | None, tema: str | None = None, estilo: str | None = None) -> str:
    """Visual format of the video: one of the 40 formats (goldglitch_formatos), clickbait first, no repeats of the
    last 12. Falls back to the old rotation if that module is missing."""
    try:
        import goldglitch_formatos as FM
        if st is not None and st.get("_look_tag") == tag and st.get("_look") in FM.BY_ID:
            return st["_look"]
        fid = FM.elegir(st, tag, tema, estilo)
        if st is not None:
            st["_look_tag"], st["_look"] = tag, fid
        return fid
    except ImportError:
        pass
    if st is not None and st.get("_look_tag") == tag and st.get("_look") in V.LOOKS:
        return st["_look"]
    looks = list(V.LOOKS)
    recent = list((st or {}).get("looks_recientes") or [])[-2:]
    h = int(hashlib.md5(f"look|{tag}".encode()).hexdigest()[:6], 16)
    cands = [x for x in looks if x not in recent] or looks
    look = cands[h % len(cands)]
    if st is not None:
        st["_look_tag"], st["_look"] = tag, look
        st["looks_recientes"] = (recent + [look])[-6:]
    return look


def piece_mode(post: dict, tag: str) -> str:
    """'pick' shows the pick; 'fomo' shows the match's numbers but hides the market, to make people want the rest.
    The daily appointments (picks, results, NBA) always show the picks."""
    if post["type"] in ("picks_dia", "resultados", "nba") or post.get("obligatorio"):
        return "pick"
    if post.get("modo") in ("pick", "fomo"):
        return post["modo"]
    nets = post.get("redes") or []
    share = FOMO_SHARE.get(nets[0], 0.35) if len(nets) == 1 else 0.3
    return "fomo" if int(hashlib.md5(f"modo|{tag}".encode()).hexdigest()[:4], 16) / 65535 < share else "pick"


def anchor_pick(facts: dict, now: datetime, soon: float, shown: set[str] | None, tag: str) -> dict | None:
    """The 85%+ pick of today that a video is built around: top leagues first, not shown yet if possible, and varied
    between videos (one of the five strongest)."""
    pool = [r for r in facts.get("upcoming") or [] if float(r.get("p") or 0) >= ANCHOR_P
            and float(r.get("kickoffAt") or 0) > soon and same_day(r, now)]
    pool = [r for r in pool if V.top_league(r.get("league"))] or pool
    import goldglitch_foco as F
    fo = F.foco(facts.get("upcoming") or [], now)
    if fo["modo"] == "champions":                  # Champions day: the day's pick is a Champions pick when there is one
        pool = [r for r in pool if F.es_champions(r)] or pool
    if not pool:
        return None
    unshown = [r for r in pool if match_key(r) not in (shown or set())]
    best = sorted(unshown or pool, key=lambda r: -float(r["p"]))[:5]
    return best[int(hashlib.md5(tag.encode()).hexdigest()[:6], 16) % len(best)]


class SkipPiece(RuntimeError):
    pass


MARKET_TAGS = {"MX": ["ligamx", "futbolmexicano"], "US": ["futbolhispano", "mls"], "AR": ["futbolargentino", "ligaprofesional"],
               "ES": ["laliga", "futbolespañol"], "CL": ["futbolchileno"], "PE": ["futbolperuano", "liga1"],
               "CO": ["futbolcolombiano", "ligacolombiana"], "LATAM": ["futbollatino", "futbolsudamericano"]}
DEFAULT_TAGS = ["futbol", "estadisticasdefutbol", "datosdefutbol", "futbollatino", "analisisdefutbol", "futbolcolombiano",
                "ligacolombiana", "championsleague", "futbolinternacional", "datoscuriosos", "futboltotal", "hinchas",
                "futbolsudamericano", "sabiasque", "deportes"]
TAGS_N = {"ig": min(IG_HASHTAGS, int(os.environ.get("REDES_TAGS_IG", "15"))), "tiktok": int(os.environ.get("REDES_TAGS_TT", "8")),
          "fb": int(os.environ.get("REDES_TAGS_FB", "5")), "yt": min(15, int(os.environ.get("REDES_TAGS_YT", "6")))}
SPAM_TAGS = re.compile(r"^(fyp|foryou|foryoupage|parati|paratii|viral|viralvideo|trending|xyzbca|explore|explorepage|tiktok|"
                       r"reels|reel|instagood|followme|follow|like4like|likeforlike|goldglitchstats)$", re.I)
SITE_REF = {"tiktok": "tt", "instagram": "ig", "facebook": "fb", "youtube": "yt"}
FIRST_COMMENT = {   # the first comment on every post: free sign-up (alerts + detailed stats), no charge
    # TikTok: no site, no sign-up, no "alertas" (Dec 18 2026: TikTok flags off-platform redirection on this niche)
    "tiktok": ["¿Vos qué decís: el dato manda o manda la camiseta? Te leo.",
               "¿Lo sabías o te enteraste acá? Contame en una palabra.",
               "¿Qué partido querés que analicemos mañana? El más pedido sale."],
    "instagram": ["Gratis, sin pagar nada: registrate en easygoldglitch.com (enlace en la bio) y recibí las alertas de cada partido con sus estadísticas a detalle.",
                  "EGG no cobra: te registrás en el enlace de la bio para recibir alertas y ver las estadísticas a detalle de cada partido."],
    "facebook": ["EGG es gratuito: regístrese en la página para recibir alertas y ver las estadísticas a detalle de cada partido. No se cobra nada. ¿Qué partido quiere que analicemos?",
                 "Sin costo: con el registro gratis recibe alertas y ve las estadísticas completas de cada partido. El enlace está en la información de la página."],
    "youtube": ["Las estadísticas completas de cada partido están en el enlace de la descripción. ¿Qué partido querés que analicemos mañana?",
                "¿Lo sabías? Contame en los comentarios. Más datos de cada partido en el enlace de la descripción."],
}


def first_comment_text(net: str, seed: str) -> str:
    pool = FIRST_COMMENT[net]
    return pool[int(hashlib.md5(f"{net}|{seed}".encode()).hexdigest()[:6], 16) % len(pool)]


SIGNATURES = {    # who we are + free sign-up, said differently each time
    "tiktok": ["Seguinos: un dato así cada día.",
               "Easy Gold Glitch · el dato que nadie mira.",
               "Solo datos de fútbol. Seguinos para el próximo."],
    "ig": ["EGG · estadística de fútbol con un modelo propio. Gratis: registrate en la bio para alertas y estadísticas a detalle.",
           "Guardalo para antes del partido. Todo gratis: registro en la bio, sin pagar nada.",
           "Cada día, el dato que nadie mira. Gratis: alertas y estadísticas a detalle con el registro de la bio."],
    "fb": ["En EGG calculamos la probabilidad de cada partido con un modelo propio. Es gratis: regístrese para recibir alertas y ver las estadísticas a detalle.",
           "¿Usted qué piensa? Lo leemos todo. EGG es gratuito: con el registro recibe alertas de cada partido.",
           "Somos EGG: estadística de fútbol, partido por partido, gratis. Sin cobros, solo registro."],
    "yt": ["EGG analiza cada partido con un modelo estadístico propio. Gratis: registrate para alertas y estadísticas a detalle. Suscribite.",
           "Estadística de fútbol, partido por partido, 100% gratis. Suscribite y activá la campanita."],
}


FB_SHARE = ["Compartilo con el amigo que siempre discute de fútbol 👇", "Etiquetá al hincha que tiene que ver esto.",
            "¿Estás de acuerdo? Comentá y compartilo con tu grupo de fútbol.", "Mandáselo a tu parche antes del partido.",
            "Dale compartir si te sirvió, y contanos cómo lo ves."]


def caption(tx: dict, key: str) -> str:
    """Text + hashtags. Every '#' counts: Instagram drops the WHOLE caption when a post has more than 30, so numbering
    like '#1' in the text becomes 'Nº1' and hashtags written inside the text move to the hashtag block.
    Instagram: REDES_IG_HASHTAGS (30); TikTok: 10 (big + topic); Facebook: 8. Never empty."""
    text = tx.get(key) or ((tx.get("fb") or "").replace("ref=fb", "ref=yt") if key == "yt" else "")
    if key == "fb":     # Meta allows only 2 posts with links per month to pages without Meta Verified: never put one
        text = re.sub(r"\s*(https?://\S+|(www\.)?easygoldglitch\.com\S*)", "", str(text or "")).rstrip(" :→-👉👇")
        hh = int(hashlib.md5(text.encode()).hexdigest()[:2], 16)
        if not re.search(r"compart|etiquet", text, re.I):     # Facebook ranks shares and comments above all
            text += "\n\n" + FB_SHARE[hh % len(FB_SHARE)]
        if "perfil" not in text.lower():
            if hh % 3 == 0:   # not on every post
                text += "\n\nGratis: el historial y las estadísticas a detalle están en el enlace del perfil."
    body = re.sub(r"#(\d)", r"Nº\1", str(text or ""))
    inline = re.findall(r"(?<![\w&])#([^\W\d][\w]*)", body)
    body = re.sub(r"[ \t]*(?<![\w&])#[^\W\d][\w]*", "", body).rstrip()
    seen, tags = set(), []
    for h in inline + list(tx.get("hashtags") or []) + DEFAULT_TAGS:
        h = re.sub(r"[^\wñÑáéíóúÁÉÍÓÚüÜ]", "", str(h))
        if h and h.lower() not in seen:
            seen.add(h.lower())
            tags.append(h)
    h = int(hashlib.md5(body.encode()).hexdigest()[:6], 16)
    if key == "tiktok" and TIKTOK_SAFE:                   # no site, no sign-up, nothing that reads as betting
        body = tiktok_clean(body) or "Datos de fútbol"
        return f"{body}\n\n{TT_SAFE_SIGN[h % len(TT_SAFE_SIGN)]}\n\n" + " ".join(
            "#" + t for t in [t for t in tags if not re.search(r"pron|pick|apuest|bet|cuota|tip", t, re.I)][:TAGS_N["tiktok"]])
    if not re.search(r"gratis|gratuit", body, re.I) and h % 3 == 0:   # the sign-up line in one caption of three, not all
        pool = SIGNATURES.get(key, SIGNATURES["ig"])
        body += "\n\n" + pool[h % len(pool)]
    tags = [t for t in tags if not SPAM_TAGS.match(t)]
    if key in ("tiktok", "yt"):   # TikTok and YouTube flag betting language: statistics words only, no betting tags
        from goldglitch_lenguaje import safe_tags, safe_text
        body, tags = safe_text(body), safe_tags(tags)
    if key == "yt":       # YouTube: the first 3 hashtags show above the title; more than 15 and it ignores them all
        tags = ["Shorts"] + [t for t in tags if t.lower() != "shorts"]
    # more reach (Dec 2026): specific first, then mid-size, then broad; never the spam ones (#fyp, #viral…)
    n = TAGS_N.get(key, 8)
    return f"{body}\n\n{' '.join('#' + h for h in tags[:n])}".strip()


def publish(post: dict, piece: dict, meta: Meta | None, tt: TikTok | None, dry: bool) -> None:
    """Each network separately; what already went out is not repeated on the next try."""
    done = post.setdefault("done", {})
    tx = piece["texts"]
    jobs = []
    local = getattr(meta, "local", False)          # browser mode takes files; the API needs public URLs
    src = (lambda p: p) if local else upload
    for net in (meta, tt):                         # mood for the platform's trending audio (screen agents)
        if net is not None:
            try:
                net.audio_vibe = str(tx.get("audio_vibe") or "")[:60]
            except AttributeError:
                pass
    if meta and meta.ig and piece.get("reel"):
        jobs.append(("instagram", lambda: meta.ig_reel(src(piece["video"]), caption(tx, "ig"))))
    elif meta and meta.ig:
        jobs.append(("instagram", lambda: meta.ig_carousel([src(p) for p in piece["feed"]], caption(tx, "ig"))
                     if len(piece["feed"]) > 1 else meta.ig_image(src(piece["feed"][0]), caption(tx, "ig"))))
    if meta and meta.ig and piece.get("story"):          # story pointing to the new post
        jobs.append(("instagram_historia", lambda: meta.ig_story(src(piece["story"]))))
    if meta and getattr(meta, "fb", True) and (piece.get("reel") or (post["type"] == "sabias_que" and piece.get("video"))):
        jobs.append(("facebook", lambda: meta.fb_video(piece["video"], caption(tx, "fb"), tx.get("cover_title", ""))))
    elif meta and getattr(meta, "fb", True):
        jobs.append(("facebook", lambda: meta.fb_photos(piece["feed"], caption(tx, "fb"))))
    if meta and getattr(meta, "fb", True) and piece.get("story") and hasattr(meta, "fb_story"):
        jobs.append(("facebook_historia", lambda: meta.fb_story(src(piece["story"]))))
    if tt:
        jobs.append(("tiktok", lambda: tt.video(V.tiktok_copy(piece.get("video_tiktok") or piece["video"]), caption(tx, "tiktok"))))
    if YT is not None and piece.get("video"):
        YT.audio_vibe = str(tx.get("audio_vibe") or "")[:60]
        from goldglitch_lenguaje import safe_text
        title = safe_text(str(tx.get("yt_title") or tx.get("reel_hook") or tx.get("cover_title") or "Datos de fútbol"))[:90]
        jobs.append(("youtube", lambda: YT.short(piece["video"], f"{title} #Shorts"[:100], caption(tx, "yt"))))
    nets = post.get("redes") or ["instagram", "facebook", "tiktok", "youtube"]   # each network's audience (plan)
    paused = paused_nets()
    if paused & set(nets):
        log(f"  en pausa, no se publica en: {', '.join(sorted(paused & set(nets)))}")
    if tiktok_unsafe_piece(post) and "tiktok" in nets:
        paused = paused | {"tiktok"}
        log("  TikTok en modo seguro: las piezas de pronósticos no van a TikTok")
    jobs = [(n, f) for n, f in jobs if n.split("_")[0] in nets and n.split("_")[0] not in paused]
    for net, fn in jobs:
        if net in done or (net.endswith("_historia") and net.split("_")[0] not in done and not dry):
            continue        # a story only goes up once its post is on the profile
        if dry:
            log(f"  (dry-run) {net}: listo para publicar")
            continue
        try:
            r = fn()
            if r == "ensayo":
                log(f"  {net}: ensayo completo (sin publicar)")
                continue
            done[net] = r
            log(f"  {net}: publicado ({done[net]})")
            first_comment(net, r, post, {"tiktok": tt, "instagram": meta, "facebook": meta, "youtube": YT}.get(net))
        except (PlatformError, requests.RequestException, RuntimeError) as e:
            post.setdefault("errors", {})[net] = str(e)[:300]
            log(f"  {net}: ERROR {e}")


def first_comment(net: str, ref, post: dict, client) -> None:
    """Right after a post goes up: the first comment invites to sign up (pinned where the network allows)."""
    if net not in FIRST_COMMENT or client is None or not hasattr(client, "first_comment") or (net == "tiktok" and TIKTOK_SAFE):
        return
    done = post.setdefault("done", {})
    if done.get(net + "_comentario") or os.environ.get("REDES_PRIMER_COMENTARIO", "1") == "0":
        return
    text = first_comment_text(net, str(post.get("id") or post.get("when") or ref))
    try:
        r = client.first_comment(net, ref, text)
        if r and r != "ensayo":
            done[net + "_comentario"] = r
            log(f"  {net}: primer comentario ({r})")
    except Exception as e:                  # a missing comment never blocks the post
        log(f"  {net}: primer comentario no se pudo ({str(e)[:160]})")


# ------------------------------------------------------------------ jobs
BROWSER: B.Browser | None = None


def browser_mode() -> bool:
    mode = os.environ.get("REDES_MODO", "").lower()
    if mode in ("navegador", "api"):
        return mode == "navegador"
    return not (os.environ.get("META_PAGE_TOKEN") or os.environ.get("TIKTOK_CLIENT_KEY"))


YT = None        # YouTube Shorts agent (screen agent with your Claude plan), set by clients()
AGENT = None


def clients(rehearsal: bool = False) -> tuple[Meta | B.BrowserMeta | None, TikTok | B.BrowserTikTok | None]:
    global BROWSER
    meta = tt = None
    if browser_mode():
        if not B.profile_ready():
            log("Modo navegador sin sesión: ejecuta conectar_redes.bat (una vez).")
            return None, None
        cfg = B.load_config()
        sess = B.brave_sessions(cfg)
        BROWSER = B.Browser(rehearsal=rehearsal)
        key = os.environ.get("ANTHROPIC_API_KEY")
        if key and os.environ.get("REDES_AGENTE_PANTALLA", "1") != "0":
            # Haiku agents that look at the screen and act (computer use). Without a key: the scripted steps below.
            import goldglitch_social_computer as C
            ag = C.ScreenAgent(BROWSER, key, log)
            if sess.get("instagram", True) or sess.get("facebook", True):
                meta = C.AgentMeta(ag, cfg.get("facebook_page") if sess.get("facebook", True) else None,
                                   sess.get("instagram", True), rehearsal)
            if sess.get("tiktok", True):
                tt = C.AgentTikTok(ag, rehearsal)
            return meta, tt
        import goldglitch_claude_cli as CLI
        if CLI.available() and os.environ.get("REDES_AGENTE_PANTALLA", "1") != "0":
            # Same Haiku agents, through Claude Code with your Claude plan. The MCP server opens the browser itself.
            import goldglitch_social_computer as C
            BROWSER = None
            ag = C.CliScreenAgent(log)
            global YT, AGENT
            AGENT = ag
            YT = C.AgentYouTube(ag, rehearsal) if sess.get("youtube") else None
            if sess.get("instagram", True) or sess.get("facebook", True):
                meta = C.AgentMeta(ag, cfg.get("facebook_page") if sess.get("facebook", True) else None,
                                   sess.get("instagram", True), rehearsal)
            if sess.get("tiktok", True):
                tt = C.AgentTikTok(ag, rehearsal)
            return meta, tt
        log("Sin ANTHROPIC_API_KEY ni Claude Code: se usan los pasos automáticos sin agente de pantalla.")
        if sess.get("instagram", True) or sess.get("facebook", True):
            meta = B.BrowserMeta(BROWSER, cfg.get("facebook_page") if sess.get("facebook", True) else None,
                                 instagram=sess.get("instagram", True))
        if sess.get("tiktok", True):
            tt = B.BrowserTikTok(BROWSER)
        return meta, tt
    if os.environ.get("META_PAGE_ID") and os.environ.get("META_PAGE_TOKEN"):
        meta = Meta(os.environ["META_PAGE_ID"], os.environ["META_PAGE_TOKEN"], os.environ.get("IG_USER_ID") or None)
    if os.environ.get("TIKTOK_CLIENT_KEY") and os.environ.get("TIKTOK_CLIENT_SECRET"):
        tt = TikTok(os.environ["TIKTOK_CLIENT_KEY"], os.environ["TIKTOK_CLIENT_SECRET"], os.environ.get("TIKTOK_PRIVACY", "SELF_ONLY"))
        try:
            tt.token()
        except PlatformError as e:
            log(f"TikTok sin conectar: {e}")
            tt = None
    return meta, tt


LOCK = os.path.join(HERE, "redes.lock")


def take_lock(wait_s: int = 0) -> bool:
    """One worker at a time (the browser profile can only be open once). Stale locks (>45 min) are ignored."""
    end = time.time() + wait_s
    while True:
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            return True
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(LOCK) > 45 * 60:
                    os.remove(LOCK)
                    continue
            except OSError:
                continue
            if time.time() >= end:
                return False
            time.sleep(15)


def drop_lock() -> None:
    try:
        os.remove(LOCK)
    except OSError:
        pass


def publish_now(posts: list[dict]) -> None:
    """Publish the committee's immediate post(s) right away (after an extraordinary meeting)."""
    if not take_lock(wait_s=20 * 60):
        log("Publicación inmediata: los agentes siguen ocupados; queda para la próxima vuelta")
        return
    global BROWSER
    try:
        now = datetime.now(TZ)
        today = now.strftime("%Y-%m-%d")
        st = load_json(STATE, {})
        ag = Agents(os.environ.get("ANTHROPIC_API_KEY"))
        meta, tt = clients()
        for i, post in enumerate(posts[:1]):
            post = {**post, "time": now.strftime("%H:%M"), "inmediata": True}
            log(f"Publicación inmediata del comité: {post['type']} — {post.get('angle', '')}")
            try:
                facts = signed("/api/social/feed", {})
                piece = build(post, facts, ag, now, f"{today}_ya{now:%H%M}_{post['type']}", shown_recent(st), st)
                publish(post, piece, meta, tt, False)
                if post.get("done"):
                    remember_shown(st, piece)
            except SkipPiece as e:
                log(f"  se omite: {e}")
                continue
            except Exception as e:
                log(f"  ERROR en la publicación inmediata: {e}")
                continue
            st.setdefault("history", []).append({"day": today, "type": post["type"], "time": post["time"], "angle": post.get("angle"), "hook": post.get("hook"), "historia": post.get("historia"), "mercado": post.get("mercado"), "segmento": post.get("segmento"),
                                                "inmediata": True, "done": list(post.get("done", {})), "errors": post.get("errors", {})})
        save_json(STATE, st)
    finally:
        if BROWSER:
            BROWSER.close()
            BROWSER = None
        drop_lock()


def publish_tiktok(n: int, want: str = "") -> None:
    """Manual TikTok round: n videos, only on TikTok, rotating formats (reel, news, did-you-know, picks, myth vs fact…)."""
    if not take_lock(wait_s=20 * 60):
        log("TikTok manual: los agentes siguen ocupados; inténtalo en unos minutos.")
        return
    global BROWSER
    try:
        _, tt = clients()
        if not tt:
            sess = B.brave_sessions(B.load_config())
            log(f"TikTok manual: no hay sesión de TikTok (Brave: {'sí' if B.uses_brave('tiktok') else 'no'}, "
                f"sesión: {sess.get('tiktok')}). Corre conectar_tiktok_brave.bat.")
            return
        st = load_json(STATE, {})
        ag = Agents(os.environ.get("ANTHROPIC_API_KEY"))
        types = [want] if want else G.FILL_TYPES["tiktok"]
        start = int(st.get("tiktok_manual_i") or 0)
        ok = 0
        for i in range(n):
            now = datetime.now(TZ)
            today = now.strftime("%Y-%m-%d")
            t = types[(start + i) % len(types)]
            post = {"type": t, "time": now.strftime("%H:%M"), "redes": ["tiktok"], "inmediata": True,
                    "angle": "", "topic": "", "hook": "", "cta": "Datos gratis en el enlace del perfil"}
            log(f"TikTok manual {i + 1}/{n}: {t}")
            try:
                facts = signed("/api/social/feed", {})
                piece = build(post, facts, ag, now, f"{today}_tt{now:%H%M%S}_{t}", shown_recent(st), st)
                piece["story"] = None
                publish(post, piece, None, tt, False)
                if "tiktok" in (post.get("done") or {}):
                    ok += 1
                    remember_shown(st, piece)
            except SkipPiece as e:
                log(f"  se omite: {e}")
            except Exception as e:
                log(f"  ERROR: {e}")
            st.setdefault("history", []).append({"day": today, "type": t, "time": post["time"], "inmediata": True,
                                                "manual_tiktok": True, "done": list(post.get("done", {})),
                                                "errors": post.get("errors", {})})
        st["tiktok_manual_i"] = start + n
        save_json(STATE, st)
        log(f"TikTok manual: {ok} de {n} publicados")
    finally:
        if BROWSER:
            BROWSER.close()
            BROWSER = None
        drop_lock()


def week_of(now: datetime) -> str:
    return now.strftime("%G-W%V")


def office() -> None:
    try:
        import goldglitch_oficina as O
        O.build()
    except Exception as e:
        log(f"Oficina: no se pudo actualizar ({e})")


def tick(dry: bool) -> None:
    if os.environ.get("REDES_PAUSA") == "1":
        log("En pausa (REDES_PAUSA=1).")
        return
    if not take_lock():
        log("Otra tarea de redes está trabajando (reunión o publicación inmediata); esta vuelta se salta.")
        return
    try:
        _tick(dry)
    finally:
        drop_lock()
        office()


def _tick(dry: bool) -> None:
    now = datetime.now(TZ)
    st = load_json(STATE, {})
    ag = Agents(os.environ.get("ANTHROPIC_API_KEY"))
    if ag.offline:
        log("Sin ANTHROPIC_API_KEY ni Claude Code: los textos salen de plantillas (sin IA).")
    elif ag.cli:
        log("Agentes con tu plan de Claude (Claude Code, Haiku 5.5).")
    meta, tt = clients()
    today = now.strftime("%Y-%m-%d")
    try:                                   # what is trending now (cached 2 h) for the committee, memes and hooks
        T.get(log)
    except Exception as e:
        log(f"Tendencias no disponibles: {e}")

    # 1) plan of the day (after 07:00): the growth committee decides it; the Estratega is the fallback
    if st.get("day") != today and now.hour >= 7:
        facts = signed("/api/social/feed", {})
        memory = open(MEMORY, encoding="utf-8").read() if os.path.exists(MEMORY) else ""
        try:                                # research first: how the niche's most-viewed videos are made (daily)
            import goldglitch_nicho as N
            N.build(log, temas=[t["busqueda"] for t in P.football_trends(T.get(log))[:3]])
        except Exception as e:
            log(f"Estudio del nicho: {e}")
        try:                                # then today's stories, before anyone plans anything
            P.build(facts, log)
        except Exception as e:
            log(f"Investigación: no se pudo armar la pauta ({e})")
        plan = G.plan_for(today)
        if plan is None and not ag.offline and os.environ.get("REDES_COMITE", "1") != "0":
            try:
                res = G.Committee(os.environ.get("ANTHROPIC_API_KEY"), signed, st, facts, log).meet(today)
                plan = G.plan_for(today)
                if plan is not None and res.get("ahora"):
                    plan = [{**res["ahora"][0], "time": datetime.now(TZ).strftime("%H:%M"), "inmediata": True}] + plan
            except Exception as e:
                log(f"El comité no pudo reunirse ({e}); planea el Estratega")
        plan = plan or ag.plan(f"{now:%A %d/%m/%Y}", facts, memory)
        plan = G.with_mandatory(plan, today, st)        # morning picks + night results always go
        plan = G.fill_per_network(G.rebalance(plan, today), today)   # the daily budget per network, from the pauta
        st = {**st, "day": today, "plan": plan, "plan_v": G.plan_version(today), "history": (st.get("history") or [])[-60:]}
        log("Plan de hoy: " + ", ".join(f"{p['time']} {p['type']}" for p in plan))
        save_json(STATE, st)
    elif st.get("day") == today and G.plan_version(today) > float(st.get("plan_v") or 0):
        # an extraordinary meeting changed today's plan: keep what already went out, take the new pending posts
        kept = [p for p in st.get("plan") or [] if p.get("status") in ("done", "skipped")]
        new = [p for p in G.fill_per_network(G.plan_for(today) or [], today) if p["time"] > now.strftime("%H:%M")]
        st["plan"], st["plan_v"] = kept + new, G.plan_version(today)
        log("Plan actualizado por reunión extraordinaria: " + ", ".join(f"{p['time']} {p['type']}" for p in new))
        save_json(STATE, st)

    if st.get("day") == today and now.hour >= 7:      # midday refresh of the research (news move during the day)
        try:
            if time.time() - float(P.get(today).get("ts") or 0) > P.REFRESH_H * 3600:
                P.build(signed("/api/social/feed", {}), log)
        except Exception as e:
            log(f"Investigación: {e}")

    try:                                   # the day was planned while Claude was signed out: redo it with research now
        import goldglitch_claude_cli as CC
        if (st.get("day") == today and now.hour >= 7 and st.get("repauta") != today and not CC.login_expired()
                and (P.get(today).get("fuente") in (None, "tendencias"))):
            st["repauta"] = today
            log("Claude volvió: se rehace la pauta con investigación y se re-balancea el plan de hoy")
            P.build(signed("/api/social/feed", {}), log)
            st["fill_v"] = None                    # forces the re-balance below with the new stories
            save_json(STATE, st)
    except Exception as e:
        log(f"Investigación: no se pudo rehacer la pauta ({e})")

    if st.get("day") == today and st.get("fill_v") != getattr(G, "FILL_V", 1):   # new daily budget: re-balance today now
        before = len([p for p in st.get("plan") or [] if p.get("status") not in ("done", "skipped")])
        if not P.get(today):
            try:
                P.build(signed("/api/social/feed", {}), log)
            except Exception as e:
                log(f"Investigación: {e}")
        st["plan"] = G.fill_per_network(G.rebalance(G.add_new_slots(st.get("plan") or [], today), today), today)
        st["fill_v"] = getattr(G, "FILL_V", 1)
        after = len([p for p in st["plan"] if p.get("status") not in ("done", "skipped")])
        log(f"Plan de hoy re-balanceado (menos y mejores, todo desde la pauta): {before} → {after} piezas pendientes")
        save_json(STATE, st)

    # 1c) follow-up: every pick we showed gets its own "how did it go?" reel once its match is settled
    try:
        if not dry and 8 <= now.hour <= 23 and st.get("day") == today:
            plan_follow_ups(st, now)
    except Exception as e:
        log(f"Seguimiento: {e}")

    # 2) posts that are due — but not while Claude Code's sign-in is expired: every publish would fail after the
    #    whole render (that is what happened Dec 17-18: two days of videos made and none published)
    try:
        import goldglitch_claude_cli as CC
        if CC.login_expired() and not CC.check_login():
            log("NO SE PUBLICA: " + CC.LOGIN_MSG)
            save_json(STATE, st)
            return
    except Exception as e:
        log(f"  revisión de la sesión de Claude Code: {e}")
    for i, post in enumerate(st.get("plan") or []):
        if post.get("status") in ("done", "skipped") or post["time"] > now.strftime("%H:%M"):
            continue
        hh, mm = map(int, post["time"].split(":"))
        if now - now.replace(hour=hh, minute=mm, second=0, microsecond=0) > timedelta(hours=2) and not post.get("tries") \
                and not (post.get("obligatorio") and (post["type"] == "resultados" or now.hour < 20)):
            post["status"] = "skipped"  # the PC was off: publishing a 9 a.m. piece at night makes no sense
            log(f"Se omite {post['type']} de las {post['time']}: ya pasó su hora")
            continue
        post["tries"] = post.get("tries", 0) + 1
        log(f"Publicando {post['type']} ({post['time']}), intento {post['tries']}")
        try:
            facts = signed("/api/social/feed", {})
            if (post["type"] == "resultados" and not facts["results"]) or (post["type"] == "picks_dia" and not facts["upcoming"]):
                post["status"] = "skipped"
                log("  sin datos para esta pieza: se omite")
                continue
            try:
                piece = build(post, facts, ag, now, f"{today}_{i}_{post['type']}", shown_recent(st), st)
            except SkipPiece as e:
                post["status"] = "skipped"
                log(f"  se omite: {e}")
                save_json(STATE, st)
                continue
            publish(post, piece, meta, tt, dry)
            if post.get("done") and not dry:
                remember_shown(st, piece)
            nets = {"instagram"} if meta and meta.ig else set()
            nets |= {"facebook"} if meta and getattr(meta, "fb", True) else set()
            nets |= {"tiktok"} if tt else set()
            nets |= {"youtube"} if YT is not None else set()
            nets &= set(post.get("redes") or ["instagram", "facebook", "tiktok", "youtube"])
            nets -= paused_nets() | ({"tiktok"} if tiktok_unsafe_piece(post) else set())
            if dry or nets <= set(post.get("done", {})) or post["tries"] >= MAX_TRIES:
                post["status"] = "done"
                if post.get("historia") and not dry:
                    P.mark_used(str(post["historia"]))
                st.setdefault("history", []).append({"day": today, "type": post["type"], "time": post["time"], "angle": post.get("angle"), "hook": post.get("hook"), "historia": post.get("historia"), "mercado": post.get("mercado"), "segmento": post.get("segmento"),
                                                    "done": list(post.get("done", {})), "errors": post.get("errors", {})})
        except Exception as e:  # keep the loop alive; the next tick retries
            post.setdefault("errors", {})["build"] = str(e)[:300]
            log(f"  ERROR armando la pieza: {e}")
            if post["tries"] >= MAX_TRIES:
                post["status"] = "skipped"
        save_json(STATE, st)

    # 3) comments
    last = st.get("community_at", 0)
    if meta and not getattr(meta, "local", False) and time.time() - last >= COMMUNITY_EVERY_MIN * 60 and 7 <= now.hour <= 23:
        community(st, meta, ag, dry)
        st["community_at"] = time.time()
        save_json(STATE, st)

    # 3c) community management: replies and likes on every network, every REDES_COMUNIDAD_HORAS between 10:00 and 22:00
    every = float(os.environ.get("REDES_COMUNIDAD_HORAS", "3") or 3)
    if AGENT is not None and not dry and 10 <= now.hour < 22 and time.time() - float(st.get("community_at") or 0) > every * 3600:
        import goldglitch_social_computer as C
        sess = B.brave_sessions(B.load_config())
        nets = [n for n in ("youtube", "instagram", "facebook", "tiktok") if sess.get(n, n != "youtube") and n not in paused_nets()]
        res = C.community_round(AGENT, nets, B.load_config().get("facebook_page"), log)
        st["community_at"] = time.time()
        st.setdefault("community", []).append({"at": now.strftime("%Y-%m-%d %H:%M"),
                                               **{k: f"{v[0]}: {v[1][:300]}" for k, v in res.items()}})
        st["community"] = st["community"][-30:]
        save_json(STATE, st)

    # 4) weekly study session in the office library (Sundays from 15:00)
    if now.weekday() == 6 and now.hour >= 15 and st.get("study_week") != week_of(now) and not ag.offline:
        try:
            G.study(os.environ.get("ANTHROPIC_API_KEY"), signed, st, signed("/api/social/feed", {}), log)
        except Exception as e:
            log(f"Sesión de estudio: {e}")
        st["study_week"] = week_of(now)
        save_json(STATE, st)

    # 5) weekly report (Mondays from 09:00)
    week = now.strftime("%G-W%V")
    if now.weekday() == 0 and now.hour >= 9 and st.get("report_week") != week:
        report(st, meta, ag)
        st["report_week"] = week
        save_json(STATE, st)


def community(st: dict, meta: Meta, ag: Agents, dry: bool) -> None:
    seen = set(st.get("seen_comments") or [])
    comments = []
    for fn in (meta.ig_recent_comments, meta.fb_recent_comments):
        try:
            comments += [c for c in fn() if c["id"] not in seen]
        except (PlatformError, requests.RequestException) as e:
            log(f"Comentarios: no se pudieron leer ({e})")
    if not comments:
        return
    actions = ag.moderate(comments[:40])
    for c, a in zip(comments[:40], actions):
        try:
            if a["action"] == "reply" and a.get("text"):
                if not dry:
                    meta.reply(c, a["text"])
                log(f"Comentario {c['net']} de {c.get('user')}: respondido")
            elif a["action"] == "hide":
                if not dry:
                    meta.hide(c)
                log(f"Comentario {c['net']} de {c.get('user')}: oculto")
        except (PlatformError, requests.RequestException) as e:
            log(f"Comentario {c['id']}: ERROR {e}")
        seen.add(c["id"])
    st["seen_comments"] = list(seen)[-3000:]


def report(st: dict, meta: Meta | None, ag: Agents) -> None:
    insights = []
    if meta:
        try:
            insights = meta.ig_insights(7)
        except (PlatformError, requests.RequestException) as e:
            log(f"Informe: sin métricas de Instagram ({e})")
    memory = open(MEMORY, encoding="utf-8").read() if os.path.exists(MEMORY) else ""
    notes = ag.review(insights, (st.get("history") or [])[-30:], memory)
    with open(MEMORY, "w", encoding="utf-8") as f:
        f.write(notes)
    log("Informe semanal listo (redes_memoria.md):\n" + notes)


def prueba() -> None:
    """Sample pieces with fake data, no AI and no networks: to look at the design."""
    now = datetime.now(TZ)
    k = int((now + timedelta(hours=5)).timestamp() * 1000)
    facts = {"upcoming": [
        {"league": "LaLiga", "home": "Real Madrid", "away": "Sevilla", "kickoffAt": k, "label": "Total de goles: Más de 1.5", "group": "Goles", "p": 0.88},
        {"league": "liga colombiana", "home": "Millonarios", "away": "Nacional", "kickoffAt": k, "label": "Córners totales: Más de 6.5", "group": "Córners", "p": 0.82}],
        "results": [{"home": "Cali", "away": "América", "label": "Tarjetas totales: Más de 2.5", "p": 0.86, "status": "won"},
                    {"home": "Junior", "away": "Santa Fe", "label": "Total de goles: Menos de 3.5", "p": 0.81, "status": "lost"}],
        "record": {"d7": {"won": 30, "n": 37}}}
    ag = Agents(None, offline=True)
    for t in ("resultados", "picks_dia", "educativo"):
        p = build({"type": t, "time": "09:00", "angle": "prueba"}, facts, ag, now, f"prueba_{t}")
        log(f"prueba {t}: {len(p['feed'])} imágenes, video {p['video']}")
    log(f"Mira las piezas en {R.OUT}")


def ensayo() -> None:
    """Browser mode check: a real piece (templates, no AI cost) walked through every network WITHOUT the final click."""
    now = datetime.now(TZ)
    try:
        facts = signed("/api/social/feed", {})
    except Exception as e:
        log(f"ensayo: sin datos de la web ({e}); uso datos de ejemplo")
        facts = None
    if not facts or not facts.get("upcoming"):
        k = int((now + timedelta(hours=5)).timestamp() * 1000)
        facts = {"upcoming": [{"league": "liga colombiana", "home": "Millonarios", "away": "Nacional", "kickoffAt": k,
                               "label": "Córners totales: Más de 6.5", "group": "Córners", "p": 0.82}],
                 "results": [], "record": {"d7": {"won": 0, "n": 0}}}
    piece = build({"type": "picks_dia", "time": now.strftime("%H:%M"), "angle": "ensayo"}, facts, Agents(None, offline=True), now, "ensayo")
    meta, tt = clients(rehearsal=True)
    if not meta and not tt:
        return
    publish({"type": "ensayo"}, piece, meta, tt, dry=False)
    log("Ensayo terminado. Si algún paso falló, la captura está en redes_salida/errores.")


def tiktok_login() -> None:
    key, secret = os.environ.get("TIKTOK_CLIENT_KEY"), os.environ.get("TIKTOK_CLIENT_SECRET")
    if not key or not secret:
        raise SystemExit("Agrega TIKTOK_CLIENT_KEY y TIKTOK_CLIENT_SECRET al .env primero.")
    state = hashlib.sha256(os.urandom(16)).hexdigest()[:16]
    url = TikTok.auth_url(key, TIKTOK_REDIRECT, state)
    print("\n1) Abre este enlace, entra con la cuenta de TikTok de Goldglitch y autoriza:\n\n" + url)
    try:
        import webbrowser
        webbrowser.open(url)
    except Exception:
        pass
    code = input("\n2) Pega aquí el código que muestra la página: ").strip()
    TikTok(key, secret).exchange(code, TIKTOK_REDIRECT)
    print("TikTok conectado.")


def main() -> int:
    load_env()
    args = sys.argv[1:]
    cmd = args[0] if args and not args[0].startswith("-") else "tick"
    dry = "--dry-run" in args
    try:
        if cmd == "tick":
            tick(dry)
        elif cmd == "prueba":
            prueba()
        elif cmd == "conectar":
            B.connect()
        elif cmd == "conectar_brave":       # e.g. conectar_brave tiktok
            B.connect_brave(sys.argv[2:] or ["tiktok"])
        elif cmd == "ensayo":
            ensayo()
        elif cmd == "tiktok-login":
            tiktok_login()
        elif cmd == "ya":                   # publish one piece right now: the next pending one of today's plan, else a meme
            want = sys.argv[2] if len(sys.argv) > 2 else ""
            st = load_json(STATE, {})
            today = datetime.now(TZ).strftime("%Y-%m-%d")
            pending = [p for p in (st.get("plan") or []) if st.get("day") == today and p.get("status") not in ("done", "skipped")]
            post = next((p for p in pending if not want or p.get("type") == want), None)
            post = dict(post) if post else {"type": want or "meme", "angle": "Pieza inmediata: lo que está pasando hoy en el fútbol",
                                            "topic": "tendencia del día", "hook": "", "cta": "Datos gratis en el enlace del perfil"}
            publish_now([post])
            if post.get("time") and pending:     # mark the plan item as handled so the tick does not repeat it
                st = load_json(STATE, {})
                for p in st.get("plan") or []:
                    if p.get("time") == post.get("time") and p.get("type") == post.get("type"):
                        p["status"] = "done"
                save_json(STATE, st)
        elif cmd == "tiktok":               # publish N TikToks now: tiktok [n] [tipo]
            args = sys.argv[2:]
            n = int(next((a for a in args if a.isdigit()), "1"))
            want = next((a for a in args if not a.isdigit()), "")
            publish_tiktok(min(max(n, 1), 10), want)
        elif cmd == "comunidad":            # one community round now (replies + likes on every connected network)
            clients()
            if AGENT is None:
                print("Necesitas Claude Code con tu sesión de Claude (probar_claude_pro.bat).")
                return 1
            import goldglitch_social_computer as C
            if not take_lock(wait_s=20 * 60):
                log("Comunidad: los agentes están ocupados; inténtalo en unos minutos.")
                return 1
            try:
                sess = B.brave_sessions(B.load_config())
                nets = [n for n in ("youtube", "instagram", "facebook", "tiktok") if sess.get(n, n != "youtube") and n not in paused_nets()]
                for net, (r, d) in C.community_round(AGENT, nets, B.load_config().get("facebook_page"), log).items():
                    log(f"Comunidad · {net}: {r} — {d[:400]}")
                st = load_json(STATE, {})
                st["community_at"] = time.time()
                save_json(STATE, st)
            finally:
                drop_lock()
        elif cmd == "informe":
            meta, _ = clients()
            st = load_json(STATE, {})
            report(st, meta, Agents(os.environ.get("ANTHROPIC_API_KEY")))
        else:
            print(__doc__)
            return 2
    except SystemExit:
        raise
    except Exception:
        log("ERROR inesperado:\n" + traceback.format_exc())
        return 1
    finally:
        if BROWSER:
            BROWSER.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
