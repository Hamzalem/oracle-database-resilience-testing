import json
import unittest
import oracledb

from types import SimpleNamespace
from unittest.mock import Mock, MagicMock, patch
from fastapi import HTTPException
from backend import main


class WriteResilienceTests(unittest.TestCase):

    def test_normal_rollback(self):
        connection = Mock()

        main.rollback_write(connection)

        connection.rollback.assert_called_once()

    def test_rollback_failure(self):
        connection = Mock()
        connection.rollback.side_effect = oracledb.DatabaseError(
            SimpleNamespace(full_code="DPY-4011")
        )

        with self.assertRaises(HTTPException) as error:
            main.rollback_write(connection)

        self.assertEqual(error.exception.status_code, 503)
        connection.rollback.assert_called_once()

    def test_existing_shipment(self):
        cursor = Mock()
        cursor.fetchone.return_value = (125, "EXP-TEST", "PREPARING")

        response = main.lire_expedition_existante(cursor, 42)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.body)["shipment_id"], 125)

    def test_missing_shipment(self):
        cursor = Mock()
        cursor.fetchone.return_value = None

        self.assertIsNone(
            main.lire_expedition_existante(cursor, 42)
        )

    def test_concurrent_shipment_conflict(self):
        pool = MagicMock()
        connection = pool.acquire.return_value.__enter__.return_value
        cursor = connection.cursor.return_value.__enter__.return_value

        cursor.fetchone.side_effect = [
            None,
            ("CONFIRMED",),
            (125, "EXP-TEST", "PREPARING")
        ]

        cursor.execute.side_effect = [
            None,
            None,
            oracledb.IntegrityError(
                SimpleNamespace(code=1, full_code="ORA-00001")
            ),
            None
        ]

        with patch.object(main.database, "pool", pool):
            response = main.creer_expedition(
                main.Expedition(order_id=42)
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(json.loads(response.body)["shipment_id"], 125)

        connection.rollback.assert_called_once()
        connection.commit.assert_not_called()

    def test_ambiguous_commit(self):
        cases = [
            (
                main.creer_commande,
                main.Commande(
                    inventory_id=1,
                    customer_name="CCC_TEST",
                    quantity_ordered=1,
                    request_id="CCC_TEST"
                )
            ),
            (
                main.creer_expedition,
                main.Expedition(order_id=42)
            )
        ]

        for endpoint, payload in cases:
            with self.subTest(endpoint=endpoint.__name__):
                pool = MagicMock()
                connection = pool.acquire.return_value.__enter__.return_value
                cursor = connection.cursor.return_value.__enter__.return_value

                cursor.rowcount = 1
                cursor.fetchone.side_effect = [None, ("CONFIRMED",)]
                cursor.var.return_value.getvalue.return_value = [125]

                connection.commit.side_effect = oracledb.DatabaseError(
                    SimpleNamespace(full_code="DPY-4011")
                )

                with patch.object(main.database, "pool", pool):
                    with self.assertRaises(HTTPException) as error:
                        endpoint(payload)

                self.assertEqual(error.exception.status_code, 503)
                connection.commit.assert_called_once()
                connection.rollback.assert_called_once()
                pool.acquire.assert_called_once()


if __name__ == "__main__":
    unittest.main()
