"""EL MÉTODO EGG: palancas de contenido con base en economía del comportamiento, y un experimento que aprende solo.

Cada pieza se construye con UNA palanca como gancho principal (brecha, sorpresa, suspenso, identidad, estrella, amenaza,
munición social). Un bandido multibrazo con muestreo de Thompson elige la palanca por red entre las que la historia
permite, aprende de las métricas que lee el agente de redes (redes_metricas_redes.json) y deja de usar lo que no funciona.

Estudio completo (teoría, evidencia, diagnóstico, diseño): "Estudio: curiosidad, incentivos y viralidad en contenido de
datos de fútbol" (Claude Docs).

Archivos:
  redes_metodo.json   estado del experimento: brazos Beta(a, b) por red y palanca, piezas registradas, conteos hechos.

Uso desde el pipeline:
  M.elegir_para(post, texto)   → nombre de la palanca (y deja constancia del porqué)
  M.gancho_para(post)          → fórmula del gancho (sabías que, antes de…, ¿esto o aquello?…), también con bandido
  M.instruccion(palanca, g)    → bloque de texto que se le da al redactor
  M.registrar(post, textos)    → guarda la pieza publicada con su palanca para medirla después
  M.actualizar()               → cruza piezas con métricas y actualiza los brazos (idempotente)
  M.informe()                  → resumen por red para el comité y para las personas

python goldglitch_metodo.py informe | actualizar | probar
"""
from __future__ import annotations

import json
import os
import random
import re
import statistics
import sys
import unicodedata
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "redes_metodo.json")
METRICS = os.path.join(HERE, "redes_metricas_redes.json")
TZ = timezone(timedelta(hours=-5))
NETS = ("tiktok", "instagram", "facebook", "youtube")
MADURA_H = 20            # a piece is judged only with a metrics reading taken this many hours after it was registered

# ---------------------------------------------------------------------------------------------------- the levers
PALANCAS: dict[str, dict] = {
    "brecha": {
        "mecanismo": "brecha de información (Loewenstein 1994; Golman y Loewenstein)",
        "regla": "Abre con UNA pregunta concreta sobre algo que el hincha ya tiene en la cabeza (su club, el partido de hoy, "
                 "una estrella). La respuesta llega en la ÚLTIMA escena y el video la paga completa: nunca prometas algo "
                 "que no muestras. La pregunta debe tener una respuesta que el hincha cree saber a medias.",
    },
    "sorpresa": {
        "mecanismo": "sorpresa = cambio de creencia (Ely, Frankel y Kamenica 2015)",
        "regla": "Primero la creencia previa con número dicho como la gente ('pasaba ocho de cada cien veces', 'todos lo "
                 "daban por ganado'), luego lo que pasó. El valor está en el contraste: si no hay creencia previa clara, "
                 "no hay sorpresa. Nunca 'el modelo falló': es algo increíble que pasó.",
    },
    "suspenso": {
        "mecanismo": "suspenso = varianza de la creencia siguiente (Ely, Frankel y Kamenica 2015)",
        "regla": "Ordena los datos de menor a mayor impacto: cada escena deja la duda viva y el dato que más cambia la idea "
                 "del hincha va al FINAL, anunciado desde el inicio ('el último dato es el que nadie recuerda').",
    },
    "identidad": {
        "mecanismo": "utilidad cognitiva y hedónica: se busca lo que ya ocupa la cabeza (Sharot y Sunstein 2020)",
        "regla": "El club, la rivalidad o la ciudad del hincha colombiano van en el gancho y en la miniatura (Millonarios, "
                 "Nacional, el clásico paisa…). Habla como alguien de esa hinchada; un dato que sus rivales no saben.",
    },
    "estrella": {
        "mecanismo": "atención por saliencia: un nombre famoso + un hecho fresco (Golman y Loewenstein)",
        "regla": "Nombre famoso + lo que pasó en las últimas 24 horas en las primeras palabras ('Raphinha llega a 100 "
                 "goles'). El nombre en la miniatura. Luego el dato que nadie está contando sobre esa noticia.",
    },
    "amenaza": {
        "mecanismo": "alta activación negativa: ansiedad y pérdida (Berger y Milkman 2012; Robertson et al. 2023)",
        "regla": "Abre con una pérdida concreta del equipo (bajas, lesión, racha que se puede cortar, sanción): 'sin tres "
                 "del mediocampo'. Cierra con qué puede hacer el equipo o qué dicen los datos de cómo le va en esa "
                 "situación, nunca con desánimo. Nada de tragedias, violencia ni miedo por dinero.",
    },
    "municion": {
        "mecanismo": "moneda social y utilidad práctica (Berger y Milkman 2012)",
        "regla": "Un dato corto, raro y verificable que el hincha pueda repetir en el grupo de amigos y quedar como el que "
                 "sabe. Dilo en una frase que se pueda copiar tal cual; el cierre invita a mandárselo a alguien concreto "
                 "('mandáselo al que dice que…').",
    },
}

