
-- ==========================================
-- PROJET ORACLE RESILIENCE
-- MIGRATION 001 : AJOUT DE REQUEST_ID
-- ==========================================

-- Objectif :
-- Ajouter la gestion de l'idempotence
-- sans supprimer les commandes existantes.

DECLARE
    v_colonne NUMBER;
    v_contrainte NUMBER;
BEGIN

    -- Verifier si REQUEST_ID existe deja
    SELECT COUNT(*)
    INTO v_colonne
    FROM USER_TAB_COLUMNS
    WHERE TABLE_NAME = 'ORDERS'
      AND COLUMN_NAME = 'REQUEST_ID';

    -- Ajouter la colonne uniquement si absente
    IF v_colonne = 0 THEN
        EXECUTE IMMEDIATE
            'ALTER TABLE ORDERS ADD (REQUEST_ID VARCHAR2(100))';
    END IF;

    -- Verifier si la contrainte existe deja
    SELECT COUNT(*)
    INTO v_contrainte
    FROM USER_CONSTRAINTS
    WHERE TABLE_NAME = 'ORDERS'
      AND CONSTRAINT_NAME = 'UK_ORDERS_REQUEST_ID';

    -- Ajouter la contrainte si absente
    IF v_contrainte = 0 THEN
        EXECUTE IMMEDIATE
            'ALTER TABLE ORDERS ADD CONSTRAINT UK_ORDERS_REQUEST_ID UNIQUE (REQUEST_ID)';
    END IF;

END;
/

-- Verifier le resultat de la migration
SELECT COLUMN_NAME, DATA_TYPE, DATA_LENGTH
FROM USER_TAB_COLUMNS
WHERE TABLE_NAME = 'ORDERS'
  AND COLUMN_NAME = 'REQUEST_ID';

SELECT CONSTRAINT_NAME, CONSTRAINT_TYPE, STATUS
FROM USER_CONSTRAINTS
WHERE TABLE_NAME = 'ORDERS'
  AND CONSTRAINT_NAME = 'UK_ORDERS_REQUEST_ID';
