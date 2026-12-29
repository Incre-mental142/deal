"""Deal scoring and 'usual price' resolution.

'Usual price' for a sector = median of observed published fares over the last
N days (sale days excluded). Until enough history exists, the curated seed
baseline (Google-Flights-typical price from config) is used.
"""

from datetime import date

from .util import median


def resolve_usual(
    dest_cfg: dict,
    history: dict,
    today: date,
    hist_cfg: dict,
) -> tuple[float, str]:
    """Return (usual_inr, source) where source is 'history' or 'seed'.

    history: { 'YYYY-MM-DD': {'best': x, 'best_direct': y, 'typical': z} }
    """
    seed = float(dest_cfg["baseline_inr"])
    window = int(hist_cfg.get("days_for_typical", 30))
    min_days = int(hist_cfg.get("min_history_days", 8))
    exclude_deal_days = bool(hist_cfg.get("exclude_deal_days", True))
    deal_thr = float(hist_cfg.get("deal_day_threshold_pct", 15)) / 100.0

    typicals = []
    for d_str, v in history.items():
        try:
            d = date.fromisoformat(d_str)
        except ValueError:
            continue
        if d >= today:
            continue  # never use the scan day itself
        if (today - d).days > window:
            continue
        t = v.get("typical")
        if not t:
            continue
        b = v.get("best")
        if exclude_deal_days and b is not None and t and b < float(t) * (1 - deal_thr):
            continue  # that day clearly had a sale on
        typicals.append(float(t))

    if len(typicals) >= min_days:
        m = median(typicals)
        if m:
            return float(m), "history"
    return seed, "seed"


def evaluate(
    fare_inr: float,
    ground_pp_inr: float,
    usual_inr: float,
    dest_cfg: dict,
    is_direct: bool,
    scoring: dict,
) -> dict:
    """Score one candidate offer. Returns raw savings, score, tier, qualify flag."""
    effective = float(fare_inr) + float(ground_pp_inr)
    usual = float(usual_inr)
    raw_savings = ((usual - effective) / usual * 100.0) if usual > 0 else 0.0

    score = raw_savings
    visa_status = (dest_cfg.get("visa") or {}).get("status")
    if visa_status in ("visa_free", "voa"):
        score += scoring.get("bonus_visa_free_voa", 0)
    elif visa_status == "eta":
        score += scoring.get("bonus_eta", 0)
    elif visa_status == "evisa":
        score += scoring.get("bonus_evisa", 0)
    if dest_cfg.get("is_london"):
        score += scoring.get("bonus_london", 0)
    if is_direct:
        score += scoring.get("bonus_direct", 0)

    qualifies = raw_savings >= scoring.get("min_raw_savings_pct", 15)
    # Tier is a PURE DISCOUNT band on the headline savings (what the user sees):
    #   EPIC  >= tier_epic  (default 35% below usual)
    #   GREAT >= tier_great (default 25% below usual)
    #   GOOD  >= min_raw_savings_pct (default 15% below usual)
    # Bonuses (visa-easy, London, direct) only affect `score`, i.e. ranking order.
    if raw_savings >= scoring.get("tier_epic", 35):
        tier = "EPIC"
    elif raw_savings >= scoring.get("tier_great", 25):
        tier = "GREAT"
    else:
        tier = "GOOD"

    return {
        "effective_inr": effective,
        "raw_savings_pct": round(raw_savings, 1),
        "score": round(score, 1),
        "tier": tier,
        "qualifies": qualifies,
    }
