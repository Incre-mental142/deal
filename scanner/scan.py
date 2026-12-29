"""Scan orchestration: build plan -> search providers -> score -> write site data.

Outputs (in docs/, served by GitHub Pages):
  deals.json   — deals + best prices + scan metadata (what the site reads)
  history.json — rolling per-sector price history (drives 'usual price')
  scan_log.json— run log + same-day API budget accounting
"""

import json
import random
import time
from collections import Counter
from datetime import timedelta
from pathlib import Path

from .airlines import airline_name
from .config import DOCS_DIR, load_config
from .deeplinks import deal_links
from .models import Pair, leg_layovers
from .providers import QuotaExceeded, ProviderError, build_provider
from .score import evaluate, resolve_usual
from .util import (
    date_short, fmt_inr, iso_dt, ist_pretty, median,
    nights_between, now_ist, today_ist,
)

DEALS_FILE = DOCS_DIR / "deals.json"
HISTORY_FILE = DOCS_DIR / "history.json"
SCANLOG_FILE = DOCS_DIR / "scan_log.json"

VISA_LABELS = {
    "visa_free": "Visa-free",
    "voa": "Visa on arrival",
    "eta": "eTA needed (easy)",
    "evisa": "e-Visa (easy)",
    "visa_required": "Visa required",
    "domestic": "Domestic",
}


# --------------------------------------------------------------------------- io

def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


# ----------------------------------------------------------------------- plan

def make_pairs(cfg: dict, dest: dict, today, n: int) -> list[Pair]:
    scan = cfg["scan"]
    lo, hi = scan["horizon_days"]
    nights_lo, nights_hi = scan["nights_by_region"].get(dest["region"], [5, 9])
    span = max(1, hi - lo)
    step = span // max(1, n)
    rng = random.Random(f"plan|{today}|{dest['key']}")
    pairs = []
    for i in range(n):
        w0 = lo + step * i
        w1 = lo + step * (i + 1) - 1
        offset = rng.randint(w0, max(w0, w1))
        dep = today + timedelta(days=offset)
        nights = rng.randint(nights_lo, nights_hi)
        ret = dep + timedelta(days=nights)
        pairs.append(Pair(dep.isoformat(), ret.isoformat()))
    return pairs


def build_plan(cfg: dict, today, wide: bool = False, only=None, include_nearby: bool = False):
    """Returns list of (origin_code, dest_cfg, [Pair, ...])."""
    dests = cfg["destinations"]
    if only:
        dests = [d for d in dests if d["key"] in only]
    home = cfg["home"]["code"]
    nearby = cfg.get("nearby_airports", [])
    if not include_nearby:
        nearby = [n for n in nearby if n.get("enabled")]
    doy = today.toordinal()

    plan = []
    for idx, d in enumerate(dests):
        tier = d.get("tier", 2)
        include = wide or tier <= 1
        if tier == 2:
            include = include or ((doy + idx) % 3 == 0)
        if tier == 3:
            include = include or ((doy + idx) % 6 == 0)
        if not include:
            continue
        n = cfg["scan"].get("london_date_pairs", 3) if tier == 0 \
            else cfg["scan"].get("date_pairs_per_dest", 2)
        plan.append((home, d, make_pairs(cfg, d, today, n)))

    # Nearby airports: cheaper cadence, top destinations only, 1 date pair each
    for j, nb in enumerate(nearby):
        if (doy + j) % 3 != 0:
            continue
        for d in dests:
            if d.get("tier", 2) > 1:
                continue
            plan.append((nb["code"], d, make_pairs(cfg, d, today, 1)))

    return plan


def origins_map(cfg: dict) -> dict:
    home = cfg["home"]
    m = {
        home["code"]: {
            "code": home["code"], "city": home["city"],
            "ground_pp": 0, "note": None,
        }
    }
    for n in cfg.get("nearby_airports", []):
        m[n["code"]] = {
            "code": n["code"], "city": n["city"],
            "ground_pp": float(n.get("ground_cost_pp_inr", 0)),
            "note": n.get("transit_note"),
        }
    return m


# ------------------------------------------------------------------ assembly

