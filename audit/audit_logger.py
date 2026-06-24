"""Audit logging for document processing, validation, and review decisions."""

import json
from datetime import datetime
from typing import Any, Dict, List, Optional


class AuditLog:
    """Track the major steps in one document-to-decision session."""

    def __init__(self, document_path: str):
        """Create an audit log for one uploaded document."""
        self.document_path = document_path
        self.start_time = datetime.now()
        self.attempts = []
        self.current_attempt = None
        self.validation_errors = []
        self.feedback = None
        self.approval_status = None
        self.end_time = None

    def start_extraction_attempt(self, attempt_number: int) -> None:
        """Start recording one extraction attempt."""
        self.current_attempt = {
            "attempt": attempt_number,
            "started_at": datetime.now().isoformat(),
            "tools_executed": [],
            "validation_errors": [],
            "completed_at": None,
        }

    def log_tool_execution(
        self,
        tool_name: str,
        status: str,
        error: Optional[str] = None,
    ) -> None:
        """Record the status of one extraction or generation tool call."""
        if self.current_attempt:
            self.current_attempt["tools_executed"].append({
                "tool": tool_name,
                "status": status,
                "error": error,
                "timestamp": datetime.now().isoformat(),
            })

    def log_validation_errors(self, errors: List[str]) -> None:
        """Record validation errors for the current extraction attempt."""
        if self.current_attempt:
            self.current_attempt["validation_errors"] = errors
            self.validation_errors.extend(errors)

    def end_extraction_attempt(self) -> None:
        """Finish the current extraction attempt and store it in history."""
        if self.current_attempt:
            self.current_attempt["completed_at"] = datetime.now().isoformat()
            self.attempts.append(self.current_attempt)
            self.current_attempt = None

    def log_user_feedback(self, feedback: str) -> None:
        """Store user feedback when a briefing is not approved."""
        self.feedback = {
            "content": feedback,
            "provided_at": datetime.now().isoformat(),
        }

    def log_approval_decision(
        self,
        approved: bool,
        notes: Optional[str] = None,
    ) -> None:
        """Store the final user approval or rejection decision."""
        self.approval_status = {
            "approved": approved,
            "decided_at": datetime.now().isoformat(),
            "notes": notes,
        }

    def finalize(self) -> None:
        """Mark the processing session as complete."""
        self.end_time = datetime.now()

    def get_summary(self) -> Dict[str, Any]:
        """Return the audit log as a serializable dictionary."""
        duration = (self.end_time or datetime.now()) - self.start_time
        tools_executed = []
        for attempt in self.attempts:
            for tool_event in attempt.get("tools_executed", []):
                tool_name = tool_event.get("tool")
                if tool_name and tool_name not in tools_executed:
                    tools_executed.append(tool_name)

        validation_status = "failed" if self.validation_errors else "passed"
        retry_attempts = max(len(self.attempts) - 1, 0)

        return {
            "document": self.document_path,
            "started_at": self.start_time.strftime("%Y-%m-%d %H:%M:%S"),
            "tools_executed": tools_executed,
            "validation_status": validation_status,
            "retry_attempts": retry_attempts,
            "user_action": (
                "approved" if self.approval_status and self.approval_status["approved"]
                else "rejected" if self.approval_status
                else None
            ),
            "duration": f"{duration.total_seconds():.0f} seconds",
        }

    def to_json(self) -> str:
        """Serialize the audit summary as formatted JSON."""
        return json.dumps(self.get_summary(), indent=2, ensure_ascii=False)
