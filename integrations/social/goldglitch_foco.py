"""El foco del día: los días de Champions League todo el contenido del día habla de la Champions; cuando terminan
sus partidos (la noche en Colombia), el contenido pasa a la Liga BetPlay y las demás ligas.

    foco(partidos, ahora) → {"modo": "champions" | "noche" | "normal", "fin": "17:15", "texto": instrucción}
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=-5))
UCL = re.compile(r"champions|\bucl\b|liga de campeones", re.I)
COL = re.compile(r"betplay|colombi|liga dimayor|primera a", re.I)
CIERRE_H = 2.5            # a Champions match is over ~2 h 15 min after kickoff (plus margin for the reactions)


def es_champions(r: dict) -> bool:
    return bool(UCL.search(str(r.get("league") or r.get("competicion") or r.get("competition") or "")))


def es_colombia(r: dict) -> bool:
    return bool(COL.search(str(r.get("league") or r.get("competicion") or "")))


def _ko(r: dict) -> datetime | None:
    try:
        return datetime.fromtimestamp(float(r["kickoffAt"]) / 1000, TZ)
    except (KeyError, TypeError, ValueError):
        return None


def foco(partidos: list[dict] | None, ahora: datetime | None = None) -> dict:
    ahora = (ahora or datetime.now(TZ)).astimezone(TZ)
    hoy = [r for r in partidos or [] if isinstance(r, dict) and (k := _ko(r)) and k.date() == ahora.date()]
    ucl = [r for r in hoy if es_champions(r)]
    if not ucl:
        return {"modo": "normal", "fin": "", "texto": ""}
    fin = max(_ko(r) for r in ucl) + timedelta(hours=CIERRE_H)
    noche = [r for r in hoy if not es_champions(r) and _ko(r) >= fin - timedelta(hours=1)]
    nombres = ", ".join(f"{r.get('home')} vs {r.get('away')}" for r in ucl[:8])
    if ahora < fin:
        return {"modo": "champions", "fin": fin.strftime("%H:%M"), "partidos": len(ucl),
                "texto": (f"HOY HAY CHAMPIONS LEAGUE ({nombres}). Hasta las {fin:%H:%M} (hora de Colombia) TODO el contenido "
                          f"es de la Champions: previas, datos, debates y reacciones de esos partidos. Desde las {fin:%H:%M}, "
                          "en la noche, el contenido pasa a la Liga BetPlay y las otras ligas que juegan de noche"
                          + (f" ({', '.join(str(r.get('home')) + ' vs ' + str(r.get('away')) for r in noche[:4])})" if noche else "")
                          + ". Marca cada historia con su franja: 'dia' (Champions) o 'noche' (las demás ligas).")}
    return {"modo": "noche", "fin": fin.strftime("%H:%M"), "partidos": len(ucl),
            "texto": (f"La Champions de hoy ya terminó ({nombres}): una reacción a sus resultados todavía sirve, pero el "
                      "contenido de la noche es de la Liga BetPlay y las otras ligas que juegan esta noche o mañana.")}


def franja(hhmm: str, f: dict) -> str:
    """Which part of a Champions day an HH:MM slot falls in ('dia' / 'noche'); '' on normal days."""
    if f.get("modo") == "normal" or not f.get("fin") or not re.fullmatch(r"\d{2}:\d{2}", str(hhmm or "")):
        return ""
    return "dia" if hhmm < f["fin"] else "noche"


def ordenar(partidos: list[dict], f: dict, hhmm: str | None = None) -> list[dict]:
    """Matches in the order the focus asks for: Champions first by day, Colombia first at night."""
    fr = franja(hhmm, f) if hhmm else ("dia" if f.get("modo") == "champions" else "noche" if f.get("modo") == "noche" else "")
    if fr == "dia":
        return [r for r in partidos if es_champions(r)] + [r for r in partidos if not es_champions(r)]
    if fr == "noche":
        rest = [r for r in partidos if not es_champions(r)]
        return [r for r in rest if es_colombia(r)] + [r for r in rest if not es_colombia(r)] + [r for r in partidos if es_champions(r)]
    return list(partidos)