# How the first sentence is built (a second dimension of the experiment: the lever is WHAT pulls, the hook formula is
# HOW the first two seconds say it). The owner asked for the first three explicitly.
GANCHOS: dict[str, dict] = {
    "sabias_que": {"formula": "¿Sabías que…? + el dato raro en la misma frase",
                   "ejemplo": "¿Sabías que [equipo] lleva [N] partidos seguidos marcando de local?"},
    "antes_de": {"formula": "Antes de [ver el partido / opinar de X / defender a tu equipo] tenés que saber esto",
                 "ejemplo": "Antes de ver el clásico paisa de esta noche, tenés que saber esto."},
    "esto_o_aquello": {"formula": "¿Qué es mejor: X o Y? (dos opciones concretas; el dato desempata al FINAL)",
                       "ejemplo": "¿Qué pesa más en Champions: jugar de local o tener a Mbappé?"},
    "nadie_cuenta": {"formula": "Lo que nadie te está contando de [noticia del día]",
                     "ejemplo": "Lo que nadie te está contando de la lesión de Yamal."},
    "numero_solo": {"formula": "El número solo, dicho como la gente, y una pausa: 'Ocho de cada cien.'",
                    "ejemplo": "Ocho de cada cien. Eso era lo que tenía el Slavia. Y ganó."},
    "mito": {"formula": "Todo el mundo dice X. Los datos dicen otra cosa.",
             "ejemplo": "Todo el mundo dice que el Madrid remonta siempre. Los datos dicen otra cosa."},
    "adivina": {"formula": "Adiviná: [pregunta con tres opciones]; la respuesta al final",
                "ejemplo": "Adiviná cuántos partidos lleva Millonarios sin perder en El Campín: ¿cinco, diez o quince?"},
    "cuenta_atras": {"formula": "Tres datos de [tema]; el último es el que nadie recuerda",
                     "ejemplo": "Tres datos del Nacional–América; el último nadie lo recuerda."},
    # sober, statistical hooks (Dec 19 2026: the owner wants pieces for football lovers, not for kids)
    "dato_contexto": {"formula": "El número con su referencia en una frase: 'X ganó 9 de sus últimos 10 en casa; nadie en la liga tiene más.'",
                      "ejemplo": "El [equipo] ganó [N] de sus últimos [M] partidos de local; nadie en la liga tiene más."},
    "contraste": {"formula": "Dos cifras que no cuadran: 'Es el que más remata de la liga y el tercero que menos goles hace.'",
                  "ejemplo": "Es el equipo que más remata en su liga y uno de los que menos convierte."},
    "comparativa": {"formula": "Solo N equipos/jugadores [en X] lo lograron: uno juega hoy",
                    "ejemplo": "Solo [N] equipos en Europa llegan a diciembre sin perder de local. Uno juega hoy."},
    "pregunta_analitica": {"formula": "¿Por qué [hecho medible y extraño]? — respondida con datos",
                           "ejemplo": "¿Por qué el [equipo] gana más cuando tiene menos el balón?"},
    # reward hooks: the viewer feels he WINS something by staying (status: being the one who knows). Never money.
    "experto": {"formula": "Si sabés esto, sos un experto (de verdad) en [club / liga / jugador] — y el dato",
                "ejemplo": "Si sabés esto, sos experto en la Champions: ¿quién es el único que…?"},
    "seguro_no": {"formula": "Seguro no sabías esto de [nombre famoso] (nunca 'apuesto que': es lenguaje de apuestas)",
                  "ejemplo": "Seguro no sabías esto de Lamine Yamal."},
    "reto": {"formula": "Te reto: [pregunta concreta]. Respondé en comentarios ANTES de que lo diga",
             "ejemplo": "Te reto: ¿cuál de estos tres equipos marcó más de cabeza este año? Respondé antes del final."},
    "casi_nadie": {"formula": "Casi nadie sabe esto de [tema] — ¿vos sí? (sin inventar porcentajes de hinchas)",
                   "ejemplo": "Casi ningún hincha de Nacional sabe esto. ¿Vos sí?"},
    "hasta_el_final": {"formula": "Quedate hasta el final: el último dato te va a hacer ganar la próxima discusión",
                       "ejemplo": "Quedate hasta el final: el último dato te gana cualquier discusión del clásico."},
}
PRIOR_GANCHO = {"dato_contexto": (4, 2), "contraste": (4, 2), "comparativa": (4, 2), "pregunta_analitica": (3, 2),
                "antes_de": (3, 2), "esto_o_aquello": (3, 2), "sabias_que": (2, 2), "casi_nadie": (2, 2),
                "experto": (1, 3), "seguro_no": (1, 3), "reto": (1, 3), "adivina": (1, 3), "hasta_el_final": (1, 3)}

