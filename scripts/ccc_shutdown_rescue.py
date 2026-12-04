"""Oracle Shutdown - Independent recovery protection."""

import argparse
import json
import math
import re
import time

from datetime import datetime, timezone

from ccc_shutdown_coordination import (
    verrou_docker,
    CoordinationBusy
)

from ccc_shutdown_watchdog import (
    WATCHDOG_DIR,
    LOCK,
    docker,
    inspecter_conteneur,
    verifier_preconditions,
    verifier_oracle_interne,
    verifier_application
)


MANIFEST = WATCHDOG_DIR / "oracle_shutdown.rescue.json"

LOG = WATCHDOG_DIR / "oracle_shutdown_rescue.log"

SECURITY_DELAY = 120


def journal(message):

    timestamp = datetime.now(timezone.utc).isoformat()

    ligne = timestamp + " | " + message

    WATCHDOG_DIR.mkdir(parents=True, exist_ok=True)

    with LOG.open("a", encoding="utf-8") as fichier:
        fichier.write(ligne + "\n")

    print(ligne, flush=True)


def lire_autorisation():

    if not MANIFEST.exists():
        return None

    if not LOCK.is_file():
        raise RuntimeError("Verrou experience absent.")

    donnees = json.loads(
        MANIFEST.read_text(encoding="utf-8")
    )

    experiment_id = donnees.get("experiment_id", "")
    container_id = donnees.get("container_id", "")

    if not re.fullmatch(r"[0-9a-f]{32}", experiment_id):
        raise RuntimeError("Identifiant experience invalide.")

    if not re.fullmatch(r"[0-9a-f]{64}", container_id):
        raise RuntimeError("Identifiant conteneur invalide.")

    if LOCK.read_text(encoding="utf-8").strip() != experiment_id:
        raise RuntimeError("Experience non concordante.")

    if donnees.get("stop_intent") is not True:
        raise RuntimeError("Arret non autorise.")

    timestamp = donnees.get("stop_requested_epoch")

    if (
        type(timestamp) not in (int, float)
        or not math.isfinite(timestamp)
        or timestamp <= 0
        or timestamp > time.time()
    ):
        raise RuntimeError("Horodatage invalide.")

    return donnees


def decider_action(running, status):

    if running is True and status == "running":
        return "verify"

    if running is False and status == "exited":
        return "start"

    return "refuse"


def restaurer_si_necessaire():

    if not MANIFEST.exists():

        # Verification periodique sans autorisation de panne.
        etat = inspecter_conteneur()["State"]

        if (
            etat["Running"] is not True
            or etat["Status"] != "running"
        ):
            raise RuntimeError(
                "Oracle indisponible sans autorisation de secours."
            )

        print("Secours au repos : acces Docker confirme.")
        return

    try:

        with verrou_docker():

            donnees = lire_autorisation()

            if donnees is None:
                return

            ecoule = (
                time.time()
                - donnees["stop_requested_epoch"]
            )

            if ecoule < SECURITY_DELAY:
                journal("Delai de securite non atteint.")
                return

            experiment_id = donnees["experiment_id"]
            container_id = donnees["container_id"]

            etat = inspecter_conteneur(container_id)["State"]

            action = decider_action(
                etat["Running"],
                etat["Status"]
            )

            if action == "refuse":
                raise RuntimeError("Etat Docker inattendu.")

            cancel = WATCHDOG_DIR / (
                experiment_id + ".shutdown.cancel"
            )

            cancel.touch(exist_ok=True)

            if action == "start":

                journal("SECOURS : redemarrage Oracle demande.")

                docker(
                    "start",
                    container_id,
                    timeout=90
                )

                journal("Commande docker start terminee.")

            else:

                journal("Oracle deja actif.")

            if (
                verifier_oracle_interne(container_id)
                and verifier_application()
            ):
                journal("Oracle et application disponibles.")
                journal("Validation finale manuelle requise.")

            else:
                journal("Recuperation encore non confirmee.")

            # Les marqueurs sont conserves.
            # Ils ne seront nettoyes qu'apres validation.

    except CoordinationBusy:

        print("Watchdog principal actif : aucune intervention.")

    except Exception as erreur:

        journal(
            "ALERTE SECOURS : "
            + type(erreur).__name__
        )

        raise


def autotest():

    assert decider_action(True, "running") == "verify"

    assert decider_action(False, "exited") == "start"

    assert decider_action(True, "restarting") == "refuse"

    assert decider_action(False, "dead") == "refuse"

    assert decider_action(False, "created") == "refuse"

    print("Decision de redemarrage : OK")
    print("Refus des etats inattendus : OK")
    print("Aucune commande Docker executee.")


def main():

    parser = argparse.ArgumentParser()

    modes = parser.add_mutually_exclusive_group(
        required=True
    )

    modes.add_argument("--check", action="store_true")
    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--rescue", action="store_true")

    args = parser.parse_args()

    if args.self_test:

        autotest()

    elif args.check:

        if LOCK.exists() or MANIFEST.exists():
            raise RuntimeError("Experience ou secours actif.")

        container_id = verifier_preconditions()

        with verrou_docker():

            print("Verrou de coordination : OK")
            print("Identite Oracle :", container_id)
            print("Oracle : Healthy")
            print("Autorisation de secours active : NON")
            print("Delai de securite :", SECURITY_DELAY)
            print("SHUTDOWN RESCUE : PRET")
            print("Aucun arret effectue.")

    else:

        restaurer_si_necessaire()


if __name__ == "__main__":
    main()
