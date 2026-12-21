"""EGG · biblioteca de formatos de video (69), para que ningún video se parezca al anterior.

Cada formato = un motor visual + sus parámetros + un brief para el agente que escribe el guion:
  clickbait   (motor pop)     el principal: titulares que obligan a mirar, conteos, mito/realidad, "espera al final"
  alarmista   (motor alerta)  urgencia: sirenas, cinta de peligro, última hora, radar
  cartoon     (motor toon)    dibujo animado con el Pibe, cómic, pastel, noche
  realista    (motor real)    estadios reales con gráfica de TV, documental, cine, noticiero, promo deportiva
  señal       (motor senal)   el estilo de la landing (partículas doradas)

Regla de oro para todos: la exageración es de la forma, nunca del dato. Cero apuestas, cero dinero, cero promesas.
elegir(st, tag) elige con pesos (clickbait pesa más) y no repite ninguno de los últimos 12 usados.
"""
from __future__ import annotations

import hashlib
import random

REGLA = (" Reglas: el CENTRO del video es SIEMPRE una estadística real (del modelo, del historial, de la racha o del "
         "partido del día); el formato es solo la forma de contarla, no un video de curiosidades sueltas. El gancho "
         "promete algo que el video SÍ entrega; datos verdaderos; nada de apuestas, cuotas, dinero ni premios; sin "
         "marcas de casas de apuestas ni escudos.")

# which video themes each format fits (reel_of: picks_dia | nba | resultados | texto | meme)
TODOS = {"picks_dia", "nba", "resultados", "texto", "meme"}
TEMAS = {
    "pop_top3": {"picks_dia", "nba"}, "pop_top5": {"picks_dia", "nba"},
    "pop_antes_ahora": {"texto", "resultados"}, "pop_pov": {"texto", "meme", "picks_dia"},
    "pop_dato_loco": {"texto", "meme", "resultados"}, "pop_quiz": {"picks_dia", "texto", "resultados"},
    "pop_mito_realidad": {"picks_dia", "texto", "resultados"}, "pop_espera_final": {"picks_dia", "nba", "resultados"},
    "alerta_ultima_hora": {"picks_dia", "nba", "resultados"}, "alerta_breaking": {"resultados", "picks_dia", "nba"},
    "alerta_roja": {"picks_dia", "nba", "resultados"}, "alerta_ojo_dato": {"picks_dia", "nba", "texto"},
    "real_noticia": {"resultados", "picks_dia", "nba"}, "real_tv": {"picks_dia", "nba", "resultados"},
    "real_blanco_negro": {"texto", "resultados"}, "real_documental": {"texto", "resultados", "picks_dia"},
    "toon_explica": {"texto", "picks_dia", "meme"}, "toon_comic_sin_pibe": {"meme", "texto", "resultados"},
    "pop_top3_estadio": {"picks_dia", "nba"}, "real_previa": {"picks_dia", "nba"}, "alerta_estadio_noche": {"picks_dia", "nba", "resultados"},
}

FAMILIAS = {
    "clickbait": ("CLICKBAIT", 3.0, "titulares que obligan a mirar hasta el final: curiosidad, sorpresa, conteo o "
                  "contradicción. Frases cortísimas, golpes de 2-4 palabras, una revelación por escena."),
    "alarmista": ("ALARMISTA", 1.5, "urgencia de último minuto: suena a alerta de noticiero. Frases secas, en presente, "
                  "con 'atención', 'ojo', 'ahora mismo'; nunca inventes un peligro: la alerta es sobre un dato real."),
    "cartoon": ("CARTOON", 1.5, "cercano, divertido y curioso, como contarle algo increíble a un amigo; el Pibe "
                "(la mascota) presenta. Frases con ritmo y humor sano."),
    "realista": ("REALISTA", 2.4, "serio y cinematográfico, sobre imágenes reales de estadios; frases con peso, "
                 "como un narrador de documental o una transmisión de TV."),
    "animado": ("ANIMADO", 2.2, "100% animado, con el estilo de animación del formato (cada uno distinto); el dato del "
                "día contado como un corto animado: personajes que reaccionan, frases cortas con ritmo."),
    "editorial": ("EDITORIAL", 3.0, "análisis sobrio de medio deportivo premium (The Athletic, Opta Analyst): una "
                  "pregunta, la evidencia en 2-3 cifras con su contexto, y la lectura. Frases completas, ritmo pausado, "
                  "cero exclamaciones, cero urgencia, cero humor infantil; el dato habla solo."),
    "senal": ("SEÑAL", 1.0, "el estilo de la landing: polvo dorado que pasa de ruido a dato; ritmo pausado, una idea "
              "por escena."),
}


