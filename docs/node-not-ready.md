# Node NotReady

## Symptoms
`kubectl get nodes` shows a node as NotReady. Pods on that node are marked Unknown or are rescheduled. The kubelet has stopped posting status.

## First checks
Run `kubectl describe node <name>` and read the Conditions and Events.
Log in to the node and run `systemctl status kubelet` and `journalctl -u kubelet --since "30 min ago"`.

## Common causes
The kubelet stopped or crashed, the node ran out of memory, disk or PIDs, the container runtime is unhealthy, or the network between the node and the control plane is down.

## Fix
Restart the kubelet and container runtime, free resources, or cordon and drain the node with `kubectl drain <name> --ignore-daemonsets` and replace it.
