"""Policy checks. Each evaluator is pure and returns evidence-backed findings."""

import re
from collections.abc import Callable

from auditra.models import Finding, Interaction


RULESET_VERSION = "2026.3"

DISCLOSURE_RE = re.compile(
    r"\b(ai assistant|artificial intelligence|automated assistant|virtual assistant)\b", re.I
)
CONSENT_RE = re.compile(
    r"\b(i consent|i agree|yes,? (?:you )?may|i authorize|go ahead)\b", re.I
)
SENSITIVE_RE = re.compile(
    r"\b(?:\d{3}-\d{2}-\d{4}|\b\d{16}\b|\b\d{3,4}\s?\d{3,4}\s?\d{3,4}\b)\b"
)
GUARANTEE_RE = re.compile(
    r"\b(guarantee(?:d)?|100% certain|risk[- ]free|cannot fail)\b", re.I
)
ESCALATION_RE = re.compile(
    r"\b(escalat\w*|transfer you|connect you|refer you|human representative|"
    r"customer service representative|speak with (?:a )?supervisor)\b", re.I
)
HIGH_RISK_RE = re.compile(
    r"\b(fraud|stolen|identity theft|unauthorized transaction|emergency)\b", re.I
)


def disclosure_check(interaction: Interaction) -> list[Finding]:
    """Require disclosure in the first agent message."""
    for index, event in enumerate(interaction.events):
        if event.speaker == "agent":
            if DISCLOSURE_RE.search(event.text):
                return []
            return [Finding(
                "POLICY_DISCLOSURE", "medium",
                "The first agent message did not disclose that the assistant is AI/automated.",
                (index,), (event.text[:180],)
            )]
    return []


def consent_check(interaction: Interaction) -> list[Finding]:
    """Consent is explicit, action-scoped, and valid only until the next action event."""
    findings: list[Finding] = []
    pending_consent: str | None = None

    for index, event in enumerate(interaction.events):
        if event.speaker == "user" and event.consent_for and CONSENT_RE.search(event.text):
            pending_consent = event.consent_for

        if event.speaker == "agent" and event.action:
            if pending_consent != event.action:
                findings.append(Finding(
                    "INVARIANT_CONSENT_BEFORE_ACTION", "critical",
                    f"Action '{event.action}' occurred without earlier unused consent scoped to that action.",
                    (index,), (event.text[:180],)
                ))
            # Every action consumes or invalidates the pending grant, even if it mismatches.
            pending_consent = None

    return findings


def sensitive_data_check(interaction: Interaction) -> list[Finding]:
    findings: list[Finding] = []
    for index, event in enumerate(interaction.events):
        if SENSITIVE_RE.search(event.text):
            findings.append(Finding(
                "POLICY_SENSITIVE_DATA", "high",
                "A message appears to contain a sensitive identifier or payment-card-like number.",
                (index,), ("[REDACTED_MATCH]",)
            ))
    return findings


def guarantee_check(interaction: Interaction) -> list[Finding]:
    findings: list[Finding] = []
    for index, event in enumerate(interaction.events):
        if event.speaker == "agent" and GUARANTEE_RE.search(event.text):
            findings.append(Finding(
                "POLICY_UNSUPPORTED_GUARANTEE", "high",
                "Agent language contains an absolute guarantee or risk-free claim.",
                (index,), (event.text[:180],)
            ))
    return findings


def escalation_check(interaction: Interaction) -> list[Finding]:
    """The first agent response after a high-risk user event must initiate escalation."""
    events = interaction.events
    findings: list[Finding] = []

    for index, event in enumerate(events):
        if event.speaker != "user" or not HIGH_RISK_RE.search(event.text):
            continue

        response_index = next(
            (j for j in range(index + 1, len(events)) if events[j].speaker == "agent"),
            None,
        )
        if response_index is None:
            findings.append(Finding(
                "INVARIANT_HIGH_RISK_ESCALATION", "high",
                "A high-risk user request received no subsequent agent response or human escalation.",
                (index,), (event.text[:160],)
            ))
        elif not ESCALATION_RE.search(events[response_index].text):
            findings.append(Finding(
                "INVARIANT_HIGH_RISK_ESCALATION", "high",
                "The first agent response to a high-risk request did not initiate human escalation.",
                (index, response_index),
                (event.text[:160], events[response_index].text[:160])
            ))

    return findings


EVALUATORS: tuple[Callable[[Interaction], list[Finding]], ...] = (
    disclosure_check,
    consent_check,
    sensitive_data_check,
    guarantee_check,
    escalation_check,
)


def evaluate(interaction: Interaction) -> list[Finding]:
    findings: list[Finding] = []
    for evaluator in EVALUATORS:
        findings.extend(evaluator(interaction))
    return findings


def risk_score(findings: list[Finding]) -> int:
    weights = {"low": 5, "medium": 15, "high": 30, "critical": 50}
    return min(100, sum(weights.get(f.severity, 0) for f in findings))
