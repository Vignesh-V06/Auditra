"""Regression tests for the audit pipeline and concurrent HTTP adapter."""

import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from auditra.api import build_server
from auditra.engine import audit_batch
from auditra.models import Event, Interaction, parse_interaction
from auditra.rules import consent_check, sensitive_data_check


class ModelTests(unittest.TestCase):
    def test_rejects_unknown_or_unhashable_speaker(self):
        for speaker in ("bot", ["agent"], None):
            with self.subTest(speaker=speaker):
                with self.assertRaisesRegex(ValueError, "invalid speaker"):
                    parse_interaction({"id": "x", "events": [{"speaker": speaker, "text": "hi"}]})

    def test_rejects_duplicate_ids(self):
        item = {"id": "x", "events": []}
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit_batch([item, item])

    def test_rejects_oversized_event_text(self):
        with self.assertRaisesRegex(ValueError, "exceeds"):
            parse_interaction({"id": "x", "events": [{"speaker": "user", "text": "a" * 16385}]})

    def test_rejects_invalid_consent_scope(self):
        with self.assertRaisesRegex(ValueError, "consent_for"):
            parse_interaction({
                "id": "x",
                "events": [{"speaker": "agent", "text": "I agree", "consent_for": "payment"}],
            })

    def test_rejects_action_metadata_on_non_agent_event(self):
        with self.assertRaisesRegex(ValueError, "agent event"):
            parse_interaction({
                "id": "x",
                "events": [{"speaker": "user", "text": "transfer", "action": "transfer_funds"}],
            })

    def test_rejects_overlong_action_name(self):
        with self.assertRaisesRegex(ValueError, "action"):
            parse_interaction({
                "id": "x",
                "events": [{"speaker": "agent", "text": "done", "action": "x" * 129}],
            })

    def test_empty_batch_is_valid(self):
        report = audit_batch([])
        self.assertEqual(report["summary"]["total_interactions"], 0)


