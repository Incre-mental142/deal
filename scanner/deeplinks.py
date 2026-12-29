"""Deep links for deals.

Policy: booking links point to the AIRLINE'S OWN WEBSITE only (no
aggregators/OTAs). Google Flights is included as the price-verification
platform the user asked for (it also links to airline-direct booking).
"""

from urllib.parse import quote_plus

from .airlines import airline_site


def google_flights_url(origin: str, dest_iata: str, out_date: str, ret_date: str) -> str:
    q = f"Flights from {origin} to {dest_iata} on {out_date} through {ret_date}"
    return "https://www.google.com/travel/flights?q=" + quote_plus(q) + "&curr=INR"


def airline_direct_url(carrier_code: str) -> tuple[str | None, str | None]:
    """(url, label) for the airline's official site, or (None, None) if unknown."""
    site = airline_site(carrier_code)
    if not site:
        return None, None
    label = site.replace("https://", "").replace("http://", "").replace("www.", "").rstrip("/")
    return site, label


def deal_links(origin: str, dest_cfg: dict, out_date: str, ret_date: str, carrier_code: str) -> dict:
    site, label = airline_direct_url(carrier_code)
    links = {"google": google_flights_url(origin, dest_cfg["iata"], out_date, ret_date)}
    if site:
        links["airline"] = site
        links["airline_label"] = label
    return links
