"""Undervisited Radar forecaster.

Reads one snapshot from /input/<id>.in and writes a ranked list of at
most 10 eligible game ids (visits < 25000) to /output/<id>.out: the
games likeliest to pass 100,000 visits within 30 days, likeliest first.

Model, in brief:
- Each game's effective history drops the pre-release zeros. A one-day
  spike (a jump of at least 4x the previous day to at least 250 visits)
  truncates the series: spikes fade within days, so only the pre-spike
  level and trend are trusted, with an extra penalty.
- The trend is the log-linear slope of the cleaned series, blended with
  the weaker of its early and recent halves so growth must look
  sustained, and shrunk for very short histories.
- Staying power comes from the favorites share and the average session
  length. It stretches how long growth is projected to persist.
- The projection grows the current level at the adjusted slope for a
  staying-power-scaled number of days, then holds the peak. The ratio
  of projected 30-day visits to the visits still needed to reach
  100,000 drives a logistic breakout probability.
- Platform drift is the median established game's recent-vs-earlier
  daily-visit ratio. It nudges growth rates and probabilities, and a
  strongly negative drift with few credible candidates means a week
  where nothing breaks out: the answer is then an empty list.
- The list length maximises the expected score under the estimated
  probabilities, so extra picks are added only while they pay, and
  never below a calibrated probability floor: candidates under 0.2
  broke out at about half their stated rate on the practice weeks,
  so they do not cover the dilution they cause when a week's
  breakout count falls short of the estimate.

Deterministic, standard library only.
"""

import json
import math
import os
import statistics
import sys

# Fitted on the 12 public practice snapshots with leave-one-out checks;
# kept deliberately few so the model stays honest on unseen weeks.
SHRINK = 7.0
YOUNG_SLOPE = 0.08
DRIFT_SLOPE_K = 0.5
DRIFT_LOGIT_K = 50.0
GROW_DAYS = 17.0
STAY_GROW_K = 0.2
LOGIT_A = 1.6
LOGIT_B = 0.3
LOGIT_C = -0.7
SPIKE_PENALTY = 2.5
RESID_PENALTY = 3.0
CONSISTENCY_W = 0.2
YOUNG_PENALTY = 1.0
EMPTY_DRIFT = -0.016
EMPTY_SUM_P = 2.5
# Pick floor for extending the list. On the practice snapshots, top-10
# candidates with model probability below 0.2 broke out at about half
# their stated rate (0.067 realised vs 0.132 stated), while candidates
# at or above 0.2 were well calibrated, so weaker candidates are not
# added: their expected gain does not cover the dilution they cause
# when the week's breakout count turns out below the estimate.
MIN_PICK_P = 0.20

TARGET = 100000
ELIGIBLE_UNDER = 25000
HORIZON = 30


def slope_log(daily):
    n = len(daily)
    if n < 2:
        return 0.0
    ys = [math.log(x + 1) for x in daily]
    mx = (n - 1) / 2.0
    my = sum(ys) / n
    den = sum((i - mx) ** 2 for i in range(n))
    if den == 0:
        return 0.0
    return sum((i - mx) * (y - my) for i, y in enumerate(ys)) / den


def fitted_level(daily, slope):
    n = len(daily)
    ys = [math.log(x + 1) for x in daily]
    mx = (n - 1) / 2.0
    my = sum(ys) / n
    return math.exp(my - slope * mx + slope * (n - 1)) - 1.0


def spike_start(eff):
    for i in range(1, len(eff)):
        if eff[i] < 250:
            continue
        prev3 = statistics.median(eff[max(0, i - 3):i])
        if eff[i] >= 4.0 * max(eff[i - 1], 15) and eff[i] >= 3.0 * max(prev3, 15):
            return i
    return None


def platform_drift(games):
    ratios = []
    for g in games:
        daily = g.get("daily_visits") or []
        if g.get("visits", 0) >= ELIGIBLE_UNDER and len(daily) >= 14:
            earlier = sum(daily[-14:-7]) / 7.0
            recent = sum(daily[-7:]) / 7.0
            if earlier > 20:
                ratios.append(recent / earlier)
    if len(ratios) < 10:
        return 0.0
    return math.log(statistics.median(ratios)) / 7.0


