# Pod Snapshot Evidence Note

The original pods-before.txt and pods-after.txt files are empty.
The benchmark runner log independently records the selected frontend Pod
and Kubernetes API deletion confirmation.

The recovery.json file records:
- Injected Pod: frontend-6949654b5-dqmw6
- Recovery status: PASS
- Recovery duration: 12.953 seconds
- HTTP status after recovery: 200
- Desired replicas: 2
- Recovered Ready replicas: 2

pods-current-after-benchmark.txt records the live state captured
after the benchmark. It is not a historical before/after snapshot.
