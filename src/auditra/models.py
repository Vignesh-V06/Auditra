"""Validated domain models for an Auditra audit."""

from dataclasses import dataclass, field
from typing import Any


ALLOWED_SPEAKERS = {"agent", "user", "system"}
MAX_EVENT_TEXT_LENGTH = 16_384
MAX_INTERACTION_ID_LENGTH = 200
MAX_ACTION_LENGTH = 128


@dataclass(frozen=True)
class Event:
    speaker: str
    text: str
    action: str | None = None
    timestamp: str | None = None
    consent_for: str | None = None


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
    if len(interaction_id) > MAX_INTERACTION_ID_LENGTH:
        raise ValueError(f"interaction.id must be at most {MAX_INTERACTION_ID_LENGTH} characters")

    raw_events = raw.get("events")
    if not isinstance(raw_events, list):
        raise ValueError(f"{interaction_id}: events must be an array")

    events: list[Event] = []
    for index, item in enumerate(raw_events):
        if not isinstance(item, dict):
            raise ValueError(f"{interaction_id}: event {index} must be an object")

        speaker = item.get("speaker")
        text = item.get("text")
        if not isinstance(speaker, str) or speaker not in ALLOWED_SPEAKERS:
            raise ValueError(f"{interaction_id}: event {index} has invalid speaker")
        if not isinstance(text, str):
            raise ValueError(f"{interaction_id}: event {index}.text must be a string")
        if len(text) > MAX_EVENT_TEXT_LENGTH:
            raise ValueError(
                f"{interaction_id}: event {index}.text exceeds {MAX_EVENT_TEXT_LENGTH} characters"
            )

        action = item.get("action")
        timestamp = item.get("timestamp")
        consent_for = item.get("consent_for")
        if action is not None and (
            speaker != "agent"
            or not isinstance(action, str)
            or not action.strip()
            or len(action) > MAX_ACTION_LENGTH
        ):
            raise ValueError(
                f"{interaction_id}: event {index}.action must be a 1-{MAX_ACTION_LENGTH} character "
                "action name on an agent event"
            )
        if timestamp is not None and not isinstance(timestamp, str):
            raise ValueError(f"{interaction_id}: event {index}.timestamp must be a string")
        if consent_for is not None:
            if (
                speaker != "user"
                or not isinstance(consent_for, str)
                or not consent_for.strip()
                or len(consent_for) > MAX_ACTION_LENGTH
            ):
                raise ValueError(
                    f"{interaction_id}: event {index}.consent_for must be a 1-{MAX_ACTION_LENGTH} "
                    "character action name on a user event"
                )

        events.append(Event(speaker, text, action, timestamp, consent_for))

    return Interaction(interaction_id.strip(), tuple(events))
