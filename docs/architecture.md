# Oracle Resilience — Architecture générale

Ce diagramme représente les composants principaux de notre laboratoire Oracle et leurs interactions.

```mermaid
flowchart TB
    U["Logistics User / Test Scripts"]

    subgraph HOST["Windows Host — Local Laboratory"]
        API["FastAPI Logistics Application :8000"]
    end

    subgraph DOCKER["Docker Network — oracle-resilience-net"]
        TOXI["Toxiproxy :21521"]
        DB[("Oracle Database FREEPDB1")]
        PROM["Prometheus :9090"]
        GRAF["Grafana :3000"]
    end

    U -->|"HTTP requests"| API
    API -->|"Oracle SQL connections"| TOXI
    TOXI -->|"TCP :1521"| DB

    PROM -->|"Scrape /metrics every 5s"| API
    GRAF -->|"PromQL queries"| PROM
```

## Description

- **FastAPI** : application logistique et API REST.
- **Oracle** : stockage des entrepôts, stocks, commandes et expéditions.
- **Toxiproxy** : injection contrôlée de perturbations réseau.
- **Prometheus** : collecte des métriques FastAPI toutes les 5 secondes.
- **Grafana** : visualisation des indicateurs de résilience.