def F(id_, familia, motor, brief, peso=1.0, **fmt):
    return {"id": id_, "familia": familia, "motor": motor, "brief": brief, "peso": peso, "fmt": {"id": id_, **fmt}}


FORMATOS = [
    # ---------------- clickbait (motor pop) ----------------
    F("pop_no_vas_a_creer", "clickbait", "pop", "Abre con algo difícil de creer y demuéstralo con el dato.", 1.3,
      banner="NO VAS A CREER ESTO", pal="fuego", fondo="rayas", cara="shock"),
    F("pop_espera_final", "clickbait", "pop", "Promete una revelación al final y guárdala para la última escena de datos.", 1.3,
      banner="ESPERA AL FINAL", pal="morado", fondo="neon", sticker="ojos"),
    F("pop_top3", "clickbait", "pop", "Top 3 en cuenta regresiva (#3, #2, #1); el #1 es lo más sorprendente.", 1.3,
      banner="TOP 3 QUE NADIE CONOCE", pal="azul", layout="top"),
    F("pop_top5", "clickbait", "pop", "Top 5 rápido, un dato por escena, del menos al más impactante.",
      banner="TOP 5", pal="rosa", layout="top", fondo="zigzag", fuente="bebas"),
    F("pop_mito_realidad", "clickbait", "pop", "Plantea una creencia común (mito) y desmiéntela con el dato (realidad).", 1.2,
      banner="¿MITO O REALIDAD?", layout="mito", fuente="anton"),
    F("pop_nadie_te_dice", "clickbait", "pop", "Revela algo que casi nadie cuenta, con tono de confidencia.", 1.2,
      banner="NADIE TE DICE ESTO", pal="fuego", fondo="neon", cara="piensa"),
    F("pop_error_comun", "clickbait", "pop", "El error que casi todos cometen al ver un partido y cómo verlo con datos.",
      banner="EL ERROR QUE TODOS COMETEN", pal="rojo", fondo="cuadricula", cara="boom"),
    F("pop_secreto", "clickbait", "pop", "'El secreto de…': un patrón escondido en los números.",
      banner="EL SECRETO", pal="morado", fondo="foto", cara="piensa"),
    F("pop_dato_loco", "clickbait", "pop", "Un dato curioso que parece mentira, contado con humor.", 1.1,
      banner="DATO LOCO", pal="cian", fondo="zigzag", sticker="rayo", cara="risa"),
    F("pop_pov", "clickbait", "pop", "Formato POV: 'POV: eres el portero / el DT / el hincha…', en segunda persona.",
      banner="POV", pal="verde", fondo="color", fuente="archivo", cara="shock"),
    F("pop_quiz", "clickbait", "pop", "Pregunta al espectador (¿A o B?), deja 2 segundos y revela con el dato.",
      banner="¿LO SABÍAS? RESPONDE", pal="azul", fondo="cuadricula", cara="piensa", sticker="ojos"),
    F("pop_antes_ahora", "clickbait", "pop", "Antes vs ahora: cómo cambió algo del fútbol, con cifras.",
      banner="ANTES VS AHORA", layout="antes", pal="fuego"),
    F("pop_mira_esto", "clickbait", "pop", "Abre señalando algo concreto ('mira este número') sobre imagen de estadio.",
      banner="MIRA ESTO", pal="fuego", fondo="foto", cara="shock"),
    F("pop_1_de_cada_10", "clickbait", "pop", "'Solo 1 de cada 10 sabe esto': reto al espectador.",
      banner="1 DE CADA 10 LO SABE", pal="rosa", fondo="neon", sticker="fuego"),
    F("pop_por_que_nadie", "clickbait", "pop", "'¿Por qué nadie habla de esto?': un dato ignorado, explicado.",
      banner="¿POR QUÉ NADIE HABLA DE ESTO?", pal="negro", fondo="foto", cara="boom"),
    F("pop_increible", "clickbait", "pop", "Una racha o récord increíble, contado con energía.",
      banner="ESTO ES INCREÍBLE", pal="morado", fondo="color", fuente="bebas", cara="boom"),
    # ---------------- alarmista (motor alerta) ----------------
    F("alerta_ultima_hora", "alarmista", "alerta", "Noticia de última hora sobre un dato del día.", 1.2,
      banner="ÚLTIMA HORA", color="rojo"),
    F("alerta_ojo_dato", "alarmista", "alerta", "'Ojo con este dato': advertencia antes de un partido.",
      banner="OJO CON ESTE DATO", color="ambar"),
    F("alerta_urgente", "alarmista", "alerta", "Urgente sobre imagen real de estadio: el dato que cambia la lectura.",
      banner="URGENTE", color="rojo", fondo="foto"),
    F("alerta_atencion", "alarmista", "alerta", "Atención: patrón que se repite y casi nadie notó.",
      banner="ATENCIÓN", color="azul", cinta=False),
    F("alerta_roja", "alarmista", "alerta", "Alerta roja: el equipo/patrón en peor racha.",
      banner="ALERTA ROJA", color="rojo", radar=False),
    F("alerta_breaking", "alarmista", "alerta", "Breaking estilo cadena internacional, sobre foto real.",
      banner="BREAKING · EGG", color="rojo", fondo="foto", cinta=False),
    F("alerta_cuidado", "alarmista", "alerta", "'Cuidado con esto': el dato que desmiente lo que todos creen.",
      banner="CUIDADO CON ESTO", color="ambar", fondo="foto"),
    # ---------------- cartoon (motor toon) ----------------
    F("toon_clasico", "cartoon", "toon", "El Pibe cuenta una curiosidad con energía de dibujo animado.", 1.2),
    F("toon_comic", "cartoon", "toon", "Como una tira de cómic: viñeta, onomatopeyas, giro final.", 1.1,
      comic=True, fuente="Bangers"),
    F("toon_pastel", "cartoon", "toon", "Tierno y explicativo, como para alguien que recién empieza a ver fútbol.",
      pals=[3, 4, 6], fuente="Fredoka"),
    F("toon_noche", "cartoon", "toon", "El Pibe de noche, antes de los partidos: misterio con humor.", oscuro=True),
    F("toon_cuadros", "cartoon", "toon", "Juego de mesa / tablero: el dato como una jugada.", fondo="cuadros", pals=[1, 2, 5]),
    F("toon_ondas", "cartoon", "toon", "Hipnótico y loco: '¿te imaginás si…?'", fondo="ondas", pals=[0, 7, 4]),
    F("toon_comic_sin_pibe", "cartoon", "toon", "Cómic puro sin mascota: viñetas y golpes.", comic=True, mascota=False,
      fuente="Bangers"),
    F("toon_explica", "cartoon", "toon", "El Pibe explica un concepto (qué es una racha, una media, un patrón).",
      fuente="Fredoka", pals=[0, 3]),
    # ---------------- realista (motor real) ----------------
    F("real_tv", "realista", "real", "Como una transmisión de TV en vivo: datos en placas.", 1.2, estilo="tv", grade="vivo"),
    F("real_documental", "realista", "real", "Narrador de documental: pausado, con peso.", estilo="doc", grade="calido",
      luz="nublado"),
    F("real_cine", "realista", "real", "Tráiler de cine: frases cortas, tensión.", estilo="cine", grade="teal"),
    F("real_noticia", "realista", "real", "Noticiero: titular, zócalo y dato.", estilo="noticia", grade="frio"),
    F("real_deporte", "realista", "real", "Promo deportiva de alto voltaje.", 1.1, estilo="deporte", grade="vivo"),
    F("real_lluvia", "realista", "real", "Partido bajo la lluvia: épico y dramático.", estilo="tv", grade="frio",
      clima="lluvia", luz="nublado"),
    F("real_noche", "realista", "real", "La noche antes del partido, en la ciudad: misterio.", estilo="cine", grade="noche",
      luz="noche"),
    F("real_blanco_negro", "realista", "real", "Blanco y negro, clásico, historia del fútbol.", estilo="doc", grade="bn"),
    # ---------------- cámara 2.5D sobre estadio real (los que más crecen) ----------------
    F("pop_top3_estadio", "clickbait", "pop", "Top 3 en cuenta regresiva sobre tomas reales de estadio con cámara de cine.", 1.3,
      banner="TOP 3", pal="fuego", fondo="foto", layout="top", cara="boom"),
    F("pop_mito_estadio", "clickbait", "pop", "Mito o realidad sobre el estadio: la creencia arriba, el dato que la rompe abajo.",
      banner="¿MITO O REALIDAD?", pal="azul", fondo="foto", cara="piensa"),
    F("pop_espera_estadio", "clickbait", "pop", "'Espera al final' con tomas de estadio: la revelación en la última escena.", 1.2,
      banner="ESPERA AL FINAL", pal="morado", fondo="foto", sticker="ojos"),
    F("alerta_estadio_noche", "alarmista", "alerta", "Alerta sobre tomas de estadio de noche: el dato que nadie vio venir.",
      banner="ALERTA", color="azul", fondo="foto", luz="noche"),
    F("real_dron", "realista", "real", "Como un dron sobrevolando el estadio: épico, panorámico, la cifra gigante.", 1.2,
      estilo="deporte", grade="teal"),
    F("real_previa", "realista", "real", "La previa del partido como tráiler: tensión, cifras, cuenta regresiva.", 1.2,
      estilo="cine", grade="calido"),
    # ---------------- 100% animados (motor arte): 23 técnicas de animación ----------------
    F("arte_flash", "animado", "arte", "Animación Flash de los 2000: limitada, vectorial, con humor de internet viejo.", estilo="flash"),
    F("arte_stopmotion", "animado", "arte", "Stop motion de objetos sobre la mesa, cuadro a cuadro.", estilo="stopmotion"),
    F("arte_plastilina", "animado", "arte", "Plastilina animada: tierno, táctil, el dato moldeado.", estilo="plastilina"),
    F("arte_recortes", "animado", "arte", "Recortes de papel, movimientos bruscos y humor ácido (estilo serie de recortes).", estilo="recortes"),
    F("arte_manguera", "animado", "arte", "Cartoon de los años 30 (rubber hose): blanco y negro sepia, todo rebota.", estilo="manguera"),
    F("arte_squiggle", "animado", "arte", "Líneas que tiemblan (squigglevision): conversación nerviosa y graciosa.", estilo="squiggle"),
    F("arte_trapo", "animado", "arte", "Física de muñeco de trapo: el dato golpea y el muñeco sale volando.", estilo="trapo"),
    F("arte_cel", "animado", "arte", "Cel shading tipo anime/cómic plano: dramático, líneas de velocidad.", 1.2, estilo="cel"),
    F("arte_pixel", "animado", "arte", "Pixel art 8/16-bit: el dato como un videojuego retro (nivel, puntaje, jefe final).", 1.2, estilo="pixel"),
    F("arte_lowpoly", "animado", "arte", "Low poly estilo PlayStation 1: nostalgia gamer, polígonos que tiemblan.", estilo="lowpoly"),
    F("arte_voxel", "animado", "arte", "Voxel art de cubos 3D: el número construido bloque por bloque.", estilo="voxel"),
    F("arte_roto", "animado", "arte", "Rotoscopia: el estadio real calcado a línea, como un cómic vivo.", estilo="roto"),
    F("arte_papel", "animado", "arte", "Papercraft / origami: maqueta de papel doblado, cálida y artesanal.", estilo="papel"),
    F("arte_marioneta", "animado", "arte", "Teatro de marionetas articuladas: el presentador cuelga de hilos.", estilo="marioneta"),
    F("arte_libreta", "animado", "arte", "Libreta animada (flipbook) en un cuaderno, a lápiz.", estilo="libreta"),
    F("arte_tiza", "animado", "arte", "Pizarra con tiza: la clase del profe de estadística.", 1.1, estilo="tiza"),
    F("arte_vhs", "animado", "arte", "Cinta VHS dañada: archivo secreto de los 90.", 1.1, estilo="vhs"),
    F("arte_palitos", "animado", "arte", "Muñecos de palitos peleando el dato (estilo animaciones de palitos).", 1.1, estilo="palitos"),
    F("arte_sombras", "animado", "arte", "Teatro de sombras chinescas: misterio, una leyenda contada con datos.", estilo="sombras"),
    F("arte_ascii", "animado", "arte", "Animación hecha con caracteres de texto: modo hacker.", estilo="ascii"),
    F("arte_dither", "animado", "arte", "Trama de puntos monocromática, paleta mínima: estilo Mac de 1984.", estilo="dither"),
    F("arte_capas", "animado", "arte", "2.5D parallax ilustrado: capas planas de paisaje que se mueven a distintas velocidades.", estilo="capas"),
    F("arte_garabato", "animado", "arte", "Garabato a propósito mal dibujado (estilo MS Paint): humor absurdo.", 1.1, estilo="garabato"),
    # ---------------- editorial (estilo de la casa desde el 20-dic-2026) ----------------
    F("ed_analisis", "editorial", "real", "La pregunta del partido y la evidencia: 2-3 cifras con su contexto, sobre placas limpias.", 1.4,
      estilo="doc", grade="frio", luz="nublado"),
    F("ed_informe", "editorial", "real", "Informe de datos: titular sobrio, cifra principal, comparación con la media de la liga.", 1.3,
      estilo="noticia", grade="frio"),
    F("ed_previa", "editorial", "real", "Previa de analista: cómo llegan los dos equipos, en cifras, y qué decide el partido.", 1.3,
      estilo="tv", grade="calido"),
    F("ed_tendencia", "editorial", "real", "Una tendencia que se sostiene en el tiempo: el número, el periodo y por qué importa.", 1.1,
      estilo="doc", grade="calido"),
    F("ed_contraste", "editorial", "real", "Lo que parece frente a lo que dicen los datos, sin burla: dos cifras enfrentadas.", 1.1,
      estilo="doc", grade="bn"),
    F("ed_panorama", "editorial", "real", "Toma amplia del estadio y una sola cifra con mucho contexto: calma y peso.",
      estilo="cine", grade="frio", luz="nublado"),
    F("ed_senal", "editorial", "senal", "De ruido a dato: el número se forma con calma y se explica en una frase."),
    # ---------------- señal ----------------
    F("senal", "senal", "senal", "Partículas doradas: de ruido a dato."),
]

