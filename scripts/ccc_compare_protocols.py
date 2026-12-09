"""
Chaos Control Center
Descriptive comparison of initial and complementary protocols.
Offline analysis only.
"""

import json
import csv
import uuid
import hashlib
import math

from pathlib import Path
from datetime import datetime, timezone


ROOT = Path("results/comparison")

INITIAL_JSON = ROOT / "resilience_analysis_v2.json"
INITIAL_CSV = ROOT / "resilience_analysis_v2.csv"

COMPLEMENTARY = (
    ROOT
    / "complementary_statistics_be9e4bb7a61d422f87580661f0df9f59"
    / "statistical_comparison.json"
)

FIGURE_DIRECTORIES = [
    ROOT / "scientific_visualizations_4e04565059a644bda982ccf88bc9f868",
    ROOT / "initial_visualizations_a0374104a527471cb73d1d8200067fab",
]

SCENARIOS = {
    "connection_timeout": "connection_timeout",
    "pool_saturation": "connection_pool_saturation",
}

PHASES = ("baseline", "injection", "recovery")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load(path):
    require(path.is_file(), f"Missing file: {path}")
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def sha256(path):
    require(path.is_file(), f"Missing file: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evidence(path):
    return {
        "file": path.as_posix(),
        "sha256": sha256(path),
    }


# Validate source files.

require(
    sha256(INITIAL_JSON) ==
    "2a00d39d728a447f066e69ddb76098c20266dd04a9304d76166560f9c16d7e48",
    "Initial JSON integrity failure"
)

require(
    sha256(INITIAL_CSV) ==
    "c38bd04fb39d92b3a7ca4df2a80eec0316872c16236650ec1342d138fba2d1c4",
    "Initial CSV integrity failure"
)

initial = load(INITIAL_JSON)
complementary = load(COMPLEMENTARY)

require(
    complementary["status"] == "validated",
    "Invalid complementary statistics"
)

require(
    initial["totals"]["requests"] == 352,
    "Unexpected initial request total"
)

require(
    complementary["total_requests"] == 1527
    and complementary["validated_repetitions"] == 10,
    "Unexpected complementary totals"
)

for scenario in complementary["scenarios"].values():

    require(
        sha256(Path(scenario["source"]))
        == scenario["source_sha256"],
        "Consolidated campaign integrity failure"
    )

print("Scientific sources : INTEGRITY OK")


# Audit both visualization manifests.

figure_count = 0
figure_exports = 0
manifests = []

for directory in FIGURE_DIRECTORIES:

    manifest_path = directory / "manifest.json"
    manifest = load(manifest_path)

    require(
        manifest["status"] == "validated",
        "Invalid figure manifest"
    )

    require(
        manifest["figure_count"] == 6
        and len(manifest["files"]) == 12,
        "Unexpected figure count"
    )

    for entry in manifest["files"]:

        path = directory / entry["file"]

        require(
            path.is_file(),
            f"Missing figure: {path}"
        )

        require(
            path.stat().st_size == entry["size_bytes"],
            f"Figure size mismatch: {path}"
        )

        require(
            sha256(path) == entry["sha256"],
            f"Figure integrity failure: {path}"
        )

        figure_exports += 1

    if "sources" in manifest:

        for source in manifest["sources"]:

            require(
                sha256(Path(source["file"]))
                == source["sha256"],
                "Initial visualization source mismatch"
            )

    else:

        require(
            sha256(Path(manifest["source"]))
            == manifest["source_sha256"],
            "Complementary visualization source mismatch"
        )

    figure_count += manifest["figure_count"]
    manifests.append(evidence(manifest_path))

    print(directory.name, ": INTEGRITY OK")


require(
    figure_count == 12 and figure_exports == 24,
    "Unexpected visualization totals"
)


# Load initial statistics by HTTP response status.

with INITIAL_CSV.open(
    encoding="utf-8-sig",
    newline=""
) as file:

    source_rows = list(
        csv.DictReader(file, delimiter=";")
    )

require(len(source_rows) == 81, "CSV row mismatch")

index = {}

for row in source_rows:

    if row["scope"] != "campaign_phase":
        continue

    key = (
        row["scenario"],
        row["phase"],
        row["http_status"],
    )

    require(key not in index, "Duplicate phase row")

    index[key] = row


comparison_rows = []

print("\n===== DESCRIPTIVE PROTOCOL COMPARISON =====")

for old_name, new_name in SCENARIOS.items():

    scenario = complementary["scenarios"][new_name]

    require(
        scenario["validated_repetitions"] == 5,
        "Incomplete complementary scenario"
    )

    for phase in PHASES:

        # Compare successful requests during normal phases.
        # Compare HTTP 503 responses during injection.

        status = "503" if phase == "injection" else "200"

        old = index[(old_name, phase, status)]

        new = scenario["phase_statistics"][phase][
            "pooled_request_statistics"
        ]

        old_count = int(old["requests"])
        new_count = int(new["requests"])

        require(
            old_count > 0 and new_count > 0,
            "Missing observations"
        )

        require(
            int(old[f"http_{status}"]) == old_count,
            "Mixed initial HTTP statuses"
        )

        require(
            int(new[f"http_{status}"]) == new_count,
            "Mixed complementary HTTP statuses"
        )

        old_mean = float(old["mean_ms"])
        new_mean = float(new["mean_ms"])

        require(
            all(
                math.isfinite(v) and v > 0
                for v in (old_mean, new_mean)
            ),
            "Invalid mean latency"
        )

        ratio = new_mean / old_mean

        row = {
            "scenario": new_name,
            "initial_scenario_id": old_name,
            "phase": phase,
            "http_status": int(status),
            "initial_campaigns": 1,
            "complementary_repetitions": 5,
            "initial_requests": old_count,
            "complementary_requests": new_count,
            "initial_mean_ms": old_mean,
            "complementary_mean_ms": new_mean,
            "initial_median_ms": float(old["median_ms"]),
            "complementary_median_ms": new["median_ms"],
            "initial_p95_ms": float(old["p95_ms"]),
            "complementary_p95_ms": new["p95_ms"],
            "descriptive_mean_ratio": round(ratio, 6),
            "descriptive_mean_change_pct": round(
                (ratio - 1) * 100, 6
            ),
        }

        comparison_rows.append(row)

        print(
            new_name,
            "|", phase.upper(),
            "| HTTP", status,
            "| Initial:", old_mean, "ms",
            "| Complementary:", new_mean, "ms",
            "| Ratio:", round(ratio, 3)
        )


require(
    len(comparison_rows) == 6,
    "Unexpected comparison count"
)

# Global counts are reported separately from latency comparisons.

totals = {
    "initial": {
        "campaigns": initial["totals"]["campaigns"],
        "requests": initial["totals"]["requests"],
        "http_200": initial["totals"]["http_200"],
        "http_503": initial["totals"]["http_503"],
        "recovery_requests": initial["totals"]["recovery_requests"],
        "recovery_successful": initial["totals"]["recovery_successful"],
    },
    "complementary": {
        "repetitions": complementary["validated_repetitions"],
        "requests": complementary["total_requests"],
        "http_200": complementary["http_200"],
        "http_503": complementary["http_503"],
        "recovery_requests": sum(
            s["phase_statistics"]["recovery"]
            ["pooled_request_statistics"]["requests"]
            for s in complementary["scenarios"].values()
        ),
        "recovery_successful": sum(
            s["phase_statistics"]["recovery"]
            ["pooled_request_statistics"]["http_200"]
            for s in complementary["scenarios"].values()
        ),
    },
}

global_counts = {
    key: sum(group[key] for group in totals.values())
    for key in (
        "requests",
        "http_200",
        "http_503",
        "recovery_requests",
        "recovery_successful",
    )
}

require(global_counts["requests"] == 1879, "Request total mismatch")
require(global_counts["http_200"] == 1781, "HTTP 200 total mismatch")
require(global_counts["http_503"] == 98, "HTTP 503 total mismatch")

require(
    global_counts["recovery_requests"] == 875
    and global_counts["recovery_successful"] == 875,
    "Recovery total mismatch"
)


result = {
    "status": "validated",
    "created_at_utc": datetime.now(timezone.utc).isoformat(),
    "analysis_type": "descriptive_protocol_comparison",
    "source_commit": initial["source_commit"],
    "sources": [
        evidence(INITIAL_JSON),
        evidence(INITIAL_CSV),
        evidence(COMPLEMENTARY),
    ],
    "visualization_manifests": manifests,
    "verified_figures": figure_count,
    "verified_exports": figure_exports,
    "protocol_totals": totals,
    "global_counts_only": global_counts,
    "comparisons": comparison_rows,
    "limitations": [
        "Initial and complementary latency statistics are not pooled.",
        "Initial protocol uses sequential application requests.",
        "Complementary protocol uses three concurrent requests.",
        "One initial campaign versus five complementary repetitions.",
        "Only two scenarios support direct protocol comparison.",
        "HTTP response statuses are compared separately.",
        "Initial injection samples are small.",
        "Host resource conditions changed between campaigns.",
        "Latency ratios do not establish causal effects of concurrency.",
        "Successful recovery probes do not prove continuous availability.",
        "One incomplete timeout attempt is preserved separately.",
        "Read-only workload does not prove write resilience.",
    ],
}

directory = ROOT / (
    f"protocol_comparison_{uuid.uuid4().hex}"
)

directory.mkdir(parents=True, exist_ok=False)

json_path = directory / "protocol_comparison.json"
csv_path = directory / "protocol_comparison.csv"

with json_path.open("x", encoding="utf-8") as file:
    json.dump(
        result,
        file,
        indent=2,
        allow_nan=False
    )

with csv_path.open(
    "x",
    encoding="utf-8",
    newline=""
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=list(comparison_rows[0])
    )

    writer.writeheader()
    writer.writerows(comparison_rows)


print("\n===== FINAL PROTOCOL COMPARISON =====")
print("Initial campaigns          : 5")
print("Complementary repetitions  : 10")
print("Total documented requests  :", global_counts["requests"])
print("HTTP 200                   :", global_counts["http_200"])
print("HTTP 503                   :", global_counts["http_503"])
print("Recovery success           : 875/875")
print("Comparable scenarios       : 2")
print("Comparison rows            :", len(comparison_rows))
print("Verified figures           :", figure_count)
print("Verified exports           :", figure_exports)
print("JSON report                :", json_path)
print("CSV report                 :", csv_path)

print("\nPROTOCOL COMPARISON : PASSED")
print("Latency statistics pooled across protocols : NO")
print("No HTTP request performed.")
print("No failure injection performed.")
