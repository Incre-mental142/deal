"""Amadeus Flight Offers Search provider (live published fares).

Uses the free self-service TEST environment by default (cached real data,
monthly free quota). Set AMADEUS_ENV=production for live real-time data
(requires production approval on your Amadeus account; same free quota,
pay-per-call beyond it).

Note: Amadeus Self-Service returns airline PUBLISHED fares — the fares
airlines sell on their own websites — and excludes OTA-negotiated fares.
It does not return some carriers (British Airways, American, Delta, most
low-cost carriers).
"""

import time

import requests

from ..airlines import airline_name
from ..models import RawOffer, leg_layovers
from ..util import iso_duration_hours, median
from .base import BaseProvider, ProviderError, QuotaExceeded

TOKEN_URL = "/v1/security/oauth2/token"
OFFERS_URL = "/v2/shopping/flight-offers"


class AmadeusProvider(BaseProvider):
    counts_calls = True

    def __init__(self, client_id: str, client_secret: str, env: str = "test",
                 sleep_s: float = 0.35, max_layover_h: float = 14,
                 min_layover_m: int = 60):
        self.client_id = client_id
        self.client_secret = client_secret
        self.base = (
            "https://test.api.amadeus.com" if env != "production"
            else "https://api.amadeus.com"
        )
        self.name = "amadeus" + ("" if env != "production" else "-production")
        self.sleep_s = sleep_s
        self.max_layover_h = max_layover_h
        self.min_layover_m = min_layover_m
        self._token = None
        self._token_exp = 0.0
        self.calls = 0
        self.warnings: list[str] = []

    # -- auth ---------------------------------------------------------------

    def _get_token(self) -> str:
        if self._token and time.time() < self._token_exp - 60:
            return self._token
        try:
            r = requests.post(
                self.base + TOKEN_URL,
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
                timeout=25,
            )
        except requests.RequestException as e:
            raise ProviderError(f"auth request failed: {e}") from e
        if r.status_code != 200:
            raise ProviderError(f"auth failed ({r.status_code}): {r.text[:200]}")
        js = r.json()
        self._token = js.get("access_token")
        self._token_exp = time.time() + int(js.get("expires_in", 1799))
        if not self._token:
            raise ProviderError("auth response missing access_token")
        return self._token

    # -- search ---------------------------------------------------------------

    def search(self, origin: str, dest_cfg: dict, pair):
        self.calls += 1
        params = {
            "originLocationCode": origin,
            "destinationLocationCode": dest_cfg["iata"],
            "departureDate": pair.out_date,
            "returnDate": pair.ret_date,
            "adults": 1,
            "travelClass": "ECONOMY",
            "currencyCode": "INR",
            "max": 30,
        }
        js = self._get(OFFERS_URL, params)
        return self._parse(js, origin, dest_cfg, pair)

    def _get(self, path: str, params: dict) -> dict:
        last_err = "unknown"
        for attempt in range(4):
            time.sleep(self.sleep_s)
            try:
                r = requests.get(
                    self.base + path,
                    params=params,
                    headers={"Authorization": f"Bearer {self._get_token()}"},
                    timeout=30,
                )
            except requests.RequestException as e:
                last_err = str(e)
                time.sleep(1.5 * (attempt + 1))
                continue
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                code = self._error_code(r)
                if code == 38195:  # monthly free quota exhausted
                    raise QuotaExceeded("Amadeus monthly free quota exhausted")
                last_err = f"429 rate limit ({r.text[:120]})"
                time.sleep(2.0 * (attempt + 1))
                continue
            if r.status_code == 401:
                self._token = None
                last_err = "401 token expired"
                continue
            if r.status_code == 400:
                # bad params / unsupported pair — treat as no results
                self.warnings.append(f"400 on {params.get('originLocationCode')}"
                                     f"->{params.get('destinationLocationCode')}")
                return {"data": []}
            last_err = f"{r.status_code} {r.text[:160]}"
            time.sleep(2.0 * (attempt + 1))
        raise ProviderError(f"Amadeus request failed after retries: {last_err}")

    @staticmethod
    def _error_code(r) -> int | None:
        try:
            errs = r.json().get("errors", [])
            return errs[0].get("code") if errs else None
        except Exception:
            return None

    # -- parsing ----------------------------------------------------------------

    def _parse(self, js: dict, origin: str, dest_cfg: dict, pair):
        dicts = js.get("dictionaries", {}) or {}
        carriers = dicts.get("carriers", {}) or {}
        aircraft_map = dicts.get("aircraft", {}) or {}

        offers = []
        fares = []
        for o in js.get("data", []):
            itins = o.get("itineraries", [])
            if len(itins) < 2:
                continue
            price = o.get("price", {}) or {}
            if price.get("currency") not in (None, "INR"):
                continue
            try:
                fare = float(price.get("grandTotal") or price.get("total") or 0)
            except (TypeError, ValueError):
                continue
            if fare <= 0:
                continue

            seg_out = self._segments(itins[0].get("segments", []), carriers, aircraft_map)
            seg_ret = self._segments(itins[1].get("segments", []), carriers, aircraft_map)
            if not seg_out or not seg_ret:
                continue
            stops_out, stops_ret = len(seg_out) - 1, len(seg_ret) - 1
            if stops_out > 1 or stops_ret > 1:
                continue

            bad_layover = False
            for segs in (seg_out, seg_ret):
                for lay in leg_layovers(segs):
                    mins = lay["hours"] * 60
                    if mins < self.min_layover_m or lay["hours"] > self.max_layover_h:
                        bad_layover = True
            if bad_layover:
                continue

            pieces, kg = self._bags(o)
            dest_airport = seg_out[-1]["to"]
            validating = (o.get("validatingAirlineCodes")
                          or [seg_out[0]["carrier"]])[0]

            offers.append(RawOffer(
                origin=origin, dest_key=dest_cfg["key"], dest_airport=dest_airport,
                out_date=pair.out_date, ret_date=pair.ret_date, fare_inr=fare,
                stops_out=stops_out, stops_ret=stops_ret,
                segments_out=seg_out, segments_ret=seg_ret,
                validating_carrier=validating,
                baggage_pieces=pieces, baggage_kg=kg,
                seats_left=o.get("numberOfBookableSeats"),
            ))
            fares.append(fare)

        return offers, {"typical": median(fares)}

    def _segments(self, raw: list, carriers: dict, aircraft_map: dict) -> list[dict]:
        out = []
        for s in raw:
            carrier = s.get("carrierCode", "")
            dep = (s.get("departure", {}) or {}).get("at", "")[:16]
            arr = (s.get("arrival", {}) or {}).get("at", "")[:16]
            if not dep or not arr or not carrier:
                continue
            code = (s.get("aircraft", {}) or {}).get("code")
            out.append({
                "carrier": carrier,
                "carrier_name": airline_name(carrier, carriers),
                "number": f"{carrier} {s.get('number', '')}".strip(),
                "from": (s.get("departure", {}) or {}).get("iataCode", ""),
                "to": (s.get("arrival", {}) or {}).get("iataCode", ""),
                "dep": dep,
                "arr": arr,
                "duration_h": round(iso_duration_hours(s.get("duration")), 1),
                "aircraft": aircraft_map.get(code, code or ""),
            })
        return out

    @staticmethod
    def _bags(offer: dict) -> tuple[int, int | None]:
        pieces_list, kg_list = [], []
        for tp in (offer.get("travelerPricings") or [])[:1]:
            for fd in tp.get("fareDetailsBySegment", []) or []:
                bags = fd.get("includedCheckedBags") or {}
                pieces_list.append(int(bags.get("quantity") or 0))
                if bags.get("weightUnit") == "KG" and bags.get("weight"):
                    kg_list.append(int(bags["weight"]))
        pieces = min(pieces_list) if pieces_list else 0
        kg = min(kg_list) if kg_list else None
        return pieces, kg
