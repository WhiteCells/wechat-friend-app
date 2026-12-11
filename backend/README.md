# Activation Service Backend

FastAPI + SQLAlchemy Async service for one-machine-one-code device authorization.
The database is **MySQL 8.4**, accessed through `aiomysql`. See the
[project README](../README.md) for full setup, client integration and tests.

## MySQL

Create the databases and development user with the project's SQL script, or start
the root-level Docker Compose service:

```powershell
Get-Content .\scripts\init_mysql.sql -Raw | mysql -u root -p
```

Default development connection:

```text
mysql+aiomysql://activation_app:activation_app_password@127.0.0.1:3306/activation_service?charset=utf8mb4
```

## Run

```bash
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

- Swagger UI: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/api/v1/health>
- Default development administrator: `admin` / `Admin@12345` (change it in `.env`)

## Tests

Tests use the real MySQL test database `activation_service_test` and drop/recreate
it for each test.

```powershell
$env:TEST_DATABASE_URL = "mysql+aiomysql://activation_app:activation_app_password@127.0.0.1:3306/activation_service_test?charset=utf8mb4"
uv run pytest
uv run ruff check .
uv run ruff format --check .
```
