import type { D1PreparedStatement } from "@cloudflare/workers-types";
import { ingestBatchSchema } from "@/lib/contracts";
import { hmacSha256Hex, safeEqual, sha256Hex } from "@/lib/crypto";
import { getDB } from "@/lib/env";
import { getIngestSecret } from "@/lib/ingestKey";
import { acceptedSports, filterBySport } from "@/lib/schema";
import { PUBLIC_SPORTS, isPublicSport, type Sport } from "@/lib/sports";
import { ensureTrackedTable, trackedPickStatements } from "@/lib/tracked";

const MAX_SKEW_MS = 5 * 60 * 1000;
const MAX_BODY_BYTES = 5 * 1024 * 1024;
const CHUNK = 100;

/**
 * SQPC → PWA publishing endpoint.
 * Headers: X-GG-Timestamp (epoch ms), X-GG-Signature = hex HMAC-SHA256(secret, `${timestamp}.${rawBody}`).
 * Idempotent on batchId.
 */
export async function POST(request: Request) {
  const { secret } = await getIngestSecret();
  if (!secret) return Response.json({ ok: false, error: "not_configured" }, { status: 503 });

  const ts = Number(request.headers.get("x-gg-timestamp"));
  const sig = request.headers.get("x-gg-signature") ?? "";
  if (!Number.isFinite(ts) || Math.abs(Date.now() - ts) > MAX_SKEW_MS) {
    return Response.json({ ok: false, error: "stale_or_missing_timestamp" }, { status: 401 });
  }

  const raw = await request.text();
  if (raw.length > MAX_BODY_BYTES) return Response.json({ ok: false, error: "payload_too_large" }, { status: 413 });

  const expected = await hmacSha256Hex(secret, `${ts}.${raw}`);
  if (!safeEqual(expected, sig)) return Response.json({ ok: false, error: "bad_signature" }, { status: 401 });

  let json: unknown;
  try {
    json = JSON.parse(raw);
  } catch {
    return Response.json({ ok: false, error: "invalid_json" }, { status: 400 });
  }
  const parsed = ingestBatchSchema.safeParse(json);
  if (!parsed.success) {
    return Response.json(
      { ok: false, error: "invalid_batch", issues: parsed.error.issues.slice(0, 20) },
      { status: 422 },
    );
  }
  const db = await getDB();
  const now = Date.now();

  const seen = await db.prepare("SELECT id FROM ingest_batches WHERE id = ?").bind(parsed.data.batchId).first();
  if (seen) return Response.json({ ok: true, duplicate: true });
  // A sport whose migration has not run yet (e.g. e-sports before 0009) is skipped instead of failing the batch.
  let accepted = null;
  try {
    accepted = await acceptedSports(db);
  } catch {
    accepted = null;
  }
  // E-sports are retired from the site (2026-12-11): their rows and tracked picks are dropped here, whatever SQPC sends.
  const ok = new Set<Sport>([...(accepted ?? PUBLIC_SPORTS)].filter(isPublicSport) as Sport[]);
  const { batch: b0, skipped } = filterBySport(parsed.data, ok);
  const b = { ...b0, trackedPicks: b0.trackedPicks.filter((t) => isPublicSport(t.sport)) };

  // Every upsert below only writes when something actually changed: SQPC re-sends the same matches, teams and
  // predictions every hour, and on D1's free plan each rewritten row counts toward the 100k writes/day limit.
  const stmts: D1PreparedStatement[] = [];

  for (const c of b.competitions) {
    stmts.push(
      db
        .prepare(
          `INSERT INTO competitions (id, sport, name, country, season) VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET sport=excluded.sport, name=excluded.name, country=excluded.country, season=excluded.season
           WHERE competitions.sport IS NOT excluded.sport OR competitions.name IS NOT excluded.name
              OR competitions.country IS NOT excluded.country OR competitions.season IS NOT excluded.season`,
        )
        .bind(c.id, c.sport, c.name, c.country ?? null, c.season ?? null),
    );
  }
  for (const t of b.teams) {
    stmts.push(
      db
        .prepare(
          `INSERT INTO teams (id, sport, name, short_name, country) VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET sport=excluded.sport, name=excluded.name, short_name=excluded.short_name, country=excluded.country
           WHERE teams.sport IS NOT excluded.sport OR teams.name IS NOT excluded.name
              OR teams.short_name IS NOT excluded.short_name OR teams.country IS NOT excluded.country`,
        )
        .bind(t.id, t.sport, t.name, t.shortName ?? null, t.country ?? null),
    );
  }
  for (const m of b.matches) {
    stmts.push(
      db
        .prepare(
          `INSERT INTO matches (id, sport, competition_id, home_team_id, away_team_id, kickoff_at, status, home_score, away_score, venue, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET sport=excluded.sport, competition_id=excluded.competition_id,
             home_team_id=excluded.home_team_id, away_team_id=excluded.away_team_id, kickoff_at=excluded.kickoff_at,
             status=excluded.status, home_score=excluded.home_score, away_score=excluded.away_score,
             venue=excluded.venue, updated_at=excluded.updated_at
           WHERE matches.sport IS NOT excluded.sport OR matches.competition_id IS NOT excluded.competition_id
              OR matches.home_team_id IS NOT excluded.home_team_id OR matches.away_team_id IS NOT excluded.away_team_id
              OR matches.kickoff_at IS NOT excluded.kickoff_at OR matches.status IS NOT excluded.status
              OR matches.home_score IS NOT excluded.home_score OR matches.away_score IS NOT excluded.away_score
              OR matches.venue IS NOT excluded.venue`,
        )
        .bind(
          m.id, m.sport, m.competitionId, m.homeTeamId, m.awayTeamId, m.kickoffAt, m.status,
          m.homeScore ?? null, m.awayScore ?? null, m.venue ?? null, now,
        ),
    );
  }
  // Integrity rule: a prediction is only accepted if generated before kickoff, and an existing one can
  // only be replaced by a newer pre-kickoff version. After kickoff it is never modified.
  const predStart = stmts.length;
  for (const p of b.predictions) {
    stmts.push(
      db
        .prepare(
          `INSERT INTO predictions (match_id, model_version, generated_at, p_home, p_draw, p_away, payload)
           SELECT ?1, ?2, ?3, ?4, ?5, ?6, ?7
            WHERE ?3 < (SELECT kickoff_at FROM matches WHERE id = ?1)
           ON CONFLICT(match_id, model_version) DO UPDATE SET generated_at=excluded.generated_at,
             p_home=excluded.p_home, p_draw=excluded.p_draw, p_away=excluded.p_away, payload=excluded.payload
           WHERE (excluded.generated_at > predictions.generated_at
                  OR (excluded.generated_at = predictions.generated_at AND excluded.payload IS NOT predictions.payload))
             AND excluded.generated_at < (SELECT kickoff_at FROM matches WHERE id = excluded.match_id)`,
        )
        .bind(p.matchId, p.modelVersion, p.generatedAt, p.outcome.home, p.outcome.draw, p.outcome.away, JSON.stringify(p)),
    );
  }
  const predEnd = stmts.length;
  for (const k of b.metrics) {
    stmts.push(
      db
        .prepare(
          `INSERT INTO model_metrics (id, sport, competition_id, model_version, window_start, window_end, n, brier, log_loss, baseline_brier, calibration, generated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET n=excluded.n, brier=excluded.brier, log_loss=excluded.log_loss,
             baseline_brier=excluded.baseline_brier, calibration=excluded.calibration, generated_at=excluded.generated_at,
             window_start=excluded.window_start, window_end=excluded.window_end
           WHERE model_metrics.generated_at IS NOT excluded.generated_at OR model_metrics.n IS NOT excluded.n`,
        )
        .bind(
          k.id, k.sport, k.competitionId ?? null, k.modelVersion, k.windowStart, k.windowEnd, k.n,
          k.brier, k.logLoss, k.baselineBrier ?? null, JSON.stringify(k.calibration), k.generatedAt,
        ),
    );
  }

  // Picks SQPC chose before kickoff and their results (public track record). No FKs: a pick can outlive its match row.
  const trackStart = stmts.length;
  if (b.trackedPicks.length) {
    try {
      await ensureTrackedTable(db);
    } catch (e) {
      return Response.json({ ok: false, error: "db_write_failed", detail: String(e).slice(0, 300) }, { status: 500 });
    }
    stmts.push(...trackedPickStatements(db, b.trackedPicks, now));
  }

  // Order matters (FKs): competitions → teams → matches → predictions → metrics. Chunks run sequentially.
  let predictionsStored = 0;
  let trackedStored = 0;
  try {
    for (let i = 0; i < stmts.length; i += CHUNK) {
      const res = await db.batch(stmts.slice(i, i + CHUNK));
      res.forEach((r, j) => {
        const idx = i + j;
        if (idx >= predStart && idx < predEnd) predictionsStored += r.meta?.changes ? 1 : 0;
        if (idx >= trackStart) trackedStored += r.meta?.changes ? 1 : 0;
      });
    }
  } catch (e) {
    return Response.json({ ok: false, error: "db_write_failed", detail: String(e).slice(0, 300) }, { status: 500 });
  }

  await db
    .prepare("INSERT INTO ingest_batches (id, received_at, source, records, body_sha256) VALUES (?, ?, ?, ?, ?)")
    .bind(b.batchId, now, b.source, stmts.length, await sha256Hex(raw))
    .run();

  return Response.json({
    ok: true,
    written: {
      competitions: b.competitions.length,
      teams: b.teams.length,
      matches: b.matches.length,
      predictions: predictionsStored,
      metrics: b.metrics.length,
      trackedPicks: trackedStored,
    },
    // Not stored: identical to what the site already has, older than the stored version, or made at/after kickoff.
    unchangedOrRejectedPredictions: b.predictions.length - predictionsStored,
    ...(Object.keys(skipped).length ? { skippedSports: skipped, hint: "falta aplicar la migración de ese deporte (npm run db:migrate:remote)" } : {}),
  });
}
