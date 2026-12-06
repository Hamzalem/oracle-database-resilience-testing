# Oracle Shutdown - Monitoring Campaign

## 1. Objective

Evaluate application resilience during a controlled
Oracle container shutdown and automatic recovery.

## 2. Safety configuration

- Local laboratory only.
- Oracle container: oracle-lab.
- Persistent volume: oracle-lab-data.
- Application schema: LOGISTIQUE_LOAD_TEST.
- External logical Data Pump backup.
- Backup size and expected SHA256 verified.
- Previous restoration test: 5 tables and 12510 rows.
- Independent main watchdog.
- Windows scheduled rescue every 60 seconds.
- Independent rescue security delay: 120 seconds.
- Emergency Stop available.
- Interprocess coordination lock.
- Persistent recovery authorization manifest.

## 3. Recovery protection improvements

The Windows Oracle rescue task was migrated to a
silent pythonw launcher.

The scheduled task preflight was updated to verify
the new executable and launcher.

Docker subprocesses were configured to run without
creating additional console windows on Windows.

The main watchdog launcher was migrated from the
virtual environment interpreter to base Python.

The independent process group was preserved.

Manual and automatic idle rescue tests succeeded.

All 15 scheduled rescue preflight checks passed.

A safe rehearsal confirmed the READY/GO handshake
without stopping or restarting Oracle.

Rehearsal ID:

b15a6a0a9838473e8d044144490f21b4

The new silent rescue was not required to intervene
during the real shutdown monitoring campaign.

## 4. Experimental methodology

- Sequential read-only GET /inventory workload.
- One-second pause after each request.
- Baseline observation: 30 seconds.
- Requested stopped duration: 12 seconds.
- Continuous observation during shutdown and restart.
- Recovery observation: 30 seconds.
- Automatic watchdog restoration.
- Prometheus and Grafana V2 monitoring.

## 5. Experiment identification

Date: 2026-12-06

Campaign ID: 52039750603c4ff4b6391e666517d210

Experiment ID: 65b4006f50f44350af555789d41e8f1f

Campaign status: validated

Watchdog status: completed

Recovery confirmed: true

## 6. HTTP experimental results

| Indicator | Baseline | Injection | Transition | Recovery |
|---|---:|---:|---:|---:|
| Requests | 29 | 62 | 4 | 29 |
| Success rate | 100% | 16.13% | 100% | 100% |
| HTTP 503 | 0 | 52 | 0 | 0 |
| Transport errors | 0 | 0 | 0 | 0 |
| Mean response time (ms) | 52.042 | 269.282 | 37.830 | 54.489 |
| Median response time (ms) | 34.900 | 29.811 | 38.101 | 37.522 |
| P95 response time (ms) | 56.452 | 3005.445 | 47.938 | 115.322 |
| Maximum response time (ms) | 520.614 | 3029.623 | 47.938 | 314.844 |

Total requests: 124

Successful requests: 72

Failed requests: 52

Observed campaign success rate: 58.06%

The injection phase includes container stopping,
the stopped period and restart until watchdog
recovery confirmation.

## 7. Shutdown and recovery timeline

| Event | UTC timestamp |
|---|---|
| Stop requested | 14:59:21.044228 |
| Container stopped | 14:59:42.580372 |
| Recovery started | 14:59:54.620234 |
| Recovery confirmed | 15:00:39.823549 |

| Indicator | Duration |
|---|---:|
| Stop command to confirmed stop | 21.536 s |
| Observed stopped period | 12.030 s |
| Watchdog recovery | 45.203 s |
| Complete stop-to-confirmation cycle | 78.779 s |
| First failed response to first successful response | 67.813 s |
| First failed response to first recovery-phase success | 76.149 s |

The stopped period is not equivalent to the complete
application outage duration.

The watchdog requires consecutive successful
application probes and an internal Oracle health check
before confirming recovery.

## 8. Technical interpretation

The application returned controlled HTTP 503 responses
while Oracle was unavailable.

No client transport errors were observed.

Some failed requests completed rapidly, while others
required approximately three seconds.

These durations are compatible with connection and
pool waiting mechanisms, but the exact Oracle errors
were not independently classified.

The same Oracle container was restarted automatically.

All 29 recovery-phase requests succeeded.

Recovery mean response time was approximately
4.7 percent higher than the baseline mean.

## 9. Grafana and Prometheus

Eight dashboard queries were exported.

Six time series and 197 evaluation points were collected
with a five-second evaluation step.

| Indicator | Minimum | Maximum |
|---|---:|---:|
| FastAPI scrape availability | 1 | 1 |
| HTTP success rate (%) | 34.939 | 100 |
| Inventory requests/s | 0.032347 | 0.482697 |
| Mean response time (ms) | 26.386 | 280.229 |
| Estimated P95 (ms) | 97.005 | 1000 |
| Inventory HTTP 5xx/s | 0 | 0.234061 |

Orders HTTP 4xx and 5xx panels contained no data
because no order submissions were executed.

The five-minute rolling windows include observations
from different experimental phases.

Watchdog health probes may contribute additional
HTTP observations to Prometheus.

The first-event counter initialization limitation
identified during the pool saturation campaign
remains applicable.

## 10. Evidence

Campaign report:

results/grafana/oracle_shutdown/campaign_52039750603c4ff4b6391e666517d210.json

Original watchdog report:

results/experiments/shutdown_65b4006f50f44350af555789d41e8f1f.json

Safe rehearsal report:

results/experiments/shutdown_rehearsal_b15a6a0a9838473e8d044144490f21b4.json

Prometheus exports:

results/grafana/oracle_shutdown/panel-1_A_prometheus.json

Through:

results/grafana/oracle_shutdown/panel-8_A_prometheus.json

Grafana screenshot:

results/grafana/screenshots/oracle_shutdown_campaign.png

## 11. Limitations

- One controlled monitoring campaign.
- Sequential read-only application workload.
- No write operations evaluated during this campaign.
- Sampled HTTP recovery intervals are not exact downtime.
- Recovery durations are not guaranteed RTOs.
- The backup is a logical export, not a physical backup.
- Full Windows or Docker failure was not evaluated.
- The new silent independent rescue was tested at idle,
  not through an actual emergency intervention.
- Visual absence of console windows was not independently
  verified.
- Grafana availability measures scrape accessibility,
  not complete business service availability.

## 12. Final safety state

All five laboratory services were healthy.

All five failure injection scenarios were disabled.

Both source-code live injection flags were False.

Both Windows scheduled rescue tasks were Ready
with successful recent executions.

No active fault or pending recovery manifest remained.

Emergency Stop remained available.
