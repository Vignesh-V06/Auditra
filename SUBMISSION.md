# Submission Header

**Problem Number & Title:** Problem 4 — AI Voice Agent Safety & Invariant Verification  
**Candidate Name:** Vignesh V.  
**Institution & Roll Identifier:** VIT Vellore | [Roll Number]  
**GitHub Repository Link:** https://github.com/Vignesh-V06/Auditra  
**Target Commit Hash:** [Insert final frozen 7–40 character commit SHA]

## 1. Problem Definition

Autonomous voice agents may breach policy or safety requirements across high-volume calls. Auditra addresses continuous, repeatable auditing of interaction transcripts/events, with a stated challenge target of 100,000 daily calls.

## 2. Solution Approach with usecase

An operator supplies structured call records. Auditra validates and normalizes each record, evaluates configured rules and conversation invariants, and emits findings with severity and evidence. The operator reviews per-call findings and aggregate risk counts. Deterministic checks were chosen for reproducibility and transparent explanations; the trade-off is that nuanced language may require richer, separately evaluated semantic models.

## 3. User Interface Design wherever applicable

The submission exposes a command-line interface accepting JSON input and writing a machine-readable JSON report. A separate dashboard is not included.

## 4. System Architecture & Technical Approach

The pipeline consists of schema validation, event normalization, independent rule evaluation, invariant verification, risk aggregation, and report serialization. Each call is evaluated independently. Rule identifiers and evidence excerpts support traceability. The Python implementation uses standard-library data structures and has no external runtime dependencies. This keeps deployment and execution predictable for the sample workload.

## 5. Invariants, Concurrency & Edge Conditions

The engine validates required fields and event order, avoids cross-call mutable state, and produces a result for each valid interaction. Malformed records are rejected with actionable errors. Independent calls can be partitioned across workers; a production deployment should use bounded queues and idempotent call identifiers. Final invariant list and evidence are represented by the automated regression tests.

## 6. Empirical Benchmarks & Performance Metrics

Run `python -m auditra.benchmark --calls 10000` on the evaluation machine. Record CPU, RAM, Python version, call count, elapsed time, throughput, and finding count here after the final run. Do not substitute results from another machine.

## 7. Trade-Off Analysis & Scalability Limits

Keyword/rule checks are fast and explainable but can miss paraphrases or flag benign mentions. Transcript auditing does not validate audio quality or transcription correctness. At 10x load, partition calls across stateless workers, apply queue backpressure, persist reports asynchronously, and monitor tail latency and error rates.

## 8. AI Assistance Audit Log

AI assistance was used for planning and implementation drafting. During review, a consent-ordering edge case was identified: a naive whole-transcript search could allow consent spoken after an action to authorize that earlier action. Auditra instead scans events in order and only accepts an earlier user consent signal; a regression test places consent after the action and verifies that the violation remains flagged. Candidate should personally review this reasoning and all code before freezing the submission.
