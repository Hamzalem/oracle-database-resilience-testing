# Scientific Analysis

## Oracle Database Resilience Testing Through Controlled Failure Injection

**Project:** Chaos Control Center

## 1. Objective

This study evaluates the behavior of an Oracle-backed logistics
application during controlled database and network failures.

The objective is to measure application response times, observed
request success rates, failure behavior and post-failure recovery
under controlled laboratory conditions.

## 2. Laboratory environment

The experiments were performed in a local Windows laboratory using:

- Oracle Database Free in Docker.
- Python and FastAPI.
- Oracle connection pooling.
- Toxiproxy for network failure injection.
- Prometheus and Grafana for observability.
- Controlled failure mechanisms and recovery safeguards.
- A dedicated load-testing database schema.

The scientific workload used read-only inventory requests.

The initial campaign evidence is associated with source commit:

`674507b1550e95517a344cbd32cd836cf2614b3e`

## 3. Initial experimental campaigns

Five initial campaigns were performed using sequential application
requests.

| Scenario | Requests | HTTP 200 | HTTP 503 |
|---|---:|---:|---:|
| Network Latency | 67 | 67 | 0 |
| Network Disconnection | 62 | 49 | 13 |
| Connection Timeout | 48 | 46 | 2 |
| Connection Pool Saturation | 51 | 50 | 1 |
| Oracle Shutdown | 124 | 72 | 52 |
| **Total** | **352** | **284** | **68** |

All 128 requests recorded during the recovery phases returned HTTP 200.

## 4. Complementary experimental protocol

Two scenarios were selected for additional experiments:

- Connection Timeout.
- Connection Pool Saturation.

Each scenario was evaluated through five validated repetitions
using three concurrent application requests.

Each repetition included baseline, controlled injection and recovery
phases.

The pool saturation protocol used five workers, a maximum pool
capacity of five connections, an eight-second connection holding
period and a 3000 ms acquisition timeout.

## 5. Complementary results

| Metric | Connection Timeout | Pool Saturation |
|---|---:|---:|
| Validated repetitions | 5 | 5 |
| Requests | 732 | 795 |
| HTTP 200 | 717 | 780 |
| HTTP 503 | 15 | 15 |
| Transport errors | 0 | 0 |
| Baseline mean (ms) | 202.057 | 154.437 |
| Injection mean (ms) | 9344.377 | 3126.256 |
| Recovery mean (ms) | 200.903 | 154.439 |
| Baseline P95 (ms) | 345.204 | 182.812 |
| Recovery P95 (ms) | 364.697 | 233.640 |
| Successful recovery requests | 357/357 | 390/390 |

All 30 injection probes returned HTTP 503.

The mean HTTP 503 response time during Connection Timeout
was approximately 2.989 times the corresponding mean
during Connection Pool Saturation.

## 6. Reproducibility and variability

The coefficient of variation was calculated from the five
repetition-level means for each phase.

| Phase | Timeout CV | Pool Saturation CV |
|---|---:|---:|
| Baseline | 30.539% | 6.466% |
| Injection | 22.115% | 0.353% |
| Recovery | 33.181% | 10.043% |

Pool Saturation demonstrated lower observed variability,
particularly during the injection phase.

These statistics are descriptive and do not establish
statistical significance.

## 7. Recovery performance

The pooled recovery mean changed by:

- Connection Timeout: -0.571%.
- Connection Pool Saturation: +0.0013%.

However, the pooled recovery P95 increased by:

- Connection Timeout: +5.647%.
- Connection Pool Saturation: +27.803%.

Successful recovery requests therefore do not necessarily
indicate complete restoration of the original latency distribution.

## 8. Pool saturation evidence

Full pool saturation was observed in all five repetitions.

- Workers released: 25/25.
- Internal monitoring samples: 212.
- External monitoring samples: 140.
- Successful recovery requests: 390/390.

Observed saturation spans:

| Repetition | Observed span |
|---|---:|
| R1 | 7.615 s |
| R2 | 7.723 s |
| R3 | 7.767 s |
| R4 | 7.795 s |
| R5 | 7.801 s |

These spans represent intervals between sampled full-saturation
observations. They are not exact measurements of application
outage duration.

No connection leak was observed in these experiments.

## 9. Descriptive protocol comparison

The initial and complementary protocols were analyzed separately.

| Scenario | Phase | HTTP status | Initial mean (ms) | Complementary mean (ms) | Ratio |
|---|---|---:|---:|---:|---:|
| Timeout | Baseline | 200 | 49.409 | 202.057 | 4.089 |
| Timeout | Injection | 503 | 6520.190 | 9344.377 | 1.433 |
| Timeout | Recovery | 200 | 47.412 | 200.903 | 4.237 |
| Pool | Baseline | 200 | 36.282 | 154.437 | 4.257 |
| Pool | Injection | 503 | 3019.869 | 3126.256 | 1.035 |
| Pool | Recovery | 200 | 32.883 | 154.439 | 4.697 |

Higher normal-phase latencies were observed under the concurrent
protocol.

However, the experiments do not isolate concurrency from changes
in host resource availability and other execution conditions.

Latency statistics were not pooled across protocols.

## 10. Global evidence summary

