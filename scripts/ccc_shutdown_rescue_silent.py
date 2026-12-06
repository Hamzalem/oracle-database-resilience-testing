"""Silent launcher for independent Oracle Shutdown rescue."""

import sys
import subprocess
import traceback

from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent.parent

PYTHON = Path(sys.executable).with_name("python.exe")

SCRIPT = ROOT / "scripts" / "ccc_shutdown_rescue.py"

LOG = ROOT / "results" / "watchdog" / "shutdown_launcher.log"

LOG.parent.mkdir(parents=True, exist_ok=True)

with LOG.open("a", encoding="utf-8") as journal:

    try:

        journal.write(
            datetime.now(timezone.utc).isoformat() + "\n"
        )

        journal.flush()

        resultat = subprocess.run(
            [str(PYTHON), "-u", str(SCRIPT), "--rescue"],
            cwd=str(ROOT),
            stdin=subprocess.DEVNULL,
            stdout=journal,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
            shell=False
        )

        code = resultat.returncode

        journal.write(f"EXIT CODE : {code}\n")

    except Exception:

        traceback.print_exc(file=journal)

        code = 1

sys.exit(code)
