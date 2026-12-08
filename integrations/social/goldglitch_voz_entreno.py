"""Entrena la voz de EGG con tus grabaciones, gratis en la GPU de Kaggle (2 a 4 horas), y la deja lista para los videos.

  python goldglitch_voz_entreno.py todo      sube las grabaciones, entrena, espera y trae el resultado
  python goldglitch_voz_entreno.py subir     sube redes_voz_entreno\\voz.zip como dataset PRIVADO de Kaggle
  python goldglitch_voz_entreno.py entrenar  lanza el entrenamiento
  python goldglitch_voz_entreno.py estado    en qué va
  python goldglitch_voz_entreno.py traer     espera, descarga el ajuste a modelos_ia\\voz_lora.pt y las muestras

Las grabaciones solo van a un dataset privado de tu cuenta de Kaggle (nunca a GitHub). Sin modelos_ia\\voz_lora.pt la
voz sigue como antes; para volver a la voz anterior basta con borrar o renombrar ese archivo.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import goldglitch_kaggle as K  # noqa: E402

DATA = os.path.join(HERE, "redes_voz_entreno")
WORK = os.path.join(HERE, "redes_salida", "kaggle_voz")
SLUG = "egg-voz-entreno"
DS = "egg-voz-grabaciones"
LORA = os.path.join(HERE, "modelos_ia", "voz_lora.pt")
CB_VERSION = "0.1.7"                                     # same Chatterbox as .venv_voz
FT_COMMIT = "e9816b4e8292ebf49ae59ce55f07c790764faa96"   # chatterbox-finetuning-multilingual (MIT), pinned


def user() -> str:
    return os.environ["KAGGLE_USERNAME"]


def subir() -> None:
    if not os.path.exists(os.path.join(DATA, "voz.zip")):
        raise RuntimeError(f"falta {DATA}\\voz.zip (lo prepara Claude a partir de tus grabaciones)")
    meta = {"title": DS, "id": f"{user()}/{DS}", "licenses": [{"name": "other"}]}
    json.dump(meta, open(os.path.join(DATA, "dataset-metadata.json"), "w", encoding="utf-8"))
    exists = DS in K.kaggle("datasets", "list", "--mine", "-s", DS, check=False)
    if exists:
        out = K.kaggle("datasets", "version", "-p", DATA, "-m", time.strftime("grabaciones %Y-%m-%d %H:%M"))
    else:
        out = K.kaggle("datasets", "create", "-p", DATA)        # private unless --public
    K.log(f"Voz: grabaciones subidas a Kaggle (dataset privado {DS}). {out.strip()[-160:]}")
    for _ in range(40):                                       # Kaggle processes the upload before a notebook can use it
        st = K.kaggle("datasets", "status", f"{user()}/{DS}", check=False).lower()
        if "ready" in st:
            return
        time.sleep(30)
    K.log("Voz: Kaggle sigue procesando las grabaciones; el entrenamiento igual se intenta")


def entrenar(epochs: int = 12, lr: str = "1e-4") -> None:
    d = os.path.join(WORK, "kernel")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    src = open(os.path.join(HERE, "kaggle_voz_kernel.py"), encoding="utf-8").read()
    for k, v in {"__DATASET__": f"{user()}/{DS}", "__CB_VERSION__": CB_VERSION, "__FT_COMMIT__": FT_COMMIT,
                 "__EPOCHS__": str(epochs), "__LR__": lr}.items():
        src = src.replace(k, v)
    open(os.path.join(d, "egg_voz.py"), "w", encoding="utf-8").write(src)
    meta = {"id": f"{user()}/{SLUG}", "title": SLUG, "code_file": "egg_voz.py", "language": "python", "kernel_type": "script",
            "is_private": "true", "enable_gpu": "true", "enable_internet": "true", "dataset_sources": [f"{user()}/{DS}"],
            "competition_sources": [], "kernel_sources": []}
    if os.environ.get("KAGGLE_GPU"):
        meta["machine_shape"] = os.environ["KAGGLE_GPU"]
    json.dump(meta, open(os.path.join(d, "kernel-metadata.json"), "w", encoding="utf-8"), indent=1)
    out = K.kaggle("kernels", "push", "-p", d)
    K.log(f"Voz: entrenamiento lanzado en Kaggle ({epochs} vueltas). {out.strip()[-160:]}")


def estado() -> str:
    return K.kaggle("kernels", "status", f"{user()}/{SLUG}").strip()


def traer(wait_min: int = 480) -> bool:
    t_end = time.time() + wait_min * 60
    st = ""
    while time.time() < t_end:
        st = estado().lower()
        if any(w in st for w in ("complete", "error", "cancel")):
            break
        print(f"  {time.strftime('%H:%M')} {st[-80:]}", flush=True)
        time.sleep(120)
    dl = os.path.join(WORK, "salida")
    shutil.rmtree(dl, ignore_errors=True)
    os.makedirs(dl, exist_ok=True)
    K.kaggle("kernels", "output", f"{user()}/{SLUG}", "-p", dl, check=False)
    if os.path.exists(os.path.join(dl, "log.txt")):
        shutil.copy(os.path.join(dl, "log.txt"), os.path.join(WORK, "ultimo_log.txt"))
    got = os.path.join(dl, "voz_lora.pt")
    if not os.path.exists(got):
        K.log(f"Voz: el entrenamiento no dejó el ajuste ({st[-120:]}). Revisa redes_salida\\kaggle_voz\\ultimo_log.txt")
        return False
    os.makedirs(os.path.dirname(LORA), exist_ok=True)
    if os.path.exists(LORA):
        shutil.copy(LORA, LORA.replace(".pt", "_anterior.pt"))
    shutil.copy(got, LORA)
    mu = os.path.join(HERE, "redes_salida", "voz_muestras")
    os.makedirs(mu, exist_ok=True)
    for f in os.listdir(dl):
        if f.startswith("muestra_"):
            shutil.copy(os.path.join(dl, f), os.path.join(mu, f))
    K.log("Voz: listo. La voz entrenada ya se usa en los videos (modelos_ia\\voz_lora.pt). Muestras en redes_salida\\voz_muestras")
    return True


def main() -> None:
    K.load_env()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "todo"
    try:
        if cmd == "subir":
            subir()
        elif cmd == "entrenar":
            entrenar()
        elif cmd == "estado":
            print(estado())
        elif cmd == "traer":
            traer()
        else:
            subir()
            entrenar()
            print("Entrenando en Kaggle (2 a 4 horas). Puedes dejar esta ventana abierta o cerrarla y luego correr: "
                  "python goldglitch_voz_entreno.py traer")
            time.sleep(300)
            traer()
    except Exception as e:
        K.log(f"Voz: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
