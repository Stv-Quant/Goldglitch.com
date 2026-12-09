"""Kaggle (GPU gratis): entrena la voz de EGG con las grabaciones del dueño. LoRA sobre el modelo de texto→habla de
Chatterbox Multilingual (licencia MIT) para que aprenda su acento y su ritmo, no solo su timbre.

Entrada: el dataset privado __DATASET__ con voz.zip (clips .wav + metadata.csv: file_name, transcription).
Salida (/kaggle/working): voz_lora.pt (el ajuste, ~100 MB), muestra_*.wav y log.txt.
"""
import glob
import os
import re
import subprocess
import sys
import time
import zipfile

W = "/kaggle/working"
LOG = open(os.path.join(W, "log.txt"), "a", encoding="utf-8")


def log(m):
    line = f"[{time.strftime('%H:%M:%S')}] {m}"
    print(line, flush=True)
    LOG.write(line + "\n")
    LOG.flush()


def sh(cmd):
    log("$ " + cmd)
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    LOG.write((p.stdout or "")[-3000:] + (p.stderr or "")[-3000:] + "\n")
    if p.returncode != 0:
        raise RuntimeError(f"falló: {cmd}\n{(p.stderr or '')[-1500:]}")


try:
    sh(f"{sys.executable} -m pip install -q chatterbox-tts==__CB_VERSION__ librosa pandas matplotlib")
    # chatterbox pins torch 2.6; Kaggle's torchvision is built for a newer torch and breaks `transformers` on import.
    # Nothing here needs torchvision, so it goes.
    sh(f"{sys.executable} -m pip uninstall -y -q torchvision")
    sh("git clone -q https://github.com/Ahmed-Ezzat20/chatterbox-finetuning-multilingual.git /kaggle/temp/ft "
       "&& cd /kaggle/temp/ft && git checkout -q __FT_COMMIT__")
    zp = glob.glob("/kaggle/input/**/voz.zip", recursive=True)
    md = glob.glob("/kaggle/input/**/metadata.csv", recursive=True)
    if zp:
        data = "/kaggle/temp/voz"
        zipfile.ZipFile(zp[0]).extractall(data)
    elif md:                                   # Kaggle unpacks uploaded zips by itself
        data = os.path.dirname(md[0])
    else:
        raise RuntimeError("no encontré las grabaciones (voz.zip / metadata.csv) en el dataset")
    n = sum(1 for _ in open(os.path.join(data, "metadata.csv"), encoding="utf-8")) - 1
    log(f"dataset: {n} clips")

    src = open("/kaggle/temp/ft/lora.py", encoding="utf-8").read()
    cfg = {"AUDIO_DATA_DIR": f'"{data}"', "EPOCHS": "__EPOCHS__", "LEARNING_RATE": "__LR__", "WARMUP_STEPS": "50",
           "LORA_RANK": "16", "LORA_ALPHA": "32", "GRADIENT_ACCUMULATION_STEPS": "4", "SAVE_EVERY_N_STEPS": "100000",
           "MAX_AUDIO_LENGTH": "15.0", "CHECKPOINT_DIR": '"/kaggle/temp/ckpt"'}
    for k, v in cfg.items():
        src, c = re.subn(rf"^{k}\s*=.*$", f"{k} = {v}", src, count=1, flags=re.M)
        if not c:
            raise RuntimeError(f"no pude ajustar {k} en lora.py")
    src = src.replace("language_id='ar'", "language_id='es'").replace('language_id: str = "ar"', 'language_id: str = "es"')
    src = src.replace("num_workers = 0 if os.name == 'nt' else 4", "num_workers = 2")
    open("/kaggle/temp/ft/lora_egg.py", "w", encoding="utf-8").write(src)
    t0 = time.time()
    p = subprocess.run(f"cd /kaggle/temp/ft && {sys.executable} lora_egg.py", shell=True, capture_output=True, text=True)
    LOG.write((p.stdout or "")[-20000:] + "\n" + (p.stderr or "")[-8000:] + "\n")
    log(f"entrenamiento terminó en {(time.time() - t0) / 60:.0f} min (código {p.returncode})")
    ad = "/kaggle/temp/ckpt/final_lora_adapter.pt"
    if not os.path.exists(ad):
        cands = sorted(glob.glob("/kaggle/temp/ckpt/**/*.pt", recursive=True), key=os.path.getmtime)
        ad = next((c for c in reversed(cands) if "adapter" in c or "lora" in c), "")
    if not ad:
        raise RuntimeError("el entrenamiento no dejó el ajuste (mira log.txt)")
    import shutil
    shutil.copy(ad, os.path.join(W, "voz_lora.pt"))
    log(f"ajuste guardado: {os.path.getsize(os.path.join(W, 'voz_lora.pt')) / 1e6:.0f} MB")

    # sample lines with and without the adapter, same reference
    sys.path.insert(0, "/kaggle/temp/ft")
    import torch
    import torchaudio
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    import lora_egg as L
    ref = sorted(glob.glob(os.path.join(data, "*.wav")), key=os.path.getsize)[-1]
    lines = ["¡Ey, parce! ¿Vos ya viste lo que dicen los números de este partido? Quedate, que esto está buenísimo.",
             "Mirá, ve: en su casa, Millonarios ganó cuatro de nueve. Y el Cali, de visitante, ganó cuatro de diez.",
             "¿Y qué dice nuestro modelo? Que de cada cien partidos así, el local gana cuarenta y nueve. ¿Vos cómo lo ves?"]
    m = ChatterboxMultilingualTTS.from_pretrained(device="cuda")
    L.load_lora_adapter(m, os.path.join(W, "voz_lora.pt"), device="cuda")
    for i, t in enumerate(lines):
        wav = m.generate(t, language_id="es", audio_prompt_path=ref, exaggeration=0.6, cfg_weight=0.0, temperature=0.7)
        torchaudio.save(os.path.join(W, f"muestra_{i}.wav"), wav.cpu(), m.sr)
    log("muestras listas")
except Exception as e:
    log(f"ERROR: {e}")
    raise
