import os
from pathlib import Path

import oracledb
from dotenv import load_dotenv

project_dir = Path(__file__).resolve().parent.parent
load_dotenv(project_dir / ".env")

pool = None
pool_supervision = None


def initialiser_pool():
    global pool

    pool = oracledb.create_pool(
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        dsn=os.environ["DB_DSN"],
        min=1,
        max=5,
        increment=1,
        getmode=oracledb.POOL_GETMODE_TIMEDWAIT,
        wait_timeout=3000,
        ping_interval=15,
    )

    print("Pool Oracle initialise avec succes !")



def initialiser_pool_supervision():
    """Pool independant reserve aux controles de sante."""

    global pool_supervision

    if pool_supervision is not None:
        return

    pool_supervision = oracledb.create_pool(
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        dsn=os.environ["DB_DSN"],
        min=0,
        max=1,
        increment=1,
        getmode=oracledb.POOL_GETMODE_TIMEDWAIT,
        wait_timeout=3000,
        ping_interval=15,
        tcp_connect_timeout=3.0,
        retry_count=0,
    )


def fermer_pool_supervision():

    global pool_supervision

    if pool_supervision is not None:
        pool_supervision.close()
        pool_supervision = None


def tester_pool():
    with pool.acquire() as connection:
        connection.call_timeout = 5000

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT product_name, quantity
                FROM INVENTORY
                ORDER BY inventory_id
            """)

            for produit, quantite in cursor:
                print(f"{produit} : {quantite} unites")


if __name__ == "__main__":
    try:
        initialiser_pool()
        tester_pool()
    except oracledb.Error as erreur:
        print("Erreur Oracle :", erreur)
    finally:
        if pool is not None:
            pool.close()