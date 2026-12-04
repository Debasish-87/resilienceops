from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    start_http_server,
)


class ControllerMetrics:
    """Prometheus metrics for the ResilienceOps controller."""

    def __init__(self):
        self.registry = CollectorRegistry()

        self.incidents_total = Counter(
            "resilienceops_incidents_total",
            "Total incidents detected by this controller process.",
            registry=self.registry,
        )

        self.recoveries_total = Counter(
            "resilienceops_recoveries_total",
            "Total successfully recovered incidents.",
            registry=self.registry,
        )

        self.recovery_duration = Histogram(
            "resilienceops_recovery_duration_seconds",
            "Observed duration of successfully recovered incidents.",
            buckets=(1, 5, 10, 15, 30, 60, 120, 300, 600),
            registry=self.registry,
        )

        self.active_incidents = Gauge(
            "resilienceops_active_incidents",
            "Whether an incident is currently active (0 or 1).",
            registry=self.registry,
        )

        self.recovery_timeouts_total = Counter(
            "resilienceops_recovery_timeouts_total",
            "Total incidents exceeding the recovery timeout.",
            registry=self.registry,
        )

        self.remediation_attempts_total = Counter(
            "resilienceops_remediation_attempts_total",
            "Remediation attempts claimed for incidents.",
            registry=self.registry,
        )

        self.eviction_requests_total = Counter(
            "resilienceops_eviction_requests_total",
            "Pod eviction requests accepted by the Kubernetes API.",
            registry=self.registry,
        )

        self.eviction_rejections_total = Counter(
            "resilienceops_eviction_rejections_total",
            "Pod eviction requests rejected by the Kubernetes API.",
            registry=self.registry,
        )

        self.recovery_verification_failures_total = Counter(
            "resilienceops_recovery_verification_failures_total",
            "HTTP recovery verification failures.",
            registry=self.registry,
        )

        self.recovery_verifications_total = Counter(
            "resilienceops_recovery_verifications_total",
            "Successful HTTP recovery verifications.",
            registry=self.registry,
        )

    def incident_detected(self):
        self.incidents_total.inc()
        self.active_incidents.set(1)

    def incident_recovered(self, duration_seconds):
        self.recoveries_total.inc()
        self.recovery_duration.observe(max(0, duration_seconds))
        self.active_incidents.set(0)

    def recovery_timeout(self):
        self.recovery_timeouts_total.inc()

    def remediation_attempted(self):
        self.remediation_attempts_total.inc()

    def eviction_requested(self):
        self.eviction_requests_total.inc()

    def eviction_rejected(self):
        self.eviction_rejections_total.inc()

    def recovery_verification_failed(self):
        self.recovery_verification_failures_total.inc()

    def recovery_verification_passed(self):
        self.recovery_verifications_total.inc()

    def set_active_incident(self, active):
        self.active_incidents.set(1 if active else 0)

    def start_server(self, port=8000):
        return start_http_server(
            port,
            addr="0.0.0.0",
            registry=self.registry,
        )