The following totals describe the documented experimental
requests, not production availability.

| Indicator | Result |
|---|---:|
| Initial campaigns | 5 |
| Complementary repetitions | 10 |
| Documented requests | 1879 |
| HTTP 200 | 1781 |
| HTTP 503 | 98 |
| Successful recovery requests | 875/875 |
| Scientific figures | 12 |
| PNG exports | 12 |
| SVG exports | 12 |

All documented recovery-phase requests returned HTTP 200.

## 11. Scientific limitations

- Experiments were conducted on one local laboratory host.
- Only five complementary repetitions per selected scenario
  were performed.
- Concurrent requests are not independent experimental units.
- Each complementary scenario included only 15 injection probes.
- Initial injection sample sizes were limited.
- Host memory availability and background services changed
  between experiments.
- Several memory preflight checks prevented experiment activation.
- One incomplete Timeout attempt was excluded from the validated
  series and preserved separately.
- Sampled monitoring does not prove uninterrupted saturation
  or continuous service availability.
- P95 values calculated from small samples must be interpreted
  cautiously.
- No causal effect or statistical significance is established.
- Read-only workload results do not establish write consistency,
  transaction durability or idempotency.
- Results cannot be directly generalized to production workloads.

## 12. Conclusion

The experiments provide evidence that the application can return
to successful inventory request processing after the five
controlled failure scenarios.

The complementary campaigns demonstrate repeatable failure
behavior, particularly during pool saturation.

The remaining improvement opportunities include reducing
failure-response latency, improving tail latency after recovery,
strengthening observability and validating transaction-level
resilience.

## 13. Reproducible evidence

- [Initial scientific analysis (JSON)](../results/comparison/resilience_analysis_v2.json)
- [Initial scientific analysis (CSV)](../results/comparison/resilience_analysis_v2.csv)
- [Connection Timeout consolidated evidence](../results/comparison/complementary/connection_timeout/combined_series_summary_e2cd26e8f1524414a9d227b490d6f1e3.json)
- [Pool Saturation consolidated evidence](../results/comparison/complementary/connection_pool_saturation/combined_series_summary_056f724dc9424b9b9b2d85ca46ef1020.json)
- [Complementary statistical analysis](../results/comparison/complementary_statistics_be9e4bb7a61d422f87580661f0df9f59/statistical_comparison.json)
- [Repetition comparison CSV](../results/comparison/complementary_statistics_be9e4bb7a61d422f87580661f0df9f59/repetition_comparison.csv)
- [Protocol comparison JSON](../results/comparison/protocol_comparison_22fcfe9f9c48413094a338c5e7f4a266/protocol_comparison.json)
- [Protocol comparison CSV](../results/comparison/protocol_comparison_22fcfe9f9c48413094a338c5e7f4a266/protocol_comparison.csv)
- [Complementary figure manifest](../results/comparison/scientific_visualizations_4e04565059a644bda982ccf88bc9f868/manifest.json)
- [Initial figure manifest](../results/comparison/initial_visualizations_a0374104a527471cb73d1d8200067fab/manifest.json)
- [Statistical analysis script](../scripts/ccc_compare_complementary.py)
- [Complementary visualization script](../scripts/ccc_scientific_visualizations.py)
- [Initial visualization script](../scripts/ccc_initial_visualizations.py)
- [Protocol comparison script](../scripts/ccc_compare_protocols.py)

## 14. Scientific figures

- [01 timeout baseline recovery](../results/comparison/scientific_visualizations_4e04565059a644bda982ccf88bc9f868/01_timeout_baseline_recovery.png)
- [02 pool baseline recovery](../results/comparison/scientific_visualizations_4e04565059a644bda982ccf88bc9f868/02_pool_baseline_recovery.png)
- [03 injection response times](../results/comparison/scientific_visualizations_4e04565059a644bda982ccf88bc9f868/03_injection_response_times.png)
- [04 recovery performance change](../results/comparison/scientific_visualizations_4e04565059a644bda982ccf88bc9f868/04_recovery_performance_change.png)
- [05 coefficient of variation](../results/comparison/scientific_visualizations_4e04565059a644bda982ccf88bc9f868/05_coefficient_of_variation.png)
- [06 recovery p95 comparison](../results/comparison/scientific_visualizations_4e04565059a644bda982ccf88bc9f868/06_recovery_p95_comparison.png)
- [07 http response distribution](../results/comparison/initial_visualizations_a0374104a527471cb73d1d8200067fab/07_http_response_distribution.png)
- [08 success rate by phase](../results/comparison/initial_visualizations_a0374104a527471cb73d1d8200067fab/08_success_rate_by_phase.png)
- [09 baseline recovery mean](../results/comparison/initial_visualizations_a0374104a527471cb73d1d8200067fab/09_baseline_recovery_mean.png)
- [10 baseline recovery p95](../results/comparison/initial_visualizations_a0374104a527471cb73d1d8200067fab/10_baseline_recovery_p95.png)
- [11 injection latency by http status](../results/comparison/initial_visualizations_a0374104a527471cb73d1d8200067fab/11_injection_latency_by_http_status.png)
- [12 recovery success](../results/comparison/initial_visualizations_a0374104a527471cb73d1d8200067fab/12_recovery_success.png)
