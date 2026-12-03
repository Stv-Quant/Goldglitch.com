"""Estudio de lo más visto: qué Shorts tienen millones de vistas (de cualquier tema) y cuáles del nicho de fútbol y
datos, cómo están hechos y qué aprender de su FORMA.

Una vez al día (antes de la pauta):
  1. YouTube Shorts: busca el nicho (datos, estadísticas, curiosidades del fútbol + los temas de hoy) con yt-dlp, sin
     cuenta ni API, y ordena por vistas (solo videos verticales de hasta 75 s).
  2. Mira los primeros 12 segundos de los 4 más vistos que aún no se han estudiado (baja el Short en baja calidad): saca cuadros (0 s, 0,7 s, 1,5 s,
     3 s, 5 s, 8 s, 12 s), arma una hoja de contactos y la analiza Claude: gancho visual, texto en pantalla, cortes por
     segundo, técnicas de animación, estructura. El video se borra al terminar: solo se guarda el análisis.
  3. Suma lo que los agentes vieron dentro de TikTok, Instagram y Facebook (los videos más vistos del nicho que anotan
     en su ronda) y nuestro propio rendimiento.
  4. Claude (con búsqueda web) lo sintetiza en el LIBRO DEL NICHO (redes_nicho.json): patrones de gancho, estructuras con
     tiempos, técnicas de animación, duración y ritmo, sonidos, referencias con vistas, qué evitar e ideas de formato.
La pauta y el comité planean con ese libro; nunca se copia contenido ajeno, solo se aprende la forma.

    python goldglitch_nicho.py            # muestra el libro de hoy (lo arma si no existe)
    python goldglitch_nicho.py --forzar   # lo vuelve a armar
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
NICHO = os.path.join(HERE, "redes_nicho.json")
ESTUDIADOS = os.path.join(HERE, "redes_nicho_estudiados.json")
TTL_H = 20
MAX_SECS = 75                 # Shorts / vertical
ANALIZAR = 6                  # videos studied frame by frame per day: half from the viral top, half from the niche
MILLON = 1_000_000            # "lo más visto de todo": only Shorts with a million views or more
# The most-viewed short videos in general (any topic): what makes something reach millions, whatever it is about.
# Each search is sorted by view count (YouTube's own filter), then only Shorts of a million views or more are kept.
NSFW = re.compile(r"\b(blue film|sexy|hot girl|18\+|onlyfans|bikini|nsfw|desnud\w*|xxx)\b", re.I)
VIRAL_QUERIES = ["shorts", "#shorts viral", "shorts virales", "viral shorts", "datos curiosos", "sabías que",
                 "did you know facts", "experimento", "top 5", "antes y después", "reto", "quiz", "storytime",
                 "fútbol", "football shorts", "messi", "cristiano ronaldo", "mundial", "animation", "explained"]
CUADROS = (0.0, 0.7, 1.5, 3.0, 5.0, 8.0, 12.0)
HIGHLIGHTS = re.compile(r"\b(goal|goals|golazo|highlights|resumen|all goals|skills|vs\.? .* \d-\d|\d\s?-\s?\d)\b", re.I)
QUERIES = ["datos de futbol shorts", "estadisticas futbol shorts", "curiosidades del futbol shorts",
           "sabias que futbol shorts", "futbol colombiano datos shorts", "records del futbol shorts",
           "rachas futbol shorts", "quien gana hoy futbol shorts", "datos curiosos futbol", "estadisticas futbol explicadas",
           "ranking futbol datos shorts"]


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


def _ytdlp():
    """yt-dlp, installed on first use and upgraded once a day (YouTube changes often and old versions stop working)."""
    stamp = os.path.join(HERE, "redes_ytdlp_ejs.txt")    # new name: forces the [default] install once
    today = time.strftime("%Y-%m-%d")
    try:
        fresh = open(stamp, encoding="utf-8").read().strip() == today
    except OSError:
        fresh = False
    if not fresh:
        # [default] brings yt-dlp-ejs: YouTube now needs a JavaScript runtime (Node, which Claude Code already
        # installed, or Deno) to hand over the real video formats; without it only "format not available" comes back
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "yt-dlp[default]"], capture_output=True, timeout=300)
        try:
            with open(stamp, "w", encoding="utf-8") as f:
                f.write(today)
        except OSError:
            pass
    import yt_dlp
    return yt_dlp


# ---------------------------------------------------------------------------------------------------- 1) YouTube
def youtube_top(queries: list[str], per: int = 30, log=print, by_views: bool = False, min_views: int = 0,
                skip_highlights: bool = True) -> list[dict]:
    """Most-viewed vertical videos for these searches (title, channel, views, duration, url). by_views: YouTube's
    'sort by view count' filter (the all-time most viewed for that search, not the most relevant)."""
    from urllib.parse import quote_plus
    yt = _ytdlp()
    seen, out = set(), []
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True,
            "playlistend": per}
    with yt.YoutubeDL(opts) as y:
        for q in queries:
            src = (f"https://www.youtube.com/results?search_query={quote_plus(q)}&sp=CAM%253D" if by_views
                   else f"ytsearch{per}:{q}")
            try:
                info = y.extract_info(src, download=False) or {}
            except Exception as e:
                log(f"  nicho: búsqueda '{q}': {e}")
                continue
            for e in info.get("entries") or []:
                vid, views, dur = e.get("id"), e.get("view_count"), e.get("duration")
                if not vid or vid in seen or not views or views < min_views or (dur and dur > MAX_SECS) \
                        or (by_views and not dur):
                    continue
                if NSFW.search(e.get("title") or ""):
                    continue
                if skip_highlights and HIGHLIGHTS.search(e.get("title") or ""):
                    continue                    # match clips and goal highlights are not our niche (nor our format)
                seen.add(vid)
                out.append({"id": vid, "titulo": (e.get("title") or "")[:140], "canal": e.get("channel") or e.get("uploader") or "",
                            "vistas": int(views), "duracion_s": dur, "busqueda": q,
                            "url": f"https://www.youtube.com/shorts/{vid}"})
    return sorted(out, key=lambda x: -x["vistas"])


# ---------------------------------------------------------------------------------------------------- 2) frames
def _ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg") or "ffmpeg"


def contact_sheet(video: str, out: str) -> str | None:
    """7 frames of the first 12 s, side by side with their timestamps."""
    from PIL import Image, ImageDraw
    tmp = tempfile.mkdtemp(prefix="gg_nicho_")
    frames = []
    try:
        for i, t in enumerate(CUADROS):
            fp = os.path.join(tmp, f"{i}.jpg")
            subprocess.run([_ffmpeg(), "-y", "-ss", str(t), "-i", video, "-frames:v", "1", "-vf", "scale=270:-2", "-q:v", "4", fp],
                           capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if os.path.exists(fp):
                frames.append((t, Image.open(fp).convert("RGB")))
        if len(frames) < 3:
            return None
        w, h = frames[0][1].size
        sheet = Image.new("RGB", (w * len(frames), h + 34), "white")
        d = ImageDraw.Draw(sheet)
        for i, (t, im) in enumerate(frames):
            sheet.paste(im.resize((w, h)), (i * w, 34))
            d.text((i * w + 8, 8), f"{t:.1f} s", fill="black")
        sheet.save(out, quality=85)
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


ANALYST = """Eres analista de video corto (TikTok, Reels, Shorts) especializado en fútbol. Te muestran una hoja con 7 cuadros
de los primeros 12 segundos de un video del nicho con muchas vistas (arriba el segundo de cada cuadro). Describe su
FORMA para aprender de ella (no su contenido para copiarlo): qué pasa en el primer segundo, qué texto hay en pantalla y
cómo está puesto, el ritmo de cortes, las técnicas de animación y edición que se ven (con vocabulario preciso: zoom de
golpe, subtítulos palabra por palabra, conteo de número, barra de progreso, pantalla dividida, flechas/círculos,
stagger, shake, máscara/reveal, cámara 2.5D, persona a cámara, foto recortada, etc.) y la estructura."""

ANALYSIS_SCHEMA = """Responde con JSON: {"primer_segundo":"qué se ve y qué dice","texto_en_pantalla":"tamaño, posición, estilo",
"cortes_por_segundo":n,"tecnicas":["..."],"estructura":["0-1 s ...","1-4 s ...","4-12 s ..."],"formato":"persona a cámara |
texto sobre video | animación | ranking | comparativa | otro","por_que_retiene":"una frase","copiable_por_egg":"qué técnica
podemos hacer con gráficos y voz, sin personas reales ni escudos"}"""


def _download(yt, url: str, tmp: str) -> str | None:
    """A low-quality copy of the Short. YouTube often serves only separate video streams (no single-file 360p) and some
    clients get no formats at all, so it tries video-only streams and several player clients."""
    base = {"quiet": True, "no_warnings": True, "noplaylist": True, "max_filesize": 60 * 1024 * 1024,
            "outtmpl": os.path.join(tmp, "v.%(ext)s"), "js_runtimes": _js_runtimes()}
    tries = [{"format": "bv*[height<=480]/wv*/18/b/w"},
             {"format": "bv*[height<=720]/bv*/b/w", "extractor_args": {"youtube": {"player_client": ["tv", "web_safari"]}}},
             {"format": "bv*/b/w", "extractor_args": {"youtube": {"player_client": ["android", "ios", "mweb"]}}}]
    last = None
    for t in tries:
        try:
            with yt.YoutubeDL(base | t) as y:
                y.download([url])
            files = [os.path.join(tmp, f) for f in os.listdir(tmp) if f.startswith("v.") and not f.endswith(".part")]
            if files:
                return files[0]
        except Exception as e:
            last = e
    if last:
        raise last
    return None


def _js_runtimes() -> dict:
    """JavaScript runtimes yt-dlp may use to solve YouTube's player challenges (whichever is installed)."""
    out = {}
    for name in ("deno", "node", "bun"):
        exe = shutil.which(name)
        if exe:
            out[name] = {"path": exe}
    return out or {"deno": {}}


def storyboard_sheet(yt, url: str, out: str) -> str | None:
    """Plan B when the video can't be downloaded: YouTube's storyboard (the preview thumbnails of the timeline)."""
    import io
    import requests
    from PIL import Image, ImageDraw
    with yt.YoutubeDL({"quiet": True, "no_warnings": True, "js_runtimes": _js_runtimes()}) as y:
        info = y.extract_info(url, download=False) or {}
    sbs = [f for f in info.get("formats") or [] if f.get("format_note") == "storyboard" and f.get("fragments")]
    if not sbs:
        return None
    sb = max(sbs, key=lambda f: (f.get("width") or 0))
    rows, cols = int(sb.get("rows") or 1), int(sb.get("columns") or 1)
    tiles, per = [], None
    for frag in sb["fragments"][:2]:
        r = requests.get(frag["url"], timeout=30)
        r.raise_for_status()
        im = Image.open(io.BytesIO(r.content)).convert("RGB")
        w, h = im.width // cols, im.height // rows
        per = per or float(frag.get("duration") or 0) / max(rows * cols, 1)
        tiles += [im.crop((c * w, rr * h, (c + 1) * w, (rr + 1) * h)) for rr in range(rows) for c in range(cols)]
    tiles = [t for t in tiles if t.getbbox() and t.convert("L").getextrema()[1] > 12][:7]
    if len(tiles) < 3:
        return None
    w, h = tiles[0].size
    scale = max(1, 270 // max(w, 1))
    w, h = w * scale, h * scale
    sheet = Image.new("RGB", (w * len(tiles), h + 34), "white")
    d = ImageDraw.Draw(sheet)
    for i, t in enumerate(tiles):
        sheet.paste(t.resize((w, h)), (i * w, 34))
        d.text((i * w + 8, 8), f"~{i * (per or 1):.1f} s", fill="black")
    sheet.save(out, quality=85)
    return out


def study(video: dict, log=print) -> dict | None:
    """Download the Short at low quality, analyze its first 12 s frame by frame, delete the file. If YouTube won't
    hand over the video, use its storyboard (lower detail, same timeline)."""
    yt = _ytdlp()
    tmp = tempfile.mkdtemp(prefix="gg_nicho_")
    try:
        sheet, fuente = None, "video"
        try:
            f = _download(yt, video["url"], tmp)
            sheet = contact_sheet(f, os.path.join(tmp, "hoja.jpg")) if f else None
        except Exception as e:
            log(f"  nicho: video no descargable ({str(e)[:90]}); uso su storyboard")
        if not sheet:
            sheet, fuente = storyboard_sheet(yt, video["url"], os.path.join(tmp, "hoja.jpg")), "storyboard"
        if not sheet:
            return None
        import goldglitch_claude_cli as CLI
        res = CLI.ask_image_json(ANALYST, f"Video: '{video['titulo']}' ({video['vistas']:,} vistas, {video.get('duracion_s')} s).\n"
                                 + ANALYSIS_SCHEMA, sheet)
        return {k: video[k] for k in ("id", "titulo", "canal", "vistas", "duracion_s", "url")} | {"analisis": res, "fuente": fuente}
    except Exception as e:
        log(f"  nicho: no se pudo estudiar '{video.get('titulo', '')[:50]}': {e}")
        return None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------------------------------------------- 3) networks
def network_notes(hours: float = 72) -> list[dict]:
    """Most-viewed niche videos our screen agents noted inside each network."""
    rows = load(os.path.join(HERE, "redes_tendencias_vistas.json"), [])
    cut = time.strftime("%Y-%m-%d %H:%M", time.localtime(time.time() - hours * 3600))
    out = []
    for r in rows:
        if (r.get("visto") or "") < cut:
            continue
        for v in r.get("videos_top") or []:
            if isinstance(v, dict) and not re.search(r"easygoldglitch|goldglitch", str(v.get("cuenta") or ""), re.I):
                out.append({"red": r.get("red"), **{k: v.get(k) for k in ("cuenta", "vistas", "gancho", "duracion_s", "formato", "edicion", "sonido", "busqueda")}})
    return out[-40:]


# ---------------------------------------------------------------------------------------------------- 4) synthesis
SYNTH = """Eres el DIRECTOR CREATIVO de EGG (Goldglitch Stats), cuenta de datos de fútbol en español para TikTok, Reels y
Shorts. Estudias DOS capas de evidencia:
1. LO MÁS VISTO DE TODO: Shorts de cualquier tema con un millón de vistas o más (y lo que nuestros agentes ven en
   TikTok, Instagram y Facebook con más de un millón). De ahí salen las MECÁNICAS de atención que funcionan con
   cualquier tema: qué pasa en el primer segundo, la promesa que obliga a quedarse, el bucle, el giro, el ritmo, el
   texto en pantalla, la duración, por qué la gente comenta o comparte.
2. EL NICHO: fútbol y datos. Qué temas y qué datos le interesan a esta audiencia.
Tu trabajo es la traducción: tomar las mecánicas de los videos de millones y aplicarlas a datos de fútbol, con
gráficos, voz y datos reales (sin personas reales, sin escudos, sin copiar contenido ajeno). Cada regla con su
evidencia (qué video, cuántas vistas) y la mecánica viral que traduce. Si te sirve, busca en la web qué Shorts y
TikToks se están haciendo virales esta semana y por qué (estudios de formatos que rompen en deportes, cuentas grandes
de fútbol y datos). Aprende también cómo las cuentas grandes hablan de partidos SIN que parezca apuestas: TikTok nos
bloqueó videos por sus normas, así que en "evitar" deja claro lo que allí se lee como apuestas. Nada de apuestas,
cuotas ni dinero."""

SYNTH_SCHEMA = """JSON: {"mecanicas_virales":[{"mecanica":"...","videos_de_millones":"cuáles y cuántas vistas","como_la_aplica_egg":"..."}],
"patrones_gancho":[{"patron":"...","ejemplo_real":"...","evidencia":"video y vistas"}],
"estructuras":[{"nombre":"...","tiempos":["0-1 s ...","1-3 s ...","..."],"cuando_usarla":"..."}],
"tecnicas_animacion":[{"tecnica":"...","como_la_hacemos":"..."}],"duracion_ideal_s":[min,max],"cortes_por_segundo":n,
"texto_en_pantalla":"reglas","sonidos":["..."],"temas_que_mas_vistas_dan":["..."],
"referencias":[{"titulo":"...","url":"...","vistas":n,"que_aprender":"..."}],"evitar":["..."],
"ideas_de_formato_nuevo":[{"nombre":"...","descripcion":"..."}],"resumen":"3 líneas para el equipo"}"""


def synthesize(top: list[dict], studied: list[dict], notes: list[dict], log=print, viral: list[dict] | None = None) -> dict:
    try:
        import goldglitch_pauta as P
        perf = P.performance()
    except Exception:
        perf = {}
    evidence = {"lo_mas_visto_de_todo_youtube_1M_o_mas": (viral or [])[:40], "nicho_futbol_datos_youtube": top[:20],
                "analisis_cuadro_a_cuadro": studied[-14:],
                "visto_por_agentes_en_redes": notes, "nuestro_rendimiento": perf}
    task = f"Evidencia:\n{json.dumps(evidence, ensure_ascii=False)[:16000]}\n\n{SYNTH_SCHEMA}"
    import goldglitch_claude_cli as CLI
    if CLI.available():
        try:
            return CLI.ask_json_web(SYNTH, task, timeout=900)
        except Exception as e:
            log(f"  nicho: síntesis con Claude Code falló ({e})")
    key = os.environ.get("ANTHROPIC_API_KEY")
    if key:
        try:
            import anthropic
            from goldglitch_social_agents import MODEL
            msg = anthropic.Anthropic(api_key=key).messages.create(
                model=MODEL, max_tokens=6000, system=SYNTH + "\n\nResponde SOLO con el JSON.",
                messages=[{"role": "user", "content": task}])
            text = "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")
            return json.loads(text[text.find("{"): text.rfind("}") + 1])
        except Exception as e:
            log(f"  nicho: síntesis por API falló ({e})")
    # no AI: at least the evidence, ranked
    return {"referencias": [{"titulo": v["titulo"], "url": v["url"], "vistas": v["vistas"], "que_aprender": ""} for v in top[:10]],
            "tecnicas_animacion": [{"tecnica": t, "como_la_hacemos": ""} for s in studied
                                   for t in ((s.get("analisis") or {}).get("tecnicas") or [])][:12],
            "resumen": "Libro sin síntesis (sin IA disponible): solo la evidencia ordenada por vistas."}


