"""Run a small reproducible evaluation for the project.

This script runs selected sample documents through the existing pipeline and
saves outputs that can be included as evidence in the report.
"""

import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = PROJECT_ROOT / "evaluation" / "results"

DEFAULT_DOCUMENTS = [
    PROJECT_ROOT / "sample_docs" / "memo.txt",
    PROJECT_ROOT / "sample_docs" / "notes.txt",
    PROJECT_ROOT / "sample_docs" / "transcript.txt",
    PROJECT_ROOT / "sample_docs" / "sample_memo.txt",
    PROJECT_ROOT / "sample_docs" / "sample_email.txt",
    PROJECT_ROOT / "sample_docs" / "vendor_followup.eml",
]


def load_pipeline():
    """Import project modules after paths are resolved."""
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))

    from agent.agent import run_agent
    from loader.document_loader import load_document

    return load_document, run_agent


def safe_name(path: Path) -> str:
    """Return a filesystem-safe result name for a source document."""
    return path.stem.replace(" ", "_").lower()


def evaluate_document(path: Path, load_document, run_agent) -> dict:
    """Run one document through the pipeline and persist result evidence."""
    started = time.perf_counter()
    cleaned_text = load_document(str(path))
    result = run_agent(cleaned_text)
    elapsed = time.perf_counter() - started

    name = safe_name(path)
    json_path = RESULTS_DIR / f"{name}_result.json"
    txt_path = RESULTS_DIR / f"{name}_briefing.txt"

    json_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    txt_path.write_text(result.get("action_plan", ""), encoding="utf-8")

    return {
        "document": path.name,
        "file_type": path.suffix.lower().lstrip("."),
        "characters": len(cleaned_text),
        "processing_seconds": round(elapsed, 2),
        "status": result.get("status", "unknown"),
        "extraction_attempts": result.get("extraction_attempts", ""),
        "json_result": str(json_path.relative_to(PROJECT_ROOT)),
        "briefing": str(txt_path.relative_to(PROJECT_ROOT)),
    }


def write_csv(rows: list[dict]) -> None:
    """Write timing and processing evidence as CSV."""
    csv_path = RESULTS_DIR / "evaluation_timings.csv"
    fieldnames = [
        "document",
        "file_type",
        "characters",
        "processing_seconds",
        "status",
        "extraction_attempts",
        "json_result",
        "briefing",
    ]

    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(rows: list[dict]) -> None:
    """Write a report-friendly Markdown evaluation summary."""
    md_path = RESULTS_DIR / "evaluation_summary.md"
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        "# Evaluation Summary",
        "",
        f"Generated at: {generated_at}",
        "",
        "This evaluation ran the existing Document-to-Decision Assistant "
        "pipeline on selected sample documents and saved the generated "
        "briefings and JSON outputs as evidence.",
        "",
        "## Processing Evidence",
        "",
        "| Document | Type | Characters | Time (s) | Status | Attempts |",
        "|---|---:|---:|---:|---|---:|",
    ]

    for row in rows:
        lines.append(
            "| {document} | {file_type} | {characters} | "
            "{processing_seconds} | {status} | {extraction_attempts} |".format(
                **row
            )
        )

    lines.extend([
        "",
        "## Manual Human Scoring Template",
        "",
        "Use this table after reviewing each generated briefing.",
        "",
        "| Document | Decision | Owners | Deadlines | Risks | Missing Info | Action Plan | Total / 18 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])

    for row in rows:
        lines.append(
            f"| {row['document']} |  |  |  |  |  |  |  |"
        )

    lines.extend([
        "",
        "Scoring scale:",
        "",
        "- 3 = correct and complete",
        "- 2 = partially correct",
        "- 1 = incorrect, missing, or hallucinated",
        "",
        "## Precision And Recall Template",
        "",
        "Use this for 2-3 selected documents by manually listing expected "
        "owners/deadlines and comparing them with the system output.",
        "",
        "| Document | Field | Expected | Extracted | Correct | Precision | Recall |",
        "|---|---|---:|---:|---:|---:|---:|",
        "| example.txt | Owners | 5 | 5 | 4 | 4/5 = 0.80 | 4/5 = 0.80 |",
    ])

    md_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    """Run evaluation and save evidence files."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    load_document, run_agent = load_pipeline()

    if len(sys.argv) > 1:
        documents = [PROJECT_ROOT / arg for arg in sys.argv[1:]]
    else:
        documents = DEFAULT_DOCUMENTS

    rows = []
    for document in documents:
        if not document.exists():
            print(f"Skipping missing file: {document}")
            continue

        print(f"Evaluating: {document.name}")
        try:
            rows.append(evaluate_document(document, load_document, run_agent))
        except Exception as exc:
            rows.append({
                "document": document.name,
                "file_type": document.suffix.lower().lstrip("."),
                "characters": "",
                "processing_seconds": "",
                "status": f"failed: {exc}",
                "extraction_attempts": "",
                "json_result": "",
                "briefing": "",
            })

    write_csv(rows)
    write_markdown(rows)

    print("\nEvaluation files written to:")
    print(RESULTS_DIR)


if __name__ == "__main__":
    main()
