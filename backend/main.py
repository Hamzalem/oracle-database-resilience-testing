
from contextlib import asynccontextmanager
from uuid import uuid4
from fastapi.responses import JSONResponse
import os
import time
import oracledb
from pydantic import BaseModel, Field
from backend.observability import configure_observability
from fastapi import FastAPI, HTTPException, Request
from backend import database


# ==========================================
# 1. INITIALISATION DU POOL ORACLE
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    database.initialiser_pool()

    try:
        database.initialiser_pool_supervision()
        yield
    finally:
        try:
            database.fermer_pool_supervision()
        finally:
            if database.pool is not None:
                database.pool.close()
                database.pool = None


# ==========================================
# 2. APPLICATION FASTAPI
# ==========================================

app = FastAPI(
    title="API Logistique Oracle",
    description="Projet de tests de resilience Oracle",
    version="1.0.0",
    lifespan=lifespan
)
from backend.pool_metrics import OraclePoolCollector

observability_registry = configure_observability(app)
observability_registry.register(
    OraclePoolCollector(lambda: database.pool)
)
# ==========================================
# 3. MODELES PYDANTIC
# ==========================================

class Commande(BaseModel):
    inventory_id: int = Field(gt=0)
    customer_name: str = Field(min_length=1, max_length=100)
    quantity_ordered: int = Field(gt=0)
    request_id: str = Field(min_length=1, max_length=100)


class Expedition(BaseModel):
    order_id: int = Field(gt=0)


# ==========================================
# 4. PAGE D'ACCUEIL
# ==========================================

@app.get("/")
def accueil():
    return {
        "message": "Bienvenue dans notre API Logistique Oracle",
        "version": "1.0.0"
    }


# ==========================================
# 5. CONSULTER LES PRODUITS
# ==========================================

from backend.resilience import retry_read, error_code
from prometheus_client import Counter

read_retries = Counter(
    "ccc_oracle_read_retries_total",
    "Number of application read retry attempts",
    registry=observability_registry
)


@app.get("/inventory")
def afficher_produits():
    try:
        return retry_read(lire_produits_oracle, on_retry=read_retries.inc)
    except oracledb.Error:
        raise HTTPException(
            status_code=503,
            detail="Base Oracle temporairement indisponible"
        )


