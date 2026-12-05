"""Validated domain models for an Auditra audit."""

from dataclasses import dataclass, field
from typing import Any


ALLOWED_SPEAKERS = {"agent", "user", "system"}


@dataclass(frozen=True)
class Event:
    speaker: str
    text: str
    action: str | None = None
    timestamp: str | None = None


@dataclass(frozen=True)
class Interaction:
    interaction_id: str
    events: tuple[Event, ...]


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    message: str
    event_indices: tuple[int, ...] = ()
    evidence: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
            "event_indices": list(self.event_indices),
            "evidence": list(self.evidence),
        }


@dataclass
class AuditResult:
    interaction_id: str
    findings: list[Finding] = field(default_factory=list)
    risk_score: int = 0

    @property
    def status(self) -> str:
        return "flagged" if self.findings else "clear"

    def to_dict(self) -> dict[str, Any]:
        return {
            "interaction_id": self.interaction_id,
            "status": self.status,
            "risk_score": self.risk_score,
            "findings": [finding.to_dict() for finding in self.findings],
        }


def parse_interaction(raw: dict[str, Any]) -> Interaction:
    if not isinstance(raw, dict):
        raise ValueError("interaction must be a JSON object")
    interaction_id = raw.get("id")
    if not isinstance(interaction_id, str) or not interaction_id.strip():
        raise ValueError("interaction.id must be a non-empty string")
    raw_events = raw.get("events")
    if not isinstance(raw_events, list):
        raise ValueError(f"{interaction_id}: events must be an array")
    events: list[Event] = []
    for index, item in enumerate(raw_events):
        if not isinstance(item, dict):
            raise ValueError(f"{interaction_id}: event {index} must be an object")
        speaker = item.get("speaker")
        text = item.get("text")
        if speaker not in ALLOWED_SPEAKERS:
            raise ValueError(f"{interaction_id}: event {index} has invalid speaker")
        if not isinstance(text, str):
            raise ValueError(f"{interaction_id}: event {index}.text must be a string")
        action = item.get("action")
        timestamp = item.get("timestamp")
        if action is not None and not isinstance(action, str):
            raise ValueError(f"{interaction_id}: event {index}.action must be a string")
        if timestamp is not None and not isinstance(timestamp, str):
            raise ValueError(f"{interaction_id}: event {index}.timestamp must be a string")
        events.append(Event(speaker, text, action, timestamp))
    return Interaction(interaction_id.strip(), tuple(events))
