import "server-only";
import type { ModelMetrics, Prediction } from "./contracts";
import { canViewSport, redactPrediction, type RedactedPrediction } from "./entitlements";
import { picksFor, type Pick } from "./picks";
import { hasTier } from "./plans";
import { getDB } from "./env";
import type { Tier } from "./plans";
import { PUBLIC_SPORTS as SPORTS, type Sport } from "./sports";

export type MatchView = {
  id: string;
  sport: Sport;
  kickoffAt: number;
  status: string;
  homeScore: number | null;
  awayScore: number | null;
  venue: string | null;
  competition: { id: string; name: string; country: string | null };
  home: { id: string; name: string; short: string };
  away: { id: string; name: string; short: string };
  prediction: RedactedPrediction | null;
  /** Selections at ≥90% (Pro and Elite). Free accounts only get the count. */
  picks: Pick[];
  picksLocked: number;
};

type Row = {
  id: string; sport: Sport; kickoff_at: number; status: string;
  home_score: number | null; away_score: number | null; venue: string | null;
  competition_id: string; competition_name: string; competition_country: string | null;
  home_id: string; home_name: string; home_short: string | null;
  away_id: string; away_name: string; away_short: string | null;
  payload: string | null;
};

const SELECT_TEMPLATE = `
  SELECT m.id, m.sport, m.kickoff_at, m.status, m.home_score, m.away_score, m.venue,
         c.id AS competition_id, c.name AS competition_name, c.country AS competition_country,
         th.id AS home_id, th.name AS home_name, th.short_name AS home_short,
         ta.id AS away_id, ta.name AS away_name, ta.short_name AS away_short,
         (SELECT __PAYLOAD__ FROM predictions p WHERE p.match_id = m.id ORDER BY p.generated_at DESC LIMIT 1) AS payload
    FROM matches m
    JOIN competitions c ON c.id = m.competition_id
    JOIN teams th ON th.id = m.home_team_id
    JOIN teams ta ON ta.id = m.away_team_id`;
const BASE_SELECT = SELECT_TEMPLATE.replace("__PAYLOAD__", "p.payload");
// The match list only needs the 1X2: skip the heavy parts (distributions, score matrix, players).
// The match list only needs the 1X2 and the picks at 90%+. SQLite (D1) builds that small object so the Worker does not
// parse 40–60 KB per match: with hundreds of matches that parsing alone used to exceed the Worker's CPU limit.
const LIST_PAYLOAD = `json_object(
  'matchId', p.match_id,
  'modelVersion', json_extract(p.payload, '$.modelVersion'),
  'generatedAt', json_extract(p.payload, '$.generatedAt'),
  'outcome', json_extract(p.payload, '$.outcome'),
  'features', json('[]'), 'lines', json('[]'),
  'sqpcPicks', COALESCE(json_array_length(p.payload, '$.picks'), 0),
  'picks', json(COALESCE((SELECT json_group_array(json_object(
      'group', json_extract(value, '$.group'), 'market', json_extract(value, '$.market'),
      'selection', json_extract(value, '$.selection'), 'p', json_extract(value, '$.p'),
      'lo', json_extract(value, '$.lo'), 'hi', json_extract(value, '$.hi'), 'price', json_extract(value, '$.price'),
      'book', json_extract(value, '$.book'), 'grade', json_extract(value, '$.grade')))
    FROM json_each(p.payload, '$.picks') WHERE json_extract(value, '$.p') >= 0.9 AND json_extract(value, '$.p') < 0.995), '[]')),
  'markets', CASE WHEN COALESCE(json_array_length(p.payload, '$.picks'), 0) > 0 THEN json('[]')
    ELSE json(COALESCE((SELECT json_group_array(json(value)) FROM json_each(p.payload, '$.markets')
      WHERE json_extract(value, '$.p') >= 0.9 OR json_extract(value, '$.p') <= 0.1), '[]')) END
)`;
const LIST_SELECT = SELECT_TEMPLATE.replace("__PAYLOAD__", LIST_PAYLOAD);

function short(name: string, s: string | null): string {
  return s ?? name.slice(0, 3).toUpperCase();
}

function toView(r: Row, tier: Tier): MatchView {
  let prediction: RedactedPrediction | null = null;
  let picks: Pick[] = [];
  if (r.payload) {
    try {
      const raw = JSON.parse(r.payload) as Prediction & { sqpcPicks?: number };
      prediction = redactPrediction(raw, tier);
      // List rows carry only SQPC's picks at 90%+; if SQPC ranked picks but none reached 90%, there are none.
      picks = raw.sqpcPicks && !raw.picks?.length ? [] : picksFor(raw, r.home_name, r.away_name);
    } catch {
      prediction = null;
    }
  }
  const proPicks = hasTier(tier, "pro");
  return {
    id: r.id,
    sport: r.sport,
    kickoffAt: r.kickoff_at,
    status: r.status,
    homeScore: r.home_score,
    awayScore: r.away_score,
    venue: r.venue,
    competition: { id: r.competition_id, name: r.competition_name, country: r.competition_country },
    home: { id: r.home_id, name: r.home_name, short: short(r.home_name, r.home_short) },
    away: { id: r.away_id, name: r.away_name, short: short(r.away_name, r.away_short) },
    prediction,
    picks: proPicks ? picks : [],
    picksLocked: proPicks ? 0 : picks.length,
  };
}

export async function listMatches(tier: Tier, fromMs: number, toMs: number): Promise<MatchView[]> {
  const db = await getDB();
  const sports = SPORTS.filter((s) => canViewSport(tier, s));
  const { results } = await db
    .prepare(
      `${LIST_SELECT}
       WHERE m.kickoff_at >= ? AND m.kickoff_at < ? AND m.sport IN (${sports.map(() => "?").join(",")})
       ORDER BY m.kickoff_at ASC LIMIT 1500`,
    )
    .bind(fromMs, toMs, ...sports)
    .all<Row>();
  return results.map((r) => toView(r, tier));
}

/** Returns null when not found; `{ locked: true }` when the sport requires a higher tier. */
export async function getMatch(id: string, tier: Tier): Promise<MatchView | { locked: true; sport: Sport } | null> {
  const db = await getDB();
  const r = await db.prepare(`${BASE_SELECT} WHERE m.id = ? AND m.sport <> 'esports'`).bind(id).first<Row>();
  if (!r) return null;
  if (!canViewSport(tier, r.sport)) return { locked: true, sport: r.sport };
  return toView(r, tier);
}

export async function latestMetrics(): Promise<ModelMetrics[]> {
  const db = await getDB();
  const { results } = await db
    .prepare(
      `SELECT id, sport, competition_id, model_version, window_start, window_end, n, brier, log_loss, baseline_brier, calibration, generated_at
         FROM model_metrics WHERE sport <> 'esports' ORDER BY generated_at DESC LIMIT 12`,
    )
    .all<{
      id: string; sport: Sport; competition_id: string | null; model_version: string;
      window_start: number; window_end: number; n: number; brier: number; log_loss: number;
      baseline_brier: number | null; calibration: string; generated_at: number;
    }>();
  return results.map((r) => ({
    id: r.id,
    sport: r.sport,
    competitionId: r.competition_id ?? undefined,
    modelVersion: r.model_version,
    windowStart: r.window_start,
    windowEnd: r.window_end,
    n: r.n,
    brier: r.brier,
    logLoss: r.log_loss,
    baselineBrier: r.baseline_brier ?? undefined,
    calibration: JSON.parse(r.calibration),
    generatedAt: r.generated_at,
  }));
}
