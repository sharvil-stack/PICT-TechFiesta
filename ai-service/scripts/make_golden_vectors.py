"""Reference FAO-56 dual-Kc outputs, so the Java engine can be unit-tested against a public-domain oracle.

Needs pyfao56 (pip install -r requirements-optional.txt). It is a TEST ORACLE ONLY: the service never
imports it. Writes contracts/golden/*.json. Inputs are synthetic; nothing here is a measurement.
"""
from __future__ import annotations

import json
import math
import random
import sys
from datetime import date, timedelta
from importlib.metadata import version
from pathlib import Path

try:
    import pandas as pd
    import pyfao56 as fao
except ImportError:
    sys.exit("pyfao56 is not installed. Run: pip install pyfao56==1.4.3 (see requirements-optional.txt)")

OUT = Path(__file__).resolve().parent.parent / "contracts" / "golden"
START = date(2026, 1, 15)
SITE = {"latitudeDeg": 18.52, "elevationM": 560, "windHeightM": 2.0, "wind2mMs": 2.0, "rhMinPct": 45.0}

SCENARIOS = [
    {"name": "sugarcane_drip", "days": 110, "seed": 1,
     "crop": dict(Kcbini=0.40, Kcbmid=1.25, Kcbend=0.75, Kcmini=0.50, Kcmmid=1.30, Kcmend=0.85, Lini=20, Ldev=30,
                  Lmid=40, Lend=20, hini=0.10, hmax=3.0, Zrini=0.30, Zrmax=1.20, pbase=0.65),
     "soil": dict(thetaFC=0.32, thetaWP=0.16, theta0=0.32, Ze=0.10, REW=9.0),
     "fw": 0.4, "efficiency": 90.0, "rain": {}, "irrigation": {d: 45.0 for d in range(10, 110, 7)}},
    {"name": "onion_furrow", "days": 100, "seed": 2,
     "crop": dict(Kcbini=0.15, Kcbmid=0.95, Kcbend=0.75, Kcmini=0.50, Kcmmid=1.05, Kcmend=0.80, Lini=15, Ldev=25,
                  Lmid=40, Lend=20, hini=0.05, hmax=0.40, Zrini=0.15, Zrmax=0.50, pbase=0.30),
     "soil": dict(thetaFC=0.28, thetaWP=0.12, theta0=0.28, Ze=0.10, REW=8.0),
     "fw": 1.0, "efficiency": 75.0, "rain": {}, "irrigation": {d: 18.0 for d in range(6, 100, 7)}},
    {"name": "sugarcane_heavy_rain", "days": 60, "seed": 3,
     "crop": dict(Kcbini=0.40, Kcbmid=1.25, Kcbend=0.75, Kcmini=0.50, Kcmmid=1.30, Kcmend=0.85, Lini=10, Ldev=20,
                  Lmid=20, Lend=10, hini=0.50, hmax=3.0, Zrini=0.80, Zrmax=1.20, pbase=0.65),
     "soil": dict(thetaFC=0.32, thetaWP=0.16, theta0=0.30, Ze=0.10, REW=9.0),
     "fw": 1.0, "efficiency": 100.0, "rain": {15: 85.0, 16: 40.0, 40: 6.0}, "irrigation": {5: 35.0}},
]


def et0_series(days: int, seed: int) -> list[float]:
    rng = random.Random(seed)
    return [round(max(1.0, 4.5 + 1.5 * math.sin(2 * math.pi * (i + 15) / 365) + rng.uniform(-0.4, 0.4)), 2)
            for i in range(days)]


def run(sc: dict) -> dict:
    et0 = et0_series(sc["days"], sc["seed"])
    index = [f"{(START + timedelta(days=i)).year}-{(START + timedelta(days=i)).timetuple().tm_yday:03d}"
             for i in range(sc["days"])]
    wth = fao.Weather()
    wth.z, wth.lat, wth.wndht = SITE["elevationM"], SITE["latitudeDeg"], SITE["windHeightM"]
    wth.rfcrp = "S"
    wth.wdata = pd.DataFrame({
        "Srad": 18.0, "Tmax": 32.0, "Tmin": 18.0, "Vapr": 1.5, "Tdew": 12.0, "RHmax": 80.0,
        "RHmin": SITE["rhMinPct"], "Wndsp": SITE["wind2mMs"], "Rain": [sc["rain"].get(i, 0.0) for i in range(sc["days"])],
        "ETref": et0, "MorP": "M"}, index=index)
    par = fao.Parameters(**sc["crop"], **sc["soil"])
    irr = fao.Irrigation()
    for i, depth in sc["irrigation"].items():
        d = START + timedelta(days=i)
        irr.addevent(d.year, d.timetuple().tm_yday, depth, sc["fw"], sc["efficiency"])
    end = START + timedelta(days=sc["days"] - 1)
    model = fao.Model(f"{START.year}-{START.timetuple().tm_yday:03d}", f"{end.year}-{end.timetuple().tm_yday:03d}",
                      par, wth, irr=irr)
    model.run()
    daily = []
    for i, (_, r) in enumerate(model.odata.iterrows()):
        day = START + timedelta(days=i)
        daily.append({"date": day.isoformat(), "et0Mm": et0[i], "rainMm": sc["rain"].get(i, 0.0),
                      "irrigationGrossMm": sc["irrigation"].get(i, 0.0), "irrigationNetMm": round(float(r["Irrig"]), 3),
                      "kcb": round(float(r["Kcb"]), 4), "ke": round(float(r["Ke"]), 4),
                      "etcMm": round(float(r["ETc"]), 3), "etcAdjMm": round(float(r["ETa"]), 3), "rootDepthM": round(float(r["Zr"]), 3),
                      "ks": round(float(r["Ks"]), 4), "tawMm": round(float(r["TAW"]), 2),
                      "rawMm": round(float(r["RAW"]), 2), "deepPercolationMm": round(float(r["DP"]), 3),
                      "depletionMm": round(float(r["Dr"]), 3)})
    return {"scenario": sc["name"], "oracle": f"pyfao56 {version('pyfao56')} (public domain, USDA-ARS)",
            "note": "Synthetic inputs. Daily dual-Kc water balance; one homogeneous root zone. Test oracle only.",
            "site": SITE, "cropParameters": sc["crop"], "soilParameters": sc["soil"],
            "irrigation": {"fractionWetted": sc["fw"], "applicationEfficiencyPct": sc["efficiency"]},
            "startDate": START.isoformat(), "daily": daily}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for sc in SCENARIOS:
        data = run(sc)
        (OUT / f"{sc['name']}.json").write_text(json.dumps(data, indent=1) + "\n")
        last = data["daily"][-1]
        print(f"{sc['name']}: {len(data['daily'])} days, final Dr={last['depletionMm']} mm, min Ks="
              f"{min(d['ks'] for d in data['daily'])}")


if __name__ == "__main__":
    main()
