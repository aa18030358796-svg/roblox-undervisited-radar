#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot (games with 14 days of daily visits) and writes a
ranked list of at most 10 eligible games (visits < 25,000) most likely to
reach 100,000 visits within the 30 days after the snapshot.

Method (tuned on the 12 public practice snapshots):
  * per game, estimate a sustained daily growth rate from the medians of
    the first and second halves of its non-zero daily history, with a
    late-window fade check (growth that already stopped counts as flat);
  * project 30 days of visits from the recent level (median of the last
    3 days) at that rate, and compare with the visits still needed;
  * spike games (one day > 8.5x the median of the rest) are dropped:
    their spikes fade within days;
  * staying power multiplies the projection: favorites share and average
    session length are noisy but real signals (a game with twice the
    favorites share breaks out several times as often);
  * games with only a few days of history are penalised heavily: a
    3-day launch ramp is mostly noise, so young games need a much
    stronger signal to rank;
  * week-type gate: the platform drift (median last-week / first-week
    ratio of established games) separates no-breakout weeks (~0.85)
    from quiet weeks (~0.93+). Below 0.89 the answer is the empty list.
    In quiet weeks the list is short (<= 4) and the bar is high, because
    extra wrong picks dilute the score; in viral weeks (drift >= 1.10)
    up to 10 picks are taken.

