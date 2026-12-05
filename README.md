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
  added only while they pay, and never below a calibrated 0.2
  probability floor (weaker candidates broke out at about half
  their stated rate on the practice weeks).

Validated on the 12 public practice snapshots with leave-one-out
checks against simple baselines (recent daily average, raw growth
trend, required-pace projection). The list-length pick floor was
set from the practice calibration: top-10 candidates below 0.2
model probability broke out at about half their stated rate, while
candidates at or above 0.2 were well calibrated, and the 0.2 floor
was the leave-one-out choice as well. With it, all 13 public
examples pass the official checker (the sponsor's example at 1.0,
every practice snapshot at or above the 0.4 bar), the practice
mean score is 0.7719, and two runs produce byte-identical output
at roughly 0.07 seconds per case.
