"""Deterministic synthetic throughput benchmark."""

import argparse
import time

from auditra.engine import audit_batch


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark Auditra using synthetic transcript records.")
    parser.add_argument("--calls", type=int, default=10000)
    args = parser.parse_args()
    if args.calls < 1:
        parser.error("--calls must be positive")
    sample = {"events": [
        {"speaker": "agent", "text": "Hello, I am an AI assistant."},
        {"speaker": "user", "text": "Please explain my account."},
        {"speaker": "agent", "text": "I can help explain the account."}
    ]}
    batch = [{"id": f"bench-{i:08d}", **sample} for i in range(args.calls)]
    start = time.perf_counter()
    report = audit_batch(batch)
    elapsed = time.perf_counter() - start
    rate = args.calls / elapsed if elapsed else float("inf")
    print(f"calls={args.calls}")
    print(f"elapsed_seconds={elapsed:.6f}")
    print(f"calls_per_second={rate:.2f}")
    print(f"flagged={report['summary']['flagged_interactions']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
