import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/engineering-standards/vendor-neutral-sdk-boundary/scripts/check_go_builds.py"
spec = importlib.util.spec_from_file_location("check_go_builds", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
OFF = """
    path app/cmd/server
    mod app (devel)
    dep go.opentelemetry.io/otel/trace v1
    build GOARCH=amd64
    build GOOS=linux
"""
ON = OFF + "dep go.opentelemetry.io/otel/sdk v1\n"


class ArtifactTests(unittest.TestCase):
    def test_neutral_api_allowed(self):
        self.assertEqual(audit.compare(ON, OFF + "dep example.org/sdk2 v1", ["example.org/sdk"]), [])

    def test_vendor_nested_replaced_or_custom(self):
        for dep in ("dep github.com/datadog/dd-trace-go/contrib/gin/v2 v2",
                    "=> github.com/GuanceCloud/gfeature-go v1", "dep example.org/sdk v1"):
            with self.subTest(dep=dep):
                self.assertTrue(audit.compare(ON + dep, OFF, ["example.org/sdk"]))
                self.assertTrue(audit.compare(ON, OFF + dep, ["example.org/sdk"]))

    def test_incomplete_or_mismatched(self):
        with self.assertRaises(ValueError):
            audit.compare(ON, "")
        for key in ("amd64", "linux", "app/cmd/server"):
            self.assertTrue(audit.compare(ON, OFF.replace(key, "other")))

    def test_sdk_switch(self):
        self.assertTrue(audit.compare(OFF, OFF))
        for mod in ("sdk", "sdk/metric", "exporters/otlp/otlptrace"):
            self.assertTrue(audit.compare(ON, OFF + "dep go.opentelemetry.io/otel/" + mod))