def elapsed_hours(segments: list[dict]) -> float:
    if not segments:
        return 0.0
    try:
        delta = iso_dt(segments[-1]["arr"]) - iso_dt(segments[0]["dep"])
        return round(delta.total_seconds() / 3600, 1)
    except (KeyError, ValueError):
        return round(sum(float(s.get("duration_h") or 0) for s in segments), 1)


def visa_payload(dest: dict) -> dict:
    v = dest.get("visa") or {}
    status = v.get("status", "visa_required")
    return {
        "status": status,
        "label": VISA_LABELS.get(status, "Visa required"),
        "note": v.get("note", ""),
        "check": v.get("check", ""),
    }


def build_deal(offer, dest: dict, oi: dict, ev: dict, usual: float,
               usual_source: str, links: dict, is_new: bool, lowest_seen) -> dict:
    seg_o, seg_r = offer.segments_out, offer.segments_ret
    codes, names = [], []
    for s in seg_o + seg_r:
        if s["carrier"] not in codes:
            codes.append(s["carrier"])
            names.append(s.get("carrier_name") or airline_name(s["carrier"]))
    if not names and offer.validating_carrier:
        # market-fare offers carry no segments — airline comes from the code
        codes = [offer.validating_carrier]
        names = [airline_name(offer.validating_carrier)]

    has_segments = bool(seg_o or seg_r)
    if has_segments:
        if offer.baggage_pieces >= 1:
            bag_note = f"{offer.baggage_pieces} × {offer.baggage_kg or 23} kg checked"
        else:
            bag_note = "Hand baggage only"
    else:
        bag_note = "Baggage: check with airline"

    flights = [s["number"] for s in seg_o] + [s["number"] for s in seg_r]

    notes = []
    if not has_segments:
        notes.append("Cached market fare — verify the live price on Google Flights before booking")
    if offer.is_direct:
        notes.append("Direct flight — first preference")
    else:
        notes.append("1 stop each way")
    if offer.seats_left is not None and offer.seats_left <= 4:
        notes.append(f"Only {offer.seats_left} seats left at this price")
    if oi["ground_pp"]:
        notes.append(
            f"Includes ₹{int(oi['ground_pp']):,}/person ground transfer from {oi['city']} "
            "(train/car round-trip for two, halved per person)"
        )

    return {
        "id": f"{dest['key']}-{offer.out_date.replace('-', '')}",
        "dest_key": dest["key"],
        "iata": dest["iata"],
        "city": dest["city"],
        "country": dest["country"],
        "flag": dest.get("flag", ""),
        "region": dest["region"],
        "is_london": bool(dest.get("is_london")),
        "city_airports": dest.get("airports") or [dest["iata"]],
        "dest_airport": offer.dest_airport,
        "visa": visa_payload(dest),
        "origin": {
            "code": oi["code"], "city": oi["city"],
            "ground_cost_pp_inr": round(oi["ground_pp"]),
            "ground_note": oi["note"],
        },
        "fare_inr": round(offer.fare_inr),
        "ground_cost_inr": round(oi["ground_pp"]),
        "effective_inr": round(ev["effective_inr"]),
        "for_two_inr": round(ev["effective_inr"] * 2),
        "usual_inr": round(usual),
        "usual_source": usual_source,
        "savings_pct": ev["raw_savings_pct"],
        "score": ev["score"],
        "tier": ev["tier"],
        "direct": offer.is_direct,
        "stops_out": offer.stops_out,
        "stops_ret": offer.stops_ret,
        "out_date": offer.out_date,
        "ret_date": offer.ret_date,
        "nights": nights_between(offer.out_date, offer.ret_date),
        "duration_out_h": round(elapsed_hours(seg_o) or offer.dur_out_h or 0, 1),
        "duration_ret_h": round(elapsed_hours(seg_r) or offer.dur_ret_h or 0, 1),
        "layovers": leg_layovers(seg_o) + leg_layovers(seg_r),
        "airlines": names,
        "airline_codes": codes,
        "validating_carrier": offer.validating_carrier,
        "airline_site": links.get("airline"),
        "airline_site_label": links.get("airline_label"),
        "flights": flights,
        "segments": {"out": seg_o, "ret": seg_r},
        "baggage": {
            "pieces": offer.baggage_pieces,
            "kg": offer.baggage_kg,
            "note": bag_note,
        },
        "seats_left": offer.seats_left,
        "links": {"airline": links.get("airline"), "google": links["google"]},
        "notes": notes,
        "is_new": is_new,
        "lowest_seen_inr": lowest_seen,
    }


