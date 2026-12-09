# Observability Improvements

## HTTP instrumentation

- Nine business HTTP counter series initialized at zero.
- Existing Instrumentator metrics preserved.
- First error batch detected by Prometheus: 0 to 3.
- No duplicate counter increments.

## Oracle connection pool

- Nine pool metrics exposed through the application registry.
- Saturation validated: 0% to 100% to 0%.
- All five occupied connections released.
- No additional database connection required for collection.

## Grafana V3

- 13 panels and 16 validated PromQL queries.
- Grafana V2 preserved.
- Normal workload: 78 successful HTTP requests.

## Limitations

- Prometheus collects metrics every five seconds.
- Short saturation events may be missed.
- P95 remains a histogram-based estimate.
- Orders monitoring requires separate write-operation tests.
- Observability tests are separate from scientific campaigns.

## Experimental evidence

- [http_counter_3050328370084682b6162317d1314ff1.json](../results/observability/http_counter_3050328370084682b6162317d1314ff1.json)
  - SHA-256: `9699f8731010e40c211f60967139a25a5f2326232831ed08d43d4b3f88365381`
- [pool_bb3e42897f6b41e99eaaa50d31b88a87.json](../results/experiments/pool_bb3e42897f6b41e99eaaa50d31b88a87.json)
  - SHA-256: `217810cf86cd8b4125004e59a528561a31e93b303d3b410a3ab9daa280f5874a`
- [pool_metrics_30e8bbe4103d44c79924da6cdc91be43.json](../results/observability/pool_metrics_30e8bbe4103d44c79924da6cdc91be43.json)
  - SHA-256: `9b4012d823ccdeebb7a2b2d4edd4d74ff86995419ef19edeaaf9abaddd2a55a4`
- [pool_3a98a1a97252435c83726e3297e5fcd1.json](../results/experiments/pool_3a98a1a97252435c83726e3297e5fcd1.json)
  - SHA-256: `bbfc33e5d563933b9e974657bfaff7ec63046aca9332b8a93a012ea9f58c6245`
