# TLS certificate expired or about to expire

## Symptoms
Browsers show a security warning. Clients fail with "x509: certificate has expired or is not yet valid" or "tls handshake failed". Upstream calls fail on every request from the moment of expiry.

## First checks
Run `openssl s_client -connect <host>:443 -servername <host> | openssl x509 -noout -dates` to see the expiry date.
If cert-manager is used, run `kubectl describe certificate <name>` and check the Ready condition and the renewal events.

## Common causes
Automatic renewal failed because the DNS or HTTP challenge could not be completed, the renewal job was disabled, or the certificate was issued by hand and nobody tracked the date.

## Fix
Renew or reissue the certificate, reload the service so it picks up the new file, and add an alert 30 days before expiry.
