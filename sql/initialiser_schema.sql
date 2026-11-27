-- Oracle Resilience
-- Initialisation du schema logistique
-- A executer uniquement sur un schema LOGISTIQUE neuf

WHENEVER OSERROR EXIT FAILURE ROLLBACK
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK

SET ECHO ON

PROMPT =====================================
PROMPT INITIALISATION DU SCHEMA LOGISTIQUE
PROMPT =====================================

-- Creation des cinq tables
@@schema.sql

-- Insertion des donnees de demonstration
@@seed.sql

PROMPT =====================================
PROMPT VERIFICATION DES DONNEES
PROMPT =====================================

SELECT COUNT(*) AS NB_ENTREPOTS FROM WAREHOUSES;

SELECT COUNT(*) AS NB_PRODUITS FROM INVENTORY;

SELECT COUNT(*) AS NB_COMMANDES FROM ORDERS;

SELECT COUNT(*) AS NB_EXPEDITIONS FROM SHIPMENTS;

SELECT COUNT(*) AS NB_EVENEMENTS FROM SHIPMENT_EVENTS;

PROMPT INITIALISATION TERMINEE

EXIT SUCCESS