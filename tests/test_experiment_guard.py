import unittest
import tempfile
from pathlib import Path
from backend import lab_experiment_guard as guard


class ExperimentGuardTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)

    def test_idle_state(self):
        self.assertFalse(guard.shutdown_active(self.folder))
        self.assertFalse(guard.network_recovery_pending(self.folder))

    def test_shutdown_lock(self):
        (self.folder / "oracle_shutdown.active").touch()
        self.assertTrue(guard.shutdown_active(self.folder))

    def test_shutdown_recovery_pending(self):
        (self.folder / "oracle_shutdown.rescue.json").touch()
        self.assertTrue(guard.shutdown_active(self.folder))

    def test_network_recovery_pending(self):
        (self.folder / "network_latency.rescue.json").touch()
        self.assertTrue(
            guard.network_recovery_pending(self.folder)
        )

    def test_launch_lock(self):
        self.assertTrue(guard.launch_lock.acquire(blocking=False))

        try:
            self.assertFalse(
                guard.launch_lock.acquire(blocking=False)
            )
        finally:
            guard.launch_lock.release()

        self.assertFalse(guard.launch_lock.locked())

    def test_emergency_cancellation(self):
        before = guard.shutdown_cancel_token()
        guard.signal_shutdown_cancel()
        self.assertEqual(
            guard.shutdown_cancel_token(), before + 1
        )


if __name__ == "__main__":
    unittest.main()
