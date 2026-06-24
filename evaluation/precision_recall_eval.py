"""Evaluate saved extraction JSON against manual ground truth.

This script does not call the LLM. It compares existing files in
evaluation/results with manually prepared ground truth and reports
precision, recall, and F1 for each extraction category.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = PROJECT_ROOT / "evaluation"
RESULTS_DIR = EVAL_DIR / "results"
GROUND_TRUTH_PATH = EVAL_DIR / "ground_truth.json"

CATEGORIES = ("decisions", "owners", "deadlines", "risks")
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "before", "by", "for",
    "from", "in", "into", "is", "it", "of", "on", "or", "our", "the",
    "their", "this", "to", "with", "will", "within"
}


def normalize(text: object) -> set[str]:
    """Return normalized content words for simple fuzzy matching."""
    value = "" if text is None else str(text).lower()
    tokens = re.findall(r"[a-z0-9]+", value)
    return {token for token in tokens if token not in STOPWORDS}


def overlap_score(expected: str, extracted: str) -> float:
    """Score how much an extracted item covers an expected item."""
    expected_tokens = normalize(expected)
    extracted_tokens = normalize(extracted)
    if not expected_tokens or not extracted_tokens:
        return 0.0
    return len(expected_tokens & extracted_tokens) / len(expected_tokens)


def match_count(expected_items: list[str], extracted_items: list[str]) -> int:
    """Greedily match expected and extracted items by token overlap."""
    matched_extracted: set[int] = set()
    correct = 0

    for expected in expected_items:
        best_index = None
        best_score = 0.0
        for index, extracted in enumerate(extracted_items):
            if index in matched_extracted:
                continue
            score = overlap_score(expected, extracted)
            if score > best_score:
                best_score = score
                best_index = index

        if best_index is not None and best_score >= 0.5:
            matched_extracted.add(best_index)
            correct += 1

    return correct


def extract_items(result: dict, category: str) -> list[str]:
    """Flatten saved extraction results into comparable text items."""
    if category == "decisions":
        return [
            item.get("decision", "")
            for item in result.get("decisions", {}).get("decisions", [])
        ]

    if category == "owners":
        return [
            " ".join([
                item.get("name", ""),
                item.get("role", ""),
                item.get("task", ""),
            ])
            for item in result.get("owners", {}).get("owners", [])
        ]

    if category == "deadlines":
        flattened = []
        for item in result.get("deadlines", {}).get("deadlines", []):
            flattened.append(" ".join([
                item.get("task") or "",
                item.get("owner") or "",
                item.get("date") or "",
                item.get("implicit_signal") or "",
                item.get("blocks") or "",
                item.get("depends_on") or "",
            ]))
        return flattened

    if category == "risks":
        flattened = []
        for item in result.get("risks", {}).get("risks", []):
            affected = " ".join(item.get("affected_tasks", []))
            flattened.append(" ".join([
                item.get("risk", ""),
                item.get("inferred_from", ""),
                item.get("consequence", ""),
                affected,
            ]))
        return flattened

    raise ValueError(f"Unsupported category: {category}")


def calculate_metrics(expected: list[str], extracted: list[str]) -> dict:
    """Calculate precision, recall, and F1."""
    correct = match_count(expected, extracted)
    precision = correct / len(extracted) if extracted else 0.0
    recall = correct / len(expected) if expected else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )
    return {
        "expected": len(expected),
        "extracted": len(extracted),
        "correct": correct,
        "precision": round(precision, 3),
        "recall": round(recall, 3),
        "f1": round(f1, 3),
    }


def evaluate() -> list[dict]:
    """Evaluate all documents listed in the ground truth file."""
    ground_truth = json.loads(GROUND_TRUTH_PATH.read_text(encoding="utf-8"))
    rows = []

    for doc_name, expected_by_category in ground_truth.items():
        result_path = RESULTS_DIR / f"{doc_name}_result.json"
        result = json.loads(result_path.read_text(encoding="utf-8"))

        for category in CATEGORIES:
            expected = expected_by_category.get(category, [])
            extracted = extract_items(result, category)
            metrics = calculate_metrics(expected, extracted)
            rows.append({
                "document": doc_name,
                "category": category,
                **metrics,
            })

    return rows


def write_outputs(rows: list[dict]) -> None:
    """Write CSV and Markdown summaries."""
    csv_path = RESULTS_DIR / "precision_recall_results.csv"
    md_path = RESULTS_DIR / "precision_recall_results.md"
    fieldnames = [
        "document", "category", "expected", "extracted", "correct",
        "precision", "recall", "f1"
    ]

    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    lines = [
        "# Precision, Recall, and F1 Evaluation",
        "",
        "This evaluation compares manually prepared ground truth with "
        "the saved extraction JSON files. It does not rerun the LLM.",
        "",
        "| Document | Category | Expected | Extracted | Correct | Precision | Recall | F1 |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            "| {document} | {category} | {expected} | {extracted} | "
            "{correct} | {precision:.3f} | {recall:.3f} | {f1:.3f} |".format(
                **row
            )
        )

    macro = {}
    for category in CATEGORIES:
        category_rows = [row for row in rows if row["category"] == category]
        macro[category] = {
            key: round(
                sum(row[key] for row in category_rows) / len(category_rows),
                3,
            )
            for key in ("precision", "recall", "f1")
        }

    lines.extend([
        "",
        "## Macro Average By Category",
        "",
        "| Category | Precision | Recall | F1 |",
        "|---|---:|---:|---:|",
    ])
    for category, metrics in macro.items():
        lines.append(
            f"| {category} | {metrics['precision']:.3f} | "
            f"{metrics['recall']:.3f} | {metrics['f1']:.3f} |"
        )

    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {csv_path}")
    print(f"Wrote {md_path}")


def main() -> None:
    """Run precision/recall evaluation."""
    rows = evaluate()
    write_outputs(rows)


if __name__ == "__main__":
    main()
