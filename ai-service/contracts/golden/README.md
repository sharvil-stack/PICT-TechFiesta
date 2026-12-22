# Golden vectors for the Java irrigation engine

Reference FAO-56 daily dual-Kc water balance from **pyfao56** (USDA-ARS, public domain), used only as a test oracle.
Regenerate with `python scripts/make_golden_vectors.py` (needs `pip install pyfao56`).

Scenarios: `sugarcane_drip`, `onion_furrow`, `sugarcane_heavy_rain`. Inputs are synthetic.
Each file lists site, crop and soil parameters, and per day: ET0, rain, irrigation, Kcb, Ke, ETc, ETa (ETc adjusted by Ks),
Ks, TAW, RAW, deep percolation and depletion (Dr). Suggested tolerance: +/-0.5 mm on depletion, +/-0.02 on Ks and Kc.

pyfao56 runs one homogeneous root zone, so the 3-layer engine will differ slightly: compare a single-layer configuration first.
Not field data. Not validated for India.
