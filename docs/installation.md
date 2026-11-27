# Oracle Resilience — Installation and Deployment Guide

## 1. Purpose

This guide describes how to install and run the Oracle Resilience laboratory on a Windows computer.

The project uses FastAPI, Oracle Database, Toxiproxy, Prometheus, and Grafana to conduct controlled resilience experiments.

**Environment:** Local laboratory only. Do not deploy this configuration directly to production.

## 2. Prerequisites

The following software is required:

| Software | Purpose |
|---|---|
| Windows and PowerShell | Host operating environment |
| Docker Desktop | Container management |
| Docker Compose | Infrastructure configuration |
| Python 3.13 | FastAPI application and testing scripts |
| Git | Source code versioning |
| SQL*Plus or SQLcl | Oracle database administration |

Docker Desktop must be running before starting the infrastructure.

## 3. Project Configuration

Open PowerShell in the project directory.

Create a local configuration file:

```powershell
Copy-Item .\.env.example .\.env
```

Edit `.env` and replace all placeholder passwords with strong, private values.

The configuration includes:

```dotenv
DB_USER=LOGISTIQUE
DB_PASSWORD=YOUR_PRIVATE_APPLICATION_PASSWORD
DB_DSN=127.0.0.1:21521/FREEPDB1

ORACLE_PASSWORD=YOUR_PRIVATE_ORACLE_ADMIN_PASSWORD
GRAFANA_ADMIN_PASSWORD=YOUR_PRIVATE_GRAFANA_PASSWORD
```

`ORACLE_PASSWORD` initializes the Oracle administrator credentials on a new database volume.

`DB_PASSWORD` is the password assigned separately to the `LOGISTIQUE` application account.

**Security:** Never commit `.env`, passwords, or credentials to Git. The `.env.example` file contains placeholders only.

## 4. Docker Infrastructure

The `docker-compose.yml` file defines four services:

| Container | Host Port | Purpose |
|---|---|---|
| oracle-lab | 1522 | Oracle Database |
| toxiproxy-lab | 8474, 21521 | Failure injection |
| prometheus-lab | 9090 | Metrics collection |
| grafana-lab | 3000 | Monitoring dashboard |

All published ports are bound to the host loopback interface.

### 4.1 Validate the configuration

```powershell
docker compose config --quiet
```

This command requires valid environment variable values.

### 4.2 Start a fresh laboratory

**Run the following command only in a new, isolated installation after reviewing the configuration. Do not run it against the existing laboratory without a migration plan.**

```powershell
docker compose up -d
```

Check the containers:

```powershell
docker ps
```

The four services should appear.

Oracle database initialization may take additional time. Docker container startup does not necessarily mean that the database is ready to accept connections.

### 4.3 Persistent storage

Docker Compose defines the following volumes:

- `oracle-lab-data`
- `grafana-lab-data`
- `prometheus-lab-data`

These volumes preserve laboratory data across container restarts.

**Warning:** Avoid `docker compose down -v` unless permanent removal of the associated data is explicitly intended.

## 5. Oracle Database Preparation

The laboratory database uses the pluggable database `FREEPDB1`.

The application account is `LOGISTIQUE`.

### 5.1 Connect as an administrator

After Oracle is ready, connect to the laboratory database using SQL*Plus:

```powershell
sqlplus system@//127.0.0.1:1522/FREEPDB1
```

Enter the administrator password when prompted.

This connection targets Oracle in Docker, not a separate Windows Oracle installation.

### 5.2 Create the application user

In SQL*Plus, for a fresh database only:

```sql
CREATE USER LOGISTIQUE
IDENTIFIED BY "REPLACE_WITH_PRIVATE_PASSWORD";

GRANT CREATE SESSION, CREATE TABLE, CREATE SEQUENCE
TO LOGISTIQUE;

ALTER USER LOGISTIQUE QUOTA 100M ON USERS;
```

Replace the placeholder with the same application password configured as `DB_PASSWORD`.

Do not recreate the user when restoring an existing database containing application data.

