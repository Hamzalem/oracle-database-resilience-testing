# Safety Improvements

## Network Emergency Stop

- Tested during an active network latency experiment.
- Emergency restoration duration: 0.9068635999865364 seconds.
- No remaining active toxics.
- Recovery manifest successfully archived.
- Oracle health restored.

## Toxiproxy persistence

- Automatic proxy initialization through a JSON configuration.
- Read-only configuration mount.
- Successful container restart validation.
- Oracle, Prometheus and Grafana containers preserved.
- Original Toxiproxy container retained as backup.

## Limitations

- Full Docker Compose deployment remains to be validated.
- Emergency restoration duration represents one controlled test.

## Experimental evidence

- [Emergency Stop report](../results/safety/network_emergency_efbb21d66b30467da256aee6d74dea2a.json)
- SHA-256: `2c15541dffbb22b0193e4d3184782ef784eeba96082ed1e06b371e6b5e6ca834`
