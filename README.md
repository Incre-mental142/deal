# DEAL — flight deals from Delhi (DEL + A)

**DEL is Delhi's airport code. Insert an **A** between the E and the L, and DEL becomes **DEAL**. That's the whole idea.**

A self-running radar that hunts air-travel deals from New Delhi every morning, classifies them by discount, plots them on a world map, and serves them on a public web link you can share with anyone (wife, family, friends) — with one-tap WhatsApp forwarding per deal.

- **Booking policy:** airline-direct only. Fares shown are airline *published* fares — what airlines sell on their own websites. Every deal's primary button links to the **airline's official site**; aggregator/OTA-negotiated fares are excluded by design. A Google Flights link on every deal lets you verify the live price first.
- **Usual price (the baseline every deal is measured against):** a rolling 30-day median of fares actually scanned on each sector (sale days excluded), seeded initially from Google-Flights-typical prices in `config/deal_config.json`. After ~8 days of scans the usual price becomes fully self-calibrated from live data.
- **Discount classification:** 🔥 **EPIC** ≥ 35% below usual · ⚡ **GREAT** 25–34% · ✅ **GOOD** 15–24%.

## How it runs (no laptop needed)

```
GitHub Actions (daily ~06:00 IST, free)
   └─ python3 run_scan.py            ← scans sectors via Amadeus (published fares)
        └─ writes docs/deals.json, history.json, scan_log.json, commits them
              └─ GitHub Pages serves docs/ as the website (public link, shareable)
                    └─ anyone opens the link → deals, map, filters, WhatsApp share
```

The daily commit also keeps GitHub's scheduler alive (it disables cron workflows after 60 idle days — the always-changing `scan_log.json` prevents that).

## What's baked in

| Preference | How it's implemented |
|---|---|
| Direct flights first | Direct gets a ranking bonus + "Direct ✈️" chips; 2+ stops never shown |
| London priority | Scanned every day (3 date windows), dedicated "London watch" section |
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
1. Create a free account at [developers.amadeus.com](https://developers.amadeus.com) (self-service, no card).
2. Open **My Self-Service Workspace** → copy the **TEST API Key** and **API Secret**.
3. Repo → **Settings → Secrets and variables → Actions** → *New repository secret*, twice:
   - `AMADEUS_CLIENT_ID` = your API key
   - `AMADEUS_CLIENT_SECRET` = your API secret
4. Repo → **Actions** tab → **Daily deal scan** → **Run workflow** (provider `auto`).

The site badge flips from ◐ **Demo data** to ● **Live data**. From the next morning it runs itself at ~06:00 IST.

> Free quota: check *API usage & quota* in your Amadeus workspace (commonly ~2,000 calls/month for Flight Offers Search). The default budget is 55 searches/day ≈ 1,650/month — comfortably inside. Tune `scan.max_api_calls_per_day` in the config if needed. The test environment serves cached real fares; you can later request production access for real-time fares (same free quota, pay-per-call beyond it).

### 4. Share it
Send the link to your wife / family — the ⚙️ settings gear on the site lets *each person* privately save a quick-share WhatsApp contact (stored only in their own browser, never on the site).

## Daily operation

- **Schedule:** 00:30 UTC = 06:00 IST daily (GitHub may add a few minutes' jitter).
- **Rotation:** London + 9 favourites daily; tier-2 sectors every 3rd day; tier-3 every 6th — keeps quota usage ~48 searches/day.
- **Manual runs:** Actions → *Daily deal scan* → Run workflow (tick **wide** for a full sweep of all ~60 sectors).
- **Resilience:** if a scan fails, the site shows a ⏰ staleness banner (>30h) and the last good data stays. Partial scans (quota hit) are flagged too.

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

- **Coverage:** the fare feed excludes some airlines (British Airways, American, Delta, most low-cost carriers). London direct is still covered via Air India & Virgin Atlantic, plus one-stops on Gulf/Turkish/European carriers. Always cross-check on Google Flights — prices move fast.
- **Visa info** is a snapshot (late 2026, [MEA list](https://www.mea.gov.in/VFFIN.htm)); rules change — the "check ↗" links go to official sources.
- **Prices** are indicative published fares; the radar finds candidates, you verify before booking.

## Troubleshooting

| Symptom | Fix |
|---|---|
| Site shows ◐ Demo data | `AMADEUS_CLIENT_ID` / `AMADEUS_CLIENT_SECRET` secrets missing/typo'd, or workflow ran with provider `demo` |
| ⏰ Stale banner | Check the **Actions** tab for failed runs; the banner points you there |
| 429 / quota errors in logs | Monthly free quota exhausted — wait for reset, lower `max_api_calls_per_day`, or request Amadeus production access |
| Pages 404 | Settings → Pages must point at `main` / `/docs`; first build takes ~1–2 min |
| New destination not on map | Add coordinates to `COORDS` in `docs/app.js` |

## Costs

₹0. GitHub Actions + Pages (public repo) and the Amadeus self-service free quota are all free. Optional: Amadeus production pay-per-call beyond the free quota.

---

*Map data: Natural Earth (public domain). Not a travel agency — always verify fares and visa rules before booking. Built with ❤️ for Ashish & family.*
