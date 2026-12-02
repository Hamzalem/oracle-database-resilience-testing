"""
Chaos Control Center - Network Disconnection Watchdog.

--check : verification sans modification.
--watch : surveillance armee par le controleur local.
"""

import argparse
import json
import os
import subprocess
import time

from pathlib import Path
from urllib.request import ProxyHandler, build_opener


ROOT = Path(__file__).resolve().parent.parent
URGENCE = ROOT / "scripts" / "arret_urgence.ps1"

PROXY_URL = "http://127.0.0.1:8474/proxies/oracle-proxy"

DUREE_COUPURE = 15
ATTENTE_INJECTION = 8

client = build_opener(ProxyHandler({}))


def lire_proxy():
    with client.open(PROXY_URL, timeout=5) as reponse:
        return json.load(reponse)


def verifier_configuration(proxy):
    if (
        proxy.get("name") != "oracle-proxy"
        or proxy.get("upstream") != "oracle-lab:1521"
        or not isinstance(proxy.get("toxics"), list)
    ):
        raise RuntimeError("Proxy non conforme.")

    if proxy["toxics"]:
        raise RuntimeError("Perturbations inattendues.")


def proxy_retabli():
    proxy = lire_proxy()
    verifier_configuration(proxy)
    return proxy.get("enabled") is True


def restaurer():
    if not URGENCE.is_file():
        raise RuntimeError("Script d'urgence introuvable.")

    print(
        "DISCONNECT_WATCHDOG : restauration automatique...",
        flush=True
    )

    resultat = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(URGENCE)
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        errors="replace",
        timeout=50,
        shell=False
    )

    if resultat.returncode != 0:
        raise RuntimeError("Script de restauration en erreur.")

    if not proxy_retabli():
        raise RuntimeError("Restauration non confirmee.")

    print(
        "DISCONNECT_WATCHDOG : restauration confirmee.",
        flush=True
    )


def surveiller():
    proxy = lire_proxy()
    verifier_configuration(proxy)

    if proxy.get("enabled") is not True:
        raise RuntimeError("Proxy initialement desactive.")

    dossier = (ROOT / "results" / "watchdog").resolve()
    dossier.mkdir(parents=True, exist_ok=True)

    chemin = os.environ.get("CCC_DISCONNECT_READY_FILE")

    if not chemin:
        raise RuntimeError("Signal READY non configure.")

    signal = Path(chemin).resolve()

    if signal.parent != dossier:
        raise RuntimeError("Chemin READY non autorise.")

    # Le signal ne doit pas exister auparavant.
    with signal.open("x", encoding="utf-8") as fichier:
        fichier.write("READY\n")

    print("DISCONNECT_WATCHDOG_READY", flush=True)

    coupure_observee = False
    limite_demarrage = time.monotonic() + ATTENTE_INJECTION

    try:
        # Attendre que le controleur desactive le proxy.
        while time.monotonic() < limite_demarrage:
            proxy = lire_proxy()
            verifier_configuration(proxy)

            if proxy.get("enabled") is False:
                coupure_observee = True
                break

            time.sleep(0.2)

        if not coupure_observee:
            print(
                "DISCONNECT_WATCHDOG : aucune coupure detectee.",
                flush=True
            )
            return

        print(
            "DISCONNECT_WATCHDOG : coupure detectee.",
            flush=True
        )

        # Le delai commence a la detection de la coupure.
        limite = time.monotonic() + DUREE_COUPURE

        while time.monotonic() < limite:
            try:
                if proxy_retabli():
                    print(
                        "DISCONNECT_WATCHDOG : "
                        "restauration externe detectee.",
                        flush=True
                    )
                    return

            except Exception:
                # Continuer la surveillance en cas d'erreur.
                pass

            time.sleep(0.5)

        print(
            "DISCONNECT_WATCHDOG : delai maximal atteint.",
            flush=True
        )

    finally:
        # En cas d'erreur apres detection de la coupure,
        # tenter egalement une restauration.
        if coupure_observee:
            propre = False

            try:
                propre = proxy_retabli()
            except Exception:
                pass

            if not propre:
                restaurer()


def main():
    parser = argparse.ArgumentParser()

    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--watch", action="store_true")

    args = parser.parse_args()

    if args.check:
        print("=== VERIFICATION DISCONNECT WATCHDOG ===")

        proxy = lire_proxy()
        verifier_configuration(proxy)

        if proxy.get("enabled") is not True:
            raise RuntimeError("Proxy desactive.")

        if not URGENCE.is_file():
            raise RuntimeError("Script d'urgence absent.")

        print("Proxy :", proxy["name"])
        print("Destination :", proxy["upstream"])
        print("Actif :", proxy["enabled"])
        print("Perturbations :", len(proxy["toxics"]))
        print("Duree maximale :", DUREE_COUPURE, "s")
        print("DISCONNECT WATCHDOG : PRET")
        print("Aucune coupure injectee.")
        return

    if os.environ.get("CCC_DISCONNECT_WATCHDOG_ARMED") != "1":
        raise SystemExit("Watchdog non autorise.")

    surveiller()


if __name__ == "__main__":
    main()
