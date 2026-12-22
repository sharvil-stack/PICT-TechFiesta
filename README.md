# CultivAI — full, separated project

This package contains the complete CultivAI project, organized for separate deployment:

- `frontend/` — standalone static website, two map views (Satellite and Moisture), and the animated intro screen.
- `backend/` — Spring Boot REST API, MySQL persistence, Flyway migrations, authentication, farm/plot management, irrigation allocation/control, and health endpoints.
- `ai-service/` — FastAPI service, bundled soil-moisture, water-demand and pump-anomaly models, assistant/report endpoints.

The frontend is intentionally not nested inside the backend. Deploy the three components independently. The frontend calls Spring Boot using `frontend/config.js` and calls AI using the same config. Spring and AI CORS settings are environment-configurable.

## Local Windows setup (one time)

Requirements: Java 17+, MySQL 8+, Python 3.12, and internet access for the first Python dependency install.

1. Start the MySQL80 Windows service.
2. Create the empty database once using `CREATE_DATABASE.sql` (database name `smart1`).
3. Run `setup-local.cmd` once. It creates the AI virtual environment, installs `ai-service/requirements.txt`, and creates `.env` only if missing.

The local DB configuration is in `backend/src/main/resources/application-local.yml`; the AI local configuration is in `ai-service/.env`. They are ignored by Git. They are included in this local convenience ZIP; do not commit them or reuse their local password/JWT secret in production.

## Local launch (every time)

Double-click `start-local.cmd`. It opens separate terminals for Spring Boot, AI service, and the frontend static server, then opens `http://localhost:5173/`.

Keep those three terminals open while using CultivAI. No repeated extraction or `pip install` is needed unless `requirements.txt` changes.

## Separate deployment

Read `DEPLOYMENT_ENVIRONMENT.md`. Deploy `frontend/`, `backend/`, and `ai-service/` separately. Set the deployment platform's database URL/password/JWT secret/CORS origins; update `frontend/config.js` with the two public HTTPS service URLs. An external MySQL 8 database is required for production.

## Health and API docs (local)

- Frontend: `http://localhost:5173/`
- Spring Boot health: `http://localhost:8080/actuator/health`
- Spring Boot Swagger: `http://localhost:8080/swagger-ui.html`
- AI health: `http://localhost:8000/health`
- AI readiness: `http://localhost:8000/ready`
- AI docs: `http://localhost:8000/docs`

## Important boundaries

- Irrigation actuation is simulated by the Spring Boot project; it does not drive a physical pump or valve.
- Pump anomaly scoring is advisory and uses the included model/testbed data; validate it before any operational use.
- Newly created plots may need sensor history before soil-moisture and water-demand predictions are available.
- The LLM/STT/TTS defaults are `mock`; bundled ML inference does not require a provider API key.
