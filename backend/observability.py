"""
Chaos Control Center - HTTP observability.

Preserves Instrumentator's default HTTP metrics and initializes
business HTTP counter series before the first request.
"""

from prometheus_client import (
    CollectorRegistry,
    Counter,
    GCCollector,
    PlatformCollector,
    ProcessCollector,
)

from prometheus_fastapi_instrumentator import (
    Instrumentator,
    metrics,
)


BUSINESS_ROUTES = (
    ("/inventory", "GET"),
    ("/orders", "POST"),
    ("/shipments", "POST"),
)

HTTP_STATUS_GROUPS = (
    "2xx",
    "4xx",
    "5xx",
)


class ObservabilityRegistry(CollectorRegistry):
    """Capture the HTTP counter during its normal registration."""

    def __init__(self):

        self.http_counter = None

        super().__init__(auto_describe=True)

    def register(self, collector):

        super().register(collector)

        if not isinstance(collector, Counter):
            return

        metric_names = {
            metric.name
            for metric in collector.describe()
        }

        if metric_names.intersection({
            "http_requests",
            "http_requests_total",
        }):

            if self.http_counter is not None:
                raise RuntimeError(
                    "HTTP counter already registered"
                )

            self.http_counter = collector


def initialize_http_series(counter):
    """Create zero-valued series without incrementing counters."""

    for handler, method in BUSINESS_ROUTES:

        for status in HTTP_STATUS_GROUPS:

            counter.labels(
                handler=handler,
                method=method,
                status=status,
            )


def configure_observability(app):
    """Configure HTTP instrumentation and return its registry."""

    registry = ObservabilityRegistry()

    # Preserve standard Python and process metrics.

    GCCollector(registry=registry)
    PlatformCollector(registry=registry)
    ProcessCollector(registry=registry)

    # Use the library's original default metric implementation.

    instrumentation = metrics.default(
        registry=registry
    )

    if instrumentation is None:
        raise RuntimeError(
            "Default HTTP instrumentation unavailable"
        )

    if registry.http_counter is None:
        raise RuntimeError(
            "Default HTTP counter was not registered"
        )

    # Initialize business counter series at zero.

    initialize_http_series(
        registry.http_counter
    )

    # Explicit instrumentation prevents duplicate registration.

    Instrumentator(
        registry=registry,
        should_group_status_codes=True,
    ).add(
        instrumentation
    ).instrument(
        app
    ).expose(
        app,
        endpoint="/metrics"
    )

    return registry
