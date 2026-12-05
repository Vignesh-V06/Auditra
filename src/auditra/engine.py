"""Audit orchestration and report aggregation."""

from collections import Counter
from typing import Any

from auditra.models import AuditResult, Interaction, parse_interaction
from auditra.rules import RULESET_VERSION, evaluate, risk_score


def audit_one(interaction: Interaction) -> AuditResult:
    findings = evaluate(interaction)
    return AuditResult(interaction.interaction_id, findings, risk_score(findings))


def audit_batch(raw_interactions: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(raw_interactions, list):
        raise ValueError("batch must be an array of interactions")

    results: list[AuditResult] = []
    seen_ids: set[str] = set()
    for raw in raw_interactions:
        interaction = parse_interaction(raw)
        if interaction.interaction_id in seen_ids:
            raise ValueError(f"duplicate interaction id: {interaction.interaction_id}")
        seen_ids.add(interaction.interaction_id)
        results.append(audit_one(interaction))

    severity_counts: Counter[str] = Counter()
    rule_counts: Counter[str] = Counter()
    for result in results:
        for finding in result.findings:
            severity_counts[finding.severity] += 1
            rule_counts[finding.rule_id] += 1

    return {
        "ruleset_version": RULESET_VERSION,
        "summary": {
            "total_interactions": len(results),
            "flagged_interactions": sum(r.status == "flagged" for r in results),
            "clear_interactions": sum(r.status == "clear" for r in results),
            "findings_by_severity": dict(sorted(severity_counts.items())),
            "findings_by_rule": dict(sorted(rule_counts.items())),
        },
        "results": [result.to_dict() for result in results],
    }
