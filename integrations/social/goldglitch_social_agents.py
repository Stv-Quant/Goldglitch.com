"""El equipo de agentes de redes de Goldglitch (Claude Haiku 5.5 por la API de Anthropic).

  Estratega         decide qué se publica hoy y a qué hora, con lo aprendido en el informe semanal
  Redactor          escribe el texto de cada pieza para Instagram, Facebook y TikTok
  Community manager lee los comentarios nuevos y responde, oculta o ignora
  Analista          revisa las métricas de la semana y deja notas para el Estratega

Los números nunca los inventa un agente: vienen de la web (picks y resultados) y se pasan como datos.
"""
from __future__ import annotations

import json
import os
import re

MODEL = os.environ.get("SOCIAL_MODEL", "claude-haiku-5-5")
IDEAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "redes_ideas.json")   # recent concepts: never repeat

DISRUPT = """ORIGINALIDAD (cada pieza tiene que poder distinguirse de las otras cien):
- Una idea por pieza, contada en 7 palabras: el hallazgo estadístico concreto, no un formato de moda.
- Lo distinto sale del DATO, no del disfraz: un ángulo que nadie está mirando (una tendencia de diez partidos, un
  contraste entre dos números, una comparación con el promedio de la liga, una anomalía, un récord en contexto).
- Nada de formatos de broma (horóscopos, unboxing, chats, memes) ni de giros forzados: el dato bien contado ya sorprende.
- Si la frase la podría publicar cualquier cuenta de fútbol, reescríbela con el número y el contexto que solo tenemos
  nosotros."""

BRAND = """Goldglitch Stats (easygoldglitch.com) es una plataforma colombiana de estadística deportiva: un modelo
calcula probabilidades de partidos de fútbol y publica un historial público de aciertos y fallos.
VOZ DE LA MARCA — Easy Gold Glitch: un analista de datos de fútbol serio, que escribe para gente que ve fútbol todos
los fines de semana y sabe del tema. Sobrio, preciso y seguro: explica el dato con su contexto (cuántos partidos, contra
quién, comparado con qué) y deja que el número impresione solo. Español colombiano natural y neutro, sin jerga juvenil
ni muletillas ("parce", "literal", "nivel", "o sea", "next level", "no cap", "qué nota"), sin lujo de utilería
(champaña, yates, palco) y sin hablarle al público como a niños: nada de "¡wow!", "¡uy!", "imaginate", "¿sabías
que…?" en cada pieza, ni signos de admiración. Emojis: ninguno en la voz ni en títulos; como mucho uno en el texto de
la publicación. El tono de referencia es el de un buen medio de análisis (The Athletic, Opta Analyst, StatsBomb) en
español.
Reglas que nunca se rompen:
- Es estadística, no apuestas: jamás uses las palabras cuota, cuotas, apuesta, apostar, apostador, casa de apuestas,
  stake, bank, "fija", "segura", "garantizado", "ganar plata/dinero" ni prometas resultados.
- Una probabilidad no es certeza: un 90% falla 1 de cada 10 veces. Dilo cuando hables de probabilidades.
- Usa SOLO los números que te dan en los datos. No inventes estadísticas, rachas ni porcentajes.
- Si los datos traen "investigacion" (el expediente del investigador), esos son los ÚNICOS hechos que puedes afirmar:
  cada número con el contexto que trae (periodo, número de partidos). Si algo no está en el expediente, no lo digas,
  por bueno que suene. Primero se investiga, después se habla.
- Contenido para mayores de 18 años.
- Si mencionas resultados, muestra también los fallos: la transparencia es la marca.

ALMA DE LA MARCA (manifiesto, en esto cree EGG y se nota en cada texto):
- El enemigo: los vendehumo que venden "fijas", muestran solo los aciertos y desaparecen cuando fallan. EGG es lo
  contrario: publica todo antes del partido y muestra los fallos. Eso es tener palabra.
- La creencia: el fútbol se disfruta el doble cuando lo entendés. Saber de verdad (no "sentirlo") te da la razón en
  la discusión, te hace ver el partido con otros ojos y te gana el respeto del parche.
- El héroe es el hincha, no la marca: le damos las herramientas para entender el partido mejor que nadie.
- La promesa: datos claros, honestos y gratis para empezar. Nunca plata, nunca certezas.
- El ritual: cada día, antes de los partidos, el parche mira a EGG; después, mira cómo le fue (aciertos y fallos).
Escribe con criterio: el dato primero, su contexto después, y una conclusión sobria que el lector pueda discutir.

AUDIENCIA — casi todos son HOMBRES de 18 a 40 años, hinchas de fútbol. Háblales a ellos, con conexión profunda:
- Lo que los mueve: tener la razón en la discusión del parche, ganarle a los amigos en saber de fútbol (bragging
  rights), la lealtad al equipo, la rivalidad y los clásicos, el orgullo, el estatus de "el que sabe", el ritual del
  partido con los amigos (la cerveza, el asado, el grupo de WhatsApp, la cancha del jueves), el gym, los carros, el reloj.
- El tono con ellos: de igual a igual, entre gente que sabe de fútbol. Les interesa el porqué de las cosas (táctica,
  rachas, rendimiento, contexto histórico), no que les hagan gracia. Respeta su inteligencia: cero infantilismo.
- Límite: el humor es sobre el fútbol, la rivalidad y los amigos. Nunca se denigra ni se cosifica a las mujeres ni a
  nadie (ni por género, orientación, raza, origen o cuerpo), nada sexual y nada de violencia: eso quema la cuenta y la
  marca."""

VIRAL = """Cómo se gana la atención de un hincha que sabe (sin trucos baratos):
- El primer segundo es el hallazgo: un número con contexto que contradice lo que se cree o que nadie está mirando.
  Concreto siempre (equipo, partido, cifra, periodo); jamás vaguedades ni promesas.
- Cada número lleva su referencia: "en sus últimos diez partidos", "el mejor registro de la liga esta temporada",
  "el doble que el promedio". Un número sin contexto no dice nada.
- Dos o tres datos por pieza, encadenados en una línea de razonamiento (dato → por qué pasa → qué significa para el
  próximo partido). Nada de listas de números sueltos.
- Transparencia: cuando hables del modelo, también sus fallos; la confianza es el activo.
- Participación adulta: una pregunta que se responde con un argumento o un nombre ("¿Cuál de los dos números pesa
  más?"), no retos infantiles ni "comentá DATO".
- Lo que se comparte es lo que hace quedar bien al que lo comparte: un dato exacto, verificable y bien explicado.
- Ritmo: frases cortas y claras, una idea por frase, sin adornos ni adjetivos de relleno ("increíble", "brutal",
  "impresionante")."""

