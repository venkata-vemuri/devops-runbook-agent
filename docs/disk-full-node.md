# Disk full on a node or server

## Symptoms
Writes fail with "no space left on device". Pods are evicted with DiskPressure. Log rotation fails and the application cannot write its log file.

## First checks
Run `df -h` to see which filesystem is full, then `du -xh /var/log | sort -h` to find what is using the space.
On Kubernetes, run `kubectl describe node <name>` and look for the DiskPressure condition.

## Common causes
Log files that are never rotated, a debug log level left on, core dumps, or old container images and layers.

## Fix
Compress or remove old logs, truncate the offending file, run `docker system prune` or clear unused images, then confirm rotation works. Add an alert at 80% usage.
