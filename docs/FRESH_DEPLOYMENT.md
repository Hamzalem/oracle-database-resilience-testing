# Fresh Laboratory Deployment

## Prerequisites

Windows, Docker Desktop, Git, Python 3.13 and sufficient resources.
Use a clean environment without conflicting containers or volumes.

## Installation

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    Copy-Item .env.example .env.load

Replace password placeholders with distinct strong passwords.
Keep all failure injection flags disabled.

    docker compose --env-file .env.load config --quiet
    docker compose --env-file .env.load up -d

Wait for Oracle readiness.

    docker cp ./sql oracle-lab:/tmp/ccc-sql
    docker exec -it oracle-lab sqlplus system@//localhost:1521/FREEPDB1

Execute in SQLPlus:

    @/tmp/ccc-sql/creer_utilisateur_load_test.sql

Use DB_PASSWORD for the application account.

    docker exec -it oracle-lab sqlplus LOGISTIQUE_LOAD_TEST@//localhost:1521/FREEPDB1

Execute in SQLPlus:

    @/tmp/ccc-sql/initialiser_schema_load_test.sql

Start FastAPI from the project root:

    .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8001 --env-file .env.load

Start the frontend in another terminal:

    Set-Location frontend
    ..\.venv\Scripts\python.exe -m http.server 5500 --bind 127.0.0.1

## Verification

- FastAPI: http://127.0.0.1:8001/inventory
- Health: http://127.0.0.1:8001/lab/health
- Prometheus: http://127.0.0.1:9090
- Grafana: http://127.0.0.1:3000
- Frontend: http://127.0.0.1:5500

## Safety and Limitations

Never commit credentials.
Validate Windows rescue tasks before enabling experiments.
Do not apply this procedure to the existing laboratory.

Compose configuration and monitoring components were verified.
A complete fresh deployment was not executed due to RAM
and disk limitations. End-to-end installation remains unverified.
