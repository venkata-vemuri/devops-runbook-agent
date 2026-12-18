# Ingress or load balancer returns 502, 503 or 504

## Symptoms
Users see "502 Bad Gateway", "503 Service Unavailable" or "504 Gateway Timeout" from the ingress or load balancer while some backends may be healthy.

## First checks
Run `kubectl get endpoints <service>` to see whether the service has ready pods behind it.
Check the ingress controller logs for upstream errors, and check the readiness probes of the backend pods.

## Common causes
No ready endpoints because pods fail their readiness probe, a service selector that no longer matches the pod labels, a backend slower than the ingress timeout, or pods terminated during a rolling update without a graceful shutdown.

## Fix
Fix the probe or the selector, raise the ingress timeout if the backend is legitimately slow, add a preStop delay for graceful shutdown, then confirm endpoints are populated.
