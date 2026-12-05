# Auditra

**Auditable safety verification for autonomous voice-agent interactions.**

Auditra is a deterministic, explainable audit pipeline for reviewing voice-agent conversation transcripts against policy rules and safety invariants. It validates interaction records, evaluates independent checks, produces evidence-backed findings, and summarizes risk across a batch.

> **Scope:** This implementation audits transcript/event data. Speech-to-text and live telephony ingestion are integration boundaries, not included functionality.

## Problem

Autonomous voice agents can violate policy or safety requirements across a target workload of 100,000 daily calls. Auditra provides repeatable checks and an auditable result for each supplied interaction.

## What it checks

- **Disclosure:** checks whether an agent message identifies the assistant as AI/automated.
- **Consent:** requires an earlier user consent signal before an action event; a signal is single-use.
- **Sensitive data:** flags configured identifier/payment-card-like patterns and redacts the matched value from evidence.
- **Unsupported guarantees:** flags absolute guarantees and risk-free claims in agent messages.
- **High-risk escalation:** checks that a high-risk request receives a human-escalation response.

Each finding includes a stable rule ID, severity, explanation, event indices, and evidence. Rules are deterministic; no external LLM is called in the audit path.

## Architecture

```text
JSON input
   |
   v
Schema validation and normalization
   |
   v
Per-interaction invariant checks
   |
   v
Independent policy evaluators
   |
   v
Risk aggregation and JSON report
```

The audit core is stateless between interactions. Each call is evaluated independently, allowing partitioning by interaction ID across workers. This repository's CLI processes one supplied batch in one process; production queueing, persistent storage, and telephony adapters are extension points, not included infrastructure.

## One-command execution

Requires Docker. From the repository root, run:

```bash
make run
```

This builds the pinned Python container, runs the sample batch, and writes `reports/audit.json` on the host.

For a local Python run (Python 3.11+):

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
source .venv/bin/activate
python -m auditra --input examples/sample_calls.json --output reports/audit.json
```

The project uses only the Python standard library; `requirements.txt` intentionally contains no third-party runtime packages.

## Input format

A JSON file may contain one interaction object or an array of interactions. Each interaction has a unique non-empty `id` and an ordered `events` array. Each event has a `speaker` (`agent`, `user`, or `system`), `text`, and optional `action` / `timestamp`.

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

## Output and tests

The report includes rule-set version, per-call status, risk score, findings, and aggregate counts by severity and rule. A `clear` result means no implemented deterministic rule fired; it is not a universal safety guarantee.

Run the tests with:

```bash
make test
```

The suite covers malformed inputs, duplicate IDs, consent ordering and single-use behavior, sensitive-data redaction, escalation, and report aggregation.

## Benchmark

Run:

```bash
make benchmark
```

This executes a repeatable synthetic 10,000-call batch and reports elapsed time, throughput, and flagged-call count. Record CPU, memory, OS, Python version, and the actual output from the evaluation machine in `SUBMISSION.md`; throughput is environment-dependent and is not represented as a production SLA.

## Design decisions and limitations

- Deterministic rules provide reproducibility and evidence, but keyword patterns can miss paraphrases or flag benign context.
- Transcript-level checks cannot validate acoustic cues, speaker identity, prosody, or transcription accuracy.
- Consent is modeled as one user signal authorizing the next action event. Real systems should bind consent to action type, scope, and expiry.
- At 10x traffic, partition calls across stateless workers, use bounded queues/backpressure, persist reports asynchronously, and monitor tail latency and error rates.
- Production deployment additionally requires access controls, retention policy, encryption, observability, calibrated policy rules, and reviewed transcription integration.

## Repository layout

```text
README.md
SUBMISSION.md
Dockerfile
Makefile
src/auditra/       audit engine, models, rules, CLI, benchmark
tests/             automated tests
examples/          representative interactions
reports/           generated output (gitignored)
```

## AI assistance

AI assistance was used for architecture planning and implementation drafting. The mandatory issue/fix record is documented in `SUBMISSION.md` and should be understood and defended by the candidate.