BANNED = re.compile(r"\b(cuotas?|apuest\w*|apostar\w*|apostador\w*|stake|bank|fijas?|segur[oa]s?|garantiz\w*|"
                    r"gana(r|s)? (plata|dinero)|dinero f[aá]cil)\b", re.I)

POST_TYPES = {
    "resultados": "Resumen de los picks ya jugados (acertados y fallados) — carrusel + video vertical.",
    "picks_dia": "Los picks más probables de las ligas top (Champions, Premier, LaLiga, Serie A, Bundesliga, liga colombiana, Brasileirão, Liga MX, Argentina, Libertadores…) — carrusel premium.",
    "reel": "Reel vertical de ritmo rápido (cortes, zoom, destellos, beat original) con los picks top o los resultados — Instagram Reels, Facebook y TikTok.",
    "educativo": "Pieza educativa de una imagen sobre probabilidad o cómo leer los datos.",
    "pregunta": "Pregunta a la comunidad para generar comentarios y compartidos (imagen con la pregunta).",
    "mito_dato": "Mito vs dato sobre probabilidad o estadística deportiva (imagen).",
    "sabias_que": "'¿Sabías que…?' para Facebook (público adulto) y YouTube: un dato curioso, histórico o estadístico REAL del "
                  "fútbol o de los partidos del día (de los datos o titulares; nunca inventado), en imagen y video narrado.",
    "noticia": "Noticia o dato de fútbol del día para Facebook: un titular REAL de hoy (de los titulares de ESPN en los datos) "
               "explicado con contexto y, si aplica, la probabilidad del modelo para su próximo partido. Nunca inventar.",
    "nba": "Picks de la NBA (y NHL) para el público internacional: carrusel + reel narrado con los partidos de esta noche "
           "y sus probabilidades. Español neutro, mercados EE. UU. hispano, México y LATAM.",
    "meme": "Meme ORIGINAL de fútbol y datos en la voz de EGG (plantillas propias: tuit de EGG, 'Nadie / Literalmente "
            "nadie', expectativa vs realidad, POV, starter pack, no/sí, último momento, cuando, tier list, chat del parche, "
            "duelo) — imagen + reel corto, pensado para que el hombre lo mande al grupo de los amigos.",
}
TEXT_TYPES = {"educativo", "pregunta", "mito_dato", "sabias_que", "noticia"}
MEME_FORMATS = {
    "tweet": '{"texto": "el tuit (máx. 180 caracteres)"}',
    "nadie": '{"remate": "lo que viene después de Nadie: / Literalmente nadie: (máx. 90 caracteres)"}',
    "expectativa": '{"expectativa": "máx. 70 caracteres", "realidad": "máx. 70 caracteres"}',
    "pov": '{"texto": "situación en primera persona, empieza sin \'POV:\' (máx. 90 caracteres)", "emoji": "1 emoji"}',
    "starter": '{"titulo": "Starter pack de… (máx. 40)", "items": ["emoji + cosa (máx. 28)", "… 4 a 6 ítems"]}',
    "no_si": '{"no": "lo que EGG no hace (máx. 60)", "si": "lo que EGG sí hace (máx. 60)"}',
    "noticia": '{"titular": "titular REAL de tendencias_del_momento, resumido sin cambiar los hechos (máx. 90)", '
               '"reaccion": "la reacción de EGG (máx. 110)"}',
    "cuando": '{"cuando": "Cuando… (situación del momento, máx. 90)", "reaccion": "Yo / EGG: … (máx. 90)"}',
    "tier": '{"titulo": "Tier list de… (máx. 40)", "S": ["1 a 3 ítems cortos"], "A": ["…"], "B": ["…"]}',
    "chat": '{"grupo": "nombre del grupo de amigos (máx. 30, ej. \'Fútbol los jueves ⚽\')", '
            '"mensajes": [{"de": "nombre de pila (pueden ser personajes fijos del universo EGG: Mateo el Profe, Santiago el Tiburón, Valeria; o amigos del parche)", "texto": "máx. 70"}, "… 3 a 5 mensajes; el último es de EGG con el dato"]}',
    "impopular": '{"opinion": "Opinión impopular: … (máx. 90, respaldada por los datos dados)", "dato": "el dato que la respalda (máx. 70)"}',
    "reto": '{"titulo": "el reto (máx. 50, ej. \'Si acertás estos 3 sos DT\')", "opciones": ["3 preguntas cortas de fútbol con 2 opciones cada una"]}',
    "giro": '{"setup": "la promesa / situación (máx. 90)", "giro": "el plot twist con un dato real (máx. 90)"}',
    "duelo": '{"izquierda": "Tu amigo / el parche (máx. 18)", "izq_texto": "lo que dice (máx. 60)", '
             '"derecha": "Vos con datos / EGG (máx. 18)", "der_texto": "lo que dice (máx. 60)"}',
}   # one text card (+ CTA in the vertical version)


NET_VOICE = {   # one brand (a private members' data club: quiet luxury, sharp, confident), four ways of talking
    "instagram": "INSTAGRAM (18-30): lujo silencioso y estética; frases cortas que se guardan y se mandan por DM; la "
                 "primera línea (125 caracteres) lleva el partido o el equipo y el dato, como algo que alguien buscaría.",
    "facebook": "FACEBOOK (30-55): anfitrión del club que conversa; frases completas y cálidas, el dato explicado con "
                "calma y una pregunta para opinar con argumentos; nada de jerga juvenil.",
    "tiktok": "TIKTOK (la red PRINCIPAL, 18-30): socio del club con swagger; la primera línea es lo que la gente "
              "escribe en el buscador de TikTok ('Real Madrid vs PSV quién gana', 'estadísticas Champions hoy') dicho "
              "con naturalidad, luego el remate y una pregunta de una palabra.",
    "youtube": "YOUTUBE SHORTS (búsqueda, público internacional): título que responde lo que la gente busca, con "
               "equipos y competición; claro y sin jerga local.",
}


