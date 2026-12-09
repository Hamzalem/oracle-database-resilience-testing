"""
Chaos Control Center
Scientific comparison of complementary experiments.
Offline analysis only.
"""

import json
import csv
import uuid
import hashlib
import statistics

from pathlib import Path
from datetime import datetime, timezone


ROOT = Path("results/comparison/complementary")

SOURCES = {
    "connection_timeout": (
        ROOT / "connection_timeout"
        / "combined_series_summary_e2cd26e8f1524414a9d227b490d6f1e3.json"
    ),
    "connection_pool_saturation": (
        ROOT / "connection_pool_saturation"
        / "combined_series_summary_056f724dc9424b9b9b2d85ca46ef1020.json"
    ),
}

PHASES = ("baseline", "injection", "recovery")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load(path):
    require(path.is_file(), f"Missing file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe(values):
    require(len(values) == 5, "Expected five repetitions")

    mean = statistics.mean(values)
    sd = statistics.stdev(values)

    return {
        "n": len(values),
        "mean": round(mean, 6),
        "median": round(statistics.median(values), 6),
        "sample_standard_deviation": round(sd, 6),
        "min": round(min(values), 6),
        "max": round(max(values), 6),
        "range": round(max(values) - min(values), 6),
        "coefficient_of_variation_pct": (
            round(sd / abs(mean) * 100, 6)
            if mean != 0 else None
        ),
    }


def change_percent(before, after):
    return round((after / before - 1) * 100, 6)


def audit_campaign(scenario, path):

    campaign = load(path)

    require(campaign["scenario"] == scenario, "Scenario mismatch")
    require(campaign["status"] == "validated", "Invalid campaign")

    require(
        campaign["successful_repetitions"] == 5,
        "Incomplete campaign"
    )

    repetitions = campaign["repetitions"]

    require(len(repetitions) == 5, "Unexpected repetition count")

    ids = set()

    for rep in repetitions:

        source = Path(rep["source"])

        require(
            sha256(source) == rep["sha256"],
            f"Source integrity failure: {source}"
        )

        report = load(source)

        require(report["status"] == "validated", "Invalid source")
        require(report["scenario"] == scenario, "Source scenario mismatch")

        require(
            report["summary"] == rep["summary"],
            "Source statistics mismatch"
        )

        identifier = report["experiment_id"]

        require(identifier == rep["experiment_id"], "ID mismatch")
        require(identifier not in ids, "Duplicate experiment ID")

        ids.add(identifier)

        if "backend_report" in rep:
            backend = Path(rep["backend_report"])

            require(
                sha256(backend) == rep["backend_sha256"],
                "Backend report integrity failure"
            )

    if scenario == "connection_timeout":
        incomplete = campaign["excluded_incomplete_attempt"]
        source = Path(incomplete["source"])

        require(
            sha256(source) == incomplete["sha256"],
            "Incomplete report integrity failure"
        )

    print(f"{scenario} : SOURCE INTEGRITY OK (5/5)")

    return campaign, ids


results = {}
comparison_rows = []
all_ids = set()

for scenario, path in SOURCES.items():

    campaign, ids = audit_campaign(scenario, path)

    require(not all_ids.intersection(ids), "Duplicate campaign IDs")

    all_ids.update(ids)

    summary = campaign["summary"]

    require(
        campaign["transport_errors"] == 0,
        "Transport errors detected"
    )

    phase_statistics = {}

    for phase in PHASES:

        values = [
            rep["summary"][phase]["mean_ms"]
            for rep in campaign["repetitions"]
        ]

        phase_statistics[phase] = {
            "pooled_request_statistics": summary[phase],
            "repetition_mean_statistics": describe(values),
            "repetition_means_ms": values,
        }

    paired_changes = []
    paired_differences = []
    repetition_results = []

    for number, rep in enumerate(
        campaign["repetitions"], start=1
    ):

        data = rep["summary"]

        baseline = data["baseline"]["mean_ms"]
        injection = data["injection"]["mean_ms"]
        recovery = data["recovery"]["mean_ms"]

        change = change_percent(baseline, recovery)
        difference = round(recovery - baseline, 6)

        paired_changes.append(change)
        paired_differences.append(difference)

        row = {
            "scenario": scenario,
            "repetition": number,
            "experiment_id": rep["experiment_id"],
            "baseline_mean_ms": baseline,
            "injection_mean_ms": injection,
            "recovery_mean_ms": recovery,
            "recovery_change_pct": change,
            "recovery_difference_ms": difference,
            "injection_slowdown_factor": round(
                injection / baseline, 6
            ),
        }

        repetition_results.append(row)
        comparison_rows.append(row)

    pooled_baseline = summary["baseline"]["mean_ms"]
    pooled_injection = summary["injection"]["mean_ms"]
    pooled_recovery = summary["recovery"]["mean_ms"]

    results[scenario] = {
        "source": path.as_posix(),
        "source_sha256": sha256(path),
        "validated_repetitions": 5,
        "total_requests": campaign["total_requests"],
        "http_200": campaign["http_200"],
        "http_503": campaign["http_503"],
        "transport_errors": campaign["transport_errors"],
        "recovery_success_percent": (
            summary["recovery"]["http_200"]
            / summary["recovery"]["requests"] * 100
        ),
        "phase_statistics": phase_statistics,
        "paired_recovery_changes_pct": paired_changes,
        "paired_recovery_difference_statistics_ms": (
            describe(paired_differences)
        ),
        "mean_paired_recovery_change_pct": round(
            statistics.mean(paired_changes), 6
        ),
        "pooled_recovery_mean_change_pct": change_percent(
            pooled_baseline, pooled_recovery
        ),
        "pooled_recovery_p95_change_pct": change_percent(
            summary["baseline"]["p95_ms"],
            summary["recovery"]["p95_ms"]
        ),
        "pooled_injection_slowdown_factor": round(
            pooled_injection / pooled_baseline, 6
        ),
        "repetitions": repetition_results,
    }

    if scenario == "connection_pool_saturation":
        results[scenario]["observed_saturation_span_s"] = describe(
            campaign["observed_saturation_spans_s"]
        )

    print(f"\n===== {scenario.upper()} =====")

    for phase, data in phase_statistics.items():

        stats = data["repetition_mean_statistics"]

        print(
            phase.upper(),
            "| Mean of run means:", stats["mean"],
            "| SD:", stats["sample_standard_deviation"],
            "| CV:", stats["coefficient_of_variation_pct"], "%"
        )

    print("Recovery changes (%):", paired_changes)
    print(
        "Pooled recovery mean change:",
        results[scenario]["pooled_recovery_mean_change_pct"], "%"
    )
    print(
        "Pooled recovery P95 change:",
        results[scenario]["pooled_recovery_p95_change_pct"], "%"
    )


total_requests = sum(
    r["total_requests"] for r in results.values()
)

total_200 = sum(r["http_200"] for r in results.values())
total_503 = sum(r["http_503"] for r in results.values())

require(total_requests == 1527, "Unexpected request total")
require(total_200 == 1497, "Unexpected HTTP 200 total")
require(total_503 == 30, "Unexpected HTTP 503 total")
require(len(all_ids) == 10, "Unexpected experiment count")

timeout_mean = (
    results["connection_timeout"]["phase_statistics"]
    ["injection"]["pooled_request_statistics"]["mean_ms"]
)

pool_mean = (
    results["connection_pool_saturation"]["phase_statistics"]
    ["injection"]["pooled_request_statistics"]["mean_ms"]
)

output = {
    "status": "validated",
    "created_at_utc": datetime.now(timezone.utc).isoformat(),
    "analysis_type": "descriptive_statistics",
    "validated_repetitions": 10,
    "total_requests": total_requests,
    "http_200": total_200,
    "http_503": total_503,
    "scenarios": results,
    "timeout_to_pool_injection_latency_ratio": round(
        timeout_mean / pool_mean, 6
    ),
    "limitations": [
        "Five repetitions per scenario on one local host.",
        "Concurrent probes are not independent observations.",
        "Run-level calculations use rounded source means.",
        "Host resources changed between repetitions.",
        "One incomplete timeout attempt is preserved separately.",
        "RAM preflight blocks occurred before injection.",
        "Initial campaigns use a different workload protocol.",
        "No causal inference or statistical significance claimed.",
        "Read-only workload does not establish write resilience.",
    ],
}

directory = (
    Path("results/comparison")
    / f"complementary_statistics_{uuid.uuid4().hex}"
)

directory.mkdir(parents=True, exist_ok=False)

json_path = directory / "statistical_comparison.json"
csv_path = directory / "repetition_comparison.csv"

with json_path.open("x", encoding="utf-8") as file:
    json.dump(output, file, indent=2, allow_nan=False)

with csv_path.open("x", encoding="utf-8", newline="") as file:
    writer = csv.DictWriter(
        file,
        fieldnames=list(comparison_rows[0])
    )
    writer.writeheader()
    writer.writerows(comparison_rows)

print("\n===== FINAL STATISTICAL COMPARISON =====")
print("Validated repetitions :", len(all_ids))
print("Total requests        :", total_requests)
print("HTTP 200              :", total_200)
print("HTTP 503              :", total_503)
print(
    "Timeout / Pool ratio  :",
    output["timeout_to_pool_injection_latency_ratio"]
)
print("JSON report           :", json_path)
print("CSV report            :", csv_path)

print("\nSTATISTICAL COMPARISON : PASSED")
print("No HTTP request performed.")
print("No failure injection performed.")

