# Activation Service Backend

FastAPI + SQLAlchemy Async service for one-machine-one-code device authorization.
The database is **MySQL 8.4**, accessed through `aiomysql`. See the
[project README](../README.md) for full setup, client integration and tests.

## MySQL

Create the databases and development user with the project's SQL script, or start
the root-level Docker Compose stack (its init script creates the same databases,
including the test database, on the first volume creation):

```powershell
Get-Content .\scripts\init_mysql.sql -Raw | mysql -u root -p
```

Default development connection:

```text
mysql+aiomysql://activation_app:activation_app_password@127.0.0.1:3306/activation_service?charset=utf8mb4
```

Inside Compose the host is `mysql` instead of `127.0.0.1`; `APP_DATABASE_URL` is
derived there from `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_DATABASE`, so those
credentials only need to be changed in one place.

## Configuration

All settings are environment variables with the `APP_` prefix (see
`.env.example`). `APP_*` values are read from the process environment and from
`backend/.env`; the process environment wins.

| Variable | Default | Notes |
| --- | --- | --- |
| `APP_ENVIRONMENT` | `development` | `development` / `test` / `production`. `production` refuses to boot with any default secret. |
| `APP_API_PREFIX` | `/api/v1` | Route prefix. Changing it also requires matching Nginx and frontend config. |
| `APP_DATABASE_URL` | local MySQL URL | Must use the `mysql` driver (`mysql+aiomysql://…`); anything else fails fast at startup. |
| `APP_ADMIN_USERNAME` | `admin` | Created on first start only. |
| `APP_ADMIN_PASSWORD` | `Admin@12345` | Hashed with Argon2 on first start; later changes do not rewrite an existing admin. |
| `APP_JWT_SECRET` | dev placeholder | Signs admin JWTs (HS256). |
| `APP_LICENSE_TOKEN_SECRET` | dev placeholder | Seed for the Ed25519 key when `APP_LICENSE_SIGNING_PRIVATE_KEY` is empty; must differ from the JWT secret. |
| `APP_LICENSE_SIGNING_PRIVATE_KEY` | empty | Ed25519 private seed (32 bytes, base64url) that signs `/client/*` proofs and license tokens. Empty derives it from `APP_LICENSE_TOKEN_SECRET`. |
| `APP_LICENSE_SIGNING_KEY_ID` | `v1` | Key id echoed in every proof; the desktop client only accepts its compiled-in id. |
| `APP_LICENSE_PROOF_TTL_SECONDS` | `120` | Proof lifetime, 10–600 seconds. |
| `APP_ADMIN_TOKEN_EXPIRE_MINUTES` | `120` | 5–1440. |
| `APP_LICENSE_TOKEN_EXPIRE_MINUTES` | `5` | 1–60. |
| `APP_ONLINE_THRESHOLD_SECONDS` | `300` | ≥ 30; window used to mark a device online. |
| `APP_CORS_ORIGINS` | Vite dev origins | JSON array when set via environment, e.g. `["https://admin.example.com"]`. |

Generate secrets with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Signed client responses

Every `/client/status`, `/client/activate` and `/client/login` response carries
`proof: {key_id, payload, signature}`. `payload` is a canonical JSON document
(`{v, kind, nonce, iat, exp, activation_code, machine_id, decision}`) signed with
the service's Ed25519 private key; `decision` holds the authoritative outcome.
License tokens are EdDSA-signed JWTs using the same key.

The desktop client verifies both with its compiled-in public key, so a server that
merely returns plausible JSON cannot pass. Generate a deployment key pair and sync
the public half to the client:

```powershell
python scripts/license_keys.py generate   # prints private key + client public key
python scripts/license_keys.py public     # show the public key for the current settings
```

`APP_LICENSE_SIGNING_PRIVATE_KEY` is optional; when empty the key is derived from
`APP_LICENSE_TOKEN_SECRET` (fine for development, but rotating that secret changes
the public key and requires a new client build).

## Run

```bash
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

- Swagger UI: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/api/v1/health>
- Default development administrator: `admin` / `Admin@12345` (change it in `.env`)

## Docker

`Dockerfile` is a two-stage build: `uv sync --frozen --no-dev` in a builder stage,
then a `python:3.12-slim` runtime that copies only `.venv` and `app/`. The container
runs as the unprivileged `app` user (UID 10001), listens on `:8000` and starts
uvicorn with `--proxy-headers` so client IPs survive the Nginx hop.

```powershell
# from the repository root
docker compose up -d --build backend
docker compose logs -f backend
docker compose exec backend python -c "from app.core.config import get_settings; print(get_settings())"
```

The Compose healthcheck calls `/api/v1/health` every 10s; the `frontend` service
waits for `service_healthy`. `tests/`, `examples/`, `scripts/` and any `.env` are
excluded from the build context via `.dockerignore`.

## Tests

Tests use the real MySQL test database `activation_service_test` and drop/recreate
it for each test. Compose creates that database on first volume creation; for a
native MySQL install `scripts/init_mysql.sql` does the same.

```powershell
$env:TEST_DATABASE_URL = "mysql+aiomysql://activation_app:activation_app_password@127.0.0.1:3306/activation_service_test?charset=utf8mb4"
uv run pytest
uv run ruff check .
uv run ruff format --check .
```
