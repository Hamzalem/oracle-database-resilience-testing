"""
Chaos Control Center
Secure complementary pool experiment orchestration.
Default execution: offline self-tests only.
"""

import json
import time
import uuid
import threading

from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from scripts import ccc_pool_complementary as engine
from scripts import ccc_timeout_complementary as moteur


# ==========================================
# EXPERIMENT LAUNCH
# ==========================================

def launch_pool():
    return moteur.appeler(
        "/lab/pool/start",
        method="POST",
        confirmation="START_LOCAL_POOL"
    )


def record_error(report, stage, error):
    report["errors"].append({
        "stage": stage,
        "type": type(error).__name__,
        "message": str(error),
        "http_detail": getattr(error, "lab_detail", None),
    })


# ==========================================
# CONCURRENT ORCHESTRATION
# ==========================================

def collect_fault(
    report,
    launch=launch_pool,
    sampler=engine.sample_pool,
    probe=moteur.mesurer,
    interval=0.25,
    monitor_limit=30,
):
    samples = report["pool_samples"]
    observations = report["observations"]

    probes = []
    collected = []

    deadline = time.monotonic() + monitor_limit

    with ThreadPoolExecutor(max_workers=4) as executor:

        launch_future = executor.submit(launch)

        report["launch_submitted"] = True

        try:
            while True:

                if time.monotonic() >= deadline:
                    raise RuntimeError(
                        "Pool monitoring deadline exceeded"
                    )

                sample = sampler()
                samples.append(sample)

                if sample["stop_requested"]:
                    raise RuntimeError(
                        "Pool stop requested"
                    )

                if (
                    not probes
                    and not launch_future.done()
                    and sample["busy"] == engine.POOL_MAX
                ):
                    print("Pool saturation : CONFIRMED (5/5)")

                    for _ in range(engine.CONCURRENCY):
                        probes.append(
                            executor.submit(probe, "pending")
                        )

                    print("Concurrent probes : SUBMITTED")

                if (
                    launch_future.done()
                    and all(f.done() for f in probes)
                ):
                    break

                time.sleep(interval)

        except Exception as error:
            record_error(report, "monitoring", error)

        finally:
            # Preserve the launch response even if monitoring fails.
            try:
                report["launch_response"] = (
                    launch_future.result()
                )

            except Exception as error:
                record_error(report, "launch", error)

            # Preserve completed probes even after an error.
            for future in probes:
                try:
                    row = future.result()
                    observations.append(row)
                    collected.append(row)

                except Exception as error:
                    record_error(report, "probe", error)

    for row in collected:
        row["phase"] = engine.classify_probe(row, samples)

        print(
            row["phase"].upper(),
            "| HTTP", row["status"],
            "|", row["response_time_ms"], "ms"
        )

    report["submitted_probes"] = len(probes)
    report["collected_probes"] = len(collected)

    engine.require(
        not report["errors"],
        "Fault orchestration reported errors"
    )

    engine.require(
        len(collected) == engine.CONCURRENCY,
        "Incomplete concurrent probes"
    )


# ==========================================
# BACKEND EVIDENCE VALIDATION
# ==========================================

