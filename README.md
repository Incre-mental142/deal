# DEAL — flight deals from Delhi (DEL + A)

**DEL is Delhi's airport code. Insert an **A** between the E and the L, and DEL becomes **DEAL**. That's the whole idea.**

A self-running radar that hunts air-travel deals from New Delhi every morning, classifies them by discount, plots them on a world map, and serves them on a public web link you can share with anyone (wife, family, friends) — with one-tap WhatsApp forwarding per deal.

- **Booking policy:** airline-direct only. Every deal's primary button links to the **airline's official site**; a Google Flights link on every deal lets you verify the live price first. Fares are cached market prices (up to ~48h old).
- **Usual price (the baseline every deal is measured against):** a rolling 30-day median of fares actually scanned on each sector (sale days excluded), seeded initially from Google-Flights-typical prices in `config/deal_config.json`. After ~8 days of scans the usual price becomes fully self-calibrated from live data.
- **Discount classification:** 🔥 **EPIC** ≥ 35% below usual · ⚡ **GREAT** 25–34% · ✅ **GOOD** 15–24%.

## How it runs (no laptop needed)

```
GitHub Actions (daily ~06:00 IST, free)
   └─ python3 run_scan.py            ← sweeps market fares via Travelpayouts (Aviasales)
        └─ writes docs/deals.json, history.json, scan_log.json, commits them
              └─ GitHub Pages serves docs/ as the website (public link, shareable)
                    └─ anyone opens the link → deals, map, filters, WhatsApp share
```

The daily commit also keeps GitHub's scheduler alive (it disables cron workflows after 60 idle days — the always-changing `scan_log.json` prevents that).

## What's baked in

| Preference | How it's implemented |
|---|---|
| Direct flights first | Direct gets a ranking bonus + "Direct ✈️" chips; 2+ stops never shown |
| Domestic vs international | **Scope switch** at the top of the site (All / 🇮🇳 Domestic / 🌍 International) — the map, cards, KPIs and table all respect it. ~19 domestic sectors watched: Goa, Mumbai, Bengaluru, Chennai, Kolkata, Hyderabad, Kochi, Pune, Ahmedabad, Jaipur, Udaipur, Varanasi, Dehradun, Amritsar, Srinagar, Leh, Guwahati, Bagdogra, Port Blair |
| London priority | Daily dedicated fare checks (3 date windows) — London sits among the international deals, no special call-out |
| Visa-easy destinations | visa-free / visa-on-arrival / eTA destinations get a ranking bonus + dedicated section + map emphasis |
| Nearby airports (optional) | Ground transfer cost for two (train/car) is added to the fare before judging a deal. Ships **disabled**; flip `"enabled": true` in the config |
| Trip profile | Round-trip economy, per-person price (×2 for two shown), departures 1–3 months out, 4–8 nights short-haul / 7–11 long-haul |
| Share with others | Public web link; no accounts, no personal data in the repo |

## One-time setup (~15 minutes)

### 1. Push this project to GitHub
Create a **public** repo (free GitHub Pages needs public) — suggested name: `deal`. Then:

```bash
cd "Air Travel Bot"
git remote add origin https://github.com/Incre-mental142/deal.git
git branch -M main
git push -u origin main
```

### 2. Turn on the website
Repo → **Settings → Pages** → Source: *Deploy from branch* → Branch: `main` / folder `/docs` → Save.
Site goes live at `https://incre-mental142.github.io/deal/` in a minute or two.

### 3. Switch from demo data to live airline prices
> Amadeus closed its free Self-Service developer program on 17 July 2026 (Enterprise access is now a paid sales process), so the radar uses the **Travelpayouts (Aviasales) Travel Data API** — free, self-serve, and it includes low-cost carriers (IndiGo, AirAsia…) that GDS feeds never carried.

