# Pod CrashLoopBackOff Runbook

## Alert: PodCrashLooping

Triggers when a pod has restarted more than 5 times in the last 10 minutes.

## Common Causes

1. **OOM Kill** — Container exceeds its memory limit. The kernel OOM killer terminates the process. Kubernetes restarts it, it leaks memory again, and the cycle repeats.

2. **Failed health check** — Liveness probe fails repeatedly. The kubelet kills the container, but the issue persists after restart (e.g., bad config, missing dependency).

3. **Missing dependency** — Application crashes on startup because a required service (database, config server) is unreachable.

4. **Bad deployment** — New code has a startup crash bug. Check if the crash started after a recent deployment.

## Diagnosis Steps

1. Check the pod status and last termination reason:
   ```bash
   kubectl describe pod <pod-name> -n production | grep -A 10 "Last State"
   ```
   Look for `Reason: OOMKilled` or `Reason: Error`.

2. Check restart count and timing:
   ```bash
   kubectl get pod <pod-name> -n production -o jsonpath='{.status.containerStatuses[0].restartCount}'
   ```

3. Check recent deployments:
   ```bash
   kubectl rollout history deployment/<deploy> -n production
   ```

4. Check application logs (may be empty if crash is immediate):
   ```bash
   kubectl logs <pod-name> -n production --previous
   ```

## Remediation

### If OOM Kill:

1. Increase memory limit temporarily:
   ```bash
   kubectl patch deployment <deploy> -n production -p \
     '{"spec":{"template":{"spec":{"containers":[{"name":"app","resources":{"limits":{"memory":"1Gi"}}}]}}}}'
   ```

2. File a bug to investigate the memory leak.

### If Bad Deployment:

1. Rollback to the previous version:
   ```bash
   kubectl rollout undo deployment/<deploy> -n production
   ```

### If Missing Dependency:

1. Check dependency health:
   ```bash
   kubectl get pods -n production | grep -i database
   ```

2. Fix the dependency first, then the pod will self-heal.
