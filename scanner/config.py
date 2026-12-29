"""Load and validate config/deal_config.json."""

import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "deal_config.json"
DOCS_DIR = ROOT / "docs"

VALID_VISA_STATUS = {"visa_free", "voa", "eta", "evisa", "visa_required", "domestic"}
VALID_REGIONS = {
    "domestic", "south_asia", "se_asia", "gulf", "central_asia",
    "east_asia", "africa", "europe", "americas", "oceania",
}

DEFAULT_SCAN = {
    "horizon_days": [32, 92],
    "date_pairs_per_dest": 2,
    "london_date_pairs": 3,
    "max_api_calls_per_day": 55,
    "sleep_between_calls_s": 0.35,
    "max_layover_hours": 14,
    "min_layover_minutes": 60,
    "nights_by_region": {
        "south_asia": [4, 7],
        "se_asia": [4, 8],
        "gulf": [4, 7],
        "central_asia": [5, 8],
        "east_asia": [5, 9],
        "africa": [6, 10],
        "europe": [7, 11],
        "americas": [7, 12],
        "oceania": [7, 12],
    },
    "depart_hour_choices": ["06:20", "09:45", "13:10", "15:50", "19:35", "23:05"],
}

DEFAULT_SCORING = {
    "min_raw_savings_pct": 15,
    "tier_epic": 35,
    "tier_great": 25,
    "bonus_visa_free_voa": 5,
    "bonus_eta": 3,
    "bonus_evisa": 2,
    "bonus_london": 5,
    "bonus_direct": 2,
    "max_deals_per_dest": 3,
}

DEFAULT_HISTORY = {
    "keep_days": 35,
    "days_for_typical": 30,
    "min_history_days": 8,
    "exclude_deal_days": True,
    "deal_day_threshold_pct": 15,
}


class ConfigError(Exception):
    pass


def _merge_defaults(section: dict, defaults: dict) -> dict:
    merged = dict(defaults)
    merged.update(section or {})
    return merged


def load_config(path: str | pathlib.Path | None = None) -> dict:
    p = pathlib.Path(path) if path else CONFIG_PATH
    if not p.exists():
        raise ConfigError(f"Config file not found: {p}")
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ConfigError(f"Invalid JSON in {p}: {e}") from e

    dests = cfg.get("destinations")
    if not dests or not isinstance(dests, list):
        raise ConfigError("config must contain a non-empty 'destinations' list")

    seen_keys = set()
    for i, d in enumerate(dests):
        for field in ("key", "iata", "city", "country", "region", "baseline_inr", "flag"):
            if field not in d:
                raise ConfigError(f"destination #{i} missing field '{field}'")
        if d["key"] in seen_keys:
            raise ConfigError(f"duplicate destination key: {d['key']}")
        seen_keys.add(d["key"])
        tier = d.get("tier", 2)
        if tier not in (0, 1, 2, 3):
            raise ConfigError(f"destination {d['key']}: tier must be 0-3")
        if d["region"] not in VALID_REGIONS:
            raise ConfigError(f"destination {d['key']}: unknown region '{d['region']}'")
        if not isinstance(d["baseline_inr"], (int, float)) or d["baseline_inr"] <= 0:
            raise ConfigError(f"destination {d['key']}: baseline_inr must be > 0")
        visa = d.get("visa") or {}
        if visa.get("status") not in VALID_VISA_STATUS:
            raise ConfigError(
                f"destination {d['key']}: visa.status must be one of {sorted(VALID_VISA_STATUS)}"
            )
        if not d.get("airports"):
            d["airports"] = [d["iata"]]

    cfg["scan"] = _merge_defaults(cfg.get("scan", {}), DEFAULT_SCAN)
    cfg["scoring"] = _merge_defaults(cfg.get("scoring", {}), DEFAULT_SCORING)
    cfg["history_cfg"] = _merge_defaults(cfg.get("history", {}), DEFAULT_HISTORY)
    return cfg


def enabled_nearby(cfg: dict) -> list[dict]:
    return [n for n in cfg.get("nearby_airports", []) if n.get("enabled")]
