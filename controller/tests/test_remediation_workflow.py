import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app import main


class RemediationWorkflowTests(unittest.TestCase):
    def setUp(self):
        main.incident = {
            "detected_at": "2026-12-04T00:00:00+00:00",
            "remediation_attempted": False,
        }
        main.state_store = None

    def tearDown(self):
        main.incident = None
        main.state_store = None

    def deployment(self):
        return SimpleNamespace(
            spec=SimpleNamespace(
                selector=SimpleNamespace(
                    match_labels={"app": "frontend"}
                )
            )
        )

    def pod(self, name, ready=False):
        return SimpleNamespace(
            metadata=SimpleNamespace(
                name=name,
                labels={"app": "frontend"},
                deletion_timestamp=None,
            ),
            status=SimpleNamespace(
                phase="Running",
                conditions=[
                    SimpleNamespace(
                        type="Ready",
                        status="True" if ready else "False",
                    )
                ],
            ),
        )

    @patch.object(main, "REMEDIATION_ENABLED", False)
    def test_disabled_remediation_does_not_list_pods(self):
        core = Mock()
        self.assertFalse(main.remediate_deployment(core, self.deployment()))
        core.list_namespaced_pod.assert_not_called()

    @patch.object(main, "REMEDIATION_ENABLED", True)
    @patch.object(main, "persist_state")
    @patch.object(main, "audit")
    def test_eligible_pod_is_evicted_once(self, audit, persist):
        core = Mock()
        core.list_namespaced_pod.return_value.items = [
            self.pod("frontend-unhealthy")
        ]

        with patch.object(main, "request_pod_eviction", return_value=True) as evict:
            with patch.object(main.METRICS, "remediation_attempted"):
                with patch.object(main.METRICS, "eviction_requested"):
                    result = main.remediate_deployment(core, self.deployment())

        self.assertTrue(result)
        evict.assert_called_once_with(
            core, "frontend-unhealthy", enabled=True
        )
        self.assertTrue(main.incident["remediation_attempted"])

    @patch.object(main, "REMEDIATION_ENABLED", True)
    @patch.object(main, "persist_state")
    @patch.object(main, "audit")
    def test_no_eligible_pod_does_not_consume_attempt(self, audit, persist):
        core = Mock()
        core.list_namespaced_pod.return_value.items = [
            self.pod("frontend-healthy", ready=True)
        ]

        self.assertFalse(main.remediate_deployment(core, self.deployment()))
        self.assertFalse(main.incident["remediation_attempted"])
        persist.assert_not_called()

    @patch.object(main, "REMEDIATION_ENABLED", True)
    @patch.object(main, "persist_state")
    @patch.object(main, "audit")
    def test_second_attempt_is_blocked(self, audit, persist):
        main.incident["remediation_attempted"] = True
        core = Mock()
        core.list_namespaced_pod.return_value.items = [
            self.pod("frontend-unhealthy")
        ]

        with patch.object(main, "request_pod_eviction") as evict:
            self.assertFalse(
                main.remediate_deployment(core, self.deployment())
            )

        evict.assert_not_called()

    @patch.object(main, "REMEDIATION_ENABLED", True)
    @patch.object(main, "persist_state")
    @patch.object(main, "audit")
    def test_pdb_rejection_is_recorded_as_failed_attempt(self, audit, persist):
        core = Mock()
        core.list_namespaced_pod.return_value.items = [
            self.pod("frontend-unhealthy")
        ]

        with patch.object(main, "request_pod_eviction", return_value=False):
            with patch.object(main.METRICS, "remediation_attempted"):
                with patch.object(main.METRICS, "eviction_rejected"):
                    result = main.remediate_deployment(core, self.deployment())

        self.assertFalse(result)
        self.assertTrue(main.incident["remediation_attempted"])

    @patch.object(main.urllib.request, "urlopen")
    @patch.object(main, "audit")
    def test_http_health_check_success(self, audit, urlopen):
        urlopen.return_value.__enter__.return_value.status = 200
        self.assertTrue(main.verify_frontend_http_health())

    @patch.object(main.urllib.request, "urlopen")
    @patch.object(main, "audit")
    def test_http_health_check_failure(self, audit, urlopen):
        urlopen.side_effect = OSError("connection refused")
        self.assertFalse(main.verify_frontend_http_health())


if __name__ == "__main__":
    unittest.main()
