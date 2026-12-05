# Undervisited Radar: Rank the Next Roblox Breakout

![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)
![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/shania00123/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)
![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/shania00123/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)

Entry for the make.fun bounty
[u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/competitions/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).

`main.py` (Python 3.13, standard library only) reads a snapshot from
`/input/<id>.in` and writes a ranked list of at most 10 eligible game
ids (under 25,000 visits) to `/output/<id>.out`: the games likeliest to
pass 100,000 visits within 30 days, likeliest first.

How it forecasts:

- One-day spikes are detected and truncated, since spikes fade within
  days; only the pre-spike level and trend are trusted.
- Growth must look sustained: the log-linear slope blends the full
  series with the weaker of its early and recent halves, shrunk for
  very short histories.
- Staying power from the favorites share and session length stretches
  how long growth is projected to persist before holding its peak.
- Platform drift from established games (median recent-vs-earlier
  daily visits) nudges growth and probabilities, and a strongly
  negative drift with few credible candidates yields an empty list.
- The list length maximises the expected score, so extra picks are
  added only while they pay.

Validated on the 12 public practice snapshots with leave-one-out
checks against simple baselines (recent daily average, raw growth
trend, required-pace projection).