def verify_backend(report):
    result = report["launch_response"]

    engine.require(
        result["scenario"] == engine.SCENARIO,
        "Unexpected scenario"
    )

    engine.require(
        result["schema"] == "LOGISTIQUE_LOAD_TEST",
        "Unexpected Oracle schema"
    )

    engine.require(
        result["status"] == "completed",
        "Backend experiment not completed"
    )

    engine.require(
        result["workers"] == 5,
        "Unexpected worker count"
    )

    engine.require(
        result["pool_max_configured"] == 5,
        "Unexpected pool capacity"
    )

    engine.require(
        result["hold_seconds_configured"] == 8,
        "Unexpected hold duration"
    )

    engine.require(
        result["pool_busy_after"] == 0,
        "Connections still occupied"
    )

    engine.require(
        not result["stop_requested"],
        "Experiment cancelled"
    )

    engine.require(
        not result["monitoring_errors"],
        "Backend monitoring errors"
    )

    monitoring = result["monitoring"]

    engine.require(
        monitoring["saturation_detected"] is True,
        "No internal saturation evidence"
    )

    engine.require(
        monitoring["peak_busy"] == 5,
        "Internal saturation peak mismatch"
    )

    engine.require(
        monitoring["peak_utilization_pct"] == 100,
        "Unexpected utilization peak"
    )

    workers = result["results"]

    engine.require(
        sorted(w["connection"] for w in workers)
        == [1, 2, 3, 4, 5],
        "Invalid worker identifiers"
    )

    engine.require(
        all(
            w["acquired"] is True
            and w["released"] is True
            and w["status"] == "completed"
            and not w["release_failed"]
            and not w["cancelled"]
            for w in workers
        ),
        "Worker lifecycle validation failed"
    )

    samples = result["pool_samples"]

    engine.require(
        bool(samples),
        "Missing internal monitoring samples"
    )

    engine.require(
        samples[-1]["event"] == "final"
        and samples[-1]["pool_busy"] == 0,
        "Invalid final pool sample"
    )

    experiment_id = uuid.UUID(
        result["experiment_id"]
    ).hex

    expected = (
        Path("results/experiments")
        / f"pool_{experiment_id}.json"
    ).resolve()

    actual = Path(result["result_file"]).resolve()

    engine.require(
        actual == expected,
        "Unexpected backend report path"
    )

    engine.require(
        actual.is_file(),
        "Backend report missing"
    )

    saved = json.loads(
        actual.read_text(encoding="utf-8")
    )

    expected_content = {
        key: value
        for key, value in result.items()
        if key != "result_file"
    }

    engine.require(
        saved == expected_content,
        "Backend report content mismatch"
    )

    report["experiment_id"] = experiment_id
    report["backend_report"] = result["result_file"]

    print("Internal saturation evidence : OK")
    print("Five workers released : OK")
    print("Backend report integrity : OK")


# ==========================================
# COMPLETE REPETITION
# ==========================================

def run_one():

    engine.verify_safety(enabled=True)
    engine.verify_ram()

    directory = engine.ROOT / uuid.uuid4().hex

    directory.mkdir(parents=True, exist_ok=False)

    output = directory / "run_01.json"

    report = {
        "scenario": engine.SCENARIO,
        "status": "incomplete",
        "started_at_utc": engine.utc_now(),
        "concurrency": engine.CONCURRENCY,
        "launch_submitted": False,
        "observations": [],
        "pool_samples": [],
        "errors": [],
        "automatic_retry": False,
    }

    try:
        print("\n=== POOL BASELINE ===")

        engine.normal_workload(
            "baseline",
            engine.BASELINE_SECONDS,
            report["observations"]
        )

        engine.verify_safety(enabled=True)

        report["ram_before_injection_gb"] = (
            engine.verify_ram()
        )

        print("\n=== POOL INJECTION ===")

        collect_fault(report)

        verify_backend(report)

        report["post_injection_safety"] = (
            engine.verify_safety(enabled=True)
        )

        print("\n=== POOL RECOVERY ===")

        engine.normal_workload(
            "recovery",
            engine.RECOVERY_SECONDS,
            report["observations"]
        )

        report["final_safety"] = (
            engine.verify_safety(enabled=True)
        )

        probes = [
            r for r in report["observations"]
            if r["phase"] in (
                "injection", "transition", "pending"
            )
        ]

        engine.require(
            len(probes) == 3,
            "Unexpected probe count"
        )

        engine.require(
            all(
                r["status"] in (200, 503)
                and not r.get("transport_error")
                for r in probes
            ),
            "Unexpected probe response"
        )

        engine.require(
            all(
                r["phase"] == "injection"
                for r in probes
            ),
            "Insufficient saturation evidence"
        )

        report["expected_http503_observed"] = (
            sum(r["status"] == 503 for r in probes)
        )

        report["expected_pattern_matched"] = (
            report["expected_http503_observed"] == 3
        )

        report["status"] = "validated"

    except BaseException as error:
        record_error(report, "repetition", error)
        raise

    finally:
        if report["launch_submitted"]:
            try:
                report["last_safety_check"] = (
                    engine.verify_safety(enabled=True)
                )
            except Exception as error:
                record_error(report, "final_safety", error)
                report["status"] = "incomplete"

        report["finished_at_utc"] = engine.utc_now()

        report["summary"] = {
            phase: engine.statistics_for([
                r for r in report["observations"]
                if r["phase"] == phase
            ])
            for phase in (
                "baseline",
                "injection",
                "transition",
                "recovery",
                "pending",
            )
        }

        with output.open("x", encoding="utf-8") as file:
            json.dump(
                report,
                file,
                indent=2,
                allow_nan=False
            )

        print("\n=== POOL RUN SUMMARY ===")
        print(json.dumps(report["summary"], indent=2))
        print("Report :", output)
        print("Status :", report["status"])

    engine.require(
        report["status"] == "validated",
        "Final validation failed"
    )

    return output


