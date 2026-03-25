# Database Connection Exhaustion Runbook

## Alert: DatabaseConnectionExhausted

Triggers when the database connection pool utilization exceeds 90%.

## Common Causes

1. **Connection leak** — Application opens connections but doesn't close them properly. Common in error paths where cleanup code is skipped.

2. **Traffic spike** — Sudden increase in requests exceeds the pool size. Each request holds a connection during the entire database operation.

3. **Slow queries** — Queries taking longer than expected hold connections longer, effectively reducing the available pool size.

4. **Connection timeout misconfiguration** — Pool doesn't reclaim idle connections aggressively enough.

## Diagnosis Steps

1. Check current active connections:
   ```bash
   psql -h $DB_HOST -c "SELECT count(*) FROM pg_stat_activity WHERE state = 'active';"
   ```

2. Find which application is holding the most connections:
   ```bash
   psql -h $DB_HOST -c "SELECT application_name, state, count(*) FROM pg_stat_activity GROUP BY 1, 2 ORDER BY 3 DESC;"
   ```

3. Find long-running queries:
   ```bash
   psql -h $DB_HOST -c "SELECT pid, now() - pg_stat_activity.query_start AS duration, query FROM pg_stat_activity WHERE state = 'active' AND (now() - pg_stat_activity.query_start) > interval '30 seconds' ORDER BY duration DESC;"
   ```

4. Check the connection pool metrics from the application:
   ```bash
   curl http://<pod-ip>:8080/metrics | grep db_pool
   ```

## Remediation

### Immediate

1. Kill idle connections older than 10 minutes:
   ```bash
   psql -h $DB_HOST -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE state = 'idle' AND query_start < now() - interval '10 minutes';"
   ```
   **Risk: HIGH** — May interrupt transactions that appear idle but are in the middle of application logic.

2. Rolling restart of application pods to reset connection pools:
   ```bash
   kubectl rollout restart deployment/app -n production
   ```

### Follow-up

- Review connection pool configuration (min, max, idle timeout)
- Add connection leak detection (log connections that aren't returned within 60s)
- Implement PgBouncer as a connection pooler to manage connections centrally
- Add alerts on connection pool utilization at 70% (warning) and 90% (critical)
