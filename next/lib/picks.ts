import type { Prediction } from "./contracts";

export type Pick = {
  key: string;
  label: string;
  p: number;
  /** Where it comes from: SQPC's group (Goles, Jugadores, Córners…) or resultado / mercado. */
  source: string;
  lo?: number | null;
  hi?: number | null;
  price?: number | null;
  book?: string | null;
  /** SQPC's confidence label ("Muy alta", "Alta"…), when it sent one. */
  grade?: string | null;
};

export const PICK_MIN = 0.9;      // highlighted in each match (90%+ since 2026-12-11; 80% from 2026-11-25, 75% before)
export const PICK_FEATURED = 0.9; // featured on the app home

/** Same wording as SQPC's tracker (label_of), so a pick on the page and its tracked result share one label. */
export function pickLabel(market: string | null | undefined, selection: string | null | undefined): string {
  const sel = selection ?? "", mk = market ?? "";
  if (!mk || sel.toLowerCase().includes(mk.toLowerCase())) return sel;
  if (sel && mk.toLowerCase().includes(sel.toLowerCase())) return mk;
  return `${mk}: ${sel}`;
}

const DC: Record<string, (h: string, a: string) => string> = {
  dc_1x: (h) => `${h} o empate`,
  dc_x2: (_h, a) => `Empate o ${a}`,
  dc_12: () => "No hay empate",
};

/** "Más de 2.5 goles" → "Menos de 2.5 goles" (and lowercase variants inside action labels). */
const flip = (label: string) => label.replace("Más de", "Menos de").replace("más de", "menos de");

/**
 * The model's most probable selections for a match: 1X2 outcomes, the published markets and the opposite side of
 * every over/under and "ambos marcan" market. Nothing is invented: each pick is a probability SQPC already published.
 */
export function picksFor(p: Prediction, home: string, away: string, min = PICK_MIN): Pick[] {
  // SQPC ranks its own selections (players, half-time, corners…): prefer those when the batch carries them.
  if (p.picks?.length) {
    const seen = new Set<string>();
    return p.picks
      .filter((k) => k.p >= min && k.p < 0.995)
      .map((k, i) => ({
        key: `sqpc_${i}`,
        label: pickLabel(k.market, k.selection),
        p: k.p, source: k.group, lo: k.lo, hi: k.hi, price: k.price, book: k.book, grade: k.grade,
      }))
      .sort((a, b) => b.p - a.p)
      .filter((x) => (seen.has(x.label) ? false : (seen.add(x.label), true)));
  }
  const out: Pick[] = [];
  const add = (key: string, label: string, prob: number | null | undefined, source: Pick["source"]) => {
    if (typeof prob === "number" && prob >= min && prob < 0.995) out.push({ key, label, p: prob, source });
  };
  add("win_home", `Gana ${home}`, p.outcome.home, "resultado");
  add("win_away", `Gana ${away}`, p.outcome.away, "resultado");
  add("draw", "Empate", p.outcome.draw, "resultado");
  for (const m of p.markets ?? []) {
    if (m.key.startsWith("pl_") || m.key.startsWith("reg_")) {
      add(m.key, m.label, m.p, "mercado");
      continue;
    }
    add(m.key, DC[m.key]?.(home, away) ?? m.label, m.p, "mercado");
    if (m.key === "btts_yes") add("btts_no", "Ambos marcan: No", 1 - m.p, "mercado");
    else if (/(^|_)over(_|$)/.test(m.key)) add(`${m.key}_under`, flip(m.label), 1 - m.p, "mercado");
  }
  const seen = new Set<string>();
  return out
    .sort((a, b) => b.p - a.p)
    .filter((x) => (seen.has(x.label) ? false : (seen.add(x.label), true)));
}
