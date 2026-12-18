# Database connection exhaustion

## Symptoms
Errors such as "too many connections", "remaining connection slots are reserved" or "timeout waiting for connection from pool". Error rate rises while database CPU stays low.

## First checks
Check the number of open connections against `max_connections`. Run `SELECT count(*), state FROM pg_stat_activity GROUP BY state;`.
Look at the application pool size setting and at which service holds the most connections.

## Common causes
A pool size set too small or too large after a config change, a retry storm from a worker that keeps opening new connections, connections leaked by code that never closes them, or too many replicas each with their own pool.

## Fix
Restore the pool size, add a retry limit with backoff, close leaked connections, put a pooler such as PgBouncer in front, and alert at 80% of the limit.
