"""EGG · el sistema en pantalla: escenas y láminas que muestran la página real (easygoldglitch.com) en un celular.

  captura(ruta)             screenshot de página completa en un celular (iPhone 13 Pro), con las secciones
                            animadas ya reveladas; se guarda 1 hora en redes_pantallas/ con las posiciones de las
                            tarjetas clave (tasa de acierto, picks acertados, rangos de probabilidad)
  escena(dir, seg, fps, m)  cuadros JPG de una escena de video: el celular entra, la página baja suave hasta los
                            números reales, toque en la tarjeta, zoom al dato y subtítulos de la voz
  lamina(out)               la misma vista como imagen 1080×1350 para los carruseles

Se usa en todos los reels (escena "El sistema por dentro" antes del cierre) y como última lámina de los posts.
Muestra solo páginas públicas: el historial público y la portada. Nada de cuentas ni datos privados.
"""
from __future__ import annotations

import json
import math
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "redes_pantallas")
SITE = os.environ.get("REDES_SITIO", "https://easygoldglitch.com")
W, H = 1080, 1920
MARK = "<!--PANTALLA:"
FOCOS = {   # texts whose cards the camera stops on, per page
    "historial": ["Tasa de acierto", "Por rango de probabilidad", "Por deporte"],
    "": ["Regístrate gratis"],
}


def marca(ruta: str = "historial") -> str:
    return f"{MARK}{ruta}-->"


def ruta_de(html: str) -> str | None:
    i = (html or "").find(MARK)
    return html[i + len(MARK): html.find("-->", i)] if i >= 0 else None


def captura(ruta: str = "historial", max_age: int = 3600) -> dict | None:
    """Full-page phone screenshot of a public page + the y positions (in screenshot px) of its key cards."""
    os.makedirs(CACHE, exist_ok=True)
    name = ruta.strip("/").replace("/", "_") or "home"
    img, meta = os.path.join(CACHE, f"{name}.jpg"), os.path.join(CACHE, f"{name}.json")
    if os.path.exists(img) and os.path.exists(meta) and time.time() - os.path.getmtime(img) < max_age:
        return json.load(open(meta, encoding="utf-8")) | {"img": img}
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            ctx = b.new_context(**pw.devices["iPhone 13 Pro"])
            pg = ctx.new_page()
            pg.goto(f"{SITE}/{ruta.strip('/')}", wait_until="networkidle", timeout=90000)
            h = pg.evaluate("document.body.scrollHeight")
            for y in range(0, h, 300):                     # reveal scroll-triggered sections
                pg.evaluate(f"window.scrollTo(0,{y})")
                pg.wait_for_timeout(120)
            pg.evaluate("window.scrollTo(0,0)")
            pg.wait_for_timeout(1200)
            focos = []
            for txt in FOCOS.get(ruta.strip("/"), []):
                try:
                    bb = pg.get_by_text(txt, exact=False).first.bounding_box()
                    if bb:
                        focos.append({"texto": txt, "y": (bb["y"] + pg.evaluate("window.scrollY")) * 3})
                except Exception:
                    pass
            pg.screenshot(path=img, full_page=True, type="jpeg", quality=88)
            b.close()
        data = {"ruta": ruta, "focos": focos, "fecha": time.strftime("%Y-%m-%d %H:%M")}
        json.dump(data, open(meta, "w", encoding="utf-8"), ensure_ascii=False)
        return data | {"img": img}
    except Exception as e:
        print("  captura del sitio no disponible:", str(e)[:200])
        if os.path.exists(img) and os.path.exists(meta):           # an older capture is better than nothing
            return json.load(open(meta, encoding="utf-8")) | {"img": img}
        return None


