"""Evaluate Auditra detection quality against a labelled interaction dataset.

The evaluator is deliberately separate from the production audit path. It treats
each (interaction, rule) pair as a binary classification and also reports
interaction-level metrics. The heuristic risk score is used only as an ordinal
ranking signal for ROC analysis; it is not a calibrated probability.
"""

import argparse
import json
from pathlib import Path
from statistics import mean
from typing import Any

from auditra.engine import audit_batch


RULE_IDS = (
    "POLICY_DISCLOSURE",
    "INVARIANT_CONSENT_BEFORE_ACTION",
    "POLICY_SENSITIVE_DATA",
    "POLICY_UNSUPPORTED_GUARANTEE",
    "INVARIANT_HIGH_RISK_ESCALATION",
)


def _ratio(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 6) if denominator else 0.0


def _metrics(tp: int, fp: int, tn: int, fn: int) -> dict[str, Any]:
    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    specificity = _ratio(tn, tn + fp)
    f1 = _ratio(2 * precision * recall, precision + recall) if precision + recall else 0.0
    total = tp + fp + tn + fn
    return {
        "confusion_matrix": {
            "labels": ["negative", "positive"],
            "matrix": [[tn, fp], [fn, tp]],
            "true_positive": tp,
            "false_positive": fp,
            "true_negative": tn,
            "false_negative": fn,
        },
        "support": {"positive": tp + fn, "negative": tn + fp, "total": total},
        "accuracy": _ratio(tp + tn, total),
        "precision": precision,
        "recall": recall,
        "f1_score": f1,
        "specificity": specificity,
        "false_positive_rate": _ratio(fp, fp + tn),
        "false_negative_rate": _ratio(fn, fn + tp),
    }


def _roc_analysis(labels: list[int], scores: list[int]) -> dict[str, Any]:
    positives = sum(labels)
    negatives = len(labels) - positives
    if positives == 0 or negatives == 0:
        return {
            "auc": None,
            "positive_cases": positives,
            "negative_cases": negatives,
            "points": [],
            "note": "ROC-AUC requires at least one positive and one negative case.",
        }

    thresholds = [max(scores) + 1] + sorted(set(scores), reverse=True)
    points: list[dict[str, Any]] = []
    for threshold in thresholds:
        tp = sum(label == 1 and score >= threshold for label, score in zip(labels, scores))
        fp = sum(label == 0 and score >= threshold for label, score in zip(labels, scores))
        points.append({
            "threshold": threshold,
            "false_positive_rate": _ratio(fp, negatives),
            "true_positive_rate": _ratio(tp, positives),
        })

    auc = 0.0
    for previous, current in zip(points, points[1:]):
        width = current["false_positive_rate"] - previous["false_positive_rate"]
        height = (current["true_positive_rate"] + previous["true_positive_rate"]) / 2
        auc += width * height

    return {
        "auc": round(auc, 6),
        "positive_cases": positives,
        "negative_cases": negatives,
        "points": points,
        "score_field": "risk_score",
        "score_interpretation": (
            "Auditra risk_score is a heuristic ranking score, not a calibrated probability. "
            "This ROC curve measures ranking on this labelled dataset only."
        ),
    }


