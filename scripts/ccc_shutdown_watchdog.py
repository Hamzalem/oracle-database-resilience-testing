"""Oracle Shutdown - Local laboratory only."""

import argparse
import json
import os
import re
import subprocess
import time

from datetime import datetime, timezone
from pathlib import Path

from ccc_shutdown_coordination import verrou_docker
from urllib.request import ProxyHandler, build_opener


ROOT = Path(__file__).resolve().parent.parent
WATCHDOG_DIR = ROOT / "results" / "watchdog"
RESULT_DIR = ROOT / "results" / "experiments"

CONTAINER = "oracle-lab"
CONTEXT = "desktop-linux"
IMAGE = "gvenzl/oracle-free:23-slim"
VOLUME = "oracle-lab-data"

OUTAGE_SECONDS = 12
RECOVERY_TIMEOUT = 360

API = "http://127.0.0.1:8001"

LOCK = WATCHDOG_DIR / "oracle_shutdown.active"

MANIFEST = WATCHDOG_DIR / "oracle_shutdown.rescue.json"

# Reste desactive jusqu'a validation des protections.
LIVE_INJECTION_ENABLED = False

client = build_opener(ProxyHandler({}))


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def docker(*args, timeout=90):

    resultat = subprocess.run(
        ["docker", "--context", CONTEXT, *args],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
        creationflags=(
            subprocess.CREATE_NO_WINDOW
            if os.name == "nt" else 0
        ),
        shell=False
    )

    if resultat.returncode != 0:
        raise RuntimeError("Commande Docker en erreur.")

    return resultat.stdout.strip()


def inspecter_conteneur(expected_id=None):

    endpoint = docker(
        "context", "inspect", CONTEXT,
        "--format", "{{.Endpoints.docker.Host}}"
    )

    if endpoint != "npipe:////./pipe/dockerDesktopLinuxEngine":
        raise RuntimeError("Moteur Docker non autorise.")

    donnees = json.loads(
        docker("inspect", "--type", "container", CONTAINER)
    )[0]

    if (
        donnees["Name"] != "/" + CONTAINER
        or donnees["Config"]["Image"] != IMAGE
    ):
        raise RuntimeError("Conteneur non conforme.")

    if expected_id and donnees["Id"] != expected_id:
        raise RuntimeError("Identite du conteneur modifiee.")

    volume_valide = any(
        montage.get("Type") == "volume"
        and montage.get("Name") == VOLUME
        and montage.get("Destination") == "/opt/oracle/oradata"
        and montage.get("RW") is True
        for montage in donnees["Mounts"]
    )

    if not volume_valide:
        raise RuntimeError("Volume Oracle non conforme.")

    return donnees


def verifier_application():

    try:
        with client.open(
            API + "/inventory",
            timeout=5
        ) as reponse:
            return reponse.status == 200

    except Exception:
        return False


def verifier_oracle_interne(container_id):

    try:
        docker(
            "exec", container_id,
            "healthcheck.sh",
            timeout=10
        )
        return True

    except Exception:
        return False


def verifier_preconditions():

    conteneur = inspecter_conteneur()

    if not conteneur["State"]["Running"]:
        raise RuntimeError("Oracle non actif.")

    if not verifier_oracle_interne(conteneur["Id"]):
        raise RuntimeError("Oracle non Healthy.")

    if not verifier_application():
        raise RuntimeError("Application non disponible.")

    return conteneur["Id"]


def restaurer(container_id):

    debut = time.monotonic()

    etat = inspecter_conteneur(container_id)

    if not etat["State"]["Running"]:
        docker("start", container_id)

    consecutifs = 0

    while time.monotonic() - debut < RECOVERY_TIMEOUT:

        if verifier_application():
            consecutifs += 1
        else:
            consecutifs = 0

        if (
            consecutifs >= 3
            and verifier_oracle_interne(container_id)
        ):
            return round(time.monotonic() - debut, 3)

        time.sleep(2)

    raise RuntimeError("Recuperation non confirmee.")




