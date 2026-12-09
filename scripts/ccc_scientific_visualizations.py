"""
Chaos Control Center
Scientific visualizations of complementary campaigns.
Offline analysis only.
"""

import json
import uuid
import hashlib

from pathlib import Path
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


SOURCE = Path(
    "results/comparison/"
    "complementary_statistics_be9e4bb7a61d422f87580661f0df9f59/"
    "statistical_comparison.json"
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


require(SOURCE.is_file(), "Statistical report not found")

data = json.loads(SOURCE.read_text(encoding="utf-8"))

require(data["status"] == "validated", "Invalid source")
require(data["validated_repetitions"] == 10, "Invalid repetition count")
require(data["total_requests"] == 1527, "Invalid request count")

timeout = data["scenarios"]["connection_timeout"]
pool = data["scenarios"]["connection_pool_saturation"]

for scenario in (timeout, pool):

    require(
        scenario["validated_repetitions"] == 5,
        "Incomplete campaign"
    )

    require(
        sha256(Path(scenario["source"])) == scenario["source_sha256"],
        "Consolidated source integrity failure"
    )

    require(
        len(scenario["repetitions"]) == 5,
        "Invalid repetition data"
    )


print("Statistical source integrity : OK")


OUTPUT = (
    Path("results/comparison")
    / f"scientific_visualizations_{uuid.uuid4().hex}"
)

OUTPUT.mkdir(parents=True, exist_ok=False)

generated = []

plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.labelsize": 11,
    "legend.fontsize": 10,
    "svg.fonttype": "none",
})

runs = [1, 2, 3, 4, 5]
phases = ["baseline", "injection", "recovery"]

blue = "#2563eb"
orange = "#d97706"
green = "#16803c"


def save(fig, name):

    fig.tight_layout()

    for extension in ("png", "svg"):

        path = OUTPUT / f"{name}.{extension}"

        require(not path.exists(), "Output already exists")

        fig.savefig(
            path,
            dpi=300,
            bbox_inches="tight",
            facecolor="white"
        )

        require(
            path.stat().st_size > 0,
            "Empty figure"
        )

        generated.append({
            "file": path.name,
            "sha256": sha256(path),
            "size_bytes": path.stat().st_size
        })

    plt.close(fig)

    print(name, ": GENERATED")


def normal_performance(scenario, title, filename):

    rows = scenario["repetitions"]

    baseline = [
        r["baseline_mean_ms"] for r in rows
    ]

    recovery = [
        r["recovery_mean_ms"] for r in rows
    ]

    fig, ax = plt.subplots(figsize=(9, 5))

    ax.plot(
        runs, baseline,
        marker="o", linewidth=2,
        color=blue, label="Baseline"
    )

    ax.plot(
        runs, recovery,
        marker="s", linewidth=2,
        color=green, label="Recovery"
    )

    ax.set_title(title)
    ax.set_xlabel("Repetition")
    ax.set_ylabel("Mean response time (ms)")
    ax.set_xticks(runs)
    ax.set_ylim(bottom=0)
    ax.grid(axis="y", alpha=0.25)
    ax.legend()

    save(fig, filename)


# Figure 1: Timeout normal performance.

normal_performance(
    timeout,
    "Connection Timeout - Baseline vs Recovery",
    "01_timeout_baseline_recovery"
)


# Figure 2: Pool normal performance.

normal_performance(
    pool,
    "Connection Pool Saturation - Baseline vs Recovery",
    "02_pool_baseline_recovery"
)


# Figure 3: Injection response times.

fig, ax = plt.subplots(figsize=(9, 5))

width = 0.35

ax.bar(
    [r - width / 2 for r in runs],
    [r["injection_mean_ms"] for r in timeout["repetitions"]],
    width,
    color=blue,
    label="Connection Timeout"
)

ax.bar(
    [r + width / 2 for r in runs],
    [r["injection_mean_ms"] for r in pool["repetitions"]],
    width,
    color=orange,
    label="Pool Saturation"
)

ax.set_title("Mean HTTP 503 Response Time During Injection")
ax.set_xlabel("Repetition")
ax.set_ylabel("Response time (ms)")
ax.set_xticks(runs)
ax.grid(axis="y", alpha=0.25)
ax.legend()

