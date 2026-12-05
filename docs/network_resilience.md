# Network Resilience and Independent Recovery

## 1. Objective

Protect the three controlled network failure scenarios:

- Network Latency
- Network Disconnection
- Connection Timeout

All experiments are restricted to the local laboratory
and the LOGISTIQUE_LOAD_TEST Oracle schema.

## 2. Common safety architecture

The recovery architecture includes:

- Independent Python watchdog processes.
- Base Python interpreter instead of the virtual environment launcher.
- Standard input redirected to DEVNULL.
- Persistent recovery authorization.
- Shared interprocess coordination lock.
- Scenario-specific recovery operations.
- Emergency Stop.
- Independent Windows scheduled recovery task.
- Explicit closure and manifest archival.

## 3. Main components

| Component | Responsibility |
|---|---|
| scripts/ccc_network_policy.py | Shared recovery decision policy |
| scripts/ccc_network_rescue.py | Persistent authorization and recovery engine |
| scripts/ccc_network_rescue_silent.py | Silent Windows recovery launcher |
| backend/lab_network_protection.py | Protected injection and closure |
| backend/lab_experiment_controls.py | Experiment authorization and recovery status |
| backend/lab_experiment_guard.py | Mutual exclusion and pending recovery protection |

## 4. Scenario-specific recovery

| Scenario | Nominal duration | Recovery operation |
|---|---:|---|
| Network Latency | 30 s | Remove the authorized latency toxic |
| Network Disconnection | 15 s | Enable the authorized Oracle proxy |
| Connection Timeout | 15 s | Remove the authorized timeout toxic |

Unexpected proxy configurations and unknown toxics are refused.

## 5. Persistent recovery manifest

The historical filename is retained for compatibility:

results/watchdog/network_latency.rescue.json

The manifest identifies the experiment, scenario,
expected toxic, injection intent and authorization timestamp.

Only one active network recovery authorization is permitted.

The manifest remains present until explicit closure.
Closure requires a restored proxy and successful Oracle verification.

## 6. Independent Windows recovery

Scheduled task: CCC-Network-Rescue

- Execution interval: one minute.
- Recovery security delay: 45 seconds after authorization.
- Silent execution using Pythonw.
- Independent of the FastAPI process.
- Recovery operations coordinated through the shared lock.

The recovery task does not automatically archive the manifest.

## 7. Experimental results

### 7.1 Normal watchdog restoration

| Scenario | Observed fault duration | Result |
|---|---:|---|
| Network Latency | 30.638 s | Passed |
| Network Disconnection | 15.860 s | Passed |
| Connection Timeout | 15.958 s | Passed |

### 7.2 Recovery after watchdog termination

| Scenario | Observed recovery after termination | Result |
|---|---:|---|
| Network Latency | 98.340 s | Passed |
| Network Disconnection | 86.843 s | Passed |
| Connection Timeout | 47.564 s | Passed |

All three scenarios were automatically restored
without manual proxy restoration following watchdog termination.

The measured durations are observations from individual experiments.
They are not guaranteed recovery objectives.

### 7.3 Validation results

| Validation group | Result |
|---|---:|
| Background launcher tests | 2/2 |
| Common recovery policy | 25/25 |
| Common recovery engine | 24/24 |
| Latency regression tests | 10/10 |
| Watchdog coordination | 10/10 |
| Injection protection | 14/14 |
| Closure API | 14/14 |
| Integrated HTTP validation | 14/14 |
| Scheduled recovery rehearsals | 2/2 |

These checks include simulated tests and integrated tests.
They are not all real failure injections.

## 8. Closure endpoints

POST /lab/latency/close/{experiment_id}

POST /lab/disconnection/close/{experiment_id}

POST /lab/timeout/close/{experiment_id}

Closure requires local access and scenario-specific confirmation.

## 9. Experimental evidence

### Network Disconnection

- results/experiments/disconnection_validation_1ec2d527263d4ae293661e273cc1971a.json
- results/experiments/disconnection_rescue_validation_ce06a09163924245abbeaa3e98f94c4e.json

### Connection Timeout

- results/experiments/timeout_validation_802d47c969e045bc8c67b1b532c689d5.json
- results/experiments/timeout_rescue_validation_5c1fb1175df34e7d9e0a978078880112.json

### Network Latency

See docs/network_latency_recovery.md and its associated reports.

## 10. Limitations

- Complete Windows or Docker failure was not tested.
- Scheduled recovery depends on Windows task execution,
  Docker availability and access to Toxiproxy.
- Observed recovery durations are not guaranteed RTOs.
- Emergency Stop during an active fault under the new
  common architecture has not yet been validated.
- Toxiproxy initialization after a full host restart
  remains an operational consideration.
- The Oracle Shutdown rescue task is temporarily disabled.
  It must be restored before further shutdown experiments.
- HTTP performance and application-level recovery
  require separate monitoring campaigns.

## 11. Final laboratory state

Validation date: 2026-12-05.

All five laboratory services were healthy.
No network fault or active recovery manifest remained.
All five failure injections were disabled.
Emergency Stop remained available.
