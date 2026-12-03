
# Chaos Control Center - Pool Saturation Safety

import threading

HOLD_SECONDS = 8

operation_lock = threading.Lock()
stop_event = threading.Event()


def demander_arret():
    with state_lock:
        if operation_lock.locked():
            stop_event.set()


def attendre_liberation():
    return stop_event.wait(timeout=HOLD_SECONDS)


def arret_demande():
    return stop_event.is_set()


state_lock = threading.Lock()


def commencer_experience():
    with state_lock:
        if not operation_lock.acquire(blocking=False):
            return False

        stop_event.clear()
        return True


def terminer_experience():
    with state_lock:
        if operation_lock.locked():
            stop_event.clear()
            operation_lock.release()


def experience_active():
    return operation_lock.locked()
