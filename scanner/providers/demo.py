"""Demo provider: deterministic, realistic simulated fares.

Mirrors live-mode coverage (excludes LCCs and carriers Amadeus Self-Service
does not return) so the site sets correct expectations. Clearly labelled
DEMO in the UI — used until free Amadeus API keys are configured.
"""

import random
from datetime import datetime, timedelta

from ..airlines import EXCLUDED_CARRIERS, LONG_AIRCRAFT, SHORT_AIRCRAFT, airline_name
from ..models import RawOffer
from ..util import median
from .base import BaseProvider

HUB_CARRIERS = {
    "EK": "DXB", "QR": "DOH", "EY": "AUH", "TK": "IST", "SQ": "SIN", "MH": "KUL",
    "TG": "BKK", "CX": "HKG", "LH": "FRA", "AF": "CDG", "KL": "AMS", "VS": "LHR",
    "KE": "ICN", "CA": "PEK", "MU": "PVG", "CZ": "CAN", "VN": "SGN", "ET": "ADD",
    "KQ": "NBO", "GF": "BAH", "WY": "MCT", "SV": "RUH", "RJ": "AMM", "MS": "CAI",
    "UL": "CMB", "KC": "ALA", "SU": "SVO", "FZ": "DXB", "AI": "BOM",
}

DEP_TIMES = ["06:20", "09:45", "13:10", "15:50", "19:35", "23:05"]