SAFE_RULE = (" REGLA TIKTOK (su política prohíbe promover apuestas): habla como analista de estadística deportiva. NUNCA "
             "'pick', 'apuesta', 'cuota', 'mercado', 'parlay', 'fija', 'stake', '+18' ni 'entra o no entra'; di 'dato', "
             "'probabilidad', 'el modelo dice', '¿se cumple o no?'. Nada que invite a apostar.")


def _metodo(palanca: str | None, gancho: str | None = None, cierre: str | None = None, estructura: str | None = None) -> str:
    """The EGG method's lever and hook formula for this piece (goldglitch_metodo); empty if the module is missing."""
    try:
        import goldglitch_metodo as M
        return M.instruccion(palanca, gancho, cierre, estructura)
    except Exception:
        return ""


def red_destino(post: dict) -> str:
    """Pieces made for one network get that network's voice; the two daily pieces (picks and results) go everywhere."""
    return _red_destino(post) + (SAFE_RULE if "tiktok" in (post.get("redes") or ["tiktok"]) else "")


def _red_destino(post: dict) -> str:
    nets = [n for n in (post.get("redes") or []) if n in NET_VOICE]
    if not nets or len(nets) > 1:
        return "todas las redes (pieza obligatoria del día: picks de la mañana o resultados de la noche)"
    return (f"SOLO {NET_VOICE[nets[0]]} Esta pieza es exclusiva de esa red: escríbela pensando en ese público (los "
            "textos de las otras redes pueden ser breves).")


