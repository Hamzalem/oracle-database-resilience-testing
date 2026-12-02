"""
Chaos Control Center - Shared experiment launch lock.

Coordinates experiment startup within one FastAPI process.
It does not replace proxy-state checks or watchdog recovery.
"""

import threading

launch_lock = threading.Lock()