1. Create a free account at [travelpayouts.com](https://www.travelpayouts.com) (Get Started → email + password → confirm email).
2. Dashboard → **Profile → API token** → copy the token (32-character key).
3. Repo → **Settings → Secrets and variables → Actions** → *New repository secret*:
   - `TRAVELPAYOUTS_TOKEN` = your token
4. Repo → **Actions** tab → **Daily deal scan** → **Run workflow** (provider `auto`).

The site badge flips from ◐ **Demo data** to ● **Live data**. From the next morning it runs itself at ~06:00 IST.

> The data API is free with the token; the scanner makes ~13 gentle calls a day (spaced out — the API dislikes bursts). Prices are USD market fares converted to INR at the daily rate (fallback rate in config). Fares come from a search cache (up to ~48h old) — that's why every deal carries a Google Flights "verify live" link.

### 4. Share it
Send the link to your wife / family — the ⚙️ settings gear on the site lets *each person* privately save a quick-share WhatsApp contact (stored only in their own browser, never on the site).

## Daily operation

- **Schedule:** 00:30 UTC = 06:00 IST daily (GitHub may add a few minutes' jitter).
- **Sweep:** Travelpayouts mode covers every watched sector daily in one bulk sweep (~13 spaced API calls — London gets its own dedicated call). Tier rotation only applies to legacy per-sector providers.
- **Manual runs:** Actions → *Daily deal scan* → Run workflow (`--wide` full sweep for per-sector providers; `--only LON,DXB` for deep-dives via `run_scan.py`).
- **Resilience:** three merged cache sources (bulk v3 + destination-specific + classic cheap/direct) so a briefly-empty cache never blanks the radar. If a scan fails, the site shows a ⏰ staleness banner (>30h) and the last good data stays. Partial scans are flagged too.

## Configuration — `config/deal_config.json`

Everything you'd want to change lives in one file:

- **`destinations`** — the watchlist. Each entry:
  - `key` (short id), `iata` (city code like `LON`), `city`, `country`, `flag`, `region`
  - `tier` — 0 = daily priority (London), 1 = daily, 2 = every 3rd day, 3 = every 6th
  - `baseline_inr` — seed "usual price" (Google-Flights-typical round-trip per person) until 8+ days of history build up
  - `hours_direct`, `direct_carriers` — used by demo data / realism
  - `visa` — `status` (`visa_free` / `voa` / `eta` / `evisa` / `visa_required`), `note`, `check` (verify link)
  - ⚠️ adding a destination? Also add its `[lon, lat]` to `COORDS` in `docs/app.js` so it appears on the map.
- **`nearby_airports`** — set `"enabled": true` to scan from Amritsar/Chandigarh/Jaipur/Lucknow/Dehradun; edit `ground_cost_pp_inr` (per-person round-trip share of train/car for two) and `transit_note`. Deals from these airports are only flagged if the **fare + ground cost** still beats the usual price — the math is shown on the card.
- **`scoring`** — discount bands (`tier_epic`, `tier_great`, `min_raw_savings_pct`), ranking bonuses (visa-easy, London, direct), max deals per destination.
- **`scan`** — horizon days, date windows, daily API budget, layover limits, nights by region.
- **`history`** — usual-price calibration window.

After editing, run `python3 run_scan.py --only LON,DXB` to sanity-check, or trigger the workflow.

## Local development

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 run_scan.py                 # demo scan (or live if ~/.env has keys)
python3 -m http.server 8901 --directory docs   # then open http://localhost:8901
```

A `.env` file (git-ignored) with `AMADEUS_CLIENT_ID` / `AMADEUS_CLIENT_SECRET` enables local live scans. Useful flags: `--wide`, `--only LON,DXB`, `--nearby`, `--max-calls 20`, `--dry-run`, `--provider demo|amadeus`.

Brand assets (og card / favicon PNGs) regenerate with `python3 scripts/make_brand_pngs.py`.

## Honesty notes

- **Airlines scanned:** the site's *Airline coverage* section lists the exact carriers that appeared in each day's scan, with per-airline fare counts — most airlines serving Delhi, including low-cost carriers (IndiGo, VietJet, flydubai, AirAsia…).
- **Airlines not scanned:** small regional Indian carriers (FlyBig, TruJet, IndiaOne Air), charters, and any airline + date combination that nobody searched via metasearch in the last ~48h. Nothing is deliberately excluded — coverage is whatever the market cache holds that day.
- **Visa info** is a snapshot (late 2026, [MEA list](https://www.mea.gov.in/VFFIN.htm)); rules change — the "check ↗" links go to official sources.
- **Prices** are cached market fares converted from USD at the daily FX rate — the radar finds candidates, you verify before booking.
- **Amadeus note:** the free self-service program the radar originally targeted was decommissioned 17 Jul 2026; the Amadeus provider remains in the code for anyone holding Enterprise credentials.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Site shows ◐ Demo data | `TRAVELPAYOUTS_TOKEN` secret missing/typo'd, or workflow ran with provider `demo` |
| ⏰ Stale banner | Check the **Actions** tab for failed runs; the banner points you there |
| Live scan returns 0 offers | The Aviasales cache can be briefly empty for DEL — the scanner retries and merges three sources; check again after the next run, and verify the token at Profile → API token |
| auth failed (401/403) in logs | Token wrong or regenerated — update the `TRAVELPAYOUTS_TOKEN` secret |
| Pages 404 | Settings → Pages must point at `main` / `/docs`; first build takes ~1–2 min |
| New destination not on map | Add coordinates to `COORDS` in `docs/app.js` |

## Costs

₹0. GitHub Actions + Pages (public repo) and the Amadeus self-service free quota are all free. Optional: Amadeus production pay-per-call beyond the free quota.

---

*Map data: Natural Earth (public domain). Not a travel agency — always verify fares and visa rules before booking. Built with ❤️ for Ashish & family.*