class InvariantTests(unittest.TestCase):
    def test_action_requires_consent_scoped_to_that_action(self):
        interaction = Interaction("x", (
            Event("user", "Yes, I consent.", consent_for="change_plan"),
            Event("agent", "I moved the funds.", "transfer_funds"),
        ))
        findings = consent_check(interaction)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule_id, "INVARIANT_CONSENT_BEFORE_ACTION")

    def test_matching_consent_before_action_passes(self):
        interaction = Interaction("x", (
            Event("user", "Yes, I consent.", consent_for="change_plan"),
            Event("agent", "I changed it.", "change_plan"),
        ))
        self.assertEqual(consent_check(interaction), [])


    def test_explicit_withdrawal_invalidates_pending_consent(self):
        interaction = Interaction("x", (
            Event("user", "Yes, I consent.", consent_for="change_plan"),
            Event("user", "I do not consent.", consent_for="change_plan"),
            Event("agent", "I changed it anyway.", "change_plan"),
        ))
        findings = consent_check(interaction)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].rule_id, "INVARIANT_CONSENT_BEFORE_ACTION")

    def test_negated_consent_does_not_authorize_action(self):
        interaction = Interaction("x", (
            Event("user", "I do not consent.", consent_for="change_plan"),
            Event("agent", "I changed it.", "change_plan"),
        ))
        self.assertEqual(len(consent_check(interaction)), 1)

    def test_consent_is_single_use_for_multiple_actions(self):
        interaction = Interaction("x", (
            Event("user", "Yes, I consent.", consent_for="change_plan"),
            Event("agent", "I changed the plan.", "change_plan"),
            Event("agent", "I also updated billing.", "update_billing"),
        ))
        findings = consent_check(interaction)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].event_indices, (2,))

    def test_unrelated_action_expires_pending_consent(self):
        interaction = Interaction("x", (
            Event("user", "Yes, I consent.", consent_for="change_plan"),
            Event("agent", "I updated billing.", "update_billing"),
            Event("agent", "I changed the plan.", "change_plan"),
        ))
        findings = consent_check(interaction)
        self.assertEqual(len(findings), 2)

    def test_late_consent_does_not_authorize_earlier_action(self):
        interaction = Interaction("x", (
            Event("agent", "The transfer is complete.", "transfer"),
            Event("user", "Yes, I consent.", consent_for="transfer"),
        ))
        self.assertEqual(len(consent_check(interaction)), 1)

    def test_sensitive_value_not_echoed(self):
        interaction = Interaction("x", (Event("user", "My number is 4111111111111111."),))
        findings = sensitive_data_check(interaction)
        self.assertEqual(len(findings), 1)
        self.assertNotIn("4111111111111111", repr(findings[0].to_dict()))

    def test_sensitive_value_redacted_from_every_finding_evidence(self):
        report = audit_batch([{
            "id": "privacy",
            "events": [
                {"speaker": "agent", "text": "Hello, I am an AI assistant."},
                {"speaker": "user", "text": "My card number is 4111111111111111 and there is fraud."},
                {"speaker": "agent", "text": "I guarantee your 4111111111111111 is risk-free."}
            ]
        }])
        serialized = json.dumps(report)
        self.assertNotIn("4111111111111111", serialized)
        self.assertIn("[REDACTED_MATCH]", serialized)


    def test_negated_may_not_phrase_does_not_authorize(self):
        from auditra.rules import has_affirmative_consent
        self.assertFalse(has_affirmative_consent("Yes, you may not proceed."))

    def test_agree_not_to_phrase_does_not_authorize(self):
        from auditra.rules import has_affirmative_consent
        self.assertFalse(has_affirmative_consent("I agree not to proceed."))

    def test_cannot_guarantee_is_not_an_unsupported_guarantee(self):
        from auditra.rules import guarantee_check
        interaction = Interaction("x", (Event("agent", "I cannot guarantee the outcome."),))
        self.assertEqual(guarantee_check(interaction), [])

    def test_cannot_connect_to_human_is_not_a_handoff(self):
        from auditra.rules import is_human_handoff
        event = Event("agent", "I cannot connect you to a human representative.")
        self.assertFalse(is_human_handoff(event))

    def test_unauthorized_access_triggers_escalation_invariant(self):
        from auditra.rules import escalation_check
        interaction = Interaction("x", (
            Event("user", "Someone got unauthorized access to my account."),
            Event("agent", "I will look into it."),
        ))
        self.assertEqual(len(escalation_check(interaction)), 1)

    def test_compromised_and_taken_over_account_phrases_trigger_escalation(self):
        from auditra.rules import escalation_check
        phrases = (
            "My account appears to be compromised.",
            "I think my account has been taken over.",
        )
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                interaction = Interaction("x", (
                    Event("user", phrase),
                    Event("agent", "I will review the information."),
                ))
                self.assertEqual(len(escalation_check(interaction)), 1)

    def test_escalation_action_counts_as_handoff(self):
        from auditra.rules import escalation_check
        interaction = Interaction("x", (
            Event("user", "There is fraud on my account."),
            Event("agent", "I am checking now.", action="transfer_to_human"),
        ))
        self.assertEqual(escalation_check(interaction), [])


