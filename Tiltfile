# Local development orchestrator for santoahorro-app (Docker Compose + Vite PWA).
# No Kubernetes required: run `tilt up` from repo root.

docker_compose("./infra/docker-compose.yml")

dc_resource("db", labels=["data"])
dc_resource("pgbouncer", labels=["data"], resource_deps=["db"])
dc_resource("valkey", labels=["data"])

dc_resource(
    "backend",
    labels=["backend"],
    resource_deps=["pgbouncer", "valkey"],
    links=[
        link("http://localhost:8000/api/health", "API Health"),
        link("http://localhost:8000/api/docs", "OpenAPI Docs"),
    ],
)
dc_resource("celery_worker", labels=["backend"], resource_deps=["pgbouncer", "valkey"])
dc_resource("celery_beat", labels=["backend"], resource_deps=["pgbouncer", "valkey"])

dc_resource(
    "caddy",
    labels=["edge"],
    resource_deps=["backend"],
    links=[link("http://localhost:8080/api/health", "Caddy Proxy")],
)

local_resource(
    "web",
    serve_cmd="npm run dev -- --host 0.0.0.0 --port 5173",
    serve_dir="./web",
    resource_deps=["backend"],
    labels=["frontend"],
    links=[link("http://localhost:5173", "PWA (Vite)")],
    readiness_probe=probe(
        http_get=http_get_action(port=5173, path="/"),
        period_secs=5,
    ),
)

# Manual one-click actions in the Tilt UI
local_resource(
    "db-migrate",
    cmd="docker compose -f infra/docker-compose.yml exec -T backend python manage.py migrate",
    resource_deps=["backend"],
    labels=["tasks"],
    auto_init=False,
    trigger_mode=TRIGGER_MODE_MANUAL,
)

local_resource(
    "backend-tests",
    cmd="docker compose -f infra/docker-compose.yml exec -T backend pytest",
    resource_deps=["db", "valkey"],
    labels=["tasks"],
    auto_init=False,
    trigger_mode=TRIGGER_MODE_MANUAL,
)

local_resource(
    "backend-lint",
    cmd="docker compose -f infra/docker-compose.yml exec -T backend sh -c 'ruff check . && ruff format --check .'",
    resource_deps=["backend"],
    labels=["tasks"],
    auto_init=False,
    trigger_mode=TRIGGER_MODE_MANUAL,
)

local_resource(
    "web-checks",
    cmd="npm run lint && npm run typecheck && npm run test && npm run build",
    dir="./web",
    labels=["tasks"],
    auto_init=False,
    trigger_mode=TRIGGER_MODE_MANUAL,
)
