import json
import logging
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

from kubernetes import client, config, watch
from kubernetes.client.rest import ApiException

from app.metrics import ControllerMetrics


NAMESPACE = os.getenv("TARGET_NAMESPACE", "online-boutique")
DEPLOYMENT = os.getenv("TARGET_DEPLOYMENT", "frontend")
STATE_NAMESPACE = os.getenv("STATE_NAMESPACE", "sre-platform")
STATE_CONFIGMAP = os.getenv(
    "STATE_CONFIGMAP", "resilienceops-incident-state"
)
WATCH_TIMEOUT = int(os.getenv("WATCH_TIMEOUT_SECONDS", "5"))
RECOVERY_TIMEOUT = int(os.getenv("RECOVERY_TIMEOUT_SECONDS", "120"))
REMEDIATION_ENABLED = (
    os.getenv("AUTO_REMEDIATE", "false").lower() == "true"
)
HTTP_HEALTH_CHECK_ENABLED = (
    os.getenv("HTTP_HEALTH_CHECK_ENABLED", "true").lower() == "true"
)
FRONTEND_HEALTH_URL = os.getenv(
    "FRONTEND_HEALTH_URL",
    "http://frontend.online-boutique.svc.cluster.local/_healthz",
)
HTTP_HEALTH_TIMEOUT = float(os.getenv("HTTP_HEALTH_TIMEOUT_SECONDS", "3"))
STATE_RETRIES = 5
MAX_INCIDENT_HISTORY = 100

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("resilienceops")

incident = None
incident_history = []
state_store = None
METRICS = ControllerMetrics()


def utc_now():
    return datetime.now(timezone.utc)


def parse_timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def audit(event, **details):
    record = {
        "timestamp": utc_now().isoformat(),
        "component": "resilienceops-controller",
        "event": event,
        **details,
    }
    log.info(json.dumps(record))


def select_unhealthy_pod(pods, selector):
    """Select only matching Running, NotReady, non-terminating Pods."""
    for pod in pods:
        labels = pod.metadata.labels or {}

        if not all(labels.get(key) == value
                   for key, value in selector.items()):
            continue

        if pod.status.phase != "Running":
            continue

        if pod.metadata.deletion_timestamp is not None:
            continue

        conditions = pod.status.conditions or []
        ready = any(
            condition.type == "Ready" and condition.status == "True"
            for condition in conditions
        )

        if not ready:
            return pod

    return None


def request_pod_eviction(core_api, pod_name, enabled=False):
    """Request a PDB-protected Pod eviction when explicitly enabled."""
    if not enabled:
        audit(
            "remediation_skipped",
            pod=pod_name,
            reason="remediation_disabled",
        )
        return False

    eviction = client.V1Eviction(
        api_version="policy/v1",
        kind="Eviction",
        metadata=client.V1ObjectMeta(name=pod_name),
        delete_options=client.V1DeleteOptions(),
    )

    try:
        core_api.create_namespaced_pod_eviction(
            name=pod_name,
            namespace=NAMESPACE,
            body=eviction,
        )
        audit(
            "remediation_eviction_requested",
            deployment=DEPLOYMENT,
            pod=pod_name,
        )
        return True

    except ApiException as exc:
        audit(
            "remediation_eviction_rejected",
            deployment=DEPLOYMENT,
            pod=pod_name,
            status=exc.status,
            reason=str(exc.reason),
        )
        return False


def claim_remediation_attempt():
    """Persist a single remediation attempt for the active incident."""
    if incident is None:
        return False

    if incident.get("remediation_attempted", False):
        audit(
            "remediation_skipped",
            deployment=DEPLOYMENT,
            reason="incident_attempt_already_used",
        )
        return False

    incident["remediation_attempted"] = True
    persist_state()

    audit(
        "remediation_attempt_claimed",
        deployment=DEPLOYMENT,
        detected_at=incident["detected_at"],
    )
    return True


