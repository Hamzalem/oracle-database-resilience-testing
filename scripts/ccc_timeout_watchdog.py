"""
Chaos Control Center - Connection Timeout Watchdog.
--check : verification sans injection.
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

TOXIC = "ccc_connection_timeout"
DUREE_MAX = 15
ATTENTE_INJECTION = 8

http = build_opener(ProxyHandler({}))


def lire_proxy():
    with http.open(PROXY_URL, timeout=5) as reponse:
        return json.load(reponse)


def verifier_configuration(proxy):
    if (
        proxy.get("name") != "oracle-proxy"
        or proxy.get("upstream") != "oracle-lab:1521"
        or proxy.get("enabled") is not True
        or not isinstance(proxy.get("toxics"), list)
    ):
        raise RuntimeError("Configuration Toxiproxy invalide.")


def proxy_normal():
    proxy = lire_proxy()
    verifier_configuration(proxy)
    return proxy["toxics"] == []


def restaurer():
    if not URGENCE.is_file():
        raise RuntimeError("Script d'urgence introuvable.")

    print("TIMEOUT_WATCHDOG : restauration...", flush=True)

    resultat = subprocess.run(
        [
            "powershell.exe", "-NoProfile",
            "-NonInteractive", "-ExecutionPolicy",
            "Bypass", "-File", str(URGENCE)
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        errors="replace",
        timeout=50,
        shell=False
    )

    if resultat.returncode != 0 or not proxy_normal():
        raise RuntimeError("Restauration non confirmee.")

    print(
        "TIMEOUT_WATCHDOG : restauration confirmee.",
        flush=True
    )


def surveiller():
    proxy = lire_proxy()
    verifier_configuration(proxy)

    if proxy["toxics"]:
        raise RuntimeError("Perturbations deja presentes.")

    dossier = (ROOT / "results" / "watchdog").resolve()
    dossier.mkdir(parents=True, exist_ok=True)

    valeur = os.environ.get("CCC_TIMEOUT_READY_FILE")

    if not valeur:
        raise RuntimeError("Signal READY non configure.")

    signal = Path(valeur).resolve()

    if signal.parent != dossier:
        raise RuntimeError("Chemin READY non autorise.")

    with signal.open("x", encoding="utf-8") as fichier:
        fichier.write("READY\n")

    print("TIMEOUT_WATCHDOG_READY", flush=True)

    injection_observee = False

    try:
        limite = time.monotonic() + ATTENTE_INJECTION

        while time.monotonic() < limite:
            proxy = lire_proxy()
            verifier_configuration(proxy)

            noms = [
                toxic.get("name")
                for toxic in proxy["toxics"]
            ]

            if TOXIC in noms:
                injection_observee = True
                break

            if noms:
                raise RuntimeError("Toxic inattendu.")

            time.sleep(0.2)

        if not injection_observee:
            print(
                "TIMEOUT_WATCHDOG : aucune injection detectee.",
                flush=True
            )
            return

        print(
            "TIMEOUT_WATCHDOG : timeout detecte.",
            flush=True
        )

        fin = time.monotonic() + DUREE_MAX

        while time.monotonic() < fin:
            try:
                if proxy_normal():
                    print(
                        "TIMEOUT_WATCHDOG : restauration externe.",
                        flush=True
                    )
                    return
            except Exception:
                pass

            time.sleep(0.5)

        print(
            "TIMEOUT_WATCHDOG : delai maximal atteint.",
            flush=True
        )

    finally:
        if injection_observee:
            propre = False

            try:
                propre = proxy_normal()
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
        print("=== VERIFICATION TIMEOUT WATCHDOG ===")

        if not URGENCE.is_file():
            raise RuntimeError("Script d'urgence absent.")

        if not proxy_normal():
            raise RuntimeError("Proxy non propre.")

        print("Proxy : oracle-proxy")
        print("Destination : oracle-lab:1521")
        print("Actif : True")
        print("Perturbations : 0")
        print("Duree maximale :", DUREE_MAX, "s")
        print("TIMEOUT WATCHDOG : PRET")
        print("Aucune injection effectuee.")
        return

    if os.environ.get("CCC_TIMEOUT_WATCHDOG_ARMED") != "1":
        raise SystemExit("Watchdog non autorise.")

    surveiller()


if __name__ == "__main__":
    main()
