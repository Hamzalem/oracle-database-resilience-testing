"""
Chaos Control Center
Scientific visualizations of the five initial campaigns.
Offline analysis only.
"""

import csv
import json
import uuid
import math
import hashlib

from pathlib import Path
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


ROOT = Path("results/comparison")

JSON_SOURCE = ROOT / "resilience_analysis_v2.json"
CSV_SOURCE = ROOT / "resilience_analysis_v2.csv"

EXPECTED_HASHES = {
    JSON_SOURCE: (
        "2a00d39d728a447f066e69ddb76098c202"
        "66dd04a9304d76166560f9c16d7e48"
    ),
    CSV_SOURCE: (
        "c38bd04fb39d92b3a7ca4df2a80eec031"
        "6872c16236650ec1342d138fba2d1c4"
    ),
}

SCENARIOS = [
    'network_latency',
    'network_disconnection',
    'connection_timeout',
    'pool_saturation',
    'oracle_shutdown',
]

LABELS = [
    "Network\nLatency",
    "Network\nDisconnection",
    "Connection\nTimeout",
    "Pool\nSaturation",
    "Oracle\nShutdown",
]

PHASES = [
    "baseline",
    "injection",
    "transition",
    "recovery",
]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# Source integrity.

for path, expected in EXPECTED_HASHES.items():

    require(path.is_file(), f"Missing source: {path}")

    require(
        sha256(path) == expected,
        f"Source integrity failure: {path}"
    )

    print(path.name, ": INTEGRITY OK")


data = json.loads(
    JSON_SOURCE.read_text(encoding="utf-8-sig")
)

totals = data["totals"]

require(totals["campaigns"] == 5, "Campaign count mismatch")
require(totals["requests"] == 352, "Request count mismatch")
require(totals["http_200"] == 284, "HTTP 200 mismatch")
require(totals["http_503"] == 68, "HTTP 503 mismatch")

require(
    totals["recovery_requests"] == 128
    and totals["recovery_successful"] == 128,
    "Recovery totals mismatch"
)

campaigns = {
    item["scenario"]: item
    for item in data["campaigns"]
}

require(
    set(campaigns) == set(SCENARIOS)
    and len(data["campaigns"]) == 5,
    "Unexpected scenario list"
)


# CSV source inspection.

with CSV_SOURCE.open(
    encoding="utf-8-sig",
    newline=""
) as file:

    rows = list(
        csv.DictReader(file, delimiter=";")
    )

require(len(rows) == 81, "CSV row count mismatch")

index = {}

for row in rows:

    if row["scope"] != "campaign_phase":
        continue

    key = (
        row["scenario"],
        row["phase"],
        row["http_status"]
    )

    require(key not in index, f"Duplicate CSV row: {key}")

    index[key] = row


def get_row(scenario, phase, status="all"):

    return index.get(
        (scenario, phase, str(status))
    )


def count(row, field="requests"):

    if row is None:
        return 0

    value = int(row[field])

    require(value >= 0, "Negative request count")

    return value


def metric(scenario, phase, field, status="all"):

    row = get_row(scenario, phase, status)

    if count(row) == 0:
        return None

    require(
        row[field].strip() != "",
        f"Missing metric: {scenario}/{phase}/{field}"
    )

    value = float(row[field])

    require(
        math.isfinite(value) and value >= 0,
        "Invalid latency metric"
    )

    return value


# Cross-check campaign counts between CSV and JSON.

for scenario in SCENARIOS:

    expected = campaigns[scenario]["global"]

    for phase in PHASES:

        row = get_row(scenario, phase)

        if phase != "transition":
            require(
                row is not None and count(row) > 0,
                f"Missing phase: {scenario}/{phase}"
            )

        require(
            count(row) ==
            count(row, "http_200") +
            count(row, "http_503"),
            f"Invalid HTTP counts: {scenario}/{phase}"
        )

        for status in ("200", "503"):

            grouped = get_row(scenario, phase, status)

            require(
                count(grouped) == count(row, f"http_{status}"),
                f"HTTP group mismatch: {scenario}/{phase}/{status}"
            )

    for field in ("requests", "http_200", "http_503"):

        calculated = sum(
            count(get_row(scenario, phase), field)
            for phase in PHASES
        )

        require(
            calculated == expected[field],
            f"CSV/JSON mismatch: {scenario}/{field}"
        )

    recovery = get_row(scenario, "recovery")

    require(
        count(recovery) == count(recovery, "http_200"),
        f"Recovery failure: {scenario}"
    )

    print(scenario, ": DATA VALIDATED")


