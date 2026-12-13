# Oracle Database Resilience Testing Through Controlled Failure Injection

**Project 17 — Oracle Database Administration and Engineering**

## 1. Project Overview

This project focuses on evaluating the resilience of an Oracle Database environment used by a logistics application.

In logistics operations, database failures can interrupt inventory management, order processing, and shipment tracking.

The objective is to design and implement a controlled resilience-testing environment, simulate realistic database and network failures, measure their impact, and identify improvements that increase application reliability.

The project is conducted in an isolated local laboratory using simulated logistics data.

## 2. Business Problem

A logistics company relies on an Oracle database to manage warehouses, inventory, orders, and shipments.

However, the company has limited visibility into how its application behaves when the database becomes unavailable, network latency increases, or database connections fail.

The company needs a testing environment to evaluate service availability, response times, transaction integrity, and recovery behavior.

## 3. Project Objectives

The main objectives are:

- Develop a functional logistics application connected to Oracle.
- Implement Oracle connection pooling.
- Simulate controlled database and network failures.
- Execute at least five resilience-testing scenarios.
- Monitor application availability, latency, and HTTP errors.
- Measure recovery behavior and analyze incidents.
- Improve transaction reliability through idempotency.
- Document experimental evidence and technical recommendations.

## 4. System Architecture

The architecture includes:

| Component | Technology | Responsibility |
|---|---|---|
| Logistics application | Python / FastAPI | REST API and business operations |
| Database | Oracle Database Free | Logistics data storage |
| Connection pool | python-oracledb | Connection management |
| Failure injection | Toxiproxy | Network disruption simulation |
| Monitoring | Prometheus | Metrics collection |
| Visualization | Grafana | Monitoring dashboards |
| Infrastructure | Docker | Isolated laboratory services |
| Automation | Python / PowerShell | Test execution and environment configuration |

The main communication path is:

**Client → FastAPI → Oracle Connection Pool → Toxiproxy → Oracle Database**

Prometheus collects FastAPI metrics, while Grafana visualizes the results.

Architecture documentation is available in:

- `docs/architecture.md`
- `docs/deploiement.md`
- `docs/sequence_panne_oracle.md`

## 5. Implementation Environment

The current laboratory uses:

- Windows with PowerShell
- Docker Desktop and Docker Compose
- Python 3.13
- Oracle Database Free in Docker
- FastAPI and python-oracledb
- Toxiproxy 2.12.0
- Prometheus
- Grafana 13.3.1

The Oracle container uses the image `gvenzl/oracle-free:23-slim`. All four Docker images are now pinned by SHA-256 digest.

### Local Service Ports

| Service | Port |
|---|---|
| FastAPI | 8001 |
| Oracle Docker | 1522 |
| Toxiproxy API | 8474 |
| Toxiproxy Oracle proxy | 21521 |
| Prometheus | 9090 |
| Grafana | 3000 |

Published Docker ports are restricted to `127.0.0.1` in the laboratory configuration.

## 6. Installation and Configuration

### 6.1 Prerequisites

Install Python, Docker Desktop, Docker Compose, and Git.

Start Docker Desktop before working with the infrastructure.

### 6.2 Python Environment

From the project directory, create a virtual environment:

`python -m venv .venv`

Activate it in PowerShell:

`.\.venv\Scripts\Activate.ps1`

Install the project dependencies:

`python -m pip install -r requirements.txt`

### 6.3 Environment Variables

The application uses a local `.env` file containing the following settings:

- `DB_USER`: Oracle application username
- `DB_PASSWORD`: Oracle application password
- `DB_DSN`: Oracle connection string

For the current laboratory, FastAPI communicates with Oracle through Toxiproxy using:

`DB_DSN=127.0.0.1:21521/FREEPDB1`

Docker Compose also requires the `ORACLE_PASSWORD` and `GRAFANA_ADMIN_PASSWORD` environment variables.

**Never commit actual passwords or the `.env` file to Git.**

A sanitized `.env.example` and installation instructions are available in `docs/FRESH_DEPLOYMENT.md`.

### 6.4 Docker Infrastructure

The `docker-compose.yml` file describes:

- Oracle Database
- Toxiproxy
- Prometheus
- Grafana
- Docker networking and persistent storage

Validate the configuration with:

`docker compose config --no-interpolate --quiet`

**Deployment status:** The Compose configuration has passed syntax validation, but a complete clean deployment using Compose has not yet been validated.

Do not run Compose against the existing laboratory containers without first reviewing the configuration and protecting their data.

### 6.5 Toxiproxy Initialization

The Oracle proxy can be initialized with:

`powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\initialiser_toxiproxy.ps1`

The script configures `oracle-proxy`, listening on port `21521` and forwarding traffic to `oracle-lab:1521`.

The initialization script has been tested successfully in the local laboratory.

### 6.6 Starting FastAPI

Once Oracle, Toxiproxy, and the required environment variables are ready, start FastAPI:

`python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001`

The inventory endpoint is available at:

`http://127.0.0.1:8001/inventory`

The metrics endpoint is available at:

`http://127.0.0.1:8001/metrics`

## 7. Database Schema

The logistics database contains five main tables:

- `WAREHOUSES`: warehouse information.
- `INVENTORY`: products, quantities, and prices.
- `ORDERS`: customer orders and idempotency identifiers.
- `SHIPMENTS`: shipment information.
- `SHIPMENT_EVENTS`: shipment tracking events.

Database scripts are organized under `sql/`.

The schema and seed scripts are available as:

- `sql/schema.sql`
- `sql/seed.sql`
- `sql/migrations/001_add_orders_request_id.sql`

Dedicated laboratory initialization scripts are available. Fresh installation remains unverified.

## 8. Resilience Testing Scenarios

The following controlled experiments have been conducted:

| Scenario | Failure Injection | Main Observation |
|---|---|---|
| Network latency | Toxiproxy latency | Increased API response time |
| Network interruption | Proxy deactivation | HTTP 503 during failure |
| Transaction interruption | Network failure before COMMIT | No partial data modifications observed |
| Oracle shutdown | Controlled container stop | Temporary unavailability and recovery |
| Connection pool saturation | Concurrent connection holding | Connection acquisition timeout |
| TCP connection reset | Toxiproxy reset_peer | HTTP 503 followed by successful recovery |

Experiments must only be executed in an authorized, isolated test environment.

## 9. Experimental Results

### 9.1 Network Latency

With 500 ms injected latency, the mean API response time increased from **25.41 ms to 1520.32 ms**.

With 2000 ms injected latency, the mean response time increased from **11.44 ms to 6436.07 ms**.

After removing the disruptions, response times returned close to their initial levels.

### 9.2 Oracle Shutdown

During the controlled shutdown, three tested requests returned HTTP 503.

After Oracle was restarted:

- First successful HTTP 200 response: 27.32 seconds.
- Recovery confirmed by three consecutive successful responses: 31.37 seconds.

These durations were measured relative to the Oracle restart command. They are experimental observations, not guaranteed production recovery times.

### 9.3 Connection Pool Saturation

Six concurrent requests were executed with a pool limited to five connections.

Five requests succeeded, while one returned HTTP 503 after approximately 3.035 seconds.

### 9.4 TCP Reset

Five out of five requests returned HTTP 503 while the TCP reset disruption was active.

After removing the disruption, three out of three requests returned HTTP 200.

### 9.5 Idempotency Improvement

Two separate Oracle schemas were used to compare application behavior.

| Indicator | Before | After |
|---|---|---|
| Initial HP inventory | 50 | 50 |
| Recorded orders | 2 | 1 |
| Final HP inventory | 48 | 49 |
| Duplicate prevention | No | Yes |

The improved version uses a `REQUEST_ID` field and a database `UNIQUE` constraint.

The experiment demonstrated that repeated requests using the same identifier did not produce additional orders in the tested scenario.

Additional concurrency and recovery tests were also conducted.

## 10. Monitoring and Visualization

Prometheus collects FastAPI metrics every five seconds.

Grafana provides the dashboard **Oracle Resilience Monitoring**, which contains five panels:

- FastAPI Availability
- Oracle API Response Time
- Oracle API HTTP Errors
- Orders HTTP 5xx Errors
- Orders HTTP 4xx Errors