Standard library only, deterministic, no network, no clock.
"""

import glob
import json
import math
import os
import statistics
import sys

ELIGIBLE_MAX = 25000
TARGET = 100000
HORIZON = 30

# Tuned constants (see tuning log in the build notes).
R_CAP = 0.2             # fastest daily growth rate trusted
SHRINK = 0.9            # persistence of the estimated growth rate
SPIKE_MAX = 8.5         # max day / median-of-rest above which a game is a spike
FADE_THRESHOLD = -0.04  # late-window log growth below which growth is over
CAP_RATIO = 5.0         # projection/need is capped here for ranking
QF_EXP = 0.55           # favorites-share exponent
QF_MIN, QF_MAX = 0.3, 2.0
QS_EXP = 0.7            # session-length exponent
QS_MIN, QS_MAX = 0.35, 1.8
PEN_1DAY = 2.5          # log-penalty for 1 non-zero day of history
PEN_2DAY = 2.5
PEN_3_4DAY = 2.5
PEN_5_7DAY = 1.25
OLD_FLAT_PENALTY = 0.5  # extra log-penalty for old, flat games

DRIFT_GATE = 0.89       # below this drift the week is a no-breakout week
VIRAL_DRIFT = 1.10
NORMAL_DRIFT = 0.97
THRESH_QUIET, MAX_QUIET = 0.3, 4
THRESH_NORMAL, MAX_NORMAL = 0.2, 6
THRESH_VIRAL, MAX_VIRAL = -0.4, 10


def median(values):
    return statistics.median(values) if values else 0.0


def platform_drift(games):
    """Median last-7-days / first-7-days ratio of established games."""
    ratios = []
    for game in games:
        if game.get("visits", 0) < ELIGIBLE_MAX:
            continue
        daily = game.get("daily_visits") or []
        if len(daily) < 7:
            continue
        before = median(daily[:7])
        after = median(daily[-7:])
        if before > 0:
            ratios.append(after / before)
    if not ratios:
        # Fall back to all games with a usable history.
        for game in games:
            daily = game.get("daily_visits") or []
            if len(daily) < 7:
                continue
            before = median(daily[:7])
            after = median(daily[-7:])
            if before > 0:
                ratios.append(after / before)
    return median(ratios) if ratios else 1.0


def confidence(game):
    """Log-scale confidence that this eligible game breaks out.

    Returns None when the game is a spike game or has no usable history.
    """
    daily = game.get("daily_visits") or []
    visits = game.get("visits", 0)
    nonzero = [x for x in daily if x > 0]
    n = len(nonzero)
    if n < 1:
        return None

    # Spike check: a single day far above the rest fades within days.
    top = max(daily)
    rest = [x for x in daily if x != top]
    rest_med = median(rest)
    if rest_med > 0 and top / rest_med > SPIKE_MAX:
        return None

    # Recent level: median of the last 3 days (robust to a stray day).
    level = median(nonzero[-3:])

    # Sustained growth: medians of the first and second halves of the
    # non-zero history, converted to a per-day log rate.
    if n >= 2:
        half = n // 2
        first = median(nonzero[:half])
        second = median(nonzero[half:])
        if first > 0 and second > 0:
            growth = math.log(second / first) / (n / 2.0)
        else:
            growth = 0.0
    else:
        growth = 0.0

    # Late-window fade check: if the most recent quarter is clearly
    # falling against the one before it, the growth is over.
    if n >= 8:
        q = n // 4
        prev = median(nonzero[2 * q:3 * q])
        last = median(nonzero[3 * q:])
        if prev > 0 and last > 0:
            late = math.log(last / prev) / q
            if late < FADE_THRESHOLD:
                growth = 0.0

    growth = max(0.0, min(growth, R_CAP))
    rate = growth * SHRINK

    # Projected visits over the next 30 days at the sustained rate.
    projected = 0.0
    current = level
    for _ in range(HORIZON):
        current *= (1.0 + rate)
        projected += current
    need = TARGET - visits
    if need <= 0:
        return None
    log_ratio = math.log(max(0.05, projected / need))
    log_ratio = min(log_ratio, math.log(CAP_RATIO))

    # Staying-power multipliers (noisy but real).
    favorites = game.get("favorites", 0)
    fav_share = (favorites / visits) if visits > 0 else 0.0
    if fav_share > 0:
        q_fav = min(QF_MAX, max(QF_MIN, (fav_share / 0.05) ** QF_EXP))
    else:
        q_fav = QF_MIN
    session = game.get("avg_session_min", 0) or 0
    if session > 0:
        q_sess = min(QS_MAX, max(QS_MIN, (session / 12.0) ** QS_EXP))
    else:
        q_sess = QS_MIN
    quality = math.log(q_fav * q_sess)

    # History penalty: a ramp seen over 1-4 days is mostly noise.
    if n == 1:
        penalty = PEN_1DAY
    elif n == 2:
        penalty = PEN_2DAY
    elif n <= 4:
        penalty = PEN_3_4DAY
    elif n <= 7:
        penalty = PEN_5_7DAY
    else:
        penalty = 0.0
    if game.get("days_since_release", 0) > 200 and growth < 0.03:
        penalty += OLD_FLAT_PENALTY

    return log_ratio + quality - penalty


def rank_snapshot(snapshot):
    games = snapshot.get("games", [])
    drift = platform_drift(games)
    if drift < DRIFT_GATE:
        return []
    if drift >= VIRAL_DRIFT:
        threshold, max_picks = THRESH_VIRAL, MAX_VIRAL
    elif drift >= NORMAL_DRIFT:
        threshold, max_picks = THRESH_NORMAL, MAX_NORMAL
    else:
        threshold, max_picks = THRESH_QUIET, MAX_QUIET

    scored = []
    for game in games:
        if game.get("visits", 0) >= ELIGIBLE_MAX:
            continue
        score = confidence(game)
        if score is None:
            continue
        scored.append((score, str(game["id"])))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [game_id for score, game_id in scored
            if score >= threshold][:max_picks]


def find_input():
    """First input dir that exists and holds a *.in file, else stdin."""
    candidates = []
    env_dir = os.environ.get("MAKEFUN_INPUT_DIR")
    if env_dir:
        candidates.append(env_dir)
    candidates.extend(["/input", "./input"])
    for directory in candidates:
        if os.path.isdir(directory):
            files = sorted(glob.glob(os.path.join(directory, "*.in")))
            if files:
                return files[0]
    return None


def find_output_dir():
    """First output dir that exists, else None (print to stdout)."""
    candidates = []
    env_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env_dir:
        candidates.append(env_dir)
    candidates.extend(["/output", "./output"])
    for directory in candidates:
        if os.path.isdir(directory):
            return directory
    return None


def main():
    input_path = find_input()
    if input_path is not None:
        with open(input_path, "r", encoding="utf-8") as handle:
            snapshot = json.load(handle)
        case_id = os.path.splitext(os.path.basename(input_path))[0]
    else:
        snapshot = json.load(sys.stdin)
        case_id = None

    ranked = rank_snapshot(snapshot)
    answer = json.dumps({"ranked": ranked})

    output_dir = find_output_dir()
    if output_dir is not None and case_id is not None:
        path = os.path.join(output_dir, case_id + ".out")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(answer + "\n")
    else:
        sys.stdout.write(answer + "\n")


if __name__ == "__main__":
    main()
