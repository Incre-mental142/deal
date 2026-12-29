"""Travelpayouts (Aviasales) Travel Data API provider.

Free, self-serve real-world market fares — includes low-cost carriers
(IndiGo, AirAsia, …) which GDS feeds never carried. Prices are cached
market prices (up to ~48h) from the Aviasales metasearch; every deal
links to Google Flights + the airline site to verify before booking.

Findings baked in from live testing (Dec 2026):
  - DEL data needs market=us (default ru market has no DEL-origin cache)
  - the API throttles bursts — calls are spaced >= 2.5s, one retry on empty
  - /v1/prices/cheap options carry duration_to/duration_back + flight_number
  - prices are fetched in USD and converted to INR at the daily FX rate
    (open.er-api.com, no key) with a config fallback

Endpoints used:
  /v1/prices/cheap   — cheapest origin→everywhere, many date options (1 call)
  /v1/prices/direct  — same but direct flights only (1 call)
  /aviasales/v3/prices_for_dates — date-specific offers for one sector
"""

import time

import requests

from ..models import RawOffer
from ..util import median
from .base import BaseProvider, ProviderError

BASE = "https://api.travelpayouts.com"
FX_URL = "https://open.er-api.com/v6/latest/USD"
MARKET = "us"  # the market whose cache actually contains DEL-origin searches


