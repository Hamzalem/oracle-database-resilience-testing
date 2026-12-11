-- ==========================================
-- ORACLE RESILIENCE
-- Creation de l'utilisateur LOGISTIQUE_LOAD_TEST
-- Uniquement pour une installation neuve
-- ==========================================

WHENEVER OSERROR EXIT FAILURE ROLLBACK
WHENEVER SQLERROR EXIT SQL.SQLCODE ROLLBACK

SET ECHO OFF
SET VERIFY OFF

PROMPT ======================================
PROMPT CREATION UTILISATEUR LOGISTIQUE_LOAD_TEST
PROMPT ======================================

-- Securite : verifier la bonne PDB
DECLARE
BEGIN
    IF SYS_CONTEXT('USERENV', 'CON_NAME') <> 'FREEPDB1' THEN
        RAISE_APPLICATION_ERROR(
            -20001,
            'Ce script doit etre execute dans FREEPDB1'
        );
    END IF;
END;
/

-- Demander le mot de passe sans l'afficher
ACCEPT app_password CHAR PROMPT 'Mot de passe LOGISTIQUE_LOAD_TEST : ' HIDE

-- Creer le compte applicatif
CREATE USER LOGISTIQUE_LOAD_TEST
IDENTIFIED BY "&app_password"
DEFAULT TABLESPACE USERS
TEMPORARY TABLESPACE TEMP
QUOTA 100M ON USERS;

-- Accorder les privileges necessaires
GRANT CREATE SESSION,
      CREATE TABLE,
      CREATE SEQUENCE
TO LOGISTIQUE_LOAD_TEST;

-- Effacer la variable SQL*Plus
UNDEFINE app_password

PROMPT ======================================
PROMPT UTILISATEUR LOGISTIQUE_LOAD_TEST CREE
PROMPT ======================================

EXIT SUCCESS