# Grafana and Prometheus Monitoring

## Configuration

- FastAPI: port 8001
- Prometheus: port 9090
- Grafana: port 3000
- Scrape interval: 5 seconds

## Validation - December 4, 2026

- Prometheus targets: UP
- Normal workload: 10 requests
- Successful HTTP 200 responses: 10
- Observed workload success rate: 100%
- Eight Grafana panels configured
- Mean response time and P95 available

## Experimental evidence

JSON metrics are stored in results/grafana/.
Dashboard screenshots are stored in results/grafana/screenshots/.

The original Grafana dashboard is preserved.
The V2 dashboard provides improved monitoring indicators.

## Limitations

Historical successful scrapes on port 8000 were not recovered.
The exported baseline does not represent failure experiments.
P95 is estimated from histogram buckets.
Order error panels require observed order traffic.
The datasource UID may require adjustment on another installation.
