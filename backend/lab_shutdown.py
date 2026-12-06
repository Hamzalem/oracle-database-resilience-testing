"""Oracle Shutdown - Local laboratory controller."""

import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from backend.lab_experiment_guard import shutdown_active, network_recovery_pending


router = APIRouter(
    prefix="/lab",
    tags=["Oracle Shutdown"]
)

ORIGIN = "http://127.0.0.1:5500"
CONFIRMATION = "START_LOCAL_SHUTDOWN"


LIVE_LAUNCH_ENABLED = False


def execution_enabled():

    return (
        LIVE_LAUNCH_ENABLED
        and os.getenv("ENABLE_LOCAL_CHAOS") == "1"
        and os.getenv("ENABLE_LOCAL_EMERGENCY_STOP") == "1"
        and os.getenv("ENABLE_LOCAL_SHUTDOWN") == "1"
        and os.getenv("DB_USER") == "LOGISTIQUE_LOAD_TEST"
        and os.getenv("DB_DSN") == "127.0.0.1:21521/FREEPDB1"
    )


def entetes_cors():
    return {
        "Access-Control-Allow-Origin": ORIGIN,
        "Vary": "Origin",
        "Cache-Control": "no-store"
    }


def verifier_acces_local(request):

    client = request.client.host if request.client else None

    if client not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local laboratory only")

    origine = request.headers.get("origin")

    if origine is not None and origine != ORIGIN:
        raise HTTPException(403, "Origin not authorized")


def verifier_autorisation(request):

    verifier_acces_local(request)

    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403, "Origin required")

    if request.headers.get("x-lab-confirm") != CONFIRMATION:
        raise HTTPException(403, "Confirmation required")

    if (
        os.getenv("DB_USER") != "LOGISTIQUE_LOAD_TEST"
        or os.getenv("DB_DSN") != "127.0.0.1:21521/FREEPDB1"
    ):
        raise HTTPException(403, "Wrong Oracle environment")

    for variable in (
        "ENABLE_LOCAL_CHAOS",
        "ENABLE_LOCAL_EMERGENCY_STOP",
        "ENABLE_LOCAL_SHUTDOWN"
    ):

        if os.getenv(variable) != "1":
            raise HTTPException(403, "Oracle Shutdown disabled")


@router.get("/shutdown/status")
def statut_shutdown(request: Request):

    verifier_acces_local(request)

    actif = shutdown_active()

    return JSONResponse(
        content={
            "scenario": "oracle_shutdown",
            "execution_enabled": execution_enabled(),
            "experiment_active": actif,
            "status": (
                "active_or_recovery_pending"
                if actif
                else ("idle" if execution_enabled() else "disabled")
            )
        },
        headers=entetes_cors()
    )


@router.options("/shutdown/start", include_in_schema=False)
def options_shutdown(request: Request):

    verifier_acces_local(request)

    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403, "Origin required")

    if request.headers.get(
        "access-control-request-method"
    ) != "POST":
        raise HTTPException(403, "Method not authorized")

    entetes = {
        valeur.strip().lower()
        for valeur in request.headers.get(
            "access-control-request-headers", ""
        ).split(",")
        if valeur.strip()
    }

    if not entetes.issubset(
        {"x-lab-confirm", "content-type"}
    ):
        raise HTTPException(403, "Headers not authorized")

    headers = entetes_cors()

    headers.update({
        "Access-Control-Allow-Methods": "POST",
        "Access-Control-Allow-Headers":
            "X-Lab-Confirm, Content-Type"
    })

    return Response(
        status_code=204,
        headers=headers
    )


@router.post("/shutdown/start")
def lancer_shutdown(request: Request):

    try:
        verifier_autorisation(request)

    except HTTPException as erreur:

        headers = (
            entetes_cors()
            if request.headers.get("origin") == ORIGIN
            else {}
        )

        return JSONResponse(
            status_code=erreur.status_code,
            content={"detail": erreur.detail},
            headers=headers
        )

    if shutdown_active():

        return JSONResponse(
            status_code=409,
            content={
                "detail": "Shutdown or recovery still active"
            },
            headers=entetes_cors()
        )

    if not execution_enabled():

        return JSONResponse(
            status_code=503,
            content={
                "detail": "Shutdown safety integration incomplete"
            },
            headers=entetes_cors()
        )

    return lancer_experience_shutdown(
        request,
        rehearsal=False
    )


@router.options("/shutdown/rehearse", include_in_schema=False)
def options_repetition(request: Request):

    return options_shutdown(request)


