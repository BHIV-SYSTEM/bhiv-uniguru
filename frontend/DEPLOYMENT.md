# UniGuru frontend deployment

## Configured production targets

- Frontend API base URL: `https://complete-uniguru.onrender.com` (`VITE_API_BASE_URL` in `.env.production`).
- Frontend origin configured for backend CORS: `https://uni-guru.vercel.app` (`UNIGURU_CORS_ORIGINS`).
- Render API service name in `render.yaml`: `complete-uniguru`.

These are repository configuration values. They do not establish that either deployment is currently live; complete the live browser verification before acceptance.

## Required deployment configuration

Set `UNIGURU_API_TOKEN` and `UNIGURU_API_TOKENS` in the deployment secret store. Configure the production frontend origin in `UNIGURU_CORS_ORIGINS`. User authentication is managed natively via durable SQLite storage (defaulting to `/var/lib/uniguru/users.sqlite3`), eliminating any external authentication provider dependency.

Chat storage uses `UNIGURU_CHAT_DB_PATH` under `/var/lib/uniguru`; the deployment must mount persistent storage at that path. Do not place secrets in committed environment files.

The Render Blueprint declares a Starter web service because Render persistent disks require a paid service. A disk-attached service runs as a single instance; confirm the applicable Render price and scaling constraints before applying the Blueprint. This repository change does not deploy or provision a paid resource.

The production Docker image starts `backend/main.py`, which mounts the runtime API under `/v2`. Do not replace this with a direct `uvicorn service.api:app` command unless the runtime mount is also preserved. Docker Compose requires `UNIGURU_LLM_URL` from the operator's ignored root `.env` file or shell environment; Render requests the same endpoint as externally supplied configuration. The tracked production env template contains no loopback LLM or bridge endpoints.
The Docker build context excludes `.env*` files; supply production values through Render or the deployment environment, not image layers. Compose's API health check uses Python's standard library rather than assuming `curl` is installed in the app image.

MDU validation is an optional ecosystem integration, not a startup dependency for the normal UniGuru API. Render explicitly sets `MDU_ENABLED=false`; when disabled, the runtime produces local schema/provenance validation and skips authenticated MDU requests. To enable live MDU validation, first obtain provider confirmation that the historical credential has been revoked, then supply a replacement `MDU_API_KEY` through the deployment secret store and set `MDU_ENABLED=true`.

## Environment modes

- **Local development:** Start the API and frontend with `backend/.env.example` and local service URLs. Development CORS origins are localhost only.
- **Local demo:** Use demo authentication only when explicitly enabled for a non-production, non-Render environment. Never copy demo credentials into production.
- **Test:** Tests use isolated fixtures/mocks and do not establish production authentication, external service access, or deployment readiness.
- **Production:** Set `UNIGURU_ENVIRONMENT=production`, keep demo authentication disabled, configure real API auth values in the secret store, use the production CORS origin, and mount durable data storage at `/var/lib/uniguru` (used for both `chats.sqlite3` and `users.sqlite3`). The current API renders a local internal demo LLM fallback unless an actual production LLM endpoint is configured; readiness reports this fallback as available, so `/ready` alone does not prove a live model dependency.

## Local development

Use `backend/.env.example` as a template. Local demo authentication is disabled by default; it can only be enabled explicitly with `UNIGURU_DEMO_AUTH_ENABLED=true` outside production. The normal local frontend API default remains `http://127.0.0.1:8000`.

The Sanskrit decoder uses the same API service, mounted under `/v2`: runtime health is `GET /v2/health` and decoding is `POST /v2/runtime/sanskrit/decode`. Set `VITE_SANSKRIT_API_URL` to override the decoder API base; otherwise the frontend uses `VITE_API_BASE_URL` (or `VITE_API_URL`) before falling back to the local Vite `/v2` proxy.

For the HTTPS Vercel frontend, the configured API base must itself be an HTTPS origin serving these routes, and `UNIGURU_CORS_ORIGINS` must include `https://uni-guru.vercel.app`. A plain-HTTP API origin is blocked by browsers as mixed content.

## Verification

After deployment, verify the UI URL, authentication, a chat query, browser CORS preflight/API response, durable history after service restart, and user-to-user access denial. Store timestamped results with the deployed commit and version in the Buyer Evidence Pack.
