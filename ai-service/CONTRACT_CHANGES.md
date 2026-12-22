# If your teammate's API differs
1. Change paths in `app/core/endpoints.py` (one file).
2. Change field names in `app/core/schemas.py` (`extra="allow"`, so extra fields are fine; renamed/missing required ones show up as `CORE_BAD_RESPONSE` naming the field).
3. If shapes differ a lot, adapt the thin methods in `app/core/client.py` (one per endpoint) so they return the v0 shape; nothing else reads raw core JSON.
4. Keep these unit-bearing keys (the grounding check learns units from them): `...M3`, `...VolumeL`/`...24hL`, `...Minutes`, `...Mm`, `...Pct`/`...Percent`.
5. Run `python scripts/export_contract.py` only if you change the mock; run `pytest` and `python evals/run_evals.py`. Share `contracts/openapi.yaml` and `contracts/fixtures/` as the spec for him.
Error bodies expected on 409/422: `{code, message, reasonCodes[]}`; reason codes are mapped to farmer text in `app/i18n/reasons.yaml`.
