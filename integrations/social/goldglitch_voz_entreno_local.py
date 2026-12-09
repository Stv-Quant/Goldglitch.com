"""Entrena la voz de EGG en tu propia PC (RTX 3050 de 4 GB): sin fila de Kaggle, solo más lento.

  .venv_voz\\Scripts\\python goldglitch_voz_entreno_local.py todo       prepara, entrena y deja la muestra
  ...                                     preparar   corta tus frases en "fichas" que el modelo entiende (CPU, ~15 min)
  ...                                     entrenar   entrena el ajuste en la tarjeta gráfica (1 a 3 horas)
  ...                                     muestra    3 frases con la voz entrenada en redes_salida\\voz_muestras

Qué hace: el modelo de texto→habla de Chatterbox Multilingual (MIT) aprende de tus 393 frases a decir el español
como tú (acento, ritmo, emoción). Solo se entrena un ajuste pequeño (LoRA) encima del modelo, en media precisión y
con "gradient checkpointing" para que quepa en 4 GB. El resultado es modelos_ia\\voz_lora.pt, el mismo archivo que
usa goldglitch_voz_worker.py: si existe, los videos salen con la voz entrenada; si lo borras, todo vuelve a como era.
Se puede cortar y volver a correr: guarda el avance al final de cada vuelta y sigue desde ahí.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "redes_voz_entreno")
CACHE = os.path.join(DATA, "fichas.pt")
CKPT = os.path.join(DATA, "avance.pt")
LORA = os.path.join(HERE, "modelos_ia", "voz_lora.pt")
LOG = os.path.join(HERE, "redes_salida", "voz_entreno.log")

EPOCHS = int(os.environ.get("VOZ_EPOCAS", "6"))
LR = float(os.environ.get("VOZ_LR", "1e-4"))
RANK, ALPHA = 16, 32
ACCUM = 4
TARGETS = ("q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj")
VAL = 12


def log(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


# ── 1. fichas: text tokens, speech tokens and the speaker conditioning of every clip ──────────────────────────────
def preparar() -> None:
    import csv
    import librosa
    import numpy as np
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS, punc_norm
    from chatterbox.models.s3tokenizer import S3_SR

    src = os.path.join(DATA, "voz")
    if not os.path.exists(os.path.join(src, "metadata.csv")):
        zp = os.path.join(DATA, "voz.zip")
        if not os.path.exists(zp):
            raise RuntimeError(f"falta {zp}")
        zipfile.ZipFile(zp).extractall(src)
    rows = list(csv.DictReader(open(os.path.join(src, "metadata.csv"), encoding="utf-8")))
    rows = rows[:int(os.environ.get("VOZ_MAX_FICHAS", "100000"))]
    log(f"preparar: {len(rows)} frases; cargando el modelo en la CPU (la tarjeta queda libre)")
    m = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    hp = m.t3.hp
    out = []
    for k, r in enumerate(rows):
        wav16, _ = librosa.load(os.path.join(src, r["file_name"]), sr=S3_SR)
        wav16, _ = librosa.effects.trim(wav16, top_db=40)
        if len(wav16) < S3_SR:
            continue
        txt = m.tokenizer.text_to_tokens(punc_norm(r["transcription"]), language_id="es")[0].long()
        txt = torch.cat([torch.tensor([hp.start_text_token]), txt, torch.tensor([hp.stop_text_token])])
        sp, _ = m.s3gen.tokenizer.forward([wav16])
        sp = torch.atleast_2d(sp)[0].long()
        sp = sp[sp < hp.start_speech_token]                          # only real speech codes, never the special ids
        prompt, _ = m.s3gen.tokenizer.forward([wav16[:m.ENC_COND_LEN]], max_len=hp.speech_cond_prompt_len)
        spk = torch.from_numpy(m.ve.embeds_from_wavs([wav16], sample_rate=S3_SR)).mean(0)
        out.append({"text": txt, "speech": sp, "prompt": torch.atleast_2d(prompt)[0].long(), "spk": spk.float(),
                    "file": r["file_name"]})
        if k % 25 == 0:
            log(f"preparar: {k + 1}/{len(rows)}")
    torch.save({"hp": {"start_speech": hp.start_speech_token, "stop_speech": hp.stop_speech_token}, "fichas": out}, CACHE)
    log(f"preparar: listo, {len(out)} fichas en {CACHE}")


# ── 2. LoRA on the transformer of T3 ─────────────────────────────────────────────────────────────────────────────
def add_lora(tfmr, device):
    import torch
    import torch.nn as nn

    class Lora(nn.Module):
        def __init__(self, fin: int, fout: int):
            super().__init__()
            self.lora_A = nn.Parameter(torch.randn(RANK, fin, device=device) / math.sqrt(RANK))
            self.lora_B = nn.Parameter(torch.zeros(fout, RANK, device=device))

        def forward(self, x):
            return ((x.float() @ self.lora_A.T) @ self.lora_B.T) * (ALPHA / RANK)

    layers = {}
    for name, mod in tfmr.named_modules():
        if isinstance(mod, nn.Linear) and name.split(".")[-1] in TARGETS:
            lo = Lora(mod.in_features, mod.out_features)
            layers[name] = lo
            orig = mod.forward
            mod.forward = (lambda o, l: (lambda x: o(x) + l(x).to(x.dtype)))(orig, lo)
    return layers


def save_lora(layers: dict, path: str) -> None:
    import torch
    torch.save({"lora_config": {"rank": RANK, "alpha": ALPHA, "dropout": 0.0, "target_modules": list(TARGETS)},
                "lora_weights": {n: {"lora_A": l.lora_A.detach().cpu(), "lora_B": l.lora_B.detach().cpu()}
                                 for n, l in layers.items()}}, path)


# ── 3. training ──────────────────────────────────────────────────────────────────────────────────────────────────
def entrenar() -> None:
    import gc
    import torch
    import torch.nn.functional as F
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    from chatterbox.models.t3.modules.cond_enc import T3Cond

    if not os.path.exists(CACHE):
        preparar()
    pack = torch.load(CACHE)
    fichas, sp_hp = pack["fichas"], pack["hp"]
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    dt = torch.bfloat16 if dev == "cpu" or torch.cuda.is_bf16_supported() else torch.float16
    log(f"entrenar: {len(fichas)} fichas, {EPOCHS} vueltas, en {dev} "
        f"({torch.cuda.get_device_name(0) if dev == 'cuda' else 'sin tarjeta: será MUY lento'})")
    m = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    t3 = m.t3
    del m
    gc.collect()
    t3 = t3.to(dtype=dt).to(dev)
    for p in t3.parameters():
        p.requires_grad_(False)
    t3.tfmr.config.use_cache = False
    # non-reentrant: the frozen base has no grads, the LoRA layers inside still must get theirs
    t3.tfmr.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    t3.train()
    layers = add_lora(t3.tfmr, dev)
    params = [p for l in layers.values() for p in (l.lora_A, l.lora_B)]
    opt = torch.optim.AdamW(params, lr=LR, weight_decay=0.0)
    rng = random.Random(7)
    order = list(range(len(fichas)))
    rng.shuffle(order)
    val, train = order[:VAL], order[VAL:]
    total = EPOCHS * math.ceil(len(train) / ACCUM)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / 30) * 0.5 * (1 + math.cos(math.pi * min(s, total) / total)))
    ep0, best = 0, 1e9
    if os.path.exists(CKPT):
        ck = torch.load(CKPT)
        for n, w in ck["lora"].items():
            layers[n].lora_A.data.copy_(w["lora_A"])
            layers[n].lora_B.data.copy_(w["lora_B"])
        opt.load_state_dict(ck["opt"])
        sched.load_state_dict(ck["sched"])
        ep0, best = ck["epoch"] + 1, ck["best"]
        log(f"entrenar: sigo desde la vuelta {ep0 + 1}")

    def step_loss(i: int, j: int):
        """Clip i spoken with the voice conditioning of another clip j (the model learns to say anything like you)."""
        a, b = fichas[i], fichas[j]
        sp = a["speech"][:600]
        inp = torch.cat([torch.tensor([sp_hp["start_speech"]]), sp])[None].to(dev)
        tgt = torch.cat([sp, torch.tensor([sp_hp["stop_speech"]])])[None].to(dev)
        txt = a["text"][None].to(dev)
        cond = T3Cond(speaker_emb=b["spk"][None].to(dev, dt), cond_prompt_speech_tokens=b["prompt"][None].to(dev),
                      emotion_adv=0.5 * torch.ones(1, 1, 1, device=dev, dtype=dt))
        out = t3.forward(t3_cond=cond, text_tokens=txt, text_token_lens=torch.tensor([txt.size(1)], device=dev),
                         speech_tokens=inp, speech_token_lens=torch.tensor([inp.size(1)], device=dev), training=True)
        return F.cross_entropy(out.speech_logits[0].float(), tgt[0])

    def evaluar() -> float:
        with torch.no_grad():
            return sum(step_loss(i, val[(k + 1) % len(val)]).item() for k, i in enumerate(val)) / len(val)

    log(f"entrenar: error de partida {evaluar():.3f} (más bajo = habla más como tú)")
    t0 = time.time()
    for ep in range(ep0, EPOCHS):
        rng.shuffle(train)
        run, n = 0.0, 0
        for k, i in enumerate(train):
            loss = step_loss(i, rng.choice(train))
            (loss / ACCUM).backward()
            run, n = run + loss.item(), n + 1
            if (k + 1) % ACCUM == 0 or k == len(train) - 1:
                torch.nn.utils.clip_grad_norm_(params, 1.0)
                opt.step()
                sched.step()
                opt.zero_grad(set_to_none=True)
            if (k + 1) % 50 == 0:
                done = (ep - ep0) * len(train) + k + 1
                left = (time.time() - t0) / done * ((EPOCHS - ep0) * len(train) - done) / 60
                log(f"vuelta {ep + 1}/{EPOCHS} · frase {k + 1}/{len(train)} · error {run / n:.3f} · faltan ~{left:.0f} min")
                run, n = 0.0, 0
        v = evaluar()
        log(f"vuelta {ep + 1}/{EPOCHS} terminada · error en frases de control {v:.3f}")
        if v < best:
            best = v
            os.makedirs(os.path.dirname(LORA), exist_ok=True)
            if os.path.exists(LORA) and not os.path.exists(LORA.replace(".pt", "_antes_de_entrenar.pt")):
                os.replace(LORA, LORA.replace(".pt", "_antes_de_entrenar.pt"))
            save_lora(layers, LORA)
            log(f"guardé la mejor voz hasta ahora en {LORA}")
        torch.save({"lora": {nm: {"lora_A": l.lora_A.detach().cpu(), "lora_B": l.lora_B.detach().cpu()}
                             for nm, l in layers.items()},
                    "opt": opt.state_dict(), "sched": sched.state_dict(), "epoch": ep, "best": best}, CKPT)
    log(f"entrenar: terminado en {(time.time() - t0) / 60:.0f} min")


# ── 4. sample with the real voice worker ─────────────────────────────────────────────────────────────────────────
def muestra() -> None:
    import subprocess
    outd = os.path.join(HERE, "redes_salida", "voz_muestras")
    os.makedirs(outd, exist_ok=True)
    lines = ["¡Ey, parce! ¿Vos ya viste lo que dicen los números de este partido? Quedate, que esto está buenísimo.",
             "Mirá, ve: en su casa, Millonarios ganó cuatro de nueve. Y el Cali, de visitante, ganó cuatro de diez.",
             "¿Y qué dice nuestro modelo? Que de cada cien partidos así, el local gana cuarenta y nueve. ¿Vos cómo lo ves?"]
    spec = {"jobs": [{"text": t, "path": os.path.join(outd, f"muestra_{i + 1}.wav")} for i, t in enumerate(lines)],
            "ref": os.path.join(HERE, "voz_referencia.wav"), "lora": LORA, "exaggeration": 0.6, "cfg": 0.0, "temperature": 0.7}
    p = os.path.join(DATA, "muestra.json")
    json.dump(spec, open(p, "w", encoding="utf-8"), ensure_ascii=False)
    subprocess.run([sys.executable, os.path.join(HERE, "goldglitch_voz_worker.py"), p], check=True)
    log(f"muestra: lista en {outd}")


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "todo"
    try:
        if cmd == "preparar":
            preparar()
        elif cmd == "entrenar":
            entrenar()
        elif cmd == "muestra":
            muestra()
        else:
            if not os.path.exists(CACHE):
                preparar()
            entrenar()
            muestra()
    except Exception as e:
        import traceback
        log(f"ERROR: {e}\n{traceback.format_exc()[-2500:]}")
        sys.exit(1)


if __name__ == "__main__":
    main()
