"""Guarda el token de Claude Code en el .env de esta carpeta y comprueba que funciona.

Uso: guardar_token_claude.bat (pide el token, lo escribe como CLAUDE_CODE_OAUTH_TOKEN=... y prueba una llamada).
El token nunca sale de este PC.
"""
from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.path.join(HERE, ".env")
KEY = "CLAUDE_CODE_OAUTH_TOKEN"


def limpiar(t: str) -> str:
    t = t.strip().strip('"').strip("'").strip()
    if t.startswith(KEY + "="):
        t = t[len(KEY) + 1:]
    return re.sub(r"\s+", "", t)                 # a token pasted across two lines comes back whole


def escribir(token: str) -> None:
    lineas: list[str] = []
    if os.path.exists(ENV):
        with open(ENV, encoding="utf-8-sig") as f:
            lineas = [l.rstrip("\r\n") for l in f if not l.strip().startswith(KEY + "=")]
    while lineas and not lineas[-1].strip():
        lineas.pop()
    lineas.append(f"{KEY}={token}")
    with open(ENV, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lineas) + "\n")


def probar() -> bool:
    os.environ[KEY] = leer() or ""
    sys.path.insert(0, HERE)
    import goldglitch_claude_cli as c
    try:
        if os.path.exists(c.LOGIN_ALERT):
            os.remove(c.LOGIN_ALERT)
        out = c.run("Responde solo: ok", "Responde solo: ok", timeout=120)
        print("Respuesta de Claude:", str(out).strip()[:80])
        return True
    except Exception as e:                       # noqa: BLE001
        print("Falló la prueba:", str(e)[:400])
        return False


def leer() -> str | None:
    try:
        with open(ENV, encoding="utf-8-sig") as f:
            for l in f:
                if l.strip().startswith(KEY + "="):
                    return l.split("=", 1)[1].strip()
    except OSError:
        pass
    return None


def main() -> int:
    print(f"Archivo .env: {ENV}")
    if os.environ.get(KEY) and os.environ.get(KEY) != leer():
        print("Aviso: Windows tiene otra variable CLAUDE_CODE_OAUTH_TOKEN; el .env tendrá prioridad.")
    t = limpiar(input("Pega aquí el token (empieza por sk-ant-) y pulsa Enter: "))
    if not t.startswith("sk-ant-") or len(t) < 40:
        print("Eso no parece un token de Claude Code (debe empezar por sk-ant- y ser largo). No se guardó nada.")
        return 1
    escribir(t)
    print(f"Guardado en .env ({len(t)} caracteres, termina en ...{t[-4:]}).")
    ok = probar()
    print("\nLISTO: los agentes vuelven a publicar en el próximo ciclo (máx. 15 min)." if ok else
          "\nEl token quedó guardado pero Claude lo rechazó: genera uno nuevo con setup-token y vuelve a correr esto.")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
