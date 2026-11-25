"""Experience 36 : panne du conteneur Oracle et mesure de reprise FastAPI.

Laboratoire UNIQUEMENT : arrete temporairement le conteneur Docker 'oracle-lab'.
Ne modifie aucune donnee : seules des lectures GET /inventory sont effectuees.
Usage : python scripts/test_arret_oracle_36.py --run
Sans --run : affiche le mode securite et ne change rien.
"""

import argparse
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CONTAINER = "oracle-lab"
API_URL = "http://127.0.0.1:8000/inventory"
OUTAGE_SECONDS = 12
POLL_INTERVAL_SECONDS = 2
RECOVERY_TIMEOUT_SECONDS = 360
CONSECUTIVE_SUCCESSES = 3
RESULT_PATH = Path("results") / "arret_oracle_36.json"


def docker(*args):
    return subprocess.run(
        ["docker", *args], capture_output=True, text=True, timeout=90, check=False
    )


def is_running():
    proc = docker("inspect", "--format", "{{.State.Running}}", CONTAINER)
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def probe():
    """Renvoie (code HTTP, duree_ms); 0 si aucune reponse HTTP."""
    started = time.monotonic()
    request = urllib.request.Request(API_URL, headers={"User-Agent": "Oracle-Resilience-Lab/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=4) as response:
            status = response.status
            response.read()
    except urllib.error.HTTPError as error:
        status = error.code
        error.close()
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        status = 0
    return status, round((time.monotonic() - started) * 1000, 2)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main():
    parser = argparse.ArgumentParser(description="Test de panne et reprise du conteneur Oracle de laboratoire")
    parser.add_argument("--run", action="store_true", help="Autorise l'arret temporaire du conteneur")
    args = parser.parse_args()

    if not args.run:
        print("MODE SECURITE : aucun conteneur arrete, aucune requete modifiant la base.")
        print("Pour lancer le test controle : python scripts/test_arret_oracle_36.py --run")
        return 0

    if not is_running():
        print("[ERREUR] oracle-lab n'est pas actif. Test annule.")
        return 1
    oracle_health = docker("exec", CONTAINER, "healthcheck.sh")
    if oracle_health.returncode != 0:
        print("[ERREUR] Oracle n'est pas sain. Test annule.")
        return 1
    before_status, before_ms = probe()
    print(f"[BASELINE] GET /inventory : HTTP {before_status}, {before_ms} ms", flush=True)
    if before_status != 200:
        print("[ERREUR] FastAPI/Oracle ne repond pas HTTP 200. Test annule.")
        return 1

    result = {
        "scenario": "Arret du conteneur Oracle (docker stop)",
        "container": CONTAINER,
        "baseline_http": before_status,
        "baseline_latency_ms": before_ms,
        "outage_seconds_requested": OUTAGE_SECONDS,
        "samples_during_outage": [],
        "samples_during_recovery": [],
        "recovery_definition": "3 reponses HTTP 200 consecutives; temps depuis la commande docker start",
    }
    stop_requested = False
    restart_ok = False
    try:
        print(f"[INJECTION] Arret de {CONTAINER}...", flush=True)
        stop_requested = True  # Le finally retablira le conteneur meme si l'arret echoue.
        stop = docker("stop", "-t", "10", CONTAINER)
        if stop.returncode != 0:
            raise RuntimeError(f"docker stop a echoue : {stop.stderr.strip()}")
        result["stopped_at_utc"] = utc_now()
        print(f"[PANNE] Oracle arrete. Observations pendant {OUTAGE_SECONDS} s.", flush=True)

        outage_end = time.monotonic() + OUTAGE_SECONDS
        while time.monotonic() < outage_end:
            status, ms = probe()
            result["samples_during_outage"].append({"http": status, "latency_ms": ms})
            print(f"[PANNE] HTTP {status}, {ms} ms", flush=True)
            remaining = outage_end - time.monotonic()
            if remaining > 0:
                time.sleep(min(POLL_INTERVAL_SECONDS, remaining))
    except (Exception, KeyboardInterrupt) as error:
        print(f"[ALERTE] Probleme pendant le test : {error}", flush=True)
        result["error"] = str(error)
    finally:
        if stop_requested:
            print(f"[RESTAURATION] Demarrage de {CONTAINER}...", flush=True)
            start_clock = time.monotonic()
            try:
                start = docker("start", CONTAINER)
                restart_ok = start.returncode == 0 or is_running()
                if not restart_ok:
                    print(f"[ALERTE] Echec docker start : {start.stderr.strip()}", flush=True)
            except Exception as error:
                print(f"[ALERTE] Echec de redemarrage : {error}", flush=True)
            result["restart_command_at_utc"] = utc_now()
            result["restart_command_succeeded"] = restart_ok

            if restart_ok:
                successive = 0
                while time.monotonic() - start_clock < RECOVERY_TIMEOUT_SECONDS:
                    status, ms = probe()
                    elapsed = round(time.monotonic() - start_clock, 2)
                    result["samples_during_recovery"].append(
                        {"seconds_since_restart": elapsed, "http": status, "latency_ms": ms}
                    )
                    print(f"[REPRISE] +{elapsed} s : HTTP {status}, {ms} ms", flush=True)
                    successive = successive + 1 if status == 200 else 0
                    if successive >= CONSECUTIVE_SUCCESSES:
                        result["recovery_confirmed"] = True
                        result["recovery_seconds"] = elapsed
                        print(f"[RESULTAT] Reprise confirmee apres {elapsed} s (3 HTTP 200 consecutifs).", flush=True)
                        break
                    time.sleep(POLL_INTERVAL_SECONDS)
                else:
                    result["recovery_confirmed"] = False
                    print("[ALERTE] Reprise non confirmee dans le delai de surveillance.", flush=True)

        try:
            RESULT_PATH.parent.mkdir(parents=True, exist_ok=True)
            RESULT_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"[FICHIER] {RESULT_PATH}", flush=True)
        except OSError as error:
            print(f"[ALERTE] Enregistrement des resultats impossible : {error}", flush=True)

    if not is_running():
        print("[ACTION MANUELLE URGENTE] docker start oracle-lab", flush=True)
        return 2
    return 0 if result.get("recovery_confirmed") else 1


if __name__ == "__main__":
    sys.exit(main())
