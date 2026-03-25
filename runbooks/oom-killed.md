# OOM Killed Runbook

## Alert: OOMKilled

Triggers when a container is terminated by the Linux OOM killer due to exceeding memory limits.

## Common Causes

1. **Memory leak** — Application allocates memory that is never freed. Usage grows linearly until the limit is hit.

2. **Large payload processing** — A single request with an unusually large payload (file upload, API response) causes a temporary memory spike.

3. **In-memory caching without eviction** — Application caches data without size limits or TTL, consuming all available memory.

4. **Insufficient memory limit** — The container limit is set too low for the application's normal working set.

## Diagnosis Steps

1. Confirm OOM kill:
   ```bash
   kubectl describe pod <pod-name> -n production | grep -A5 "Last State"
   # Look for: Reason: OOMKilled
   ```

2. Check memory usage trend:
   ```bash
   # In Prometheus/Grafana:
   # container_memory_working_set_bytes{pod="<pod-name>"} / container_spec_memory_limit_bytes{pod="<pod-name>"}
   ```

3. Check if it's a leak (linear growth) or spike (sudden jump):
   Review the memory graph over the last hour. Linear = leak. Sudden = large payload.

## Remediation

### Immediate

1. Increase memory limit:
   ```bash
   kubectl set resources deployment/<deploy> -n production --limits=memory=2Gi
   ```

2. If the pod is critical, force restart with higher limit immediately.

### Follow-up

- Profile memory usage with pprof (Go) or tracemalloc (Python)
- Add memory-based HPA to scale before OOM
- Implement request payload size limits
- Add cache eviction policies
