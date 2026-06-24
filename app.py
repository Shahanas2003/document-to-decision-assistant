"""Flask web application for the Document-to-Decision Assistant.

This file owns the browser-facing workflow: upload a document, run the
extraction agent, show the generated briefing, refine or approve it, and export
it as a DOCX file.
"""

import io
import os
import uuid
from datetime import datetime

from docx import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from agent.agent import run_agent
from audit.audit_logger import AuditLog
from database.storage import (
    create_document_record,
    init_database,
    save_audit_record,
    save_briefing_record,
    save_extraction_record,
    update_document_status,
)
from loader.document_loader import load_document
from output.formatter import format_action_plan, save_output

load_dotenv()

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = "uploads"
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
init_database()

ALLOWED_EXTENSIONS = {"pdf", "docx", "eml", "txt"}

# In-memory session store for the current demo app. A production system would
# normally use a database or server-side session storage instead.
sessions = {}


def allowed_file(filename: str) -> bool:
    """Return True when the uploaded filename has a supported extension."""
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


@app.route("/")
def index():
    """Render the upload and results page."""
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    """Handle document upload and run the complete extraction pipeline."""
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]

    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    if not allowed_file(file.filename):
        return jsonify({
            "error": "Unsupported file type. Please upload PDF, DOCX, EML, or TXT"
        }), 400

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    filename = f"{uuid.uuid4()}_{file.filename}"
    filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(filepath)
    file_type = file.filename.rsplit(".", 1)[1].lower()
    document_id = create_document_record(file.filename, filename, file_type)

    try:
        update_document_status(document_id, "processing")
        cleaned_text = load_document(filepath)
        audit_log = AuditLog(document_path=filepath)
        result = run_agent(cleaned_text, audit_log=audit_log)
        formatted = format_action_plan(result)
        save_extraction_record(document_id, result)
        save_briefing_record(
            document_id,
            result.get("action_plan", ""),
            is_refined=False,
        )
        update_document_status(document_id, "briefing_generated")

        session_id = str(uuid.uuid4())
        sessions[session_id] = {
            "result": result,
            "formatted": formatted,
            "audit_log": audit_log,
            "filepath": filepath,
            "document_id": document_id,
        }

        return jsonify({
            "session_id": session_id,
            "briefing": result.get("action_plan", ""),
            "status": result.get("status", "success"),
            "extraction_attempts": result.get("extraction_attempts", 1),
        })

    except Exception as exc:
        update_document_status(document_id, "failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/refine", methods=["POST"])
def refine():
    """Regenerate the briefing after the user provides extra context."""
    data = request.get_json()
    session_id = data.get("session_id")
    refinement = data.get("refinement", "")

    if session_id not in sessions:
        return jsonify({"error": "Session not found"}), 404

    session = sessions[session_id]
    filepath = session["filepath"]
    document_id = session["document_id"]

    # Keep refinement history so repeated refinements build on earlier feedback.
    if "refinements" not in session:
        session["refinements"] = []

    session["refinements"].append({
        "text": refinement,
        "timestamp": datetime.now().isoformat(),
    })

    try:
        update_document_status(document_id, "refining")
        cleaned_text = load_document(filepath)

        # Add user refinements as explicit user-provided context before rerunning.
        for item in session["refinements"]:
            cleaned_text += (
                "\n\nUSER PROVIDED REFINEMENT CONTEXT:\n"
                + item["text"]
                + "\nUse this refinement as additional user-provided context. "
                "If it adds a missing date, owner, or detail, integrate it into the plan. "
                "If it conflicts with the original document, mention the conflict only under "
                "MISSING INFORMATION, not in the summary."
            )

        audit_log = AuditLog(document_path=filepath)
        result = run_agent(cleaned_text, audit_log=audit_log)
        formatted = format_action_plan(result)
        save_extraction_record(document_id, result)
        save_briefing_record(
            document_id,
            result.get("action_plan", ""),
            is_refined=True,
        )
        update_document_status(document_id, "refined")

        sessions[session_id] = {
            "result": result,
            "formatted": formatted,
            "audit_log": audit_log,
            "filepath": filepath,
            "refinements": session["refinements"],
            "document_id": document_id,
        }

        return jsonify({
            "session_id": session_id,
            "briefing": result.get("action_plan", ""),
            "status": result.get("status", "success"),
        })

    except Exception as exc:
        update_document_status(document_id, "failed")
        return jsonify({"error": str(exc)}), 500


