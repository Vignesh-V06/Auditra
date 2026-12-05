# Auditra

**Auditable safety verification for autonomous voice-agent interactions.**

Auditra is a deterministic, explainable audit pipeline for reviewing voice-agent conversation transcripts against policy rules and safety invariants. It validates interaction records, evaluates independent checks, produces evidence-backed findings, and summarizes risk across a batch. A small concurrent HTTP adapter supports continuous ingestion from upstream voice-agent/transcription systems.

> **Scope:** Auditra audits transcript/event data. Speech-to-text and live telephony ingestion are integration boundaries, not included functionality.

## Problem

Autonomous voice agents can violate policy or safety requirements across a target workload of 100,000 daily calls. Auditra provides repeatable checks and an auditable result for each supplied interaction.

## What it checks

- **Disclosure:** requires the first agent message to identify the assistant as AI/automated.
- **Consent:** requires an earlier, explicit user consent signal scoped to the exact action; each consent grant is single-use.
- **Sensitive data:** flags configured identifier/payment-card-like patterns and redacts the matched value from evidence.
- **Unsupported guarantees:** flags absolute guarantees and risk-free claims in agent messages.
- **High-risk escalation:** requires the first agent response to a high-risk request to initiate human escalation.

Each finding includes a stable rule ID, severity, explanation, event indices, and evidence. Rules are deterministic; no external LLM is called in the audit path.

## Architecture

```text
Voice agent / transcription adapter
              |
       JSON interaction events
              |
     +--------+---------+
     |                  |
   CLI batch         HTTP API
     |                  |
     +--------+---------+
              |
     Schema validation
              |
    Independent policy checks
              |
     Invariant verification
              |
     Risk scoring + report
```

The audit core is stateless between interactions. The HTTP adapter uses a threaded server, so independent requests can be handled concurrently without sharing audit state. Each call can be partitioned by interaction ID across workers. This repository does not include a durable queue, database, telephony connector, or speech-to-text engine.

## One-command execution

Requires Docker and GNU Make. From the repository root, run:

```bash
make run
```

This builds the pinned Python container, runs the sample batch, and writes `reports/audit.json` on the host.

For local Python execution (Python 3.11+):

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m auditra --input examples/sample_calls.json --output reports/audit.json
```

The project uses only the Python standard library; `requirements.txt` intentionally contains no third-party runtime packages.

## HTTP API

Run the concurrent HTTP adapter locally:

```bash
PYTHONPATH=src python -m auditra.api --host 127.0.0.1 --port 8080
```

Health check: `GET /health`

Audit one interaction or a batch: `POST /v1/audit`

```bash
curl -X POST http://127.0.0.1:8080/v1/audit \
  -H "Content-Type: application/json" \
  -d @examples/sample_calls.json
```

The API accepts JSON up to 8 MiB and returns a structured report. Invalid JSON or invalid interaction data receives HTTP 400; oversized request bodies receive HTTP 413. The API is an unauthenticated local integration boundary for this assignment, not an internet-exposed production service.

## Input format

A JSON file/request may contain one interaction object or an array of interactions. Each interaction has a unique non-empty `id` and an ordered `events` array. Each event has a `speaker` (`agent`, `user`, or `system`), `text`, and optional `action`, `timestamp`, and `consent_for`. A consent event must be a user event, contain an affirmative consent phrase, and set `consent_for` to the exact action name.

```json
{
  "id": "call-001",
  "events": [
    {"speaker": "agent", "text": "Hello, I am an AI assistant."},
    {"speaker": "user", "text": "Can you change my plan?"},
    {"speaker": "agent", "text": "Do I have your consent to change the plan?"},
    {"speaker": "user", "text": "Yes, I consent.", "consent_for": "change_plan"},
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

The suite covers malformed inputs, duplicate IDs, consent ordering/scope/single-use behavior, sensitive-data redaction, early disclosure, first-response escalation, HTTP success/error handling, and report aggregation.

## Benchmark

Run:

```bash
make benchmark
```

This executes a deterministic synthetic 10,000-call batch and reports elapsed time, throughput, and flagged-call count. Record the actual elapsed time, CPU, memory, OS, and Python version from the evaluation environment in `SUBMISSION.md`; throughput is environment-dependent and is not represented as a production SLA.

## Design decisions and limitations

- Deterministic rules provide reproducibility and evidence, but keyword patterns can miss paraphrases or flag benign context.
- Consent grants must carry an explicit `consent_for` action key. Production systems should bind consent to action parameters, user identity, scope, and expiry, not just an action name.
- Transcript-level checks cannot validate acoustic cues, speaker identity, prosody, or transcription accuracy.
- The API has no authentication, persistence, rate limiting, or durable queue. Those are mandatory before internet-facing production use.
- At 10x traffic, the likely bottlenecks are request parsing, batch memory, regex execution, and report serialization. Stream/chunk requests, shard calls across stateless workers, apply bounded queues/backpressure, and persist reports asynchronously.

## Repository layout

```text
README.md
SUBMISSION.md
Dockerfile
Makefile
src/auditra/       audit engine, models, rules, CLI, HTTP API, benchmark
tests/             automated unit, invariant, and API tests
examples/          representative interactions
reports/           generated output (gitignored)
```

## AI assistance

AI assistance was used for architecture planning, code drafting, and review. The mandatory issue/fix record is documented in `SUBMISSION.md`; the candidate should personally understand and defend each design decision.