def verify_frontend_http_health():
    """Verify the frontend through its Kubernetes Service endpoint."""
    try:
        with urllib.request.urlopen(
            FRONTEND_HEALTH_URL,
            timeout=HTTP_HEALTH_TIMEOUT,
        ) as response:
            healthy = 200 <= response.status < 300

        if healthy:
            audit("recovery_http_check_passed", url=FRONTEND_HEALTH_URL)
        else:
            audit(
                "recovery_http_check_failed",
                url=FRONTEND_HEALTH_URL,
                status=response.status,
            )

        return healthy

    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        audit(
            "recovery_http_check_failed",
            url=FRONTEND_HEALTH_URL,
            reason=str(exc),
        )
        return False


def remediate_deployment(core_api, deployment):
    """Attempt one PDB-protected eviction for an eligible frontend Pod."""
    if not REMEDIATION_ENABLED:
        return False

    if incident is None:
        return False

    selector = (
        deployment.spec.selector.match_labels
        if deployment.spec.selector else {}
    )

    if not selector:
        audit(
            "remediation_skipped",
            deployment=DEPLOYMENT,
            reason="deployment_selector_missing",
        )
        return False

    label_selector = ",".join(
        f"{key}={value}" for key, value in selector.items()
    )

    pods = core_api.list_namespaced_pod(
        namespace=NAMESPACE,
        label_selector=label_selector,
    )

    candidate = select_unhealthy_pod(pods.items, selector)

    if candidate is None:
        audit(
            "remediation_skipped",
            deployment=DEPLOYMENT,
            reason="no_eligible_unhealthy_pod",
        )
        return False

    if not claim_remediation_attempt():
        return False

    METRICS.remediation_attempted()

    accepted = request_pod_eviction(
        core_api,
        candidate.metadata.name,
        enabled=REMEDIATION_ENABLED,
    )

    if accepted:
        METRICS.eviction_requested()
    else:
        METRICS.eviction_rejected()

    return accepted


class IncidentStore:
    """Persist controller state in a Kubernetes ConfigMap."""

    def __init__(self, core_api):
        self.core_api = core_api

    def _empty_state(self):
        return {
            "active_incident": None,
            "incident_history": [],
        }

    def load(self):
        for attempt in range(STATE_RETRIES):
            try:
                configmap = self.core_api.read_namespaced_config_map(
                    name=STATE_CONFIGMAP,
                    namespace=STATE_NAMESPACE,
                )
                raw_state = (configmap.data or {}).get("state.json")

                if not raw_state:
                    return self._empty_state()

                state = json.loads(raw_state)
                return {
                    "active_incident": state.get("active_incident"),
                    "incident_history": state.get(
                        "incident_history", []
                    )[-MAX_INCIDENT_HISTORY:],
                }

            except ApiException as exc:
                if exc.status == 404:
                    body = client.V1ConfigMap(
                        metadata=client.V1ObjectMeta(
                            name=STATE_CONFIGMAP,
                            namespace=STATE_NAMESPACE,
                        ),
                        data={
                            "state.json": json.dumps(self._empty_state())
                        },
                    )
                    try:
                        self.core_api.create_namespaced_config_map(
                            namespace=STATE_NAMESPACE,
                            body=body,
                        )
                        return self._empty_state()
                    except ApiException as create_exc:
                        if create_exc.status == 409:
                            continue
                        raise

                if exc.status == 409 and attempt < STATE_RETRIES - 1:
                    continue
                raise

        raise RuntimeError("Could not initialize incident state ConfigMap")

    def save(self, active_incident, history):
        payload = {
            "active_incident": active_incident,
            "incident_history": history[-MAX_INCIDENT_HISTORY:],
        }
        serialized = json.dumps(payload, separators=(",", ":"))

        for attempt in range(STATE_RETRIES):
            try:
                configmap = self.core_api.read_namespaced_config_map(
                    name=STATE_CONFIGMAP,
                    namespace=STATE_NAMESPACE,
                )
                configmap.data = {"state.json": serialized}

                self.core_api.replace_namespaced_config_map(
                    name=STATE_CONFIGMAP,
                    namespace=STATE_NAMESPACE,
                    body=configmap,
                )
                return

            except ApiException as exc:
                if exc.status == 404:
                    body = client.V1ConfigMap(
                        metadata=client.V1ObjectMeta(
                            name=STATE_CONFIGMAP,
                            namespace=STATE_NAMESPACE,
                        ),
                        data={"state.json": serialized},
                    )
                    try:
                        self.core_api.create_namespaced_config_map(
                            namespace=STATE_NAMESPACE,
                            body=body,
                        )
                        return
                    except ApiException as create_exc:
                        if create_exc.status == 409:
                            continue
                        raise

                if exc.status == 409 and attempt < STATE_RETRIES - 1:
                    continue
                raise

        raise RuntimeError("Could not persist incident state after retries")


