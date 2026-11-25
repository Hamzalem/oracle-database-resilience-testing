
import csv
import time
from pathlib import Path
from urllib import request, error

API_URL = "http://127.0.0.1:8000/inventory"
NOMBRE_TESTS = 5

RESULTATS = (
    Path(__file__).resolve().parent.parent
    / "results"
    / "tests_automatiques.csv"
)

RESULTATS.parent.mkdir(parents=True, exist_ok=True)

with RESULTATS.open("w", newline="", encoding="utf-8") as fichier:
    writer = csv.writer(fichier)
    writer.writerow(["test", "http_status", "temps_secondes"])

    for numero in range(1, NOMBRE_TESTS + 1):
        debut = time.perf_counter()

        try:
            with request.urlopen(API_URL, timeout=15) as reponse:
                statut = reponse.status
                reponse.read()

        except error.HTTPError as erreur:
            statut = erreur.code

        except (error.URLError, TimeoutError):
            statut = 0

        duree = time.perf_counter() - debut

        writer.writerow([numero, statut, round(duree, 6)])

        print(
            f"Test {numero} : "
            f"HTTP {statut} | "
            f"{duree:.3f} secondes"
        )

        time.sleep(1)

print(f"\nResultats enregistres dans : {RESULTATS}")
