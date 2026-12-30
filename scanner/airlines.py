"""Airline reference data: names + OFFICIAL airline websites (for book-direct links).

Sites are the airline's own booking site — deliberately no aggregators/OTAs.
Unknown carriers fall back to a Google search for the airline's official site.
"""

# IATA code -> (display name, official site)
AIRLINES = {
    "AI": ("Air India", "https://www.airindia.com"),
    "6E": ("IndiGo", "https://www.goindigo.in"),
    "QP": ("Akasa Air", "https://www.akasaair.com"),
    "SG": ("SpiceJet", "https://www.spicejet.com"),
    "IX": ("Air India Express", "https://www.airindiaexpress.com"),
    "EK": ("Emirates", "https://www.emirates.com"),
    "EY": ("Etihad Airways", "https://www.etihad.com"),
    "QR": ("Qatar Airways", "https://www.qatarairways.com"),
    "FZ": ("flydubai", "https://www.flydubai.com"),
    "G9": ("Air Arabia", "https://www.airarabia.com"),
    "J9": ("Jazeera Airways", "https://www.jazeeraairways.com"),
    "WY": ("Oman Air", "https://www.omanair.com"),
    "GF": ("Gulf Air", "https://www.gulfair.com"),
    "SV": ("Saudia", "https://www.saudia.com"),
    "XY": ("flynas", "https://www.flynas.com"),
    "TK": ("Turkish Airlines", "https://www.turkishairlines.com"),
    "PC": ("Pegasus", "https://www.flypgs.com"),
    "RJ": ("Royal Jordanian", "https://www.rj.com"),
    "MS": ("EgyptAir", "https://www.egyptair.com"),
    "UL": ("SriLankan Airlines", "https://www.srilankan.com"),
    "BG": ("Biman Bangladesh", "https://www.biman-airlines.com"),
    "RA": ("Nepal Airlines", "https://www.nepalairlines.com"),
    "TG": ("Thai Airways", "https://www.thaiairways.com"),
    "FD": ("Thai AirAsia", "https://www.thaiairasia.com"),
    "MH": ("Malaysia Airlines", "https://www.malaysiaairlines.com"),
    "AK": ("AirAsia", "https://www.airasia.com"),
    "VJ": ("VietJet Air", "https://www.vietjetair.com"),
    "XJ": ("Thai AirAsia X", "https://www.airasia.com"),
    "OD": ("Batik Air Malaysia", "https://www.batikair.com"),
    "JT": ("Lion Air", "https://www.lionair.co.id"),
    "KU": ("Kuwait Airways", "https://www.kuwait-airways.com"),
    "9I": ("Alliance Air", "https://www.allianceair.in"),
    "SQ": ("Singapore Airlines", "https://www.singaporeair.com"),
    "CX": ("Cathay Pacific", "https://www.cathaypacific.com"),
    "HX": ("Hong Kong Airlines", "https://www.hongkongairlines.com"),
    "CI": ("China Airlines", "https://www.china-airlines.com"),
    "BR": ("EVA Air", "https://www.evaair.com"),
    "VN": ("Vietnam Airlines", "https://www.vietnamairlines.com"),
    "GA": ("Garuda Indonesia", "https://www.garuda-indonesia.com"),
    "KE": ("Korean Air", "https://www.koreanair.com"),
    "OZ": ("Asiana Airlines", "https://www.asianaairlines.com"),
    "JL": ("Japan Airlines", "https://www.jal.co.jp"),
    "NH": ("ANA", "https://www.ana.co.jp"),
    "CA": ("Air China", "https://www.airchina.com"),
    "MU": ("China Eastern", "https://www.ceair.com"),
    "CZ": ("China Southern", "https://www.csair.com"),
    "KC": ("Air Astana", "https://www.airastana.com"),
    "HY": ("Uzbekistan Airways", "https://www.uzbekistanairways.com"),
    "J2": ("Azerbaijan Airlines", "https://www.azal.az"),
    "A9": ("Georgian Airways", "https://www.georgianairways.com"),
    "SU": ("Aeroflot", "https://www.aeroflot.com"),
    "A3": ("Aegean", "https://en.aegeanair.com"),
    "AZ": ("ITA Airways", "https://www.ita-airways.com"),
    "AF": ("Air France", "https://wwws.airfrance.in"),
    "KL": ("KLM", "https://www.klm.com"),
    "LH": ("Lufthansa", "https://www.lufthansa.com"),
    "LX": ("SWISS", "https://www.swiss.com"),
    "OS": ("Austrian", "https://www.austrian.com"),
    "SN": ("Brussels Airlines", "https://www.brusselsairlines.com"),
    "SK": ("SAS", "https://www.flysas.com"),
    "AY": ("Finnair", "https://www.finnair.com"),
    "LO": ("LOT Polish", "https://www.lot.com"),
    "TP": ("TAP Air Portugal", "https://www.flytap.com"),
    "IB": ("Iberia", "https://www.iberia.com"),
    "BA": ("British Airways", "https://www.britishairways.com"),
    "VS": ("Virgin Atlantic", "https://www.virginatlantic.com"),
    "EI": ("Aer Lingus", "https://www.aerlingus.com"),
    "ET": ("Ethiopian Airlines", "https://www.ethiopianairlines.com"),
    "KQ": ("Kenya Airways", "https://www.kenya-airways.com"),
    "WB": ("RwandAir", "https://www.rwandair.com"),
    "MK": ("Air Mauritius", "https://www.airmauritius.com"),
    "HM": ("Air Seychelles", "https://www.airseychelles.com"),
    "SA": ("South African", "https://www.flysaa.com"),
    "AA": ("American Airlines", "https://www.aa.com"),
    "DL": ("Delta", "https://www.delta.com"),
    "UA": ("United", "https://www.united.com"),
    "AC": ("Air Canada", "https://www.aircanada.com"),
    "QF": ("Qantas", "https://www.qantas.com"),
    "VA": ("Virgin Australia", "https://www.virginaustralia.com"),
    "NZ": ("Air New Zealand", "https://www.airnewzealand.com"),
}

# Low-cost carriers: Amadeus Self-Service does not return most LCC content.
# Demo data mirrors this so expectations match live mode.
LCC_CODES = {"6E", "QP", "SG", "IX", "AK", "D7", "FD", "VJ", "JT", "TR", "PC", "XY", "J9"}

# Carriers Amadeus Self-Service excludes (per their FAQ) — excluded from demo too.
EXCLUDED_CARRIERS = {"AA", "DL", "BA"} | LCC_CODES

SHORT_AIRCRAFT = ["A320neo", "A321neo", "B737-800", "A320", "B737 MAX 8"]
LONG_AIRCRAFT = ["B787-8", "B787-9", "B777-300ER", "A350-900", "A350-1000", "B777-200LR", "A330-300"]


def airline_name(code: str, extra: dict | None = None) -> str:
    if extra and code in extra:
        return extra[code]
    entry = AIRLINES.get(code)
    return entry[0] if entry else code


def airline_site(code: str) -> str | None:
    """Official airline website for book-direct links (None if unknown)."""
    entry = AIRLINES.get(code)
    return entry[1] if entry else None
