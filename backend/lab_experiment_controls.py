"""
Chaos Control Center - Etat des autorisations.
Lecture seule, laboratoire local.
"""

import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from backend import lab_latency, lab_disconnection, lab_timeout
from backend import lab_pool_safety
from backend.lab_experiment_guard import shutdown_active, network_recovery_pending
from backend.lab_shutdown import execution_enabled as shutdown_execution_enabled


router = APIRouter(prefix="/lab", tags=["Laboratory Controls"])

ORIGIN = "http://127.0.0.1:5500"


def actif(processus):
    return (
        processus is not None
        and processus.poll() is None
    )



def network_recovery_state(proxy, watchdog_active):
    """Detecte une perturbation reseau sans watchdog actif."""

    if not isinstance(proxy, dict):
        return "unknown"

    if (
        proxy.get("name") != "oracle-proxy"
        or proxy.get("upstream") != "oracle-lab:1521"
        or not isinstance(proxy.get("enabled"), bool)
        or not isinstance(proxy.get("toxics"), list)
    ):
        return "unknown"

    if watchdog_active:
        return "watchdog_active"

    if not proxy["enabled"] or proxy["toxics"]:
        return "orphaned_fault"

    return "idle"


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

    try:
        proxy = lab_latency.lire_proxy()
    except Exception:
        proxy = None

    network_watchdog_active = (
        actif(lab_latency.watchdog_process)
        or actif(lab_disconnection.watchdog_process)
        or actif(lab_timeout.watchdog_process)
    )

    network_state = network_recovery_state(
        proxy, network_watchdog_active
    )

    network_recovery_required = network_state in (
        "orphaned_fault", "unknown"
    )

    experience_active = (
        experience_active or network_recovery_required
    )

    manifest_pending = network_recovery_pending()

    experience_active = experience_active or manifest_pending

    informations = {
        "network_manifest_pending": manifest_pending,
        "network_latency_enabled": (
            chaos
            and urgence
            and lab_latency.LIVE_NETWORK_LATENCY_ENABLED
            and os.getenv("ENABLE_LOCAL_LATENCY") == "1"
        ),
        "network_disconnection_enabled": (
            chaos
            and urgence
            and lab_disconnection.LIVE_DISCONNECTION_ENABLED
            and os.getenv("ENABLE_LOCAL_DISCONNECTION") == "1"
        ),
        "network_timeout_enabled": (
            chaos
            and urgence
            and lab_timeout.LIVE_TIMEOUT_ENABLED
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
        "network_recovery_state": network_state,
        "network_recovery_required": network_recovery_required,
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