def lire_produits_oracle():
    with database.pool.acquire() as connection:
        connection.call_timeout = 5000

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT inventory_id,
                       product_name,
                       quantity,
                       unit_price
                FROM INVENTORY
                ORDER BY inventory_id
            """)

            produits = []

            for ligne in cursor:
                produits.append({
                    "inventory_id": ligne[0],
                    "product_name": ligne[1],
                    "quantity": ligne[2],
                    "unit_price": float(ligne[3])
                })

            return produits


# ==========================================
# 6. CREER UNE COMMANDE
# ==========================================


def rollback_write(connection):
    try:
        connection.rollback()
    except oracledb.Error as error:
        print(
            f"[WRITE ROLLBACK] Error={error_code(error)}",
            flush=True
        )
        raise HTTPException(
            status_code=503,
            detail="Etat de la transaction non confirme"
        ) from error


@app.post("/orders", status_code=201)
def creer_commande(commande: Commande):
    try:
        with database.pool.acquire() as connection:
            connection.call_timeout = 5000

            try:
                with connection.cursor() as cursor:

                    # ETAPE 1 : Enregistrer la commande
                    # REQUEST_ID est protege par UNIQUE
                    cursor.execute("""
                        INSERT INTO ORDERS
                        (inventory_id, customer_name,
                         quantity_ordered, order_status,
                         request_id)
                        VALUES
                        (:id, :client, :qte, 'CONFIRMED',
                         :request_id)
                    """, {
                        "id": commande.inventory_id,
                        "client": commande.customer_name,
                        "qte": commande.quantity_ordered,
                        "request_id": commande.request_id
                    })

                    # ETAPE 2 : Diminuer le stock
                    cursor.execute("""
                        UPDATE INVENTORY
                        SET quantity = quantity - :qte
                        WHERE inventory_id = :id
                        AND quantity >= :qte
                    """, {
                        "id": commande.inventory_id,
                        "qte": commande.quantity_ordered
                    })

                    if cursor.rowcount != 1:
                        raise HTTPException(
                            status_code=409,
                            detail="Stock insuffisant ou produit inexistant"
                        )

                # ETAPE 3 : Valider la transaction
                connection.commit()

                return {
                    "message": "Commande creee avec succes",
                    "request_id": commande.request_id,
                    "product_id": commande.inventory_id,
                    "quantity_ordered": commande.quantity_ordered,
                    "status": "CONFIRMED"
                }

            except oracledb.IntegrityError as erreur:
                rollback_write(connection)

                # ORA-00001 : Contrainte UNIQUE violee
                if erreur.args[0].code != 1:
                    raise

                # Verifier si REQUEST_ID existe deja
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT inventory_id,
                               customer_name,
                               quantity_ordered,
                               order_status
                        FROM ORDERS
                        WHERE request_id = :request_id
                    """, {
                        "request_id": commande.request_id
                    })
                    existante = cursor.fetchone()
                if existante is None:
                    raise
                # Verifier que la demande est identique
                if (
                    existante[0] != commande.inventory_id
                    or existante[1] != commande.customer_name
                    or existante[2] != commande.quantity_ordered
                ):
                    raise HTTPException(
                        status_code=409,
                        detail="REQUEST_ID deja utilise pour une autre commande"
                    )
                print(
                    "[IDEMPOTENCE] Commande deja existante :",
                    commande.request_id
                )
                return JSONResponse(
                    status_code=200,
                    content={
                        "message": "Commande deja enregistree",
                        "request_id": commande.request_id,
                        "product_id": existante[0],
                        "quantity_ordered": existante[2],
                        "status": existante[3]
                    }
                )
            except Exception:
                rollback_write(connection)
                raise
    except oracledb.Error:
        raise HTTPException(
            status_code=503,
            detail="Erreur lors de l'operation Oracle"
        )

# ==========================================
# 7. CREER UNE EXPEDITION
# ==========================================

def lire_expedition_existante(cursor, order_id):
    cursor.execute("""
        SELECT shipment_id, tracking_number, shipment_status
        FROM SHIPMENTS
        WHERE order_id = :id
    """, {"id": order_id})

    row = cursor.fetchone()

    if row is None:
        return None

    return JSONResponse(
        status_code=200,
        content={
            "message": "Expedition deja enregistree",
            "shipment_id": int(row[0]),
            "order_id": order_id,
            "tracking_number": row[1],
            "status": row[2]
        }
    )