# How the piece ENDS (third dimension): the call to action, built on the viewer's own incentive, also measured.
CIERRES: dict[str, dict] = {
    "comentar": {"regla": "Cierra con una pregunta de opinión que se responde en una palabra o un nombre ('¿Quién fue el "
                          "mejor? Te leo') y pide la respuesta en comentarios.",
                 "ejemplo": "¿Fue justo el resultado? Una palabra en comentarios."},
    "compartir": {"regla": "Cierra invitando a mandarlo a alguien CONCRETO que gana o pierde la discusión con el dato "
                           "('mandáselo al amigo que dice que…').",
                  "ejemplo": "Mandáselo al que dice que el Madrid siempre remonta."},
    "seguir": {"regla": "Cierra diciendo qué gana el que sigue la cuenta, sin prometer un video concreto que quizá no salga "
                        "('Todos los días un dato así. Seguinos y ganás todas las discusiones').",
               "ejemplo": "Un dato así cada día. Seguinos y la próxima discusión la ganás vos."},
    "guardar": {"regla": "Cierra pidiendo guardarlo para usarlo después ('Guardalo para el próximo partido / para el "
                         "grupo de WhatsApp'): el dato tiene que servir en una situación concreta.",
                "ejemplo": "Guardalo para cuando arranque el clásico."},
    "respuesta": {"regla": "Si el video abrió con una pregunta o un reto, el cierre revela la respuesta y pregunta "
                           "'¿Acertaste? Contame' (el que acertó comenta para presumir).",
                  "ejemplo": "Era el Tolima. ¿Acertaste? Contame en comentarios."},
}

ANTI = ("REGLAS DEL MÉTODO (mandan sobre cualquier fórmula de gancho): 1) el gancho NUNCA es el modelo ('el modelo "
        "acertó', 'cómo leer un 93%'): el modelo es la fuente del dato y se nombra dentro del video, no en el gancho; "
        "2) cierre firme y sobrio, nunca con desánimo; 3) nada de premios, sorteos ni 'comparte y gana': el "
        "incentivo es quedar como el que sabe; 4) toda pregunta que abras se responde en el mismo video.")

# Informative priors from the Nov 23 – Dec 8 2026 diagnosis (77 posts with views): stars and big clubs carried the
# views (median 125.5), Colombian identity only on TikTok (median 135 there), the model as a hook the least (median 5).
PRIOR = {"estrella": (3, 2), "amenaza": (2, 2), "sorpresa": (2, 2), "brecha": (2, 2), "suspenso": (2, 2),
         "municion": (1, 1), "identidad": (1, 2)}
PRIOR_RED = {("tiktok", "identidad"): (3, 2)}

# ---------------------------------------------------------------------------------------------------- feasibility
STARS = re.compile(r"\b(yamal|raphinha|messi|cristiano|ronaldo|mbapp|haaland|vin[ií]cius|bellingham|kane|salah|lewandowski|"
                   r"pedri|gavi|musiala|wirtz|saka|[oø]degaard|gy[oö]keres|lautaro|james|luis d[ií]az|neymar|modri[cć]|"
                   r"simeone|guardiola|ancelotti|xabi|flick|arteta|klopp|real madrid|barcelona|bar[cç]a|manchester|city|"
                   r"united|liverpool|arsenal|chelsea|psg|bayern|juventus|inter\b|milan|atl[eé]tico de madrid|boca|river)",
                   re.I)
