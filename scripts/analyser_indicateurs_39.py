"""Etape 39.2 : analyser les resultats du laboratoire Oracle Resilience.

Lecture seule sur les trois JSON d'experiences. Cree deux fichiers de synthese
sans contacter Oracle, FastAPI ou Toxiproxy.

Usage depuis D:\\Projet_Oracle_Resilience :
    .\\.venv\\Scripts\\python.exe .\\scripts\\analyser_indicateurs_39.py
"""

import csv
import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean


ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"
INPUT_FILES = {
    "oracle": RESULTS_DIR / "arret_oracle_36.json",
    "pool": RESULTS_DIR / "pool_saturation_37.json",
    "tcp": RESULTS_DIR / "reset_tcp_38.json",
}
OUTPUT_JSON = RESULTS_DIR / "indicateurs_39.json"
OUTPUT_CSV = RESULTS_DIR / "indicateurs_39.csv"


def p95(values):
    """95e percentile empirique, interpolation lineaire (methode inclusive)."""
    if not values:
        return None
    values = sorted(float(v) for v in values)
    pos = (len(values) - 1) * 0.95
    lo, hi = math.floor(pos), math.ceil(pos)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


def round_or_none(value, decimals=2):
    return None if value is None else round(value, decimals)


def summarize(scenario, phase, records, status_field, duration_field, scale=1):
    """Statistiques descriptives d'un petit ensemble de mesures HTTP."""
    statuses = [item.get(status_field) for item in records]
    valid_times = [
        float(item[duration_field]) * scale
        for item in records
        if item.get(duration_field) is not None
    ]
    status_counts = Counter(str(s) if s is not None else "RESEAU" for s in statuses)
    successes = sum(isinstance(s, int) and 200 <= s < 300 for s in statuses)
    total = len(records)
    return {
        "scenario": scenario,
        "phase": phase,
        "requêtes": total,
        "succes_http_2xx": successes,
        "echecs_ou_autres": total - successes,
        "taux_succes_pct": round_or_none(100 * successes / total) if total else None,
        "temps_moyen_ms": round_or_none(mean(valid_times)) if valid_times else None,
        "p95_ms": round_or_none(p95(valid_times)),
        "statuts_http": dict(sorted(status_counts.items())),
    }


def main():
    missing = [str(p) for p in INPUT_FILES.values() if not p.is_file()]
    if missing:
        print("[ERREUR] Fichiers manquants :")
        for name in missing:
            print("  -", name)
        return 1

    try:
        data = {k: json.loads(p.read_text(encoding="utf-8-sig")) for k, p in INPUT_FILES.items()}
    except (OSError, json.JSONDecodeError) as error:
        print("[ERREUR] Impossible de lire les resultats :", error)
        return 1

    oracle, pool, tcp = data["oracle"], data["pool"], data["tcp"]
    rows = [
        summarize("arret_oracle", "avant", [{"http": oracle["baseline_http"], "latency_ms": oracle["baseline_latency_ms"]}], "http", "latency_ms"),
        summarize("arret_oracle", "pendant_arret", oracle["samples_during_outage"], "http", "latency_ms"),
        summarize("arret_oracle", "phase_reprise", oracle["samples_during_recovery"], "http", "latency_ms"),
        summarize("pool_sature", "concurrence", pool["responses"], "http_status", "seconds", scale=1000),
        summarize("reset_tcp", "avant", [tcp["baseline"]], "http_status", "duration_ms"),
        summarize("reset_tcp", "pendant", tcp["results_during_failure"], "http_status", "duration_ms"),
        summarize("reset_tcp", "apres", tcp["results_after_recovery"], "http_status", "duration_ms"),
    ]

    recovered = [
        s for s in oracle["samples_during_recovery"] if s.get("http") == 200
    ]
    recovery = {
        "oracle_premier_http_200_s": recovered[0]["seconds_since_restart"] if recovered else None,
        "oracle_reprise_confirmee_s": oracle.get("recovery_seconds"),
        "oracle_critere": oracle.get("recovery_definition"),
        "oracle_reprise_confirmee": oracle.get("recovery_confirmed"),
        "tcp_nettoyage_reussi": tcp.get("cleanup_ok"),
    }

    result = {
        "avertissement": (
            "Taux de succes = pourcentage d'HTTP 2xx par phase, pas une disponibilite SLA. "
            "P95 descriptif sur de petits echantillons : interpretation prudente. "
            "La reprise Oracle est mesuree depuis la commande docker start."
        ),
        "methode_p95": "Interpolation lineaire entre observations ordonnees, position (n-1)*0.95",
        "statistiques": rows,
        "recuperation": recovery,
    }

    OUTPUT_JSON.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    columns = ["scenario", "phase", "requêtes", "succes_http_2xx", "echecs_ou_autres", "taux_succes_pct", "temps_moyen_ms", "p95_ms"]
    with OUTPUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print("\n[INDICATEURS PAR PHASE]")
    for item in rows:
        print(
            f"{item['scenario']:13s} | {item['phase']:14s} | "
            f"{item['succes_http_2xx']}/{item['requêtes']} HTTP 2xx | "
            f"succes={item['taux_succes_pct']}% | "
            f"moyenne={item['temps_moyen_ms']} ms | P95={item['p95_ms']} ms"
        )
    print("\n[RECUPERATION ORACLE]")
    print(f"Premiere reponse HTTP 200 : +{recovery['oracle_premier_http_200_s']} s")
    print(f"Reprise confirmee : +{recovery['oracle_reprise_confirmee_s']} s")
    print("\n[NOTE] P95 et taux de reussite descriptifs uniquement, echantillons limites.")
    print("[FICHIER]", OUTPUT_JSON)
    print("[FICHIER]", OUTPUT_CSV)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