class TravelpayoutsProvider(BaseProvider):
    name = "travelpayouts"
    counts_calls = True

    def __init__(self, token: str, cfg: dict, fx_fallback: float = 88.0):
        self.token = token
        self.cfg = cfg
        self.sleep_s = max(2.5, float(cfg["scan"].get("sleep_between_calls_s", 0.35)))
        self.fx_fallback = float(fx_fallback)
        self._fx = None
        self.calls = 0
        self.warnings = []

        # airport (and city) code -> dest_key, from the config watchlist
        self.airport_to_dest = {}
        for d in cfg["destinations"]:
            for a in (d.get("airports") or [d["iata"]]) + [d["iata"]]:
                self.airport_to_dest[a] = d["key"]
        self.dests = {d["key"]: d for d in cfg["destinations"]}

    # -- helpers -----------------------------------------------------------

    def fx(self) -> float:
        if self._fx:
            return self._fx
        try:
            r = requests.get(FX_URL, timeout=15)
            self._fx = float(r.json()["rates"]["INR"])
        except Exception:
            self._fx = self.fx_fallback
            self.warnings.append(
                f"FX fetch failed — using fallback ₹{self.fx_fallback}/USD"
            )
        return self._fx

    def _to_inr(self, usd) -> float:
        return round(float(usd) * self.fx())

    def _get(self, path: str, params: dict, retry_on_empty: bool = False) -> dict:
        params = dict(params)
        params["token"] = self.token
        if "market" not in params:
            params["market"] = MARKET

        def fetch() -> dict:
            time.sleep(self.sleep_s)
            try:
                r = requests.get(BASE + path, params=params, timeout=30)
            except requests.RequestException as e:
                raise ProviderError(f"request failed: {e}") from e
            self.calls += 1
            if r.status_code == 200:
                try:
                    return r.json()
                except ValueError as e:
                    raise ProviderError("invalid JSON response") from e
            if r.status_code in (401, 403):
                raise ProviderError(
                    f"auth failed ({r.status_code}) — check TRAVELPAYOUTS_TOKEN"
                )
            self.warnings.append(f"{path}: HTTP {r.status_code}")
            return {}

        js = fetch()
        # the cache can be briefly throttled/empty — one patient retry
        if retry_on_empty and not (js.get("prices") or js.get("data")):
            time.sleep(15)
            js = fetch()
        return js

    @staticmethod
    def _day(value) -> str:
        return (value or "")[:10]

    # -- bulk sweep (the deal radar's main data source) ----------------------

    def _offer_from_v3(self, origin: str, o: dict, dest_cfg: dict | None = None):
        """Build a RawOffer from an /aviasales/v3/prices_for_dates record."""
        airport = o.get("destination_airport") or ""
        dkey = (self.airport_to_dest.get(airport)
                or self.airport_to_dest.get(o.get("destination") or ""))
        if not dkey:
            return None
        if dest_cfg and dkey != dest_cfg["key"]:
            return None
        price = o.get("price")
        dep = self._day(o.get("departure_at"))
        ret = self._day(o.get("return_at"))
        if not price or not dep or not ret or dep >= ret:
            return None
        stops_out = int(o.get("transfers") or 0)
        stops_ret = int(o.get("return_transfers") or 0)
        if stops_out > 1 or stops_ret > 1:
            return None
        dur_out = (o.get("duration_to") or 0) / 60
        dur_ret = (o.get("duration_back") or o.get("duration_return") or 0) / 60
        return RawOffer(
            origin=origin,
            dest_key=dkey,
            dest_airport=airport or (self.dests[dkey].get("airports") or [self.dests[dkey]["iata"]])[0],
            out_date=dep,
            ret_date=ret,
            fare_inr=self._to_inr(price),
            stops_out=stops_out,
            stops_ret=stops_ret,
            segments_out=[],
            segments_ret=[],
            validating_carrier=o.get("airline") or "",
            dur_out_h=round(dur_out, 1) if dur_out else None,
            dur_ret_h=round(dur_ret, 1) if dur_ret else None,
        )

    def bulk_search(self, origin: str) -> dict:
        """Fares from `origin` to every watched destination.

        Merges three cache sources for robustness (any one can be briefly
        empty when its batch expires):
          A) /aviasales/v3/prices_for_dates origin-only (1000 cheapest —
             short/medium haul, incl. low-cost carriers)
          B) destination-specific v3 calls for tier 0/1 (London watch +
             daily favourites — needed because long-hauls don't make the
             price-sorted top-1000)
          C) /v1/prices/cheap + /v1/prices/direct (classic caches)

        Returns {dest_key: [RawOffer, ...]} — one offer per unique date pair
        (cheapest wins; a direct result beats a 1-stop at equal dates).
        """
        merged: dict = {}  # dest_key -> {(dep, ret): RawOffer}
        self.fx()

        def add(offer: RawOffer) -> None:
            dm = merged.setdefault(offer.dest_key, {})
            key = (offer.out_date, offer.ret_date)
            cur = dm.get(key)
            if cur is None:
                dm[key] = offer
            elif (offer.fare_inr < cur.fare_inr
                  or (offer.stops_out == 0 and cur.stops_out > 0)):
                dm[key] = offer

        # A) origin-only bulk sweep
        js = self._get("/aviasales/v3/prices_for_dates", {
            "origin": origin,
            "one_way": "false",
            "unique": "false",
            "sorting": "price",
            "limit": 1000,
            "currency": "usd",
        }, retry_on_empty=True)
        for o in js.get("data") or []:
            offer = self._offer_from_v3(origin, o)
            if offer:
                add(offer)

        # B) destination-specific depth for priority tiers (incl. London)
        for d in self.cfg["destinations"]:
            if d.get("tier", 2) > 1 or not d.get("iata"):
                continue
            js = self._get("/aviasales/v3/prices_for_dates", {
                "origin": origin,
                "destination": d["iata"],
                "one_way": "false",
                "unique": "false",
                "sorting": "price",
                "limit": 30,
                "currency": "usd",
            }, retry_on_empty=False)
            for o in js.get("data") or []:
                offer = self._offer_from_v3(origin, o, d)
                if offer:
                    add(offer)

        # C) classic cheap/direct caches
        for path, is_direct in (("/v1/prices/cheap", False), ("/v1/prices/direct", True)):
            js = self._get(path, {"origin": origin, "currency": "usd"},
                           retry_on_empty=False)
            for airport, options in (js.get("prices") or {}).items():
                dkey = self.airport_to_dest.get(airport)
                if not dkey:
                    continue
                for _idx, o in options.items():
                    if not isinstance(o, dict):
                        continue
                    price = o.get("price")
                    dep = self._day(o.get("departure_at"))
                    ret = self._day(o.get("return_at"))
                    if not price or not dep or not ret or dep >= ret:
                        continue
                    transfers = int(o.get("transfers") or 0)
                    if transfers > 1:
                        continue
                    dur_out = (o.get("duration_to") or 0) / 60
                    dur_ret = (o.get("duration_back") or 0) / 60
                    add(RawOffer(
                        origin=origin,
                        dest_key=dkey,
                        dest_airport=airport,
                        out_date=dep,
                        ret_date=ret,
                        fare_inr=self._to_inr(price),
                        stops_out=0 if is_direct else transfers,
                        stops_ret=0,
                        segments_out=[],
                        segments_ret=[],
                        validating_carrier=o.get("airline") or "",
                        dur_out_h=round(dur_out, 1) if dur_out else None,
                        dur_ret_h=round(dur_ret, 1) if dur_ret else None,
                    ))

        return {k: list(v.values()) for k, v in merged.items()}

    # -- per-sector search (manual deep-dives via run_scan.py --only) ---------

    def search(self, origin: str, dest_cfg: dict, pair):
        js = self._get("/aviasales/v3/prices_for_dates", {
            "origin": origin,
            "destination": dest_cfg["iata"],
            "departure_at": pair.out_date,
            "return_at": pair.ret_date,
            "one_way": "false",
            "unique": "false",
            "sorting": "price",
            "limit": 16,
            "currency": "usd",
        }, retry_on_empty=False)
        offers = []
        fares = []
        airports = dest_cfg.get("airports") or [dest_cfg["iata"]]
        for o in js.get("data") or []:
            price = o.get("price")
            if not price:
                continue
            dep = self._day(o.get("departure_at"))
            ret = self._day(o.get("return_at"))
            if not dep or not ret:
                continue
            stops_out = int(o.get("transfers") or 0)
            stops_ret = int(o.get("return_transfers") or 0)
            if stops_out > 1 or stops_ret > 1:
                continue
            airline = o.get("airline") or ""
            dur_out = (o.get("duration_to") or 0) / 60
            dur_ret = (o.get("duration_back") or o.get("duration_return") or 0) / 60
            offers.append(RawOffer(
                origin=origin,
                dest_key=dest_cfg["key"],
                dest_airport=o.get("destination_airport") or airports[0],
                out_date=dep,
                ret_date=ret,
                fare_inr=self._to_inr(price),
                stops_out=stops_out,
                stops_ret=stops_ret,
                segments_out=[],
                segments_ret=[],
                validating_carrier=airline,
                dur_out_h=round(dur_out, 1) if dur_out else None,
                dur_ret_h=round(dur_ret, 1) if dur_ret else None,
            ))
            fares.append(float(price))

        typical_usd = median(fares)
        return offers, {"typical": self._to_inr(typical_usd) if typical_usd else None}
