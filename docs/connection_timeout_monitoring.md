# Connection Timeout - Monitoring Campaign

## 1. Objective

Evaluate application behavior during a controlled
Oracle network timeout, including HTTP failures,
response time degradation and automatic recovery.

## 2. Experimental methodology

- Local laboratory only.
- Oracle schema: LOGISTIQUE_LOAD_TEST.
- Read-only GET /inventory requests.
- Sequential workload.
- One-second pause after each request.
- Baseline observation: 30 seconds.
- Nominal timeout duration: 15 seconds.
- Recovery observation: 30 seconds.
- Automatic watchdog restoration.
- Independent Windows recovery protection.
- Prometheus and Grafana V2 monitoring.

## 3. Experiment identification

Date: 2026-12-05

Campaign ID: 4472e52802704113b6e0968d7be042e3

Experiment ID: 5332d1af1feb4844911765f5dfdeab37

Status: validated

## 4. Experimental results

| Indicator | Baseline | Timeout | Recovery |
|---|---:|---:|---:|
| Requests | 23 | 2 | 23 |
| Success rate | 100% | 0% | 100% |
| HTTP 503 | 0 | 2 | 0 |
| Transport errors | 0 | 0 | 0 |
| Mean response time (ms) | 49.409 | 6520.190 | 47.412 |
| Median response time (ms) | 27.310 | 6520.190 | 34.167 |
| P95 response time (ms) | 112.664 | 10031.898 | 62.349 |
| Maximum response time (ms) | 284.724 | 10031.898 | 275.927 |

Total requests: 48

Successful requests: 46

Failed requests: 2

Observed campaign success rate: 95.83%

Transition requests: 0

## 5. Recovery indicators

- Observed fault duration: 15.736 seconds.
- First failed response to first successful recovery
  response: 5.801 seconds.
- Recovery phase success rate: 100%.
- Recovery mechanism: independent watchdog.
- Persistent recovery manifest: closed and archived.

The 5.801-second interval does not represent the
complete application outage duration because the
first failed request had already waited approximately
ten seconds before receiving its HTTP response.

## 6. Technical interpretation

During the timeout, both observed requests failed
with HTTP 503.

Their response times were:

- First request: 10031.898 ms.
- Second request: 3008.482 ms.

The mean response time during the fault was
approximately 132 times higher than the baseline.

The observed delays are consistent with timeout
and connection pool waiting mechanisms.

However, the exact Oracle exception responsible
for each delay was not independently identified.

After restoration, all 23 recovery requests succeeded.

## 7. Comparison with Network Disconnection

| Indicator during fault | Disconnection | Timeout |
|---|---:|---:|
| Requests | 13 | 2 |
| Success rate | 0% | 0% |
| Mean response time (ms) | 11.185 | 6520.190 |
| HTTP 503 | 13 | 2 |

Disconnection produced rapid failure responses.

Timeout produced delayed failure responses.

The lower number of errors during Timeout does
not demonstrate better resilience because blocking
requests reduce the sequential request rate.

## 8. Grafana and Prometheus

The Grafana dashboard showed:

- Continuous FastAPI availability.
- Temporary HTTP success rate degradation.
- Increased mean response time.
- Increased estimated P95 response time.
- Inventory HTTP 5xx errors.
- No Orders metrics because no orders were submitted.

Eight Prometheus queries were exported.

Six time series and 113 evaluation points were collected.

The export evaluation step was five seconds.

Grafana uses rolling five-minute windows and histogram
estimates, which differ from direct phase measurements.

## 9. Evidence

Campaign report:

results/grafana/connection_timeout/campaign_4472e52802704113b6e0968d7be042e3.json

Prometheus exports:

results/grafana/connection_timeout/panel-1_A_prometheus.json

Through:

results/grafana/connection_timeout/panel-8_A_prometheus.json

Grafana screenshot:

results/grafana/screenshots/connection_timeout_campaign.png

## 10. Limitations

- Results represent one controlled campaign.
- Only two requests were observed during the fault.
- The fault-phase P95 is not statistically representative.
- Requests were sequential rather than concurrent.
- Observed recovery durations are not guaranteed RTOs.
- Campaign success rate is not annual availability.
- No write operations were evaluated.
- Complete Windows or Docker failure was not evaluated.

## 11. Final laboratory state

All five laboratory services were healthy.

All five failure injections were disabled.

No active network fault or pending recovery manifest
remained.

Emergency Stop remained available.
