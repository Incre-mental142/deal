"""Core data structures passed between providers and the scan pipeline."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Pair:
    out_date: str  # YYYY-MM-DD
    ret_date: str  # YYYY-MM-DD

    @property
    def ident(self) -> str:
        return f"{self.out_date}|{self.ret_date}"


@dataclass
class RawOffer:
    origin: str                 # origin airport code (DEL / ATQ / ...)
    dest_key: str               # config destination key
    dest_airport: str           # actual arrival airport, e.g. LHR
    out_date: str
    ret_date: str
    fare_inr: float             # round-trip per person, economy
    stops_out: int
    stops_ret: int
    segments_out: list = field(default_factory=list)
    segments_ret: list = field(default_factory=list)
    validating_carrier: str = ""
    baggage_pieces: int = 0
    baggage_kg: int | None = None
    seats_left: int | None = None
    dur_out_h: float | None = None
    dur_ret_h: float | None = None

    @property
    def is_direct(self) -> bool:
        return self.stops_out == 0 and self.stops_ret == 0

    @property
    def total_stops(self) -> int:
        return self.stops_out + self.stops_ret

    @property
    def primary_carrier(self) -> str:
        if self.segments_out:
            return self.segments_out[0].get("carrier", self.validating_carrier)
        return self.validating_carrier

    @property
    def pair(self) -> Pair:
        return Pair(self.out_date, self.ret_date)


def leg_duration_hours(segments: list[dict]) -> float:
    return sum(float(s.get("duration_h") or 0) for s in segments)


def leg_layovers(segments: list[dict]) -> list[dict]:
    """Layovers between consecutive segments of one leg."""
    out = []
    for a, b in zip(segments, segments[1:]):
        try:
            arr = datetime.fromisoformat(a["arr"][:16])
            dep = datetime.fromisoformat(b["dep"][:16])
        except (KeyError, ValueError):
            continue
        mins = int((dep - arr).total_seconds() // 60)
        if mins < 0:
            mins = 0
        out.append(
            {
                "airport": a["to"],
                "hours": round(mins / 60, 1),
                "overnight": arr.date() != dep.date(),
            }
        )
    return out
