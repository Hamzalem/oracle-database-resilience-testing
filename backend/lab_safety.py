"""
Chaos Control Center - Emergency Stop API.
Local laboratory only. Disabled by default.
"""

import json
import os
import subprocess
import threading
import re
from backend import lab_pool_safety
from backend.lab_experiment_guard import signal_shutdown_cancel

from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from fastapi import APIRouter, HTTPException, Request, Response


router = APIRouter(
    prefix="/lab",
    tags=["Laboratory Safety"]
)

PROJECT_DIR = Path(__file__).resolve().parent.parent
SCRIPT = PROJECT_DIR / "scripts" / "arret_urgence.ps1"

PROXY_URL = (
    "http://127.0.0.1:8474/proxies/oracle-proxy"
)

ALLOWED_ORIGIN = "http://127.0.0.1:5500"
CONFIRMATION = "STOP_LOCAL_FAULTS"

operation_lock = threading.Lock()


def verifier_autorisation(request):
    client = request.client.host if request.client else None

    if client not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local access only")

    if os.getenv("ENABLE_LOCAL_EMERGENCY_STOP") != "1":
        raise HTTPException(403, "Emergency API disabled")

    if os.getenv("DB_USER") != "LOGISTIQUE_LOAD_TEST":
        raise HTTPException(403, "Wrong database environment")

    if os.getenv("DB_DSN") != "127.0.0.1:21521/FREEPDB1":
        raise HTTPException(403, "Wrong Oracle connection")

    if request.headers.get("origin") != ALLOWED_ORIGIN:
        raise HTTPException(403, "Origin not authorized")

    if request.headers.get("x-lab-confirm") != CONFIRMATION:
        raise HTTPException(403, "Confirmation required")




def demander_arret_shutdown(dossier=None):
    """Demande une restauration sans executer Docker."""

    if dossier is None:
        dossier = PROJECT_DIR / "results" / "watchdog"

    dossier = Path(dossier)

    verrou = dossier / "oracle_shutdown.active"
    manifeste = dossier / "oracle_shutdown.rescue.json"

    try:
        identifiant = verrou.read_text(
            encoding="utf-8"
        ).strip()

    except FileNotFoundError:

        if manifeste.exists():
            raise RuntimeError(
                "Etat Shutdown incoherent."
            )

        return None

    if not re.fullmatch(r"[0-9a-f]{32}", identifiant):
        raise RuntimeError(
            "Identifiant Shutdown invalide."
        )

    signal = dossier / (
        identifiant + ".shutdown.cancel"
    )

    try:

        with signal.open("x", encoding="utf-8") as sortie:
            sortie.write("CANCEL\n")

    except FileExistsError:

        if not signal.is_file():
            raise RuntimeError("Signal annulation invalide.")

    return identifiant


def verifier_retablissement():
    client = build_opener(ProxyHandler({}))

    with client.open(PROXY_URL, timeout=8) as response:
        proxy = json.load(response)

    return (
        proxy.get("name") == "oracle-proxy"
        and proxy.get("upstream") == "oracle-lab:1521"
        and proxy.get("enabled") is True
        and isinstance(proxy.get("toxics"), list)
        and len(proxy["toxics"]) == 0
    )



@router.options("/emergency-stop", include_in_schema=False)
def options_arret_urgence(request: Request, response: Response):
    client = request.client.host if request.client else None

    if client not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local access only")

    if request.headers.get("origin") != ALLOWED_ORIGIN:
        raise HTTPException(403, "Origin not authorized")

    if request.headers.get("access-control-request-method") != "POST":
        raise HTTPException(403, "Method not authorized")

    entetes = {
        valeur.strip().lower()
        for valeur in request.headers.get(
            "access-control-request-headers", ""
        ).split(",")
        if valeur.strip()
    }

    if not entetes.issubset({"x-lab-confirm", "content-type"}):
        raise HTTPException(403, "Headers not authorized")

    response.headers["Access-Control-Allow-Origin"] = ALLOWED_ORIGIN
    response.headers["Access-Control-Allow-Methods"] = "POST"
    response.headers["Access-Control-Allow-Headers"] = (
        "X-Lab-Confirm, Content-Type"
    )
    response.headers["Vary"] = "Origin"
    response.status_code = 204


def restaurer_reseau():
    if not SCRIPT.is_file():
        raise HTTPException(
            503,
            "Emergency stop script missing"
        )

    try:
        resultat = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(SCRIPT)
            ],
            cwd=str(PROJECT_DIR),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=45,
            shell=False
        )

    except subprocess.TimeoutExpired:
        raise HTTPException(
            503,
            "Emergency stop timed out"
        )

    if resultat.returncode != 0:
        raise HTTPException(
            503,
            "Emergency stop script failed"
        )

    try:
        retabli = verifier_retablissement()
    except Exception:
        retabli = False

    if not retabli:
        raise HTTPException(
            503,
            "Network restoration not confirmed"
        )




def restaurer_reseau_coordonne():

    import time

    from scripts import ccc_network_rescue as r
    from scripts.ccc_shutdown_coordination import CoordinationBusy

    limite = time.monotonic() + 10

    while True:

        try:
            with r.verrou_docker(
                r.WATCHDOG_DIR / r.LOCK_NAME
            ):
                restaurer_reseau()

            return

        except CoordinationBusy:

            if time.monotonic() >= limite:
                raise HTTPException(
                    503,
                    "Network recovery lock unavailable"
                )

            time.sleep(0.5)


@router.post("/emergency-stop")
def arret_urgence(request: Request, response: Response):

    verifier_autorisation(request)

    response.headers["Access-Control-Allow-Origin"] = ALLOWED_ORIGIN
    response.headers["Vary"] = "Origin"

    signal_shutdown_cancel()

    if not operation_lock.acquire(blocking=False):

        try:
            shutdown_id = demander_arret_shutdown()

            if shutdown_id is not None:

                response.status_code = 202

                return {
                    "status": "recovery_requested",
                    "scenario": "oracle_shutdown",
                    "experiment_id": shutdown_id,
                    "oracle_health": "pending",
                    "proxy_status": "not_checked",
                    "recovery_pending": True
                }

        except Exception:
            raise HTTPException(
                503,
                "Shutdown cancellation not confirmed"
            )

        raise HTTPException(
            status_code=409,
            detail="Emergency stop already running"
        )

    try:
        # Demander la liberation des connexions du test.
        lab_pool_safety.demander_arret()

        try:
            shutdown_id = demander_arret_shutdown()

        except Exception:
            raise HTTPException(
                503,
                "Oracle shutdown cancellation not confirmed"
            )

        restaurer_reseau_coordonne()

        if shutdown_id is not None:

            return {
                "status": "recovery_requested",
                "scenario": "oracle_shutdown",
                "experiment_id": shutdown_id,
                "proxy": "oracle-proxy",
                "proxy_enabled": True,
                "active_faults": 0,
                "oracle_health": "pending",
                "recovery_pending": True
            }

        return {
            "status": "restored",
            "proxy": "oracle-proxy",
            "proxy_enabled": True,
            "active_faults": 0,
            "oracle_health": "not_checked"
        }

    finally:
        operation_lock.release()
