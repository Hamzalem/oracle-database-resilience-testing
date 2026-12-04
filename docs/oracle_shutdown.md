# Oracle Database Shutdown — Resilience Testing

## 1. Objective

Evaluate application availability and automatic recovery during
a controlled Oracle Database shutdown in an isolated local laboratory.

## 2. Experimental Environment

| Component | Configuration |
|---|---|
| Database container | oracle-lab |
| Database service | FREEPDB1 |
| Test schema | LOGISTIQUE_LOAD_TEST |
| Backend | FastAPI |
| Connection pool | python-oracledb |
| Network proxy | Toxiproxy |
| Monitoring | Prometheus and Grafana |
| Control interface | Chaos Control Center |
| Independent recovery | Windows Task Scheduler |

## 3. Safety Architecture

- Local laboratory access only.
- Explicit user confirmation before failure injection.
- Validation of database and container identity.
- Mutual exclusion between failure scenarios.
- Independent Python watchdog.
- READY / GO launch protocol.
- Persistent recovery authorization.
- Interprocess coordination lock.
- Emergency Stop cancellation.
- Independent Windows recovery task.
- Automatic safety preflight before shutdown.
- Failure injection disabled by default.

The Windows recovery task runs every 60 seconds without
a configured expiration date.

## 4. Backup and Restoration

An Oracle Data Pump export was created and copied outside Docker.

- Export size: 1,380,352 bytes.
- SHA-256 integrity verification: passed.
- Restoration into a separate temporary schema: passed.
- Five tables restored.
- Total restored rows: 12,510.
- Original application schema preserved.

The backup is a logical schema export, not a complete
physical Oracle database backup.

## 5. Experimental Results

### 5.1 Normal Shutdown

Experiment ID: 8d445218d8c740d0ae1343b10bb0be62

| Indicator | Result |
|---|---:|
| Requested stopped period | 12 s |
| Observed stopped period | 12.030 s |
| Watchdog recovery time | 37.735 s |
| HTTP observations | 79 |
| Successful HTTP 200 | 20 |
| Failed HTTP 503 | 59 |
| Observed request success rate | 25.32% |
| Recovery confirmed | Yes |

Approximately 78.688 seconds separated the first failed
application probe from the first successful recovery probe.

### 5.2 Emergency Stop

Experiment ID: 29f669b777d842eb875c33e388880f0b

| Indicator | Result |
|---|---:|
| Final status | CANCELLED |
| Watchdog recovery time | 36.191 s |
| Emergency request to final report | 38.217 s |
| Recovery confirmed | Yes |

Emergency Stop requested an early recovery without
starting a competing Docker operation.

### 5.3 Independent Recovery

Experiment ID: 5dffe0e2354c475f9eb9d7bae813a97a

The primary watchdog was forcibly terminated after
the Oracle container had stopped.

| Indicator | Result |
|---|---:|
| Container restart observed | 127.7 s |
| Recovery confirmed after watchdog termination | 189.732 s |
| Manual container restart | Not required |
| Final application response | HTTP 200 |

The independent Windows task successfully restored Oracle.

Persistent recovery markers were retained until
manual validation and evidence archival were completed.

### 5.4 Dashboard Validation

Two successful Oracle Shutdown executions were observed
through the Chaos Control Center interface.

| Indicator | Test 1 | Test 2 |
|---|---:|---:|
| Observed stopped period | 12.062 s | 12.032 s |
| Recovery time | 34.761 s | 25.523 s |
| Recovery confirmed | Yes | Yes |

## 6. Technical Interpretation

The application returned HTTP 503 during database
unavailability and recovered without restarting FastAPI.

The total application interruption exceeded the requested
12-second stopped period because database shutdown,
startup and connection recovery also require time.

The independent recovery mechanism reduced dependency
on the primary watchdog process.

## 7. Implementation Files

- backend/lab_shutdown.py
- backend/lab_safety.py
- backend/lab_experiment_guard.py
- scripts/ccc_shutdown_watchdog.py
- scripts/ccc_shutdown_coordination.py
- scripts/ccc_shutdown_rescue.py
- scripts/ccc_shutdown_check_rescue.ps1
- frontend/index.html
- frontend/js/app.js
- frontend/css/style.css

## 8. Limitations

- Experimental results are specific to the local laboratory.
- Request success rate is not production availability.
- Recovery measurements use different timing reference points.
- Recovery depends on Windows and Docker Desktop availability.
- No production high-availability architecture is implemented.
- Recovery after complete host failure was not tested.
- Logical backup does not guarantee zero data loss.
- Fresh-machine deployment requires separate validation.

## 9. Final Status

Normal recovery: PASSED.

Emergency Stop: PASSED.

Independent watchdog failure recovery: PASSED.

Dashboard execution: PASSED.

Failure injection is disabled by default.
Emergency Stop and independent recovery remain available.