save(fig, "03_injection_response_times")


# Figure 4: Paired recovery changes.

fig, ax = plt.subplots(figsize=(9, 5))

ax.bar(
    [r - width / 2 for r in runs],
    timeout["paired_recovery_changes_pct"],
    width,
    color=blue,
    label="Connection Timeout"
)

ax.bar(
    [r + width / 2 for r in runs],
    pool["paired_recovery_changes_pct"],
    width,
    color=orange,
    label="Pool Saturation"
)

ax.axhline(0, color="black", linewidth=0.8)

ax.set_title("Paired Recovery Mean Latency Change")
ax.set_xlabel("Repetition")
ax.set_ylabel("Change relative to baseline (%)")
ax.set_xticks(runs)
ax.grid(axis="y", alpha=0.25)
ax.legend()

save(fig, "04_recovery_performance_change")


# Figure 5: Coefficient of variation.

fig, ax = plt.subplots(figsize=(9, 5))

positions = [0, 1, 2]


def cv_values(scenario):

    return [
        scenario["phase_statistics"][phase]
        ["repetition_mean_statistics"]
        ["coefficient_of_variation_pct"]

        for phase in phases
    ]


ax.bar(
    [p - width / 2 for p in positions],
    cv_values(timeout),
    width,
    color=blue,
    label="Connection Timeout"
)

ax.bar(
    [p + width / 2 for p in positions],
    cv_values(pool),
    width,
    color=orange,
    label="Pool Saturation"
)

ax.set_title("Variability Between Five Repetitions")
ax.set_ylabel("Coefficient of variation (%)")
ax.set_xticks(positions, ["Baseline", "Injection", "Recovery"])
ax.grid(axis="y", alpha=0.25)
ax.legend()

save(fig, "05_coefficient_of_variation")


# Figure 6: Pooled P95 baseline versus recovery.

fig, ax = plt.subplots(figsize=(9, 5))


def p95(scenario, phase):

    return scenario["phase_statistics"][phase][
        "pooled_request_statistics"
    ]["p95_ms"]


positions = [0, 1]

ax.bar(
    [p - width / 2 for p in positions],
    [p95(timeout, "baseline"), p95(pool, "baseline")],
    width,
    color=blue,
    label="Baseline"
)

ax.bar(
    [p + width / 2 for p in positions],
    [p95(timeout, "recovery"), p95(pool, "recovery")],
    width,
    color=green,
    label="Recovery"
)

ax.set_title("Pooled P95 Response Time Before and After Injection")
ax.set_ylabel("P95 response time (ms)")
ax.set_xticks(positions, ["Connection Timeout", "Pool Saturation"])
ax.grid(axis="y", alpha=0.25)
ax.legend()

save(fig, "06_recovery_p95_comparison")


# Evidence manifest.

require(len(generated) == 12, "Unexpected figure count")

manifest = {
    "status": "validated",
    "created_at_utc": datetime.now(timezone.utc).isoformat(),
    "source": SOURCE.as_posix(),
    "source_sha256": sha256(SOURCE),
    "matplotlib_version": matplotlib.__version__,
    "validated_repetitions": 10,
    "total_requests": 1527,
    "figure_count": 6,
    "export_count": 12,
    "formats": ["png", "svg"],
    "png_dpi": 300,
    "files": generated,
    "limitations": [
        "Descriptive analysis only.",
        "Five repetitions per scenario.",
        "Concurrent requests are not independent.",
        "Host resources changed between repetitions.",
        "Initial and complementary campaigns remain separate."
    ]
}

with (OUTPUT / "manifest.json").open(
    "x", encoding="utf-8"
) as file:

    json.dump(
        manifest,
        file,
        indent=2,
        allow_nan=False
    )


print("\n===== SCIENTIFIC VISUALIZATION RESULTS =====")
print("Validated repetitions : 10")
print("Figures generated     : 6")
print("PNG exports           : 6")
print("SVG exports           : 6")
print("Manifest              : CREATED")
print("Output directory      :", OUTPUT)

print("\nSCIENTIFIC VISUALIZATIONS : PASSED")
print("No HTTP request performed.")
print("No failure injection performed.")
