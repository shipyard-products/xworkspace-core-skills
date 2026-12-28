"""Verify the optional metrics branch with synthetic OTLP/HTTP JSON on loopback."""

import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, ProxyHandler, build_opener

CONFIG = Path(__file__).with_name("gfeature-metrics.yaml")
COUNT = "ofrep_evaluations_total"
DURATION = "ofrep_evaluation_duration_ms"


def attrs(values):
    return [{"key": key, "value": {"stringValue": value}} for key, value in values.items()]


def metric(key, n, t, *, reason="SPLIT", cache="MISS", provider="guance", start=None,
           duration=False):
    delta = start is None
    labels = {"feature_flag.provider.name": provider, "cache_status": cache,
              "feature_flag.result.reason": reason, "feature_flag.version": "fixture-v1",
              "user.id": "must-be-removed"}
    if key:
        labels["feature_flag.key"] = key
    point = {"attributes": attrs(labels), "startTimeUnixNano": str(t - 1 if delta else start),
             "timeUnixNano": str(t)}
    body = {"aggregationTemporality": 1 if delta else 2, "dataPoints": [point]}
    if duration:
        point.update(count=str(n), sum=12.0*n, explicitBounds=[10.0], bucketCounts=["0", str(n)])
        return {"name": DURATION, "unit": "ms", "histogram": body}
    point["asInt"] = str(n)
    return {"name": COUNT, "sum": dict(body, isMonotonic=True)}


def send(port, metrics):
    resource = {"attributes": attrs({"service.name": "flags-test", "service.instance.id": "one",
                                     "user.id": "must-be-removed"})}
    scope = {"scope": {"name": "fixture"}, "metrics": metrics}
    data = {"resourceMetrics": [{"resource": resource, "scopeMetrics": [scope]}]}
    req = Request(f"http://127.0.0.1:{port}/v1/metrics", data=json.dumps(data).encode(),
                  headers={"Content-Type": "application/json"})
    with build_opener(ProxyHandler({})).open(req, timeout=4) as response:
        if response.status != 200:
            raise RuntimeError(f"Unexpected OTLP status {response.status}")


def run(binary, output):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, FLAGS_PORT=str(port), FLAGS_ENVIRONMENT="local-test",
               FLAGS_OUTPUT=str(output))
    args = ["--config", str(CONFIG)]
    subprocess.run([binary, "validate", *args], env=env, check=True)
    proc = subprocess.Popen([binary, *args], env=env)
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError("Collector stopped during startup")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                    break
            except OSError:
                time.sleep(0.05)
        else:
            raise TimeoutError("Collector startup")
        t0 = time.time_ns() - 1_000_000_000
        send(port, [metric("counter", 4, t0+1, start=t0),
                    metric("timer", 4, t0+1, start=t0, duration=True)])
        send(port, [metric("counter", 7, t0+2, start=t0),
                    metric("timer", 7, t0+2, start=t0, duration=True),
                    metric("failure", 1, t0+2, reason="ERROR"),
                    metric("lower", 1, t0+2, reason="error"),
                    metric("cached", 9, t0+2, cache="304"),
                    metric("other", 9, t0+2, provider="selfhosted"),
                    metric(None, 9, t0+2, duration=True)])
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def verify(output):
    raw = output.read_text()
    if "must-be-removed" in raw:
        raise ValueError("unapproved attribute leaked")
    rows = []
    for line in raw.splitlines():
        for rm in json.loads(line).get("resourceMetrics", []):
            for sm in rm["scopeMetrics"]:
                for m in sm["metrics"]:
                    body = m.get("sum", m.get("histogram"))
                    for point in body["dataPoints"]:
                        labels = {a["key"]: a["value"]["stringValue"] for a in point["attributes"]}
                        if (body["aggregationTemporality"] != 1 or
                                labels["gfeature.environment"] != "local-test" or
                                labels["gfeature.flag_version"] != "fixture-v1"):
                            raise ValueError("unexpected temporality, environment or version")
                        rows.append((m["name"], labels["feature_flag.key"], labels["gfeature.outcome"],
                                     int(point.get("asInt", point.get("count")))))
    expected = [("gfeature.evaluations", "counter", "success", 3),
                ("gfeature.evaluation.duration", "timer", "success", 3),
                ("gfeature.evaluations", "lower", "error", 1),
                ("gfeature.evaluations", "failure", "error", 1)]
    if sorted(rows) != sorted(expected):
        raise ValueError(f"Unexpected fixture result: {rows}")
    print("PASS: delta counter/histogram, error, labels, filtering and attribute removal")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        out = Path(directory) / "synthetic.json"
        run(sys.argv[1] if len(sys.argv) > 1 else "otelcol-contrib", out)
        verify(out)
