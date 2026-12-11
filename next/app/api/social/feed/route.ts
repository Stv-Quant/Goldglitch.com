import { getDB } from "@/lib/env";
import { readSigned } from "@/lib/signed";

export const dynamic = "force-dynamic";

/**
 * Facts for the social agents, built in SQL (the Worker only forwards the text):
 * - upcoming: the strongest pick (≥90%) of each match in the next 36 h, best first
 * - intl: NBA / NHL strongest pick (≥60%) per game in the next 36 h, for the international audience
 * - results: picks settled in the last 36 h (won / lost)
 * - record: hit rate of settled picks over 7 days, 30 days and all time
 * - sorpresas: football results of the last 36 h where the winner had 15 % or less in our model (the incredible ones)
 * Every number the agents publish comes from here; they never make one up.
 */
export async function POST(req: Request) {
  const raw = await readSigned(req, 10_000);
  if (raw instanceof Response) return raw;
  const now = Date.now();
  const db = await getDB();
  const r = await db
    .prepare(
      `SELECT
         (SELECT COALESCE(json_group_array(json(x)), '[]') FROM (
            SELECT json_object('matchId', match_id, 'sport', sport, 'league', COALESCE(competition_name, competition_id),
                     'home', home, 'away', away, 'kickoffAt', kickoff_at, 'label', label, 'group', group_name, 'p', p,
                     'x12', (SELECT json_array(pr.p_home, pr.p_draw, pr.p_away) FROM predictions pr
                              WHERE pr.match_id = s.match_id ORDER BY pr.generated_at DESC LIMIT 1),
                     'more', (SELECT count(*) FROM tracked_picks t2 WHERE t2.match_id = s.match_id AND t2.status = 'pending'
                              AND t2.p >= 0.9)) AS x
              FROM (SELECT t.*, row_number() OVER (PARTITION BY match_id ORDER BY p DESC) AS rk FROM tracked_picks t
                     WHERE kind = 'featured' AND status = 'pending' AND kickoff_at > ?1 AND kickoff_at < ?1 + 36 * 3600000 AND p >= 0.9 AND sport <> 'esports') s
             WHERE rk = 1 ORDER BY p DESC LIMIT 200)) AS upcoming,
         (SELECT COALESCE(json_group_array(json(x)), '[]') FROM (
            SELECT json_object('matchId', match_id, 'sport', sport, 'league', COALESCE(competition_name, competition_id),
                     'home', home, 'away', away, 'kickoffAt', kickoff_at, 'label', label, 'group', group_name, 'p', p,
                     'x12', (SELECT json_array(pr.p_home, pr.p_draw, pr.p_away) FROM predictions pr
                              WHERE pr.match_id = s.match_id ORDER BY pr.generated_at DESC LIMIT 1),
                     'more', (SELECT count(*) FROM tracked_picks t2 WHERE t2.match_id = s.match_id AND t2.status = 'pending'
                              AND t2.p >= 0.9)) AS x
              FROM (SELECT t.*, row_number() OVER (PARTITION BY match_id ORDER BY p DESC) AS rk FROM tracked_picks t
                     WHERE status = 'pending' AND sport IN ('basketball', 'hockey') AND kickoff_at > ?1
                       AND kickoff_at < ?1 + 36 * 3600000 AND p >= 0.9) s
             WHERE rk = 1 ORDER BY p DESC LIMIT 40)) AS intl,
         (SELECT COALESCE(json_group_array(json(x)), '[]') FROM (
            SELECT json_object('matchId', match_id, 'sport', sport, 'league', COALESCE(competition_name, competition_id),
                     'home', home, 'away', away, 'kickoffAt', kickoff_at, 'label', label, 'p', p, 'status', status, 'result', result) AS x
              FROM tracked_picks WHERE kind = 'featured' AND p >= 0.9 AND sport <> 'esports' AND status IN ('won', 'lost')
               AND COALESCE(settled_at, kickoff_at) > ?1 - 36 * 3600000 ORDER BY p DESC LIMIT 200)) AS results,
         (SELECT json_object(
            'd7', json_object('won', sum(status = 'won' AND kickoff_at > ?1 - 7 * 86400000), 'n', sum(status IN ('won','lost') AND kickoff_at > ?1 - 7 * 86400000)),
            'd30', json_object('won', sum(status = 'won' AND kickoff_at > ?1 - 30 * 86400000), 'n', sum(status IN ('won','lost') AND kickoff_at > ?1 - 30 * 86400000)),
            'all', json_object('won', sum(status = 'won'), 'n', sum(status IN ('won','lost'))))
            FROM tracked_picks WHERE kind = 'featured' AND p >= 0.9 AND sport <> 'esports') AS record,
         (SELECT count(*) FROM matches WHERE kickoff_at > ?1 AND kickoff_at < ?1 + 36 * 3600000) AS matches36h,
         (SELECT COALESCE(json_group_array(json(x)), '[]') FROM (
            SELECT json_object('matchId', m.id, 'league', c.name, 'home', h.name, 'away', a.name, 'kickoffAt', m.kickoff_at,
                     'homeScore', m.home_score, 'awayScore', m.away_score, 'x12', json_array(pr.p_home, pr.p_draw, pr.p_away),
                     'ganador', CASE WHEN m.home_score > m.away_score THEN 'home' ELSE 'away' END,
                     'pGanador', CASE WHEN m.home_score > m.away_score THEN pr.p_home ELSE pr.p_away END) AS x
              FROM matches m JOIN competitions c ON c.id = m.competition_id JOIN teams h ON h.id = m.home_team_id
              JOIN teams a ON a.id = m.away_team_id
              JOIN predictions pr ON pr.match_id = m.id
               AND pr.generated_at = (SELECT max(p2.generated_at) FROM predictions p2 WHERE p2.match_id = m.id)
             WHERE m.status = 'finished' AND m.sport = 'football' AND m.kickoff_at > ?1 - 36 * 3600000
               AND m.home_score <> m.away_score
               AND (CASE WHEN m.home_score > m.away_score THEN pr.p_home ELSE pr.p_away END) <= 0.15
             ORDER BY (CASE WHEN m.home_score > m.away_score THEN pr.p_home ELSE pr.p_away END) LIMIT 10)) AS sorpresas`,
    )
    .bind(now)
    .first<{ upcoming: string; intl: string; results: string; record: string; matches36h: number; sorpresas: string }>();
  return new Response(
    `{"ok":true,"now":${now},"matches36h":${r?.matches36h ?? 0},"upcoming":${r?.upcoming ?? "[]"},"intl":${r?.intl ?? "[]"},"results":${r?.results ?? "[]"},"record":${r?.record ?? "{}"},"sorpresas":${r?.sorpresas ?? "[]"}}`,
    { headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" } },
  );
}