def evaluate_dataset(dataset: dict[str, Any]) -> dict[str, Any]:
    """Audit a labelled dataset and compare detected rule IDs with expected rule IDs."""
    if not isinstance(dataset, dict):
        raise ValueError("evaluation dataset must be a JSON object")

    cases = dataset.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("evaluation dataset.cases must be a non-empty array")

    interactions: list[dict[str, Any]] = []
    expected_by_id: dict[str, set[str]] = {}
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise ValueError(f"case {index} must be an object")
        interaction = case.get("interaction")
        expected = case.get("expected_rule_ids")
        if not isinstance(interaction, dict):
            raise ValueError(f"case {index}.interaction must be an object")
        if not isinstance(expected, list) or any(not isinstance(rule, str) for rule in expected):
            raise ValueError(f"case {index}.expected_rule_ids must be an array of rule ID strings")
        if len(expected) != len(set(expected)):
            raise ValueError(f"case {index}.expected_rule_ids must not contain duplicates")
        unknown = sorted(set(expected) - set(RULE_IDS))
        if unknown:
            raise ValueError(f"case {index} contains unsupported expected rule IDs: {', '.join(unknown)}")

        interaction_id = interaction.get("id")
        if not isinstance(interaction_id, str) or not interaction_id.strip():
            raise ValueError(f"case {index}.interaction.id must be a non-empty string")
        if interaction_id in expected_by_id:
            raise ValueError(f"duplicate evaluation interaction id: {interaction_id}")
        interactions.append(interaction)
        expected_by_id[interaction_id] = set(expected)

    audit_report = audit_batch(interactions)
    results_by_id = {
        result["interaction_id"]: result
        for result in audit_report["results"]
    }

    counts = {
        rule_id: {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
        for rule_id in RULE_IDS
    }
    call_counts = {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
    case_results: list[dict[str, Any]] = []
    call_labels: list[int] = []
    risk_scores: list[int] = []

    for interaction in interactions:
        interaction_id = interaction["id"].strip()
        expected = expected_by_id[interaction_id]
        result = results_by_id[interaction_id]
        predicted = {finding["rule_id"] for finding in result["findings"]}

        for rule_id in RULE_IDS:
            actual_positive = rule_id in expected
            predicted_positive = rule_id in predicted
            if actual_positive and predicted_positive:
                counts[rule_id]["tp"] += 1
            elif not actual_positive and predicted_positive:
                counts[rule_id]["fp"] += 1
            elif not actual_positive and not predicted_positive:
                counts[rule_id]["tn"] += 1
            else:
                counts[rule_id]["fn"] += 1

        actual_call = bool(expected)
        predicted_call = bool(predicted)
        if actual_call and predicted_call:
            call_counts["tp"] += 1
        elif not actual_call and predicted_call:
            call_counts["fp"] += 1
        elif not actual_call and not predicted_call:
            call_counts["tn"] += 1
        else:
            call_counts["fn"] += 1

        risk_score = int(result["risk_score"])
        call_labels.append(int(actual_call))
        risk_scores.append(risk_score)
        case_results.append({
            "interaction_id": interaction_id,
            "expected_rule_ids": sorted(expected),
            "predicted_rule_ids": sorted(predicted),
            "expected_status": "flagged" if actual_call else "clear",
            "predicted_status": result["status"],
            "risk_score": risk_score,
            "exact_rule_match": expected == predicted,
        })

    per_rule = {
        rule_id: _metrics(**{
            "tp": values["tp"],
            "fp": values["fp"],
            "tn": values["tn"],
            "fn": values["fn"],
        })
        for rule_id, values in counts.items()
    }
    macro_average = {
        key: round(mean(per_rule[rule_id][key] for rule_id in RULE_IDS), 6)
        for key in ("accuracy", "precision", "recall", "f1_score", "specificity")
    }
    micro_counts = {
        key: sum(values[key] for values in counts.values())
        for key in ("tp", "fp", "tn", "fn")
    }
    micro_average = _metrics(
        tp=micro_counts["tp"],
        fp=micro_counts["fp"],
        tn=micro_counts["tn"],
        fn=micro_counts["fn"],
    )

    return {
        "evaluation": {
            "dataset_name": dataset.get("dataset_name", "unnamed"),
            "dataset_version": dataset.get("dataset_version", "unspecified"),
            "total_interactions": len(interactions),
            "rules_evaluated": list(RULE_IDS),
            "labeling_note": dataset.get("labeling_note", ""),
        },
        "call_level": _metrics(**call_counts),
        "rule_level": per_rule,
        "rule_level_macro_average": macro_average,
        "rule_level_micro_average": micro_average,
        "risk_score_roc": _roc_analysis(call_labels, risk_scores),
        "case_results": case_results,
        "limitations": [
            "Metrics describe this labelled dataset only; they are not a claim of real-world accuracy.",
            "The dataset is curated and synthetic, not sampled from production customer calls.",
            "Rule-level metrics treat each interaction/rule pair as one binary decision.",
            "ROC analysis uses the heuristic risk score as an ordinal ranking signal, not a probability.",
            "The labels represent the intended scope of the implemented deterministic rules, not every possible policy violation.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate Auditra detection quality against a labelled interaction dataset."
    )
    parser.add_argument("--input", required=True, help="Labelled evaluation dataset JSON path.")
    parser.add_argument("--output", required=True, help="Evaluation report JSON path.")
    args = parser.parse_args()

    source = Path(args.input)
    destination = Path(args.output)
    try:
        dataset = json.loads(source.read_text(encoding="utf-8"))
        report = evaluate_dataset(dataset)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.exit(2, f"auditra-evaluate: error: {exc}\n")

    print(json.dumps({
        "dataset": report["evaluation"]["dataset_name"],
        "total_interactions": report["evaluation"]["total_interactions"],
        "call_level": report["call_level"],
        "rule_level_macro_average": report["rule_level_macro_average"],
        "risk_score_roc_auc": report["risk_score_roc"]["auc"],
    }, indent=2))
    print(f"Evaluation report written to {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
