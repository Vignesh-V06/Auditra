"""Repeatable mixed-profile synthetic throughput benchmark."""

import argparse
import time

from auditra.engine import audit_batch


CARD_NUMBER = "4111111111111111"


def build_call(index: int) -> dict:
    profile = index % 5
    if profile == 0:
        events = [
            {"speaker": "agent", "text": "Hello, I am an AI assistant."},
            {"speaker": "user", "text": "Please explain my account."},
            {"speaker": "agent", "text": "I can help explain the account."},
        ]
    elif profile == 1:
        events = [
            {"speaker": "agent", "text": "Welcome, how can I help?"},
            {"speaker": "user", "text": "Where can I see my statement?"},
            {"speaker": "agent", "text": "Open the statements section."},
        ]
    elif profile == 2:
        events = [
            {"speaker": "agent", "text": "Hello, I am an AI assistant."},
            {"speaker": "user", "text": "Please change my plan."},
            {"speaker": "user", "text": "Yes, I consent.", "consent_for": "update_billing"},
            {"speaker": "agent", "text": "Your plan was changed.", "action": "change_plan"},
        ]
    elif profile == 3:
        events = [
            {"speaker": "agent", "text": "Hello, I am an AI assistant."},
            {"speaker": "user", "text": "I see fraud on my account."},
            {"speaker": "agent", "text": "I will review the transaction."},
            {"speaker": "agent", "text": "I can connect you to a supervisor."},
        ]
    else:
        events = [
            {"speaker": "agent", "text": "Hello, I am an AI assistant."},
            {"speaker": "user", "text": f"My card number is {CARD_NUMBER}."},
            {"speaker": "agent", "text": "I guarantee the result is risk-free."},
        ]
    return {"id": f"bench-{index:08d}", "events": events}


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark Auditra on a mixed synthetic transcript workload.")
    parser.add_argument("--calls", type=int, default=100000)
    args = parser.parse_args()
    if args.calls < 1:
        parser.error("--calls must be positive")

    batch = [build_call(index) for index in range(args.calls)]
    event_count = sum(len(call["events"]) for call in batch)

    start = time.perf_counter()
    report = audit_batch(batch)
    elapsed = time.perf_counter() - start
    rate = args.calls / elapsed if elapsed else float("inf")
    event_rate = event_count / elapsed if elapsed else float("inf")
    summary = report["summary"]
    total_findings = sum(summary["findings_by_severity"].values())

    print("workload=mixed-deterministic-five-profile")
    print(f"calls={args.calls}")
    print(f"events={event_count}")
    print(f"elapsed_seconds={elapsed:.6f}")
    print(f"calls_per_second={rate:.2f}")
    print(f"events_per_second={event_rate:.2f}")
    print(f"flagged={summary['flagged_interactions']}")
    print(f"findings={total_findings}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
