# Network Latency — Watchdog Recovery and Monitoring

## 1. Incident and scope

On 4 December 2026, a controlled network-latency experiment left the Toxiproxy fault active after the primary Python watchdog exited prematurely. Manual Emergency Stop restored the proxy. The watchdog log contained only `WATCHDOG_READY`.

Local Windows process tests reproduced exit code `3221225786` (`0xC000013A`, STATUS_CONTROL_C_EXIT) when the virtual-environment Python executable was used with detached process flags. The base Python interpreter completed the equivalent tests. The underlying source of the console-control event was not established.

All experiments are restricted to the local laboratory, proxy `oracle-proxy`, upstream `oracle-lab:1521`, and Oracle schema `LOGISTIQUE_LOAD_TEST` through `127.0.0.1:21521/FREEPDB1`. No Oracle container shutdown or database write workload was performed in the latency campaign.

## 2. Recovery design

- Primary watchdog: base Python interpreter, detached process, standard input redirected to DEVNULL; READY handshake and nominal 30-second watchdog timer.
- Independent Windows rescue: `CCC-Network-Rescue`, scheduled every 60 seconds, with a 45-second safety delay measured from manifest arming. A `pythonw.exe` launcher runs the rescue silently and records its exit status.
- Persistent authorization: `results/watchdog/network_latency.rescue.json` identifies the experiment and authorized toxic. The injection authorization is time-limited, and an unresolved manifest blocks new experiment starts.
- Conditional restoration: the rescue verifies the proxy identity and expected toxic before attempting removal. Unknown faults are refused by this targeted rescue.
- Coordination: a shared Windows interprocess file lock serializes the protected latency injection and recovery operations. Emergency Stop also uses this lock; the backend uses cancellation tokens and operation locks to coordinate requests.
- Preflight: `scripts/ccc_network_check_rescue.ps1` verifies task configuration, executable, recent successful execution, next execution and indefinite repetition. Temporary scheduler inconsistencies are retried for up to eight seconds.
- Closure: `POST /lab/latency/close/{experiment_id}` requires local access, the expected origin and `X-Lab-Confirm: CLOSE_LOCAL_LATENCY`. The backend checks watchdog state and Oracle health; the rescue module checks the manifest, elapsed safety delay and clean proxy before archiving it.

Relevant implementation files: `backend/lab_latency.py`, `backend/lab_safety.py`, `backend/lab_experiment_guard.py`, `backend/lab_experiment_controls.py`, the other experiment controllers, `scripts/ccc_latency_watchdog.py`, `scripts/ccc_network_rescue.py`, `scripts/ccc_network_rescue_silent.py`, and `scripts/ccc_network_check_rescue.ps1`.

## 3. Validation on 5 December 2026

| Test | Result |
| --- | --- |
| Windows rescue preflight | 17/17 passed |
| Backend integration checks | 5 checks passed |
| Recovery coordination and closure | 8/8 simulated checks passed |
| Primary watchdog coordination | 5/5 simulated checks passed |
| Protected injection | 6/6 simulated checks passed |
| Emergency Stop coordination | 4/4 simulated checks passed |
| Real Windows interprocess lock | 4/4 passed, including release after process termination |
| Closure API logic | 6/6 simulated checks passed |
| Integrated HTTP backend | 9/9 passed with injections disabled |
| Scheduled rescue rehearsal | Passed without a fault; manifest archived via API |
| Normal real latency recovery | Passed; 30.638 s observed fault duration |
| Real recovery after watchdog termination | Passed; 98.34 s observed after watchdog termination, without manual restoration |

Normal recovery experiment: `274e324fdce242d393be297d132814c1`.
Independent rescue experiment: `4a167ba4b5ec4470aa508e0c59d43d70`.
The scheduled rescue reported `wait` at 19:34:20 UTC and `restored` at 19:35:20 UTC. Both experiments ended with a healthy laboratory and an archived manifest.

Evidence:

- [Normal watchdog recovery report](../results/experiments/latency_validation_93f349123b3741e3876c33164829f92b.json)
- [Independent rescue report](../results/experiments/network_rescue_validation_19d21c013fac4808a6eef8e60d9a9be2.json)

## 4. Performance campaign

A read-only workload against `GET /inventory` was measured before, during and after a 150 ms downstream latency toxic, with approximately 30-second baseline and recovery phases and a nominal 30-second primary watchdog timer.

| Metric | Baseline | Injection | Recovery |
| --- | ---: | ---: | ---: |
| Requests | 26 | 13 | 27 |
| HTTP success | 100% | 100% | 100% |
| Mean (ms) | 54.033 | 1085.239 | 23.777 |
| Median (ms) | 19.855 | 1080.433 | 20.813 |
| P95 (ms) | 31.166 | 1115.365 | 40.543 |
| Max (ms) | 885.097 | 1115.365 | 40.960 |
| Errors | 0 | 0 | 0 |

A transition request (722.441 ms, HTTP 200) is excluded from phase statistics. Including it, all 67 observed requests returned HTTP 200. Mean response time increased approximately 20.1 times during injection. The initial 885.097 ms baseline observation strongly influences the baseline mean; the median provides a complementary comparison. Recovery response times returned close to baseline. No claim is made about the cause of the first slow request.

The P95 values are empirical nearest-rank estimates from small samples. These results apply to this workload and are not a general availability guarantee.

## 5. Grafana and Prometheus evidence

- [Campaign JSON](../results/grafana/network_latency/campaign_08dab35382854db283c1d985c30a2bce.json)
- [Grafana screenshot](../results/grafana/screenshots/network_latency_campaign.png)
- [Prometheus query exports](../results/grafana/network_latency/)
- Observation window: `2026-12-05T19:36:42.581Z` to `2026-12-05T19:39:17.979Z`.

All eight query exports succeeded. Six returned series (122 exported points in total); the two Orders panels returned no series, consistent with the read-only inventory workload. Grafana showed continuous FastAPI scrape availability, 100% HTTP success when traffic was present, no observed Inventory 5xx errors, and increased mean and P95 response time during the campaign. The five-minute rolling windows and histogram aggregation smooth the short perturbation; direct HTTP measurements are used for the phase comparison. A successful scrape is not equivalent to end-to-end application availability.

## 6. Safe operating state and limitations

After the campaign, FastAPI was restarted with all injection flags disabled and Emergency Stop enabled. The reported experiment state was idle with no pending network manifest or recovery. The source-level `LIVE_NETWORK_LATENCY_ENABLED` remains `False`; the real experiments used a temporary in-process activation.

The independent network rescue depends on Windows Task Scheduler, the available local Python interpreter and a functioning Toxiproxy API. The measured recovery times are observations, not guaranteed upper bounds. Full Windows or Docker outages were not tested here. The modified Emergency Stop coordination was tested in simulation, not in a separate real concurrent cancellation campaign. The watchdog-launcher correction has not been independently demonstrated for the other network scenarios. The Oracle Shutdown rescue task is temporarily disabled to avoid console popups; re-enable and validate it before any Oracle Shutdown experiment.

Local scheduler setup is machine-specific. Source publication does not itself install or configure the Windows task on another machine. Keep the runtime watchdog directory, credentials, database dumps and unrelated local results out of the publication.
