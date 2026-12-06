# Connection Pool Saturation - Monitoring Campaign

## 1. Objective

Evaluate application behavior when all Oracle pool
connections are occupied, including acquisition
timeouts, HTTP failures and automatic recovery.

## 2. Experimental configuration

- Local laboratory only.
- Oracle schema: LOGISTIQUE_LOAD_TEST.
- Pool minimum: 1 connection.
- Pool maximum: 5 connections.
- Acquisition timeout: 3000 ms.
- Configured holding duration: 8 seconds.
- Internal monitoring interval: 250 ms.
- Five concurrent saturation workers.
- Read-only GET /inventory workload.
- Baseline duration: 30 seconds.
- Recovery observation: 30 seconds.
- One additional HTTP request during saturation.

## 3. Experiment identification

Date: 2026-12-05

Campaign ID: e1fa37a5653044cbb60d290df250146b

Experiment ID: af8671448dcb494b9a6df44d0087b958

Campaign status: validated

Engine status: completed

## 4. HTTP experimental results

| Indicator | Baseline | Saturation | Recovery |
|---|---:|---:|---:|
| Requests | 25 | 1 | 25 |
| Success rate | 100% | 0% | 100% |
| HTTP 503 | 0 | 1 | 0 |
| Transport errors | 0 | 0 | 0 |
| Mean response time (ms) | 36.282 | 3019.869 | 32.883 |
| Median response time (ms) | 35.169 | 3019.869 | 33.986 |
| P95 response time (ms) | 46.655 | 3019.869 | 46.727 |
| Maximum response time (ms) | 116.028 | 3019.869 | 50.498 |

Total requests: 51

Successful requests: 50

Failed requests: 1

Observed campaign success rate: 98.04%

Transition requests: 0

## 5. Internal pool monitoring

| Indicator | Result |
|---|---:|
| Internal samples | 45 |
| Peak busy connections | 5 |
| Peak utilization | 100% |
| Worker execution duration | 8.596 s |
| Monitoring duration | 8.597 s |
| Observed saturation span | 7.236 s |
| Released worker connections | 5/5 |
| Final busy connections | 0 |

The internal monitoring combines periodic sampling
and connection acquisition and release events.

The saturation span represents the interval between
the first and last observations at full capacity.

## 6. Acquisition timeout validation

Configured acquisition timeout: 3000 ms.

Observed HTTP response time: 3019.869 ms.

Difference: 19.869 ms (approximately 0.66%).

The sixth request returned HTTP 503 while all five
connections were occupied.

This behavior is consistent with the configured
pool acquisition timeout.

The response was approximately 83 times slower
than the baseline mean response time.

## 7. Recovery

All five workers released their connections.

The pool returned to zero busy connections.

All 25 recovery requests succeeded.

The interval between the first failed HTTP response
and the first successful recovery response was
4.952 seconds.

This interval is not an exact outage duration
or a guaranteed recovery time objective.

## 8. Grafana and Prometheus

Eight dashboard queries were exported.

Six time series and 95 evaluation points were
collected with a five-second evaluation step.

FastAPI remained available throughout the campaign.

The exported mean response time reached
approximately 156.509 ms.

The estimated Grafana P95 remained near 100 ms.

The HTTP success panel displayed 100%, while the
Inventory HTTP 5xx rate displayed zero.

These values differ from the direct HTTP results.

## 9. Monitoring discrepancy investigation

Historical raw Prometheus counters were examined.

The HTTP 2xx counter reached 50.

The HTTP 5xx counter was first observed at
2026-12-05T21:51:36.754Z with a value of 1.

All ten observed HTTP 5xx samples were equal to 1.

The final raw counter values match the 51 HTTP
requests recorded by the campaign.

The rate() function could not observe an increase
from zero to one because no initial zero sample
was available for the HTTP 5xx series.

Consequently, the calculated error rate remained
zero despite the recorded HTTP 503 response.

This explains the misleading dashboard success rate.

Recommended improvement:

Initialize monitored HTTP counter series at zero
before the workload and verify that Prometheus
has collected the initial values.

This improvement has not yet been implemented
or independently validated.

Original experimental evidence was preserved.

## 10. Experimental evidence

Campaign report:

results/grafana/pool_saturation/campaign_e1fa37a5653044cbb60d290df250146b.json

Internal pool utilization graph:

results/grafana/pool_saturation/pool_utilization.svg

Raw HTTP counters:

results/grafana/pool_saturation/raw_http_counters.json

Prometheus exports:

results/grafana/pool_saturation/panel-1_A_prometheus.json

Through:

results/grafana/pool_saturation/panel-8_A_prometheus.json

Grafana screenshot:

results/grafana/screenshots/pool_saturation_campaign.png

## 11. Limitations

- One controlled saturation campaign.
- Only one HTTP request during full saturation.
- Fault-phase P95 is not statistically representative.
- No sustained concurrent application workload.
- No write operations were evaluated.
- Grafana does not directly expose pool utilization.
- HTTP counter initialization affects rate accuracy.
- Observed recovery times are not guaranteed RTOs.
- No complete Windows or Docker failure was evaluated.

## 12. Final laboratory state

All five laboratory services were healthy.

All five failure injection scenarios were disabled.

Emergency Stop remained available.

The Oracle pool had zero busy connections.

No active fault or pending recovery manifest
remained.