def persist_state():
    if state_store is not None:
        state_store.save(incident, incident_history)


def add_history(status, incident_data, reason=None, duration=None):
    record = {
        "deployment": DEPLOYMENT,
        "status": status,
        "detected_at": incident_data["detected_at"],
        "finished_at": utc_now().isoformat(),
    }

    if reason:
        record["reason"] = reason

    if duration is not None:
        record["observed_recovery_duration_seconds"] = round(
            duration, 3
        )

    incident_history.append(record)
    del incident_history[:-MAX_INCIDENT_HISTORY]


def observe_deployment(deployment, core_api=None, verify_http=False):
    """Observe deployment availability and track one incident lifecycle."""
    global incident

    desired = deployment.spec.replicas or 0
    available = deployment.status.available_replicas or 0
    healthy = desired == 0 or available >= desired

    if healthy:
        if incident is not None:
            if (
                verify_http
                and HTTP_HEALTH_CHECK_ENABLED
                and not verify_frontend_http_health()
            ):
                METRICS.recovery_verification_failed()
                audit(
                    "recovery_verification_pending",
                    deployment=DEPLOYMENT,
                    reason="http_health_check_failed",
                )
                return

            if verify_http and HTTP_HEALTH_CHECK_ENABLED:
                METRICS.recovery_verification_passed()

            duration = (
                utc_now() - parse_timestamp(incident["started_at"])
            ).total_seconds()

            recovered_incident = incident.copy()
            METRICS.incident_recovered(duration)
            audit(
                "incident_recovered",
                deployment=DEPLOYMENT,
                desired=desired,
                available=available,
                detected_at=incident["detected_at"],
                observed_recovery_duration_seconds=round(duration, 3),
                recovery_timeout_exceeded=incident["timeout_emitted"],
            )

            add_history(
                "RECOVERED",
                recovered_incident,
                duration=duration,
            )
            incident = None
            persist_state()
        return

    current_state = {
        "desired": desired,
        "available": available,
    }

    if incident is None:
        now = utc_now()
        incident = {
            "started_at": now.isoformat(),
            "detected_at": now.isoformat(),
            "timeout_emitted": False,
            "remediation_attempted": False,
            "last_observed_state": current_state,
        }
        METRICS.incident_detected()
        audit(
            "incident_detected",
            deployment=DEPLOYMENT,
            state="DEGRADED",
            desired=desired,
            available=available,
        )
        persist_state()
    else:
        previous_state = incident.get("last_observed_state")

        if previous_state is None:
            # Backward compatibility for incidents created before
            # duplicate suppression was introduced.
            incident["last_observed_state"] = current_state
            persist_state()

        elif previous_state != current_state:
            audit(
                "incident_state",
                deployment=DEPLOYMENT,
                state="RECOVERING",
                desired=desired,
                available=available,
            )
            incident["last_observed_state"] = current_state
            persist_state()

    if core_api is not None:
        try:
            remediate_deployment(core_api, deployment)
        except ApiException as exc:
            audit(
                "remediation_api_error",
                status=exc.status,
                reason=str(exc.reason),
            )

    check_recovery_timeout(desired, available)


