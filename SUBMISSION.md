Submission Header: Problem 4 — AI Voice Agent Safety & Invariant Verification
Candidate Name: Vignesh V.
Institution & Roll Identifier: VIT Vellore | [College Roll Number]
GitHub Repository Link: https://github.com/Vignesh-V06/Auditra
Target Commit Hash: [Insert frozen target commit SHA before submission]

## 1. Problem Definition

Autonomous voice agents may breach policy or safety requirements at 100,000 daily calls. Auditra continuously reviews structured interaction events and reports policy violations and invariant failures with evidence.

## 2. Solution Approach with usecase

1. An upstream voice-agent/transcription adapter sends a JSON interaction to the audit API, or an operator supplies a batch to the CLI.
2. Auditra validates each event, checks the policy and invariant rules, and generates a finding for each detected violation.
3. The operator inspects per-call evidence and aggregate severity/rule counts, then routes flagged calls for human review.

Deterministic rules were chosen for repeatability and explainability; nuanced paraphrases remain a limitation.

## 3. User Interface Design wherever applicable

Auditra provides a CLI for batch review and a bounded-concurrency HTTP API with health and audit endpoints. A dashboard and speech-to-text interface are outside scope.

## 4. System Architecture & Technical Approach

The pipeline comprises schema validation, normalization, independent policy evaluators, invariant verification, risk scoring, aggregation, and report serialization. Immutable event records, sets, lists, and counters support the workload. A standard-library-only Python runtime avoids third-party dependencies. The HTTP server limits concurrent handlers; calls can also be sharded across stateless workers.

## 5. Invariants, Concurrency & Edge Conditions

Checks include unique non-empty interaction IDs, valid speaker roles, bounded event text, affirmative action-scoped consent before execution, single-use consent, sensitive-value redaction from all evidence, first-message AI disclosure, and human escalation in the first agent response to a high-risk request. Malformed payloads fail explicitly. Tests cover negated, late, mismatched, and reused consent; absent/late escalation; PII leakage across findings; invalid input; and concurrent API handling.

## 6. Empirical Benchmarks & Performance Metrics

CI ran 23 tests successfully on both Python 3.11.18 and 3.12.16. A mixed five-profile synthetic workload processed 100,000 calls / 340,000 events. Python 3.11: 3.429778 s, 29,156.40 calls/s, 99,131.77 events/s. Python 3.12: 2.766943 s, 36,140.97 calls/s, 122,879.31 events/s. Both runs recorded 80,000 flagged calls and 100,000 findings. Runner: Ubuntu 26.04.1 x86_64, Linux 7.0.0-1020-azure, 4 vCPUs, approximately 16 GB RAM. This is a synthetic in-memory microbenchmark; the 80% flagged ratio is determined by the deliberately mixed test profiles and is not real-world prevalence or model accuracy.

## 7. Trade-Off Analysis & Scalability Limits

Regex rules are fast and explainable but can miss paraphrases or flag benign context. Transcript auditing cannot validate audio or transcription quality. At 10x load, likely bottlenecks are request parsing, batch memory, regex evaluation, and report serialization; chunk requests, shard calls across stateless workers, apply bounded queues/backpressure, and persist results asynchronously.

## 8. AI Assistance Audit Log

Tools used: ChatGPT (OpenAI) for architecture discussion, implementation drafting, and review. An initial AI-generated consent check retained generic consent after an action, allowing a later action to be authorized incorrectly. Review led to action-scoped consent metadata (`consent_for`), affirmative-language validation, and single-use consumption; regression tests cover mismatched, negated, and reused consent. The candidate must review and be able to explain this invariant.
