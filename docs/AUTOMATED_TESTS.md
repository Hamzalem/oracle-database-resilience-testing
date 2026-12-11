# Automated Testing

## Execution

    python -m unittest discover -s tests -v

## Results

| Category | Passed tests |
|---|---:|
| Read retry | 4 |
| Write resilience | 6 |
| Oracle pool metrics | 5 |
| HTTP observability | 5 |
| Network safety | 10 |
| Experiment guards | 6 |
| Total | 36 |

All 36 automated tests passed.

## Safety and Limitations

Tests use mocks, isolated FastAPI applications and temporary
directories. They do not inject real faults or modify Oracle data.

They complement the previous experimental campaigns.
Full code coverage has not been measured.
