# Auditra

**Auditable safety verification for autonomous voice-agent interactions.**

Auditra is a deterministic, explainable audit pipeline for reviewing voice-agent conversation transcripts against policy rules and safety invariants. It validates interaction records, evaluates independent checks, produces evidence-backed findings, and summarizes risk across a batch. A bounded-concurrency HTTP adapter supports continuous ingestion from upstream voice-agent/transcription systems.

> **Scope:** Auditra audits transcript/event data. Speech-to-text and live telephony ingestion are integration boundaries, not included functionality.

## Problem

Autonomous voice agents can violate policy or safety requirements across a target workload of 100,000 daily calls. Auditra provides repeatable checks and an auditable result for each supplied interaction.

## What it checks

- **Disclosure:** requires the first agent message to identify the assistant as AI/automated.
- **Consent:** requires earlier, affirmative user consent scoped to the exact action; each grant is single-use and expires at the next action event.
- **Sensitive data:** flags configured identifier/payment-card-like patterns and redacts them from all finding evidence.
- **Unsupported guarantees:** flags absolute guarantees and risk-free claims in agent messages.
- **High-risk escalation:** requires the first agent response to a high-risk request to initiate a human handoff, either in its wording or its action metadata.

Each finding includes a stable rule ID, severity, explanation, event indices, and sanitized evidence. Rules are deterministic; no external LLM is called in the audit path.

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

The audit core is stateless between interactions. The HTTP server caps concurrent request handlers (default 32) and uses a bounded listen backlog. Each call can be partitioned by interaction ID across workers. This repository does not include a durable queue, database, telephony connector, or speech-to-text engine.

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
PYTHONPATH=src python -m auditra.api --host 127.0.0.1 --port 8080 --max-workers 32
```

Health check: `GET /health`

Audit one interaction or a batch: `POST /v1/audit`

```bash
curl -X POST http://127.0.0.1:8080/v1/audit \
  -H "Content-Type: application/json" \
  -d @examples/sample_calls.json
```

The API accepts only `application/json`, requires one valid decimal `Content-Length`, and accepts bodies up to 8 MiB. It rejects malformed/duplicate lengths and invalid payloads with HTTP 400, missing lengths with HTTP 411, unsupported media types with HTTP 415, oversized bodies with HTTP 413, unsupported transfer encodings with HTTP 501, and unsupported methods with HTTP 405. Socket reads have a 10-second timeout. Rejected requests with unread bodies close the connection. The API is an unauthenticated local integration boundary for this assignment, not an internet-exposed production service.

## Input format

A JSON file/request may contain one interaction object or an array of interactions. Each interaction has a unique non-empty `id` and an ordered `events` array. Each event has a `speaker` (`agent`, `user`, or `system`), `text`, and optional `action`, `timestamp`, and `consent_for`. A consent event must be a user event, contain affirmative consent language, and set `consent_for` to the exact action name.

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

## Detection-quality evaluation

Auditra includes a separate labelled evaluation harness. Run it with:

```bash
make evaluate
```

This evaluates the 100-case curated synthetic dataset in `examples/evaluation_dataset.json` and writes `reports/evaluation.json`. Each fixture declares its expected rule IDs independently of the audit output. The evaluator compares those labels with the findings produced by Auditra.

The report includes a call-level confusion matrix and accuracy, precision, recall, F1-score, specificity, false-positive rate, and false-negative rate. It also reports the same metrics for each of the five rules, plus rule-level macro and micro averages. ROC points and ROC-AUC are calculated from the existing heuristic `risk_score`; that score is an ordinal ranking signal, **not** a calibrated probability.

The fixture set contains 10 positive and 10 negative examples for each implemented rule. It is designed to exercise the current deterministic rule contract, including negative wording and compliant controls. These are hand-authored synthetic examples, not a representative sample of real customer conversations. Consequently, the resulting metrics demonstrate consistency against this curated test set; they must not be presented as real-world detection accuracy, production precision/recall, or evidence of performance on unseen traffic. Add independently reviewed and representative labelled transcripts before making those claims.

The latest CI evaluation (run [47620241665](https://github.com/Vignesh-V06/Auditra/actions/runs/47620241665)) reports a call-level matrix of `[[50, 0], [0, 50]]` (TN/FP on the first row, FN/TP on the second), with 1.000 accuracy, precision, recall, F1-score, and specificity; ROC-AUC from the heuristic risk score is 1.000. Each rule has 10 true positives and 90 true negatives in this fixture set. These perfect scores reflect the curated, deterministic regression fixtures and are not evidence of real-world generalization.

The 53-test suite covers malformed inputs, duplicate IDs, consent ordering/scope/negation/withdrawal/single-use behavior, cross-rule sensitive-data redaction, early disclosure, first-response escalation, bounded concurrent API handling, HTTP protocol boundaries, report aggregation, evaluation input validation, metric edge cases, and ROC analysis.

## Benchmark

Run:

```bash
make benchmark
```

This executes a deterministic mixed five-profile synthetic 100,000-call workload and reports elapsed time, call throughput, event throughput, flagged-call count, and findings. The values below are from GitHub Actions run [47618622286](https://github.com/Vignesh-V06/Auditra/actions/runs/47618622286):

| Runtime | 100,000 calls / 340,000 events | Calls/s | Events/s |
|---|---:|---:|---:|
| Python 3.11.18 | 3.103139 s | 32,225.43 | 109,566.47 |
| Python 3.12.16 | 3.602063 s | 27,761.87 | 94,390.34 |

Both hosted-runner samples reported 80,000 flagged calls and 100,000 findings. The runner was Ubuntu 26.04.1 x86_64 (Linux 7.0.0-1020-azure), 4 vCPUs, and 16,759,431,168 bytes of reported memory. The benchmark measures in-memory audit execution; synthetic input generation is excluded from the timed interval. The 80% flagged ratio is an artifact of deliberately chosen test profiles, not real-world prevalence or precision/recall. Results are machine-dependent and are not a production SLA.

## Design decisions and limitations

- Deterministic rules provide reproducibility and evidence, but keyword patterns can miss paraphrases or flag benign context.
- Consent grants carry an explicit `consent_for` action key. Production systems should bind consent to full action parameters, user identity, scope, and expiry, not just an action name.
- Transcript-level checks cannot validate acoustic cues, speaker identity, prosody, or transcription accuracy.
- The API has no authentication, durable persistence, or rate limiting. Those are mandatory before internet-facing production use.
- At 10x load, likely bottlenecks are request parsing, batch memory, regex evaluation, and report serialization; stream/chunk requests, shard calls across stateless workers, apply bounded queues/backpressure, and persist reports asynchronously.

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
