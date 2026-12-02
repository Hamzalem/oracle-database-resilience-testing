"""
Chaos Control Center - Network Latency Watchdog.

Programme independant de FastAPI.
Le mode --check est strictement en lecture seule.
Le mode --watch exige une activation explicite.
"""

import argparse
import json
import os
import subprocess
import time

from pathlib import Path
from urllib.request import ProxyHandler, build_opener


PROJECT_DIR = Path(__file__).resolve().parent.parent
SCRIPT_URGENCE = PROJECT_DIR / "scripts" / "arret_urgence.ps1"

PROXY_URL = "http://127.0.0.1:8474/proxies/oracle-proxy"
TOXIC_NAME = "ccc_network_latency_150ms"
DUREE_MAX = 30

client = build_opener(ProxyHandler({}))


def lire_proxy():
    with client.open(PROXY_URL, timeout=5) as reponse:
        return json.load(reponse)


def verifier_proxy(propre=False):
    proxy = lire_proxy()

    if (
        proxy.get("name") != "oracle-proxy"
        or proxy.get("upstream") != "oracle-lab:1521"
        or proxy.get("enabled") is not True
    ):
        raise RuntimeError("Configuration proxy non conforme.")

    toxics = proxy.get("toxics")

    if not isinstance(toxics, list):
        raise RuntimeError("Liste des toxics invalide.")

    if propre and toxics:
        raise RuntimeError("Perturbations deja presentes.")

    return proxy


def restaurer():
    if not SCRIPT_URGENCE.is_file():
        raise RuntimeError("Script d'urgence introuvable.")

    print("WATCHDOG : restauration automatique...", flush=True)

    resultat = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCRIPT_URGENCE)
        ],
        cwd=str(PROJECT_DIR),
        capture_output=True,
        text=True,
        errors="replace",
        timeout=50,
        shell=False
    )

    if resultat.returncode != 0:
        raise RuntimeError(
            "Restauration automatique echouee : "
            + resultat.stderr[-500:]
        )

    proxy = verifier_proxy(propre=True)

    print("WATCHDOG : restauration confirmee.", flush=True)
    print("Proxy actif :", proxy["enabled"], flush=True)
    print("Perturbations restantes : 0", flush=True)


def surveiller():
    verifier_proxy(propre=True)

    fin = time.monotonic() + DUREE_MAX
    perturbation_observee = False

    # Le controleur doit attendre ce signal avant injection.
    dossier = (PROJECT_DIR / "results" / "watchdog").resolve()
    dossier.mkdir(parents=True, exist_ok=True)

    valeur = os.environ.get("CCC_WATCHDOG_READY_FILE")
    if not valeur:
        raise RuntimeError("Signal READY non configure.")

    signal = Path(valeur).resolve()

    if signal.parent != dossier:
        raise RuntimeError("Emplacement READY non autorise.")

    with signal.open("x", encoding="utf-8") as sortie:
        sortie.write("READY\n")

    print("WATCHDOG_READY", flush=True)

    while time.monotonic() < fin:
        try:
            proxy = verifier_proxy()

            noms = [
                toxic.get("name")
                for toxic in proxy["toxics"]
            ]

            if TOXIC_NAME in noms:
                perturbation_observee = True

            if (
                perturbation_observee
                and TOXIC_NAME not in noms
                and not noms
            ):
                print(
                    "WATCHDOG : perturbation deja supprimee.",
                    flush=True
                )
                return

        except Exception as erreur:
            print(
                "WATCHDOG : verification impossible :",
                type(erreur).__name__,
                flush=True
            )

        time.sleep(1)

    print("WATCHDOG : delai maximal atteint.", flush=True)

    restaurer()


def main():
    parser = argparse.ArgumentParser()

    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--watch", action="store_true")

    args = parser.parse_args()

    if args.check:
        print("=== VERIFICATION WATCHDOG ===")

        proxy = verifier_proxy(propre=True)

        print("Proxy :", proxy["name"])
        print("Destination :", proxy["upstream"])
        print("Actif :", proxy["enabled"])
        print("Perturbations :", len(proxy["toxics"]))
        print("Duree maximale configuree :", DUREE_MAX, "s")
        print("WATCHDOG : PRET")
        print("Aucune perturbation injectee.")
        return

    if os.environ.get("CCC_WATCHDOG_ARMED") != "1":
        raise SystemExit("WATCHDOG DESACTIVE.")

    surveiller()


if __name__ == "__main__":
    main()