COLOMBIA = re.compile(r"\b(millonarios|nacional|independiente (santa fe|medell[ií]n)|santa fe|\bdim\b|medell[ií]n|"
                      r"am[eé]rica de cali|deportivo cali|junior|tolima|bucaramanga|once caldas|pereira|cl[aá]sico paisa|"
                      r"cl[aá]sico capitalino|liga (colombiana|betplay)|selecci[oó]n colombia|colombia)\b", re.I)
THREAT = re.compile(r"\b(lesi[oó]n|lesionad\w*|baja|bajas|sin (tres|dos|su|sus|el|la)\b|se pierde|sancion\w*|suspendid\w*|"
                    r"crisis|en duda|despid\w*|racha|invict\w*|descenso|eliminad\w*|camilla|ausencia)", re.I)
SURPRISE = re.compile(r"(de cada 100|sorpresa|batacazo|nadie (lo )?ve[ií]a venir|imposible|remontada|goleada)", re.I)


def factibles(texto: str, formato: str = "reel", sugerida: str | None = None) -> list[str]:
    """The levers this story can honestly carry (a lever with no material behind it would be a lie)."""
    t = texto or ""
    out = ["brecha", "municion"]
    if formato in ("reel", "previa", "asi_fue", "sabias_que", "noticia"):
        out.append("suspenso")
    if STARS.search(t):
        out.append("estrella")
    if COLOMBIA.search(t):
        out.append("identidad")
    if THREAT.search(t):
        out.append("amenaza")
    if SURPRISE.search(t):
        out.append("sorpresa")
    if sugerida in PALANCAS and sugerida not in out:
        out.append(sugerida)
    return out


# ---------------------------------------------------------------------------------------------------- state
def _load() -> dict:
    try:
        with open(STATE, encoding="utf-8") as f:
            st = json.load(f)
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(st: dict) -> None:
    tmp = STATE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=1)
        os.replace(tmp, STATE)
    except OSError:
        pass


def _arm(st: dict, red: str, pal: str) -> list[float]:
    b = st.setdefault("brazos", {}).setdefault(red, {})
    if pal not in b:
        b[pal] = list(PRIOR_RED.get((red, pal)) or PRIOR.get(pal) or (1, 1))
    return b[pal]


# ---------------------------------------------------------------------------------------------------- choosing
def elegir(redes: list[str] | str, opciones: list[str], rng: random.Random | None = None) -> str:
    """Thompson sampling: one draw from each lever's Beta (summed over the piece's networks); the highest draw wins.
    Levers that keep failing are drawn low and stop being used; nothing is ever ruled out for good."""
    rng = rng or random.Random()
    nets = [n for n in ([redes] if isinstance(redes, str) else (redes or [])) if n in NETS] or list(NETS)
    st = _load()
    best, top = None, -1.0
    for pal in [o for o in opciones if o in PALANCAS] or ["brecha"]:
        a = b = 0.0
        for n in nets:
            x = _arm(st, n, pal)
            a, b = a + x[0], b + x[1]
        draw = rng.betavariate(max(a, 0.1), max(b, 0.1))
        if draw > top:
            best, top = pal, draw
    return best or "brecha"


def elegir_para(post: dict, texto: str, formato: str | None = None, sugerida: str | None = None) -> str:
    if post.get("palanca") in PALANCAS:
        return post["palanca"]
    return elegir(post.get("redes") or list(NETS), factibles(texto, formato or post.get("type") or "reel", sugerida))


def _arm_g(st: dict, red: str, g: str) -> list[float]:
    b = st.setdefault("ganchos", {}).setdefault(red, {})
    if g not in b:
        b[g] = list(PRIOR_GANCHO.get(g) or (2, 2))
    return b[g]