def check_recovery_timeout(desired=None, available=None):
    if incident is None or incident["timeout_emitted"]:
        return

    elapsed = (
        utc_now() - parse_timestamp(incident["started_at"])
    ).total_seconds()

    if elapsed >= RECOVERY_TIMEOUT:
        incident["timeout_emitted"] = True
        METRICS.recovery_timeout()
        audit(
            "recovery_timeout",
            deployment=DEPLOYMENT,
            desired=desired,
            available=available,
            observed_duration_seconds=round(elapsed, 3),
            recovery_timeout_seconds=RECOVERY_TIMEOUT,
        )
        persist_state()


def process_event(event, core_api=None):
    global incident

    event_type = event.get("type")
    deployment = event.get("object")

    if deployment is None:
        return

    if event_type == "DELETED":
        audit(
            "deployment_deleted",
            deployment=DEPLOYMENT,
            incident_was_active=incident is not None,
        )

        if incident is not None:
            aborted_incident = incident.copy()
            audit(
                "incident_aborted",
                deployment=DEPLOYMENT,
                reason="deployment_deleted",
                detected_at=incident["detected_at"],
            )
            add_history(
                "ABORTED",
                aborted_incident,
                reason="deployment_deleted",
            )
            incident = None
            METRICS.set_active_incident(False)
            persist_state()

        return

    if event_type in ("ADDED", "MODIFIED"):
        observe_deployment(deployment, core_api=core_api, verify_http=True)


def run_watch(apps, core_api):
    """Watch one Deployment and periodically evaluate recovery timeout."""
    field_selector = f"metadata.name={DEPLOYMENT}"

    while True:
        watcher = watch.Watch()

        try:
            snapshot = apps.list_namespaced_deployment(
                namespace=NAMESPACE,
                field_selector=field_selector,
            )

            if not snapshot.items:
                audit("deployment_not_found", deployment=DEPLOYMENT)
                time.sleep(WATCH_TIMEOUT)
                continue

            observe_deployment(snapshot.items[0], core_api=core_api, verify_http=True)

            for event in watcher.stream(
                apps.list_namespaced_deployment,
                namespace=NAMESPACE,
                field_selector=field_selector,
                resource_version=snapshot.metadata.resource_version,
                timeout_seconds=WATCH_TIMEOUT,
            ):
                process_event(event, core_api=core_api)

        except ApiException as exc:
            audit(
                "kubernetes_api_error",
                status=exc.status,
                reason=str(exc.reason),
            )
            if exc.status == 410:
                audit("watch_resource_version_expired")
            else:
                time.sleep(WATCH_TIMEOUT)

        except Exception as exc:
            audit("controller_error", error=str(exc))
            time.sleep(WATCH_TIMEOUT)

        finally:
            watcher.stop()

        check_recovery_timeout()


def main():
    global state_store, incident, incident_history

    config.load_incluster_config()
    core = client.CoreV1Api()
    apps = client.AppsV1Api()

    state_store = IncidentStore(core)
    restored_state = state_store.load()
    incident = restored_state["active_incident"]
    incident_history = restored_state["incident_history"]

    METRICS.set_active_incident(incident is not None)
    metrics_port = int(os.getenv("METRICS_PORT", "8000"))
    METRICS.start_server(port=metrics_port)

    audit(
        "controller_started",
        namespace=NAMESPACE,
        deployment=DEPLOYMENT,
        mode="guarded_remediation" if REMEDIATION_ENABLED else "observe_only",
        metrics_port=metrics_port,
        watch_timeout_seconds=WATCH_TIMEOUT,
        recovery_timeout_seconds=RECOVERY_TIMEOUT,
        restored_active_incident=incident is not None,
        restored_history_count=len(incident_history),
    )

    if incident is not None:
        audit(
            "incident_state_restored",
            deployment=DEPLOYMENT,
            detected_at=incident["detected_at"],
            timeout_emitted=incident["timeout_emitted"],
        )

    run_watch(apps, core)


if __name__ == "__main__":
    main()
