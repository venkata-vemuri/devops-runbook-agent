# High latency or slow responses

## Symptoms
Pages or API calls take much longer than normal. The p95 or p99 latency alert fires and users report slowness, while errors may stay low.

## First checks
Compare latency with request rate, CPU, memory and database metrics over the same window.
Check whether it began after a deploy, and look at slow query logs and downstream call timings.

## Common causes
A saturated resource such as CPU or connection pool, a slow database query or missing index, a slow downstream dependency, garbage collection pauses, or too few replicas for the traffic.

## Fix
Scale out if the load is genuine, fix or index the slow query, add a timeout and circuit breaker for the slow dependency, and roll back if a release caused it.