The exported dashboard is available at:

`monitoring/grafana/oracle-resilience-dashboard.json`

Grafana datasource and dashboard provisioning configurations are stored under:

`monitoring/grafana/provisioning/`

An isolated Grafana installation successfully imported the dashboard with all five panels and queried Prometheus.

## 11. Project Structure

| Directory or File | Content |
|---|---|
| `backend/` | FastAPI application and Oracle connection pool |
| `scripts/` | Resilience testing and analysis scripts |
| `sql/` | Oracle database schema, seed data, and migrations |
| `monitoring/` | Prometheus and Grafana configurations |
| `incidents/` | Technical incident reports |
| `results/` | JSON, CSV, graphs, and experimental evidence |
| `docs/` | Architecture, design, and technical documentation |
| `requirements.txt` | Python dependencies |
| `docker-compose.yml` | Container infrastructure configuration |
| `.gitignore` | Git exclusions for local and sensitive files |

The local `backups/` directory is intentionally excluded from Git. The historical application version used in the before/after experiment must be incorporated into a sanitized, reproducible experiment package before the final release.

## 12. Security Considerations

The laboratory follows these principles:

- Local and authorized testing only.
- Separation between the laboratory database and the Windows Oracle installation.
- Independent Oracle schemas for comparative testing.
- Environment variables for database credentials.
- Exclusion of local secrets from Git.
- Controlled failure injection and restoration.
- Monitoring of service behavior during incidents.

A final security audit, credentials review, emergency-stop verification, and clean deployment test remain necessary.

## 13. Evidence and Incident Reports

Incident documentation is stored in `incidents/`.

Experimental results are stored in `results/`.

The project includes:

- Latency measurements.
- HTTP error observations.
- Recovery measurements.
- Pool saturation results.
- TCP reset results.
- Transaction integrity verification.
- Before/after idempotency comparison.
- Graphs and summary reports.

## 14. Limitations and Future Improvements

Current limitations include:

- Tests conducted on a local laboratory with limited resources.
- Small sample sizes for certain latency and P95 measurements.
- No production high-availability deployment.
- Limited direct measurement of Oracle availability.
- Docker Compose clean deployment not yet validated.
- Additional security and reproducibility controls required.

Future improvements may include automated alerting, more extensive load testing, enhanced recovery procedures, stronger database health checks, and additional CI integration tests.

## 15. Conclusion

This project demonstrates a controlled approach to Oracle Database resilience testing.

The integration of FastAPI, Oracle, Toxiproxy, Prometheus, and Grafana enabled multiple failure scenarios to be simulated and evaluated using measurable indicators.

The implementation also demonstrates an improvement in transaction reliability through an idempotency mechanism.

The final objective is to deliver a documented, reproducible, and professionally justified solution for evaluating application behavior during Oracle database failures.

## 16. Continuous Integration — GitHub Actions

The project includes an automated validation workflow:

`.github/workflows/validation.yml`

The workflow runs on pushes and pull requests targeting the `main` branch.

It performs the following checks:

- Python syntax validation.
- Docker Compose configuration validation.
- Verification of required Oracle SQL scripts.
- Verification of monitoring configuration files.
- Grafana dashboard JSON validation.

The first GitHub Actions execution completed successfully.

The CI workflow includes static validation and automated unit tests. Remote execution of the new tests remains to be confirmed.
It does not start Oracle Database or run integration tests against
a live database.

## 17. Emergency Stop and Safety Recovery

The laboratory includes an emergency recovery script:

`scripts/arret_urgence.ps1`

This PowerShell script provides a controlled way to restore normal Toxiproxy network conditions after failure injection experiments.

### Emergency recovery procedure

1. Stop the currently running failure injection experiment.
2. Open PowerShell in the project directory.
3. Execute:

   ```powershell
   .\scripts\arret_urgence.ps1
   ```

4. Verify that the Oracle proxy is enabled and no active Toxiproxy toxics remain.

### Safety measures

- The laboratory uses local network endpoints.
- The script removes active Toxiproxy network disturbances.
- The Oracle proxy is re-enabled after cleanup.
- The final proxy state is checked automatically.
- The recovery mechanism was successfully tested using a controlled 50 ms network latency injection.

