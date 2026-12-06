Submission Header: Problem 4 — AI Voice Agent Safety & Invariant Verification
Candidate Name: Vignesh V.
Institution & Roll Identifier: VIT Vellore | 23BCE0983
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

CI ran 53 tests successfully on both Python 3.11.18 and 3.12.16, including API protocol and adversarial-language cases. A mixed five-profile synthetic workload processed 100,000 calls / 340,000 events. Python 3.11: 3.103139 s, 32,225.43 calls/s, 109,566.47 events/s. Python 3.12: 3.602063 s, 27,761.87 calls/s, 94,390.34 events/s. Both runs recorded 80,000 flagged calls and 100,000 findings. A separate 100-case curated synthetic evaluation set also exercises all five rules with 10 positive and 10 negative fixtures per rule. Its evaluator reports call-level and per-rule confusion matrices, accuracy, precision, recall, F1-score, specificity, false-positive/negative rates, and ROC-AUC from the heuristic risk score. The risk score is not a calibrated probability, and these curated fixtures are regression evidence rather than real-world performance estimates. In CI run 47620241665, the call-level confusion matrix was [[50, 0], [0, 50]] (TN, FP / FN, TP); accuracy, precision, recall, F1-score, specificity, and ROC-AUC were each 1.000. Each rule had 10 true positives and 90 true negatives on this fixture set. These perfect synthetic-set scores do not establish generalization to production or unseen transcripts. Runner: Ubuntu 26.04.1 x86_64, Linux 7.0.0-1020-azure, 4 vCPUs, 16,759,431,168 bytes of reported memory. Docker build/run and sample-report redaction checks also passed in both CI jobs. These are measurements from GitHub Actions run 47618622286. Repeated hosted-runner samples varied, so results are machine- and load-dependent. This is a synthetic in-memory microbenchmark; the 80% flagged ratio is determined by the deliberately mixed test profiles and is not real-world prevalence or model accuracy.

## 7. Trade-Off Analysis & Scalability Limits

Regex rules are fast and explainable but can miss paraphrases or flag benign context. Transcript auditing cannot validate audio or transcription quality. At 10x load, likely bottlenecks are request parsing, batch memory, regex evaluation, and report serialization; chunk requests, shard calls across stateless workers, apply bounded queues/backpressure, and persist results asynchronously.

## 8. AI Assistance Audit Log

Tools used: ChatGPT (OpenAI) for architecture discussion, implementation drafting, and review. During edge-case hardening, an AI-generated patch referenced new negation-check patterns before defining their compiled regular expressions. Source review caught the undefined names before CI; the patterns were defined and regression tests were added. The corrected branch then passed the 42-test suite on Python 3.11 and 3.12. Earlier consent-rule refinement also added action-scoped consent metadata (`consent_for`), affirmative-language validation, and single-use consumption; tests cover mismatched, negated, withdrawn, and reused consent.
