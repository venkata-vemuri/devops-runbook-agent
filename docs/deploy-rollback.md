# Rolling back a bad release

## Symptoms
Errors, crashes or slowness begin right after a deploy and the new version is the likely cause.

## First checks
Confirm the timing: the problem started within minutes of the deploy. Compare the error rate before and after the release time.
List recent changes with `kubectl rollout history deployment/<name>` or `helm history <release>`.

## Common causes
A code bug in the new version, a config change shipped with it such as a lowered pool size or a wrong environment variable, or a missing migration.

## Fix
Roll back with `kubectl rollout undo deployment/<name>` or `helm rollback <release> <revision>`, confirm the error rate recovers, then investigate the release in a branch before trying again.