def build(log=print, force: bool = False, temas: list[str] | None = None) -> dict:
    cur = load(NICHO, {})
    if not force and time.time() - float(cur.get("ts") or 0) < TTL_H * 3600 and cur.get("libro"):
        return cur
    log("Estudio del nicho: videos más vistos, cómo están hechos y qué aprender de su forma")
    queries = QUERIES + [f"{t} shorts" for t in (temas or [])[:3]]
    try:
        top = youtube_top(queries, log=log)
    except Exception as e:
        log(f"  nicho: YouTube no disponible ({e})")
        top = []
    try:                       # what reaches millions, about anything: the mechanics of attention
        viral = youtube_top(VIRAL_QUERIES + [str(t) for t in (temas or [])[:2]], per=40, log=log, by_views=True,
                            min_views=MILLON, skip_highlights=False)
    except Exception as e:
        log(f"  nicho: lo más visto de YouTube no disponible ({e})")
        viral = []
    log(f"  {len(viral)} Shorts de más de 1 millón de vistas (cualquier tema) · {len(top)} del nicho de fútbol y datos")
    done = load(ESTUDIADOS, [])
    known = {d.get("id") for d in done}
    half = ANALIZAR // 2
    pick = [v | {"capa": "viral"} for v in viral if v["id"] not in known][:half]
    pick += [v | {"capa": "nicho"} for v in top if v["id"] not in known and v["id"] not in {p["id"] for p in pick}][:ANALIZAR - len(pick)]
    for v in pick:
        res = study(v, log)
        if res:
            done.append(res | {"dia": time.strftime("%Y-%m-%d"), "capa": v["capa"]})
            log(f"  estudiado ({v['capa']}): {v['titulo'][:60]} ({v['vistas']:,} vistas)")
    done = done[-60:]
    save(ESTUDIADOS, done)
    notes = network_notes()
    libro = synthesize(top, done, notes, log, viral)
    out = {"ts": time.time(), "dia": time.strftime("%Y-%m-%d"), "libro": libro, "youtube_top": top[:30], "viral_top": viral[:40],
           "en_redes": notes[-20:], "estudiados_hoy": sum(1 for d in done if d.get("dia") == time.strftime("%Y-%m-%d"))}
    save(NICHO, out)
    log(f"  libro listo: {len(viral)} virales de +1M, {len(top)} del nicho, {out['estudiados_hoy']} estudiados cuadro a cuadro hoy, "
        f"{len(notes)} vistos en redes")
    return out


def brief(n_refs: int = 6) -> dict:
    """Compact niche book for prompts (pauta, committee, writers)."""
    b = (load(NICHO, {}) or {}).get("libro") or {}
    keep = ("mecanicas_virales", "patrones_gancho", "estructuras", "tecnicas_animacion", "duracion_ideal_s", "cortes_por_segundo",
            "texto_en_pantalla", "temas_que_mas_vistas_dan", "evitar", "ideas_de_formato_nuevo", "resumen")
    out = {k: b.get(k) for k in keep if b.get(k)}
    if b.get("referencias"):
        out["referencias"] = b["referencias"][:n_refs]
    return out


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    print(json.dumps(build(force="--forzar" in sys.argv), ensure_ascii=False, indent=1)[:6000])
