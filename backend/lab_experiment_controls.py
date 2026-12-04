"""
Chaos Control Center - Etat des autorisations.
Lecture seule, laboratoire local.
"""

import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from backend import lab_latency, lab_disconnection, lab_timeout
from backend import lab_pool_safety
from backend.lab_experiment_guard import shutdown_active
from backend.lab_shutdown import execution_enabled as shutdown_execution_enabled


router = APIRouter(prefix="/lab", tags=["Laboratory Controls"])

ORIGIN = "http://127.0.0.1:5500"


def actif(processus):
    return (
        processus is not None
        and processus.poll() is None
    )


@router.get("/experiment-controls")
def experiment_controls(request: Request):
    adresse = request.client.host if request.client else None
    origin = request.headers.get("origin")

    if adresse not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local laboratory only")

    if origin is not None and origin != ORIGIN:
        raise HTTPException(403, "Origin not authorized")

    chaos = os.getenv("ENABLE_LOCAL_CHAOS") == "1"
    urgence = os.getenv("ENABLE_LOCAL_EMERGENCY_STOP") == "1"

    oracle_shutdown_active = shutdown_active()

    experience_active = (
        oracle_shutdown_active
        or
        actif(lab_latency.watchdog_process)
        or actif(lab_disconnection.watchdog_process)
        or actif(lab_timeout.watchdog_process)
        or lab_pool_safety.experience_active()
    )

    informations = {
        "network_latency_enabled": (
            chaos
            and urgence
            and os.getenv("ENABLE_LOCAL_LATENCY") == "1"
        ),
        "network_disconnection_enabled": (
            chaos
            and urgence
            and os.getenv("ENABLE_LOCAL_DISCONNECTION") == "1"
        ),
        "network_timeout_enabled": (
            chaos
            and urgence
            and os.getenv("ENABLE_LOCAL_TIMEOUT") == "1"
        ),
        "connection_pool_saturation_enabled": (
            chaos
            and urgence
            and os.getenv("ENABLE_LOCAL_POOL_SATURATION") == "1"
        ),
        "emergency_stop_enabled": urgence,
        "oracle_shutdown_enabled": shutdown_execution_enabled(),
        "oracle_shutdown_active": oracle_shutdown_active,
        "experiment_active": experience_active
    }

    entetes = {"Cache-Control": "no-store"}

    if origin == ORIGIN:
        entetes["Access-Control-Allow-Origin"] = ORIGIN
        entetes["Vary"] = "Origin"

    return JSONResponse(
        content=informations,
        headers=entetes
    )