for field in ("requests", "http_200", "http_503"):

    require(
        sum(c["global"][field] for c in campaigns.values())
        == totals[field],
        f"Global total mismatch: {field}"
    )

require(
    sum(
        count(get_row(s, "recovery"))
        for s in SCENARIOS
    ) == 128,
    "Recovery request total mismatch"
)

print("Initial campaign data : VALIDATED")


# Output configuration.

OUTPUT = ROOT / (
    f"initial_visualizations_{uuid.uuid4().hex}"
)

OUTPUT.mkdir(parents=True, exist_ok=False)

generated = []

plt.rcParams.update({
    "font.size": 11,
    "axes.titlesize": 14,
    "axes.labelsize": 11,
    "legend.fontsize": 10,
    "svg.fonttype": "none",
})

blue = "#2563eb"
green = "#16803c"
orange = "#d97706"
red = "#dc2626"
grey = "#64748b"

positions = list(range(len(SCENARIOS)))


def setup(title, ylabel):

    fig, ax = plt.subplots(figsize=(11, 6))

    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.set_xticks(positions, LABELS)
    ax.grid(axis="y", alpha=0.25)
    ax.set_axisbelow(True)

    return fig, ax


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
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path)
        })

    plt.close(fig)

    print(name, ": GENERATED")


def draw_series(ax, values, offset, width, color, label,
                missing_y=0):

    # Missing observations are marked N/A.
    # They are not plotted as zero-valued measurements.

    first = True

    for position, value in zip(positions, values):

        x = position + offset

        if value is None:

            ax.annotate(
                "N/A",
                (x, missing_y),
                xytext=(0, 5),
                textcoords="offset points",
                ha="center",
                fontsize=8,
                color=grey
            )

            continue

        ax.bar(
            x,
            value,
            width,
            color=color,
            label=label if first else None
        )

        first = False

        if value == 0:

            ax.annotate(
                "0",
                (x, 0),
                xytext=(0, 4),
                textcoords="offset points",
                ha="center",
                fontsize=8
            )


# Figure 07: Global HTTP responses.

fig, ax = setup(
    "HTTP Response Distribution by Scenario",
    "Number of requests"
)

success = [
    campaigns[s]["global"]["http_200"]
    for s in SCENARIOS
]

errors = [
    campaigns[s]["global"]["http_503"]
    for s in SCENARIOS
]

ax.bar(
    positions, success,
    color=green, label="HTTP 200"
)

ax.bar(
    positions, errors,
    bottom=success,
    color=red, label="HTTP 503"
)

for i, (ok, error) in enumerate(zip(success, errors)):

    ax.text(
        i, ok + error + 2,
        str(ok + error),
        ha="center"
    )

ax.set_ylim(0, max(
    a + b for a, b in zip(success, errors)
) * 1.15)

ax.legend()

save(fig, "07_http_response_distribution")


# Figure 08: Observed success rate by phase.

fig, ax = setup(
    "Observed HTTP 200 Rate by Experimental Phase",
    "Successful requests (%)"
)

width = 0.19

phase_colors = [blue, red, grey, green]

for i, phase in enumerate(PHASES):

    values = []

    for scenario in SCENARIOS:

        row = get_row(scenario, phase)

        requests = count(row)

        values.append(
            count(row, "http_200") / requests * 100
            if requests > 0 else None
        )

    draw_series(
        ax,
        values,
        (i - 1.5) * width,
        width,
        phase_colors[i],
        phase.capitalize()
    )