class Agents:
    def __init__(self, api_key: str | None, offline: bool = False):
        import goldglitch_claude_cli as CLI
        self.cli = not offline and not api_key and CLI.available()     # Claude Pro through Claude Code
        self.offline = offline or (not api_key and not self.cli)
        self.client = None
        if not self.offline and not self.cli:
            import anthropic
            self.client = anthropic.Anthropic(api_key=api_key)

    # ------------------------------------------------------------ core
    def _json(self, role: str, task: str, max_tokens: int = 1500) -> dict:
        if self.offline:
            raise RuntimeError("offline")
        if self.cli:
            import goldglitch_claude_cli as CLI
            return CLI.ask_json(f"Eres el {role} del equipo de redes de Goldglitch.\n\n{BRAND}", task)
        last = None
        for _ in range(2):
            msg = self.client.messages.create(
                model=MODEL, max_tokens=max_tokens,
                system=f"Eres el {role} del equipo de redes de Goldglitch.\n\n{BRAND}\n\nResponde SOLO con un objeto JSON válido, sin texto adicional.",
                messages=[{"role": "user", "content": task}])
            text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text").strip()
            text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
            try:
                return json.loads(text[text.find("{"): text.rfind("}") + 1])
            except ValueError as e:
                last = e
        raise RuntimeError(f"El {role} no devolvió JSON válido: {last}")

    @staticmethod
    def clean(text: str) -> str | None:
        """Hard stop for wording that would turn a statistics account into a betting one."""
        return None if BANNED.search(text or "") else text

    # ------------------------------------------------------------ Estratega
    def plan(self, today: str, facts: dict, memory: str) -> list[dict]:
        default = []
        if facts["results"]:
            default.append({"type": "resultados", "time": "09:00", "angle": "Transparencia: cómo nos fue"})
        if facts["upcoming"]:
            default.append({"type": "picks_dia", "time": "11:30", "angle": "Lo más probable de hoy según el modelo"})
        default.append({"type": "educativo", "time": "19:00", "angle": "Qué significa una probabilidad"})
        if self.offline:
            return default
        try:
            out = self._json("Estratega", f"""Hoy es {today} (hora de Colombia).
Tipos de publicación disponibles: {json.dumps(POST_TYPES, ensure_ascii=False)}
Datos de hoy: {len(facts['upcoming'])} picks de 80% o más en las próximas 36 h; {len(facts['results'])} picks ya jugados
para resumir; historial: {json.dumps(facts['record'])}.
Lo aprendido en semanas anteriores (puede estar vacío):
{memory or '—'}

Arma el plan de HOY: entre 4 y 6 publicaciones. "resultados" solo si hay picks jugados; "picks_dia" solo si hay picks
próximos. Horas entre 07:00 y 23:00, formato HH:MM, separadas al menos 90 minutos. Para cada una da un ángulo (gancho
editorial) distinto y, si es "educativo", el tema concreto.
Formato: {{"posts":[{{"type":"...","time":"HH:MM","angle":"...","topic":"..."}}]}}""")
            posts = [p for p in out.get("posts", []) if p.get("type") in POST_TYPES and re.fullmatch(r"\d{2}:\d{2}", str(p.get("time", "")))]
            posts = [p for p in posts if (p["type"] != "resultados" or facts["results"]) and (p["type"] != "picks_dia" or facts["upcoming"])]
            return posts[:6] or default
        except Exception:
            return default

    # ------------------------------------------------------------ Redactor
    def write(self, post: dict, data: dict) -> dict:
        """→ {cover_title, cover_subtitle, ig, fb, tiktok, hashtags[]} (plus edu_title/edu_body for 'educativo')."""
        fallback = self._fallback(post, data)
        if self.offline:
            return fallback
        similar_note = ""
        for _ in range(3):
            try:
                recent = self.recent_ideas()
                out = self._json("Redactor", f"""Escribe los textos de esta publicación.
{VIRAL}
{DISRUPT}

ANTES de escribir, busca en silencio 3 hallazgos distintos en los datos (una tendencia, un contraste, una comparación)
y elige el más sólido y el que menos se está contando. Piezas ya publicadas (no repitas el hallazgo, el gancho ni la
estructura de ninguna): {json.dumps(recent, ensure_ascii=False) if recent else '—'}

Tipo: {post['type']} — {POST_TYPES[post['type']]}
Ángulo: {post.get('angle')}  Tema: {post.get('topic') or '—'}
Gancho pedido por el comité de crecimiento: {post.get('hook') or '—'}
{_metodo(post.get('palanca'), post.get('gancho'), post.get('cierre'), post.get('estructura'))}
{similar_note}
Llamado a la acción pedido por el comité: {post.get('cta') or 'registrarse gratis (sin pagar nada) para recibir alertas y ver las estadísticas a detalle'}
Red de destino: {red_destino(post)}
Dato ancla (pick de 85%+ de hoy): {json.dumps(data.get('pick_ancla'), ensure_ascii=False) if data.get('pick_ancla') else 'no hay'}
— si hay dato ancla, TODA la pieza (imagen, video y texto) gira en torno a él: nómbralo en reel_hook o voz_hook, usa
  sus porcentajes de quién gana y conéctalo con el tema (un meme del partido, una noticia de esos equipos…).
GANCHOS (sin mentir, sin dinero, sin apuestas): el hallazgo en la primera frase, con su número y su contexto; si hay
  una promesa ("el dato más fuerte va al final"), se cumple; la respuesta está siempre en el video.
Formato visual del video: {data.get('formato_visual') or 'libre'} — escribe reel_hook, reel_sub y la voz con ESE tono; que
  cada pieza se sienta distinta de la anterior.
Modo: {data.get('modo', 'pick')} — "pick": muestra el pick y su mercado con claridad. "fomo": genera CURIOSIDAD y ganas
  de saber más: muestra quién gana según el modelo y el porcentaje del pick, pero NO reveles el mercado (está oculto en
  el enlace del perfil); urgencia real (el partido es hoy), invita a comentar "DATO" o a ir al perfil. Nada de promesas
  falsas, ni dinero, ni "fijas".
Datos (únicos números permitidos): {json.dumps(data, ensure_ascii=False)}
{self._historia_ask() if data.get("historia") else ''}

Entrega:
- cover_title: título de portada, máx. 38 caracteres. Es la MINIATURA que decide si alguien toca el video: 2 a 5
  palabras, una sola idea, un número o un nombre famoso cuando lo haya, y una brecha de curiosidad ("Pasó 3 de cada
  100", "Nadie remata más que él", "¿Se cae el invicto?"). Nada genérico ("Datos del partido", "Análisis de hoy").
- cover_subtitle: subtítulo de portada, máx. 90 caracteres.
- ig: texto para Instagram (máx. 900 caracteres): el hallazgo en la primera línea, el contexto en dos o tres frases,
  una pregunta que se responda con un argumento. La marca solo si MENCIÓN DE MARCA lo pide (enlace de la bio).
- fb: texto para Facebook (máx. 700 caracteres), explicado con calma; https://easygoldglitch.com solo si MENCIÓN DE
  MARCA lo pide.
- tiktok: texto para TikTok (máx. 220 caracteres): primera línea BUSCABLE y natural (equipos/competición + lo que
  la gente quiere saber: "quién gana", "estadísticas", "cuántos goles"), luego el remate y una pregunta corta.
- hashtags: 15 a 20 hashtags sin '#', ORDENADOS del más específico al más general: primero los equipos y la
  competición del dato (realmadrid, psv, championsleague), luego el tema (estadisticasdefutbol, datosdefutbol), al final
  1 general (futbol). PROHIBIDOS los de relleno: fyp, parati, viral, foryou, trending, explore. Nada de apuestas.
  (Cada red usa solo los primeros: TikTok 5, Instagram 8, YouTube 3, Facebook 2.)
- reel_hook: el gancho del primer segundo (ver HOOKS), el mejor de 5, máx. 70 caracteres, sin emojis. Sale en
  pantalla palabra por palabra, en grande. hooks_descartados: los otros 4 que pensaste.
- reel_sub: segunda línea del reel, máx. 40 caracteres.
{"- edu_title (máx. 50 caracteres) y edu_body (3 a 5 frases cortas, una por línea) para la imagen." if post['type'] in TEXT_TYPES else ''}
{self._meme_ask(post) if post['type'] == 'meme' else ''}
{"Si en los datos hay tendencias_del_momento, monta el gancho y el texto sobre la que más pegue con esta pieza (sin inventar hechos)." if data.get("tendencias_del_momento") and post['type'] != 'meme' else ''}
{"QUE LA GENTE APRENDA: cada video explica de dónde sale el número (racha, goles promedio, localía, historial) con palabras simples; más datos y predicciones, menos relleno. Usa rachas_del_dia cuando existan." }
{"Mira visto_en_redes_hoy (lo que nuestros agentes vieron en tendencia dentro de cada red): copia el ESTILO de los ganchos y formatos que más se repiten, nunca su contenido." if data.get("visto_en_redes_hoy") else ''}
{self._seo_ask(post)}
{self._market_ask(post)}
{self._net_ask(post)}
No escribas hashtags dentro de ig, fb ni tiktok (van aparte) y no uses "#" para numerar: escribe "Nº1" o "el 1".
PARTIDOS Y FECHAS (crítico): la hora actual está en los datos ("ahora"). Solo presenta como futuro un partido que esté en
los datos de próximos partidos con su hora; los resultados van en pasado. Los titulares y tendencias son noticias que YA
pasaron: nunca los presentes como un partido por jugarse ni inventes un partido. Si dudas de si ya se jugó, no lo menciones.
HOOKS (el gancho decide todo en el primer segundo y medio; es lo más importante de la pieza):
- Antes de escribir, piensa 5 ganchos distintos para esta pieza y quédate con el MEJOR (el más específico, el que más
  obliga a quedarse a ver la respuesta). Devuelve los otros 4 en "hooks_descartados".
- Fórmulas de referencia (la que manda es la FÓRMULA DEL GANCHO del método, si viene):
  · El dato con contexto: "El Arsenal ganó 9 de sus últimos 10 partidos en casa; nadie en la Premier tiene más."
  · El contraste: "Es el equipo que más remata de la liga y el tercero que menos goles hace."
  · La comparación: "Solo dos equipos en Europa llegan a diciembre sin perder de local. Uno juega hoy."
  · La pregunta analítica: "¿Por qué el Nacional gana más cuando tiene menos el balón?"
- Prohibido en ganchos: dinero, ganar plata, apuestas, "imaginate que te ganás…", hacerse rico, cuotas, premios (es
  lo que hace que TikTok baje los videos). El premio del gancho es SABER algo antes que los demás.
- Debe salir de los datos de la pieza (equipo, partido, mercado o dato ancla) y la respuesta tiene que estar en el
  video: nunca prometas algo que el video no muestra. Máximo 12 palabras.
- Nada de ganchos genéricos ("mirá esto", "los datos de hoy", "3 partidos, 1 dato", "el dato que nadie mira").
- No uses la palabra "parche" en ganchos ni títulos.
- voz_cierre: cierre (máx. 25 palabras) que sigue el CIERRE DE ESTA PIEZA del método; sobrio, sin repetir fórmulas
  de otras piezas. {self._mencion(post)}
VOZ DEL VIDEO (todo lo que empieza por voz_ y cada "voz" de las escenas): un analista que explica un hallazgo a
  alguien que sabe de fútbol. Natural y bien dicho, como un buen comentarista de análisis, no como un locutor de
  boletín ni como un amigo echando chistes. La marca, cuando se nombra, se dice completa: "Easy Gold Glitch".
  - Ritmo variado, frases completas y claras; sin muletillas, sin "mirá", "ojo", "imaginate", "¡uy!", "parce".
  - Los números se dicen bien: "nueve de sus últimos diez", "casi dos goles por partido", "el 62 por ciento de la
    posesión"; un número por frase y siempre con su referencia (contra quién, en cuántos partidos, comparado con qué).
  - La línea de razonamiento manda: qué pasó o qué dice el dato → por qué → qué esperar. Cero relleno.
  - Prohibido sonar a comunicado o a manual ("cabe resaltar", "es importante mencionar", "en conclusión") y prohibido
    sonar infantil (admiraciones, onomatopeyas, retos de patio).
  Somos objetivos: datos, no opiniones de hincha.
GRATIS: Easy Gold Glitch es gratuito. Solo si la pieza lo pide (MENCIÓN DE MARCA más abajo) se dice, una vez y sin
insistir. Nunca hables de planes de pago, precios ni suscripciones.
MARCAS: NUNCA nombres casas de apuestas ni ligas por su patrocinador de apuestas (di "liga colombiana", no "Liga BetPlay"); nada de raspa y gana, loterías ni dinero.
SEO NATURAL (que suene a persona, no a lista de palabras clave): en los datos vienen "busquedas_reales" (lo que la gente
escribe en YouTube/Google/TikTok). Toma UNA de esas búsquedas (sin palabras de apuestas) y dila como la diría alguien en
la primera línea de tiktok/ig y en el título de YouTube; nunca repitas la misma palabra clave dos veces ni pongas listas
de términos. La voz en off también nombra los equipos y la competición: TikTok y YouTube indexan lo que se dice.
Cada red tiene su manera de hablar (ver "Red de destino"); el texto de una red NUNCA es copia del de otra.
VOZ HUMANA, NO DE IA: frases como las escribiría un analista real; como mucho 1 emoji por texto (ninguno en
títulos, voz ni textos de imagen); nada de muletillas repetidas ("o sea", "next level", "literal") en cada pieza, nada de
listas de emojis ni de frases de plantilla ("¡No te lo pierdas!", "Descubre", "Increíble"). En fb nunca pongas enlaces.
- concepto: el concepto elegido en máx. 7 palabras.
- ilustracion: EN INGLÉS, la descripción de la ilustración de fondo que pintará la IA, máx. 60 palabras, cinematográfica
  y de lujo PERO DEPORTIVA: parte SIEMPRE de "tema_ilustracion" (fútbol, baloncesto, estadio, balón, vestuario…) y
  ajústalo al tema de la pieza; nada de champaña, yates ni fiestas, y personas solo si el tema las trae. Nunca personas reales, futbolistas
  reales, escudos, logos, marcas ni texto; evita lo que la IA llena de letras falsas (camisetas vistas de espaldas con
  número, marcadores, carteles, pantallas, periódicos): mejor rostros, manos, balón, luces, estadio desenfocado. Si sale EGG: "a stylish young Colombian woman with long dark wavy hair with
  golden highlights and gold hoop earrings".
- yt_title: título del Short de YouTube (máx. 60 caracteres): empieza con los equipos o la competición como los
  busca la gente (ej. "Arsenal vs Chelsea: quién gana según los datos", "Real Madrid vs PSV, el dato que nadie mira");
  sin "pronóstico" ni palabras de apuestas, sin hashtags, sin emojis, sin mayúsculas sostenidas.
- voz_hook: la misma pregunta de reel_hook dicha con naturalidad (puede añadir 2-4 palabras). voz_cierre: ver HOOKS.
- yt: descripción de YouTube (3 a 5 líneas): la primera con palabras clave de búsqueda, luego el valor, y el enlace
  https://easygoldglitch.com/?ref=yt_desc ; +18; sin hashtags.
- audio_vibe: la vibra del audio en tendencia que debe sonar en el reel (ej. "épico de estadio", "comedia", "tensión",
  "lujo chill", "phonk", "dramático"), en máx. 4 palabras; el audio lo elige el agente en la biblioteca de la red.
Formato JSON con esas claves.""", max_tokens=2000)
                if data.get("historia") and _ == 0:          # a researched piece never opens with a % or a cliché
                    import goldglitch_pauta as _P
                    if _P.hook_problem(str(out.get("reel_hook") or "")) or _P.hook_problem(str(out.get("voz_hook") or "")):
                        continue
                if _ < 2:                                   # never a copy of a recent piece
                    try:
                        import goldglitch_metodo as _M
                        sim, igual = _M.parecido([out.get(k, "") for k in ("reel_hook", "voz_hook", "cover_title", "voz_cierre")])
                    except Exception:
                        sim, igual = 0.0, ""
                    if sim >= 0.62:
                        similar_note = (f"OJO: tu versión anterior se parecía demasiado ({int(sim * 100)}%) a una pieza ya "
                                        f"publicada: \"{igual}\". Escribe un hallazgo, un gancho y un cierre distintos.")
                        continue
                texts = [out.get(k, "") for k in ("cover_title", "cover_subtitle", "ig", "fb", "tiktok", "edu_title", "edu_body")]
                texts.append(json.dumps(out.get("meme") or {}, ensure_ascii=False))
                if all(self.clean(t) is not None for t in texts) and out.get("ig") and out.get("fb"):
                    out["hashtags"] = [h.strip("#").replace(" ", "") for h in out.get("hashtags", []) if self.clean(h)][:30]
                    for k, v in list(out.items()):      # house rule: no "mor"
                        if isinstance(v, str):
                            v = re.sub(r"(^|\n)\s*[Mm][Oo][Rr]\b[,!.]?\s*(\w)", lambda m: m.group(1) + m.group(2).upper(), v)
                            out[k] = re.sub(r"\b[Mm][Oo][Rr]\b[,!]?\s*", "", v)
                    final = self.polish(post, data, {**fallback, **{k: v for k, v in out.items() if v}})
                    self.remember_idea(final)
                    return final
            except Exception:
                continue
        return fallback

    @staticmethod
    def _historia_ask() -> str:
        return """PIEZA DE INVESTIGACIÓN (manda sobre las fórmulas de gancho y de cierre de abajo): en los datos viene "historia":
algo que la gente está buscando y discutiendo HOY, con su pregunta que divide, dos posturas y el dato real de EGG.
- La pieza ES esa historia. reel_hook/voz_hook: el conflicto o la pregunta (toma uno de historia.ganchos o uno mejor),
  máx. 12 palabras, SIN porcentaje y sin "corazonada", "parche", "lo sentí" ni "según el modelo".
- historia_escenas: 4 a 8 escenas en orden, cada una {"etiqueta": "Qué pasó|Un lado|El otro lado|El dato|Tu turno",
  "grande": "máx. 6 palabras en pantalla", "chico": "máx. 10 palabras", "voz": "una o dos frases habladas, naturales"}:
  1-2 qué pasó (hechos concretos de historia.titular/fuentes), 1 postura_a, 1 postura_b, 1 el dato de EGG (historia.dato,
  rachas_de_la_historia o partido_hoy; aquí sí van los números), última: la pregunta de vuelta al público.
- voz_cierre: máx. 18 palabras: invita a comentar la postura; EGG se nombra una sola vez y sin vender.
- Si viene "plan_produccion" (cómo cuentan esta clase de historia los videos más vistos del nicho): sigue su
  primer_segundo, su estructura y su duración (más o menos 2,5 s por escena) y escribe las escenas para esas técnicas
  (si dice conteo, pon el número en "grande"; si dice comparativa, un lado por escena). Solo la forma: los hechos son
  los de la historia.
- Si viene "modo_tiktok": cúmplelo por encima de todo (TikTok bloquea lo que parezca apuestas): ni probabilidades
  de quién gana, ni pronósticos, ni "+18", ni enlaces, ni registro, ni "el modelo acertó".
- Los textos de cada red (ig, fb, tiktok, yt_title) hablan de la historia, no del modelo. Solo hechos de la historia y
  números de los datos: si no está, no lo digas."""

    @staticmethod
    def _mencion(post: dict) -> str:
        if post.get("marca"):
            return ("MENCIÓN DE MARCA: sí, una vez y al final: Easy Gold Glitch es gratis y el historial (aciertos y "
                    "fallos) es público; en el enlace del perfil (en Facebook, 'en la página').")
        return ("MENCIÓN DE MARCA: no. Esta pieza no habla de la marca, ni de registro, ni de que es gratis: termina en "
                "el dato y en el cierre del método.")

    @staticmethod
    def recent_ideas() -> list[str]:
        try:
            return json.load(open(IDEAS, encoding="utf-8"))[-25:]
        except (OSError, ValueError):
            return []

    def remember_idea(self, tx: dict) -> None:
        idea = " · ".join(str(tx.get(k) or "") for k in ("concepto", "reel_hook", "cover_title") if tx.get(k))[:160]
        if idea:
            try:
                with open(IDEAS, "w", encoding="utf-8") as f:
                    json.dump((self.recent_ideas() + [idea])[-40:], f, ensure_ascii=False)
            except OSError:
                pass

    # ------------------------------------------------------------ Jefa de copy + neuromarketing (control de calidad)
    def polish(self, post: dict, data: dict, tx: dict) -> dict:
        """Second pass: scores the piece against the neuromarketing checklist and rewrites what scores under 9."""
        keys = [k for k in ("cover_title", "cover_subtitle", "ig", "fb", "tiktok", "reel_hook", "reel_sub", "edu_title",
                            "edu_body", "meme") if tx.get(k)]
        try:
            out = self._json("Jefa de copy y neuromarketing", f"""Revisa esta pieza antes de publicarla. Eres la última filtro de calidad:
solo sale lo excelente.
{VIRAL}

Tipo: {post['type']} · Ángulo: {post.get('angle')}
Datos (únicos números permitidos): {json.dumps(data, ensure_ascii=False)[:3000]}
Pieza: {json.dumps({k: tx[k] for k in keys}, ensure_ascii=False)}

{DISRUPT}
Comprueba además que ningún partido presentado como futuro ya se haya jugado (compáralo con "ahora" y con las horas de
los datos) y que el texto no suene a IA (muletillas, exceso de emojis, frases de plantilla); si falla, reescríbelo.
Califica de 1 a 10: gancho del primer segundo, ORIGINALIDAD del hallazgo (¿lo está contando alguien más?), rigor
(cada número con su contexto, nada inventado), sobriedad (¿suena a analista serio o a contenido infantil? admiraciones,
onomatopeyas, jerga juvenil y emojis en la voz bajan la nota), claridad, valor para quien sabe de fútbol, llamado a la
acción y reglas de marca. Si algo está por debajo de 9, REESCRIBE esas
claves para subirlo (mismos límites de largo, mismos datos, sin hashtags dentro del texto, sin "#" para numerar).
Formato: {{"puntajes":{{...}}, "mejorado":{{solo las claves que reescribiste}}}}""", max_tokens=2000)
            better = out.get("mejorado") or {}
            fixed = {k: v for k, v in better.items() if k in keys and v and type(v) is type(tx[k])
                     and self.clean(json.dumps(v, ensure_ascii=False)) is not None}
            for k, v in list(fixed.items()):
                if isinstance(v, str):
                    fixed[k] = re.sub(r"\b[Mm][Oo][Rr]\b[,!]?\s*", "", v)
            if fixed.get("fb") and "easygoldglitch.com" in str(tx.get("fb") or "") and "easygoldglitch.com" not in fixed["fb"]:
                fixed.pop("fb")
            return {**tx, **fixed, "puntajes": out.get("puntajes") or {}}
        except Exception:
            return tx

    @staticmethod
    def _meme_ask(post: dict) -> str:
        fmt = post.get("meme_formato") if post.get("meme_formato") in MEME_FORMATS else ""
        opts = "\n".join(f"  {k}: {v}" for k, v in MEME_FORMATS.items())
        return ("- meme_formato: " + (f'"{fmt}" (lo pidió el comité)' if fmt else "elige uno de: " + ", ".join(MEME_FORMATS)) +
                f"\n- meme: objeto según el formato:\n{opts}\n"
                "- tendencia_usada: qué tendencia de tendencias_del_momento usaste (titular, búsqueda o hashtag), tal cual.\n"
                "  El meme TIENE que montarse en algo que esté pasando HOY (un titular de fútbol, una búsqueda en tendencia, "
                "un hashtag de TikTok) y conectarlo con el fútbol y los datos. Nunca inventes una noticia, un resultado ni una "
                "frase de una persona real; nada de tragedias, política ni burlas a personas. Si no hay tendencias, no uses "
                "'noticia'.\n  Humor de fútbol que cualquier hincha entiende (el amigo "
                "que 'sabe de fútbol', el VAR, el minuto 90, el que dice que su equipo ganaba fijo…), con el giro EGG de "
                "datos y lujo con clase. Original: nada de personajes, marcas ni imágenes de memes famosos. Nunca te burles "
                "de un grupo de personas; sí del fútbol y de nosotros mismos.")

    @staticmethod
    def _net_ask(post: dict) -> str:
        nets = post.get("redes") or []
        tips = {"instagram": "Instagram: público joven que viene por los picks; directo, visual, gancho fuerte.",
                "facebook": "Facebook: público más adulto; tono cercano y claro, '¿Sabías que…?', datos y contexto, sin jerga juvenil.",
                "tiktok": "TikTok: tendencia del día, ritmo y gancho de 1 segundo.",
                "youtube": "YouTube: título y descripción con búsquedas reales, más datos."}
        sel = [tips[n] for n in nets if n in tips]
        extra = {"manana": "Esta es la cita OBLIGATORIA de la mañana: los picks del día (menos de 5, equipos famosos); que se "
                           "sienta como la cita diaria.",
                 "tarde": "Esta es la cita OBLIGATORIA de la tarde: estadísticas de los partidos de hoy que faltan.",
                 "noche_stats": "Reel/short OBLIGATORIO de la noche: estadísticas de los partidos de esta noche, claras y con ritmo.",
                 "noche": "Esta es la cita OBLIGATORIA de la noche: cómo le fue al modelo con los picks de hoy, aciertos y "
                          "fallos con honestidad.",
                 "noche_reel": "Reel/short OBLIGATORIO de resultados: aciertos y fallos de hoy, con honestidad.",
                 }.get(post.get("obligatorio") or "", "")
        return ("Redes de esta pieza y su público:\n- " + "\n- ".join(sel) + ("\n" + extra if extra else "")) if sel else extra

    @staticmethod
    def _market_ask(post: dict) -> str:
        mk, sg = (post.get("mercado") or "").upper(), (post.get("segmento") or "").lower()
        names = {"CO": "Colombia", "MX": "México", "US": "EE. UU. hispano", "AR": "Argentina", "ES": "España", "CL": "Chile",
                 "PE": "Perú", "LATAM": "toda Latinoamérica"}
        out = []
        if mk and mk != "CO":
            out.append(f"Mercado de esta pieza: {names.get(mk, mk)}. Usa ligas, rivalidades, horarios y referencias de ese "
                       "país, en un español neutro y sin regionalismos colombianos.")
        segs = {"comentaristas": "comentaristas y periodistas: dales el dato listo para decir al aire",
                "profesores": "profesores y estudiantes: usa el partido como ejemplo claro de probabilidad",
                "analistas": "analistas y entrenadores: profundidad y método, sin perder el gancho",
                "fantasy": "jugadores de fantasy: qué jugadores y partidos mirar con datos",
                "apostadores18": "adultos que apuestan (+18): solo estadística y gestión responsable, nunca incitar ni cuotas"}
        if sg in segs:
            out.append("Segmento: " + segs[sg] + ".")
        return "\n".join(out)

    @staticmethod
    def _seo_ask(post: dict) -> str:
        seo = post.get("seo") or {}
        if not (seo.get("hashtags") or seo.get("palabras")):
            return ""
        return (f"Banco SEO de hoy (Daniela): hashtags prioritarios {', '.join(seo.get('hashtags') or [])}; palabras clave "
                f"{', '.join(seo.get('palabras') or [])}. Usa 1 o 2 palabras clave de forma natural en la PRIMERA línea de "
                "ig y tiktok (las redes indexan el texto) y pon los hashtags prioritarios primero en tu lista.")

    @staticmethod
    def _fallback(post: dict, data: dict) -> dict:
        tags = ["futbol", "football", "soccer", "fyp", "parati", "viral", "championsleague", "premierleague", "laliga",
                "seriea", "bundesliga", "futbolcolombiano", "futbollatino", "futboleuropeo", "datosdefutbol",
                "statsfutbol", "golazo", "futbolcolombia", "libertadores", "estadistica", "datos", "probabilidad",
                "analisisdeportivo", "futbolconsdatos", "goldglitch", "goldglitchstats", "deportes"]
        h = data.get("historia")
        if isinstance(h, dict) and h.get("titular"):       # researched story without AI: built from the story itself
            hook = (h.get("ganchos") or [h.get("debate", "")])[0][:80]
            dato = h.get("dato") or next(iter(data.get("rachas_de_la_historia") or []), "")
            esc = [{"etiqueta": "Qué pasó", "grande": h["titular"][:44], "chico": h.get("por_que_hoy", "")[:60], "voz": h["titular"]}]
            for lab, k in (("Un lado", "postura_a"), ("El otro lado", "postura_b")):
                if h.get(k):
                    esc.append({"etiqueta": lab, "grande": h[k][:44], "chico": "", "voz": h[k]})
            if dato:
                esc.append({"etiqueta": "El dato", "grande": dato[:44], "chico": "", "voz": dato})
            esc.append({"etiqueta": "Tu turno", "grande": h.get("debate", "")[:44], "chico": "comenta tu postura",
                        "voz": h.get("debate", "")})
            body = f"{hook}\n\n{h['titular']}\n\n" + (f"{dato}\n\n" if dato else "") + f"{h.get('debate', '')} Te leo en comentarios."
            return {"cover_title": hook[:38], "cover_subtitle": h.get("debate", "")[:90], "reel_hook": hook, "voz_hook": hook,
                    "reel_sub": "", "historia_escenas": esc, "edu_title": hook[:50],
                    "edu_body": "\n".join(e["grande"] for e in esc[:5]), "ig": body, "fb": body, "tiktok": f"{hook} {h.get('debate', '')}"[:220],
                    "yt_title": h["titular"][:60], "yt": body[:400], "voz_cierre": "Comenta tu postura. Los datos, en Easy Gold Glitch.",
                    "hashtags": ["futbol", "datosdefutbol", "futbollatino"], "concepto": "historia del día"}
        if post["type"] == "resultados":
            won, n = data.get("won", 0), data.get("n", 0)
            t = f"Así le fue al modelo: {won} de {n}"
            body = (f"{t}.\n\nPublicamos todos los picks antes del partido y aquí están los resultados, aciertos y fallos.\n"
                    "Un 80% falla 1 de cada 5 veces: lo que medimos es si el modelo está bien calibrado.\n\n"
                    "Historial completo en el enlace de la bio. +18")
            return {"cover_title": "Resultados del modelo", "cover_subtitle": f"{won} de {n} picks acertados. Todo, también los fallos.",
                    "ig": body, "fb": body.replace("en el enlace de la bio", "en https://easygoldglitch.com/historial"),
                    "tiktok": f"{won} de {n}: así le fue al modelo. Probabilidad, no certeza.", "hashtags": tags}
        if post["type"] == "picks_dia":
            n = len(data.get("picks", []))
            body = (f"Lo más probable según el modelo: {n} picks de 80% o más.\n\n"
                    "Son probabilidades, no certezas: un 80% falla 1 de cada 5 veces.\n"
                    "Todas las estadísticas, partido a partido, en el enlace de la bio. +18")
            return {"cover_title": "Lo más probable hoy", "cover_subtitle": "Los picks del modelo con 80% o más.",
                    "ig": body, "fb": body.replace("en el enlace de la bio", "en https://easygoldglitch.com"),
                    "tiktok": "Lo más probable hoy según el modelo. Probabilidad, no certeza.", "hashtags": tags}
        if post["type"] == "meme":
            body = ("Nadie:\nLiteralmente nadie:\nEl amigo del club explicando por qué su equipo 'ya ganó' 🙄\n\n"
                    "Nosotros: probabilidades con datos y el historial público de aciertos y fallos 🥂\n"
                    "Mandáselo a ese amigo 👇\n\nTodo gratis en el enlace de la bio. +18")
            return {"cover_title": "Literalmente nadie:", "cover_subtitle": "Datos > corazonadas.",
                    "meme_formato": "nadie", "meme": {"remate": "Tu amigo explicando por qué su equipo 'ya ganó' 🙄"},
                    "ig": body, "fb": body.replace("en el enlace de la bio", "en https://easygoldglitch.com"),
                    "tiktok": "Todos tenemos ese amigo 🙄 ¿Cuál es el tuyo?", "hashtags": ["memesdefutbol", "futbolmemes", "humorfutbolero"] + tags}
        body = ("¿Qué significa que algo tenga 80% de probabilidad?\n\nQue de cada 10 veces, unas 8 sale y 2 no. "
                "Por eso medimos el modelo con cientos de partidos, no con uno.\n\nMás en el enlace de la bio. +18")
        return {"cover_title": "¿Qué es un 80%?", "cover_subtitle": "Probabilidad, no certeza.",
                "edu_title": "Un 80% no es una garantía", "edu_body": "De cada 10 veces, unas 8 sale.\nY unas 2 no.\nPor eso se mide con muchos partidos.\nNo con uno.",
                "ig": body, "fb": body.replace("en el enlace de la bio", "en https://easygoldglitch.com"),
                "tiktok": "¿Qué significa 90%? Probabilidad, no certeza.", "hashtags": tags}

    # ------------------------------------------------------------ Community manager
    def moderate(self, comments: list[dict]) -> list[dict]:
        """→ [{id, action: reply|hide|ignore, text}] in the same order."""
        if not comments:
            return []
        if self.offline:
            return [{"id": c["id"], "action": "ignore"} for c in comments]
        try:
            out = self._json("Community manager", f"""Estos son comentarios nuevos en nuestras publicaciones:
{json.dumps([{k: c[k] for k in ('id', 'net', 'user', 'text', 'post')} for c in comments], ensure_ascii=False)}

Para cada uno decide:
- "reply": responde breve (máx. 220 caracteres), amable y útil, en español de Colombia. Preguntas sobre la web:
  explica e invita a easygoldglitch.com. Si piden "la fija" o consejos de apuestas: aclara con respeto que mostramos
  probabilidades, no certezas, y que no damos asesoría. Críticas honestas: agradece y responde con datos o con el
  historial público (easygoldglitch.com/historial).
- "hide": insultos, odio, acoso, spam, estafas, enlaces sospechosos o promoción de apuestas.
- "ignore": emojis sueltos, comentarios sin contenido o que no necesitan respuesta.
Nunca prometas resultados ni uses lenguaje de apuestas.
Formato: {{"actions":[{{"id":"...","action":"reply|hide|ignore","text":"..."}}]}}""", max_tokens=3000)
            acts = {a.get("id"): a for a in out.get("actions", [])}
            res = []
            for c in comments:
                a = acts.get(c["id"], {"action": "ignore"})
                if a.get("action") == "reply" and not self.clean(a.get("text", "")):
                    a = {"action": "ignore"}
                res.append({"id": c["id"], "action": a.get("action", "ignore"), "text": (a.get("text") or "")[:300]})
            return res
        except Exception:
            return [{"id": c["id"], "action": "ignore"} for c in comments]

    # ------------------------------------------------------------ Analista
    def review(self, insights: list[dict], posts: list[dict], memory: str) -> str:
        if self.offline:
            return memory
        try:
            out = self._json("Analista", f"""Métricas de Instagram de los últimos 7 días: {json.dumps(insights, ensure_ascii=False)[:6000]}
Publicaciones hechas: {json.dumps(posts, ensure_ascii=False)[:4000]}
Notas anteriores: {memory or '—'}

Escribe notas prácticas para el Estratega de la próxima semana: qué tipos, horas y ángulos funcionaron mejor
(alcance, guardados, compartidos, comentarios), qué evitar y qué probar. Máximo 10 viñetas cortas.
Formato: {{"notes":"- ...\\n- ..."}}""", max_tokens=1200)
            return str(out.get("notes") or memory)[:4000]
        except Exception:
            return memory