### 5.3 Initialize the database schema

Connect using the `LOGISTIQUE` account through the direct Oracle laboratory port:

```powershell
sqlplus LOGISTIQUE@//127.0.0.1:1522/FREEPDB1
```

Enter the application password when prompted.

From the project root, execute the SQL scripts in SQL*Plus:

```sql
@sql/schema.sql
@sql/seed.sql
```

These commands are intended for an empty application schema. Do not rerun the seed script on an existing populated database without checking its behavior.

The main tables are `WAREHOUSES`, `INVENTORY`, `ORDERS`, `SHIPMENTS`, and `SHIPMENT_EVENTS`.

**Validation status:** The laboratory schema has been used successfully in the project. The complete setup procedure on a fresh Compose installation still requires an end-to-end verification.

## 6. Toxiproxy Initialization

Toxiproxy acts as an intermediary between FastAPI and Oracle.

The database proxy is named `oracle-proxy`.

Its network configuration is:

| Parameter | Value |
|---|---|
| Proxy name | oracle-proxy |
| Listening port | 21521 |
| Upstream | oracle-lab:1521 |
| Administrative API | 8474 |

Run the initialization script from PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\initialiser_toxiproxy.ps1
```

Check the proxy configuration:

```powershell
curl.exe --noproxy "*" http://127.0.0.1:8474/proxies
```

Confirm that `oracle-proxy` is enabled and has no active toxic rules before starting normal application operations.

**Important:** Docker Compose does not currently execute this script automatically.

## 7. Python Application Setup

Create a Python virtual environment:

```powershell
python -m venv .venv
```

Install the dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
```

Start the FastAPI application:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The application runs directly on Windows.

It connects to Oracle through Toxiproxy using:

`127.0.0.1:21521/FREEPDB1`

Keep the FastAPI terminal running during monitoring and experiments.

## 8. Application Verification

From another PowerShell terminal, check the inventory endpoint:

```powershell
curl.exe --noproxy "*" http://127.0.0.1:8000/inventory
```

A healthy application with correctly initialized inventory data should return HTTP 200 and the corresponding inventory records.

Check the metrics endpoint:

```powershell
curl.exe --noproxy "*" http://127.0.0.1:8000/metrics
```

It should expose Prometheus-compatible metrics.

If inventory queries fail, check Oracle readiness, the database credentials, and the Toxiproxy configuration.

## 9. Prometheus Monitoring

Open Prometheus:

http://127.0.0.1:9090

The configuration is located at:

`monitoring/prometheus.yml`

Prometheus scrapes FastAPI metrics every five seconds using:

`host.docker.internal:8000/metrics`

The hostname `host.docker.internal` is provided by Docker Desktop to access services running on the Windows host.

Check the Prometheus targets:

http://127.0.0.1:9090/targets

The `fastapi_oracle` target should report `UP` when FastAPI and the network are operational.

This scrape status verifies metrics endpoint availability, not necessarily Oracle database health.

## 10. Grafana Monitoring

Open Grafana:

http://127.0.0.1:3000

Sign in using the configured administrator credentials.

The project contains automatic provisioning files under:

`monitoring/grafana/provisioning/`

The dashboard definition is:

`monitoring/grafana/oracle-resilience-dashboard.json`

The expected dashboard title is:

**Oracle Resilience Monitoring**

It contains five monitoring panels.

The Grafana dashboard was successfully imported and tested in a separate temporary Grafana instance. Its Prometheus datasource returned a successful query response.

## 11. Controlled Failure Experiments

The project includes experiments covering network latency, network interruption, transaction interruption, Oracle shutdown, connection pool saturation, and TCP connection reset.

Relevant scripts are stored in:

`scripts/`

Experimental results are stored in:

`results/`

Incident documentation is stored in:

`incidents/`

Run experiments only after confirming that the laboratory is isolated and all required services are healthy.

Do not execute destructive failure tests against production databases.

## 12. Laboratory Safety and Recovery

The experiments must remain limited to the authorized local environment.

Before starting a test, verify that the correct Docker containers and Oracle database are targeted.