ax.set_ylim(0, 115)
ax.legend(ncol=4, loc="upper center")

save(fig, "08_success_rate_by_phase")


# Figures 09 and 10: Baseline versus recovery.

for field, title, ylabel, filename in [

    (
        "mean_ms",
        "Baseline vs Recovery Mean Response Times",
        "Mean response time (ms)",
        "09_baseline_recovery_mean"
    ),

    (
        "p95_ms",
        "Baseline vs Recovery P95 Latency",
        "P95 response time (ms)",
        "10_baseline_recovery_p95"
    ),

]:

    fig, ax = setup(title, ylabel)

    width = 0.35

    draw_series(
        ax,
        [metric(s, "baseline", field) for s in SCENARIOS],
        -width / 2,
        width,
        blue,
        "Baseline"
    )

    draw_series(
        ax,
        [metric(s, "recovery", field) for s in SCENARIOS],
        width / 2,
        width,
        green,
        "Recovery"
    )

    ax.legend()

    save(fig, filename)


# Figure 11: Separate success and error latencies.

fig, ax = setup(
    "Injection Response Time by HTTP Status",
    "Mean response time (ms)"
)

width = 0.35

draw_series(
    ax,
    [
        metric(s, "injection", "mean_ms", "200")
        for s in SCENARIOS
    ],
    -width / 2,
    width,
    green,
    "HTTP 200"
)

draw_series(
    ax,
    [
        metric(s, "injection", "mean_ms", "503")
        for s in SCENARIOS
    ],
    width / 2,
    width,
    red,
    "HTTP 503"
)

ax.legend()

save(fig, "11_injection_latency_by_http_status")


# Figure 12: Recovery success.

fig, ax = setup(
    "Recovery Success by Scenario",
    "Successful recovery requests (%)"
)

rates = []
recovery_counts = []

for scenario in SCENARIOS:

    row = get_row(scenario, "recovery")

    total = count(row)
    successful = count(row, "http_200")

    rates.append(successful / total * 100)

    recovery_counts.append(
        (successful, total)
    )

ax.bar(
    positions, rates,
    color=green,
    width=0.6
)

for i, (successful, total) in enumerate(recovery_counts):

    ax.text(
        i, rates[i] + 2,
        f"{successful}/{total}\n{rates[i]:.0f}%",
        ha="center"
    )

ax.set_ylim(0, 120)

save(fig, "12_recovery_success")


# Manifest.

require(len(generated) == 12, "Export count mismatch")

manifest = {
    "status": "validated",
    "created_at_utc": datetime.now(timezone.utc).isoformat(),
    "campaign_type": "initial",
    "source_commit": data["source_commit"],
    "sources": [
        {
            "file": path.as_posix(),
            "sha256": sha256(path)
        }
        for path in EXPECTED_HASHES
    ],
    "matplotlib_version": matplotlib.__version__,
    "campaign_count": 5,
    "total_requests": 352,
    "http_200": 284,
    "http_503": 68,
    "successful_recovery_requests": 128,
    "figure_count": 6,
    "export_count": 12,
    "formats": ["png", "svg"],
    "png_dpi": 300,
    "files": generated,
    "limitations": [
        "One initial campaign per scenario.",
        "Observed success rates are not continuous availability.",
        "Missing latency measurements are represented as N/A.",
        "HTTP 200 and HTTP 503 latencies are separated.",
        "Initial and complementary campaigns are not pooled.",
        "Read-only workload does not prove write resilience."
    ],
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


print("\n===== INITIAL VISUALIZATION RESULTS =====")
print("Campaigns validated : 5/5")
print("Requests analyzed   : 352")
print("HTTP 200            : 284")
print("HTTP 503            : 68")
print("Recovery success    : 128/128")
print("Figures generated   : 6")
print("PNG exports         : 6")
print("SVG exports         : 6")
print("Manifest            : CREATED")
print("Output directory    :", OUTPUT)

print("\nINITIAL VISUALIZATIONS : PASSED")
print("Original sources preserved.")
print("No HTTP request performed.")
print("No failure injection performed.")
