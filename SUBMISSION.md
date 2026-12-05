Submission Header: Problem 4 — AI Voice Agent Safety & Invariant Verification
Candidate Name: Vignesh V.
Institution & Roll Identifier: VIT Vellore | [College Roll Number]
GitHub Repository Link: https://github.com/Vignesh-V06/Auditra
Target Commit Hash: [Insert frozen target commit SHA before submission]

## 1. Problem Definition

Autonomous voice agents can breach policy or safety requirements across 100,000 daily calls. Auditra continuously audits structured interaction transcripts/events and reports policy violations and invariant failures with evidence.

## 2. Solution Approach with usecase

An operator supplies a JSON interaction or batch. Auditra validates the schema, evaluates deterministic policy and invariant rules, and emits per-call findings plus aggregate severity/rule counts. Deterministic checks were selected for reproducibility and explainability; nuanced paraphrases remain a limitation.

## 3. User Interface Design wherever applicable

A command-line interface accepts JSON input and writes a machine-readable JSON report. A separate dashboard and telephony UI are outside this implementation's scope.

## 4. System Architecture & Technical Approach

The pipeline comprises schema validation, event normalization, independent rule evaluation, risk scoring, aggregation, and report serialization. Data is represented with immutable event/interaction records, lists of findings, and sets/counters for duplicate detection and aggregation. The standard-library-only Python runtime minimizes dependency risk. Calls are independent and can be partitioned across stateless workers.

## 5. Invariants, Concurrency & Edge Conditions

Implemented checks include unique non-empty interaction IDs, valid speaker roles, consent before an action, single-use consent, redaction of sensitive matches, and escalation of high-risk requests. Malformed records fail explicitly. Duplicate IDs are rejected. The core holds no shared mutable state across calls; production workers should use bounded queues and idempotent IDs. Automated tests cover these cases, including late/reused consent and high-risk requests with no agent reply.

## 6. Empirical Benchmarks & Performance Metrics

Run `make benchmark` for a deterministic synthetic 10,000-call batch. Record the actual elapsed time, calls/second, flagged count, CPU, RAM, OS, and Python version from the evaluation machine here. Do not use results from a different environment or infer a production SLA from this microbenchmark.

## 7. Trade-Off Analysis & Scalability Limits

Regex/rule checks are fast and explainable but are vulnerable to paraphrase misses and contextual false positives. Transcript-only input cannot validate audio or transcription quality. At 10x scale, the likely bottlenecks are batch memory, report serialization, and downstream persistence; stream or chunk batches, shard calls across stateless workers, apply bounded queues/backpressure, and persist results asynchronously.

## 8. AI Assistance Audit Log

Tools used: ChatGPT (OpenAI) for architecture discussion, code drafting, and review. An AI-generated consent implementation retained a boolean consent state after an action, allowing one affirmative response to authorize multiple subsequent actions. Review identified the stale-consent flaw; the evaluator now consumes the consent signal after the next action, and a regression test verifies that a second action without fresh consent is flagged. The candidate must review and be able to explain this design decision.
