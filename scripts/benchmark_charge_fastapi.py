import argparse
import json
import math
import statistics
import time

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

URL = "http://127.0.0.1:8001/inventory"

parser = argparse.ArgumentParser()
parser.add_argument("--clients", type=int, required=True, choices=[5, 10, 15, 25])
parser.add_argument("--requests", type=int, default=20)
parser.add_argument("--run-id", type=int, default=1)
args = parser.parse_args()

if not 1 <= args.requests <= 100 or args.run_id < 1:
    parser.error("Parametres invalides.")

sortie = Path(
    f"results/benchmark_fastapi_{args.clients}_clients_run{args.run_id}.json"
)

if sortie.exists():
    raise SystemExit(f"Fichier deja existant : {sortie}")

def client():
    latences = []
    erreurs = []

    for _ in range(args.requests):
        debut = time.perf_counter()

        try:
            with urlopen(URL, timeout=15) as reponse:
                donnees = json.load(reponse)

            if not isinstance(donnees, list) or len(donnees) != 500:
                raise ValueError("Nombre de produits inattendu.")

            latences.append(
                (time.perf_counter() - debut) * 1000
            )

        except Exception as exc:
            erreurs.append(type(exc).__name__)

    return latences, erreurs

print("=== BENCHMARK FASTAPI ===")
print("Clients :", args.clients)
print("Requetes par client :", args.requests)
print("Endpoint :", URL)

debut_global = time.perf_counter()

with ThreadPoolExecutor(max_workers=args.clients) as executor:
    resultats = list(executor.map(lambda _: client(), range(args.clients)))

duree = time.perf_counter() - debut_global

latences = [x for valeurs, _ in resultats for x in valeurs]
erreurs = [e for _, erreurs_client in resultats for e in erreurs_client]

latences_triees = sorted(latences)
total = args.clients * args.requests

rapport = {
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "endpoint": URL,
    "clients": args.clients,
    "requetes_prevues": total,
    "requetes_reussies": len(latences),
    "erreurs_detectees": len(erreurs),
    "types_erreurs": erreurs,
    "duree_s": round(duree, 3),
    "debit_req_s": round(len(latences) / duree, 2),
    "moyenne_ms": round(statistics.mean(latences), 3) if latences else None,
    "mediane_ms": round(statistics.median(latences), 3) if latences else None,
    "p95_ms": round(
        latences_triees[math.ceil(len(latences) * 0.95) - 1], 3
    ) if latences else None
}

sortie.parent.mkdir(parents=True, exist_ok=True)

with sortie.open("x", encoding="utf-8") as fichier:
    json.dump(rapport, fichier, indent=2)

print("\n=== RESULTATS ===")
print(json.dumps(rapport, indent=2))
print("Fichier :", sortie)

if len(latences) != total or erreurs:
    raise SystemExit("Benchmark incomplet ou erreurs detectees.")
