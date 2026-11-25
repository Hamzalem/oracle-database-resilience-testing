# Diagramme de séquence — Panne réseau Oracle

## Objectif

Ce diagramme illustre le comportement de l'application logistique
pendant une coupure réseau contrôlée, puis après récupération.

```mermaid
sequenceDiagram
    autonumber

    actor U as Utilisateur / Script de test
    participant API as FastAPI
    participant POOL as Pool Oracle
    participant TOXI as Toxiproxy
    participant DB as Oracle Database
    participant PROM as Prometheus

    Note over U,DB: Phase 1 - Fonctionnement normal

    U->>API: GET /inventory
    API->>POOL: Acquérir une connexion
    POOL->>TOXI: Connexion TCP
    TOXI->>DB: Requête SQL
    DB-->>TOXI: Résultats
    TOXI-->>POOL: Résultats Oracle
    POOL-->>API: Données des stocks
    API-->>U: HTTP 200

    Note over TOXI,DB: Phase 2 - Coupure réseau contrôlée

    U->>API: GET /inventory
    API->>POOL: Acquérir / utiliser une connexion
    POOL->>TOXI: Tentative de communication
    TOXI--xDB: Communication interrompue
    TOXI-->>POOL: Erreur réseau
    POOL-->>API: Exception Oracle
    API-->>U: HTTP 503

    PROM->>API: GET /metrics
    API-->>PROM: Métriques HTTP

    Note over TOXI,DB: Phase 3 - Rétablissement de la connexion

    Note over TOXI: Proxy réactivé, perturbations supprimées

    U->>API: GET /inventory
    API->>POOL: Acquérir une connexion valide
    POOL->>TOXI: Connexion TCP
    TOXI->>DB: Requête SQL
    DB-->>TOXI: Résultats
    TOXI-->>POOL: Résultats Oracle
    POOL-->>API: Données des stocks
    API-->>U: HTTP 200
```

## Interprétation

### Fonctionnement normal
L'application interroge Oracle via le pool de connexions et Toxiproxy.
Les stocks sont retournés avec HTTP 200.

### Pendant la panne
Toxiproxy interrompt la communication avec Oracle.
FastAPI détecte l'erreur et retourne HTTP 503.

### Après récupération
La perturbation est supprimée et les consultations reprennent.
Une nouvelle requête réussit avec HTTP 200.

Prometheus collecte les métriques de FastAPI pour permettre
leur visualisation dans Grafana.

## Résultats expérimentaux associés

- Coupure réseau : erreurs HTTP 503 puis retour HTTP 200.
- Réinitialisation TCP : 5 erreurs HTTP 503 sur 5 tentatives.
- Après suppression du reset TCP : 3 réponses HTTP 200 sur 3.
- Aucune modification des stocks pendant ces tests de lecture.

## Limites

Le diagramme représente un scénario de consultation de stock.
La durée exacte de détection dépend du type de panne et
de la configuration des timeouts du pool Oracle.

Les écritures et les transactions nécessitent des précautions
supplémentaires, notamment l'idempotence.
```