class DemoProvider(BaseProvider):
    name = "demo"
    counts_calls = False

    def __init__(self, cfg: dict, scan_date: str):
        self.cfg = cfg
        self.scan_date = scan_date
        self.max_layover_h = float(cfg["scan"].get("max_layover_hours", 14))

    # -- public ------------------------------------------------------------

    def search(self, origin: str, dest_cfg: dict, pair):
        rng = random.Random(
            f"demo|{self.scan_date}|{origin}|{dest_cfg['key']}|{pair.out_date}|{pair.ret_date}"
        )
        baseline = float(dest_cfg["baseline_inr"])
        hours = dest_cfg.get("hours_direct")
        direct_carriers = [
            c for c in dest_cfg.get("direct_carriers", []) if c not in EXCLUDED_CARRIERS
        ]
        direct_ok = hours is not None and bool(direct_carriers) and rng.random() < 0.92
        airports = dest_cfg.get("airports") or [dest_cfg["iata"]]

        n_offers = rng.randint(6, 9)
        has_deal = rng.random() < 0.30
        deal_price = round(baseline * rng.uniform(0.55, 0.82)) if has_deal else None
        deal_idx = rng.randrange(n_offers) if has_deal else -1
        deal_direct = has_deal and direct_ok and rng.random() < 0.4

        offers = []
        for i in range(n_offers):
            make_direct = direct_ok and (rng.random() < 0.38 or (i == deal_idx and deal_direct))
            if i == deal_idx:
                fare = float(deal_price)
            elif make_direct:
                fare = baseline * rng.uniform(1.05, 1.45)
            else:
                fare = baseline * rng.uniform(0.95, 1.30)
            fare = float(max(round(fare), round(baseline * 0.45)))

            if make_direct:
                offer = self._direct_offer(rng, origin, dest_cfg, pair, airports,
                                           direct_carriers, fare)
            else:
                offer = self._onestop_offer(rng, origin, dest_cfg, pair, airports, fare)
            if offer:
                offers.append(offer)

        fares = [o.fare_inr for o in offers]
        return offers, {"typical": median(fares)}

    # -- builders ----------------------------------------------------------

    def _seg(self, rng, dep_dt: datetime, dur_h: float, carrier: str, from_iata: str,
             to_iata: str) -> dict:
        arr_dt = dep_dt + timedelta(hours=dur_h)
        aircraft = rng.choice(SHORT_AIRCRAFT if dur_h < 6 else LONG_AIRCRAFT)
        return {
            "carrier": carrier,
            "carrier_name": airline_name(carrier),
            "number": f"{carrier} {rng.randint(101, 989)}",
            "from": from_iata,
            "to": to_iata,
            "dep": dep_dt.strftime("%Y-%m-%dT%H:%M"),
            "arr": arr_dt.strftime("%Y-%m-%dT%H:%M"),
            "duration_h": round(dur_h, 1),
            "aircraft": aircraft,
        }

    def _bags(self, rng) -> tuple[int, int | None]:
        pieces = rng.choice([1, 1, 1, 2])
        kg = rng.choice([23, 23, 23, 25])
        return pieces, kg

    def _direct_offer(self, rng, origin, dest_cfg, pair, airports, carriers, fare):
        carrier = rng.choice(carriers)
        hours = float(dest_cfg["hours_direct"])
        dest_airport = rng.choice(airports)
        dur_out = hours * rng.uniform(0.97, 1.08)
        dur_ret = hours * rng.uniform(0.97, 1.08)

        dep_out = self._dt(pair.out_date, rng.choice(DEP_TIMES))
        dep_ret = self._dt(pair.ret_date, rng.choice(DEP_TIMES))
        pieces, kg = self._bags(rng)
        return RawOffer(
            origin=origin, dest_key=dest_cfg["key"], dest_airport=dest_airport,
            out_date=pair.out_date, ret_date=pair.ret_date, fare_inr=fare,
            stops_out=0, stops_ret=0,
            segments_out=[self._seg(rng, dep_out, dur_out, carrier, origin, dest_airport)],
            segments_ret=[self._seg(rng, dep_ret, dur_ret, carrier, dest_airport, origin)],
            validating_carrier=carrier,
            baggage_pieces=pieces, baggage_kg=kg,
            seats_left=rng.choice([None, rng.randint(1, 9)]),
        )

    def _onestop_offer(self, rng, origin, dest_cfg, pair, airports, fare):
        hub_carrier = rng.choice(list(HUB_CARRIERS))
        hub = HUB_CARRIERS[hub_carrier]
        dest_airport = rng.choice(airports)
        if dest_airport == hub:
            return None

        hours = dest_cfg.get("hours_direct")
        leg1 = (float(hours) * rng.uniform(0.42, 0.6)) if hours else rng.uniform(2.5, 7.0)
        leg2 = rng.uniform(2.5, 9.5)
        layover = rng.uniform(1.5, min(11.0, self.max_layover_h - 1))

        dep_out = self._dt(pair.out_date, rng.choice(DEP_TIMES))
        arr_hub = dep_out + timedelta(hours=leg1)
        dep_hub = arr_hub + timedelta(hours=layover)
        seg_out = [
            self._seg(rng, dep_out, leg1, hub_carrier, origin, hub),
            self._seg(rng, dep_hub, leg2, hub_carrier, hub, dest_airport),
        ]

        dep_ret = self._dt(pair.ret_date, rng.choice(DEP_TIMES))
        leg1r = leg2 * rng.uniform(0.85, 1.2)
        leg2r = leg1 * rng.uniform(0.85, 1.2)
        layover_r = rng.uniform(1.5, min(11.0, self.max_layover_h - 1))
        arr_hub_r = dep_ret + timedelta(hours=leg1r)
        dep_hub_r = arr_hub_r + timedelta(hours=layover_r)
        seg_ret = [
            self._seg(rng, dep_ret, leg1r, hub_carrier, dest_airport, hub),
            self._seg(rng, dep_hub_r, leg2r, hub_carrier, hub, origin),
        ]

        pieces, kg = self._bags(rng)
        return RawOffer(
            origin=origin, dest_key=dest_cfg["key"], dest_airport=dest_airport,
            out_date=pair.out_date, ret_date=pair.ret_date, fare_inr=fare,
            stops_out=1, stops_ret=1,
            segments_out=seg_out, segments_ret=seg_ret,
            validating_carrier=hub_carrier,
            baggage_pieces=pieces, baggage_kg=kg,
            seats_left=rng.choice([None, rng.randint(1, 9)]),
        )

    def _dt(self, date_iso: str, hhmm: str) -> datetime:
        return datetime.fromisoformat(f"{date_iso}T{hhmm}")
