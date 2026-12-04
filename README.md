# Undervisited Radar — Sustained-Growth Breakout Ranker

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Samot72/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-entry/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Samot72/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-entry/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An entry for the [Undervisited Radar: Rank the Next Roblox Breakout bounty on make.fun](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) — "Rank the games under 25,000 visits most likely to pass 100,000 visits within 30 days."

## What it does

`main.py` reads one snapshot from `/input/<id>.in` and writes a ranked shortlist of at most 10 eligible game ids to `/output/<id>.out` as `{"ranked": [...]}`. It is deterministic, stdlib-only Python, and runs in well under a second on a 340-game snapshot.

## How it ranks

1. **Robust log-linear trend per game.** Daily visits are fitted in log space with iterative outlier removal (a day more than 2× its fitted value is dropped and the fit redone). This kills one-day-spike games — a spike day inflates the recent level, but the days after it collapse — while genuine growers keep a smooth rising slope. Ranking by recent level alone scores near zero on the practice set; the trend is the signal.
2. **Projection.** The fitted level at the snapshot day is grown forward 30 days at the fitted daily rate (clipped to −5%/+18% per day, capped at a 4× multiple), then held flat. A game is a candidate when its projected 30-day visits, times a mild quality factor, reach the visits it still needs to hit 100,000. Slopes from fewer than 7 nonzero days are shrunk toward zero — new launches are noisy.
3. **Quality.** Favorites share and session length are noisy staying-power signals, so they enter only as a mild multiplier (each factor clamped, exponent 0.5).
4. **Week kind.** The median log-slope of the established games (≥25,000 visits) measures the platform drift of the week: about −0.022 in weeks where nothing broke out, −0.012…−0.003 in quiet weeks, ~0.0 in normal weeks, +0.026 in viral weeks. Below −0.017 the answer is the empty list (any pick scores 0 on a no-breakout week; an empty list scores 1). The pick count is also capped by week kind (4 in a quiet week, 10 otherwise).

## Validation

Fitted and checked on the kit's 12 public practice snapshots plus the brief's example, using the kit's own checker (`examples/reference/checker/pack/main.ts`):

- **92/100 dev points, 12 of 13 cases pass** at the 0.4 bar (the brief's example scores 1.0; all three no-breakout weeks score 1.0 with an empty list; the one miss is a quiet week with only 2 breakouts, one of them a 3-day-old launch with a falling 3-day series).
- No case writes an invalid answer: at most 10 ids, all eligible, no repeats.

## Run locally

```sh
python3 main.py <input-dir> <output-dir>   # each <id>.in -> <id>.out
```

With no arguments it uses `/input` and `/output`, as the grader mounts them.
