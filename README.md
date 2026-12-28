# santoahorro-app

Monorepo for **[santoahorro.ar](https://santoahorro.ar)** — a mobile-first PWA surfacing today's best grocery and pharmacy discounts across AMBA (CABA y Gran Buenos Aires), tailored to the payment methods you carry.

> **Product & Architecture Single Source of Truth:** [santoahorro.ar — North Star Document](https://linear.app/personal-tomiambro/document/santoahorroar-north-star-document-a0b78caaf6f6)

## Repository Layout

```text
santoahorro-app/
├── backend/          # Django 5.2 + GeoDjango + Django Ninja API, Admin, Celery & PostGIS
├── scrapers/         # Modular Python scraper packages (Oficial deals across AMBA)
├── web/              # React 19 + Vite + TypeScript + Tailwind v4 PWA (Hoy / Mapa / Lista)
├── infra/            # Multi-arch Dockerfiles, docker-compose (dev/prod), PgBouncer, Caddy
├── Tiltfile          # Local dev orchestration (Docker Compose + Vite HMR + manual triggers)
└── .github/workflows # CI checks, multi-arch GHCR builds, Cloudflare Pages deploy
```

## Local Development (Recommended: Tilt)

[Tilt](https://tilt.dev/) drives `infra/docker-compose.yml` directly (no Kubernetes required) alongside the Vite `web/` dev server, giving you unified logs, health indicators, and one-click triggers for migrations, tests, and linters.

```bash
cp .env.example .env
tilt up
```

Services exposed locally:

| Service | URL | Notes |
| --- | --- | --- |
| PWA (`web/`) | http://localhost:5173 | Vite dev server with HMR, proxies `/api/*` to Django |
| Django API | http://localhost:8000/api/health | Connects to PostGIS via PgBouncer + Valkey |
| OpenAPI Docs | http://localhost:8000/api/docs | Enabled when `DJANGO_DEBUG=true` |
| Caddy Proxy | http://localhost:8080/api/health | Mirrors production proxy headers & compression |

Manual triggers available in the Tilt UI: `db-migrate`, `backend-tests`, `backend-lint`, and `web-checks`.

## Alternative: Raw Docker Compose

```bash
docker compose -f infra/docker-compose.yml up -d --build
curl -sf http://localhost:8000/api/health
```

Run backend migrations, tests, and lint:

```bash
docker compose -f infra/docker-compose.yml exec backend python manage.py migrate
docker compose -f infra/docker-compose.yml exec backend pytest
docker compose -f infra/docker-compose.yml exec backend ruff check .
```

Run frontend checks:

```bash
cd web && npm ci && npm run lint && npm run typecheck && npm run test && npm run build
```

Run scraper tests:

```bash
cd scrapers && uv run --extra dev pytest && uv run --extra dev ruff check .
```

## Production Stack (Raspberry Pi 5 Beta / Cloud VPS)

`infra/docker-compose.prod.yml` runs multi-arch (`linux/arm64` + `linux/amd64`) images published to GHCR on `main`, keeps PostgreSQL, PgBouncer, Valkey, Django, and Celery on a private internal Docker network with **zero open host ports**, and optionally runs `cloudflared` under the `tunnel` profile:

```bash
docker compose -f infra/docker-compose.prod.yml --profile tunnel up -d
```

See `.env.example` for all required production variables (never commit `.env`).
