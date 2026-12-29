#!/usr/bin/env python3
"""DEL Deal Radar — CLI entry point.

Usage:
  python3 run_scan.py                       # auto provider (amadeus if keys set, else demo)
  python3 run_scan.py --wide                # scan every destination today
  python3 run_scan.py --only LON,DXB        # scan specific destinations
  python3 run_scan.py --nearby              # include all nearby airports this run
  python3 run_scan.py --provider demo       # force demo data
  python3 run_scan.py --max-calls 30        # override daily API budget
  python3 run_scan.py --dry-run             # print only, write nothing

Credentials come from AMADEUS_CLIENT_ID / AMADEUS_CLIENT_SECRET env vars
(or a local .env file). AMADEUS_ENV=test|production selects the Amadeus host.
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
    parser = argparse.ArgumentParser(description="DEL Deal Radar scanner")
    parser.add_argument("--provider", choices=["auto", "amadeus", "demo"], default="auto")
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

    load_dotenv()
    sys.path.insert(0, str(ROOT))

    from scanner.scan import print_summary, record_failure, run_scan

    client_id = os.environ.get("AMADEUS_CLIENT_ID", "").strip()
    client_secret = os.environ.get("AMADEUS_CLIENT_SECRET", "").strip()
    env = (os.environ.get("AMADEUS_ENV") or "test").strip()
    if env not in ("test", "production"):
        env = "test"

    provider = args.provider
    if provider == "auto":
        provider = "amadeus" if (client_id and client_secret) else "demo"
    if provider == "amadeus" and not (client_id and client_secret):
        print("AMADEUS_CLIENT_ID / AMADEUS_CLIENT_SECRET not set — falling back to demo data.")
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
