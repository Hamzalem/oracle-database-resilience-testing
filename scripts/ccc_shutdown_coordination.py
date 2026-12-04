"""Coordination interprocessus Oracle Shutdown."""

import msvcrt
import os

from contextlib import contextmanager
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent

LOCK_PATH = (
    ROOT / "results" / "watchdog"
    / "oracle_shutdown.coordination"
)


class CoordinationBusy(RuntimeError):
    pass


@contextmanager
def verrou_docker(chemin=LOCK_PATH):

    chemin = Path(chemin)

    chemin.parent.mkdir(parents=True, exist_ok=True)

    fd = os.open(
        chemin,
        os.O_CREAT | os.O_RDWR | os.O_BINARY,
        0o600
    )

    acquis = False

    try:

        os.lseek(fd, 0, os.SEEK_SET)

        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            acquis = True

        except OSError as erreur:
            raise CoordinationBusy(
                "Verrou indisponible."
            ) from erreur

        yield

    finally:

        try:

            if acquis:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)

        finally:
            os.close(fd)
