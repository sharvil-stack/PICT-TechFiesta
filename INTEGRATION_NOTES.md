# CultivAI integration notes

## UI to service mapping

| CultivAI action | Service endpoint | Purpose |
|---|---|---|
| Sign in / register / sign out | Spring `/api/auth/*` | JWT-backed user session |
| Farm list/create/update | Spring `/api/farms` | Persistent farm metadata |
| Load/add/edit/delete plots | Spring `/api/farms/{farmId}/zones` | Persistent field/zone records |
| Crop/soil dropdowns | Spring `/api/crops`, `/api/soils` | Use catalogue values supported by the backend |
| Sensor health / moisture | Spring `/api/farms/{farmId}/sensors/overview` | Latest readings and sensor connectivity |
| Simulate readings | Spring `/api/farms/{farmId}/zones/{zoneId}/sensors/readings/simulate` | Generates demo sensor readings |
| Irrigation recommendation | Spring `/api/farms/{farmId}/irrigation/calculation` | Server-side agronomic calculation |
| Soil moisture prediction | AI `/v1/ml/soil-moisture/predict` | 24-hour model prediction from historical readings |
| Water demand prediction | AI `/v1/ml/water-demand/predict` | 24-hour model prediction from historical readings/events |
| Pump anomaly | AI `/v1/ml/sensor-anomaly/score` | Model scoring from pump telemetry fields |
| Water allocation what-if | Spring `/api/farms/{farmId}/irrigation/allocation` | Priority-based allocation calculation |
| Weekly report | AI `/v1/reports/weekly` | Report narrative and recommendations |
| Assistant | AI `/v1/chat` | Grounded farm assistant; tool actions follow AI confirmation flow |
| Start/stop irrigation | Spring `/api/farms/{farmId}/control/zones/{zoneId}/irrigation/*` | Simulated actuator path with safety checks |
| Manual/automatic and emergency stop | Spring `/api/farms/{farmId}/control/*` | Control state and safety interlocks |

## Implementation choices

- The uploaded CultivAI standalone HTML is used as the only frontend and is served by Spring Boot. The backend's supplied React/Vite frontend is not included.
- `app-integration.js` is the API adapter. It stores the JWT in browser local storage and sends it to Spring and the AI service. The AI service forwards the same bearer token to Spring in passthrough mode.
- Crop labels are resolved against the Spring catalogue. All crops seeded by migrations V5 and V11 are included in the dropdown and mapped to a compatible visual style in the existing map.
- Soil codes from Spring are translated into the existing UI names. Acre values are converted to square metres for persistence.
- The HTML's original local-only soil/water estimate is replaced by Spring's server-side calculation when a backend calculation is available. The AI predictions are separately requested from the FastAPI model endpoints.
- Pump telemetry in the current dashboard is entered/generated in the UI and sent to the anomaly model. Do not treat it as an actual sensor stream.

## Known data requirements and limitations

- Soil moisture and water-demand prediction endpoints use historical sensor readings and irrigation-event data. Newly created plots may not have enough data until the simulator or a real sensor has populated history.
- The pump model was trained on the public SKAB laboratory pump dataset. It is not validated on field pumps.
- The actuator gateway is simulated. This package is not wired to physical pump/valve hardware.
- AI chat uses the configured language model provider. The default config uses `mock` to allow local setup without credentials; set a real provider key in `ai-service/.env` to enable provider-backed free-form chat.
