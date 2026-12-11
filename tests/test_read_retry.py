import unittest
import oracledb

from types import SimpleNamespace
from unittest.mock import Mock
from backend.resilience import retry_read, RETRYABLE_ERRORS


def oracle_error(code):
    return oracledb.DatabaseError(
        SimpleNamespace(full_code=code)
    )


class ReadRetryTests(unittest.TestCase):

    def setUp(self):
        self.delay = Mock()
        self.counter = Mock()

    def execute(self, operation):
        return retry_read(
            operation,
            sleep=self.delay,
            on_retry=self.counter
        )

    def test_normal_read(self):
        operation = Mock(return_value="OK")

        self.assertEqual(self.execute(operation), "OK")
        operation.assert_called_once()
        self.delay.assert_not_called()
        self.counter.assert_not_called()

    def test_transient_connection_errors(self):
        for code in RETRYABLE_ERRORS:
            with self.subTest(code=code):
                self.delay.reset_mock()
                self.counter.reset_mock()

                operation = Mock(
                    side_effect=[oracle_error(code), "OK"]
                )

                self.assertEqual(self.execute(operation), "OK")
                self.assertEqual(operation.call_count, 2)
                self.delay.assert_called_once_with(0.2)
                self.counter.assert_called_once()

    def test_persistent_connection_failure(self):
        operation = Mock(
            side_effect=oracle_error("DPY-6005")
        )

        with self.assertRaises(oracledb.Error):
            self.execute(operation)

        self.assertEqual(operation.call_count, 2)
        self.counter.assert_called_once()
        self.delay.assert_called_once_with(0.2)

    def test_non_retryable_errors(self):
        for code in (
            "DPY-4005",
            "DPY-4024",
            "ORA-00001",
            "ORA-00942",
            "UNKNOWN"
        ):
            with self.subTest(code=code):
                operation = Mock(
                    side_effect=oracle_error(code)
                )

                with self.assertRaises(oracledb.Error):
                    self.execute(operation)

                operation.assert_called_once()
                self.delay.assert_not_called()
                self.counter.assert_not_called()


if __name__ == "__main__":
    unittest.main()
