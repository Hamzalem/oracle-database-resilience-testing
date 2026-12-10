# Application Resilience

## Read Retry Strategy

- Endpoint: GET /inventory.
- Maximum attempts: 2.
- Fixed backoff: 200 ms.
- Retryable errors: DPY-4011, DPY-6005,
  ORA-03113, ORA-03114 and ORA-03135.
- No automatic write retries.
- Pool saturation and call timeout errors are excluded.

## Observability

Prometheus metric:
`ccc_oracle_read_retries_total`

The counter increases once per application retry.

## Experimental Validation

| Indicator | Result |
|---|---|
| Scenario | Network disconnection |
| HTTP during failure | 503 |
| Retry count | 1 |
| Response duration | 237 ms |
| HTTP after recovery | 200 |
| Proxy restoration | Confirmed |
| Oracle health | Healthy |

## Limitations

The retry does not guarantee availability during
a persistent outage. Two attempts do not constitute
a strict end-to-end timeout.

The exact Oracle error codes of the final run
were not recorded in the validation report.

These results are separate from the original
scientific campaigns.


## Write Resilience

- Order idempotency through unique request IDs.
- Shipment idempotency through unique order IDs.
- Atomic transactions and protected rollback.
- No automatic write retries.

### Validation Results

| Test | Result |
|---|---|
| Order creation | HTTP 201 |
| Duplicate order | HTTP 200 |
| Conflicting request ID | HTTP 409 |
| Insufficient stock | HTTP 409 |
| Concurrent orders | 200, 200, 201 |
| Concurrent shipments | 200, 200, 201 |
| Stock consistency | 100 = 85 + 15 |
| Duplicate shipments | 0 |
| Duplicate events | 0 |
| Fixture cleanup | Verified |

### Limitations

Commit and rollback connection failures were simulated.
A real network failure during a write was not tested.
HTTP 503 does not guarantee transaction rollback.
Clients must reuse the original idempotency identifier
when resolving an uncertain transaction outcome.
