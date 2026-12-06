"""Tests for labelled detection-quality evaluation."""

import json
import unittest
from pathlib import Path

from auditra.evaluation import RULE_IDS, _metrics, _roc_analysis, evaluate_dataset


class EvaluationMetricTests(unittest.TestCase):
    def test_confusion_metrics_are_calculated_correctly(self):
        metrics = _metrics(tp=8, fp=2, tn=7, fn=3)
        self.assertEqual(metrics["confusion_matrix"]["matrix"], [[7, 2], [3, 8]])
        self.assertEqual(metrics["accuracy"], 0.75)
        self.assertEqual(metrics["precision"], 0.8)
        self.assertEqual(metrics["recall"], 0.727273)
        self.assertEqual(metrics["specificity"], 0.777778)
        self.assertEqual(metrics["f1_score"], 0.761905)

    def test_zero_denominators_are_safe(self):
        metrics = _metrics(tp=0, fp=0, tn=4, fn=0)
        self.assertEqual(metrics["precision"], 0.0)
        self.assertEqual(metrics["recall"], 0.0)
        self.assertEqual(metrics["f1_score"], 0.0)
        self.assertEqual(metrics["accuracy"], 1.0)

    def test_roc_auc_uses_scores_as_ranking_values(self):
        roc = _roc_analysis([0, 0, 1, 1], [0, 0, 30, 50])
        self.assertEqual(roc["auc"], 1.0)
        self.assertEqual(roc["points"][0]["false_positive_rate"], 0.0)
        self.assertEqual(roc["points"][-1]["true_positive_rate"], 1.0)
        self.assertIn("not a calibrated probability", roc["score_interpretation"])

    def test_roc_auc_returns_none_when_only_one_class_exists(self):
        roc = _roc_analysis([1, 1], [20, 50])
        self.assertIsNone(roc["auc"])
        self.assertEqual(roc["points"], [])


class EvaluationDatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dataset_path = Path(__file__).resolve().parents[1] / "examples" / "evaluation_dataset.json"
        cls.dataset = json.loads(dataset_path.read_text(encoding="utf-8"))

    def test_curated_dataset_evaluates_all_five_rules(self):
        report = evaluate_dataset(self.dataset)
        self.assertEqual(report["evaluation"]["total_interactions"], 100)
        self.assertEqual(report["evaluation"]["rules_evaluated"], list(RULE_IDS))
        self.assertEqual(report["call_level"]["accuracy"], 1.0)
        self.assertEqual(report["call_level"]["precision"], 1.0)
        self.assertEqual(report["call_level"]["recall"], 1.0)
        self.assertEqual(report["call_level"]["f1_score"], 1.0)
        self.assertEqual(report["risk_score_roc"]["auc"], 1.0)
        self.assertEqual(len(report["case_results"]), 100)

    def test_each_rule_has_ten_positive_and_ninety_negative_examples(self):
        report = evaluate_dataset(self.dataset)
        for rule_id in RULE_IDS:
            with self.subTest(rule_id=rule_id):
                confusion = report["rule_level"][rule_id]["confusion_matrix"]
                self.assertEqual(confusion["true_positive"], 10)
                self.assertEqual(confusion["false_negative"], 0)
                self.assertEqual(confusion["false_positive"], 0)
                self.assertEqual(confusion["true_negative"], 90)

    def test_report_does_not_copy_raw_transcript_text_or_sensitive_values(self):
        report = evaluate_dataset(self.dataset)
        serialized = json.dumps(report)
        self.assertNotIn("4111111111111111", serialized)
        self.assertNotIn("Your dispute is guaranteed", serialized)
        self.assertNotIn("scenario", serialized)

    def test_empty_dataset_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "non-empty array"):
            evaluate_dataset({"cases": []})

    def test_unsupported_expected_rule_is_rejected(self):
        data = {
            "cases": [{
                "interaction": {"id": "bad", "events": []},
                "expected_rule_ids": ["NOT_A_RULE"],
            }]
        }
        with self.assertRaisesRegex(ValueError, "unsupported expected rule"):
            evaluate_dataset(data)

    def test_duplicate_expected_rules_are_rejected(self):
        data = {
            "cases": [{
                "interaction": {"id": "bad", "events": []},
                "expected_rule_ids": ["POLICY_DISCLOSURE", "POLICY_DISCLOSURE"],
            }]
        }
        with self.assertRaisesRegex(ValueError, "must not contain duplicates"):
            evaluate_dataset(data)


if __name__ == "__main__":
    unittest.main()
