# Deployment environment variables

Deploy the three components separately: `frontend/` as a static site, `backend/` as a Java/Docker web service, and `ai-service/` as a Python/Docker web service. Provision an external MySQL 8 database for the Spring Boot backend.

## Frontend static site

Before publishing, edit `frontend/config.js`:

```js
window.CULTIVAI_CONFIG = Object.freeze({
  API_BASE_URL: 'https://YOUR-SPRING-BOOT-URL',
  AI_BASE_URL: 'https://YOUR-AI-SERVICE-URL'
});
```

Do not put a database password, JWT secret, Groq key, or other private key in `config.js`. It is public browser code.

## Spring Boot backend

Build using `backend/Dockerfile` or run `mvn -DskipTests package` in `backend/`.
Set these environment variables in the hosting platform:

- `PORT` — supplied by many hosts; defaults to `8080`.
- `SPRING_DATASOURCE_URL` — `jdbc:mysql://HOST:3306/DATABASE?useSSL=true&allowPublicKeyRetrieval=true&serverTimezone=UTC` (use the exact JDBC URL supplied by your DB host).
- `SPRING_DATASOURCE_USERNAME` — database user.
- `SPRING_DATASOURCE_PASSWORD` — database password.
- `APP_JWT_SECRET` — unique random secret, at least 32 characters; use a different value from local development.
- `APP_CORS_ALLOWED_ORIGINS` — comma-separated exact frontend origins, e.g. `https://your-site.example.com` (no trailing slash).

Flyway runs schema migrations at backend startup. Do not manually create the tables; create an empty database/schema first.

## AI service

Build using `ai-service/Dockerfile`.
Set:

- `PORT` — supplied by the host; defaults to `8000`.
- `APP_ENV=prod`
- `MOCK_CORE=false`
- `CORE_BASE_URL=https://YOUR-SPRING-BOOT-URL` (no trailing slash)
- `CORE_AUTH_MODE=passthrough`
- `CORS_ORIGINS=https://your-site.example.com` (exact frontend origin)
- `AI_SERVICE_API_KEY=` — leave empty when calling from the public browser frontend. Do not expose this secret in frontend code.
- `LLM_PROVIDER=mock`, `STT_PROVIDER=mock`, `TTS_PROVIDER=mock` for no-key operation.
- `MODEL_DIR=./models`

Optional external LLM and voice providers require their own server-side API keys. They are not required for the bundled prediction models.

## Deployment order

1. Provision MySQL 8 and note its JDBC URL, username and password.
2. Deploy the Spring Boot backend and set its database, JWT and frontend CORS environment variables.
3. Deploy the AI service and set `CORE_BASE_URL` to the deployed Spring Boot URL, plus frontend CORS.
4. Edit `frontend/config.js` with both public HTTPS service URLs and deploy the `frontend/` folder as a static site.
5. Verify `/actuator/health` on Spring and `/health` plus `/ready` on AI. Then register a fresh CultivAI account from the deployed frontend.

CORS must contain the exact origin of the deployed frontend. `localhost` is only for local development.