BY_ID = {f["id"]: f for f in FORMATOS}
MOTORES = sorted({f["motor"] for f in FORMATOS})


def brief(fid: str) -> str:
    f = BY_ID.get(fid)
    if not f:
        return ""
    nombre, _, tono = FAMILIAS[f["familia"]]
    return f"FORMATO {nombre} · {fid}: {f['brief']} Tono: {tono}{REGLA}"


def encaja(fid: str, tema: str | None) -> bool:
    return not tema or tema in TEMAS.get(fid, TODOS)


def _words(s: str) -> set[str]:
    import re
    import unicodedata
    s = "".join(c for c in unicodedata.normalize("NFKD", str(s or "").lower()) if not unicodedata.combining(c))
    return {w for w in re.findall(r"[a-z]{4,}", s)}


PLANOS = ("toon", "arte")      # flat 2D engines: out of rotation since every video is 3D now (goldglitch_tres)
import os as _os
EDITORIAL = _os.environ.get("REDES_ESTILO", "editorial") == "editorial"
# Dec 20 2026, owner: "lo veo muy niño, muy brainrot": the house style is editorial; no clickbait/alarm formats,
# no high-voltage promo or rain-drama looks
FUERA_EDITORIAL = {"clickbait", "alarmista", "cartoon", "animado"}
IDS_FUERA_EDITORIAL = {"real_deporte", "real_lluvia", "real_cine", "real_noche"}