After each test, restore the Toxiproxy configuration and verify that normal requests return HTTP 200.

If a failure-injection script is interrupted, inspect the active proxy settings before starting another scenario.

The complete emergency-stop procedure and its automation remain subject to final validation.

## 13. Known Limitations

The installation currently has the following limitations:

- The complete deployment from a clean machine using Docker Compose has not yet been validated.
- Oracle may require additional startup time before application initialization.
- Toxiproxy proxy initialization is performed by a separate script.
- Prometheus and Grafana use floating `latest` image tags.
- Database user and schema initialization are manual.
- Secret scanning and final security verification are still pending.

These items are part of the remaining reproducibility and release-hardening work.

## 14. Final Verification Checklist

A successful installation should demonstrate:

- Four Docker laboratory containers running.
- Oracle database accessible through the laboratory port.
- Application user and schema created.
- Toxiproxy Oracle proxy enabled.
- FastAPI inventory endpoint returning HTTP 200.
- Prometheus collecting FastAPI metrics.
- Grafana displaying the Oracle Resilience Monitoring dashboard.
- No failure-injection rules remaining active after testing.

## 15. Conclusion

This installation guide describes the structure and setup of the Oracle Resilience laboratory.

The individual infrastructure components and monitoring integration have been tested successfully. A completely fresh installation remains a separate validation task before final project delivery.
## 16. Restarting the Existing Laboratory

After restarting Windows or Docker Desktop, the laboratory services can be restored using the PowerShell startup script.

From the project root, execute:

```powershell
.\scripts\demarrer_laboratoire.ps1
```

The script performs the following operations:

1. Checks the four required Docker containers.
2. Starts any existing container that is stopped.
3. Waits for the Toxiproxy administrative API.
4. Creates the Oracle network proxy if it is missing.
5. Verifies that the proxy is enabled and contains no active network disruptions.

The script does not recreate the Docker containers or initialize the Oracle database schema. Docker Desktop must already be running, and the containers must already exist.

**Important:** The FastAPI application runs separately on Windows and must be started in another PowerShell terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Finally, verify the application:

```powershell
curl.exe --noproxy "*" http://127.0.0.1:8000/inventory
```

A successful request should return the inventory records with HTTP 200.

### Validation

The startup script was tested successfully with all four laboratory containers already running. It confirmed that the Oracle proxy was enabled and had no active disruptions.

Starting stopped containers and the complete installation from a clean machine still require separate validation.
## 17. Automated Oracle Schema Initialization

For a new installation, the Oracle application account and database schema can be initialized using the provided SQL scripts.

### Step 1 — Create the Oracle application user

Connect to the Docker Oracle database as an administrator:

```powershell
sqlplus system@//127.0.0.1:1522/FREEPDB1
```

Enter the administrator password when prompted.

From SQL*Plus, execute the user creation script:

```sql
@sql/creer_utilisateur_logistique.sql
```

The script verifies that the current PDB is `FREEPDB1`, requests the application password, and creates the `LOGISTIQUE` account with the required privileges.

### Step 2 — Initialize the logistics schema

Open a new SQL*Plus session:

```powershell
sqlplus LOGISTIQUE@//127.0.0.1:1522/FREEPDB1
```

Enter the application password.

Execute:

```sql
@sql/initialiser_schema.sql
```

This script creates the five logistics tables, inserts the demonstration data, and checks the record counts.

### Step 3 — Verify the configuration

The expected initial data includes:

- 3 warehouses
- 3 inventory products
- 0 orders
- 0 shipments
- 0 shipment events

Configure the private `.env` file with the same `LOGISTIQUE` password and the Toxiproxy DSN:

```dotenv
DB_DSN=127.0.0.1:21521/FREEPDB1
```

### Safety Notes

These scripts are intended for an empty Oracle laboratory schema.

Do not execute them against the existing populated laboratory database.

The SQL*Plus commands assume the terminal is opened in the project root directory.

The scripts have been reviewed but still require validation on a fresh Oracle installation.