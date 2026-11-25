
import csv
import json
import time
from pathlib import Path
from urllib import request, error

API_URL = "http://127.0.0.1:8000/inventory"
TOXIPROXY_URL = "http://127.0.0.1:8474"
PROXY = "oracle-proxy"
TOXIC = "latence_auto_500ms"

NOMBRE_TESTS = 5
LATENCE_MS = 500

RESULTATS = (
    Path(__file__).resolve().parent.parent
    / "results"
    / "experience_latence_auto.csv"
)


def appel_toxiproxy(methode, chemin, donnees=None):
    corps = None
    if donnees is not None:
        corps = json.dumps(donnees).encode("utf-8")

    requete = request.Request(
        TOXIPROXY_URL + chemin,
        data=corps,
        method=methode,
        headers={"Content-Type": "application/json"},
    )

    with request.urlopen(requete, timeout=5) as reponse:
        contenu = reponse.read()
        return json.loads(contenu) if contenu else None


def mesurer(phase, resultats):
    print(f"\n--- Phase : {phase} ---")

    for numero in range(1, NOMBRE_TESTS + 1):
        debut = time.perf_counter()

        try:
            with request.urlopen(API_URL, timeout=15) as reponse:
                statut = reponse.status
                reponse.read()
        except error.HTTPError as erreur:
            statut = erreur.code
            erreur.close()
        except (error.URLError, TimeoutError):
            statut = 0

        duree = time.perf_counter() - debut

        resultats.append([
            phase,
            numero,
            statut,
            round(duree, 6),
            LATENCE_MS if phase == "pendant" else 0,
        ])

        print(
            f"Test {numero}: HTTP {statut} | "
            f"{duree:.3f} secondes"
        )

        time.sleep(0.5)


def supprimer_latence():
    appel_toxiproxy(
        "DELETE",
        f"/proxies/{PROXY}/toxics/{TOXIC}",
    )


def main():
    resultats = []
    latence_creee = False
    nettoyage_reussi = True

    # Verifier la configuration avant de commencer.
    proxy = appel_toxiproxy("GET", f"/proxies/{PROXY}")

    if not proxy["enabled"] or proxy["toxics"]:
        print("Arret : le proxy doit etre actif et sans perturbation.")
        return

    try:
        print("Preparation de la connexion API...")
        with request.urlopen(API_URL, timeout=15) as reponse:
            reponse.read()

        mesurer("avant", resultats)

        print("\nActivation de la latence de 500 ms...")
        configuration = {
            "name": TOXIC,
            "type": "latency",
            "stream": "downstream",
            "toxicity": 1.0,
            "attributes": {
                "latency": LATENCE_MS,
                "jitter": 0,
            },
        }

        appel_toxiproxy(
            "POST",
            f"/proxies/{PROXY}/toxics",
            configuration,
        )
        latence_creee = True

        mesurer("pendant", resultats)

    finally:
        # Toujours tenter de restaurer le reseau.
        if latence_creee:
            print("\nSuppression de la latence...")
            try:
                supprimer_latence()
                print("Latence supprimee.")
            except Exception as erreur:
                nettoyage_reussi = False
                print("ATTENTION : nettoyage echoue :", erreur)
                print(
                    "Verifier Toxiproxy et supprimer "
                    "la perturbation manuellement."
                )

        if nettoyage_reussi and latence_creee:
            mesurer("apres", resultats)

        RESULTATS.parent.mkdir(parents=True, exist_ok=True)

        with RESULTATS.open(
            "w", newline="", encoding="utf-8"
        ) as fichier:
            writer = csv.writer(fichier)
            writer.writerow([
                "phase",
                "test",
                "http_status",
                "temps_secondes",
                "latence_ms",
            ])
            writer.writerows(resultats)

        print("\nResultats enregistres :", RESULTATS)


if __name__ == "__main__":
    try:
        main()
    except Exception as erreur:
        print("Experience interrompue :", erreur)
