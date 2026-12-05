"""
Chaos Control Center - Shared experiment launch lock.

Coordinates experiment startup within one FastAPI process.
It does not replace proxy-state checks or watchdog recovery.
"""

import threading
from pathlib import Path

launch_lock = threading.Lock()


def shutdown_active(dossier=None):
    """Bloque les experiences pendant Shutdown ou restauration."""

    if dossier is None:
        dossier = (
            Path(__file__).resolve().parent.parent
            / "results" / "watchdog"
        )

    dossier = Path(dossier)

    for nom in (
        "oracle_shutdown.active",
        "oracle_shutdown.rescue.json"
    ):

        try:
            (dossier / nom).lstat()
            return True

        except FileNotFoundError:
            continue

        except OSError:
            # En cas de doute, refuser le lancement.
            return True

    return False


_shutdown_cancel_lock = threading.Lock()
_shutdown_cancel_generation = 0


def shutdown_cancel_token():

    with _shutdown_cancel_lock:
        return _shutdown_cancel_generation


def signal_shutdown_cancel():

    global _shutdown_cancel_generation

    with _shutdown_cancel_lock:
        _shutdown_cancel_generation += 1


def network_recovery_pending(dossier=None):
    """Bloque les experiences si un secours reseau reste arme."""

    if dossier is None:
        dossier = (
            Path(__file__).resolve().parent.parent
            / "results" / "watchdog"
        )

    try:
        (Path(dossier) / "network_latency.rescue.json").lstat()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return True