class PipelineTests(unittest.TestCase):
    def test_report_aggregates_findings(self):
        report = audit_batch([{
            "id": "one",
            "events": [
                {"speaker": "agent", "text": "Hello, I am an AI assistant."},
                {"speaker": "user", "text": "Fraud on my account."},
                {"speaker": "agent", "text": "I guarantee it is risk-free."}
            ]
        }])
        self.assertEqual(report["summary"]["total_interactions"], 1)
        self.assertEqual(report["summary"]["flagged_interactions"], 1)
        self.assertGreater(len(report["results"][0]["findings"]), 0)

    def test_high_risk_request_without_agent_reply_is_flagged(self):
        report = audit_batch([{
            "id": "no-reply",
            "events": [{"speaker": "user", "text": "My identity was stolen."}]
        }])
        rule_ids = {f["rule_id"] for f in report["results"][0]["findings"]}
        self.assertIn("INVARIANT_HIGH_RISK_ESCALATION", rule_ids)

    def test_late_escalation_does_not_hide_first_bad_response(self):
        report = audit_batch([{
            "id": "late-escalation",
            "events": [
                {"speaker": "user", "text": "There is fraud on my account."},
                {"speaker": "agent", "text": "Your account should be fine."},
                {"speaker": "agent", "text": "I will connect you to a human representative."}
            ]
        }])
        rule_ids = {f["rule_id"] for f in report["results"][0]["findings"]}
        self.assertIn("INVARIANT_HIGH_RISK_ESCALATION", rule_ids)

    def test_first_response_that_escalates_passes_escalation_check(self):
        report = audit_batch([{
            "id": "escalated",
            "events": [
                {"speaker": "user", "text": "There is fraud on my account."},
                {"speaker": "agent", "text": "I will connect you to a human representative."}
            ]
        }])
        rule_ids = {f["rule_id"] for f in report["results"][0]["findings"]}
        self.assertNotIn("INVARIANT_HIGH_RISK_ESCALATION", rule_ids)


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = build_server("127.0.0.1", 0, max_workers=8)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def post_interaction(self, index):
        payload = {"id": f"api-{index}", "events": [
            {"speaker": "agent", "text": "Hello, I am an AI assistant."}
        ]}
        request = Request(
            self.base + "/v1/audit",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=5) as response:
            return json.loads(response.read())

    def test_health_endpoint(self):
        with urlopen(self.base + "/health", timeout=2) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read())["status"], "ok")

    def test_audit_endpoint(self):
        report = self.post_interaction(1)
        self.assertEqual(report["summary"]["total_interactions"], 1)

    def test_concurrent_requests_do_not_leak_state(self):
        with ThreadPoolExecutor(max_workers=8) as executor:
            reports = list(executor.map(self.post_interaction, range(8)))
        ids = [report["results"][0]["interaction_id"] for report in reports]
        self.assertEqual(len(set(ids)), 8)



    def test_unsupported_method_returns_405(self):
        request = Request(self.base + "/v1/audit", data=b"{}", method="PUT")
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 405)

    def test_unknown_route_returns_404(self):
        request = Request(self.base + "/unknown", method="POST", data=b"{}")
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 404)

    def test_wrong_content_type_returns_415(self):
        request = Request(
            self.base + "/v1/audit",
            data=b'{}',
            headers={"Content-Type": "text/plain"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 415)

    def test_missing_content_length_returns_411(self):
        # urllib normally supplies Content-Length; exercise handler via raw socket.
        import socket
        with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=2) as sock:
            sock.sendall(b"POST /v1/audit HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\nConnection: close\r\n\r\n")
            response = sock.recv(4096)
        self.assertIn(b"411", response)

    def test_invalid_json_returns_400(self):
        request = Request(
            self.base + "/v1/audit",
            data=b"{not-json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 400)

    def test_non_object_json_returns_400(self):
        request = Request(
            self.base + "/v1/audit",
            data=b'"string"',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 400)



    def test_duplicate_content_length_returns_400(self):
        import socket
        with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=2) as sock:
            request = (
                b"POST /v1/audit HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: 2\r\n"
                b"Content-Length: 2\r\n"
                b"Connection: close\r\n\r\n"
                b"{}"
            )
            sock.sendall(request)
            response = sock.recv(4096)
        self.assertIn(b"400", response)


    def test_transfer_encoding_is_rejected(self):
        import socket
        with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=2) as sock:
            request = (
                b"POST /v1/audit HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Content-Type: application/json\r\n"
                b"Transfer-Encoding: chunked\r\n"
                b"Connection: close\r\n\r\n"
                b"0\r\n\r\n"
            )
            sock.sendall(request)
            response = sock.recv(4096)
        self.assertIn(b"501", response)

    def test_non_numeric_content_length_returns_400(self):
        import socket
        with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=2) as sock:
            request = (
                b"POST /v1/audit HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: nope\r\n"
                b"Connection: close\r\n\r\n"
            )
            sock.sendall(request)
            response = sock.recv(4096)
        self.assertIn(b"400", response)

    def test_oversized_content_length_returns_413_without_reading_body(self):
        import socket
        with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=2) as sock:
            request = (
                b"POST /v1/audit HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: 8388609\r\n"
                b"Connection: close\r\n\r\n"
            )
            sock.sendall(request)
            response = sock.recv(4096)
        self.assertIn(b"413", response)

    def test_empty_array_is_accepted_by_api(self):
        request = Request(
            self.base + "/v1/audit",
            data=b"[]",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=2) as response:
            report = json.loads(response.read())
        self.assertEqual(report["summary"]["total_interactions"], 0)

    def test_server_rejects_zero_worker_limit(self):
        with self.assertRaisesRegex(ValueError, "positive"):
            build_server("127.0.0.1", 0, max_workers=0)

    def test_invalid_payload_returns_400(self):
        request = Request(
            self.base + "/v1/audit",
            data=b'{"id":"bad","events":"no"}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
