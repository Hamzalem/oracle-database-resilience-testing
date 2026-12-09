"""
Chaos Control Center
Complementary Connection Pool Saturation experiments.
Local laboratory only.
"""

import ctypes
import json
import math
import statistics
import time
import uuid

from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, build_opener, ProxyHandler

from scripts import ccc_timeout_complementary as moteur


SCENARIO = "connection_pool_saturation"

ROOT = Path("results/comparison/complementary") / SCENARIO

CONCURRENCY = 3
BASELINE_SECONDS = 30
RECOVERY_SECONDS = 30
BATCH_PAUSE_SECONDS = 1
MONITOR_INTERVAL_SECONDS = 0.25

POOL_MAX = 5
POOL_WAIT_MS = 3000
HOLD_SECONDS = 8

MIN_AVAILABLE_RAM_GB = 1.0


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


# HOST MEMORY SAFETY

class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", ctypes.c_ulong),
        ("load", ctypes.c_ulong),
        ("total_phys", ctypes.c_ulonglong),
        ("avail_phys", ctypes.c_ulonglong),
        ("total_page", ctypes.c_ulonglong),
        ("avail_page", ctypes.c_ulonglong),
        ("total_virtual", ctypes.c_ulonglong),
        ("avail_virtual", ctypes.c_ulonglong),
        ("avail_extended", ctypes.c_ulonglong),
    ]


def available_ram():
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)

    require(
        ctypes.windll.kernel32.GlobalMemoryStatusEx(
            ctypes.byref(status)
        ),
        "Memory measurement failed"
    )

    return status.avail_phys / 1024**3


def verify_ram():
    ram = available_ram()

    print(f"Available RAM: {ram:.3f} GB")

    require(
        ram >= MIN_AVAILABLE_RAM_GB,
        "Insufficient available RAM"
    )

    return round(ram, 3)


# LOCAL HTTP OBSERVATION

def local_get(port, path, timeout=2):
    require(port in (8001, 8474), "Unauthorized port")

    request = Request(
        f"http://127.0.0.1:{port}{path}",
        headers={
            "Origin": "http://127.0.0.1:5500",
            "User-Agent": "CCC-Local-Lab"
        }
    )

    opener = build_opener(ProxyHandler({}))

    with opener.open(request, timeout=timeout) as response:
        return json.load(response)


def verify_proxy():
    proxies = local_get(8474, "/proxies")

    require(
        set(proxies) == {"oracle-proxy"},
        "Unexpected proxy configuration"
    )

    proxy = proxies["oracle-proxy"]

    require(proxy["enabled"] is True, "Proxy disabled")
    require(not proxy["toxics"], "Active network toxic")
    require(
        proxy["listen"] == "[::]:21521",
        "Unexpected proxy listener"
    )
    require(
        proxy["upstream"] == "oracle-lab:1521",
        "Unexpected proxy upstream"
    )


# SAFETY PRECONDITIONS

def verify_safety(enabled=False):
    health = moteur.appeler("/lab/health")
    controls = moteur.appeler("/lab/experiment-controls")
    pool = moteur.appeler("/lab/pool/status")

    require(
        health["lab_status"] == "healthy",
        "Lab unavailable"
    )

    require(health["active_faults"] == 0, "Active fault")

    require(
        len(health["services"]) == 5
        and all(
            s["status"] == "healthy"
            for s in health["services"].values()
        ),
        "Unhealthy service"
    )

    require(
        controls["emergency_stop_enabled"] is True,
        "Emergency Stop disabled"
    )

    for key in (
        "network_latency_enabled",
        "network_disconnection_enabled",
        "network_timeout_enabled",
        "oracle_shutdown_enabled",
        "oracle_shutdown_active",
        "network_manifest_pending",
        "network_recovery_required",
        "experiment_active",
    ):
        require(not controls[key], f"Unsafe state: {key}")

    require(
        controls["network_recovery_state"] == "idle",
        "Recovery not idle"
    )

    require(
        controls["connection_pool_saturation_enabled"] == enabled,
        "Unexpected pool authorization"
    )

    expected = {
        "pool_min": 1,
        "pool_max": POOL_MAX,
        "pool_busy": 0,
        "wait_timeout_ms": POOL_WAIT_MS,
        "hold_seconds": HOLD_SECONDS,
        "stop_requested": False,
        "execution_enabled": enabled,
    }

    for key, value in expected.items():
        require(
            pool[key] == value,
            f"Unexpected pool state: {key}"
        )

    require(
        1 <= pool["pool_opened"] <= POOL_MAX,
        "Unexpected number of opened connections"
    )

    verify_proxy()

    return {
        "health": health,
        "controls": controls,
        "pool": pool,
    }


