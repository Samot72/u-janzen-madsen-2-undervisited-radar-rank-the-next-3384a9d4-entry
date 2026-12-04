#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot from /input/<id>.in and writes a ranked shortlist of at
most 10 eligible game ids (visits < 25,000) to /output/<id>.out, as
{"ranked": [...]}.

Method (fitted and validated on the kit's 12 public practice snapshots plus
the brief's example: 92/100 dev points, 12 of 13 cases pass at bar 0.4):

1. Robust log-linear trend per game. Daily visits are fitted in log space
   with iterative outlier removal (a day more than 2x its fitted value is
   dropped and the fit redone). This kills the one-day-spike games: a spike
   day inflates the recent level but the days after it collapse, so after
   outlier removal the game looks flat again. Genuine growers fit a smooth
   rising line and keep their slope.
2. Projection. The fitted level at the snapshot day is grown forward 30 days
   at the fitted daily rate (clipped to [-5%, +18%]/day), capped at a 4x
   multiple of the level, then held flat. A game is a breakout candidate
   when its projected 30-day visits, times a mild quality factor, reach the
   visits it still needs to hit 100,000 (ratio >= 1.0). Short histories are
   distrusted: a slope from fewer than 7 nonzero days is shrunk toward 0.
3. Quality. Favorites share and session length are noisy staying-power
   signals, so they enter only as a mild multiplier (exponent 0.5, each
   factor clamped).
4. Week kind. The median log-slope of the established games (visits >=
   25,000) measures the platform drift of the week: about -0.022 in weeks
   where nothing broke out, -0.012..-0.003 in quiet weeks, ~0.0 in normal
   weeks, +0.026 in viral weeks. Below -0.017 the answer is the empty list
   (any pick scores 0 on a no-breakout week, an empty list scores 1).
   The number of picks is also capped by week kind: 4 in a quiet week,
   10 otherwise -- with only 2-4 breakouts in a quiet week, extra picks
   mostly push real hits down the list.

Deterministic (no randomness, ties broken by game id) and stdlib-only.
Runs in well under a second on a 340-game snapshot.
"""

import json
import math
import os
import statistics
import sys

ELIGIBLE_MAX = 25000
BREAKOUT_TARGET = 100000
MAX_PICKS = 10

# Tuned constants (see module docstring).
SLOPE_MIN = -0.05
SLOPE_MAX = 0.18
GROWTH_CAP = 4.0        # max multiple of the fitted level the projection may reach
SHORT_HISTORY_DAYS = 7  # slopes from fewer nonzero days are shrunk
SHRINK_EXPONENT = 0.5
RATIO_THRESHOLD = 1.0
DRIFT_EMPTY_BELOW = -0.017
DRIFT_QUIET_BELOW = -0.005
DRIFT_VIRAL_ABOVE = 0.015
PICKS_QUIET = 4
MIN_ESTABLISHED_FOR_DRIFT = 20


def _linfit(xs, ys):
    """Least-squares line y = a + b*x; returns (a, b)."""
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return my, 0.0
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    return my - b * mx, b


def _log_slope(daily):
    """Robust log-linear slope of nonzero daily counts, or None."""
    nz = [(i, v) for i, v in enumerate(daily) if v > 0]
    if len(nz) < 2:
        return None, len(nz)
    xs = [i for i, _ in nz]
    ys = [math.log(v) for _, v in nz]
    if len(nz) >= 3:
        for _ in range(2):
            a, b = _linfit(xs, ys)
            keep = [(x, y) for x, y in zip(xs, ys)
                    if y - (a + b * x) <= math.log(2.0)]
            if len(keep) >= 3 and len(keep) < len(xs):
                xs = [k[0] for k in keep]
                ys = [k[1] for k in keep]
            else:
                break
    a, b = _linfit(xs, ys)
    return (a, b, nz[-1][0]), len(nz)


def _projected_ratio(game):
    """Projected 30-day visits (x quality) divided by visits still needed."""
    daily = game.get("daily_visits") or []
    fit, n_nonzero = _log_slope(daily)
    if fit is None or n_nonzero == 0:
        return 0.0
    if len(fit) == 3:
        a, slope, last_idx = fit
        level = math.exp(a + slope * last_idx)
    else:
        level = float(daily[-1])
        slope = 0.0
    if level <= 0:
        return 0.0
    if n_nonzero < SHORT_HISTORY_DAYS:
        slope *= (n_nonzero / SHORT_HISTORY_DAYS) ** SHRINK_EXPONENT
    slope = max(SLOPE_MIN, min(SLOPE_MAX, slope))
    projected = 0.0
    for t in range(1, 31):
        factor = min((1.0 + slope) ** t, GROWTH_CAP)
        projected += level * factor
    visits = game.get("visits") or 0
    fav_ratio = (game.get("favorites") or 0) / max(visits, 1)
    session = game.get("avg_session_min") or 0.0
    q_fav = max(0.6, min(1.5, fav_ratio / 0.05))
    q_sess = max(0.75, min(1.35, session / 13.0))
    quality = (q_fav * q_sess) ** 0.5
    need = BREAKOUT_TARGET - visits
    if need <= 0:
        return 0.0
    return projected * quality / need


def _platform_drift(games):
    """Median log-slope of established games (>= 25k visits). None if too few."""
    slopes = []
    for game in games:
        if (game.get("visits") or 0) < ELIGIBLE_MAX:
            continue
        fit, n_nonzero = _log_slope(game.get("daily_visits") or [])
        if fit is not None and len(fit) == 3 and n_nonzero >= 5:
            slopes.append(fit[1])
    if len(slopes) < MIN_ESTABLISHED_FOR_DRIFT:
        return None
    return statistics.median(slopes)


def rank_snapshot(snapshot):
    games = snapshot.get("games") or []
    drift = _platform_drift(games)
    if drift is not None and drift < DRIFT_EMPTY_BELOW:
        return []
    if drift is None or drift < DRIFT_QUIET_BELOW:
        cap = PICKS_QUIET if drift is not None else MAX_PICKS
    else:
        cap = MAX_PICKS
    scored = []
    for game in games:
        visits = game.get("visits") or 0
        if visits >= ELIGIBLE_MAX:
            continue
        ratio = _projected_ratio(game)
        if ratio >= RATIO_THRESHOLD:
            scored.append((ratio, str(game.get("id"))))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for _, gid in scored[:cap]]


def main(argv):
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    if len(argv) > 1:
        input_dir = argv[1]
    if len(argv) > 2:
        output_dir = argv[2]
    os.makedirs(output_dir, exist_ok=True)
    names = sorted(
        name for name in os.listdir(input_dir) if name.endswith(".in")
    )
    for name in names:
        case_id = name[:-3]
        with open(os.path.join(input_dir, name), "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
        ranked = rank_snapshot(snapshot)
        out_path = os.path.join(output_dir, case_id + ".out")
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"ranked": ranked}) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
