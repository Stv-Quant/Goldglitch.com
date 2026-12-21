"""EGG · productor de audio: una pista de house / tech house ORIGINAL y distinta para cada video.

Nada se descarga ni se copia: cada sonido (bombo, clap, hats, bajo, acordes, órgano, efectos) se sintetiza aquí,
nota por nota, así que la pista es propia y no puede recibir reclamos de derechos. Sin voces.

  pista(path, segundos, cortes, semilla, tema)  pista para un video, con el drop justo al terminar el gancho
  python goldglitch_audio.py demo [n]           n pistas de prueba en redes_salida\\audio\\
  python goldglitch_audio.py investigar         el agente investiga en la web qué funciona hoy en tech house y lo
                                                guarda en redes_audio_notas.json (el motor lo usa en cada pista;
                                                se relanza solo en segundo plano si las notas tienen más de 7 días)

El agente tiene tres trabajos:
  INVESTIGAR  tendencias reales (BPM, grooves, sonidos) → redes_audio_notas.json
  DISEÑAR     para cada video elige energía, ánimo, groove y sonido líder según el tema (si Claude está disponible)
  CREAR       sintetiza la pista con una receta que no se repite con las últimas 40 (redes_audio_hist.json)

Estructura pensada para un video vertical:
  gancho: el groove suena filtrado y va abriéndose + subida → un tiempo de silencio → DROP con impacto justo al
  terminar el gancho → groove completo con variaciones cada 8 compases (entra el riff, hats abiertos, fills) →
  breakdown filtrado en el cierre → golpe final.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import subprocess
import sys
import time
import wave

import numpy as np

try:
    from scipy.signal import butter, sosfilt
except Exception:                                   # fallback: FFT filters (static)
    butter = sosfilt = None

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
HIST = os.path.join(HERE, "redes_audio_hist.json")
NOTAS = os.path.join(HERE, "redes_audio_notas.json")

# 16-step grooves (1 = note, 2 = octave up): the rolling bass lines of tech house
BASS_GROOVES = {
    "rolling":  [0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 2],
    "offbeat":  [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1],
    "gallop":   [0, 0, 1, 2, 0, 0, 1, 0, 0, 0, 1, 2, 0, 1, 1, 0],
    "groovy":   [0, 0, 1, 1, 0, 1, 1, 0, 0, 0, 1, 1, 0, 1, 2, 1],
    "minimal":  [0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 1, 0],
    "bouncy":   [0, 1, 0, 1, 0, 0, 2, 0, 0, 1, 0, 1, 0, 0, 2, 1],
    "drive":    [0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1],
    "syncop":   [0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0, 0, 1, 0, 2],
}
HAT_PATTERNS = {   # 1 closed, 2 accented closed, 3 open
    "clasico":   [0, 0, 3, 0] * 4,
    "dieciseis": [1, 1, 2, 1] * 4,
    "shuffle":   [0, 1, 2, 1, 0, 1, 2, 0, 0, 1, 2, 1, 0, 1, 2, 1],
    "mixto":     [1, 0, 3, 1, 1, 0, 3, 0, 1, 0, 3, 1, 1, 1, 3, 0],
}
PROGRESSIONS = {   # minor-key degrees (semitones from the root) for 4 bars; tech house often vamps on 1-2 chords
    "vamp": [0, 0, 0, 0], "dos": [0, 0, -2, -2], "oscura": [0, 3, -2, -4], "hipnotica": [0, -4, 0, -2],
    "subida": [0, 3, 5, 3], "deep": [0, -5, -2, -4],
    "himno": [0, -4, 3, -2], "fiesta": [0, 5, -4, -2], "cielo": [-4, -2, 0, 0],    # euphoric i-VI-III-VII family
}
MOODS = {"oscuro": ["oscura", "deep", "vamp"], "euforico": ["himno", "fiesta", "cielo", "subida"], "hipnotico": ["vamp", "hipnotica", "dos"]}
LEADS = ("supersaw", "organo", "pluck", "campana")
ENERGIA = os.environ.get("REDES_MUSICA_ENERGIA",                 # extasis: builds, rolls, crashes, supersaws
                         "extasis" if os.environ.get("REDES_ESTILO", "editorial") != "editorial" else "sobria")
SOBRIA = ENERGIA == "sobria"     # editorial (Dec 20 2026): no risers, impacts or whooshes; a low bed under the voice
CHORDS = {"m7": [0, 3, 7, 10], "m9": [0, 3, 7, 10, 14], "sus": [0, 5, 7, 12], "m": [0, 3, 7, 12]}
PENTA = [0, 3, 5, 7, 10, 12, 15]


# ------------------------------------------------------------------ DSP helpers
def _fft_filter(x, kind, f, order=2):
    X = np.fft.rfft(x)
    fr = np.maximum(np.fft.rfftfreq(len(x), 1 / SR), 1e-3)
    if kind == "low":
        X *= 1 / np.sqrt(1 + (fr / f) ** (2 * order))
    elif kind == "high":
        X *= 1 / np.sqrt(1 + (f / fr) ** (2 * order))
    else:
        lo, hi = f
        X *= (1 / np.sqrt(1 + (lo / fr) ** 4)) * (1 / np.sqrt(1 + (fr / hi) ** 4))
    return np.fft.irfft(X, len(x))


def _filt(x, kind, f, order=2):
    if sosfilt is None:
        return _fft_filter(x, kind, f, order)
    return sosfilt(butter(order, f, btype=kind, fs=SR, output="sos"), x)


def lp(x, f, o=2):
    return _filt(x, "low", float(np.clip(f, 30, SR * 0.45)), o)


def hp(x, f, o=2):
    return _filt(x, "high", float(np.clip(f, 20, SR * 0.45)), o)


def bp(x, lo, hi):
    return _filt(x, "band", (lo, min(hi, SR * 0.45)), 2)


def sweep(x: np.ndarray, f0: float, f1: float, kind: str = "low", curve: float = 2.0) -> np.ndarray:
    """Time-varying filter (a DJ filter sweep) from f0 to f1 over the length of x, exponential in frequency."""
    if len(x) == 0:
        return x
    if sosfilt is None:
        return _filt(x, kind, math.sqrt(f0 * f1))
    out = np.empty_like(x)
    ch = 512
    zi = None
    n = len(x)
    for i in range(0, n, ch):
        k = (i / max(n - 1, 1)) ** (1 / curve if f1 > f0 else curve)
        f = float(np.clip(f0 * (f1 / f0) ** k, 30, SR * 0.45))
        sos = butter(2, f, btype=kind, fs=SR, output="sos")
        if zi is None:
            zi = np.zeros((sos.shape[0], 2))
        out[i:i + ch], zi = sosfilt(sos, x[i:i + ch], zi=zi)
    return out


def t_axis(dur: float) -> np.ndarray:
    return np.arange(max(int(dur * SR), 1)) / SR


def saw(freq: float, dur: float, rng: np.random.Generator) -> np.ndarray:
    t = t_axis(dur)
    return 2 * ((freq * t + rng.random()) % 1.0) - 1


def hz(midi: float) -> float:
    return 440.0 * 2 ** ((midi - 69) / 12)


class Bus:
    """A stereo track of the arrangement."""

    def __init__(self, n: int):
        self.x = np.zeros((n, 2))

    def add(self, s: np.ndarray, t0: float, gain: float = 1.0, pan: float = 0.0, right: np.ndarray | None = None):
        i0 = int(t0 * SR)
        n = self.x.shape[0]
        if i0 >= n or i0 + len(s) <= 0:
            return
        if i0 < 0:
            s = s[-i0:]
            right = right[-i0:] if right is not None else None
            i0 = 0
        m = min(len(s), n - i0)
        a = (pan + 1) * math.pi / 4
        if right is None:
            self.x[i0:i0 + m, 0] += s[:m] * gain * math.cos(a) * 1.414
            self.x[i0:i0 + m, 1] += s[:m] * gain * math.sin(a) * 1.414
        else:
            self.x[i0:i0 + m, 0] += s[:m] * gain
            self.x[i0:i0 + m, 1] += right[:m] * gain

    def region(self, a: float, b: float, fn) -> None:
        i, j = max(int(a * SR), 0), min(int(b * SR), self.x.shape[0])
        if j > i:
            for c in (0, 1):
                self.x[i:j, c] = fn(self.x[i:j, c])


# ------------------------------------------------------------------ instruments (all synthesized)
def kick(rng, tone=48.0, decay=6.5, click=1.0) -> np.ndarray:
    t = t_axis(0.5)
    f = tone + 190 * np.exp(-t * 40)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * decay)
    knock = np.sin(2 * np.pi * 180 * t) * np.exp(-t * 60) * 0.25          # mid "knock": the kick on phone speakers
    clk = hp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 500) * 0.3 * click
    return np.tanh((body + knock + clk) * 1.8) * 0.95


def clap(rng) -> np.ndarray:
    t = t_axis(0.45)
    n = rng.standard_normal(len(t))
    env = np.zeros(len(t))
    for k, d in enumerate((0.0, 0.009, 0.019, 0.027)):
        i = int(d * SR)
        env[i:] += np.exp(-(t[: len(t) - i]) * (200 if k < 3 else 18))
    return bp(n, 1000, 4000) * env * 0.5


def hat(rng, open_=False) -> np.ndarray:
    dur = 0.3 if open_ else 0.06
    t = t_axis(dur)
    metal = sum(np.sign(np.sin(2 * np.pi * f * t + rng.random() * 6)) for f in (3140, 4170, 5210, 6390, 7470, 8920)) / 6
    x = hp(rng.standard_normal(len(t)) * 0.55 + metal * 0.45, 7500)
    return x * np.exp(-t * (10 if open_ else 75)) * (0.34 if open_ else 0.3)


def shaker(rng) -> np.ndarray:
    t = t_axis(0.07)
    return hp(rng.standard_normal(len(t)), 6500) * np.sin(np.pi * np.minimum(t / 0.07, 1)) ** 2 * 0.16


def rim(rng) -> np.ndarray:
    t = t_axis(0.08)
    return (np.sin(2 * np.pi * 1700 * t) * 0.5 + bp(rng.standard_normal(len(t)), 1500, 5000) * 0.5) * np.exp(-t * 60) * 0.35


def tom(rng, f=180.0) -> np.ndarray:
    t = t_axis(0.3)
    return np.sin(2 * np.pi * np.cumsum(f * (1 + 0.6 * np.exp(-t * 25))) / SR) * np.exp(-t * 11) * 0.42


def conga(rng, f=320.0) -> np.ndarray:
    t = t_axis(0.22)
    return np.sin(2 * np.pi * np.cumsum(f * (1 + 0.25 * np.exp(-t * 40))) / SR) * np.exp(-t * 18) * 0.3


def bass_note(rng, midi: float, dur: float, cut: float, reso_env: float, wave_mix: float, drive: float) -> np.ndarray:
    """Rolling tech-house bass: saw/square through a plucked filter, a clean sub and saturation for the mids."""
    f = hz(midi)
    t = t_axis(dur)
    raw = saw(f, dur, rng) * (1 - wave_mix) + np.sign(np.sin(2 * np.pi * f * t)) * wave_mix
    env_f = np.exp(-t * reso_env)
    x = lp(raw, cut * 3.5, 4) * env_f + lp(raw, cut, 4) * (1 - env_f)
    sub = np.sin(2 * np.pi * f * t) * 0.45 if f < 70 else np.sin(2 * np.pi * f / 2 * t) * 0.35
    amp = np.minimum(t / 0.003, 1) * np.exp(-t * 3) * np.clip((dur - t) / 0.008, 0, 1)
    mid = np.tanh(x * drive) / max(np.tanh(drive), 1e-3)           # harmonics 150 Hz – 1 kHz: audible on a phone
    return (mid * 0.62 + sub) * amp * 0.62


def stab(rng, midis: list[float], dur: float, cut: float, decay: float = 4.5) -> tuple[np.ndarray, np.ndarray]:
    """Detuned saw chord through a closing filter, voices spread left/right."""
    t = t_axis(dur)
    L, R = np.zeros(len(t)), np.zeros(len(t))
    for m in midis:
        for det, side in ((-0.12, 0), (0.0, 2), (0.13, 1)):
            v = saw(hz(m + det), dur, rng)
            if side in (0, 2):
                L += v
            if side in (1, 2):
                R += v
    env = np.exp(-t * 9)
    amp = np.exp(-t * decay) * np.clip((dur - t) / 0.02, 0, 1) * np.minimum(t / 0.004, 1)
    return tuple(((lp(c, cut * 4) * env + lp(c, cut) * (1 - env)) * amp * 0.075) for c in (L, R))


def lead_note(rng, kind: str, midi: float, dur: float) -> np.ndarray:
    f = hz(midi)
    t = t_axis(dur)
    edge = np.clip((dur - t) / 0.01, 0, 1) * np.minimum(t / 0.002, 1)
    if kind == "organo":            # classic house organ: stacked sine partials, percussive
        x = sum(a * np.sin(2 * np.pi * f * h * t) for h, a in ((1, 1), (2, 0.7), (3, 0.45), (4, 0.3), (6, 0.18), (8, 0.12)))
        x = np.tanh(x * 0.9) * np.exp(-t * 7)
    elif kind == "campana":         # FM bell
        idx = 3.2 * min(1.0, 700 / f) * np.exp(-t * 9)   # less brightness up high: no aliasing
        x = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * 3.5 * t)) * np.exp(-t * 5)
    elif kind == "supersaw":        # 7 detuned saws, bright: the euphoric festival lead
        x = sum(saw(f * 2 ** (d / 1200), dur, rng) for d in (-24, -15, -7, 0, 7, 15, 24)) / 4
        e = np.exp(-t * 3)
        x = (lp(x, 9000) * e + lp(x, 3500) * (1 - e)) * np.exp(-t * 2.2) * 0.55
    else:                           # pluck
        r = saw(f, dur, rng) + saw(f * 1.006, dur, rng)
        e = np.exp(-t * 22)
        x = (lp(r, 6000) * e + lp(r, 900) * (1 - e)) * 0.5 * np.exp(-t * 6)
    return x * edge * 0.3


def riser(rng, dur: float) -> np.ndarray:
    t = t_axis(dur)
    n = rng.standard_normal(len(t))
    k = t / dur
    x = sweep(n, 400, 9000, "low", 1.0)
    tone = np.sin(2 * np.pi * np.cumsum(220 + 1600 * k ** 2) / SR) * 0.18
    return (x * 0.4 + tone) * k ** 1.8 * 0.6


def crash(rng) -> np.ndarray:
    t = t_axis(2.2)
    n = hp(rng.standard_normal(len(t)), 4500)
    return (n * 0.8 + hp(rng.standard_normal(len(t)), 9000) * 0.4) * np.exp(-t * 1.7) * 0.32


def impact(rng) -> np.ndarray:
    t = t_axis(1.8)
    boom = np.sin(2 * np.pi * np.cumsum(34 + 90 * np.exp(-t * 14)) / SR) * np.exp(-t * 2.4)
    crash = hp(rng.standard_normal(len(t)), 3500) * np.exp(-t * 2.8) * 0.4
    return np.tanh((boom * 1.2 + crash) * 1.3) * 0.8


def whoosh(rng) -> np.ndarray:
    t = t_axis(0.4)
    return sweep(rng.standard_normal(len(t)), 600, 7000, "low", 1.0) * np.sin(np.pi * t / 0.4) ** 2 * 0.28


def pingpong(L: np.ndarray, R: np.ndarray, delay: float, fb: float = 0.4, mix: float = 0.3):
    d = int(delay * SR)
    oL, oR = L.copy(), R.copy()
    eL, eR = lp(L, 5000) * mix, lp(R, 5000) * mix
    for k in range(1, 7):
        sh = d * k
        if sh >= len(L):
            break
        src_L, src_R = (eR, eL) if k % 2 else (eL, eR)
        oL[sh:] += src_L[: len(L) - sh] * fb ** (k - 1)
        oR[sh:] += src_R[: len(R) - sh] * fb ** (k - 1)
    return oL, oR


def room(L: np.ndarray, R: np.ndarray, size: float = 0.6, mix: float = 0.2):
    """Small stereo room (different comb lengths per side) for width and glue."""
    out = []
    for ch, base in ((L, (0.0297, 0.0371, 0.0411, 0.0437)), (R, (0.0311, 0.0353, 0.0427, 0.0459))):
        acc = np.zeros(len(ch))
        for dl in base:
            d = int(dl * SR * (0.7 + size))
            y = ch.copy()
            g = 0.72 + size * 0.12
            for k in range(1, 8):
                sh = d * k
                if sh >= len(ch):
                    break
                y[sh:] += ch[: len(ch) - sh] * g ** k
            acc += y
        out.append(ch * (1 - mix) + lp(hp(acc / 4, 250), 7000) * mix)
    return out[0], out[1]


# ------------------------------------------------------------------ design: notes from research + per-video choices
def notes() -> dict:
    try:
        return json.load(open(NOTAS, encoding="utf-8"))
    except Exception:
        return {}


def disenar(tema: str) -> dict:
    """The producer agent picks energy, mood, groove and lead sound for this video's subject (needs Claude)."""
    if not tema or os.environ.get("REDES_AUDIO_IA", "1") == "0":
        return {}
    try:
        import goldglitch_claude_cli as C
        if not C.available():
            return {}
        n = notes()
        system = ("Eres productor de house / tech house y supervisor musical de videos cortos de fútbol. Diseñas la "
                  "pista de fondo de UN video según su tema. Respondes SOLO JSON.")
        task = (f"Tema del video: {tema[:300]}\n"
                f"Lo que sabes de tendencias: {'; '.join(n.get('notas', [])[:8]) or 'tech house 124-128 BPM, bajo rodante'}\n"
                f"Elige: energia (baja|media|alta), animo ({'|'.join(MOODS)}), groove ({'|'.join(BASS_GROOVES)}), "
                f"lider ({'|'.join(LEADS)}), percusion (rim|tom|conga|ambos|ninguno), y una frase 'por_que'. JSON.")
        d = C.ask_json(system, task, timeout=150) or {}
        out = {}
        if d.get("energia") in ("baja", "media", "alta"):
            out["energia"] = d["energia"]
        if d.get("animo") in MOODS:
            out["animo"] = d["animo"]
        if d.get("groove") in BASS_GROOVES:
            out["groove"] = d["groove"]
        if d.get("lider") in LEADS:
            out["lead"] = d["lider"]
        if d.get("percusion") in ("rim", "tom", "conga", "ambos", "ninguno"):
            out["perc"] = d["percusion"]
        if d.get("por_que"):
            out["por_que"] = str(d["por_que"])[:200]
        return out
    except Exception:
        return {}