def breakout_probability(game, drift):
    visits = game.get("visits", 0)
    daily = list(game.get("daily_visits") or [])
    age = game.get("days_since_release", len(daily))
    if 0 < age < len(daily):
        eff = daily[len(daily) - age:]
    else:
        eff = daily
    if not eff:
        return 0.0
    cut = spike_start(eff)
    clean = eff[:cut] if cut is not None else eff
    n = len(clean)
    slope = slope_log(clean)
    slope_recent = slope_log(clean[-7:]) if n >= 5 else slope
    slope_early = slope_log(clean[:-7]) if n > 8 else slope
    consistent = min(slope_recent, slope_early) if n > 8 else slope
    slope_use = (1.0 - CONSISTENCY_W) * slope + CONSISTENCY_W * consistent
    if n == 1:
        slope_eff = YOUNG_SLOPE
        level = float(clean[0])
    elif n == 2:
        slope_eff = max(slope_use * n / (n + SHRINK), YOUNG_SLOPE * 0.5)
        level = float(clean[-1])
    else:
        slope_eff = slope_use * n / (n + SHRINK)
        med3 = statistics.median(clean[-3:])
        level = math.sqrt(max(1.0, med3) * max(1.0, fitted_level(clean, slope)))
    if n >= 3:
        ys = [math.log(x + 1) for x in clean]
        mx = (n - 1) / 2.0
        my = sum(ys) / n
        base = my - slope * mx
        resid = statistics.pstdev([y - (base + slope * i) for i, y in enumerate(ys)])
    else:
        resid = 0.0
    fav_share = (game.get("favorites", 0) / visits) if visits else 0.0
    session = game.get("avg_session_min", 0.0)
    stay = 0.5 * max(-2.0, min(2.0, (fav_share - 0.05) / 0.025))
    stay += 0.5 * max(-2.0, min(2.0, (session - 14.0) / 8.0))
    slope_adj = max(-0.25, min(0.30, slope_eff + DRIFT_SLOPE_K * drift))
    grow_days = max(2.0, min(30.0, GROW_DAYS * math.exp(STAY_GROW_K * stay)))
    total = 0.0
    for t in range(1, HORIZON + 1):
        if slope_adj > 0:
            total += math.exp(slope_adj * min(t, grow_days))
        else:
            total += math.exp(slope_adj * t)
    need = max(1, TARGET - visits)
    pace_ratio = level * total / need
    grow_w = 0.25 + 0.75 * min(1.0, max(0.0, slope_adj) * 8.0)
    logit = LOGIT_A * math.log(max(1e-6, pace_ratio))
    logit += LOGIT_B * stay + LOGIT_C + DRIFT_LOGIT_K * drift * grow_w
    if cut is not None:
        logit -= SPIKE_PENALTY
    if resid > 0.35:
        logit -= RESID_PENALTY * (resid - 0.35)
    if n <= 2:
        logit -= YOUNG_PENALTY
    elif n <= 4:
        logit -= YOUNG_PENALTY * 0.5
    return 1.0 / (1.0 + math.exp(-logit))


def rank_snapshot(snapshot):
    games = snapshot.get("games") or []
    drift = platform_drift(games)
    scored = []
    for game in games:
        if game.get("visits", 0) < ELIGIBLE_UNDER:
            scored.append((breakout_probability(game, drift), game.get("id")))
    scored = [(p, gid) for p, gid in scored if isinstance(gid, str)]
    scored.sort(key=lambda item: (-item[0], item[1]))
    if not scored:
        return []
    sum_p = sum(p for p, _ in scored)
    max_p = scored[0][0]
    if (drift < EMPTY_DRIFT and sum_p < EMPTY_SUM_P) or (sum_p < 0.8 and max_p < 0.4):
        return []
    weights = [1.0 / math.log2(i + 2) for i in range(10)]
    expected_breakouts = max(1, min(10, round(sum_p)))
    best_len = 0
    best_value = -1.0
    for length in range(1, min(10, len(scored)) + 1):
        # The floor governs extending the list; the empty-week gate
        # above has already decided this week gets at least one pick.
        if length > 1 and scored[length - 1][0] < MIN_PICK_P:
            break
        value = sum(scored[i][0] * weights[i] for i in range(length))
        value /= sum(weights[:max(length, expected_breakouts)])
        if value > best_value:
            best_value = value
            best_len = length
    return [gid for _, gid in scored[:best_len]]


def main():
    in_dir = sys.argv[1] if len(sys.argv) > 1 else "/input"
    out_dir = sys.argv[2] if len(sys.argv) > 2 else "/output"
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(in_dir)):
        if not name.endswith(".in"):
            continue
        with open(os.path.join(in_dir, name), encoding="utf-8-sig") as fh:
            snapshot = json.load(fh)
        ranked = rank_snapshot(snapshot)
        out_path = os.path.join(out_dir, name[:-3] + ".out")
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"ranked": ranked}, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