# READ-ONLY WORKLOAD

def normal_workload(phase, duration, observations):
    deadline = time.monotonic() + duration

    with ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
        while time.monotonic() < deadline:

            futures = [
                executor.submit(moteur.mesurer, phase)
                for _ in range(CONCURRENCY)
            ]

            batch = []

            for future in futures:
                row = future.result()
                observations.append(row)
                batch.append(row)

                print(
                    phase.upper(),
                    "| HTTP", row["status"],
                    "|", row["response_time_ms"], "ms"
                )

            require(
                all(
                    r["status"] == 200
                    and not r.get("transport_error")
                    for r in batch
                ),
                f"{phase} workload failed"
            )

            time.sleep(BATCH_PAUSE_SECONDS)


# EXTERNAL POOL MONITORING

def sample_pool():
    before = time.monotonic()

    pool = local_get(8001, "/lab/pool/status")

    after = time.monotonic()

    require(pool["pool_max"] == POOL_MAX, "Pool changed")
    require(pool["execution_enabled"], "Pool disabled")

    return {
        "timestamp_utc": utc_now(),
        "before": before,
        "after": after,
        "busy": pool["pool_busy"],
        "opened": pool["pool_opened"],
        "ram_gb": round(available_ram(), 3),
        "stop_requested": pool["stop_requested"],
    }


def classify_probe(probe, samples):
    start = probe["started_monotonic"]
    end = probe["finished_monotonic"]

    previous = [
        (index, sample)
        for index, sample in enumerate(samples)
        if sample["after"] <= start
    ]

    following = [
        (index, sample)
        for index, sample in enumerate(samples)
        if sample["before"] >= end
    ]

    if not previous or not following:
        return "transition"

    first = previous[-1][0]
    last = following[0][0]

    if all(
        s["busy"] == POOL_MAX
        and not s["stop_requested"]
        for s in samples[first:last + 1]
    ):
        return "injection"

    return "transition"


# DESCRIPTIVE STATISTICS

def statistics_for(rows):
    values = sorted(
        float(r["response_time_ms"])
        for r in rows
    )

    result = {
        "requests": len(rows),
        "http_200": sum(r["status"] == 200 for r in rows),
        "http_503": sum(r["status"] == 503 for r in rows),
        "transport_errors": sum(
            bool(r.get("transport_error"))
            for r in rows
        ),
    }

    if values:
        result.update({
            "mean_ms": round(statistics.mean(values), 3),
            "median_ms": round(statistics.median(values), 3),
            "p95_ms": values[math.ceil(0.95 * len(values)) - 1],
            "min_ms": values[0],
            "max_ms": values[-1],
        })

    return result


# OFFLINE VALIDATION

def self_test():
    saturated = [
        {
            "before": 1.0,
            "after": 1.1,
            "busy": 5,
            "stop_requested": False,
        },
        {
            "before": 3.0,
            "after": 3.1,
            "busy": 5,
            "stop_requested": False,
        },
        {
            "before": 5.0,
            "after": 5.1,
            "busy": 5,
            "stop_requested": False,
        },
    ]

    probe = {
        "started_monotonic": 2.0,
        "finished_monotonic": 4.0,
    }

    require(
        classify_probe(probe, saturated) == "injection",
        "Saturation classification failed"
    )

    print("Confirmed saturation classification : OK")

    transition = [dict(s) for s in saturated]
    transition[1]["busy"] = 4

    require(
        classify_probe(probe, transition) == "transition",
        "Transition classification failed"
    )

    print("Transition classification : OK")

    require(
        classify_probe(probe, saturated[:1]) == "transition",
        "Missing evidence classification failed"
    )

    print("Missing evidence protection : OK")

    rows = [
        {
            "status": 503,
            "response_time_ms": value,
            "transport_error": None,
        }
        for value in (3000, 3100, 3200)
    ]

    stats = statistics_for(rows)

    require(stats["requests"] == 3, "Count mismatch")
    require(stats["http_503"] == 3, "HTTP count mismatch")
    require(stats["mean_ms"] == 3100, "Mean mismatch")
    require(stats["median_ms"] == 3100, "Median mismatch")
    require(stats["p95_ms"] == 3200, "P95 mismatch")

    print("Statistical calculations : OK")

    ram = available_ram()

    require(ram > 0, "Memory reader failed")

    print(f"Memory reader : OK ({ram:.3f} GB)")

    print("\nPOOL ENGINE SELF-TEST : PASSED")
    print("No failure injection performed.")


if __name__ == "__main__":
    self_test()