def recipe(seed: int, diseno: dict | None = None) -> dict:
    """A track design not used recently (BPM, key, groove, hats, chords, lead, riff, sound), steered by the design."""
    n = notes()
    d = diseno or {}
    lo, hi = n.get("bpm", [122, 128])
    if ENERGIA == "extasis":                                     # more energy: faster, euphoric, supersaw-forward
        lo, hi = max(int(lo), 126), max(int(hi), 131)
        if not d.get("animo"):
            d = dict(d, animo="euforico")
    if SOBRIA:                                                   # editorial bed: slower, deep, no supersaws
        lo, hi = 112, 118
        d = dict(d, animo=d.get("animo") if d.get("animo") in ("oscuro", "hipnotico") else "hipnotico", energia="baja")
    lo, hi = {"baja": (lo, min(hi, lo + 3)), "alta": (max(lo, hi - 3), hi)}.get(d.get("energia"), (lo, hi))
    hist = []
    try:
        hist = json.load(open(HIST, encoding="utf-8"))[-40:]
    except Exception:
        pass
    used = {(h.get("groove"), h.get("prog"), h.get("key"), h.get("lead")) for h in hist}
    grooves = [g for g in (n.get("grooves_preferidos") or []) if g in BASS_GROOVES] or list(BASS_GROOVES)
    leads = [x for x in (n.get("leads_preferidos") or []) if x in LEADS] or list(LEADS)
    if ENERGIA == "extasis":
        leads = ["supersaw", "supersaw"] + leads
    if SOBRIA:
        leads = [x for x in leads if x in ("pluck", "campana", "organo")] or ["pluck", "campana"]
    progs = MOODS.get(d.get("animo")) or list(PROGRESSIONS)
    swing_max = float(n.get("swing_max", 0.12))
    rec = {}
    for k in range(60):
        r = random.Random(seed * 7919 + k)
        riff = sorted(r.sample([2, 3, 5, 6, 7, 10, 11, 13, 14, 15], r.randint(3, 6)))
        rec = {"bpm": r.randint(int(lo), int(hi)), "key": r.choice(NOTES),
               "groove": d.get("groove") or r.choice(grooves), "hats": r.choice(list(HAT_PATTERNS)),
               "prog": r.choice(progs), "lead": d.get("lead") or r.choice(leads),
               "riff": riff, "riff_notas": [r.choice(PENTA[:5]) for _ in riff],
               "swing": round(r.uniform(0.0, swing_max), 3), "cut": round(r.uniform(380, 1100)),
               "reso": round(r.uniform(9, 24), 1), "wave": round(r.uniform(0.0, 0.6), 2),
               "drive": round(r.uniform(1.6, 3.2), 2), "stab_cut": round(r.uniform(800, 2600)),
               "kick_tone": round(r.uniform(44, 54), 1),
               "perc": d.get("perc") or r.choice(["rim", "tom", "conga", "ambos", "ninguno"]),
               "chord": r.choice(list(CHORDS)), "energia": d.get("energia", "media"), "seed": seed}
        if d.get("por_que"):
            rec["por_que"] = d["por_que"]
        if (rec["groove"], rec["prog"], rec["key"], rec["lead"]) not in used:
            break
    return rec