def elegir_gancho(redes: list[str] | str, rng: random.Random | None = None) -> str:
    """Thompson sampling over the hook formulas, same rule as the levers."""
    rng = rng or random.Random()
    nets = [n for n in ([redes] if isinstance(redes, str) else (redes or [])) if n in NETS] or list(NETS)
    st = _load()
    best, top = "sabias_que", -1.0
    for g in GANCHOS:
        a = sum(_arm_g(st, n, g)[0] for n in nets)
        b = sum(_arm_g(st, n, g)[1] for n in nets)
        d = rng.betavariate(max(a, 0.1), max(b, 0.1))
        if d > top:
            best, top = g, d
    return best


def cebo_para(post: dict, rng: random.Random | None = None) -> bool:
    """Whether this reel opens with the cebo (goldglitch_cebo): Thompson sampling between 'con' and 'sin' per network."""
    if post.get("type") not in ("reel", None) and post.get("type") not in NET_REEL_TYPES:
        return False
    if os.environ.get("REDES_ESTILO", "editorial") == "editorial" and os.environ.get("REDES_CEBO") != "1":
        return False                         # editorial house style (Dec 20 2026): no bait opener
    rng = rng or random.Random()
    nets = [n for n in (post.get("redes") or NETS) if n in NETS] or list(NETS)
    st = _load()
    draw = {}
    for k in ("con", "sin"):
        a = sum(_arm_c(st, n, k)[0] for n in nets)
        b = sum(_arm_c(st, n, k)[1] for n in nets)
        draw[k] = rng.betavariate(max(a, .1), max(b, .1))
    return draw["con"] > draw["sin"]


def _arm_c(st: dict, red: str, k: str) -> list[float]:
    b = st.setdefault("cebo", {}).setdefault(red, {})
    if k not in b:
        b[k] = [3, 2] if k == "con" else [2, 2]      # the owner asked for it: starts slightly ahead
    return b[k]


NET_REEL_TYPES = ("reel", "picks_dia", "resultados", "nba", "meme", "sabias_que", "noticia", "historia")


def _arm_x(st: dict, red: str, k: str) -> list[float]:
    b = st.setdefault("cierres", {}).setdefault(red, {})
    if k not in b:
        b[k] = [2, 2]
    return b[k]


def cierre_para(post: dict, rng: random.Random | None = None) -> str:
    """Thompson sampling over the closing calls to action. A question or a challenge in the hook asks for its answer."""
    if post.get("cierre") in CIERRES:
        return post["cierre"]
    if post.get("gancho") in ("reto", "adivina", "esto_o_aquello") and (rng or random).random() < 0.6:
        return "respuesta"
    rng = rng or random.Random()
    nets = [n for n in (post.get("redes") or NETS) if n in NETS] or list(NETS)
    st = _load()
    best, top = "comentar", -1.0
    for k in CIERRES:
        a = sum(_arm_x(st, n, k)[0] for n in nets)
        b = sum(_arm_x(st, n, k)[1] for n in nets)
        d = rng.betavariate(max(a, .1), max(b, .1))
        if d > top:
            best, top = k, d
    return best


def gancho_para(post: dict) -> str:
    return post["gancho"] if post.get("gancho") in GANCHOS else elegir_gancho(post.get("redes") or list(NETS))


def fija(post: dict) -> str | None:
    """Formats whose structure already is a lever (they are measured, not chosen)."""
    ob = str(post.get("obligatorio") or "")
    topic = str(post.get("topic") or "").lower()
    if ob.startswith("asi_fue") or topic.startswith("así fue"):
        return "sorpresa"
    if ob == "previa" or topic.startswith("previa"):
        return "suspenso"
    return None


# How the story is TOLD (fourth dimension, for variety): rotated so no two consecutive pieces share a skeleton.
ESTRUCTURAS: dict[str, str] = {
    "tendencia": "Una tendencia de varios partidos: el número de hoy, la serie que lo explica y si se sostiene o se rompe.",
    "contraste": "Dos números que no cuadran entre sí (ej. remata mucho y marca poco) y la explicación de por qué.",
    "comparativa": "El equipo o jugador contra el promedio de su liga o contra su rival directo, cifra por cifra.",
    "contexto_historico": "El dato de hoy puesto al lado de la historia del club o de la competición (cuándo pasó antes).",
    "anomalia": "Algo que casi nunca pasa (con su frecuencia real) y qué lo hizo posible esta vez.",
    "perfil": "Un jugador o un DT contado en tres cifras que definen su temporada.",
    "tactico": "Un patrón de juego medido (de dónde vienen los goles, cuándo llegan, cómo cambia con o sin balón).",
    "antes_y_despues": "Cómo cambió un equipo entre dos periodos (con otro DT, sin una figura, de local a visitante).",
    "la_pregunta": "Una pregunta futbolera concreta que todos se hacen, respondida con tres datos en orden.",
}


