# ImagePullBackOff or ErrImagePull

## Symptoms
A pod stays in ImagePullBackOff or ErrImagePull and never starts. Events show "failed to pull image" or "pull access denied" or "manifest unknown".

## First checks
Run `kubectl describe pod <name>` and read the Events section for the exact registry error.
Check the image name and tag for typos, and confirm the tag exists in the registry.

## Common causes
A tag that was never pushed or was deleted, registry credentials missing or expired in the imagePullSecret, a private registry the node cannot reach, or rate limiting by a public registry.

## Fix
Push the missing tag or correct the reference, refresh the pull secret, fix network access to the registry, then delete the pod so it is recreated.
