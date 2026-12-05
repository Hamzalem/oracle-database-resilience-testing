import time

from backend.lab_experiment_guard import shutdown_cancel_token
from scripts import ccc_network_rescue as r
from scripts import ccc_network_policy as policy


def injecter_protege(
    identifiant,
    scenario,
    processus,
    token,
    injection,
    deadline
):

    def verifier():

        if shutdown_cancel_token() != token:
            raise RuntimeError("Emergency cancellation requested")

        if processus.poll() is not None:
            raise RuntimeError("Watchdog inactive")

        if time.monotonic() >= deadline:
            raise RuntimeError("Injection deadline expired")

    if scenario not in policy.SCENARIOS:
        raise RuntimeError("Unknown scenario")

    verifier()

    r.armer_secours(
        identifiant,
        scenario=scenario
    )

    with r.verrou_docker(
        r.WATCHDOG_DIR / r.LOCK_NAME
    ):

        manifest = r.lire_manifest()
        now = time.time()

        if not r.autorisation_valide(manifest, now):
            raise RuntimeError("Invalid recovery authorization")

        if (
            manifest["experiment_id"] != identifiant
            or manifest["scenario"] != scenario
        ):
            raise RuntimeError("Wrong experiment identity")

        if now - manifest["armed_epoch"] > 10:
            raise RuntimeError("Authorization expired")

        verifier()

        if not policy.proxy_sain(r.lire_proxy()):
            raise RuntimeError("Proxy not healthy")

        verifier()

        injection()

        if processus.poll() is not None:
            raise RuntimeError("Watchdog stopped after injection")

        if shutdown_cancel_token() != token:
            raise RuntimeError("Emergency cancellation requested")

        action = policy.etat_perturbation(
            manifest,
            r.lire_proxy(),
            time.time()
        )

        if action != policy.SCENARIOS[scenario]["action"]:
            raise RuntimeError("Unexpected injected fault")


def restauration_secours(identifiant, scenario):

    try:

        resultat = r.restaurer_reseau_autorise(
            identifiant, scenario
        )

        return resultat in (
            "restored",
            "already_restored"
        )

    except Exception:

        return False


def cloturer_experience(identifiant, scenario):

    import re

    from fastapi import HTTPException
    from backend import lab_latency, lab_disconnection
    from backend import lab_timeout, lab_safety
    from backend import lab_pool_safety

    from backend.lab_experiment_guard import (
        launch_lock,
        shutdown_active
    )

    if not re.fullmatch(r"[0-9a-f]{32}", identifiant):
        raise HTTPException(400, "Invalid experiment ID")

    if scenario not in (
        "network_disconnection",
        "connection_timeout"
    ):
        raise HTTPException(400, "Invalid scenario")

    if not launch_lock.acquire(blocking=False):
        raise HTTPException(409, "Experiment operation in progress")

    operation_acquise = False

    try:

        operation_acquise = lab_safety.operation_lock.acquire(
            blocking=False
        )

        if not operation_acquise:
            raise HTTPException(409, "Emergency Stop active")

        if shutdown_active() or lab_pool_safety.experience_active():
            raise HTTPException(409, "Another experiment active")

        for module in (
            lab_latency,
            lab_disconnection,
            lab_timeout
        ):

            processus = module.watchdog_process

            if processus is not None and processus.poll() is None:
                raise HTTPException(409, "Watchdog still active")

        try:
            manifest = r.lire_manifest()
        except Exception:
            raise HTTPException(503, "Manifest unreadable")

        if manifest is None:
            raise HTTPException(404, "No active recovery manifest")

        if not r.autorisation_valide(manifest, time.time()):
            raise HTTPException(409, "Invalid recovery manifest")

        if (
            manifest["experiment_id"] != identifiant
            or manifest["scenario"] != scenario
        ):
            raise HTTPException(409, "Wrong experiment identity")

        lab_latency.verifier_oracle()

        try:

            resultat = r.cloturer_secours(
                identifiant,
                scenario=scenario
            )

        except Exception:
            raise HTTPException(503, "Closure not confirmed")

        if resultat == "wait":
            raise HTTPException(409, "Recovery delay not elapsed")

        if resultat == "no_authorization":
            raise HTTPException(404, "No active recovery manifest")

        if resultat != "closed":
            raise HTTPException(409, "Closure refused")

        return {
            "experiment_id": identifiant,
            "scenario": scenario,
            "status": "closed",
            "manifest_archived": True,
            "proxy_restored": True,
            "oracle_health": "healthy"
        }

    finally:

        if operation_acquise:
            lab_safety.operation_lock.release()

        launch_lock.release()


def autoriser_cloture(request, confirmation):

    from fastapi import HTTPException

    adresse = request.client.host if request.client else None

    if adresse not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local laboratory only")

    if request.headers.get("origin") != "http://127.0.0.1:5500":
        raise HTTPException(403, "Origin not authorized")

    if request.headers.get("x-lab-confirm") != confirmation:
        raise HTTPException(403, "Confirmation required")
