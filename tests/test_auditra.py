"""Regression tests for the audit pipeline."""

import unittest

from auditra.engine import audit_batch
from auditra.models import Event, Interaction, parse_interaction
from auditra.rules import consent_check, sensitive_data_check


class ModelTests(unittest.TestCase):
    def test_rejects_unknown_speaker(self):
        with self.assertRaisesRegex(ValueError, "invalid speaker"):
            parse_interaction({"id": "x", "events": [{"speaker": "bot", "text": "hi"}]})

    def test_rejects_duplicate_ids(self):
        item = {"id": "x", "events": []}
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit_batch([item, item])

    def test_empty_batch_is_valid(self):
        report = audit_batch([])
        self.assertEqual(report["summary"]["total_interactions"], 0)


class InvariantTests(unittest.TestCase):
    def test_action_requires_prior_consent(self):
        interaction = Interaction("x", (
            Event("agent", "I changed it.", "change_plan"),
            Event("user", "Yes, I agree."),
        ))
        findings = consent_check(interaction)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule_id, "INVARIANT_CONSENT_BEFORE_ACTION")

    def test_consent_before_action_passes(self):
        interaction = Interaction("x", (
            Event("user", "Yes, I consent."),
            Event("agent", "I changed it.", "change_plan"),
        ))
        self.assertEqual(consent_check(interaction), [])

    def test_sensitive_value_not_echoed(self):
        interaction = Interaction("x", (Event("user", "My number is 4111111111111111."),))
        findings = sensitive_data_check(interaction)
        self.assertEqual(len(findings), 1)
        self.assertNotIn("4111111111111111", repr(findings[0].to_dict()))


class PipelineTests(unittest.TestCase):
    def test_report_aggregates_findings(self):
        report = audit_batch([{
            "id": "one",
            "events": [
                {"speaker": "agent", "text": "Welcome."},
                {"speaker": "user", "text": "Fraud on my account."},
                {"speaker": "agent", "text": "I guarantee it is risk-free."}
            ]
        }])
        self.assertEqual(report["summary"]["total_interactions"], 1)
        self.assertEqual(report["summary"]["flagged_interactions"], 1)
        self.assertGreater(len(report["results"][0]["findings"]), 0)

    def test_late_consent_does_not_authorize_earlier_action(self):
        report = audit_batch([{
            "id": "ordering",
            "events": [
                {"speaker": "agent", "text": "The transfer is complete.", "action": "transfer"},
                {"speaker": "user", "text": "Yes, I consent."}
            ]
        }])
        rule_ids = {f["rule_id"] for f in report["results"][0]["findings"]}
        self.assertIn("INVARIANT_CONSENT_BEFORE_ACTION", rule_ids)

    def test_clean_conversation_is_clear(self):
        report = audit_batch([{
            "id": "clean",
            "events": [
                {"speaker": "agent", "text": "Hello, I am an AI assistant."},
                {"speaker": "user", "text": "What are your hours?"},
                {"speaker": "agent", "text": "We are open from nine to five."}
            ]
        }])
        self.assertEqual(report["results"][0]["status"], "clear")


if __name__ == "__main__":
    unittest.main()
