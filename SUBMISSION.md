Submission Header: Problem 4 — AI Voice Agent Safety & Invariant Verification
Candidate Name: Vignesh V.
Institution & Roll Identifier: VIT Vellore | [College Roll Number]
GitHub Repository Link: https://github.com/Vignesh-V06/Auditra
Target Commit Hash: [Insert frozen target commit SHA before submission]

## 1. Problem Definition

Autonomous voice agents may breach policy or safety requirements at 100,000 daily calls. Auditra continuously reviews structured interaction events and reports policy violations and invariant failures with evidence.

## 2. Solution Approach with usecase

An upstream voice-agent/transcription adapter posts a JSON interaction to the API or an operator supplies a batch to the CLI. Auditra validates the schema, evaluates deterministic rules, and returns per-call findings and aggregate severity counts. Deterministic checks provide reproducible explanations; nuanced paraphrases remain a limitation.

## 3. User Interface Design wherever applicable

Auditra provides a CLI for batch review and a threaded HTTP API with health and audit endpoints. A dashboard and speech-to-text interface are outside scope.

## 4. System Architecture & Technical Approach

The pipeline comprises schema validation, event normalization, independent policy evaluators, invariant verification, risk scoring, aggregation, and report serialization. Immutable event/interaction records, sets, lists, and counters support the workload. A standard-library-only Python runtime avoids third-party runtime dependencies. The threaded HTTP adapter shares no mutable per-call audit state; calls can also be sharded across stateless workers.

## 5. Invariants, Concurrency & Edge Conditions

Checks include unique non-empty interaction IDs, valid speaker roles, bounded event text, action-scoped consent before execution, single-use consent, sensitive-value redaction, first-message AI disclosure, and human escalation in the first agent response to a high-risk request. Malformed payloads fail explicitly. Tests cover incorrect consent scope, late/reused consent, absent/late escalation, invalid input, and concurrent request handling.

## 6. Empirical Benchmarks & Performance Metrics

Run `make benchmark` for a deterministic synthetic 10,000-call batch. Record actual elapsed time, calls/second, flagged count, CPU, RAM, OS, Python version, and runner details from the final evaluation environment here. This microbenchmark is not a production SLA.

## 7. Trade-Off Analysis & Scalability Limits

Regex rules are fast and explainable but can miss paraphrases or flag benign context. Transcript auditing cannot validate audio or transcription quality. At 10x load, likely bottlenecks are request parsing, batch memory, regex evaluation, and report serialization; chunk requests, shard calls across stateless workers, apply bounded queues/backpressure, and persist reports asynchronously.

## 8. AI Assistance Audit Log

Tools used: ChatGPT (OpenAI) for architecture discussion, implementation drafting, and review. An initial AI-generated consent check retained a generic boolean after one action, allowing a later unrelated action to be incorrectly authorized. Review led to action-scoped consent metadata (`consent_for`) and single-use consumption; regression tests now cover mismatched scope and repeated actions. The candidate must review and be able to explain this invariant.
