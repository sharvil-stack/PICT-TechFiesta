# Modules 5-11: endpoint reference

All endpoints need `Authorization: Bearer <jwt>` and only work on farms owned by that user.
All physical control is **simulated** (`ActuatorGateway` is the single hardware seam).

| Module | Endpoints (base `/api/farms/{farmId}` unless noted) |
|---|---|
| 5 Sensors | `POST/GET zones/{z}/sensors` · `POST zones/{z}/sensors/readings` · `GET .../readings/latest` · `GET .../readings?from&to&limit` · `POST .../readings/simulate` · `GET sensors/overview` |
| 6 Weather | `POST weather` · `GET weather/latest` · `GET weather?from&to` · `PUT/GET weather/forecast` · `POST weather/simulate` |
| 7 Calculation | `GET irrigation/calculation` · `GET irrigation/calculation/zones/{z}` · legacy `GET /api/irrigation/recommendations/{farmId}` (now real, authenticated) |
| 8 Allocation | `GET irrigation/allocation?availableLitres=` |
| 9 Control | `GET control/state` · `PUT control/mode` · `POST control/emergency-stop` (+`/reset`) · `PUT/GET control/pumps` · `PUT/GET control/valves` · `POST control/pumps/{id}/command` · `POST control/valves/{id}/command` · `PUT control/pumps/{id}/controller` · `POST control/zones/{z}/irrigation/start` · `.../stop` · `GET control/events/active` |
| Recommendations | `GET/POST irrigation/recommendations` · `POST irrigation/recommendations/{id}/approve` (or `/reject`) |
| 10 History | `GET irrigation/events?zoneId&from&to` · `GET analytics/water/daily?days=` · `/weekly?weeks=` · `/monthly?months=` · `/zones?from&to` |
| 11 Schedules | `POST/GET/PUT/DELETE schedules` |
| 11 Notifications | `GET /api/notifications?status&severity` · `GET /api/notifications/unread-count` · `POST /api/notifications/{id}/read` · `/acknowledge` · `/read-all` |
| 11 Weekly reports | `GET /api/reports/weekly/pending` (Python polls) · `GET reports/weekly[/latest\|/{id}]` · `POST reports/weekly/generate` · `PUT reports/weekly/{id}/narrative` (Python writes back) |

## Safety rules (all enforced in `IrrigationControlService`)
- Max volume = min(pump max volume, flow x max duration); manual over-limit is rejected, system runs are clamped.
- Ownership check on every command; emergency stop blocks everything until reset (reset returns mode to MANUAL).
- Duplicate start (same zone, or pump already in use) -> 409. Controllers must be ONLINE.
- No fresh sensor reading -> autonomous/recommended/scheduled starts refused; only a farmer's `manualOverride=true` can bypass the soil/sensor check (never the limits).
- Watchdog tick (`app.control.tick-ms`) completes runs, enforces max duration, aborts on controller loss, and switches off stray pumps.
- Recommendations (engine or AI) are only data; execution always goes through the same start path.

## Demo flow
1. Register a farm + zone (modules 2-3), then `PUT control/pumps` and `PUT control/valves` with the ids used on the zone.
2. `POST weather/simulate`, `POST zones/{z}/sensors/readings/simulate`.
3. `GET irrigation/calculation`, then `POST control/zones/{z}/irrigation/start`.
4. Set `app.control.simulation-speed: 60` to see a run finish in seconds.

Migrations: V6-V10. Config keys: see `application.yml` under `app:`.
