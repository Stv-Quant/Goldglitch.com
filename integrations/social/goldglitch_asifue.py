"""ASÍ FUE EN DATOS: the match that just ended, told in data with the previa look (score, goals, who dominated, the
curious fact, what the model said before). Data: ESPN's public match summary; the model's numbers: the 1-X-2 the
site published before kickoff (cached from the feed while the match was upcoming).

    pick(facts, now, shown) -> (match, data) | None      scenes(data) -> [(html, secs, fx, voice)]      caption(data)
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta

import goldglitch_previa as PV

HERE = os.path.dirname(os.path.abspath(__file__))
X12 = os.path.join(HERE, "redes_x12.json")
SLUGS = (("uefa.champions", "Champions League"), ("col.1", "Liga BetPlay"), ("esp.1", "LaLiga"), ("eng.1", "Premier League"),
         ("ita.1", "Serie A"), ("ger.1", "Bundesliga"), ("fra.1", "Ligue 1"), ("uefa.europa", "Europa League"),
         ("conmebol.libertadores", "Copa Libertadores"), ("por.1", "Liga Portugal"), ("ned.1", "Eredivisie"),
         ("mex.1", "Liga MX"), ("bra.1", "Brasileirão"), ("arg.1", "Liga Argentina"), ("usa.1", "MLS"),
         ("uefa.europa.conf", "Conference League"))


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"user-agent": "egg-redes/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)


def remember(facts: dict) -> None:
    """Keep the model's pre-match 1-X-2 of every upcoming match for three days (after kickoff the feed drops it)."""
    try:
        cache = json.load(open(X12, encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    now = time.time()
    for r in (facts or {}).get("upcoming") or []:
        if isinstance(r, dict) and isinstance(r.get("x12"), list) and len(r["x12"]) == 3:
            cache[PV.norm(f"{r.get('home')}|{r.get('away')}")] = {"x12": r["x12"], "t": now}
    cache = {k: v for k, v in cache.items() if now - v.get("t", 0) < 3 * 86400}
    try:
        json.dump(cache, open(X12, "w", encoding="utf-8"))
    except OSError:
        pass


def _x12(home: str, away: str) -> list | None:
    try:
        cache = json.load(open(X12, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    k = PV.norm(f"{home}|{away}")
    if k in cache:
        return cache[k]["x12"]
    h, a = PV.norm(home), PV.norm(away)
    for key, v in cache.items():
        kh, _, ka = key.partition("|")
        if (h in kh or kh in h) and (a in ka or ka in a):
            return v["x12"]
    return None


def finished_today(now: datetime) -> list[dict]:
    out = []
    days = {now.strftime("%Y%m%d"), (now + timedelta(hours=5)).strftime("%Y%m%d")}   # ESPN dates are UTC-ish
    for slug, name in SLUGS:
        for day in days:
            try:
                sb = _get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard?dates={day}")
            except Exception:
                continue
            for ev in sb.get("events") or []:
                comp = (ev.get("competitions") or [{}])[0]
                st = (comp.get("status") or ev.get("status") or {}).get("type") or {}
                if not st.get("completed"):
                    continue
                sides = {c.get("homeAway"): c for c in comp.get("competitors") or []}
                if "home" not in sides or "away" not in sides:
                    continue
                try:
                    end = datetime.fromisoformat(ev["date"].replace("Z", "+00:00")) + timedelta(hours=2)
                except (KeyError, ValueError):
                    continue
                if not (now - timedelta(hours=14) < end.astimezone(now.tzinfo) <= now):
                    continue
                out.append({"id": str(ev["id"]), "slug": slug, "liga": name,
                            "home": sides["home"]["team"]["displayName"], "away": sides["away"]["team"]["displayName"],
                            "hs": int(float(sides["home"].get("score") or 0)), "as": int(float(sides["away"].get("score") or 0))})
    seen, uniq = set(), []
    for m in out:
        if m["id"] not in seen:
            seen.add(m["id"])
            uniq.append(m)
    return uniq


def detail(m: dict) -> dict | None:
    try:
        d = _get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{m['slug']}/summary?event={m['id']}")
    except Exception:
        return None
    stats = {}
    for t in (d.get("boxscore") or {}).get("teams") or []:
        side = "home" if t.get("homeAway") == "home" else "away" if t.get("homeAway") == "away" else None
        name = (t.get("team") or {}).get("displayName")
        side = side or ("home" if name == m["home"] else "away")
        s = {x.get("name"): x.get("displayValue") for x in t.get("statistics") or []}
        num = lambda k: float(str(s.get(k) or 0).replace("%", "") or 0)
        stats[side] = {"pos": num("possessionPct"), "tiros": num("totalShots"), "arco": num("shotsOnTarget"),
                       "corners": num("wonCorners"), "faltas": num("foulsCommitted"), "pases": num("accuratePasses"),
                       "atajadas": num("saves")}
    if "home" not in stats or "away" not in stats:
        return None
    goles, rojas = [], []
    for e in d.get("keyEvents") or []:
        ty = ((e.get("type") or {}).get("text") or "").lower()
        who = ", ".join(p.get("athlete", {}).get("displayName", "") for p in e.get("participants") or [] if p.get("athlete"))
        team = (e.get("team") or {}).get("displayName") or ""
        side = "home" if team == m["home"] else "away"
        minute = (e.get("clock") or {}).get("displayValue") or ""
        if e.get("scoringPlay") or ty.startswith("goal"):
            goles.append({"min": minute.replace("'", ""), "quien": who.split(",")[0].strip(), "lado": side,
                          "pen": "penal" in ty or "penalty" in ty, "propia": "own" in ty})
        elif "red" in ty:
            rojas.append({"min": minute.replace("'", ""), "quien": who.split(",")[0].strip(), "lado": side})
    return {**m, "stats": stats, "goles": goles, "rojas": rojas, "x12": _x12(m["home"], m["away"])}


def pick(facts: dict, now: datetime, shown: set[str] | None = None) -> dict | None:
    """The biggest match that ended in the last hours and has not been told yet (Champions by day on Champions
    days, Colombia at night)."""
    import goldglitch_foco as F
    import goldglitch_social_render2 as V
    shown = shown or set()
    cands = [m for m in finished_today(now) if f"asifue:{m['id']}" not in shown]
    fo = F.foco((facts or {}).get("upcoming") or [], now)
    fr = F.franja(now.strftime("%H:%M"), fo)
    fame = lambda m: sum(f in (m["home"] + " " + m["away"]).lower() for f in V.FAMOUS)
    pri = lambda m: (0 if (m["slug"] == "uefa.champions" and fr != "noche") or (m["slug"] == "col.1" and fr == "noche") else 1,
                     -fame(m), -(m["hs"] + m["as"]))
    for m in sorted(cands, key=pri)[:5]:
        d = detail(m)
        if d:
            return d
    return None


FEM = {"juventus", "roma", "lazio", "fiorentina", "atalanta", "real sociedad", "sampdoria", "salernitana", "cremonese",
       "equidad", "union berlin", "real union"}
SIN = {"millonarios", "boca juniors", "river plate", "independiente medellin", "independiente santa fe", "aguilas doradas",
       "jaguares", "tigres", "pumas", "rayados", "chivas", "xolos", "bayern munich", "manchester city", "manchester united"}


def el(team: str, prep: str = "") -> str:
    """'el Arsenal' / 'al Arsenal' / 'la Juventus' / 'a la Roma' / 'Millonarios': how people say a club's name."""
    n = PV.norm(team)
    if n in SIN or any(n.startswith(x) for x in ("seleccion",)):
        return f"{prep + ' ' if prep else ''}{team}"
    if n in FEM:
        return f"{prep + ' ' if prep else ''}la {team}"
    short = {"real madrid": "Madrid", "atletico madrid": "Atlético", "fc barcelona": "Barça", "barcelona": "Barça",
             "paris saint germain": "PSG", "internazionale": "Inter", "borussia dortmund": "Dortmund"}.get(n, team)
    return ("al " if prep == "a" else f"{prep} el " if prep else "el ") + short


_U = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece",
      "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós",
      "veintitrés", "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve"]
_D = {3: "treinta", 4: "cuarenta", 5: "cincuenta", 6: "sesenta", 7: "setenta", 8: "ochenta", 9: "noventa"}


def palabras(n: int) -> str:
    """4 → 'cuatro', 49 → 'cuarenta y nueve': the voice reads '4 a 2' as 'cuarenta y dos' otherwise."""
    if n < 30:
        return _U[n]
    if n < 100:
        return _D[n // 10] + ("" if n % 10 == 0 else " y " + _U[n % 10])
    return "cien" if n == 100 else str(n)


def hablar(t: str) -> str:
    t = re.sub(r"(\d+)\+(\d+)", lambda m: f"{m.group(1)} más {m.group(2)}", t)
    return re.sub(r"(?<![\d,.])(\d{1,3})(?!\d|[.,]\d)", lambda m: palabras(int(m.group(1))), t)


def cap(x: str) -> str:
    return x[:1].upper() + x[1:]


def _mins(g: dict) -> int:
    try:
        return int(str(g["min"]).split("+")[0])
    except ValueError:
        return 99


def charla_goles(d: dict) -> str:
    """The goals told as a story, not a list: early goal, braces, a goal-fest first half, a late winner."""
    gs, H, A = d["goles"], d["home"], d["away"]
    team = lambda g: H if g["lado"] == "home" else A
    who = {}
    for g in gs:
        who[g["quien"]] = who.get(g["quien"], 0) + 1
    parts = []
    f = gs[0]
    if _mins(f) <= 5:
        parts.append(f"Arrancó a mil: al minuto {f['min']} ya había gol, de {f['quien']}.")
    else:
        parts.append(f"El primero llegó al minuto {f['min']}, de {f['quien']}, para {el(team(f))}.")
    if len(gs) > 1 and _mins(gs[1]) - _mins(f) <= 4:
        parts.append(f"Y casi sin respirar, {gs[1]['quien']} metió el segundo.")
    dob = [n for n, c in who.items() if c >= 2]
    if dob:
        parts.append(f"{dob[0].split()[-1]} se fue con {'triplete' if who[dob[0]] >= 3 else 'doblete'}.")
    first_half = [g for g in gs if _mins(g) <= 45]
    if len(gs) >= 4 and len(first_half) == len(gs):
        parts.append(f"¿Y sabés qué es lo más loco? Los {len(gs)} goles fueron en el primer tiempo.")
    last = gs[-1]
    if len(gs) > 1 and ("+" in str(last["min"]) or _mins(last) >= 85):
        parts.append(f"Y el último, {last['quien']}, en el {'descuento' if '+' in str(last['min']) else 'cierre'}: {last['min']}.")
    if d["rojas"]:
        parts.append(f"Ojo, que hubo {'un expulsado' if len(d['rojas']) == 1 else str(len(d['rojas'])) + ' expulsados'}.")
    return " ".join(parts[:4])


def scenes(d: dict, safe: bool = False) -> list[tuple[str, float, str, str]]:
    V = PV._V()
    H, A, hs, as_ = d["home"], d["away"], d["hs"], d["as"]
    sh, sa = d["stats"]["home"], d["stats"]["away"]
    ch, ca = V.club_colors(H)[0], V.club_colors(A)[0]
    if abs(int(ch[1:3], 16) - int(ca[1:3], 16)) < 30 and abs(int(ch[3:5], 16) - int(ca[3:5], 16)) < 30:
        ca = "#6fa8ff"
    import re as _re
    fix = lambda t: _re.sub(r"(^|[.!?]\s+|¿|¡)([a-záéíóúñ])", lambda m: m.group(1) + m.group(2).upper(), t)
    P = lambda kick, title, body, cap_: PV.page(H, A, kick, title, body, fix(cap_), safe=safe)
    k = PV.norm(H + A)
    win = H if hs > as_ else A if as_ > hs else None
    lose = A if win == H else H if win == A else None
    out = []
    marc = f"{max(hs, as_)} a {min(hs, as_)}"
    goals = hs + as_
    donde = " y de visitante" if win == A else ""
    if win:
        hook = PV._pick(k + "af", [
            f"¡Qué partidazo, parce! {el(win)} le ganó {marc} {el(lose, 'a')}{donde}. Vení te cuento cómo fue, que esto tuvo de todo.",
            f"¿Viste lo {'del ' + el(win)[3:] if el(win).startswith('el ') else 'de ' + el(win)}? {marc} {'y de visitante' if win == A else 'en casa'}. Te lo cuento con datos, que hay cosas que nadie dijo.",
        ]) if goals >= 4 else PV._pick(k + "af", [
            f"{el(win)} le ganó {marc} {el(lose, 'a')}{donde}. Pero ojo, que el marcador no cuenta toda la historia.",
            f"Se acabó: {el(win)} {marc} {el(lose)}. Vamos a ver si fue justo, con los números en la mano."])
    else:
        hook = PV._pick(k + "af", [f"{el(H)} y {el(A)} empataron {hs} a {as_}. ¿Quién mereció más? Mirá, que los números dicen algo.",
                                   f"Empate {hs} a {as_} entre {el(H)} y {el(A)}. Pero quedate, que hay un dato que cambia todo."])
    x0 = [p for p in (d.get("x12") or []) if p is not None]
    real0 = (round(float(x0[0] if hs > as_ else x0[2] if as_ > hs else x0[1]) * 100) if len(x0) == 3 else None)
    upset = real0 is not None and real0 <= 15
    out.append((PV.thumb(H, A, f"Así fue · {d['liga']}", ("¡NADIE LO VIO VENIR!" if upset else "ASÍ FUE EN DATOS"),
                         f"{hs}-{as_}", (f"PASABA {real0} DE 100" if upset and not safe else "LOS NÚMEROS"), safe), 0.7, "still", ""))
    cover = (f"<div style='text-align:center;margin-top:40px'><div data-a='in' class='kick'>Así fue · {V.esc(d['liga'])}</div>"
             f"<div style='display:flex;justify-content:center;align-items:center;gap:28px;margin-top:40px'>"
             f"<div data-a='pop' data-d='.3'>{PV.circle(H, 180, ch)}</div>"
             f"<div class='big' style='font-size:150px;white-space:nowrap;flex:none'><span data-a='count' data-v='{hs}' data-d='.5'>0</span>"
             f"<span style='color:#6f7a74'> - </span><span data-a='count' data-v='{as_}' data-d='.7'>0</span></div>"
             f"<div data-a='pop' data-d='.4'>{PV.circle(A, 180, ca)}</div></div>"
             f"<div class='verdict' data-a='pop' data-d='1.3'>{V.esc(hook.split('.')[0])}</div></div>")
    out.append((P("", "", cover, hook), 4.6, "punch", hook))
    # goals
    if d["goles"]:
        rows = "".join(
            f"<div data-a='in' data-d='{.3 + i * .25:.2f}' class='card' style='display:flex;justify-content:space-between;"
            f"margin-top:18px;border-color:{ch if g['lado'] == 'home' else ca}'><span class='big' style='font-size:56px'>{V.esc(g['min'])}'</span>"
            f"<span style='font-size:44px'>{V.esc(g['quien'])}{' (penal)' if g['pen'] else ' (en propia)' if g['propia'] else ''}</span>"
            f"<span class='lbl'>{V.esc(H if g['lado'] == 'home' else A)[:14]}</span></div>"
            for i, g in enumerate(d["goles"][:6]))
        first = d["goles"][0]
        last = d["goles"][-1]
        say = charla_goles(d)
        out.append((P("01 · los goles", "Minuto a minuto", rows, say), 5.5, "slide", say))
    # who dominated
    body = (PV._vsbar("Posesión %", sh["pos"], sa["pos"], ch, ca, .2, 0) + PV._vsbar("Remates", sh["tiros"], sa["tiros"], ch, ca, .5, 0)
            + PV._vsbar("Al arco", sh["arco"], sa["arco"], ch, ca, .8, 0) + PV._vsbar("Córners", sh["corners"], sa["corners"], ch, ca, 1.1, 0))
    more = H if sh["pos"] >= sa["pos"] else A
    pos = round(max(sh["pos"], sa["pos"]))
    pelota = ("La pelota fue mitad y mitad, prácticamente cincuenta y cincuenta." if pos <= 53 else
              f"{el(more)} tuvo la pelota: el {pos} por ciento del partido.")
    tm, tl = (H, A) if sh["tiros"] >= sa["tiros"] else (A, H)
    st_m, st_l = (sh, sa) if tm == H else (sa, sh)
    g_m, g_l = (hs, as_) if tm == H else (as_, hs)
    if st_m["tiros"] > st_l["tiros"] and g_m < g_l:
        tiros = (f"Ahora, mirá esto: {el(tm)} remató más, {int(st_m['tiros'])} contra {int(st_l['tiros'])}, pero solo "
                 f"{int(st_m['arco'])} fueron al arco. {el(tl)}, con {int(st_l['arco'])} al arco, hizo {g_l}. Eso se llama puntería.")
    else:
        tiros = f"Y en remates, {int(sh['tiros'])} contra {int(sa['tiros'])}; al arco, {int(sh['arco'])} contra {int(sa['arco'])}."
    say = f"{pelota} {tiros}"
    told_shots = "puntería" in tiros
    out.append((P("02 · el dominio", "Quién mandó", body, say), 7.0, "slide", say))
    # the curious fact
    fact = None
    if win:
        ws, ls = (sh, sa) if win == H else (sa, sh)
        if ws["pos"] < 45:
            fact = (f"{win} ganó con solo el {round(ws['pos'])} % de la pelota.",
                    f"¿Sabés qué es lo más loco? {win} ganó teniendo apenas el {round(ws['pos'])} por ciento de la pelota.")
        elif ls["tiros"] > ws["tiros"] * 1.5 and not told_shots:
            fact = (f"{lose} remató {int(ls['tiros'])} veces y perdió.",
                    f"Lo increíble: {lose} remató {int(ls['tiros'])} veces, muchas más que {win}, y aun así perdió.")
        elif ws["arco"] and max(hs, as_) / max(ws["arco"], 1) >= .6 and not told_shots:
            fact = (f"{win}: {max(hs, as_)} goles con {int(ws['arco'])} tiros al arco.",
                    f"Puntería pura: {win} hizo {max(hs, as_)} goles con solo {int(ws['arco'])} tiros al arco.")
    else:
        if abs(sh["tiros"] - sa["tiros"]) >= 8:
            mas = H if sh["tiros"] > sa["tiros"] else A
            fact = (f"{mas} remató {int(max(sh['tiros'], sa['tiros']))} veces y no pudo ganar.",
                    f"Ojo con esto: {mas} remató {int(max(sh['tiros'], sa['tiros']))} veces y aun así no pudo ganar.")
    if not fact and abs(sh["faltas"] - sa["faltas"]) >= 8:
        mf, lf = (H, A) if sh["faltas"] > sa["faltas"] else (A, H)
        nf, nl = int(max(sh["faltas"], sa["faltas"])), int(min(sh["faltas"], sa["faltas"]))
        fact = (f"{mf}: {nf} faltas. {lf}: {nl}.",
                f"Y un detalle que dice mucho: {el(mf)} hizo {nf} faltas; {el(lf)}, apenas {nl}. Uno corría detrás de la pelota, el otro la tenía clara.")
    if not fact:
        at = sh if sh["atajadas"] >= sa["atajadas"] else sa
        quien = H if at is sh else A
        if at["atajadas"] >= 4:
            fact = (f"El arquero de {quien} atajó {int(at['atajadas'])} tiros.",
                    f"Y una figura que no sale en el marcador: el arquero de {quien}, con {int(at['atajadas'])} atajadas.")
    if fact:
        body = f"<div class='verdict' data-a='pop' data-d='.3' style='font-size:66px;padding:70px 50px'>{V.esc(fact[0])}</div>"
        out.append((P("03 · el dato", "Lo que nadie vio", body, fact[1]), 5.5, "punch", fact[1]))
    # what the model said
    x = [p for p in (d.get("x12") or []) if p is not None]
    if not safe and len(x) == 3:
        ph, pd, pa = [round(float(p) * 100) for p in x]
        real = ph if hs > as_ else pa if as_ > hs else pd
        what = f"que ganara {win}" if win else "el empate"
        fav = H if ph >= pa else A
        if real <= 15:
            say = f"Y te confieso algo: antes del partido, nuestro modelo le daba a esto {real} de cada 100. Casi nunca pasa. Hoy pasó."
        elif real >= 55:
            say = f"¿Y el modelo? Lo veía venir: le daba a {what} {real} de cada 100. Esta vez, los números acertaron."
        elif win and win != fav:
            say = (f"Y te confieso algo: nuestro modelo veía más {el(fav, 'a')}, {max(ph, pa)} de cada 100. {el(win)} tenía "
                   f"{real}. O sea, más o menos una de cada {round(100 / max(real, 1))}… y le salió.")
        else:
            say = f"Antes del partido, nuestro modelo le daba a {what} {real} de cada 100. Partido abierto, como se vio."
        body = (f"<div class='card' data-a='in' data-d='.2' style='border-color:{PV.GOLD}'><div class='kick'>Antes del partido, de cada 100</div>"
                f"<div class='row' style='justify-content:space-around;margin-top:20px'>"
                + "".join(f"<div style='text-align:center'><div class='big' style='font-size:120px;color:{c}' data-a='count' data-v='{v}' "
                          f"data-d='{.4 + i * .2:.1f}'>0</div><div class='lbl'>{V.esc(lab)}</div></div>"
                          for i, (v, c, lab) in enumerate(((ph, ch, H), (pd, '#9aa69e', 'Empate'), (pa, ca, A))))
                + f"</div></div><div class='verdict' data-a='pop' data-d='1.5'>Pasó lo que tenía {real} de cada 100</div>")
        out.append((P("04 · el modelo", "Lo que esperábamos", body, say), 6.5, "punch", say))
    q = PV._pick(k + "q", ["¿Y vos qué decís: fue justo o alguien regaló el partido? Contame abajo.",
                           "¿Quién fue la figura para vos? Te leo en los comentarios.",
                           "¿Lo viste? Contame qué te pareció, que yo leo todo."])
    out = [(h, sec, fx, fix(hablar(v))) for h, sec, fx, v in out]
    q = fix(q)
    out.append((P("tu turno", "¿Y tú?", f"<div class='verdict' data-a='pop' data-d='.3' style='font-size:60px;padding:60px'>{V.esc(q)}</div>", q),
                4.0, "punch", q))
    return out


def caption(d: dict, safe: bool = False) -> str:
    H, A, hs, as_ = d["home"], d["away"], d["hs"], d["as"]
    sh, sa = d["stats"]["home"], d["stats"]["away"]
    lines = [f"{H.upper()} {hs}-{as_} {A.upper()} | Así fue en datos", ""]
    if d["goles"]:
        lines.append("Goles: " + "; ".join(f"{g['quien']} {g['min']}'" for g in d["goles"][:6]))
    lines.append(f"Posesión {round(sh['pos'])}%-{round(sa['pos'])}% · Remates {int(sh['tiros'])}-{int(sa['tiros'])} · "
                 f"Al arco {int(sh['arco'])}-{int(sa['arco'])} · Córners {int(sh['corners'])}-{int(sa['corners'])}")
    x = [p for p in (d.get("x12") or []) if p is not None]
    if not safe and len(x) == 3:
        ph, pd, pa = [round(float(p) * 100) for p in x]
        lines += ["", f"Antes del partido, nuestro modelo: {H} {ph} · empate {pd} · {A} {pa} (de cada 100)."]
    lines += ["", "¿Fue justo? Te leo en comentarios 👇"]
    return "\n".join(lines)
