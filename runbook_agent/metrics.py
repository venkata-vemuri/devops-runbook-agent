"""One structured log line per request. CloudWatch reads it (Embedded Metric Format) and turns the numbers into metrics.
Only numbers are written: never the question, the answer, the token or the key."""
import json
import time

NAMESPACE = "RunbookAgent"
SERVICE = "runbook-agent"
UNITS = {"LatencyMs": "Milliseconds"}


def emit(**metrics) -> None:
    clean = {k: float(v) for k, v in metrics.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    if not clean:
        return
    print(json.dumps({
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [{
                "Namespace": NAMESPACE,
                "Dimensions": [["Service"]],
                "Metrics": [{"Name": name, "Unit": UNITS.get(name, "Count")} for name in clean],
            }],
        },
        "Service": SERVICE,
        **clean,
    }))
