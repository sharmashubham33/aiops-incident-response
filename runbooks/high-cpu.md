# High CPU Usage Runbook

## Alert: HighCPUUsage

Triggers when CPU utilization exceeds 90% for more than 5 minutes on any pod.

## Common Causes

1. **Thread pool exhaustion** — Application threads stuck in retry loops against an unresponsive downstream service. The CPU is burning cycles on exponential backoff retries.

2. **Garbage collection storms** — JVM or Go runtime spending excessive time in GC due to memory pressure. Check GC metrics alongside CPU.

3. **Runaway query** — A database query or API call returning unexpectedly large result sets, causing serialization overhead.

4. **Traffic spike** — Legitimate traffic increase beyond what the current replica count can handle. Check the request rate metric.

## Diagnosis Steps

1. Identify the highest CPU consumer:
   ```bash
   kubectl top pods -n production --sort-by=cpu | head -5
   ```

2. Check if it's a retry loop:
   ```bash
   kubectl logs <pod-name> -n production --tail=100 | grep -i "retry\|backoff\|timeout"
   ```

3. Check for GC pressure (Go services):
   ```bash
   curl http://<pod-ip>:8080/debug/pprof/goroutine?debug=1 | head -50
   ```

## Remediation

### Immediate (restore service)

1. Restart the affected pod:
   ```bash
   kubectl delete pod <pod-name> -n production
   ```

2. If CPU remains high after restart, scale horizontally:
   ```bash
   kubectl scale deployment <deploy> -n production --replicas=5
   ```

### Follow-up (prevent recurrence)

- Add circuit breaker to downstream calls
- Implement request timeout enforcement
- Set CPU limits to prevent noisy neighbor
- Add HPA for auto-scaling based on CPU
