import unittest

from prometheus_client import generate_latest

from app.metrics import ControllerMetrics


class ControllerMetricsTests(unittest.TestCase):

    def setUp(self):
        self.metrics = ControllerMetrics()

    def exposition(self):
        return generate_latest(self.metrics.registry).decode("utf-8")

    def test_incident_detection_increments_counter_and_gauge(self):
        self.metrics.incident_detected()

        output = self.exposition()

        self.assertIn(
            "resilienceops_incidents_total 1.0", output
        )
        self.assertIn(
            "resilienceops_active_incidents 1.0", output
        )

    def test_recovery_updates_counter_histogram_and_gauge(self):
        self.metrics.incident_detected()
        self.metrics.incident_recovered(12.5)

        output = self.exposition()

        self.assertIn(
            "resilienceops_recoveries_total 1.0", output
        )
        self.assertIn(
            'resilienceops_recovery_duration_seconds_count 1.0',
            output,
        )
        self.assertIn(
            "resilienceops_recovery_duration_seconds_sum 12.5",
            output,
        )
        self.assertIn(
            "resilienceops_active_incidents 0.0", output
        )

    def test_recovery_timeout_increments_counter(self):
        self.metrics.recovery_timeout()

        output = self.exposition()

        self.assertIn(
            "resilienceops_recovery_timeouts_total 1.0",
            output,
        )

    def test_active_incident_can_be_restored(self):
        self.metrics.set_active_incident(True)
        self.assertIn(
            "resilienceops_active_incidents 1.0",
            self.exposition(),
        )

        self.metrics.set_active_incident(False)
        self.assertIn(
            "resilienceops_active_incidents 0.0",
            self.exposition(),
        )

    def test_remediation_and_verification_metrics(self):
        self.metrics.remediation_attempted()
        self.metrics.eviction_requested()
        self.metrics.eviction_rejected()
        self.metrics.recovery_verification_failed()
        self.metrics.recovery_verification_passed()

        output = self.exposition()

        self.assertIn("resilienceops_remediation_attempts_total 1.0", output)
        self.assertIn("resilienceops_eviction_requests_total 1.0", output)
        self.assertIn("resilienceops_eviction_rejections_total 1.0", output)
        self.assertIn(
            "resilienceops_recovery_verification_failures_total 1.0",
            output,
        )
        self.assertIn(
            "resilienceops_recovery_verifications_total 1.0",
            output,
        )

    def test_negative_recovery_duration_is_clamped_to_zero(self):
        self.metrics.incident_recovered(-5)

        output = self.exposition()

        self.assertIn(
            "resilienceops_recovery_duration_seconds_sum 0.0",
            output,
        )


if __name__ == "__main__":
    unittest.main()
