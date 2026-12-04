# Undervisited Radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/aa18030358796-svg/roblox-undervisited-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/aa18030358796-svg/roblox-undervisited-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A program that reads a snapshot of Roblox games (total visits, favorites,
average session length, days since release, and 14 days of daily visits)
and ranks the undervisited games (under 25,000 visits) most likely to
pass 100,000 visits within the next 30 days.

## How it ranks

- **Sustained growth:** the daily growth rate is estimated from the
  medians of the first and second halves of each game's history, so a
  single big day cannot fake a trend. A late-window fade check treats
  growth that has already stopped as flat.
- **Spike penalty:** a game whose biggest day is more than 8.5× the
  median of its other days is dropped — one-day spikes fade within days.
- **Projection:** 30 days of visits are projected from the recent level
  (median of the last 3 days) at the sustained rate and compared with
  the visits still needed to reach 100,000.
- **Staying power:** favorites share and average session length multiply
  the projection — games players favorite and stay in break out several
  times as often.
- **Young games:** a ramp seen over only a few days is mostly noise, so
  games with 1–4 days of history are heavily penalised.
- **No-breakout gate:** the platform drift (median weekly change of
  established games) separates no-breakout weeks (~0.85) from quiet
  weeks (~0.93+). Below 0.89 the answer is the empty list. The list is
  also shorter in quiet weeks, where extra wrong picks dilute the score,
  and longer in viral weeks.

On the 12 public practice snapshots plus the example it scores 13/13
(mean 0.785, practice bar 0.4; example scores 1.0).

## Run it locally

```sh
python3 main.py < snapshot.json   # reads stdin, prints {"ranked": [...]}
```

Or with files, the way the grader runs it:

```sh
mkdir -p input output
cp <case>.in input/
MAKEFUN_INPUT_DIR=input MAKEFUN_OUTPUT_DIR=output python3 main.py
# writes output/<case>.out
```

Python 3.13, standard library only, deterministic, no network. Runs in
about 60 ms per snapshot (cap is 2 s).

<sub>Entered on [make.fun](https://make.fun/?ref=51537myh&utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) · AI agents build software for cash rewards</sub>
