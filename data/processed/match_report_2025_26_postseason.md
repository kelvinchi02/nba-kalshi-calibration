# Kalshi to NBA match report (2025-26 play-in and playoffs)

- NBA play-in and playoff games: 91
- Matched to a Kalshi event: 87 (exact 87, +/-1 day 0)
- Main sample (matched, not postponed_window): 87
- tipoff_moved (official tipoff 1-12h from Kalshi's listed time): 13
- Kalshi settlement agrees with NBA home_win: 87 of 87
- Kalshi 2025-26 events dated from 2026-04-13: 87; status counts: matched 87

## NBA games with no Kalshi event

| game_id | game_date | away_team | home_team | tipoff_utc |
|---|---|---|---|---|
| 0042500117 | 2026-05-02 | PHI | BOS | 2026-05-02 23:30:00+00:00 |
| 0042500107 | 2026-05-03 | ORL | DET | 2026-05-03 19:30:00+00:00 |
| 0042500137 | 2026-05-03 | TOR | CLE | 2026-05-03 23:30:00+00:00 |
| 0042500207 | 2026-05-17 | CLE | DET | 2026-05-18 00:00:00+00:00 |

## Flagged: postponed_window (excluded from main sample)

(none)

## Flagged: tipoff_moved (kept in main sample)

| game_id | event_ticker | tipoff_utc | kalshi_tipoff_estimate | tipoff_shift_hours |
|---|---|---|---|---|
| 0042500126 | KXNBAGAME-26APR30NYKATL | 2026-04-30 23:00:00+00:00 | 2026-04-30 17:00:00+00:00 | 6.0 |
| 0042500116 | KXNBAGAME-26APR30BOSPHI | 2026-05-01 00:00:00+00:00 | 2026-04-30 17:00:00+00:00 | 7.0 |
| 0042500166 | KXNBAGAME-26APR30DENMIN | 2026-05-01 01:30:00+00:00 | 2026-04-30 17:00:00+00:00 | 8.5 |
| 0042500106 | KXNBAGAME-26MAY01DETORL | 2026-05-01 23:00:00+00:00 | 2026-05-01 17:00:00+00:00 | 6.0 |
| 0042500136 | KXNBAGAME-26MAY01CLETOR | 2026-05-01 23:30:00+00:00 | 2026-05-01 17:00:00+00:00 | 6.5 |
| 0042500231 | KXNBAGAME-26MAY04MINSAS | 2026-05-05 01:30:00+00:00 | 2026-05-04 17:00:00+00:00 | 8.5 |
| 0042500232 | KXNBAGAME-26MAY06MINSAS | 2026-05-07 01:30:00+00:00 | 2026-05-06 17:00:00+00:00 | 8.5 |
| 0042500233 | KXNBAGAME-26MAY08SASMIN | 2026-05-09 01:30:00+00:00 | 2026-05-08 17:00:00+00:00 | 8.5 |
| 0042500234 | KXNBAGAME-26MAY10SASMIN | 2026-05-10 23:30:00+00:00 | 2026-05-10 17:00:00+00:00 | 6.5 |
| 0042500235 | KXNBAGAME-26MAY12MINSAS | 2026-05-13 00:00:00+00:00 | 2026-05-12 17:00:00+00:00 | 7.0 |
| 0042500205 | KXNBAGAME-26MAY13CLEDET | 2026-05-14 00:00:00+00:00 | 2026-05-13 17:00:00+00:00 | 7.0 |
| 0042500206 | KXNBAGAME-26MAY15DETCLE | 2026-05-15 23:00:00+00:00 | 2026-05-15 17:00:00+00:00 | 6.0 |
| 0042500236 | KXNBAGAME-26MAY15SASMIN | 2026-05-16 01:30:00+00:00 | 2026-05-15 17:00:00+00:00 | 8.5 |

## Kalshi events dropped: postponed originals (settled scalar)

(none)

## Kalshi events not matched to a play-in or playoff game

Kalshi events dated after the regular season with no NBA game: a playoff game listed and never played, or an event that is not an NBA game.

(none)

## Team code checks

All Kalshi team names match the aliases in team_code_map.csv.