def elegir(st: dict | None, tag: str, tema: str | None = None, estilo: str | None = None) -> str:
    """Weighted pick (clickbait first) among the formats that fit this video's theme, never one of the last 12 used.
    estilo: the researched production plan (techniques of the niche's top videos): formats whose brief matches it
    weigh much more."""
    recent = list((st or {}).get("formatos_recientes") or [])[-12:]
    vivos = [f for f in FORMATOS if f["motor"] not in PLANOS]       # 2D (cartoon / flat illustration) formats are retired
    if EDITORIAL:
        vivos = [f for f in vivos if f["familia"] not in FUERA_EDITORIAL and f["id"] not in IDS_FUERA_EDITORIAL]
    fit = [f for f in vivos if encaja(f["id"], tema)] or vivos
    cands = [f for f in fit if f["id"] not in recent] or fit
    rng = random.Random(int(hashlib.md5(f"fmt|{tag}".encode()).hexdigest()[:8], 16))
    want = _words(estilo) if estilo else set()
    match = lambda f: len(want & _words(f["brief"] + " " + f["familia"] + " " + f["id"].replace("_", " "))) if want else 0
    w = [FAMILIAS[f["familia"]][1] * f["peso"] * (1 + 3 * match(f)) for f in cands]
    fid = rng.choices(cands, weights=w, k=1)[0]["id"]
    if st is not None:
        st["formatos_recientes"] = (recent + [fid])[-30:]
    return fid
