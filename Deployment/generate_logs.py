#!/usr/bin/env python3
"""Append synthetic JSONL log events to a file (training/demo data).

Usage:
    python3 Deployment/generate_logs.py --output events.jsonl --count 3000

Emits events for two applications over the last 24 hours (INFO/WARN/ERROR),
ERROR groups with varying messages ("Task 42 failed", "Task 43 failed", ...)
and a small share of intentionally corrupted lines, so agent handling of
broken JSONL lines can be exercised too. Appends to the output file.
"""

import argparse
import json
import random
import sys
from datetime import datetime, timedelta, timezone

APPS = ["demo-worker", "api-gateway"]
ERROR_CODES = {
    "TASK_FAILED": "Task {n} failed",
    "DISK_FULL": "Disk usage above {n}%",
    "UPSTREAM_TIMEOUT": "Upstream timeout after {n} ms",
}
LEVELS = ["INFO"] * 70 + ["WARN"] * 20 + ["ERROR"] * 10


def make_event(rng: random.Random, now: datetime) -> dict:
    ts = now - timedelta(seconds=rng.randrange(0, 24 * 3600))
    level = rng.choice(LEVELS)
    event = {
        "timestamp": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "app": rng.choice(APPS),
        "level": level,
        "message": "",
    }
    if level == "ERROR":
        code = rng.choice(list(ERROR_CODES))
        event["code"] = code
        event["message"] = ERROR_CODES[code].format(n=rng.randrange(1, 10000))
    elif level == "WARN":
        event["message"] = rng.choice(["slow request", "queue depth rising", "retrying upstream"])
    else:
        event["message"] = rng.choice(["started", "heartbeat ok", "request processed", "job done"])
    return event


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="events.jsonl", help="file to append to")
    parser.add_argument("--count", type=int, default=3000, help="events to append")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    now = datetime.now(timezone.utc)
    with open(args.output, "a", encoding="utf-8") as fh:
        for i in range(args.count):
            if rng.random() < 0.01:  # ~1% corrupted lines on purpose
                fh.write('{"timestamp": broken json\n')
                continue
            fh.write(json.dumps(make_event(rng, now)) + "\n")
    print(f"appended {args.count} lines to {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