@router.post("/shutdown/rehearse")
def lancer_repetition_shutdown(request: Request):

    return lancer_experience_shutdown(
        request,
        rehearsal=True
    )


def lancer_experience_shutdown(request: Request, rehearsal=True):

    import json
    import re
    import subprocess
    import sys
    import time

    from pathlib import Path
    from uuid import uuid4

    from backend import (
        lab_latency,
        lab_disconnection,
        lab_timeout,
        lab_pool_safety,
        lab_safety
    )

    from backend.lab_experiment_guard import (
        launch_lock,
        shutdown_cancel_token
    )

    try:
        verifier_autorisation(request)

    except HTTPException as erreur:
        return JSONResponse(
            status_code=erreur.status_code,
            content={"detail": erreur.detail},
            headers=entetes_cors()
        )

    if not rehearsal and not execution_enabled():

        return JSONResponse(
            status_code=503,
            content={"detail": "Live injection disabled"},
            headers=entetes_cors()
        )

    jeton_annulation = shutdown_cancel_token()

    def verifier_annulation():

        if shutdown_cancel_token() != jeton_annulation:
            raise RuntimeError("Emergency cancellation requested")

    if not launch_lock.acquire(blocking=False):
        return JSONResponse(
            status_code=409,
            content={"detail": "Experiment launch in progress"},
            headers=entetes_cors()
        )

    urgence_acquise = False
    processus = None
    cancel = None

    try:

        urgence_acquise = lab_safety.operation_lock.acquire(
            blocking=False
        )

        if not urgence_acquise:
            raise RuntimeError("Emergency Stop active")

        if network_recovery_pending():
            raise RuntimeError("Network recovery pending")

        if shutdown_active():
            raise RuntimeError("Shutdown active")

        if lab_pool_safety.experience_active():
            raise RuntimeError("Pool experiment active")

        for p in (
            lab_latency.watchdog_process,
            lab_disconnection.watchdog_process,
            lab_timeout.watchdog_process
        ):
            if p is not None and p.poll() is None:
                raise RuntimeError("Network experiment active")

        verifier_annulation()

        lab_safety.operation_lock.release()
        urgence_acquise = False

        lab_timeout.verifier_proxy()

        racine = Path(__file__).resolve().parent.parent

        scripts = racine / "scripts"
        dossier = racine / "results" / "watchdog"

        dossier.mkdir(parents=True, exist_ok=True)

        # Verification de la protection Windows.
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy", "Bypass",
                "-File",
                str(scripts / "ccc_shutdown_check_rescue.ps1")
            ],
            capture_output=True,
            timeout=30,
            check=True,
            shell=False
        )

        # Identification du conteneur local.
        identite = subprocess.run(
            [
                "docker", "--context", "desktop-linux",
                "inspect", "--format", "{{.Id}}",
                "oracle-lab"
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
            shell=False
        ).stdout.strip()

        if not re.fullmatch(r"[0-9a-f]{64}", identite):
            raise RuntimeError("Unexpected container identity")

        identifiant = uuid4().hex

        ready = dossier / (
            identifiant + ".shutdown.ready"
        )

        go = dossier / (
            identifiant + ".shutdown.go"
        )

        cancel = dossier / (
            identifiant + ".shutdown.cancel"
        )

        log = dossier / (
            identifiant + (
                ".shutdown.rehearsal.log"
                if rehearsal
                else ".shutdown.log"
            )
        )

        verrou = dossier / "oracle_shutdown.active"

        rapport = (
            racine / "results" / "experiments"
            / (
                ("shutdown_rehearsal_" if rehearsal else "shutdown_")
                + identifiant + ".json"
            )
        )

        environnement = os.environ.copy()

        environnement["CCC_SHUTDOWN_ARMED"] = "1"
        environnement["CCC_SHUTDOWN_REHEARSAL"] = (
            "1" if rehearsal else "0"
        )
        environnement["CCC_SHUTDOWN_CONTAINER_ID"] = identite

        # Le mode reel reste soumis aux deux protections :
        # LIVE_LAUNCH_ENABLED et LIVE_INJECTION_ENABLED.

        verifier_annulation()

        with log.open("x", encoding="utf-8") as sortie:

            processus = subprocess.Popen(
                [
                    str(Path(sys._base_executable).resolve(strict=True)),
                    str(scripts / "ccc_shutdown_watchdog.py"),
                    "--rehearse" if rehearsal else "--run",
                    identifiant
                ],
                cwd=str(racine),
                env=environnement,
                stdin=subprocess.DEVNULL,
                stdout=sortie,
                stderr=subprocess.STDOUT,
                creationflags=(
                    subprocess.CREATE_NEW_PROCESS_GROUP
                    | subprocess.CREATE_NO_WINDOW
                ),
                shell=False
            )

        limite = time.monotonic() + 30

        while time.monotonic() < limite:

            verifier_annulation()

            if processus.poll() is not None:
                raise RuntimeError("Watchdog exited before READY")

            if ready.exists() and verrou.exists():

                if (
                    ready.read_text(encoding="utf-8").strip()
                    == identifiant
                    and verrou.read_text(encoding="utf-8").strip()
                    == identifiant
                ):
                    break

            time.sleep(0.1)

        else:
            raise RuntimeError("READY not confirmed")

        urgence_acquise = lab_safety.operation_lock.acquire(
            blocking=False
        )

        if not urgence_acquise:
            raise RuntimeError("Emergency Stop active")

        verifier_annulation()

        if cancel.exists():
            raise RuntimeError("Cancellation requested")

        with go.open("x", encoding="utf-8") as signal:
            signal.write("GO")

        verifier_annulation()

        lab_safety.operation_lock.release()
        urgence_acquise = False

        if not rehearsal:

            return JSONResponse(
                status_code=202,
                content={
                    "scenario": "oracle_shutdown",
                    "experiment_id": identifiant,
                    "status": "accepted",
                    "outage_seconds_requested": 12,
                    "rescue_preflight": True,
                    "recovery_confirmed": False,
                    "report_pending": True
                },
                headers=entetes_cors()
            )

        if processus.wait(timeout=20) != 0:
            raise RuntimeError("Rehearsal process failed")

        resultat = json.loads(
            rapport.read_text(encoding="utf-8")
        )

        if (
            resultat.get("experiment_id") != identifiant
            or resultat.get("status") != "rehearsal_completed"
            or resultat.get("rehearsal") is not True
            or resultat.get("handshake_confirmed") is not True
            or resultat.get("injection_performed") is not False
            or shutdown_active()
        ):
            raise RuntimeError("Rehearsal not confirmed")

        return JSONResponse(
            content={
                **resultat,
                "rescue_preflight": True,
                "result_file": str(rapport.relative_to(racine))
            },
            headers=entetes_cors()
        )

    except Exception as erreur:

        if processus is not None and processus.poll() is None:
            if cancel is not None:
                try:
                    cancel.touch(exist_ok=True)
                except OSError:
                    pass

        return JSONResponse(
            status_code=503,
            content={
                "detail": "Shutdown rehearsal not confirmed",
                "error_type": type(erreur).__name__
            },
            headers=entetes_cors()
        )

    finally:

        if urgence_acquise:
            lab_safety.operation_lock.release()

        launch_lock.release()


@router.get("/shutdown/report/{experiment_id}")
def consulter_rapport_shutdown(
    experiment_id: str,
    request: Request
):

    import json
    import re

    from pathlib import Path

    verifier_acces_local(request)

    if not re.fullmatch(r"[0-9a-f]{32}", experiment_id):

        raise HTTPException(400, "Invalid experiment ID")

    racine = Path(__file__).resolve().parent.parent

    fichier = (
        racine / "results" / "experiments"
        / ("shutdown_" + experiment_id + ".json")
    )

    if not fichier.is_file():

        return JSONResponse(
            status_code=404,
            content={
                "experiment_id": experiment_id,
                "status": "report_not_available",
                "recovery_confirmed": False
            },
            headers=entetes_cors()
        )

    try:

        rapport = json.loads(
            fichier.read_text(encoding="utf-8")
        )

        if (
            rapport.get("experiment_id") != experiment_id
            or rapport.get("scenario") != "oracle_shutdown"
        ):
            raise RuntimeError("Invalid report identity")

    except Exception:

        raise HTTPException(
            503,
            "Shutdown report not confirmed"
        )

    actif = shutdown_active()

    champs = (
        "experiment_id",
        "scenario",
        "status",
        "container",
        "outage_seconds_requested",
        "outage_seconds_observed",
        "recovery_seconds",
        "recovery_confirmed",
        "rescue_required",
        "timestamp_utc",
        "finished_at_utc",
        "reason",
        "error_type"
    )

    resultat = {
        cle: rapport[cle]
        for cle in champs
        if cle in rapport
    }

    resultat["safety_lock_active"] = actif

    resultat["recovery_confirmed"] = (
        rapport.get("recovery_confirmed") is True
        and not actif
    )

    return JSONResponse(
        content=resultat,
        headers=entetes_cors()
    )
