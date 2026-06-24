"""Command-line entry point for the Document-to-Decision Assistant.

The Flask app is the main demo interface, but this CLI remains useful for quick
terminal testing with local sample documents.
"""

import os

from agent.agent import run_agent
from audit.audit_logger import AuditLog
from loader.document_loader import load_document
from output.formatter import format_action_plan, save_output


def main():
    """Run the document-to-decision workflow from the terminal."""
    print("\n" + "=" * 70)
    print("   Document-to-Decision Assistant")
    print("   Converts documents into decisions, risks, and action plans")
    print("=" * 70)

    file_path = input("\nEnter document path (PDF, DOCX, EML, TXT): ").strip()

    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return

    audit_log = AuditLog(file_path)

    print("\nLoading document...")
    try:
        cleaned_text = load_document(file_path)
        print(f"Document loaded successfully ({len(cleaned_text)} characters)")
    except Exception as exc:
        print(f"Failed to load document: {exc}")
        audit_log.finalize()
        return

    print("\nProcessing with AI agent...")
    try:
        result = run_agent(cleaned_text, audit_log)
    except RuntimeError as exc:
        print(f"\nProcessing failed:\n{exc}")
        audit_log.finalize()
        return
    except Exception as exc:
        print(f"\nUnexpected error during processing: {exc}")
        audit_log.finalize()
        return

    print("\n" + "=" * 70)
    print("FINAL ACTION PLAN BRIEFING")
    print("=" * 70)

    formatted = format_action_plan(result)
    print(formatted)

    print("\n" + "=" * 70)

    approval = input("\nDo you approve this action plan? (yes/no): ")
    approval = approval.strip().lower()

    if approval in ["yes", "y"]:
        result["review"] = {
            "approved": True,
            "feedback": None,
        }
        print("\nAction plan approved!")

        formatted = format_action_plan(result)
        save_output(result, formatted, audit_log)

        audit_log.log_approval_decision(True)
        audit_log.finalize()

        print("\nAction plan finalized and saved successfully!")
        print("END")
        return

    print("\nAction plan not approved.")
    feedback = input(
        "\nPlease provide specific feedback on what should be improved:\n> "
    ).strip()

    result["review"] = {
        "approved": False,
        "feedback": feedback if feedback else None,
    }

    if feedback:
        print(f"\nFeedback recorded: {feedback}")
        audit_log.log_user_feedback(feedback)

    reviewed_formatted = format_action_plan(result)
    save_anyway = input(
        "\nSave this plan with feedback anyway? (yes/no): "
    ).strip().lower()

    if save_anyway in ["yes", "y"]:
        save_output(result, reviewed_formatted, audit_log)
        print("\nPlan saved with user feedback.")
        audit_log.log_approval_decision(False, "Saved with feedback")
    else:
        print("\nPlan discarded.")
        audit_log.log_approval_decision(False, "Rejected and discarded")

    audit_log.finalize()
    print("END")


if __name__ == "__main__":
    main()
