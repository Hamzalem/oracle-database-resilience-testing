# INC-030 — Coupure réseau pendant une transaction Oracle

## 1. Description

Simulation d'une coupure réseau pendant l'exécution d'une transaction Oracle afin de vérifier l'intégrité des commandes et des stocks dans notre application logistique.

## 2. Hypothèse

Si la communication avec Oracle est interrompue avant la validation d'une transaction, aucune modification partielle ne doit être enregistrée dans la base de données.

## 3. Environnement

- Base : Oracle Docker — FREEPDB1
- Application : Python FastAPI
- Outil d'injection : Toxiproxy
- Endpoint : `POST /orders`
- Opérations SQL : `UPDATE INVENTORY`, `INSERT INTO ORDERS`, `COMMIT`
- Date : novembre 2026

## 4. Injection de panne

Une pause temporaire de 10 secondes a été ajoutée dans FastAPI après la diminution du stock, mais avant l'insertion de la commande et le COMMIT.

Pendant cette pause, Toxiproxy a été désactivé pendant 12 secondes pour interrompre la communication avec Oracle.

Le proxy a ensuite été réactivé automatiquement.

## 5. Résultats

- Requête envoyée : création d'une commande d'une unité HP
- Réponse : HTTP 503
- Temps de réponse : 10,91 secondes
- Message : `Erreur lors de l'operation Oracle`
- Rétablissement du proxy : réussi

Les journaux FastAPI ont confirmé :
- L'exécution du UPDATE.
- La tentative de ROLLBACK.
- L'absence de confirmation de retour normal du ROLLBACK.

## 6. Vérification de l'intégrité

| Indicateur | Avant | Après |
|---|---|---|
| Stock Ordinateur HP | 48 | 48 |
| Nombre total de commandes | 1 | 1 |
| Commandes TEST_TRANSACTION_LAB_30 | 0 | 0 |

Les requêtes SQL ont confirmé qu'aucune modification partielle n'a été enregistrée.

## 7. Analyse technique

La connexion réseau a été interrompue alors qu'une transaction était en cours.

FastAPI a détecté une erreur et tenté d'annuler les modifications avec `connection.rollback()`.

Cependant, le journal confirmant la fin normale du ROLLBACK n'est pas apparu.

Les vérifications SQL ont montré que le stock et le nombre de commandes sont restés inchangés.

Nous pouvons donc confirmer la cohérence finale des données dans cette expérience, sans déterminer avec certitude si l'annulation a été réalisée par l'appel Python ou par Oracle lors de la perte de connexion.

## 8. Impact métier

Dans une application logistique, une transaction incomplète pourrait provoquer une incohérence entre les commandes et les quantités disponibles.

Par exemple, un stock pourrait être diminué sans qu'une commande correspondante soit enregistrée.

Notre expérience n'a révélé aucune incohérence de ce type.

## 9. Améliorations réalisées

Après les tests transactionnels, nous avons ajouté un mécanisme d'idempotence :

- Colonne `REQUEST_ID` dans la table ORDERS.
- Contrainte `UNIQUE` sur cet identifiant.
- Détection des commandes répétées par FastAPI.
- Gestion des conflits avec HTTP 409.

Ces améliorations ont été validées séparément par des tests de répétition, de concurrence et de récupération après panne.

## 10. Limites

La coupure a été provoquée avant le COMMIT.

Le scénario d'une perte de connexion pendant l'exécution exacte du COMMIT n'a pas été étudié.

Les résultats concernent notre environnement de laboratoire et ne constituent pas une garantie pour toutes les pannes possibles.

## 11. Conclusion

L'expérience a montré qu'une coupure réseau pendant une transaction Oracle provoquait une erreur HTTP 503.

Après récupération, les données sont restées cohérentes : le stock HP était toujours de 48 unités et aucune commande supplémentaire n'avait été enregistrée.

Ce test confirme l'intégrité des données dans le scénario réalisé et souligne l'importance des transactions atomiques et de l'idempotence dans une application logistique.

## 12. Preuves

- Journaux FastAPI de l'expérience 30
- Requêtes SQL de vérification sur INVENTORY et ORDERS
- Script historique `scripts/test_transaction_coupure_30.py`
- Résultats de l'expérience de coupure réseau