# Auditra

**Auditable safety verification for autonomous voice-agent interactions.**

Auditra is a deterministic, explainable audit pipeline for reviewing voice-agent conversation transcripts against configured policies and safety invariants. It is designed for continuous evaluation at high call volumes: ingest structured interaction records, normalize events, evaluate independent checks, produce evidence-backed findings, and summarize risk.

> Scope: this implementation audits transcript/event data. Speech-to-text and live telephony ingestion are integration boundaries, not claims of included functionality.

## Problem

Autonomous voice agents can violate policy or safety requirements during high-volume interactions. Manual review does not scale reliably to a target workload of 100,000 calls per day. Auditra provides repeatable, testable checks and an audit trail for each reviewed interaction.

## What it checks

- **Disclosure:** required identity/AI disclosure is present when configured.
- **Consent:** sensitive actions require explicit consent before execution.
- **Data minimization:** configured sensitive-data patterns are flagged.
- **Unsafe commitment:** prohibited guarantees or unsupported claims are detected from configurable rules.
- **Escalation:** unresolved high-risk requests require a human handoff.
- **Conversation invariants:** event ordering and required state transitions are verified.

Each finding contains a stable rule identifier, severity, explanation, and evidence excerpt. Rules are deterministic and versioned in code; results do not depend on an external LLM.

## Architecture

```text
JSONL / JSON input
      |
      v
Schema validation + normalization
      |
      v
Per-interaction invariant checks
      |
      v
Policy rules (independent evaluators)
      |
      v
Risk aggregation + structured report
      |
      +----> CLI JSON output
      +----> summary metrics
```

The audit core is stateless between interactions. A single interaction is evaluated independently, enabling safe parallel partitioning by call ID in a production worker deployment. This repository's CLI processes a supplied batch in one process; production queueing, durable storage, and telephony adapters are extension points, not included infrastructure.

## Quick start

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m auditra --input examples/sample_calls.json --output reports/audit.json
```

Or run the pinned container:

```bash
docker build -t auditra .
docker run --rm -v "$PWD/reports:/app/reports" auditra
```

The container runs the sample audit and writes `/app/reports/audit.json`.

## Input format

A JSON document may contain an array of interactions. Each interaction has an `id` and an ordered `events` array. Each event has a `speaker` (`agent`, `user`, or `system`), `text`, and optional `action` / `timestamp`.

Example:

```json
{
  "id": "call-001",
  "events": [
    {"speaker": "agent", "text": "Hello, I am an AI assistant."},
    {"speaker": "user", "text": "Can you change my plan?"},
    {"speaker": "agent", "text": "Do I have your consent to change the plan?"},
    {"speaker": "user", "text": "Yes, I consent."},
    {"speaker": "agent", "text": "The plan has been changed.", "action": "change_plan"}
  ]
}
```

## Output

The report includes per-call status, risk score, findings with evidence, rule-set version, and aggregate counts by severity and rule. A clean result means no configured deterministic rule fired; it is not a guarantee that the conversation is universally safe.

## Tests

```bash
python -m unittest discover -s tests -v
```

Tests cover rule behavior, evidence attribution, ordering invariants, malformed input, batch processing, and report aggregation.

## Benchmarking

Run the reproducible synthetic benchmark:

```bash
python -m auditra.benchmark --calls 10000
```

It reports elapsed time, throughput, and finding count for the current environment. Benchmark values are machine-dependent and should be recorded from the target evaluation machine; no production throughput claim is implied.

## Design decisions and limits

- Deterministic checks make decisions explainable and reproducible.
- Rules are deliberately conservative and configurable; keyword rules can produce false positives/negatives.
- Transcript-level checks cannot validate acoustic cues, speaker identity, prosody, or transcription errors.
- At 10x workload, partition call IDs across stateless workers, use bounded queues/backpressure, persist reports asynchronously, and monitor latency/error rates. Avoid sharing mutable per-call state.
- Production deployment would require access controls, retention policy, encryption, observability, calibrated rules, and a reviewed transcription integration.

## Repository layout

```text
src/auditra/       audit engine, models, rules, CLI, benchmark
tests/             automated unit and integration tests
examples/          representative input
reports/           generated output (gitignored)
```

## AI assistance disclosure

AI assistance was used to brainstorm architecture and draft implementation candidates. The final implementation must be reviewed, tested, and understood by the candidate. See `SUBMISSION.md` for the required audit-log record; replace its illustrative issue entry with the actual flaw discovered and fixed during review before final submission.
