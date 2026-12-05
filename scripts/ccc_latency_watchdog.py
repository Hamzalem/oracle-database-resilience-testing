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

import re

if __package__:
    from . import ccc_network_rescue as recuperation
    from .ccc_shutdown_coordination import CoordinationBusy
else:
    import ccc_network_rescue as recuperation
    from ccc_shutdown_coordination import CoordinationBusy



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

    valeur = os.environ.get("CCC_WATCHDOG_READY_FILE")

    if not valeur:
        raise RuntimeError("Identifiant experience absent")

    signal = Path(valeur).resolve()

    dossier = (PROJECT_DIR / "results" / "watchdog").resolve()

    if signal.parent != dossier or signal.suffix != ".ready":
        raise RuntimeError("Signal experience invalide")

    identifiant = signal.stem

    if not re.fullmatch(r"[0-9a-f]{32}", identifiant):
        raise RuntimeError("Identifiant experience invalide")

    print("WATCHDOG : restauration coordonnee...", flush=True)

    limite = time.monotonic() + 10

    while True:

        try:
            resultat = recuperation.restaurer_latence_autorisee(
                identifiant
            )
            break

        except CoordinationBusy:

            if time.monotonic() >= limite:
                raise RuntimeError("Verrou reseau indisponible")

            time.sleep(0.5)

    if resultat not in ("restored", "already_restored"):
        raise RuntimeError(
            "Restauration non autorisee : " + resultat
        )

    print("WATCHDOG : restauration confirmee.", flush=True)
    print("Resultat :", resultat, flush=True)

    return resultat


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