def next_scan_label(now) -> str:
    scan_day = now.date() if now.hour < 6 else now.date() + timedelta(days=1)
    return f"{scan_day.strftime('%d %b %Y')}, ~06:00 IST"


# ------------------------------------------------------------------ main scan

def run_scan(provider_name: str = "auto",
             wide: bool = False, only=None, include_nearby: bool = False,
             max_calls: int | None = None, dry_run: bool = False,
             client_id: str | None = None, client_secret: str | None = None,
             tp_token: str | None = None,
             env: str = "test") -> dict:
    started = time.time()
    cfg = load_config()
    today = today_ist()
    today_iso = today.isoformat()
    scoring = cfg["scoring"]
    hist_cfg = cfg["history_cfg"]

    history_doc = load_json(HISTORY_FILE, {"days": {}})
    history = history_doc.get("days", {})

    scan_log = load_json(SCANLOG_FILE, {"date": "", "used_today": 0, "runs": []})
    if scan_log.get("date") != today_iso:
        scan_log = {"date": today_iso, "used_today": 0, "runs": []}

    provider = build_provider(
        provider_name, cfg,
        client_id=client_id, client_secret=client_secret,
        tp_token=tp_token,
        env=env if env in ("test", "production") else "test",
        scan_date=today_iso,
    )

    budget = max_calls if max_calls is not None else int(cfg["scan"]["max_api_calls_per_day"])
    limit = None
    if provider.counts_calls:
        limit = max(0, budget - int(scan_log.get("used_today") or 0))

    plan = build_plan(cfg, today, wide=wide, only=only, include_nearby=include_nearby)
    o_map = origins_map(cfg)

    collected = {}   # dest_key -> {"dest": dest, "offers": [RawOffer], "typicals": [float]}
    searches_ok = 0
    offers_seen = 0
    partial = False
    errors = []
    stop = False

    dest_by_key = {d["key"]: d for d in cfg["destinations"]}
    lo_days, hi_days = cfg["scan"]["horizon_days"]
    min_dep = (today + timedelta(days=max(10, lo_days - 22))).isoformat()
    max_dep = (today + timedelta(days=hi_days + 20)).isoformat()

    def acceptable(o):
        """Date-window sanity for bulk offers (2–16 night trips in horizon)."""
        if not (min_dep <= o.out_date <= max_dep):
            return False
        try:
            n = nights_between(o.out_date, o.ret_date)
        except ValueError:
            return False
        return 2 <= n <= 16

    if hasattr(provider, "bulk_search"):
        # Bulk-sweep providers (Travelpayouts): one call per origin covers
        # every watched sector — far cheaper than per-sector searches.
        origin_codes = []
        for origin, dest, pairs in plan:
            if origin not in origin_codes:
                origin_codes.append(origin)
        for origin_code in origin_codes:
            if limit is not None and provider.calls >= limit:
                partial = True
                break
            try:
                bulk = provider.bulk_search(origin_code)
            except ProviderError as e:
                errors.append(f"bulk sweep {origin_code}: {e}")
                continue
            for dkey, offers in bulk.items():
                dest = dest_by_key.get(dkey)
                if dest is None:
                    continue
                keep = [o for o in offers if acceptable(o)]
                if not keep:
                    continue
                bucket = collected.setdefault(
                    dkey, {"dest": dest, "offers": [], "typicals": []}
                )
                bucket["offers"].extend(keep)
                offers_seen += len(keep)
            searches_ok += 1
    else:
        for origin, dest, pairs in plan:
            if stop:
                break
            for pair in pairs:
                if limit is not None and provider.calls >= limit:
                    partial = True
                    stop = True
                    break
                try:
                    offers, meta = provider.search(origin, dest, pair)
                except QuotaExceeded:
                    partial = True
                    stop = True
                    errors.append("API quota exhausted — scan stopped early")
                    break
                except ProviderError as e:
                    errors.append(f"{origin}->{dest['key']} {pair.out_date}: {e}")
                    continue
                searches_ok += 1
                offers_seen += len(offers)
                bucket = collected.setdefault(
                    dest["key"], {"dest": dest, "offers": [], "typicals": []}
                )
                bucket["offers"].extend(offers)
                if meta.get("typical"):
                    bucket["typicals"].append(float(meta["typical"]))

    api_calls = provider.calls

    # ---- score & assemble -------------------------------------------------
    deals = []
    best_prices = []
    today_hist = {}

    if collected:
        for key, bucket in collected.items():
            dest = bucket["dest"]
            usual, usual_source = resolve_usual(dest, history, today, hist_cfg)
            offers = bucket["offers"]

            fares = [o.fare_inr for o in offers]
            typical_today = median(fares) or median(bucket["typicals"]) or usual

            def eff(o):
                return o.fare_inr + o_map[o.origin]["ground_pp"]

            best_any = min(offers, key=eff)
            directs = [o for o in offers if o.is_direct]
            best_dir = min(directs, key=eff) if directs else None

            today_hist[key] = {
                "best": round(eff(best_any)),
                "best_direct": round(eff(best_dir)) if best_dir else None,
                "typical": round(typical_today) if typical_today else None,
            }

            # candidates: best overall + best direct per (origin, date)
            groups = {}
            for o in offers:
                groups.setdefault((o.origin, o.out_date), []).append(o)
            cands = []
            for (origin, out_date), offs in groups.items():
                picks = {}
                picks[id(min(offs, key=lambda o: o.fare_inr))] = min(offs, key=lambda o: o.fare_inr)
                dset = [o for o in offs if o.is_direct]
                if dset:
                    bd = min(dset, key=lambda o: o.fare_inr)
                    picks[id(bd)] = bd
                for o in picks.values():
                    ev = evaluate(o.fare_inr, o_map[origin]["ground_pp"], usual,
                                  dest, o.is_direct, scoring)
                    if ev["qualifies"]:
                        cands.append((ev["score"], o.fare_inr, o, ev, origin))
            cands.sort(key=lambda t: (-t[0], t[1]))

            chosen = []
            chosen_dates = set()
            for sc, fare, o, ev, origin in cands:
                if len(chosen) >= int(scoring.get("max_deals_per_dest", 3)):
                    break
                if o.out_date in chosen_dates:
                    continue
                chosen_dates.add(o.out_date)
                chosen.append((o, ev, origin))

            # history-based flags
            prior = sorted(
                [d for d in history if d < today_iso and key in history[d]],
                reverse=True,
            )
            last_best = history[prior[0]][key]["best"] if prior else None
            prior_best_30d = [
                history[d][key]["best"]
                for d in prior[: int(hist_cfg.get("days_for_typical", 30))]
            ]
            if prior_best_30d:
                lowest = min(min(prior_best_30d), today_hist[key]["best"])
            else:
                lowest = today_hist[key]["best"]

            for o, ev, origin in chosen:
                is_new = last_best is None or ev["effective_inr"] < float(last_best) * 0.95
                oi = o_map[origin]
                links = deal_links(origin, dest, o.out_date, o.ret_date, o.validating_carrier)
                deals.append(build_deal(
                    o, dest, oi, ev, usual, usual_source, links, is_new, lowest
                ))

            # best-price row (for the full table)
            gap = (eff(best_any) - usual) / usual * 100 if usual else 0
            best_prices.append({
                "dest_key": key,
                "iata": dest["iata"],
                "city": dest["city"],
                "country": dest["country"],
                "flag": dest.get("flag", ""),
                "region": dest["region"],
                "is_london": bool(dest.get("is_london")),
                "best_inr": round(eff(best_any)),
                "best_direct_inr": round(eff(best_dir)) if best_dir else None,
                "best_origin": best_any.origin,
                "usual_inr": round(usual),
                "usual_source": usual_source,
                "gap_pct": round(gap, 1),
                "direct_available": bool(directs),
                "best_dates": f"{date_short(best_any.out_date)} – {date_short(best_any.ret_date)}",
                "best_out_date": best_any.out_date,
                "best_ret_date": best_any.ret_date,
                "best_airlines": [airline_name(best_any.validating_carrier)]
                if best_any.validating_carrier else [],
                "lowest_seen_inr": lowest,
                "visa": visa_payload(dest),
            })

    deals.sort(key=lambda d: (-d["score"], d["effective_inr"]))
    best_prices.sort(key=lambda r: r["gap_pct"])

    duration_s = round(time.time() - started, 1)
    now = now_ist()

    # ---- airline coverage (transparency: exactly who was scanned) ----------
    carrier_counts: Counter = Counter()
    for bucket in collected.values():
        for o in bucket["offers"]:
            if o.validating_carrier:
                carrier_counts[o.validating_carrier] += 1
    airlines_scanned = [
        {"code": c, "name": airline_name(c), "offers": n}
        for c, n in carrier_counts.most_common()
    ]

    result = {
        "site": cfg.get("site", {}),
        "generated_at": now.isoformat(timespec="seconds"),
        "generated_ist": ist_pretty(now),
        "next_scan_ist": next_scan_label(now),
        "provider": provider.name,
        "is_live": bool(provider.counts_calls),
        "partial": partial,
        "scan": {
            "searches": searches_ok,
            "api_calls": api_calls,
            "offers": offers_seen,
            "destinations_scanned": len(collected),
            "deals_found": len(deals),
            "duration_s": duration_s,
            "budget": budget,
            "budget_used_today": int(scan_log.get("used_today") or 0) + api_calls,
            "errors": errors[:10],
        },
        "deals": deals,
        "best_prices": best_prices,
        "airlines_scanned": airlines_scanned,
    }

    # ---- write outputs -----------------------------------------------------
    if dry_run:
        return result

    if collected:
        write_json(DEALS_FILE, result)

        entry = history.get(today_iso, {})
        entry.update(today_hist)
        history[today_iso] = entry
        keep = int(hist_cfg.get("keep_days", 35))
        for d in sorted(history)[:-keep] if len(history) > keep else []:
            del history[d]
        write_json(HISTORY_FILE, {"days": history})

    scan_log["used_today"] = int(scan_log.get("used_today") or 0) + api_calls
    scan_log["runs"].append({
        "ts": now.isoformat(timespec="seconds"),
        "provider": provider.name,
        "searches": searches_ok,
        "offers": offers_seen,
        "deals": len(deals),
        "ok": not errors,
        "partial": partial,
        "errors": errors[:5],
    })
    scan_log["runs"] = scan_log["runs"][-10:]
    write_json(SCANLOG_FILE, scan_log)

    return result


