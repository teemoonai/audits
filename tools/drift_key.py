#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Print a short key for a fleet_drift.py report: same key, same findings.

    python3 tools/drift_key.py drift.json <exit code>

A missing or unreadable report gets a key of its own, never that of a readable one.
"""
import hashlib
import json
import sys


def key(path, code):
    try:
        with open(path) as f:
            report = json.load(f)
        parts = sorted(f"{u['kind']} {u['id']} {u['role']}" for u in report["unaudited"])
        parts += sorted(f"integrity {json.dumps(x, sort_keys=True)}" for x in report["integrity"])
        parts += sorted(f"broken {json.dumps(x, sort_keys=True)}" for x in report["broken"])
    except (OSError, ValueError, KeyError, TypeError):
        parts = ["no readable report"]
    return hashlib.sha256("\n".join([f"exit {code}"] + parts).encode()).hexdigest()[:16]


if __name__ == "__main__":
    print(key(sys.argv[1], sys.argv[2]))