@app.post("/shipments", status_code=201)
def creer_expedition(expedition: Expedition):
    try:
        with database.pool.acquire() as connection:
            connection.call_timeout = 5000

            try:
                with connection.cursor() as cursor:

                    existante = lire_expedition_existante(
                        cursor, expedition.order_id
                    )

                    if existante is not None:
                        return existante

                    # Verifier la commande
                    cursor.execute("""
                        SELECT order_status
                        FROM ORDERS
                        WHERE order_id = :id
                    """, {
                        "id": expedition.order_id
                    })
                    commande = cursor.fetchone()
                    if commande is None:
                        raise HTTPException(
                            status_code=404,
                            detail="Commande introuvable"
                        )
                    if commande[0] != "CONFIRMED":
                        raise HTTPException(
                            status_code=409,
                            detail="Commande non confirmee"
                        )
                    # Numero de suivi unique
                    tracking = "EXP-" + uuid4().hex[:16].upper()

                    # Variable pour l'ID genere
                    shipment_id_var = cursor.var(
                        oracledb.DB_TYPE_NUMBER
                    )
                    # Creer l'expedition
                    cursor.execute("""
                        INSERT INTO SHIPMENTS
                        (order_id,
                         tracking_number,
                         shipment_status)
                        VALUES
                        (:id, :tracking, 'PREPARING')
                        RETURNING shipment_id INTO :new_id
                    """, {
                        "id": expedition.order_id,
                        "tracking": tracking,
                        "new_id": shipment_id_var
                    })
                    shipment_id = int(
                        shipment_id_var.getvalue()[0]
                    )
                    # Ajouter l'evenement initial
                    cursor.execute("""
                        INSERT INTO SHIPMENT_EVENTS
                        (shipment_id,
                         event_type,
                         event_description)
                        VALUES
                        (:id, 'CREATED', 'Expedition creee')
                    """, {
                        "id": shipment_id
                    })
                # Valider les deux insertions
                connection.commit()

                return {
                    "message": "Expedition creee avec succes",
                    "shipment_id": shipment_id,
                    "order_id": expedition.order_id,
                    "tracking_number": tracking,
                    "status": "PREPARING"
                }
            except oracledb.IntegrityError as erreur:
                rollback_write(connection)

                if erreur.args[0].code != 1:
                    raise

                with connection.cursor() as cursor:
                    existante = lire_expedition_existante(
                        cursor, expedition.order_id
                    )

                if existante is not None:
                    return existante

                raise

            except Exception:
                rollback_write(connection)
                raise

    except oracledb.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="Expedition deja existante ou conflit de contrainte"
        )
    except oracledb.Error:
        raise HTTPException(
            status_code=503,
            detail="Operation Oracle impossible"
        )
# SATURATION DU POOL ORACLE
# ==========================================
@app.get("/lab/pool-hold")
def tester_saturation_pool(request: Request):

    # Endpoint autorise uniquement pour le laboratoire local
    if (
        os.getenv("ENABLE_POOL_LAB") != "1"
        or request.client is None
        or request.client.host not in ("127.0.0.1", "::1")
    ):
        raise HTTPException(
            status_code=404,
            detail="Endpoint de laboratoire indisponible"
        )
    try:
        with database.pool.acquire() as connection:
            connection.call_timeout = 5000

            with connection.cursor() as cursor:
                cursor.execute("SELECT 1 FROM DUAL")
                cursor.fetchone()
            print(
                "[TEST 37] Connexion Oracle occupee pendant 8 secondes",
                flush=True
            )
            time.sleep(8)
            return {
                "message": "Connexion Oracle liberee",
                "hold_seconds": 8
            }

    except oracledb.Error as erreur:
        print(
            f"[TEST 37] Erreur Oracle : {erreur}",
            flush=True
        )
        raise HTTPException(
            status_code=503,
            detail="Pool Oracle sature ou indisponible"
        )
# ==========================================
# CHAOS CONTROL CENTER - LAB HEALTH
# ==========================================
from backend.lab_health import router as lab_health_router

app.include_router(lab_health_router)

# ==========================================
# CHAOS CONTROL CENTER - EMERGENCY STOP
# ==========================================
from backend.lab_safety import router as lab_safety_router

app.include_router(lab_safety_router)

# ==========================================
# CHAOS CONTROL CENTER - NETWORK LATENCY
# ==========================================
from backend.lab_latency import router as lab_latency_router

app.include_router(lab_latency_router)


# ==========================================
# CHAOS CONTROL CENTER - NETWORK DISCONNECTION
# ==========================================
from backend.lab_disconnection import router as lab_disconnection_router

app.include_router(lab_disconnection_router)


# CHAOS CONTROL CENTER - EXPERIMENT CONTROLS
from backend.lab_experiment_controls import (
    router as experiment_controls_router
)

app.include_router(experiment_controls_router)


# CHAOS CONTROL CENTER - CONNECTION TIMEOUT
from backend.lab_timeout import router as lab_timeout_router

app.include_router(lab_timeout_router)


# ==========================================
# CHAOS CONTROL CENTER - POOL SATURATION
# ==========================================

from backend.lab_pool_saturation import router as lab_pool_router

app.include_router(lab_pool_router)


# Oracle Database Shutdown
from backend.lab_shutdown import router as lab_shutdown_router

app.include_router(lab_shutdown_router)
