# UniGuru — Nginx CI Validation Docker 409 Fix Report

## 1. Root Cause

In GitHub Actions Run #42 (`Deploy to production VM`), `.github/workflows/uniguru-production.yml` ran:

```bash
docker exec uniguru-nginx nginx -t
```

immediately after:

```bash
docker compose \
  --env-file .env.production \
  -f docker-compose.production.yml \
  -f docker-compose.cpu-inference.yml \
  --profile cpu-inference \
  up -d --force-recreate --no-deps uniguru-api uniguru-bridge uniguru-frontend uniguru-nginx
```

That failed with:

```text
Validating Nginx configuration...
unable to upgrade to tcp, received 409
Error: Process completed with exit code 1.
```

Why this happened:
- `docker exec` (and `docker compose exec`) opens a `/exec/{id}/start` stream upgrade (`Upgrade: tcp`) against the Docker Engine API.
- Docker Engine returns HTTP **409 Conflict** (`unable to upgrade to tcp, received 409`) when the target container (`uniguru-nginx`) is not in a `running` state (for example, if it is still starting/restarting or exited immediately after `Container uniguru-nginx Started`).
- Because the workflow ran bare `docker exec uniguru-nginx nginx -t` under `set -euo pipefail`, it:
  1. Did not wait briefly for `uniguru-nginx` to settle into `Running=true` after `up -d --force-recreate --no-deps`.
  2. Did not use non-interactive `docker compose ... exec -T uniguru-nginx nginx -t`.
  3. Aborted immediately without capturing the exit code, container `.State`, `docker compose ps`, or `docker logs uniguru-nginx`.

Note on other `docker exec` calls in `.github/workflows/uniguru-production.yml`:
- Lines 637, 656, and 700 (now shifted after edits) run `docker exec uniguru-api python -c "..."` without `-i`/`-t` and only after `API_HEALTH` is confirmed `healthy`.
- Both Nginx validation sites (`deploy` and `rollback` jobs) used `docker exec uniguru-nginx nginx -t` and were updated.

## 2. Fix Implemented

Updated [`.github/workflows/uniguru-production.yml`](.github/workflows/uniguru-production.yml) in both the `deploy` job and the `rollback` job:

1. **Wait briefly for `Running=true`**: Polls `docker inspect --format='{{.State.Running}}' uniguru-nginx` up to 5 times (2s interval) after `up -d --force-recreate --no-deps`.
2. **Non-interactive Compose exec**: Runs:
   ```bash
   docker compose \
     --env-file .env.production \
     -f docker-compose.production.yml \
     -f docker-compose.cpu-inference.yml \
     --profile cpu-inference \
     exec -T uniguru-nginx nginx -t
   ```
   using the exact Compose service name (`uniguru-nginx`), `--env-file .env.production`, Compose files, and `--profile cpu-inference`, with `-T` to disable TTY allocation.
3. **Failure diagnostics without leaking secrets**:
   - Captures stdout/stderr (`NGINX_OUTPUT`) and the actual exit code (`NGINX_EXIT`) before re-enabling `set -e`.
   - Prints `NGINX_OUTPUT`.
   - On non-zero exit, emits `::error::...` with the exit code, prints `uniguru-nginx` `.State` fields (`Status`, `Running`, `Restarting`, `ExitCode`, `Error`), prints `docker compose ... ps uniguru-nginx`, prints `docker logs --tail=100 uniguru-nginx`, and exits with `NGINX_EXIT`.
   - Does not print `.env.production` or `.Config.Env`.

No Nginx configuration files, model settings, inference architecture, or resource limits were modified.

## 3. Verification

1. **YAML syntax validation**:
   ```powershell
   python -c "import yaml; yaml.safe_load(open('bhiv-uniguru/.github/workflows/uniguru-production.yml', encoding='utf-8')); yaml.safe_load(open('bhiv-uniguru/docker-compose.production.template.yml', encoding='utf-8')); yaml.safe_load(open('bhiv-uniguru/docker-compose.cpu-inference.yml', encoding='utf-8')); print('YAML OK')"
   ```
   Result: `YAML OK` (exit code `0`).

2. **Production Compose configuration validation** (with `.env.example` and dummy `INFERENCE_GATEWAY_API_KEY`):
   ```powershell
   $env:INFERENCE_GATEWAY_API_KEY="dummy-ci-key"
   docker-compose --env-file .env.example -f docker-compose.production.template.yml -f docker-compose.cpu-inference.yml --profile cpu-inference config -q
   ```
   Result: `COMPOSE_EXIT=0`.

3. **Workflow & provisioning test suite**:
   ```powershell
   pytest tests/test_cpu_inference_prep.py tests/test_provision_vm_model.py -q
   ```
   Result: `16 passed in 1.63s` (exit code `0`).

4. **Git diff inspection**:
   `git diff .github/workflows/uniguru-production.yml` confirmed only the `deploy` and `rollback` Nginx validation blocks were modified.

## 4. Changed Files

- `.github/workflows/uniguru-production.yml` (modified)
- `UNIGURU_NGINX_CI_VALIDATION_FIX_REPORT.md` (created)

## 5. Remaining Limitations

- Local verification cannot execute live `docker compose exec -T uniguru-nginx nginx -t` against the production VM's runtime `docker-compose.production.yml` or VM-resident TLS/Nginx files.
- If `uniguru-nginx` itself is crashing on startup on the VM (for example due to a missing certificate file or upstream config issue in the VM's environment), the next workflow run will still fail `nginx -t` as intended, but will now print the exact container state and last 100 lines of `uniguru-nginx` logs so the underlying Nginx error is immediately visible.
