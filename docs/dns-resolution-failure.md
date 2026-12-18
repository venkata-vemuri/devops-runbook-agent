# DNS resolution failure

## Symptoms
Errors such as "no such host", "Temporary failure in name resolution" or "lookup <name>: server misbehaving". One service cannot reach another by name although the target is healthy.

## First checks
From the failing pod run `nslookup <service-name>` and `cat /etc/resolv.conf`.
Check that the CoreDNS pods are running with `kubectl get pods -n kube-system -l k8s-app=kube-dns` and read their logs.

## Common causes
CoreDNS pods crashing or overloaded, an upstream resolver timing out, a wrong service name or namespace, or a NetworkPolicy blocking port 53.

## Fix
Restart or scale CoreDNS, fix the resolver address, correct the service name, or allow UDP and TCP port 53 in the policy.
