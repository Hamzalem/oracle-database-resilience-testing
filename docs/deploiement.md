# Diagramme de déploiement — Oracle Resilience

Ce diagramme présente le déploiement de notre laboratoire local.

```mermaid
flowchart TB
    USER["Navigateur / Scripts de test"]

    subgraph WINDOWS["Windows — Machine hôte"]
        API["FastAPI — 127.0.0.1:8000"]
    end

    subgraph DOCKER["Docker — oracle-resilience-net"]
        TOXI["Toxiproxy — 21521"]
        ORACLE[("Oracle FREEPDB1 — 1521")]
        PROM["Prometheus — 9090"]
        GRAF["Grafana — 3000"]
    end

    VOL1[("Volume oracle-lab-data")]
    VOL2[("Volume grafana-lab-data")]

    USER -->|"HTTP"| API
    API -->|"TCP via 127.0.0.1:21521"| TOXI
    TOXI -->|"oracle-lab:1521"| ORACLE

    PROM -->|"Scrape /metrics"| API
    GRAF -->|"PromQL"| PROM

    ORACLE --- VOL1
    GRAF --- VOL2
```

## Description

- FastAPI est exécuté sur Windows.
- Oracle, Toxiproxy, Prometheus et Grafana sont exécutés dans Docker.
- Les ports publiés sont limités à 127.0.0.1.
- Oracle conserve ses données dans un volume persistant.
- Toxiproxy permet d'injecter des pannes réseau contrôlées.
- Prometheus surveille l'API toutes les cinq secondes.
- Grafana visualise les métriques collectées.
