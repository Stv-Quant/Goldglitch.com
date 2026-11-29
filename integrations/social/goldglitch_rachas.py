"""EGG · rachas reales de los equipos que juegan hoy, calculadas con el historial local del SQPC (data/sqpc.db).

Para cada equipo de los partidos del día (los picks de 80%+), mira sus últimos partidos de liga y detecta:
  gana · invicto · pierde (mala racha) · sin_ganar · marca · valla (sin recibir) · sequia (sin marcar)
  over (3+ goles en X de los últimos 10) · ambos (marcan los dos en X de 10) · goleador (goles en los últimos 5)
Cada racha trae el texto exacto que puede decir el video. Nada se inventa: si no hay historial, no hay racha.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATHS = [os.environ.get("SQPC_DB") or "", os.path.join(HERE, "data", "sqpc.db"),
            os.path.join(HERE, "..", "..", "data", "sqpc.db")]
NOMBRE = {
    "gana": "partidos ganados seguidos", "invicto": "partidos seguidos sin perder", "pierde": "derrotas seguidas",
    "sin_ganar": "partidos seguidos sin ganar", "marca": "partidos seguidos marcando", "valla": "partidos seguidos sin recibir gol",
    "sequia": "partidos seguidos sin marcar",
}
MINIMO = {"gana": 3, "invicto": 5, "pierde": 3, "sin_ganar": 5, "marca": 6, "valla": 3, "sequia": 2}
MALAS = {"pierde", "sin_ganar", "sequia"}


def _db() -> str | None:
    return next((p for p in DB_PATHS if p and os.path.exists(p)), None)


def _hist(c, team: str, before: str, n: int = 40) -> list[tuple[int, int]]:
    rows = c.execute("SELECT home, away, hg, ag FROM matches WHERE (home = ? OR away = ?) AND date < ? AND hg IS NOT NULL "
                     "AND ag IS NOT NULL ORDER BY date DESC LIMIT ?", (team, team, before, n)).fetchall()
    return [(int(hg), int(ag)) if h == team else (int(ag), int(hg)) for h, a, hg, ag in rows]


def _run(h, ok) -> int:
    n = 0
    for x in h:
        if not ok(x):
            break
        n += 1
    return n


def compute(upcoming: list[dict], limit: int = 30) -> list[dict]:
    """Streaks of the teams in `upcoming` (feed rows with home/away/league/kickoffAt/p). Strongest first."""
    path = _db()
    if not path:
        return []
    before = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    out: list[dict] = []
    try:
        c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=20)
    except sqlite3.Error:
        return []
    try:
        seen = set()
        for u in [r for r in upcoming if r.get("sport", "football") == "football"][:40]:
            for team, rival in ((u["home"], u["away"]), (u["away"], u["home"])):
                if team in seen:
                    continue
                seen.add(team)
                h = _hist(c, team, before)
                if len(h) < 5:
                    continue
                base = {"equipo": team, "rival": rival, "partido": f"{u['home']} vs {u['away']}", "league": u.get("league"),
                        "kickoffAt": u.get("kickoffAt"), "p": u.get("p"), "label": u.get("label"), "matchId": u.get("matchId")}
                tests = {"gana": lambda x: x[0] > x[1], "invicto": lambda x: x[0] >= x[1], "pierde": lambda x: x[0] < x[1],
                         "sin_ganar": lambda x: x[0] <= x[1], "marca": lambda x: x[0] > 0, "valla": lambda x: x[1] == 0,
                         "sequia": lambda x: x[0] == 0}
                for tipo, ok in tests.items():
                    n = _run(h, ok)
                    if n >= MINIMO[tipo]:
                        out.append(base | {"tipo": tipo, "n": n, "ventana": n, "mala": tipo in MALAS,
                                           "texto": f"{n} {NOMBRE[tipo]}"})
                last10 = h[:10]
                over = sum(a + b > 2 for a, b in last10)
                if len(last10) >= 8 and over >= 7:
                    out.append(base | {"tipo": "over", "n": over, "ventana": len(last10), "mala": False,
                                       "texto": f"{over} de sus últimos {len(last10)} partidos con 3 goles o más"})
                btts = sum(a > 0 and b > 0 for a, b in last10)
                if len(last10) >= 8 and btts >= 7:
                    out.append(base | {"tipo": "ambos", "n": btts, "ventana": len(last10), "mala": False,
                                       "texto": f"{btts} de sus últimos {len(last10)} partidos con gol de los dos equipos"})
                gf5 = sum(a for a, _ in h[:5])
                if gf5 >= 12:
                    out.append(base | {"tipo": "goleador", "n": gf5, "ventana": 5, "mala": False,
                                       "texto": f"{gf5} goles en sus últimos 5 partidos"})
    finally:
        c.close()
    weight = lambda x: x["n"] / (1.6 if x["tipo"] in ("invicto", "marca", "sin_ganar") else 1.0)
    return sorted(out, key=weight, reverse=True)[:limit]


if __name__ == "__main__":
    import json
    import sys
    rows = json.load(open(sys.argv[1], encoding="utf-8")) if len(sys.argv) > 1 else []
    print(json.dumps(compute(rows), ensure_ascii=False, indent=1))
