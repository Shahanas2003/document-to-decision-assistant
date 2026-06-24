"""Formatting and persistence helpers for generated briefings."""

import json
import os
from datetime import datetime


def format_action_plan(result: dict) -> str:
    """Wrap the generated briefing with a simple console/text-file header."""
    briefing = str(result.get("action_plan", "")).strip()

    lines = []
    lines.append("=" * 80)
    lines.append("DOCUMENT-TO-DECISION BRIEFING")
    lines.append("=" * 80)
    lines.append("")
    lines.append(briefing)

    review = result.get("review")
    if review:
        lines.append("\n" + "-" * 60)
        lines.append("Review Status")
        lines.append("-" * 60)
        if review.get("approved"):
            lines.append("Status: Approved")
        else:
            feedback = review.get("feedback") or "No feedback provided"
            lines.append(f"Feedback: {feedback}")
            lines.append("Status: Not approved")

    lines.append("\n" + "=" * 80)
    return "\n".join(lines)


def save_output(result: dict, formatted: str, audit_log=None):
    """Save JSON, text briefing, and optional audit log to the outputs folder."""
    os.makedirs("outputs", exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    result_path = f"outputs/result_{timestamp}.json"
    plan_path = f"outputs/action_plan_{timestamp}.txt"

    with open(result_path, "w", encoding="utf-8") as file:
        json.dump(result, file, indent=2, ensure_ascii=False)

    with open(plan_path, "w", encoding="utf-8") as file:
        file.write(formatted)

    print("\nResults saved:")
    print(f"   - JSON Data   -> {result_path}")
    print(f"   - Action Plan -> {plan_path}")

    if audit_log:
        audit_path = f"outputs/audit_{timestamp}.json"
        with open(audit_path, "w", encoding="utf-8") as file:
            file.write(audit_log.to_json())
        print(f"   - Audit Log   -> {audit_path}")
