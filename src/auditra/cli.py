"""Command-line interface."""

import argparse
import json
from pathlib import Path

from auditra.engine import audit_batch


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit voice-agent transcripts against safety rules.")
    parser.add_argument("--input", required=True, help="JSON file containing an array of interactions or one interaction.")
    parser.add_argument("--output", required=True, help="Output JSON report path.")
    args = parser.parse_args()
    source = Path(args.input)
    destination = Path(args.output)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            payload = [payload]
        if not isinstance(payload, list):
            raise ValueError("input JSON must be an interaction object or array")
        report = audit_batch(payload)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.exit(2, f"auditra: error: {exc}\n")
    print(json.dumps(report["summary"], indent=2))
    print(f"Report written to {destination}")
    return 0
