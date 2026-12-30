#!/usr/bin/env python3
"""DEAL — daily flight deals radar from Delhi (DEL + A).

Usage:
  python3 run_scan.py                       # auto provider (travelpayouts → amadeus → demo)
  python3 run_scan.py --wide                # (non-bulk providers) scan every destination
  python3 run_scan.py --only LON,DXB        # deep-dive specific destinations
  python3 run_scan.py --nearby              # include all nearby airports this run
  python3 run_scan.py --provider demo       # force demo data
  python3 run_scan.py --max-calls 30        # override daily API-call budget
  python3 run_scan.py --dry-run             # print results, write nothing

Credentials come from env vars (or a local .env file, git-ignored):
  TRAVELPAYOUTS_TOKEN   — Travelpayouts (Aviasales) data API token  [primary]
  AMADEUS_CLIENT_ID/SECRET — Amadeus (enterprise credentials only;
                          the free self-service program closed Jul 2026)
  AMADEUS_ENV           — test | production
"""

import argparse
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent


def load_dotenv() -> None:
    env_path = ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def main() -> int:
    parser = argparse.ArgumentParser(description="DEAL — flight deals radar from Delhi")
    parser.add_argument("--provider",
                        choices=["auto", "travelpayouts", "amadeus", "demo", ""],
                        default="auto")
    parser.add_argument("--wide", action="store_true",
                        help="scan all destinations (ignore tier rotation)")
    parser.add_argument("--only", default="",
                        help="comma-separated destination keys, e.g. LON,DXB")
    parser.add_argument("--nearby", action="store_true",
                        help="include all nearby airports this run (even disabled ones)")
    parser.add_argument("--max-calls", type=int, default=None,
                        help="override the daily API-call budget")
    parser.add_argument("--dry-run", action="store_true",
                        help="print results without writing files")
    args = parser.parse_args()
    if not args.provider:
        args.provider = "auto"  # tolerate an explicitly-empty --provider ""

    load_dotenv()
    sys.path.insert(0, str(ROOT))

    from scanner.scan import print_summary, record_failure, run_scan

    tp_token = os.environ.get("TRAVELPAYOUTS_TOKEN", "").strip()
    client_id = os.environ.get("AMADEUS_CLIENT_ID", "").strip()
    client_secret = os.environ.get("AMADEUS_CLIENT_SECRET", "").strip()
    env = (os.environ.get("AMADEUS_ENV") or "test").strip()
    if env not in ("test", "production"):
        env = "test"

    provider = args.provider
    if provider == "auto":
        if tp_token:
            provider = "travelpayouts"
        elif client_id and client_secret:
            provider = "amadeus"
        else:
            provider = "demo"
    if provider == "travelpayouts" and not tp_token:
        print("TRAVELPAYOUTS_TOKEN not set — falling back to demo data.")
        provider = "demo"
    if provider == "amadeus" and not (client_id and client_secret):
        print("AMADEUS_CLIENT_ID / AMADEUS_CLIENT_SECRET not set — "
              "falling back to demo data.")
        provider = "demo"

    only = {k.strip().upper() for k in args.only.split(",") if k.strip()} or None

    try:
        result = run_scan(
            provider_name=provider,
            wide=args.wide,
            only=only,
            include_nearby=args.nearby,
            max_calls=args.max_calls,
            dry_run=args.dry_run,
            client_id=client_id or None,
            client_secret=client_secret or None,
            tp_token=tp_token or None,
            env=env,
        )
        print_summary(result)
        return 0
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    except Exception as e:  # noqa: BLE001 — log & keep exit 0 so the scheduled
        # workflow still commits scan_log.json (site then shows a staleness note)
        print(f"SCAN FAILED: {type(e).__name__}: {e}", file=sys.stderr)
        try:
            record_failure(f"{type(e).__name__}: {e}")
        except Exception:
            pass
        return 0


if __name__ == "__main__":
    sys.exit(main())