# ==========================================
# OFFLINE ORCHESTRATION TESTS
# ==========================================

def empty_report():
    return {
        "launch_submitted": False,
        "pool_samples": [],
        "observations": [],
        "errors": [],
    }


def self_test():

    started = threading.Event()
    released = threading.Event()

    probe_end_times = []
    lock = threading.Lock()

    def fake_launch():
        started.set()

        engine.require(
            released.wait(timeout=5),
            "Simulation deadline exceeded"
        )

        return {"status": "simulated"}

    def fake_sampler():
        before = time.monotonic()

        with lock:
            finished = (
                len(probe_end_times) == 3
                and before >= max(probe_end_times)
            )

        busy = (
            5 if started.is_set()
            and not released.is_set()
            else 0
        )

        sample = {
            "before": before,
            "after": time.monotonic(),
            "busy": busy,
            "opened": busy,
            "stop_requested": False,
        }

        if finished and busy == 5:
            released.set()

        return sample

    def fake_probe(phase):
        before = time.monotonic()

        time.sleep(0.04)

        after = time.monotonic()

        with lock:
            probe_end_times.append(after)

        return {
            "phase": phase,
            "status": 503,
            "started_monotonic": before,
            "finished_monotonic": after,
            "response_time_ms": (after - before) * 1000,
            "transport_error": None,
        }

    report = empty_report()

    collect_fault(
        report,
        launch=fake_launch,
        sampler=fake_sampler,
        probe=fake_probe,
        interval=0.01,
        monitor_limit=6,
    )

    engine.require(
        len(report["observations"]) == 3,
        "Simulation probe count mismatch"
    )

    engine.require(
        all(
            r["phase"] == "injection"
            for r in report["observations"]
        ),
        "Simulation classification mismatch"
    )

    print("Concurrent orchestration : OK")
    print("Single batch of three probes : OK")
    print("Saturation classification : OK")

    # Simulate monitoring failure before probe submission.
    failed = empty_report()

    def broken_sampler():
        raise RuntimeError("Simulated monitoring error")

    def forbidden_probe(phase):
        raise AssertionError(
            "Probe must not be submitted"
        )

    try:
        collect_fault(
            failed,
            launch=lambda: {"status": "simulated"},
            sampler=broken_sampler,
            probe=forbidden_probe,
        )

    except RuntimeError:
        pass

    engine.require(
        len(failed["errors"]) == 1,
        "Expected monitoring error not preserved"
    )

    engine.require(
        failed["submitted_probes"] == 0,
        "Unsafe probe submission"
    )

    engine.require(
        failed["launch_response"]["status"] == "simulated",
        "Launch evidence lost"
    )

    print("Monitoring failure protection : OK")
    print("Launch evidence preservation : OK")

    print("\nPOOL ORCHESTRATION SELF-TEST : PASSED")
    print("No real HTTP request performed.")
    print("No failure injection performed.")


if __name__ == "__main__":
    self_test()
