# Incident Tracker

React + TypeScript + Tailwind (nginx) → FastAPI → PostgreSQL, with real server-side authentication and role-based access control.

```
Browser ──8080──► frontend (nginx, non-root) ──► backend (FastAPI) ──► db (PostgreSQL)
        only published port      app_net (internal)        data_net (internal)
```

## Quick start (WSL / Linux / macOS, Docker Compose v2)

```bash
unzip incident-tracker.zip && cd incident-tracker
cp .env.example .env
# edit .env: set POSTGRES_PASSWORD, ADMIN_EMAIL and ADMIN_PASSWORD (min 12 chars)
docker compose up --build -d
```
Open http://localhost:8080 and sign in with `ADMIN_EMAIL` / `ADMIN_PASSWORD`.
The admin is created on first start only; changing `ADMIN_PASSWORD` later does not reset it (use Users → Reset password).

Useful commands: `docker compose logs -f backend` · `docker compose down` · `docker compose down -v` (also deletes the database).

## Roles

| Capability | Viewer | Engineer | Admin |
|---|:-:|:-:|:-:|
| View dashboard, incidents, activity | ✓ | ✓ | ✓ |
| Create / edit / assign / transition incidents | – | ✓ | ✓ |
| Manage users, roles, passwords | – | – | ✓ |

Enforced by the API on every request (`backend/app/permissions.py` + `deps.require`). The UI only hides what you cannot use.

## Upgrading an existing install (data is preserved)
1. Stop the old stack but **keep the volume** (`docker compose down`, not `-v`).
2. Postgres only reads `POSTGRES_PASSWORD` when it first creates the volume. The old version used `tracker`/`tracker`. Either put `POSTGRES_PASSWORD=tracker` in `.env` for now, or change it first:
   `docker compose exec db psql -U tracker -c "ALTER USER tracker PASSWORD 'new-long-password'"` and use that value in `.env`.
3. `docker compose up --build -d`. On start the backend adds the new columns/tables (additive migration; nothing is dropped).
4. Existing users (Asha, Ravi, Meena…) keep their incidents and become **engineers without a password**, so they cannot sign in yet. As admin: Users → Reset password for each.

## Tests

```bash
# Backend: unit + API integration + legacy-database migration tests (SQLite, no services needed)
docker build --target test backend
# Backend unit tests only, no dependencies, on your machine:
cd backend && python -m unittest discover -s tests -p "test_unit_*.py"
# Frontend type-check + production build
cd frontend && npm install && npm run build
```

## Security model (summary)
- Passwords: scrypt (N=2^15, r=8, p=3), per-user salt, NFKC-normalised, constant-time compare, 12–128 chars + blocklist.
- Sessions: random 256-bit token in an `HttpOnly`, `SameSite=Strict` cookie; only its SHA-256 is stored; server-side expiry (idle 60 min, absolute 12 h), revoked on logout, password change, reset and deactivation.
- CSRF: per-session token required in `X-CSRF-Token` on every write, plus an `Origin` check.
- Brute force: account lockout (5 failures → 15 min) and nginx rate limit on `/api/auth/login`; identical error for every login failure.
- Network: only nginx is published (bound to 127.0.0.1 by default); backend and DB sit on `internal: true` networks.
- Set `COOKIE_SECURE=true` and put TLS in front (ALB/ingress) when you deploy to ECS/EKS.
