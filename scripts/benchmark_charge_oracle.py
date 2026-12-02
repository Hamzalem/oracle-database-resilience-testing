
import argparse
import json
import math
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import oracledb
from dotenv import dotenv_values

SQL = """
SELECT COUNT(*)
FROM SHIPMENTS s
JOIN SHIPMENT_EVENTS e
ON s.shipment_id = e.shipment_id
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--clients", type=int, required=True)
    parser.add_argument("--requests", type=int, default=20)
    parser.add_argument("--run-id", type=int, default=1)
    args = parser.parse_args()

    if not 1 <= args.clients <= 25:
        raise SystemExit("Clients autorises : 1 a 25.")

    if not 1 <= args.requests <= 100:
        raise SystemExit("Requetes par client : 1 a 100.")

    config = dotenv_values(".env.load")

    if (
        config.get("DB_USER") != "LOGISTIQUE_LOAD_TEST"
        or config.get("DB_DSN")
        != "127.0.0.1:21521/FREEPDB1"
    ):
        raise SystemExit("Connexion Oracle non autorisee.")

    fichier = Path(
    f"results/benchmark_{args.clients}_clients_run{args.run_id}.json"
    )

    if fichier.exists():
        raise SystemExit("Fichier existant : test annule.")

    def client(numero):
        mesures = []
        erreurs = []

        try:
            with oracledb.connect(
                user=config["DB_USER"],
                password=config["DB_PASSWORD"],
                dsn=config["DB_DSN"]
            ) as connection:

                connection.call_timeout = 5000

                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT SYS_CONTEXT(
                            'USERENV', 'SESSION_USER'
                        ) FROM DUAL
                    """)

                    if cursor.fetchone()[0] != "LOGISTIQUE_LOAD_TEST":
                        raise RuntimeError("Schema inattendu.")

                    cursor.execute("SET TRANSACTION READ ONLY")

                    for _ in range(args.requests):
                        debut = time.perf_counter()

                        try:
                            cursor.execute(SQL)
                            resultat = cursor.fetchone()[0]

                            if resultat != 5000:
                                raise RuntimeError(
                                    "Resultat SQL incorrect"
                                )

                            mesures.append(
                                (time.perf_counter() - debut) * 1000
                            )

                        except Exception as erreur:
                            erreurs.append(type(erreur).__name__)
                            break

        except Exception as erreur:
            erreurs.append(type(erreur).__name__)

        return mesures, erreurs

    print("=== BENCHMARK ORACLE ===")
    print("Clients :", args.clients)
    print("Requetes par client :", args.requests)

    debut_global = time.perf_counter()

    with ThreadPoolExecutor(max_workers=args.clients) as pool:
        groupes = list(pool.map(client, range(args.clients)))

    duree = time.perf_counter() - debut_global

    mesures = [m for groupe, _ in groupes for m in groupe]
    erreurs = [e for _, groupe in groupes for e in groupe]
    triees = sorted(mesures)

    resultats = {
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "schema": "LOGISTIQUE_LOAD_TEST",
        "clients": args.clients,
        "requetes_prevues": args.clients * args.requests,
        "requetes_reussies": len(mesures),
        "erreurs_detectees": len(erreurs),
        "types_erreurs": erreurs,
        "duree_s": round(duree, 3),
        "debit_req_s": round(len(mesures) / duree, 2),
        "moyenne_ms": (
            round(statistics.mean(mesures), 3)
            if mesures else None
        ),
        "mediane_ms": (
            round(statistics.median(mesures), 3)
            if mesures else None
        ),
        "p95_ms": (
            round(triees[math.ceil(len(triees) * 0.95) - 1], 3)
            if mesures else None
        ),
    }

    fichier.parent.mkdir(exist_ok=True)

    fichier.write_text(
        json.dumps(resultats, indent=2),
        encoding="utf-8"
    )

    print("\n=== RESULTATS ===")
    print(json.dumps(resultats, indent=2))
    print("Fichier :", fichier)

    if len(mesures) != args.clients * args.requests:
        raise SystemExit("Benchmark incomplet ou erreurs detectees.")


if __name__ == "__main__":
    main()
