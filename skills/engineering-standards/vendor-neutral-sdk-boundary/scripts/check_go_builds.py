#!/usr/bin/env python3
"""Compare linked Go modules of OTel-enabled and compiled-out builds."""

import argparse
import subprocess
import sys
from pathlib import Path

SDK = "go.opentelemetry.io/otel/sdk"
DENY = ("github.com/DataDog/dd-trace-go", "gopkg.in/DataDog/dd-trace-go.v1",
        "github.com/GuanceCloud/gfeature-go")


def inspect(info):
    modules = set()
    metadata = {}
    for line in info.splitlines():
        fields = line.split()
        if len(fields) < 2:
            continue
        kind, name = fields[:2]
        if kind in ("dep", "mod", "=>"):
            modules.add(name)
        elif kind == "path":
            metadata["path"] = name
        elif kind == "build":
            key, _, value = name.partition("=")
            metadata[key] = value
    if not modules or not all(metadata.get(k) for k in ("path", "GOOS", "GOARCH")):
        raise ValueError("incomplete Go build metadata")
    return metadata, modules


def matches(name, prefix):
    name, prefix = name.casefold(), prefix.casefold()
    return name == prefix or name.startswith(prefix + "/")


def compare(on, off, extra=()):
    a, b = inspect(on), inspect(off)
    problems = []
    for key in ("path", "GOOS", "GOARCH", "vcs.revision"):
        if a[0].get(key) != b[0].get(key):
            problems.append("mismatched " + key)
    for label, (_, modules) in (("on", a), ("off", b)):
        for prefix in (*DENY, *extra):
            if any(matches(name, prefix) for name in modules):
                problems.append(f"{label}: forbidden module under {prefix}")
    if SDK not in a[1]:
        problems.append("on: missing OTel trace SDK module")
    if any(matches(m, SDK) or matches(m, "go.opentelemetry.io/otel/exporters") for m in b[1]):
        problems.append("off: linked OTel SDK or exporter")
    return problems


def read(path):
    return subprocess.run(["go", "version", "-m", str(path.resolve(strict=True))],
                          capture_output=True, text=True, check=True).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("enabled", type=Path)
    parser.add_argument("disabled", type=Path)
    parser.add_argument("--deny", action="append", default=[], help="extra module prefix")
    args = parser.parse_args()
    try:
        problems = compare(read(args.enabled), read(args.disabled), args.deny)
    except (OSError, subprocess.CalledProcessError, ValueError):
        print("Unable to verify Go build metadata for both inputs", file=sys.stderr)
        return 2
    if problems:
        print(*problems, sep="\n", file=sys.stderr)
        return 1
    print("PASS: OTel module boundary and configured module prefixes only")
    return 0


if __name__ == "__main__":
    sys.exit(main())