def verifier_secours_avant_arret():

    script = (
        Path(__file__).resolve().parent
        / "ccc_shutdown_check_rescue.ps1"
    )

    if not script.is_file():
        raise RuntimeError("Script de verification absent.")

    resultat = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy", "Bypass",
            "-File", str(script)
        ],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=25,
        check=True,
        shell=False
    )

    if "SHUTDOWN RESCUE PREFLIGHT : OK" not in resultat.stdout:
        raise RuntimeError("Protection secours non confirmee.")

    return True


def enregistrer_autorisation(experiment_id, container_id):

    if MANIFEST.exists():
        raise RuntimeError("Autorisation de secours deja presente.")

    donnees = {
        "experiment_id": experiment_id,
        "container_id": container_id,
        "stop_intent": True,
        "stop_requested_epoch": time.time()
    }

    temporaire = MANIFEST.with_name(
        experiment_id + ".rescue.tmp"
    )

    with temporaire.open("x", encoding="utf-8") as fichier:
        json.dump(donnees, fichier, indent=2)
        fichier.flush()
        os.fsync(fichier.fileno())

    os.replace(temporaire, MANIFEST)


def executer(experiment_id, rehearsal=False):

    if rehearsal:

        if os.environ.get("CCC_SHUTDOWN_REHEARSAL") != "1":
            raise RuntimeError("Repetition non autorisee.")

    elif not LIVE_INJECTION_ENABLED:
        raise RuntimeError(
            "Injection reelle non encore autorisee."
        )

    with verrou_docker():

        if LOCK.exists() or MANIFEST.exists():
            raise RuntimeError("Restauration ou experience active.")

        executer_sous_verrou(experiment_id, rehearsal)