def record_failure(message: str) -> None:
    """Log a failed run so the site can show staleness and the schedule stays alive."""
    cfg = None
    try:
        cfg = load_config()
    except Exception:
        pass
    hist_keep = 10
    scan_log = load_json(SCANLOG_FILE, {"date": "", "used_today": 0, "runs": []})
    today_iso = today_ist().isoformat()
    if scan_log.get("date") != today_iso:
        scan_log = {"date": today_iso, "used_today": 0, "runs": []}
    scan_log["runs"].append({
        "ts": now_ist().isoformat(timespec="seconds"),
        "provider": "error",
        "searches": 0,
        "offers": 0,
        "deals": 0,
        "ok": False,
        "partial": False,
        "errors": [message[:300]],
    })
    scan_log["runs"] = scan_log["runs"][-hist_keep:]
    write_json(SCANLOG_FILE, scan_log)


def print_summary(result: dict) -> None:
    s = result["scan"]
    mode = "LIVE" if result["is_live"] else "DEMO"
    print(f"DEAL (DEL + A) — {mode} ({result['provider']})")
    print(f"  searches={s['searches']} api_calls={s['api_calls']} offers={s['offers']} "
          f"destinations={s['destinations_scanned']} deals={s['deals_found']} "
          f"in {s['duration_s']}s")
    if result.get("partial"):
        print("  [partial scan — daily budget/quota reached]")
    for e in s["errors"]:
        print(f"  ! {e}")
    print()
    for d in result["deals"]:
        stops = "direct" if d["direct"] else f"{d['stops_out']}+{d['stops_ret']} stop"
        airlines = ", ".join(d["airlines"])
        print(
            f"  [{d['tier']:>5}] {d['flag']} {d['city']:<18} "
            f"{fmt_inr(d['effective_inr']):>9}  -{d['savings_pct']}%  "
            f"{d['out_date']}→{d['ret_date']} ({d['nights']}N)  {stops}  {airlines}"
        )
