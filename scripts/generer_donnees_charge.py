
import argparse
import random
from collections import defaultdict
from dotenv import dotenv_values
import oracledb

TABLES = (
    "WAREHOUSES", "INVENTORY", "ORDERS",
    "SHIPMENTS", "SHIPMENT_EVENTS"
)

OBJECTIFS = [10, 500, 5000, 2000, 5000]


def verifier_schema(cursor):
    cursor.execute("""
        SELECT SYS_CONTEXT('USERENV', 'SESSION_USER'),
               SYS_CONTEXT('USERENV', 'CON_NAME')
        FROM DUAL
    """)
    utilisateur, pdb = cursor.fetchone()

    if utilisateur != "LOGISTIQUE_LOAD_TEST" or pdb != "FREEPDB1":
        raise RuntimeError("Connexion au mauvais schema Oracle.")

    cursor.execute("SELECT table_name FROM USER_TABLES")
    tables = {ligne[0] for ligne in cursor.fetchall()}

    if tables != set(TABLES):
        raise RuntimeError("Structure du schema inattendue.")

    for table in TABLES:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        if cursor.fetchone()[0] != 0:
            raise RuntimeError(
                f"{table} n'est pas vide. Generation annulee."
            )


def generer(cursor):
    rng = random.Random(47)

    # 1. Entrepots
    entrepots = [
        (f"LAB_ENTREPOT_{i:02d}", f"Ville_Test_{i}", 100000)
        for i in range(1, 11)
    ]

    cursor.executemany("""
        INSERT INTO WAREHOUSES
        (warehouse_name, city, capacity)
        VALUES (:1, :2, :3)
    """, entrepots)

    cursor.execute(
        "SELECT warehouse_id FROM WAREHOUSES ORDER BY warehouse_id"
    )
    ids_entrepots = [ligne[0] for ligne in cursor]

    # 2. Produits
    produits = [
        (
            ids_entrepots[i % len(ids_entrepots)],
            f"LAB_PRODUIT_{i + 1:05d}",
            1000,
            round(rng.uniform(50, 8000), 2)
        )
        for i in range(500)
    ]

    cursor.executemany("""
        INSERT INTO INVENTORY
        (warehouse_id, product_name, quantity, unit_price)
        VALUES (:1, :2, :3, :4)
    """, produits)

    cursor.execute(
        "SELECT inventory_id FROM INVENTORY ORDER BY inventory_id"
    )
    ids_produits = [ligne[0] for ligne in cursor]

    # 3. Commandes et consommation du stock
    commandes = []
    consommation = defaultdict(int)

    for i in range(1, 5001):
        produit = rng.choice(ids_produits)
        quantite = rng.randint(1, 5)
        statut = "SHIPPED" if i <= 1000 else "CONFIRMED"

        commandes.append((
            produit,
            f"Client_Test_{i:05d}",
            quantite,
            statut,
            f"LOAD-REQ-{i:06d}"
        ))
        consommation[produit] += quantite

    cursor.executemany("""
        INSERT INTO ORDERS
        (inventory_id, customer_name, quantity_ordered,
         order_status, request_id)
        VALUES (:1, :2, :3, :4, :5)
    """, commandes)

    # Deduire les quantites commandees du stock
    cursor.executemany("""
        UPDATE INVENTORY
        SET quantity = quantity - :qte
        WHERE inventory_id = :id
          AND quantity >= :qte
    """, [
        {"qte": qte, "id": produit}
        for produit, qte in consommation.items()
    ])

    if cursor.rowcount != len(consommation):
        raise RuntimeError("Erreur de mise a jour des stocks.")

    cursor.execute("""
        SELECT order_id
        FROM ORDERS
        ORDER BY request_id
    """)
    ids_commandes = [ligne[0] for ligne in cursor]

    # 4. Expeditions
    expeditions = [
        (
            ids_commandes[i],
            f"LOAD-TRK-{i + 1:06d}",
            "SHIPPED" if i < 1000 else "PREPARING"
        )
        for i in range(2000)
    ]

    cursor.executemany("""
        INSERT INTO SHIPMENTS
        (order_id, tracking_number, shipment_status)
        VALUES (:1, :2, :3)
    """, expeditions)

    cursor.execute("""
        SELECT shipment_id
        FROM SHIPMENTS
        ORDER BY tracking_number
    """)
    ids_expeditions = [ligne[0] for ligne in cursor]

    # 5. Evenements de livraison
    evenements = []

    for i, expedition in enumerate(ids_expeditions):
        evenements.append((
            expedition, "CREATED", "Expedition creee"
        ))
        evenements.append((
            expedition, "PREPARING", "Preparation en cours"
        ))

        if i < 1000:
            evenements.append((
                expedition, "SHIPPED", "Colis expedie"
            ))

    cursor.executemany("""
        INSERT INTO SHIPMENT_EVENTS
        (shipment_id, event_type, event_description)
        VALUES (:1, :2, :3)
    """, evenements)

    # Verification avant validation
    for table, attendu in zip(TABLES, OBJECTIFS):
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        obtenu = cursor.fetchone()[0]

        print(f"{table}: {obtenu} / {attendu}")

        if obtenu != attendu:
            raise RuntimeError(f"Nombre incorrect pour {table}.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--run", action="store_true",
        help="Autoriser la generation des donnees"
    )
    args = parser.parse_args()

    if not args.run:
        print("MODE SECURITE : aucune insertion effectuee.")
        print("Objectif : 12 510 enregistrements.")
        print("Utiliser --run pour autoriser la generation.")
        return

    config = dotenv_values(".env.load")

    if (
        config.get("DB_USER") != "LOGISTIQUE_LOAD_TEST"
        or config.get("DB_DSN") !=
        "127.0.0.1:21521/FREEPDB1"
    ):
        raise RuntimeError("Configuration Oracle non autorisee.")

    with oracledb.connect(
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        dsn=config["DB_DSN"]
    ) as connection:

        try:
            with connection.cursor() as cursor:
                verifier_schema(cursor)
                print("=== GENERATION DES DONNEES ===")
                generer(cursor)

            connection.commit()
            print("GENERATION TERMINEE : COMMIT REUSSI")

        except Exception:
            connection.rollback()
            print("ERREUR : transaction annulee.")
            raise


if __name__ == "__main__":
    main()