def estructura_para(post: dict, rng: random.Random | None = None) -> str:
    """Rotation without repeats: never one of the last four used."""
    if post.get("estructura") in ESTRUCTURAS:
        return post["estructura"]
    rng = rng or random.Random()
    st = _load()
    recent = (st.get("estructuras_recientes") or [])[-4:]
    pick = rng.choice([k for k in ESTRUCTURAS if k not in recent] or list(ESTRUCTURAS))
    st["estructuras_recientes"] = (st.get("estructuras_recientes") or [])[-12:] + [pick]
    _save(st)
    return pick


def marca_para(post: dict) -> bool:
    """The brand pitch (free, public record, link) goes in about one piece of every three, not in all of them."""
    st = _load()
    n = int(st.get("piezas_contadas_marca") or 0) + 1
    st["piezas_contadas_marca"] = n
    _save(st)
    return n % 3 == 0


def parecido(textos: list[str]) -> tuple[float, str]:
    """Highest similarity of a draft's hook/closing lines to the last 60 registered pieces (0..1) and which one."""
    import difflib
    st = _load()
    firmas = [f for p in (st.get("piezas") or [])[-60:] for f in (p.get("firmas") or [])]
    best, which = 0.0, ""
    for t in textos:
        a = _norm(t)
        if len(a) < 12:
            continue
        for f in firmas:
            r = difflib.SequenceMatcher(None, a, f).ratio()
            if r > best:
                best, which = r, f
    return best, which


def instruccion(palanca: str | None, gancho: str | None = None, cierre: str | None = None,
                estructura: str | None = None) -> str:
    p = PALANCAS.get(palanca or "")
    g = GANCHOS.get(gancho or "")
    out = []
    if p:
        out.append(f"PALANCA DE ESTA PIEZA (método EGG; la eligió el experimento y se mide después, así que respétala): "
                   f"{palanca.upper()} — {p['regla']}")
    if g:
        out.append(f"FÓRMULA DEL GANCHO (la primera frase de la voz, el reel_hook y el cover_title siguen esta fórmula; "
                   f"también se mide): {g['formula']}. Ejemplo del tono, no lo copies: \"{g['ejemplo']}\"")
    e = ESTRUCTURAS.get(estructura or "")
    if e:
        out.append(f"ESTRUCTURA DE ESTA PIEZA (cómo se cuenta; cambia en cada pieza para que ninguna se parezca): {e}")
    out.append("TONO: sobrio y estadístico, para gente que sabe de fútbol. Nada infantil: sin admiraciones, sin "
               "onomatopeyas, sin retos de patio, sin jerga juvenil. Cada número con su contexto.")
    c = CIERRES.get(cierre or "")
    if c:
        out.append(f"CIERRE DE ESTA PIEZA (la última frase de la voz y la última línea de cada texto; se mide): "
                   f"{c['regla']} Ejemplo del tono: \"{c['ejemplo']}\"")
    out.append("RECOMPENSA: el espectador se lleva algo por quedarse — entender el partido mejor, un dato exacto que "
               "nadie le había contado. Nunca dinero, premios ni lenguaje de apuestas ('apuesto', 'fija', 'cuota').")
    out.append(ANTI)
    return "\n".join(out)


# ---------------------------------------------------------------------------------------------------- logging
def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9ñ]+", " ", s).split())


