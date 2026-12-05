Submission Header: Problem 4 — AI Voice Agent Safety & Invariant Verification
Candidate Name: Vignesh V.
Institution & Roll Identifier: VIT Vellore | [College Roll Number]
GitHub Repository Link: https://github.com/Vignesh-V06/Auditra
Target Commit Hash: [Insert frozen target commit SHA before submission]

## 1. Problem Definition

Autonomous voice agents may breach policy or safety requirements at 100,000 daily calls. Auditra continuously reviews structured interaction events and reports policy violations and invariant failures with evidence.

## 2. Solution Approach with usecase

An upstream voice-agent/transcription adapter posts a JSON interaction to the API or an operator supplies a batch to the CLI. Auditra validates the schema, evaluates deterministic policy rules, and returns per-call findings and aggregate severity counts. Deterministic checks provide reproducible explanations; nuanced paraphrases remain a limitation.

## 3. User Interface Design wherever applicable

Auditra provides a CLI for batch review and a bounded-concurrency HTTP API with health and audit endpoints. A dashboard and speech-to-text interface are outside scope.

## 4. System Architecture & Technical Approach

The pipeline comprises schema validation, normalization, independent policy evaluators, invariant verification, risk scoring, aggregation, and report serialization. Immutable event records, sets, lists, and counters support the workload. A standard-library-only Python runtime avoids third-party dependencies. The HTTP server limits concurrent handlers; calls can also be sharded across stateless workers.

## 5. Invariants, Concurrency & Edge Conditions

Checks include unique non-empty interaction IDs, valid speaker roles, bounded event text, affirmative action-scoped consent before execution, single-use consent, sensitive-value redaction from all evidence, first-message AI disclosure, and human escalation in the first agent response to a high-risk request. Malformed payloads fail explicitly. Tests cover negated, late, mismatched, and reused consent; absent/late escalation; PII leakage across findings; invalid input; and concurrent API handling.

## 6. Empirical Benchmarks & Performance Metrics

A deterministic mixed five-profile synthetic workload of 100,000 calls is benchmarked in CI. The timed interval covers in-memory audit execution and excludes synthetic input generation. Insert the verified CI elapsed time, calls/second, events/second, finding count, and runner environment here after the final run. Results are a synthetic microbenchmark, not a production SLA.

## 7. Trade-Off Analysis & Scalability Limits

Regex rules are fast and explainable but can miss paraphrases or flag benign context. Transcript auditing cannot validate audio or transcription quality. At 10x load, likely bottlenecks are request parsing, batch memory, regex evaluation, and report serialization; chunk requests, shard calls across stateless workers, apply bounded queues/backpressure, and persist results asynchronously.

## 8. AI Assistance Audit Log

Tools used: ChatGPT (OpenAI) for architecture discussion, implementation drafting, and review. An initial AI-generated consent check retained generic consent after an action, allowing a later action to be authorized incorrectly. Review led to action-scoped consent metadata (`consent_for`), affirmative-language validation, and single-use consumption; regression tests cover mismatched, negated, and reused consent. The candidate must review and be able to explain this invariant.