# ------------------------------------------------------------------ drawing
def _font(size: int, bold: bool = True):
    from PIL import ImageFont
    for f in (("C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"),
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _fondo():
    from PIL import Image, ImageDraw
    bg = Image.new("RGB", (W, H), "#0b0a08")
    d = ImageDraw.Draw(bg)
    for r in range(900, 0, -12):                                   # warm gold glow behind the phone
        a = int(60 * (1 - r / 900) ** 2)
        d.ellipse((540 - r, 980 - r, 540 + r, 980 + r), fill=(18 + a, 14 + int(a * 0.8), 6))
    return bg


def _celular(shot, y_off: float, zoom: float, sw: int = 720, sh: int = 1500):
    """The page inside a phone: crop at y_off (screenshot px), with an optional zoom on the crop center."""
    from PIL import Image, ImageDraw
    scale = sw / shot.width
    view_h = sh / scale / zoom
    view_w = shot.width / zoom
    cx = shot.width / 2
    top = max(0, min(shot.height - view_h, y_off))
    crop = shot.crop((int(cx - view_w / 2), int(top), int(cx + view_w / 2), int(top + view_h))).resize((sw, sh))
    ph = Image.new("RGBA", (sw + 44, sh + 44), (0, 0, 0, 0))
    d = ImageDraw.Draw(ph)
    d.rounded_rectangle((0, 0, sw + 43, sh + 43), radius=78, fill="#1c1b19", outline="#d4af37", width=4)
    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, sw - 1, sh - 1), radius=60, fill=255)
    ph.paste(crop, (22, 22), mask)
    d.rounded_rectangle((sw // 2 - 70, 34, sw // 2 + 92, 70), radius=18, fill="#000")   # island
    return ph, top


def _texto(d, txt: str, y: int, size: int, fill, maxw: int = 980):
    f = _font(size)
    words, lines, cur = txt.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) > maxw and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    for i, ln in enumerate(lines):
        d.text((540 - d.textlength(ln, font=f) / 2, y + i * size * 1.15), ln, font=f, fill=fill, stroke_width=max(2, size // 14),
               stroke_fill="#000")
    return y + len(lines) * size * 1.15


def escena(out_dir: str, seconds: float, fps: int, meta: dict | None = None) -> int:
    """JPG frames (0001.jpg…) of the 'system inside' scene. Returns the frame count (0 if the capture failed)."""
    from PIL import Image, ImageDraw
    m = meta or {}
    cap = captura(m.get("pantalla") or "historial")
    if not cap:
        return 0
    shot = Image.open(cap["img"]).convert("RGB")
    focos = [f["y"] for f in cap.get("focos") or []] or [shot.height * 0.25]
    stops = [0.0] + [max(0.0, y - 260) for y in focos[:2]]
    bg = _fondo()
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(out_dir):
        os.remove(os.path.join(out_dir, f))
    n = max(2, int(round(seconds * fps)))
    words = (m.get("say") or "").split()
    wt = m.get("wt") if isinstance(m.get("wt"), list) and len(m.get("wt")) == len(words) else None
    vd = float(m.get("vd") or seconds)
    if not wt and words:
        wt = [i * vd / len(words) for i in range(len(words))]
    title = (m.get("titulo") or "EL SISTEMA POR DENTRO").upper()
    for i in range(n):
        t = i / fps
        k = t / max(seconds, 0.1)
        # camera plan: hold top → glide to the first card → hold + zoom → glide to the second
        if k < 0.18:
            y, z = stops[0], 1.0
        elif k < 0.48:
            y, z = stops[0] + (stops[1] - stops[0]) * _ease((k - 0.18) / 0.30), 1.0
        elif k < 0.72:
            y, z = stops[1], 1.0 + 0.32 * _ease((k - 0.48) / 0.12)
        else:
            y = stops[1] + (stops[-1] - stops[1]) * _ease((k - 0.72) / 0.28)
            z = 1.32 - 0.32 * _ease((k - 0.72) / 0.15)
        fr = bg.copy()
        ph, _ = _celular(shot, y, z)
        enter = _ease(t / 0.45)
        px = (W - ph.width) // 2
        py = int(300 + (1 - enter) * 900)
        fr.paste(ph, (px, py), ph)
        d = ImageDraw.Draw(fr)
        if 0.48 <= k < 0.66:                                        # tap ripple on the card
            r = int(30 + 140 * ((k - 0.48) / 0.18))
            a = max(0, 255 - int(255 * (k - 0.48) / 0.18))
            ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(ov).ellipse((540 - r, 1050 - r, 540 + r, 1050 + r), outline=(212, 175, 55, a), width=10)
            fr.paste(ov, (0, 0), ov)
        yb = _texto(d, title, 70, 64, "#ffd23f")
        _texto(d, "easygoldglitch.com · historial público · gratis", int(yb) + 12, 32, "#f3ecdc")
        if words and wt:                                            # captions of the voice
            cur = max([j for j, w0 in enumerate(wt) if t >= w0 + 0.12] or [-1])
            if cur >= 0 and t <= vd + 0.6:
                a = cur - cur % 3
                _texto(d, " ".join(words[a:cur + 1]).upper(), 1700, 64, "#ffffff")
        fr.save(os.path.join(out_dir, f"{i + 1:04d}.jpg"), quality=88)
    return n


def lamina(out: str, ruta: str = "historial") -> str | None:
    """The phone with the real page as a 1080×1350 carousel slide."""
    from PIL import Image, ImageDraw
    cap = captura(ruta)
    if not cap:
        return None
    shot = Image.open(cap["img"]).convert("RGB")
    y = max(0.0, ([f["y"] for f in cap.get("focos") or []] or [0])[0] - 260)
    bg = _fondo().crop((0, 285, W, 285 + 1350))
    ph, _ = _celular(shot, y, 1.0, sw=560, sh=1080)
    bg.paste(ph, ((W - ph.width) // 2, 200), ph)
    d = ImageDraw.Draw(bg)
    _texto(d, "ASÍ SE VE EL SISTEMA", 50, 64, "#ffd23f")
    _texto(d, "cada pick, acertado o fallado · gratis en easygoldglitch.com", 1290, 30, "#f3ecdc")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    bg.save(out, quality=92)
    return out


if __name__ == "__main__":
    import sys
    d = os.path.join(HERE, "redes_salida", "pantalla_demo")
    print(escena(d, 6, 24, {"say": "Así se ve el sistema por dentro: cada pick queda en el historial público.", "vd": 4.5}))
    print(lamina(os.path.join(HERE, "redes_salida", "pantalla_lamina.jpg")))
