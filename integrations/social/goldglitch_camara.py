"""EGG · cámara 2.5D: movimientos de cámara de cine (estilo Higgsfield) sobre fotos reales, gratis y en tu PC.

Toma una foto (las panorámicas CC0 de estadios que prepara goldglitch_real), estima su profundidad con
Depth Anything V2 Small (licencia Apache 2.0) y mueve una cámara virtual dentro de ella: lo cercano se desplaza más
que lo lejano, así la foto se siente filmada. Movimientos:
  dolly_in · dolly_out · orbita_izq · orbita_der · grua · crash_zoom · vertigo · paneo · tilt
El render corre con PyTorch (tarjeta NVIDIA si hay; si no, CPU) en el entorno de la voz (.venv_voz), que ya trae
torch y transformers. Si algo falla, el video usa la foto quieta de siempre.

  clips([{"img": foto.jpg, "seg": 3.2, "mov": "dolly_in", "out": clip.mp4}, ...]) -> [ruta | None]
  python goldglitch_camara.py demo foto.jpg        prueba todos los movimientos
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
MOVS = ("dolly_in", "dolly_out", "orbita_izq", "orbita_der", "grua", "crash_zoom", "vertigo", "paneo", "tilt")
W, H, FPS = 1080, 1920, 24


def _python() -> str:
    """The interpreter that has torch + transformers: the voice environment, else this one."""
    v = os.path.join(HERE, ".venv_voz", "Scripts", "python.exe") if os.name == "nt" else os.path.join(HERE, ".venv_voz", "bin", "python")
    return os.environ.get("REDES_CAMARA_PY") or (v if os.path.exists(v) else sys.executable)


def clips(jobs: list[dict], timeout: int = 1800) -> list[str | None]:
    """Render several camera clips with one model load. Never raises: failed clips come back as None."""
    jobs = [j for j in jobs if j and j.get("img") and os.path.exists(j["img"])] if jobs else []
    if not jobs or os.environ.get("REDES_CAMARA", "1") == "0":
        return [None] * len(jobs)
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ff = "ffmpeg"
    fd, spec = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"jobs": jobs, "ffmpeg": ff}, f)
    try:
        r = subprocess.run([_python(), os.path.abspath(__file__), "worker", spec], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, cwd=HERE,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        res = json.loads(r.stdout.strip().splitlines()[-1])["out"]
    except Exception as e:
        print("  cámara 2.5D no disponible:", str(e)[:300])
        res = [None] * len(jobs)
    finally:
        try:
            os.remove(spec)
        except OSError:
            pass
    return [p if p and os.path.exists(p) else None for p in res]


# ------------------------------------------------------------------ worker (runs where torch is)
def _ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _cam(mov: str, k: float) -> dict:
    """Camera state at progress k (0..1): parallax shift (tx, ty), dolly (dz), global zoom (z)."""
    e = _ease(k)
    if mov == "dolly_in":
        return dict(tx=0, ty=0.02 * e, dz=0.42 * e, z=1.0 + 0.22 * e)
    if mov == "dolly_out":
        return dict(tx=0, ty=0, dz=0.42 * (1 - e), z=1.0 + 0.22 * (1 - e))
    if mov == "orbita_izq":
        return dict(tx=0.24 * (e - 0.5), ty=0, dz=0.12, z=1.10, pan=-0.06 * (e - 0.5))
    if mov == "orbita_der":
        return dict(tx=-0.24 * (e - 0.5), ty=0, dz=0.12, z=1.10, pan=0.06 * (e - 0.5))
    if mov == "grua":
        return dict(tx=0, ty=-0.22 * (e - 0.5), dz=0.10 + 0.12 * e, z=1.08, tilt=0.06 * (e - 0.5))
    if mov == "crash_zoom":
        c = 1 - (1 - min(k / 0.35, 1)) ** 3 if k < 0.35 else 1 + 0.02 * (k - 0.35)
        return dict(tx=0, ty=0, dz=0.05 * c, z=1.0 + 0.55 * c)
    if mov == "vertigo":
        return dict(tx=0, ty=0, dz=0.55 * e, z=1.0, vertigo=True)
    if mov == "paneo":
        return dict(tx=0.14 * (e - 0.5), ty=0, dz=0.08, z=1.14, pan=0.22 * (e - 0.5))
    return dict(tx=0, ty=0.14 * (e - 0.5), dz=0.10, z=1.12, tilt=0.20 * (0.5 - e))   # tilt


def worker(spec_path: str) -> int:
    import numpy as np
    import torch
    import torch.nn.functional as Fn
    from PIL import Image
    spec = json.load(open(spec_path, encoding="utf-8"))
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    from transformers import pipeline
    try:
        est = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=0 if dev == "cuda" else -1)
    except Exception:
        est = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=-1)
    outs = []
    for j in spec["jobs"]:
        try:
            outs.append(_render(j, est, spec.get("ffmpeg", "ffmpeg"), dev, np, torch, Fn, Image))
        except Exception as e:
            print("cámara:", e, file=sys.stderr)
            outs.append(None)
    print(json.dumps({"out": outs, "device": dev}))
    return 0


def _render(j, est, ff, dev, np, torch, Fn, Image):
    img = Image.open(j["img"]).convert("RGB")
    cache = os.path.splitext(j["img"])[0] + ".depth.npy"
    if os.path.exists(cache):
        d = np.load(cache)
    else:
        small = img.copy()
        small.thumbnail((768, 768))
        d = np.asarray(est(small)["depth"], dtype=np.float32)
        d = (d - d.min()) / max(float(d.max() - d.min()), 1e-6)           # 0 far … 1 near
        np.save(cache, d)
    src = torch.from_numpy(np.asarray(img, dtype=np.float32) / 255).permute(2, 0, 1)[None].to(dev)
    dep = torch.from_numpy(d)[None, None].to(dev)
    dep = Fn.interpolate(dep, size=src.shape[-2:], mode="bilinear", align_corners=False)
    dep = Fn.avg_pool2d(dep, 9, 1, 4)                                       # soften edges: fewer tears
    sh, sw = src.shape[-2:]
    ar_out, ar_src = W / H, sw / sh                                          # fit (cover) the output frame
    sx, sy = (ar_out / ar_src, 1.0) if ar_src > ar_out else (1.0, ar_src / ar_out)
    ys, xs = torch.meshgrid(torch.linspace(-1, 1, H, device=dev), torch.linspace(-1, 1, W, device=dev), indexing="ij")
    base = torch.stack([xs * sx, ys * sy], -1)[None]                        # output pixel -> source coords (-1..1)
    focus = float(dep.mean())
    n = max(2, int(round(float(j["seg"]) * FPS)))
    os.makedirs(os.path.dirname(os.path.abspath(j["out"])), exist_ok=True)
    p = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                          "-pix_fmt", "yuv420p", j["out"]], stdin=subprocess.PIPE,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    mov = j.get("mov") or "dolly_in"
    blur = mov == "crash_zoom"
    for i in range(n):
        subs = [i / (n - 1)] if not blur else [max(0, (i - 0.66) / (n - 1)), max(0, (i - 0.33) / (n - 1)), i / (n - 1)]
        acc = None
        for k in subs:
            c = _cam(mov, k)
            g = base / (c["z"] * 1.12)                                       # 12% margin so edges never show
            g = g + torch.tensor([c.get("pan", 0.0), c.get("tilt", 0.0)], device=dev)
            for _ in range(2):                                               # fixed point: depth at the source pixel
                dd = Fn.grid_sample(dep, g.clamp(-1, 1), mode="bilinear", padding_mode="border", align_corners=False)[:, 0, ..., None]
                if c.get("vertigo"):
                    sc = (1 - c["dz"] * focus) / (1 - c["dz"] * dd)
                else:
                    sc = 1 / (1 - c["dz"] * dd * 0.9)
                par = torch.tensor([c["tx"], c["ty"]], device=dev) * (dd - focus) * 2.2
                g = (base / (c["z"] * 1.12) + torch.tensor([c.get("pan", 0.0), c.get("tilt", 0.0)], device=dev)) / sc + par
            fr = Fn.grid_sample(src, g.clamp(-1, 1), mode="bilinear", padding_mode="border", align_corners=False)
            acc = fr if acc is None else acc + fr
        fr = acc / len(subs)
        t = i / FPS                                                          # a breath of handheld
        fr = torch.roll(fr, shifts=(int(round(math.sin(t * 1.3) * 2)), int(round(math.cos(t * 1.1) * 2))), dims=(2, 3))
        p.stdin.write((fr[0].permute(1, 2, 0).clamp(0, 1) * 255).byte().cpu().numpy().tobytes())
    p.stdin.close()
    p.wait()
    return j["out"] if p.returncode == 0 else None


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "worker":
        sys.exit(worker(sys.argv[2]))
    if len(sys.argv) > 2 and sys.argv[1] == "demo":
        out = os.path.join(HERE, "redes_salida", "camara")
        res = clips([{"img": sys.argv[2], "seg": 3, "mov": m, "out": os.path.join(out, f"{m}.mp4")} for m in MOVS])
        print(json.dumps(res, indent=1))