def registrar(post: dict, textos: dict, palanca: str | None = None, now: datetime | None = None,
              gancho: str | None = None) -> None:
    pal = palanca or post.get("palanca") or fija(post)
    if pal not in PALANCAS:
        return
    now = now or datetime.now(TZ)
    firmas = []
    for k in ("cover_title", "reel_hook", "yt_title", "edu_title", "voz_hook"):
        if textos.get(k):
            firmas.append(_norm(textos[k]))
    for k in ("tiktok", "ig", "fb", "yt"):
        first = str(textos.get(k) or "").strip().split("\n")[0]
        if first:
            firmas.append(_norm(first))
    firmas = [f for f in dict.fromkeys(firmas) if len(f) >= 8]
    if not firmas:
        return
    st = _load()
    pid = f"{now.strftime('%Y%m%d%H%M%S')}-{len(st.get('piezas') or [])}"
    st.setdefault("piezas", []).append({"id": pid, "en": now.isoformat(timespec="minutes"),
                                        "redes": [n for n in (post.get("redes") or NETS) if n in NETS],
                                        "palanca": pal, "gancho": gancho or post.get("gancho") or textos.get("gancho"),
                                        "cebo": bool(post.get("cebo")),
                                        "cierre": post.get("cierre") or textos.get("cierre"),
                                        "formato": post.get("type"), "firmas": firmas[:8]})
    st["piezas"] = st["piezas"][-400:]
    _save(st)


# ---------------------------------------------------------------------------------------------------- learning
def _match(firmas: list[str], publicacion: str) -> bool:
    pub = _norm(publicacion).rstrip(". ")
    if len(pub) < 8:
        return False
    for f in firmas:
        a, b = (pub, f) if len(pub) <= len(f) else (f, pub)
        if len(a) >= 12 and b.startswith(a[: max(12, len(a) - 3)]):
            return True
        if len(a) >= 18 and a in b:
            return True
    return False


def _parse(ts: str) -> datetime | None:
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(str(ts)[:16], fmt).replace(tzinfo=TZ)
        except ValueError:
            continue
    try:
        d = datetime.fromisoformat(str(ts))
        return d if d.tzinfo else d.replace(tzinfo=TZ)
    except ValueError:
        return None


def umbrales(rows: list[dict]) -> dict:
    """Per network, the median views of its latest 40 distinct posts: a piece 'wins' when it beats its own network's
    recent median, which keeps networks of very different size comparable (and the Facebook floor out of the way)."""
    last: dict = {}
    for r in rows:
        k = (r.get("red"), _norm(r.get("publicacion"))[:40])
        if k not in last or str(r.get("leido")) > str(last[k].get("leido")):
            last[k] = r
    out = {}
    for n in NETS:
        rr = sorted([r for r in last.values() if r.get("red") == n], key=lambda r: str(r.get("leido")))[-40:]
        v = [r["vistas"] for r in rr if isinstance(r.get("vistas"), (int, float))]
        lk = [r["likes"] for r in rr if isinstance(r.get("likes"), (int, float))]
        out[n] = {"vistas": statistics.median(v) if len(v) >= 5 else None,
                  "likes": statistics.median(lk) if len(lk) >= 5 else None}
    return out


def actualizar(log=None) -> int:
    """Crosses registered pieces with the metrics the social agent read; each (piece, network) counts once, with its
    latest reading at least MADURA_H hours after the piece. Returns how many results were counted."""
    try:
        with open(METRICS, encoding="utf-8") as f:
            rows = json.load(f) or []
    except (OSError, ValueError):
        return 0
    st = _load()
    done = set(st.get("contados") or [])
    thr = umbrales(rows)
    counted = 0
    for p in st.get("piezas") or []:
        t0 = _parse(p.get("en"))
        if not t0:
            continue
        for n in p.get("redes") or []:
            key = f"{p['id']}:{n}"
            if key in done:
                continue
            hits = [r for r in rows if r.get("red") == n and _match(p.get("firmas") or [], r.get("publicacion"))
                    and (_parse(r.get("leido")) or t0) >= t0 + timedelta(hours=MADURA_H)]
            if not hits:
                continue
            r = max(hits, key=lambda r: str(r.get("leido")))
            th = thr.get(n) or {}
            if isinstance(r.get("vistas"), (int, float)) and th.get("vistas") is not None:
                win = r["vistas"] > th["vistas"]
            elif isinstance(r.get("likes"), (int, float)) and th.get("likes") is not None:
                win = r["likes"] > th["likes"]
            else:
                continue
            arm = _arm(st, n, p["palanca"])
            arm[0 if win else 1] += 1
            if p.get("gancho") in GANCHOS:
                ga = _arm_g(st, n, p["gancho"])
                ga[0 if win else 1] += 1
            if p.get("cierre") in CIERRES:
                xa = _arm_x(st, n, p["cierre"])
                xa[0 if win else 1] += 1
            if "cebo" in p:
                ca = _arm_c(st, n, "con" if p["cebo"] else "sin")
                ca[0 if win else 1] += 1
            done.add(key)
            counted += 1
            st.setdefault("resultados", []).append({"pieza": p["id"], "red": n, "palanca": p["palanca"],
                                                     "gancho": p.get("gancho"),
                                                     "vistas": r.get("vistas"), "likes": r.get("likes"),
                                                     "umbral": th.get("vistas"), "gano": win, "leido": r.get("leido")})
    if counted:
        st["contados"] = sorted(done)[-2000:]
        st["resultados"] = (st.get("resultados") or [])[-1000:]
        st["actualizado"] = datetime.now(TZ).isoformat(timespec="minutes")
        _save(st)
        if log:
            log(f"  método: {counted} resultados nuevos contados en el experimento de palancas")
    return counted