### Limitations

The emergency recovery script does not automatically restart a stopped Oracle database container or terminate ongoing testing processes. These operations must be handled separately when necessary.

The script is intended exclusively for the isolated Oracle resilience testing laboratory.

## 18. Chaos Control Center

| Failure Scenario | Validation |
|---|---|
| Network Latency | PASSED |
| Network Disconnection | PASSED |
| Connection Timeout | PASSED |
| Connection Pool Saturation | PASSED |
| Oracle Database Shutdown | PASSED |

All five scenarios have passed local functional validation.

- FastAPI: http://127.0.0.1:8001
- Chaos Control Center: http://127.0.0.1:5500

## 19. Oracle Shutdown Results

| Experiment | Recovery time | Result |
|---|---:|---|
| Normal shutdown | 37.735 s | PASSED |
| Emergency Stop | 36.191 s | PASSED |
| Independent Windows rescue | 189.732 s | PASSED |
| Dashboard test 1 | 34.761 s | PASSED |
| Dashboard test 2 | 25.523 s | PASSED |

Recovery measurements use different timing reference points.

Detailed documentation: [Oracle Shutdown](docs/oracle_shutdown.md).

## 20. Safety and Recovery

- Failure injection disabled by default.
- Emergency Stop available.
- Mutual exclusion between experiments.
- Independent watchdog and persistent recovery markers.
- Permanent Windows recovery task every 60 seconds.
- Oracle Data Pump backup and restoration validated.
- Five tables and 12,510 restored rows verified.

## 21. Current Limitations

- Local laboratory only.
- Fresh-machine deployment not yet validated.
- Recovery depends on Windows and Docker Desktop.
- Complete host failure recovery was not tested.
- No production availability guarantees.


## 22. Final Experimental Results

| Indicator | Result |
|---|---:|
| Validated failure scenarios | 5 |
| Scientific experiment runs | 15 |
| Recorded HTTP requests | 1879 |
| Successful HTTP responses | 1781 |
| HTTP 503 responses | 98 |
| Successful recovery requests | 875/875 |
| Automated tests passed locally | 36/36 |

The scientific campaigns remain separate from subsequent
application resilience validation.

See [Scientific Analysis](docs/SCIENTIFIC_ANALYSIS.md).

## 23. Application Resilience

- Bounded read retries: two attempts and 200 ms backoff.
- Prometheus retry counter.
- Order and shipment idempotency.
- Transaction integrity and protected rollback.
- Concurrent request validation.
- No automatic write retries.
- All dedicated write-test data removed.

See [Application Resilience](docs/APPLICATION_RESILIENCE.md).

## 24. Monitoring and Automated Testing

- HTTP request counters and latency metrics.
- Oracle connection pool utilization and saturation.
- Grafana dashboard V3.
- 36 automated regression tests.

See:

- [Observability](docs/OBSERVABILITY.md)
- [Automated Tests](docs/AUTOMATED_TESTS.md)
- [Safety Validation](docs/SAFETY_VALIDATION.md)

## 25. Deployment and Final Limitations

Docker image digests and configuration were validated.
A fresh deployment was documented but not executed
because of hardware resource limitations.

Real connection failures during COMMIT remain untested
in the final application version.

Full code coverage and production high availability
have not been established.

See [Fresh Deployment](docs/FRESH_DEPLOYMENT.md).
---

## 26. Academic Deliverables

The following academic documents provide a comprehensive overview
of the Chaos Control Center project, including its architecture,
implementation, controlled failure scenarios, safety mechanisms,
experimental methodology, and scientific results.

| Document | Format | Access |
|---|---|---|
| Final Technical Report | PDF | [View Report](docs/Oracle_Resilience_Report.pdf) |
| Project Presentation | PDF | [View Presentation](docs/Oracle_Resilience_presentation.pdf) |
| Editable Presentation | PPTX | [Download PowerPoint](docs/Oracle_Resilience_presentation.pptx) |

These deliverables complement the source code, technical documentation,
and experimental evidence available in this repository.