@app.route("/approve", methods=["POST"])
def approve():
    """Mark the generated briefing as approved and save final outputs."""
    data = request.get_json()
    session_id = data.get("session_id")

    if session_id not in sessions:
        return jsonify({"error": "Session not found"}), 404

    session = sessions[session_id]
    result = session["result"]
    audit_log = session["audit_log"]
    document_id = session["document_id"]

    result["review"] = {
        "approved": True,
        "feedback": None,
        "refinements": session.get("refinements", []),
    }

    formatted = format_action_plan(result)
    save_output(result, formatted, audit_log)
    save_audit_record(document_id, audit_log.to_json())
    update_document_status(document_id, "approved")
    del sessions[session_id]

    return jsonify({"message": "Approved and saved successfully"})


@app.route("/reject", methods=["POST"])
def reject():
    """Save a rejected briefing with feedback for audit/history purposes."""
    data = request.get_json()
    session_id = data.get("session_id")
    feedback = data.get("feedback", "No feedback provided")

    if session_id not in sessions:
        return jsonify({"error": "Session not found"}), 404

    session = sessions[session_id]
    result = session["result"]
    audit_log = session["audit_log"]
    document_id = session["document_id"]

    result["review"] = {"approved": False, "feedback": feedback}
    formatted = format_action_plan(result)
    save_output(result, formatted, audit_log)
    save_audit_record(document_id, audit_log.to_json())
    update_document_status(document_id, "rejected")
    del sessions[session_id]

    return jsonify({"message": "Feedback saved successfully"})


@app.route("/download", methods=["POST"])
def download():
    """Create a DOCX version of the current briefing and return it."""
    data = request.get_json()
    session_id = data.get("session_id")

    if session_id not in sessions:
        return jsonify({"error": "Session not found"}), 404

    session = sessions[session_id]
    briefing = session["result"].get("action_plan", "")

    doc = DocxDocument()
    title = doc.add_heading("Document-to-Decision Briefing", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    doc.add_paragraph("")

    # Map internal briefing headings to cleaner DOCX section headings.
    section_map = {
        "WHAT IS THIS ABOUT": "Summary",
        "WHAT WAS DECIDED": "Decision",
        "WHAT COULD GO WRONG": "Risk Assessment",
        "ACTION PLAN": "Action Plan",
        "START HERE": "Recommended Next Steps",
        "MISSING INFORMATION": "Missing Information",
    }

    lines = briefing.split("\n")
    current_section = None
    current_lines = []

    def flush_section(section, section_lines):
        """Write the currently collected briefing section into the DOCX."""
        if not section or not section_lines:
            return

        doc.add_heading(section, level=1)
        for line in section_lines:
            clean = line.strip()
            if clean:
                doc.add_paragraph(clean)
        doc.add_paragraph("")

    for line in lines:
        trimmed = line.strip()
        if not trimmed:
            continue

        matched = False
        for key, label in section_map.items():
            if key in trimmed.upper():
                flush_section(current_section, current_lines)
                current_section = label
                current_lines = []
                matched = True
                break

        if not matched and current_section:
            current_lines.append(trimmed)

    flush_section(current_section, current_lines)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)

    return app.response_class(
        buffer.getvalue(),
        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ),
        headers={"Content-Disposition": "attachment; filename=action_plan.docx"},
    )


if __name__ == "__main__":
    app.run(debug=True)