def informe() -> dict:
    """Per network: each lever's posterior mean win rate and how many pieces were measured."""
    st = _load()
    res = st.get("resultados") or []
    out = {}
    for n in NETS:
        rows = []
        for pal in PALANCAS:
            a, b = _arm(st, n, pal)
            pa, pb = PRIOR_RED.get((n, pal)) or PRIOR.get(pal) or (1, 1)
            medidas = sum(1 for r in res if r.get("red") == n and r.get("palanca") == pal)
            rows.append({"palanca": pal, "tasa_estimada": round(a / (a + b), 2), "medidas": medidas,
                         "ganadas": int(a - pa)})
        out[n] = sorted(rows, key=lambda r: -r["tasa_estimada"])
    gout = {}
    for n in NETS:
        rows = []
        for g in GANCHOS:
            a, b = _arm_g(st, n, g)
            rows.append({"gancho": g, "tasa_estimada": round(a / (a + b), 2),
                         "medidas": sum(1 for r in res if r.get("red") == n and r.get("gancho") == g)})
        gout[n] = sorted(rows, key=lambda r: -r["tasa_estimada"])
    cout = {n: {k: round(_arm_c(st, n, k)[0] / sum(_arm_c(st, n, k)), 2) for k in ("con", "sin")} for n in NETS}
    xout = {n: sorted(({"cierre": k, "tasa_estimada": round(_arm_x(st, n, k)[0] / sum(_arm_x(st, n, k)), 2)}
                       for k in CIERRES), key=lambda r: -r["tasa_estimada"]) for n in NETS}
    return {"palancas": out, "ganchos": gout, "cierres": xout, "cebo": cout, "piezas_registradas": len(st.get("piezas") or []),
            "actualizado": st.get("actualizado"),
            "como_leerlo": "tasa_estimada = probabilidad de superar la mediana reciente de vistas de esa red. Con menos "
                           "de 10 medidas por palanca, es una pista, no una conclusión."}


def _probar() -> None:
    assert set(factibles("Millonarios sin tres del mediocampo")) >= {"identidad", "amenaza", "brecha", "municion"}
    assert "estrella" in factibles("Raphinha llega a 100 goles")
    assert "sorpresa" in factibles("Esto pasa 3 de cada 100 veces. Y pasó.")
    assert _match(["millonarios sin tres del mediocampo ustedes con"], "Millonarios sin tres del mediocampo: ustedes con...")
    assert not _match(["real madrid vs psv"], "Barcelona: Raphinha llega a 100 goles")
    rng = random.Random(1)
    picks = [elegir(["tiktok"], list(PALANCAS), rng) for _ in range(400)]
    assert len(set(picks)) >= 5, "Thompson sampling should still explore"
    print("ok:", {p: picks.count(p) for p in PALANCAS})
    gs = [elegir_gancho(["tiktok"], rng) for _ in range(400)]
    assert len(set(gs)) >= 5
    assert "FÓRMULA DEL GANCHO" in instruccion("estrella", "antes_de")
    print("ganchos:", {g: gs.count(g) for g in GANCHOS})


if __name__ == "__main__":
    cmd = (sys.argv[1:] or ["informe"])[0]
    if cmd == "actualizar":
        print(actualizar(print), "resultados contados")
    elif cmd == "probar":
        _probar()
    else:
        print(json.dumps(informe(), ensure_ascii=False, indent=1))
