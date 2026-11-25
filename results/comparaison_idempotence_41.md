# Comparaison avant/après — Amélioration de l'idempotence

## 1. Objectif

Comparer le comportement de deux versions de l'application FastAPI lorsqu'une même commande est envoyée plusieurs fois.

## 2. Environnement

- Base de données : Oracle Docker — FREEPDB1
- Ancienne API : port 8001, utilisateur LAB_AVANT
- API améliorée : port 8002, utilisateur LAB_APRES
- Stock initial : 50 ordinateurs HP dans chaque schéma

## 3. Amélioration apportée

La version améliorée introduit :
- Un champ `REQUEST_ID` pour identifier chaque demande.
- Une contrainte Oracle `UNIQUE` sur ce champ.
- Une gestion des répétitions de commande dans FastAPI.
- Une réponse HTTP 200 lorsqu'une commande identique existe déjà.

## 4. Résultats expérimentaux

| Indicateur | Avant | Après |
|---|---|---|
| Requêtes répétées | 2 | Plusieurs |
| Commandes enregistrées | 2 | 1 |
| Stock initial | 50 | 50 |
| Stock final | 48 | 49 |
| Diminution du stock | 2 | 1 |
| Protection contre les doublons | Non | Oui |

### Ancienne version

Deux appels identiques à `POST /orders` ont été acceptés.

La vérification SQL a confirmé deux commandes distinctes, avec les identifiants 1 et 2.

Le stock HP est passé de 50 à 48 unités.

### Version améliorée

Les requêtes utilisent le même identifiant :

`COMPARAISON-AVANT-APRES-001`

Deux réponses HTTP 200 indiquant « Commande deja enregistree » ont été observées. Le premier HTTP 201 n'a pas été capturé, car un avertissement PowerShell a interrompu l'affichage initial.

La vérification SQL a confirmé une seule commande enregistrée, avec `ORDER_ID = 1`.

Le stock HP est passé de 50 à 49 unités.

## 5. Interprétation

Dans l'ancienne version, deux demandes identiques ont créé deux commandes et entraîné deux diminutions du stock.

Dans la version améliorée, les répétitions portant le même `REQUEST_ID` n'ont pas créé de commande supplémentaire.

L'idempotence réduit ainsi le risque de duplication lors de nouvelles tentatives après une erreur réseau.

## 6. Limites

Cette comparaison repose sur un scénario contrôlé utilisant deux schémas Oracle indépendants.

Elle démontre le comportement observé pour les requêtes testées, mais ne garantit pas l'absence de doublons dans tous les scénarios possibles.

## 7. Conclusion

L'amélioration par `REQUEST_ID UNIQUE` a permis de passer de deux commandes enregistrées à une seule pour une demande répétée.

Cette expérience constitue une preuve mesurable d'amélioration de la résilience de notre application logistique.