def executer_sous_verrou(experiment_id, rehearsal=False):

    if os.environ.get("CCC_SHUTDOWN_ARMED") != "1":
        raise RuntimeError("Watchdog non autorise.")

    if not re.fullmatch(r"[0-9a-f]{32}", experiment_id):
        raise RuntimeError("Identifiant invalide.")

    container_id = verifier_preconditions()

    if os.environ.get("CCC_SHUTDOWN_CONTAINER_ID") != container_id:
        raise RuntimeError("Identite Docker non autorisee.")

    WATCHDOG_DIR.mkdir(parents=True, exist_ok=True)
    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    go = WATCHDOG_DIR / (experiment_id + ".shutdown.go")
    cancel = WATCHDOG_DIR / (experiment_id + ".shutdown.cancel")

    ready = WATCHDOG_DIR / (experiment_id + ".shutdown.ready")

    prefixe = (
        "shutdown_rehearsal_"
        if rehearsal
        else "shutdown_"
    )

    fichier = RESULT_DIR / (
        prefixe + experiment_id + ".json"
    )

    if ready.exists():
        raise RuntimeError("Signal READY deja present.")

    if go.exists() or cancel.exists() or fichier.exists():
        raise RuntimeError("Experience deja utilisee.")

    with LOCK.open("x", encoding="utf-8") as signal:
        signal.write(experiment_id)

    rapport = {
        "scenario": (
            "oracle_shutdown_rehearsal"
            if rehearsal
            else "oracle_shutdown"
        ),
        "rehearsal": rehearsal,
        "experiment_id": experiment_id,
        "timestamp_utc": utc_now(),
        "container": CONTAINER,
        "outage_seconds_requested": OUTAGE_SECONDS,
        "recovery_confirmed": False,
        "status": "failed"
    }

    arret_tente = False
    arret_confirme = False
    etat_incertain = False
    propre = False

    try:

        with ready.open("x", encoding="utf-8") as signal:
            signal.write(experiment_id)
            signal.flush()
            os.fsync(signal.fileno())

        print("SHUTDOWN_WATCHDOG_READY", flush=True)

        limite = time.monotonic() + 10

        while not go.exists():

            if cancel.exists() or time.monotonic() >= limite:
                rapport["status"] = "cancelled"
                propre = True
                return

            time.sleep(0.2)

        if cancel.exists():
            rapport["status"] = "cancelled"
            propre = True
            return

        if rehearsal:

            rapport["status"] = "rehearsal_completed"
            rapport["handshake_confirmed"] = True
            rapport["injection_performed"] = False

            propre = True

            return

        inspecter_conteneur(container_id)

        try:

            verifier_secours_avant_arret()

        except Exception as erreur:

            rapport["status"] = "cancelled"
            rapport["reason"] = "rescue_preflight_failed"
            rapport["error_type"] = type(erreur).__name__
            propre = True

            return

        rapport["rescue_preflight_confirmed"] = True

        if cancel.exists():

            rapport["status"] = "cancelled"
            propre = True

            return

        enregistrer_autorisation(
            experiment_id,
            container_id
        )

        if cancel.exists():

            rapport["status"] = "cancelled"
            propre = True

            return

        arret_tente = True

        rapport["stop_requested_at_utc"] = utc_now()

        docker(
            "stop", "--timeout", "60",
            container_id,
            timeout=90
        )

        if inspecter_conteneur(container_id)["State"]["Running"]:
            raise RuntimeError("Arret non confirme.")

        arret_confirme = True

        rapport["stopped_at_utc"] = utc_now()

        confirmation_arret = WATCHDOG_DIR / (
            experiment_id + ".shutdown.stopped"
        )

        temporaire_arret = confirmation_arret.with_suffix(".tmp")

        with temporaire_arret.open("x", encoding="utf-8") as sortie:

            json.dump({
                "experiment_id": experiment_id,
                "container_id": container_id,
                "watchdog_pid": os.getpid(),
                "confirmed_epoch": time.time()
            }, sortie)

            sortie.flush()
            os.fsync(sortie.fileno())

        os.replace(temporaire_arret, confirmation_arret)


        debut_panne = time.monotonic()

        while time.monotonic() - debut_panne < OUTAGE_SECONDS:

            if cancel.exists():
                break

            time.sleep(0.2)

        rapport["outage_seconds_observed"] = round(
            time.monotonic() - debut_panne, 3
        )

        rapport["status"] = (
            "cancelled" if cancel.exists() else "completed"
        )

    except BaseException as erreur:

        etat_incertain = arret_tente and (
            not arret_confirme
            or isinstance(erreur, subprocess.TimeoutExpired)
        )

        rapport["status"] = "failed"
        rapport["error_type"] = type(erreur).__name__

    finally:

        if arret_tente and not etat_incertain:

            try:
                rapport["recovery_started_at_utc"] = utc_now()
                rapport["recovery_seconds"] = restaurer(container_id)
                rapport["recovery_confirmed"] = True
                propre = not etat_incertain

            except BaseException as erreur:

                rapport["status"] = "failed"
                rapport["recovery_error_type"] = type(erreur).__name__

        if etat_incertain:
            rapport["rescue_required"] = True

        rapport["finished_at_utc"] = utc_now()

        with fichier.open("x", encoding="utf-8") as sortie:
            json.dump(rapport, sortie, indent=2)

        if propre:
            MANIFEST.unlink(missing_ok=True)
            ready.unlink(missing_ok=True)
            LOCK.unlink()
        else:
            print("ALERTE : verification manuelle requise.", flush=True)

        print(json.dumps(rapport, indent=2), flush=True)


def main():

    parser = argparse.ArgumentParser()

    modes = parser.add_mutually_exclusive_group(required=True)

    modes.add_argument("--check", action="store_true")
    modes.add_argument("--run")
    modes.add_argument("--rehearse")

    args = parser.parse_args()

    if args.check:

        container_id = verifier_preconditions()

        print("Contexte Docker : OK")
        print("Identite Oracle :", container_id)
        print("Image Oracle : OK")
        print("Volume persistant : OK")
        print("Oracle interne : Healthy")
        print("Application : HTTP 200")
        print("Duree de panne souhaitee :", OUTAGE_SECONDS)
        print("Delai de recuperation :", RECOVERY_TIMEOUT)
        print("SHUTDOWN WATCHDOG : PRET")
        print("Aucun arret effectue.")

    elif args.rehearse:
        executer(args.rehearse, rehearsal=True)

    else:
        executer(args.run)


if __name__ == "__main__":
    main()
