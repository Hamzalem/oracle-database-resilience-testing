# Network Disconnection - Monitoring Campaign

## 1. Objective

Evaluate application availability, HTTP errors,
response times and recovery during a controlled
Oracle network disconnection.

## 2. Experimental methodology

- Local laboratory only.
- Oracle schema: LOGISTIQUE_LOAD_TEST.
- Read-only GET /inventory workload.
- Sequential HTTP requests.
- One-second pause after each request.
- Baseline observation: 30 seconds.
- Nominal network disconnection: 15 seconds.
- Recovery observation: 30 seconds.
- Automatic watchdog restoration.
- Independent Windows recovery protection.
- Prometheus and Grafana V2 monitoring.

## 3. Experiment identification

Date: 2026-12-05

Campaign ID: 0b30bbcb043543799b10c3a5916f2dbd

Experiment ID: 438f0ba4d2c24e3f9dd87195463b6164

Status: validated

## 4. Experimental results

| Indicator | Baseline | Disconnection | Recovery |
|---|---:|---:|---:|
| Requests | 25 | 13 | 24 |
| Success rate | 100% | 0% | 100% |
| HTTP 503 | 0 | 13 | 0 |
| Transport errors | 0 | 0 | 0 |
| Mean response time (ms) | 25.778 | 11.185 | 49.265 |
| Median response time (ms) | 21.747 | 6.643 | 34.861 |
| P95 response time (ms) | 32.063 | 29.093 | 179.688 |
| Maximum response time (ms) | 101.829 | 29.093 | 259.798 |

Total requests: 62

Successful requests: 49

Failed requests: 13

Observed campaign success rate: 79.03%

Transition requests: 0

## 5. Recovery indicators

- Observed network fault duration: 15.767 seconds.
- First failed response to first successful recovery
  response: 15.858 seconds.
- Recovery phase success rate: 100%.
- Recovery mechanism: independent watchdog.

The persistent recovery manifest was successfully
closed and archived.

## 6. Technical interpretation

FastAPI remained operational during the network failure.

All requests observed during the disconnection
returned HTTP 503 without client transport errors.

The low response time during the fault reflects
rapid failure responses rather than improved
application performance.

After proxy restoration, all observed recovery
requests succeeded.

Mean recovery response time was approximately
91.1% higher than the baseline.

Connection reinitialization may contribute to this
difference, but the cause was not independently verified.

## 7. Grafana and Prometheus

The Grafana dashboard showed:

- Continuous FastAPI availability.
- Temporary reduction in HTTP success rate.
- Increased Inventory HTTP 5xx rate.
- Response time variation during recovery.
- No Orders metrics because no orders were submitted.

Eight Prometheus panel queries were exported,
containing six time series and 113 evaluation points.

The dashboard uses rolling five-minute windows.
Its values therefore differ from direct phase statistics.

The Prometheus export evaluation step was five seconds.

## 8. Evidence

Campaign report:

results/grafana/network_disconnection/campaign_0b30bbcb043543799b10c3a5916f2dbd.json

Prometheus exports:

results/grafana/network_disconnection/panel-1_A_prometheus.json

Through:

results/grafana/network_disconnection/panel-8_A_prometheus.json

Grafana screenshot:

results/grafana/screenshots/network_disconnection_campaign.png

## 9. Limitations

- Results represent one controlled campaign.
- Requests were sequential, not a concurrent load test.
- P95 estimates are based on small samples.
- Observed recovery time is not a guaranteed RTO.
- The campaign success rate is not annual availability.
- No write operations were evaluated.
- Complete Windows or Docker failure was not evaluated.

## 10. Final laboratory state

All five laboratory services were healthy.

All failure injections were disabled.

No active network fault or pending recovery
manifest remained.

Emergency Stop remained available.