def _maybe_refresh_research() -> None:
    """Relaunch the research in the background (never blocks a video) when the notes are older than 7 days."""
    try:
        if os.environ.get("REDES_AUDIO_IA", "1") == "0":
            return
        if os.path.exists(NOTAS) and time.time() - os.path.getmtime(NOTAS) < 7 * 86400:
            return
        lock = NOTAS + ".lock"
        if os.path.exists(lock) and time.time() - os.path.getmtime(lock) < 6 * 3600:
            return
        open(lock, "w").write(str(time.time()))
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "investigar"], cwd=HERE, creationflags=flags,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


# ------------------------------------------------------------------ CREATE: arrangement + mix + master
def pista(path: str, seconds: float, cortes: list[tuple[float, str]] | None = None, semilla: str | int = 0,
          tema: str = "", receta: dict | None = None) -> str:
    """Render a full original track for a video and write it as a 16-bit stereo WAV. Returns the path."""
    _maybe_refresh_research()
    seed = semilla if isinstance(semilla, int) else int(hashlib.md5(str(semilla).encode()).hexdigest()[:8], 16)
    rec = receta or recipe(seed, disenar(tema))
    rng = np.random.default_rng(seed)
    cortes = sorted(cortes or [], key=lambda c: c[0])
    beat = 60 / rec["bpm"]
    step = beat / 4
    bar = beat * 4
    drop = next((c[0] for c in cortes if c[0] >= 1.5), min(3.0, seconds * 0.2))
    outro = next((c[0] for c in reversed(cortes) if seconds - 9 <= c[0] <= seconds - 2.5), seconds - 4.5) \
        if seconds > 14 else seconds
    outro = max(outro, drop + 4 * bar) if seconds > drop + 6 * bar else seconds
    total = seconds + 1.5
    N = int(total * SR)
    kick_b, groove, chords, lead, hats, fx = (Bus(N) for _ in range(6))
    root = 33 + NOTES.index(rec["key"])
    if root > 38:
        root -= 12
    prog, bassg, hatp = PROGRESSIONS[rec["prog"]], BASS_GROOVES[rec["groove"]], HAT_PATTERNS[rec["hats"]]
    K = kick(rng, tone=rec["kick_tone"])
    CL, HC, HO, SH = clap(rng), hat(rng), hat(rng, True), shaker(rng)
    RM, TM, CG = rim(rng), tom(rng, 150 + rng.random() * 80), conga(rng, 280 + rng.random() * 120)
    bass_cache: dict = {}
    first = drop - math.ceil(drop / step) * step
    nsteps = int((total - first) / step) + 1
    side = np.ones(N)
    hot = ENERGIA == "extasis"
    duck = np.minimum(1, (0.08 if hot else 0.2) + (0.92 if hot else 0.8) * (np.arange(int(beat * SR)) / (beat * SR * 0.62)) ** 1.5)
    CR = crash(rng)
    riff = dict(zip(rec["riff"], rec["riff_notas"]))
    for i in range(nsteps):
        t = first + i * step
        if t < 0 or t >= seconds:
            continue
        s16 = i % 16
        barn = int(math.floor((t - drop) / bar + 1e-6))
        sec8 = barn // 8 if barn >= 0 else -1
        tt = t + (rec["swing"] * step if s16 % 2 else 0.0)
        pre = t < drop
        gap = drop - beat <= t < drop                                  # one beat of silence before the drop
        main = drop <= t < outro
        brk = t >= outro
        fill = main and barn % 8 == 7 and s16 >= 12
        build = hot and main and barn % 8 in (6, 7)                    # snare roll + rising energy into the next 8
        prebuild = hot and drop - bar - beat <= t < drop - beat         # roll into the first drop
        if hot and main and barn % 8 == 0 and s16 == 0:
            fx.add(CR, t, 0.9 if barn else 1.0, pan=0.0)                # crash on every new section
        if build or prebuild:
            dens = 4 if (barn % 8 == 6 and not prebuild) else (2 if s16 < 8 else 1)
            if s16 % dens == 0:
                k = (s16 + (16 if barn % 8 == 7 or prebuild else 0)) / 32
                groove.add(CL, tt, 0.25 + 0.6 * k, pan=float(rng.uniform(-0.15, 0.15)))
        deg = prog[barn % 4] if barn >= 0 else prog[(barn % 4)]
        # kick: four on the floor (filtered during the hook, out in the breakdown)
        if s16 % 4 == 0 and not gap and not (fill and s16 == 12):
            kick_b.add(K, t, 1.0 if main else 0.85)
            if main or brk:
                j = int(t * SR)
                m = min(len(duck), N - j)
                side[j:j + m] = np.minimum(side[j:j + m], duck[:m])
        if (main or brk) and s16 in (4, 12):
            groove.add(CL, tt, 0.95 if main else 0.6, pan=0.05)
        hv = hatp[s16]
        if hv and not gap:
            g = 0.6 if pre else (0.75 if brk else 1.0)
            if hv == 3 and main and sec8 % 2 == 0 and barn % 8 < 4:
                hv = 1                                                 # open hats come in halfway through each 8
            hats.add(HO if hv == 3 else HC, tt, g * (1.15 if hv == 2 else 0.85), pan=0.3 if s16 % 2 else -0.2)
        if (main or brk) and s16 % 2 == 1:
            hats.add(SH, tt, 0.7 + 0.4 * rng.random(), pan=-0.45)
        if main and rec["perc"] in ("rim", "ambos") and s16 in (3, 11, 14):
            groove.add(RM, tt, 0.65, pan=0.5)
        if main and rec["perc"] in ("tom", "ambos") and s16 in (7, 15) and barn % 2 == 1:
            groove.add(TM, tt, 0.75, pan=-0.4)
        if main and rec["perc"] == "conga" and s16 in (3, 6, 10, 13):
            groove.add(CG * (1.0 if s16 != 10 else 0.8), tt, 0.7, pan=0.35 if s16 < 8 else -0.35)
        if fill and not hot:
            groove.add(CL, tt, 0.22 + 0.07 * (s16 - 12))
        if hot and main and s16 in (2, 6, 10, 14) and not build:
            hats.add(HO, tt, 0.75, pan=0.25)                           # open hat on every offbeat: lift
        if hot and main and s16 == 0 and barn % 2 == 0:                # sustained euphoric pad under the stabs
            pL, pR = stab(rng, [root + 36 + deg + iv for iv in CHORDS[rec["chord"]]] + [root + 48 + deg], bar * 2, rec["stab_cut"] * 1.8, decay=0.35)
            chords.add(pL, tt, 0.55, right=pR)
        # bass
        if bassg[s16] and not gap:
            midi = root + deg + (12 if bassg[s16] == 2 else 0)
            key = (midi, round(step, 4))
            if key not in bass_cache:
                bass_cache[key] = bass_note(rng, midi, step * 0.9, rec["cut"], rec["reso"], rec["wave"], rec["drive"])
            groove.add(bass_cache[key], tt, 1.0 if main else 0.9)
        # chord stabs (offbeat in the drop, long pads in the breakdown and through the hook)
        if (main and s16 in (2, 10)) or ((pre or brk) and s16 == 0 and barn % 1 == 0):
            midis = [root + 36 + deg + iv for iv in CHORDS[rec["chord"]]]
            long_ = pre or brk
            L, R = stab(rng, midis, step * (14 if long_ else 2.4), rec["stab_cut"] * (1.3 if brk else 1.0),
                        decay=0.9 if long_ else 4.5)
            if not gap or s16 == 0:
                chords.add(L, tt, 0.75 if long_ else 1.0, right=R)
        # riff: enters on the 2nd half of every 8 bars and plays through the next section
        play_riff = (main and (hot or sec8 % 2 == 1 or barn % 8 >= 4)) or (brk and barn % 2 == 0)
        if play_riff and s16 in riff and not (build and barn % 8 == 7 and s16 >= 8):
            mm = root + 48 + deg + riff[s16]
            lead.add(lead_note(rng, rec["lead"], mm, step * (1.8 if rec["lead"] != "campana" else 4)), tt, 0.95)
            if hot and main and barn % 8 >= 4:                           # octave layer on the second half: ecstasy
                lead.add(lead_note(rng, rec["lead"], mm + 12, step * 1.6), tt, 0.45)
    # ---- automation: DJ filter on the hook, filter-down on the breakdown
    pre_end = max(drop - beat, 0.01)
    for b, f0, f1 in ((groove, 180, 1600), (kick_b, 200, 900), (chords, 350, 4000)):
        b.region(0, pre_end, lambda s, f0=f0, f1=f1: sweep(s, f0, f1, "low", 1.6))
    hats.region(0, pre_end, lambda s: sweep(s, 9000, 3000, "high", 1.4))
    if outro < seconds:
        for b, f0, f1 in ((groove, 2500, 300), (chords, 6000, 1200), (lead, 8000, 1500)):
            b.region(outro, total, lambda s, f0=f0, f1=f1: sweep(s, f0, f1, "low", 1.2))
    # ---- space and width
    cL, cR = pingpong(chords.x[:, 0], chords.x[:, 1], step * 3, 0.42, 0.32)
    chords.x[:, 0], chords.x[:, 1] = room(cL, cR, 0.7, 0.22)
    lL, lR = pingpong(lead.x[:, 0], lead.x[:, 1], step * 3 if rec["lead"] != "pluck" else step * 2, 0.45, 0.38)
    lead.x[:, 0], lead.x[:, 1] = room(lL, lR, 0.5, 0.18)
    gL, gR = room(groove.x[:, 0], groove.x[:, 1], 0.3, 0.08)
    groove.x[:, 0], groove.x[:, 1] = gL, gR
    # ---- FX on the edit
    rdur = min(max(drop - 0.2, 0), 3.0)
    if rdur > 0.6 and not SOBRIA:
        fx.add(riser(rng, rdur), drop - beat - rdur + 0.05, 0.85)
    if not SOBRIA:
        fx.add(impact(rng), drop, 0.95)
    if hot:
        sec = drop + 8 * bar
        while sec < min(outro, seconds) - 0.5:
            fx.add(riser(rng, 2 * bar), sec - 2 * bar, 0.6)
            sec += 8 * bar
    for c, kind in cortes:
        if abs(c - drop) > 0.4 and 0.3 < c < seconds - 0.3 and not SOBRIA:
            fx.add(whoosh(rng), max(0, c - 0.2), 0.55, pan=float(rng.uniform(-0.4, 0.4)))
    if outro < seconds and not SOBRIA:
        fx.add(impact(rng), seconds - 0.05, 0.6)
    # ---- mix: sidechain pump on bass/chords/lead, then sum
    sc = side[:, None]
    mix = kick_b.x * 1.0 + groove.x * sc * 0.92 + chords.x * sc * 0.85 + lead.x * (0.55 + 0.45 * sc) * 0.8 \
        + hats.x * 1.0 + fx.x * 0.8
    # ---- master: low cut, a touch of air, glue compression, soft clip, loudness for phones
    for c in (0, 1):
        mix[:, c] = hp(mix[:, c], 30)
        mix[:, c] += np.tanh(hp(mix[:, c], 3500) * 2.5) * 0.06               # exciter: presence on small speakers
    env = lp(np.abs(mix).max(axis=1), 6, 1)
    thr = np.percentile(env, 65) + 1e-6
    mix *= np.where(env > thr, (thr / np.maximum(env, 1e-9)) ** 0.4, 1.0)[:, None]
    mix = np.tanh(mix * 1.3)
    fade = int(1.0 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None] ** 1.5
    mix[: int(0.015 * SR)] *= np.linspace(0, 1, int(0.015 * SR))[:, None]
    body = mix[int(min(drop, seconds * 0.5) * SR): int(min(outro, seconds) * SR)]
    rms = np.sqrt((body ** 2).mean()) + 1e-9 if len(body) > SR else np.sqrt((mix ** 2).mean()) + 1e-9
    mix *= min(10 ** (-12.5 / 20) / rms, 0.97 / (np.abs(mix).max() + 1e-9))
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    try:
        hist = json.load(open(HIST, encoding="utf-8")) if os.path.exists(HIST) else []
        hist = (hist + [rec | {"archivo": os.path.basename(path), "fecha": time.strftime("%Y-%m-%d %H:%M")}])[-200:]
        json.dump(hist, open(HIST, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    except Exception:
        pass
    return path


# ------------------------------------------------------------------ RESEARCH
def investigar() -> dict:
    """The producer agent researches (web) what is working in tech house right now and saves it as engine settings."""
    import goldglitch_claude_cli as C
    system = ("Eres productor de música electrónica (house / tech house) y supervisor musical de videos cortos de fútbol "
              "para TikTok, Reels y Shorts. Investigas en la web qué está funcionando AHORA (BPM, grooves de bajo, "
              "percusión, sonidos líderes, estructura de drops en videos de 15-60 s) y lo traduces a ajustes concretos "
              "de un sintetizador. Respondes SOLO con un objeto JSON.")
    task = ("Investiga tendencias actuales de tech house y house (artículos de producción, listas de Beatport, "
            "tutoriales recientes, qué música usan los videos cortos de deporte). Devuelve JSON con:\n"
            "  bpm: [min, max] enteros entre 118 y 132\n"
            f"  grooves_preferidos: subconjunto de {list(BASS_GROOVES)}\n"
            f"  leads_preferidos: subconjunto de {list(LEADS)}\n"
            "  swing_max: número entre 0 y 0.15 (fracción de semicorchea)\n"
            "  notas: 5-8 frases cortas en español con lo que aprendiste y por qué importa para un video corto\n"
            "  fuentes: URLs consultadas\n"
            "No copies melodías, letras ni samples de nadie: solo características generales del género.")
    try:
        out = C.run(task, system, tools="WebSearch,WebFetch", allowed_tools="WebSearch,WebFetch", max_turns=14, timeout=900)
        data = json.loads(out[out.find("{"): out.rfind("}") + 1])
    except Exception as e:
        print("no pude investigar:", e)
        try:
            os.remove(NOTAS + ".lock")
        except Exception:
            pass
        return {}
    b = data.get("bpm") or [122, 128]
    lo, hi = sorted((max(118, min(int(b[0]), 132)), max(118, min(int(b[-1]), 132))))
    data["bpm"] = [lo, max(hi, lo + 2)]
    data["swing_max"] = float(np.clip(float(data.get("swing_max", 0.1)), 0, 0.15))
    data["fecha"] = time.strftime("%Y-%m-%d")
    json.dump(data, open(NOTAS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    try:
        os.remove(NOTAS + ".lock")
    except Exception:
        pass
    return data


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "demo"
    if cmd == "investigar":
        print(json.dumps(investigar(), ensure_ascii=False, indent=1))
    else:
        os.environ.setdefault("REDES_AUDIO_IA", "0")
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
        d = os.path.join(HERE, "redes_salida", "audio")
        cuts = [(0, "punch"), (4.2, "punch"), (9, "x"), (15, "x"), (22, "x"), (26.5, "x")]
        for k in range(n):
            p = pista(os.path.join(d, f"demo_{k + 1}.wav"), 32, cuts, 2000 + k)
            r = json.load(open(HIST, encoding="utf-8"))[-1]
            print(p, f"{r['bpm']} BPM · {r['key']} menor · bajo {r['groove']} · {r['lead']} · {r['prog']}")
