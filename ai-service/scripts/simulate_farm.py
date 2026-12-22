"""Seeded synthetic weather + soil-moisture stream with fault injection.

  python scripts/simulate_farm.py --days 3 --csv out.csv                 # write a CSV only
  python scripts/simulate_farm.py --days 2 --post http://localhost:8080 --warp 3600   # post to the core

Faults (--fault kind:zone:startHour:hours): flatline | spike | drift | dropout. Output rows follow the
core readings contract (soilMoisturePct, airTempC, ...) plus a `fault` ground-truth column in the CSV.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.simulation import ZONES, generate  # noqa: E402


def post(base: str, rows: list[dict], warp: float) -> None:
    per_hour_sleep = 3600 / warp if warp else 0
    for zone in ZONES:
        zone_rows = [{k: v for k, v in r.items() if k not in ("zoneId", "fault")} for r in rows if r["zoneId"] == zone]
        for i in range(0, len(zone_rows), 6):  # one simulated hour per request
            body = json.dumps({"zoneId": zone, "readings": zone_rows[i:i + 6]}).encode()
            req = urllib.request.Request(f"{base}/api/sensors/readings", body, {"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5).read()
            time.sleep(per_hour_sleep / len(ZONES))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--days", type=int, default=2)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--fault", action="append", default=[], help="kind:zone:startHour:hours, repeatable")
    p.add_argument("--csv", help="write rows to this CSV file")
    p.add_argument("--post", help="core base URL, e.g. http://localhost:8080")
    p.add_argument("--warp", type=float, default=0, help="simulated seconds per real second when posting (0 = fast)")
    a = p.parse_args()
    rows = generate(a.days, a.seed, a.fault or ["flatline:2:30:14", "spike:1:20:4", "drift:3:10:20", "dropout:1:36:6"])
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        print(f"wrote {len(rows)} rows to {a.csv}")
    if a.post:
        post(a.post, rows, a.warp)
        print(f"posted {len(rows)} readings to {a.post}")
    if not a.csv and not a.post:
        print(json.dumps(rows[:3], indent=1))


if __name__ == "__main__":
    main()
