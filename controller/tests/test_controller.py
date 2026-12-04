import json
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

from kubernetes.client.rest import ApiException

from app import main


BASE_TIME = datetime(2026, 12, 4, 0, 0, tzinfo=timezone.utc)


def fake_deployment(desired=2, available=2):
    return SimpleNamespace(
        spec=SimpleNamespace(replicas=desired),
        status=SimpleNamespace(available_replicas=available),
    )


class ControllerTests(unittest.TestCase):
    def setUp(self):
        main.incident = None
        main.incident_history = []
        main.state_store = None

    def tearDown(self):
        main.incident = None
        main.incident_history = []
        main.state_store = None

    @patch.object(main, "audit")
    def test_healthy_deployment_does_not_create_incident(self, audit):
        main.observe_deployment(fake_deployment(2, 2))

        self.assertIsNone(main.incident)
        audit.assert_not_called()

    @patch.object(main, "audit")
    @patch.object(main, "utc_now", return_value=BASE_TIME)
    def test_degraded_deployment_creates_incident(self, utc_now, audit):
        main.observe_deployment(fake_deployment(2, 1))

        self.assertIsNotNone(main.incident)
        self.assertEqual(
            main.incident["started_at"], BASE_TIME.isoformat()
        )
        self.assertFalse(main.incident["timeout_emitted"])
        self.assertEqual(audit.call_args.args[0], "incident_detected")

    @patch.object(main, "audit")
    @patch.object(main, "utc_now", return_value=BASE_TIME)
    def test_duplicate_recovering_state_is_suppressed(
        self, utc_now, audit
    ):
        main.observe_deployment(fake_deployment(2, 1))
        main.observe_deployment(fake_deployment(2, 1))
        main.observe_deployment(fake_deployment(2, 1))

        events = [call.args[0] for call in audit.call_args_list]

        self.assertEqual(events.count("incident_detected"), 1)
        self.assertEqual(events.count("incident_state"), 0)
        self.assertEqual(
            main.incident["last_observed_state"],
            {"desired": 2, "available": 1},
        )

    @patch.object(main, "audit")
    @patch.object(main, "utc_now", return_value=BASE_TIME)
    def test_changed_recovering_state_emits_once(
        self, utc_now, audit
    ):
        main.observe_deployment(fake_deployment(2, 0))
        main.observe_deployment(fake_deployment(2, 0))
        main.observe_deployment(fake_deployment(2, 1))
        main.observe_deployment(fake_deployment(2, 1))

        events = [call.args[0] for call in audit.call_args_list]

        self.assertEqual(events.count("incident_detected"), 1)
        self.assertEqual(events.count("incident_state"), 1)
        self.assertEqual(
            main.incident["last_observed_state"],
            {"desired": 2, "available": 1},
        )

    @patch.object(main, "audit")
    @patch.object(main, "utc_now")
    def test_recovery_emits_observed_duration(self, utc_now, audit):
        utc_now.side_effect = [
            BASE_TIME,
            BASE_TIME,
            BASE_TIME + timedelta(seconds=12.5),
            BASE_TIME + timedelta(seconds=12.5),
        ]

        main.observe_deployment(fake_deployment(2, 1))
        main.observe_deployment(fake_deployment(2, 2))

        self.assertIsNone(main.incident)
        self.assertEqual(len(main.incident_history), 1)
        self.assertEqual(
            main.incident_history[0]["status"], "RECOVERED"
        )
        self.assertEqual(audit.call_args.args[0], "incident_recovered")
        self.assertEqual(
            audit.call_args.kwargs[
                "observed_recovery_duration_seconds"
            ],
            12.5,
        )

    @patch.object(main, "audit")
    @patch.object(main, "utc_now")
    def test_recovery_timeout_emitted_only_once(self, utc_now, audit):
        utc_now.side_effect = [
            BASE_TIME,
            BASE_TIME,
            BASE_TIME + timedelta(seconds=121),
            BASE_TIME + timedelta(seconds=122),
        ]

        with patch.object(main, "RECOVERY_TIMEOUT", 120):
            main.observe_deployment(fake_deployment(2, 1))
            main.check_recovery_timeout(2, 1)
            main.check_recovery_timeout(2, 1)

        timeout_events = [
            call for call in audit.call_args_list
            if call.args[0] == "recovery_timeout"
        ]
        self.assertEqual(len(timeout_events), 1)
        self.assertTrue(main.incident["timeout_emitted"])

    @patch.object(main, "audit")
    def test_scale_to_zero_is_healthy(self, audit):
        main.observe_deployment(fake_deployment(0, 0))

        self.assertIsNone(main.incident)
        audit.assert_not_called()

    @patch.object(main, "audit")
    @patch.object(main, "utc_now", return_value=BASE_TIME)
    def test_deployment_deletion_records_aborted_incident(
        self, utc_now, audit
    ):
        main.observe_deployment(fake_deployment(2, 1))

        main.process_event({
            "type": "DELETED",
            "object": fake_deployment(2, 1),
        })

        self.assertIsNone(main.incident)
        self.assertEqual(len(main.incident_history), 1)
        self.assertEqual(
            main.incident_history[0]["status"], "ABORTED"
        )

        events = [call.args[0] for call in audit.call_args_list]
        self.assertIn("deployment_deleted", events)
        self.assertIn("incident_aborted", events)

    @patch.object(main, "audit")
    @patch.object(main, "utc_now", return_value=BASE_TIME)
    def test_incident_state_is_persisted(self, utc_now, audit):
        store = Mock()
        main.state_store = store

        main.observe_deployment(fake_deployment(2, 1))

        store.save.assert_called_once()
        saved_incident = store.save.call_args.args[0]
        self.assertEqual(
            saved_incident["detected_at"], BASE_TIME.isoformat()
        )

    def test_store_loads_persisted_state(self):
        persisted = {
            "active_incident": {
                "started_at": BASE_TIME.isoformat(),
                "detected_at": BASE_TIME.isoformat(),
                "timeout_emitted": False,
            },
            "incident_history": [{"status": "RECOVERED"}],
        }
        core = Mock()
        core.read_namespaced_config_map.return_value = SimpleNamespace(
            data={"state.json": json.dumps(persisted)}
        )

        store = main.IncidentStore(core)
        result = store.load()

        self.assertEqual(result, persisted)
        core.create_namespaced_config_map.assert_not_called()

    def test_store_retries_resource_version_conflict(self):
        core = Mock()
        core.read_namespaced_config_map.side_effect = [
            SimpleNamespace(data={}, metadata=SimpleNamespace()),
            SimpleNamespace(data={}, metadata=SimpleNamespace()),
        ]
        core.replace_namespaced_config_map.side_effect = [
            ApiException(status=409, reason="Conflict"),
            SimpleNamespace(),
        ]

        store = main.IncidentStore(core)
        store.save(None, [])

        self.assertEqual(
            core.replace_namespaced_config_map.call_count, 2
        )


    @patch.object(main, "audit")
    @patch.object(main, "utc_now", return_value=BASE_TIME)
    def test_restored_incident_suppresses_duplicate_state(
        self, utc_now, audit
    ):
        main.incident = {
            "started_at": BASE_TIME.isoformat(),
            "detected_at": BASE_TIME.isoformat(),
            "timeout_emitted": False,
            "last_observed_state": {
                "desired": 2,
                "available": 1,
            },
        }

        main.observe_deployment(fake_deployment(2, 1))

        events = [call.args[0] for call in audit.call_args_list]
        self.assertNotIn("incident_state", events)
        self.assertIsNotNone(main.incident)

    def test_store_loads_last_observed_state(self):
        persisted = {
            "active_incident": {
                "started_at": BASE_TIME.isoformat(),
                "detected_at": BASE_TIME.isoformat(),
                "timeout_emitted": False,
                "last_observed_state": {
                    "desired": 2,
                    "available": 1,
                },
            },
            "incident_history": [],
        }
        core = Mock()
        core.read_namespaced_config_map.return_value = SimpleNamespace(
            data={"state.json": json.dumps(persisted)}
        )

        store = main.IncidentStore(core)
        result = store.load()

        self.assertEqual(
            result["active_incident"]["last_observed_state"],
            {"desired": 2, "available": 1},
        )


    def fake_pod(self, name, phase="Running", ready=False,
                 deleting=False, app_label="frontend"):
        return SimpleNamespace(
            metadata=SimpleNamespace(
                name=name,
                labels={"app": app_label},
                deletion_timestamp=BASE_TIME if deleting else None,
            ),
            status=SimpleNamespace(
                phase=phase,
                conditions=[
                    SimpleNamespace(
                        type="Ready",
                        status="True" if ready else "False",
                    )
                ],
            ),
        )

    def test_remediation_selects_only_running_unhealthy_pods(self):
        pods = [
            self.fake_pod("healthy-pod", ready=True),
            self.fake_pod("pending-pod", phase="Pending"),
            self.fake_pod("terminating-pod", deleting=True),
            self.fake_pod("unhealthy-pod"),
        ]

        selected = main.select_unhealthy_pod(pods, {"app": "frontend"})

        self.assertEqual(selected.metadata.name, "unhealthy-pod")


    def test_remediation_ignores_pods_from_other_applications(self):
        pods = [
            self.fake_pod("cart-unhealthy", app_label="cart"),
            self.fake_pod("frontend-unhealthy"),
        ]

        selected = main.select_unhealthy_pod(
            pods, {"app": "frontend"}
        )

        self.assertEqual(selected.metadata.name, "frontend-unhealthy")

    def test_remediation_does_not_select_healthy_pods(self):
        pods = [
            self.fake_pod("frontend-a", ready=True),
            self.fake_pod("frontend-b", ready=True),
        ]

        selected = main.select_unhealthy_pod(pods, {"app": "frontend"})

        self.assertIsNone(selected)

    def test_disabled_remediation_does_not_request_eviction(self):
        core = Mock()

        result = main.request_pod_eviction(
            core, "frontend-unhealthy", enabled=False
        )

        self.assertFalse(result)
        core.create_namespaced_pod_eviction.assert_not_called()

    def test_enabled_remediation_requests_pod_eviction(self):
        core = Mock()

        result = main.request_pod_eviction(
            core, "frontend-unhealthy", enabled=True
        )

        self.assertTrue(result)
        core.create_namespaced_pod_eviction.assert_called_once()
        call = core.create_namespaced_pod_eviction.call_args
        self.assertEqual(call.kwargs["name"], "frontend-unhealthy")
        self.assertEqual(call.kwargs["namespace"], main.NAMESPACE)


    @patch.object(main, "persist_state")
    @patch.object(main, "audit")
    def test_remediation_attempt_can_be_claimed_only_once(
        self, audit, persist
    ):
        main.incident = {
            "detected_at": BASE_TIME.isoformat(),
            "remediation_attempted": False,
        }

        first = main.claim_remediation_attempt()
        second = main.claim_remediation_attempt()

        self.assertTrue(first)
        self.assertFalse(second)
        self.assertTrue(main.incident["remediation_attempted"])
        persist.assert_called_once()

    @patch.object(main, "persist_state")
    def test_remediation_attempt_is_blocked_without_incident(self, persist):
        main.incident = None

        self.assertFalse(main.claim_remediation_attempt())
        persist.assert_not_called()


if __name__ == "__main__":
    unittest.main()
