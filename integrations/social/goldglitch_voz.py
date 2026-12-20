"""La voz de EGG: narración con voz humana para los reels, GRATIS y en tu PC (sin suscripciones).

Dos motores abiertos:
  - Chatterbox Multilingual (Resemble AI, licencia MIT): voz natural y expresiva, la recomendada. Corre en su propio
    entorno (.venv_voz) con tu tarjeta NVIDIA o la CPU. Si dejas un audio voz_referencia.wav (10-15 s, de una persona
    que te dio permiso), usa ese timbre de voz.
  - Kokoro-82M (licencia Apache 2.0): más liviana, suena más robótica en español (respaldo).
    python goldglitch_voz.py instalar_natural   # instala Chatterbox (unos 4 GB) y prueba
    python goldglitch_voz.py instalar    # instala Kokoro (unos 500 MB con el modelo) y prueba una frase
    python goldglitch_voz.py prueba      # genera redes_salida/voz_prueba.wav
    python goldglitch_voz.py elevenlabs  # voz de pago de ElevenLabs (por defecto "Valentino"; ELEVENLABS_API_KEY en el .env)
Voz por defecto: ef_dora (femenina, español). Cambiable con REDES_VOZ=em_alex (masculina) en el .env.
Si no está instalada o falla, los reels salen con el ritmo de siempre, sin voz.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = os.path.join(HERE, "redes_voz.json")
_PIPE = None


VENV = os.path.join(HERE, ".venv_voz")
VPY = os.path.join(VENV, "Scripts", "python.exe") if os.name == "nt" else os.path.join(VENV, "bin", "python")
REF = os.path.join(HERE, "voz_referencia.wav")


def _cfg() -> dict:
    try:
        return json.load(open(CFG, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def own_voice() -> bool:
    """Our OWN voice: the reference recording (voz_referencia.wav, made with grabar_voz.bat) cloned by the local
    Chatterbox model. Stock voices (ElevenLabs 'Valentino', Kokoro) are not ours."""
    return os.path.exists(REF) and os.path.exists(VPY) and _cfg().get("engine") == "chatterbox"


def available() -> bool:
    """Videos only speak with our own voice. Until it exists, every video goes out without narration."""
    return bool(_cfg().get("ok")) and os.environ.get("REDES_VOZ_ACTIVA", "1") != "0" and own_voice()


def engine() -> str:
    if own_voice():
        return "chatterbox"
    if os.environ.get("ELEVENLABS_API_KEY") and os.environ.get("REDES_VOZ_MOTOR", "elevenlabs") == "elevenlabs" \
            and _cfg().get("eleven_voice_id"):
        return "elevenlabs"
    return "chatterbox" if _cfg().get("engine") == "chatterbox" and os.path.exists(VPY) else "kokoro"


# ------------------------------------------------------------------ ElevenLabs (paid voices such as "Valentino")
EL = "https://api.elevenlabs.io/v1"


def _el_headers() -> dict:
    return {"xi-api-key": os.environ.get("ELEVENLABS_API_KEY", ""), "accept": "application/json"}


def eleven_find(name: str) -> str | None:
    """Voice id of `name`: from your ElevenLabs voices, or from the public Voice Library (added to your voices)."""
    import requests
    mine = requests.get(f"{EL}/voices", headers=_el_headers(), timeout=30).json().get("voices") or []
    for v in mine:
        if str(v.get("name", "")).strip().lower().startswith(name.lower()):
            return v["voice_id"]
    found = []
    for lang in ("es", ""):
        r = requests.get(f"{EL}/shared-voices", headers=_el_headers(), timeout=30,
                         params={"search": name, "page_size": 30, **({"language": lang} if lang else {})}).json()
        found += r.get("voices") or []
        if found:
            break
    exact = [v for v in found if str(v.get("name", "")).strip().lower().startswith(name.lower())] or found
    if not exact:
        return None
    v = sorted(exact, key=lambda v: -(v.get("cloned_by_count") or v.get("usage_character_count_1y") or 0))[0]
    added = requests.post(f"{EL}/voices/add/{v['public_owner_id']}/{v['voice_id']}", headers=_el_headers(), timeout=30,
                          json={"new_name": name}).json()
    return added.get("voice_id") or v["voice_id"]


def eleven_left() -> int:
    import requests
    try:
        sub = requests.get(f"{EL}/user/subscription", headers=_el_headers(), timeout=20).json()
        return int(sub.get("character_limit", 0)) - int(sub.get("character_count", 0))
    except Exception:
        return 10**9


def eleven_say(text: str, path: str) -> tuple[str, float] | None:
    import requests
    import wave
    vid = _cfg().get("eleven_voice_id")
    r = requests.post(f"{EL}/text-to-speech/{vid}", params={"output_format": "pcm_24000"}, timeout=120,
                      headers={**_el_headers(), "accept": "audio/pcm", "content-type": "application/json"},
                      json={"text": text, "model_id": os.environ.get("ELEVENLABS_MODELO", "eleven_multilingual_v2"),
                            "voice_settings": ({"stability": 0.78, "similarity_boost": 0.8, "style": 0.08, "speed": 0.88,
                                                "use_speaker_boost": True} if serio() else
                                               {"stability": 0.45, "similarity_boost": 0.8, "style": 0.35,
                                                "use_speaker_boost": True})})
    if r.status_code != 200:
        raise RuntimeError(f"ElevenLabs {r.status_code}: {r.text[:200]}")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(r.content)
    return path, len(r.content) / 2 / 24000


def install_eleven() -> int:
    name = os.environ.get("ELEVENLABS_VOZ", "Valentino")
    if not os.environ.get("ELEVENLABS_API_KEY"):
        print("Falta ELEVENLABS_API_KEY en el .env (tu clave de elevenlabs.io > Developers > API Keys).")
        return 1
    try:
        vid = eleven_find(name)
    except Exception as e:
        print(f"No pude consultar ElevenLabs: {e}")
        return 1
    if not vid:
        print(f"No encontré la voz '{name}' en ElevenLabs.")
        return 1
    json.dump({**_cfg(), "ok": True, "eleven_voice_id": vid, "eleven_voz": name}, open(CFG, "w", encoding="utf-8"))
    os.makedirs(os.path.join(HERE, "redes_salida"), exist_ok=True)
    try:
        out = eleven_say("Hola, soy EGG. Hoy el modelo ve tres partidos con más del ochenta por ciento, y uno te va a "
                         "sorprender.", os.path.join(HERE, "redes_salida", "voz_prueba_valentino.wav"))
    except Exception as e:
        print(f"La voz se encontró pero la prueba falló: {e}")
        return 1
    print(f"Voz '{name}' lista ({vid}). Prueba: {out[0]} ({out[1]:.1f} s). Caracteres que te quedan este mes: {eleven_left()}")
    return 0


VOSEO = [(r"\bmira\b", "mirá"), (r"\bMira\b", "Mirá"), (r"\btienes\b", "tenés"), (r"\bpuedes\b", "podés"),
         (r"\bsabes\b", "sabés"), (r"\bquieres\b", "querés"), (r"\beres\b", "sos"), (r"\bimagina\b", "imaginá"),
         (r"\bescucha\b", "escuchá"), (r"\bfíjate\b", "fijate"), (r"\bFíjate\b", "Fijate"), (r"\bpiensa\b", "pensá"),
         (r"\bdime\b", "decime"), (r"\bDime\b", "Decime"), (r"\bcomenta\b", "comentá"), (r"\bsigue\b", "seguí"),
         (r"\btú\b", "vos"), (r"\bTú\b", "Vos"), (r"\bcrees\b", "creés"), (r"\bvienes\b", "venís")]


def rioplatense(text: str) -> str:
    """Argentine football-narrator flavour for the voice-over (voseo). Off with REDES_VOZ_ACENTO=neutro."""
    import re
    if os.environ.get("REDES_VOZ_ACENTO", "neutro") != "argentino":
        return text
    for pat, rep in VOSEO:
        text = re.sub(pat, rep, text)
    return text


def serio() -> bool:
    """Narrator tone: 'serio' (default: calm, slow, documentary, like the classic synthetic narrators) or 'pasion'."""
    return os.environ.get("REDES_VOZ_TONO", "serio") != "pasion"


def pausado(text: str) -> str:
    """Longer pauses between ideas: sentence ends and colons become ellipses, which every engine reads as a breath."""
    import re
    if os.environ.get("REDES_VOZ_PAUSAS", "0") != "1":   # off: the ellipses made statements sound like questions
        return text
    t = re.sub(r"([.!?])\s+(?=\S)", r"\1.. ", text.strip())
    return re.sub(r"\.{4,}", "...", t)


def _tempo(res: list) -> list:
    """Slow the narration down a little (pitch kept): REDES_VOZ_TEMPO, 0.9 by default in the serious tone."""
    tempo = float(os.environ.get("REDES_VOZ_TEMPO", "1.08"))   # the owner's own pace (~5.8 syllables/s); Chatterbox reads slower
    if abs(tempo - 1) < 0.01:
        return res
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return res
    out = []
    for r in res:
        if not r:
            out.append(r)
            continue
        path, d = r
        tmp = path[:-4] + "_t.wav"
        p = subprocess.run([ff, "-y", "-loglevel", "error", "-i", path, "-af", f"atempo={tempo:.3f}", tmp],
                           capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if p.returncode == 0 and os.path.exists(tmp):
            os.replace(tmp, path)
            out.append((path, d / tempo))
        else:
            out.append(r)
    return out


PRONUNCIA = [(r"(?i)\beasy\s*gold\s*glitch(\s*punto\s*com|\.com)", "Isi Gold Glich punto com"),
             (r"(?i)\beasy\s*gold\s*glitch\b", "Isi Gold Glich"), (r"(?i)\bgold\s*glitch\b", "Gold Glich"),
             # the brand is always said in full: the owner's recordings say "Easy Gold Glitch", never the letters
             (r"\bEGG\b", "Isi Gold Glich"), (r"%", " por ciento"), (r"\bxGA?\b", "equis ge"),
             # foreign names the Spanish voice gets wrong ("Kylian en Bapé"): written the way a narrator says them
             (r"\bMbapp[ée]\b", "Embapé"), (r"\bØdegaard\b", "Ódegor"), (r"\bGy[öo]keres\b", "Yókeres"),
             (r"\bHaaland\b", "Jóland"), (r"\bBellingham\b", "Bélingam"), (r"\bVin[íi]cius\b", "Vinísius"),
             (r"\bLewandowski\b", "Levandoski"), (r"\bKane\b", "Kein"), (r"\bSalah\b", "Salá"), (r"\bMusiala\b", "Musiála"),
             (r"\bWirtz\b", "Virts"), (r"\bSaka\b", "Sáka"), (r"\bRice\b", "Rais"), (r"\bDiomande\b", "Diomandé"),
             (r"\bLamine Yamal\b", "Lamín Yamal"), (r"\bKvaratskhelia\b", "Kvaraskelia"), (r"\bØ", "O"), (r"ø", "o")]


_U = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece",
      "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós",
      "veintitrés", "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve"]
_D = ["", "", "", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"]
_C = ["", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos", "seiscientos", "setecientos",
      "ochocientos", "novecientos"]


def en_letras(n: int) -> str:
    """Spanish words for a whole number: 1353 → 'mil trescientos cincuenta y tres' (the voices mangle long digits)."""
    if n < 0:
        return "menos " + en_letras(-n)
    if n < 30:
        return _U[n]
    if n < 100:
        d, u = divmod(n, 10)
        return _D[d] + ("" if u == 0 else " y " + _U[u])
    if n < 1000:
        c, r = divmod(n, 100)
        if n == 100:
            return "cien"
        return _C[c] + ("" if r == 0 else " " + en_letras(r))
    if n < 1_000_000:
        m, r = divmod(n, 1000)
        pre = "mil" if m == 1 else _apocope(en_letras(m)) + " mil"
        return pre + ("" if r == 0 else " " + en_letras(r))
    if n < 1_000_000_000_000:
        m, r = divmod(n, 1_000_000)
        pre = "un millón" if m == 1 else _apocope(en_letras(m)) + " millones"
        return pre + ("" if r == 0 else " " + en_letras(r))
    return " ".join(_U[int(c)] for c in str(n))


def _apocope(w: str) -> str:
    """'uno' before a noun or 'mil': veintiún partidos, treinta y un mil."""
    if w.endswith("veintiuno"):
        return w[:-9] + "veintiún"
    if w == "uno" or w.endswith(" uno"):
        return w[:-3] + "un"
    return w


def numeros(text: str) -> str:
    """Every figure written out the way a narrator says it, before the voice reads it:
    1.353 / 1,353 / 1353 → mil trescientos cincuenta y tres · 2,4 / 2.4 → dos coma cuatro · 2-1 → dos a uno ·
    21 partidos → veintiún partidos · 93% → noventa y tres por ciento."""
    import re

    def entero(t: str) -> int:
        return int(re.sub(r"[.,\s]", "", t))

    ordn = {1: "primer", 2: "segundo", 3: "tercer", 4: "cuarto", 5: "quinto", 6: "sexto", 7: "séptimo", 8: "octavo",
            9: "noveno", 10: "décimo"}
    text = re.sub(r"\b(10|[1-9])\s?(?:º|°|ª|\.º|er|ro|do|to|vo|no|mo)\b|\b(10|[1-9])(?:º|°|ª)",
                  lambda m: ordn[int(m.group(1) or m.group(2))], text)
    text = re.sub(r"\b(primer|tercer)\b(?!\s+(?:puesto|lugar|tiempo|gol|partido|equipo|clasificado|semestre))",
                  lambda m: m.group(1) + "o", text)

    def marcador(m):
        return f"{en_letras(int(m.group(1)))} a {en_letras(int(m.group(2)))}"

    text = re.sub(r"(?<![\d.,])(\d{1,2})\s*[-–]\s*(\d{1,2})(?!\d|[.,]\d|\s*%)", marcador, text)   # scores
    text = re.sub(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", lambda m: en_letras(int(m.group(1))) + (
        "" if m.group(2) == "00" else " y " + ("media" if m.group(2) == "30" else en_letras(int(m.group(2))))), text)  # 20:30

    def numero(m):
        t, sig = m.group(1), m.group(2) or ""
        if re.fullmatch(r"\d{1,3}(?:[.,\u00a0 ]\d{3})+", t):       # thousands separators (1.353, 1,353, 12 500)
            w = en_letras(entero(t))
        elif re.fullmatch(r"\d+[.,]\d+", t):                         # decimals (2,4 · 1.5)
            a, b = re.split(r"[.,]", t)
            dec = en_letras(int(b)) if not b.startswith("0") else " ".join(_U[int(c)] for c in b)
            w = f"{en_letras(int(a))} coma {dec}"
        else:
            w = en_letras(int(t))
        if sig and re.match(r"[a-záéíóúñ]", sig, re.I) and not sig.lower().startswith(("y ", "o ")):
            w = _apocope(w)
        return w + (" " + sig if sig else "")

    return re.sub(r"(?<![\w.,])(\d{1,3}(?:[.,\u00a0 ]\d{3})+(?![.,]?\d)|\d+[.,]\d+|\d+)(?![\w])(?:\s+(\S+))?", numero, text)


def pronuncia(text: str) -> str:
    """How the brand is said out loud, and a more human read: no SHOUTED words (caps are read flat or spelled),
    a breath after commas in long sentences, and no symbols."""
    import re
    for pat, rep in PRONUNCIA:
        text = re.sub(pat, rep, text)
    if os.environ.get("REDES_VOZ_NUMEROS", "1") != "0":
        text = numeros(text)
    text = re.sub(r"\b([A-ZÁÉÍÓÚÑ]{4,})\b", lambda m: m.group(1).capitalize(), text)
    text = re.sub(r"[·•|/]+", ", ", text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", re.sub(r"\s{2,}", " ", text)).strip()
    return text


def say_many(items: list[tuple[str, str]]) -> list:
    """Narrate several lines at once [(text, wav_path)] → [(path, seconds) | None]. One model load per reel."""
    return _tempo(_say_many([(pausado(rioplatense(pronuncia(t))) if t else t, p) for t, p in items]))


def _say_many(items: list[tuple[str, str]]) -> list:
    if engine() == "elevenlabs":
        need = sum(len(t) for t, _ in items if t)
        if eleven_left() >= need:
            out = []
            try:
                for t, p in items:
                    out.append(eleven_say(t, p) if t else None)
                return out
            except Exception as e:
                print(f"Voz ElevenLabs falló ({e}); uso la voz local")
        else:
            print("ElevenLabs: no quedan caracteres este mes; uso la voz local")
        if _cfg().get("engine") != "chatterbox" or not os.path.exists(VPY):
            return [say(t, p) if t else None for t, p in items]
    elif engine() != "chatterbox":
        return [say(t, p) if t else None for t, p in items]
    import tempfile
    jobs = [{"text": t, "path": p} for t, p in items if t]
    if not jobs:
        return [None] * len(items)
    fd, spec = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        lora = os.environ.get("REDES_VOZ_LORA") or os.path.join(HERE, "modelos_ia", "voz_lora.pt")
        json.dump({"jobs": jobs, "ref": REF if os.path.exists(REF) else None, "lora": lora if os.path.exists(lora) else None,
                   "exaggeration": float(os.environ.get("REDES_VOZ_EMOCION", "0.6")),
                   # cfg 0: the model follows the reference's pace and accent instead of its own "standard" Spanish
                   "cfg": float(os.environ.get("REDES_VOZ_RITMO", "0.0")), "temperature": float(os.environ.get("REDES_VOZ_TEMP", "0.7"))}, f, ensure_ascii=False)
    try:
        r = subprocess.run([VPY, os.path.join(HERE, "goldglitch_voz_worker.py"), spec], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=1800, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            durs = json.loads(r.stdout.strip().splitlines()[-1])["durations"]
        except (IndexError, ValueError, KeyError):
            raise RuntimeError((r.stderr or r.stdout or "sin salida")[-900:])
    except Exception as e:
        print(f"Voz natural falló ({e}); uso Kokoro")
        return [say(t, p) if t else None for t, p in items]
    finally:
        os.remove(spec)
    it = iter(durs)
    return [((p, d) if (d := next(it)) else None) if t else None for t, p in items]


GUION = ("¡Atención, eh! Mirá este dato, que es una locura: el modelo le da noventa por ciento a este partido. "
         "¿Vos lo viste venir? Yo te lo cuento todo, che. ¡Golazo de estadística! ¡Vamos, vamos!")


def record(seconds: int = 16) -> int:
    """Record the reference voice (the voice every video will use): 16 s from the microphone. Only someone who agrees
    to be the voice of EGG — you or a friend — should record it."""
    try:
        import sounddevice as sd
        import soundfile as sf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "sounddevice", "soundfile"])
        import sounddevice as sd
        import soundfile as sf
    print("\nLee este texto en voz alta, como relator argentino apasionado (sin ruido de fondo, cerca del micrófono):\n")
    print("   " + GUION + "\n")
    input("Presiona Enter y empieza a leer… ")
    sr = 24000
    audio = sd.rec(int(seconds * sr), samplerate=sr, channels=1)
    for i in range(seconds, 0, -1):
        print(f"  grabando… {i:2d}", end="\r")
        sd.sleep(1000)
    sd.wait()
    sf.write(REF, audio, sr)
    print(f"\nGuardado: {REF}")
    out = say_many([("Mirá, este es el dato de hoy: noventa por ciento. ¿Lo viste venir? ¡Vamos!",
                     os.path.join(HERE, "redes_salida", "voz_prueba_referencia.wav"))])[0]
    print(f"Prueba con tu voz de referencia: {out[0] if out else 'falló (¿instalaste la voz natural?)'}")
    return 0


def install_natural() -> int:
    print("Creando el entorno de la voz natural (.venv_voz)…")
    if not os.path.exists(VPY) and subprocess.run([sys.executable, "-m", "venv", VENV]).returncode:
        print("No se pudo crear el entorno."); return 1
    pip = [VPY, "-m", "pip", "install", "--upgrade"]
    subprocess.run(pip + ["pip"])
    print("Instalando PyTorch con CUDA para la voz (unos 2,5 GB)…")
    if subprocess.run(pip + ["torch==2.6.0", "torchaudio==2.6.0", "--index-url", "https://download.pytorch.org/whl/cu124"]).returncode:
        print("No se pudo instalar PyTorch."); return 1
    print("Instalando Chatterbox…")
    if subprocess.run(pip + ["chatterbox-tts"]).returncode:
        print("No se pudo instalar Chatterbox."); return 1
    json.dump({"ok": True, "engine": "chatterbox"}, open(CFG, "w", encoding="utf-8"))
    os.makedirs(os.path.join(HERE, "redes_salida"), exist_ok=True)
    out = say_many([("Hola, soy EGG. Hoy el modelo ve tres partidos con más del ochenta por ciento, y uno de ellos te va a "
                     "sorprender. Te lo cuento.", os.path.join(HERE, "redes_salida", "voz_prueba_natural.wav"))])[0]
    ok = bool(out)
    json.dump({"ok": ok or _cfg().get("ok", False), "engine": "chatterbox" if ok else "kokoro"}, open(CFG, "w", encoding="utf-8"))
    print(f"Prueba de voz natural: {out[0] + f' ({out[1]:.1f} s)' if out else 'falló'}")
    return 0 if ok else 1


def _pipe():
    global _PIPE
    if _PIPE is None:
        from kokoro import KPipeline
        _PIPE = KPipeline(lang_code="e")          # Spanish
    return _PIPE


def say(text: str, path: str, speed: float = 1.0) -> tuple[str, float] | None:
    """Speak one line to a WAV file. Returns (path, seconds) or None."""
    try:
        import numpy as np
        import soundfile as sf
        voice = os.environ.get("REDES_VOZ", "ef_dora")
        chunks = [a for _, _, a in _pipe()(text, voice=voice, speed=speed * (0.92 if serio() else 1.0))]
        if not chunks:
            return None
        audio = np.concatenate([c.numpy() if hasattr(c, "numpy") else c for c in chunks])
        sf.write(path, audio, 24000)
        return path, len(audio) / 24000
    except Exception as e:
        print(f"Voz: {e}")
        return None


def install() -> int:
    pip = [sys.executable, "-m", "pip", "install", "--upgrade"]
    print("Instalando Kokoro (voz abierta, en tu PC)…")
    if subprocess.run(pip + ["kokoro>=0.9", "soundfile", "espeakng-loader", "phonemizer-fork"]).returncode:
        print("No se pudo instalar Kokoro.")
        return 1
    return 0 if test() else 1


def test() -> bool:
    os.makedirs(os.path.join(HERE, "redes_salida"), exist_ok=True)
    out = say("Hola, soy EGG. Hoy el modelo ve tres partidos con más del ochenta por ciento. Te los cuento.",
              os.path.join(HERE, "redes_salida", "voz_prueba.wav"))
    ok = bool(out)
    json.dump({**_cfg(), "ok": ok or _cfg().get("ok", False), "voz": os.environ.get("REDES_VOZ", "ef_dora")}, open(CFG, "w", encoding="utf-8"))
    print(f"Prueba de voz: {out[0] + f' ({out[1]:.1f} s)' if out else 'falló'}")
    if not ok:
        print("Si el error menciona espeak, instala espeak-ng para Windows (https://github.com/espeak-ng/espeak-ng/releases, "
              "archivo .msi) y vuelve a correr instalar_voz.bat.")
    return ok


if __name__ == "__main__":
    _env = os.path.join(HERE, ".env")
    if os.path.exists(_env):
        for _line in open(_env, encoding="utf-8"):
            if "=" in _line and not _line.lstrip().startswith("#"):
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))
    cmd = (sys.argv[1:] or ["prueba"])[0]
    sys.exit(install() if cmd == "instalar" else install_natural() if cmd == "instalar_natural" else
             install_eleven() if cmd == "elevenlabs" else record() if cmd == "grabar" else (0 if test() else 1))
