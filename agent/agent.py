"""Agent orchestration for the Document-to-Decision Assistant.

This module coordinates the AI extraction workflow. It asks a LangChain agent to
call the extraction tools, validates the structured JSON outputs, retries when
validation fails, and finally generates the user-facing action plan.
"""

import re

from pydantic import ValidationError
from langchain.agents import create_agent
from langchain_core.tools import tool

from agent.llm import get_llm
from agent.tools import (
    extract_deadlines_tool,
    extract_decisions_tool,
    extract_owners_tool,
    extract_risks_tool,
    generate_action_plan_tool,
)
from validator.schemas import (
    DeadlineOutput,
    DecisionOutput,
    OwnerOutput,
    RiskOutput,
)

MAX_RETRIES = 2
CHUNK_CHAR_LIMIT = 9000
CHUNK_MIN_CHAR_LIMIT = 12000


def should_chunk_document(cleaned_text: str) -> bool:
    """Use chunked extraction only when the document is large enough."""
    return len(cleaned_text) > CHUNK_MIN_CHAR_LIMIT


def split_text_into_chunks(cleaned_text: str, limit: int = CHUNK_CHAR_LIMIT) -> list[str]:
    """Split large documents by paragraphs while keeping related text together."""
    paragraphs = [
        paragraph.strip()
        for paragraph in re.split(r"\n\s*\n", cleaned_text)
        if paragraph.strip()
    ]

    if not paragraphs:
        return [cleaned_text]

    chunks = []
    current = []
    current_length = 0

    for paragraph in paragraphs:
        paragraph_length = len(paragraph)

        if current and current_length + paragraph_length + 2 > limit:
            chunks.append("\n\n".join(current))
            current = [paragraph]
            current_length = paragraph_length
        else:
            current.append(paragraph)
            current_length += paragraph_length + 2

    if current:
        chunks.append("\n\n".join(current))

    return chunks


def normalize_for_dedupe(value) -> str:
    """Create a stable text key used to remove duplicate extracted items."""
    return normalize_for_evidence_check(str(value))


def merge_unique_items(existing: list, new_items: list, key_fields: tuple[str, ...]):
    """Append new extraction items while avoiding obvious duplicates."""
    seen = {
        "|".join(normalize_for_dedupe(item.get(field, "")) for field in key_fields)
        for item in existing
    }

    for item in new_items:
        key = "|".join(
            normalize_for_dedupe(item.get(field, "")) for field in key_fields
        )
        if key and key not in seen:
            existing.append(item)
            seen.add(key)


def merge_chunk_outputs(chunk_results: list[dict]) -> tuple[dict, dict, dict, dict]:
    """Merge extraction JSON from multiple chunks into one document-level result."""
    decisions = {"decisions": [], "decisions_found": False}
    owners = {"owners": [], "owners_found": False}
    deadlines = {
        "deadlines": [],
        "implicit_urgency": [],
        "dates_found": False,
        "note": None,
    }
    risks = {"risks": [], "risks_found": False}
    notes = []

    for result in chunk_results:
        chunk_decisions = result["decisions"]
        chunk_owners = result["owners"]
        chunk_deadlines = result["deadlines"]
        chunk_risks = result["risks"]

        merge_unique_items(
            decisions["decisions"],
            chunk_decisions.get("decisions", []),
            ("decision",),
        )
        merge_unique_items(
            owners["owners"],
            chunk_owners.get("owners", []),
            ("name", "task"),
        )
        merge_unique_items(
            deadlines["deadlines"],
            chunk_deadlines.get("deadlines", []),
            ("task", "date", "implicit_signal"),
        )
        merge_unique_items(
            deadlines["implicit_urgency"],
            chunk_deadlines.get("implicit_urgency", []),
            ("task", "urgency_signal"),
        )
        merge_unique_items(
            risks["risks"],
            chunk_risks.get("risks", []),
            ("risk", "consequence"),
        )

        if chunk_deadlines.get("note"):
            notes.append(chunk_deadlines["note"])

    decisions["decisions_found"] = bool(decisions["decisions"])
    owners["owners_found"] = bool(owners["owners"])
    deadlines["dates_found"] = bool(
        deadlines["deadlines"] or deadlines["implicit_urgency"]
    )
    deadlines["note"] = " ".join(dict.fromkeys(notes)) if notes else None
    risks["risks_found"] = bool(risks["risks"])

    return decisions, owners, deadlines, risks


def build_evidence_context(decisions, owners, deadlines, risks) -> str:
    """Build a compact source context for final briefing on large documents."""
    evidence = []

    for decision in decisions.get("decisions", []):
        evidence.append(decision.get("source_quote"))

    for owner in owners.get("owners", []):
        evidence.append(owner.get("source_quote"))

    for deadline in deadlines.get("deadlines", []):
        evidence.append(deadline.get("source_quote"))

    for urgency in deadlines.get("implicit_urgency", []):
        evidence.append(urgency.get("source_quote"))

    for risk in risks.get("risks", []):
        evidence.append(risk.get("inferred_from"))

    unique_evidence = []
    seen = set()
    for item in evidence:
        normalized = normalize_for_evidence_check(item)
        if normalized and normalized not in seen:
            unique_evidence.append(item.strip())
            seen.add(normalized)

    return (
        "The original document was processed in chunks. The following source "
        "evidence was extracted from the document and should be used as the "
        "document context for the final briefing:\n\n"
        + "\n".join(f"- {item}" for item in unique_evidence)
    )


def run_langchain_extraction_agent(
    cleaned_text: str,
    retry_feedback: str,
    audit_log=None,
):
    """Run the LangChain agent that coordinates the four extraction tools."""
    extracted = {}

    @tool
    def extract_decisions() -> str:
        """Extract key decisions from the uploaded document."""
        if audit_log:
            audit_log.log_tool_execution("extract_decisions", "started")
        extracted["decisions"] = extract_decisions_tool(cleaned_text, retry_feedback)
        if audit_log:
            audit_log.log_tool_execution("extract_decisions", "completed")
        return "Decision extraction completed."

    @tool
    def extract_owners() -> str:
        """Extract owners, roles, teams, and responsibilities."""
        if audit_log:
            audit_log.log_tool_execution("extract_owners", "started")
        extracted["owners"] = extract_owners_tool(cleaned_text, retry_feedback)
        if audit_log:
            audit_log.log_tool_execution("extract_owners", "completed")
        return "Owner extraction completed."

    @tool
    def extract_deadlines() -> str:
        """Extract deadlines, urgency signals, dependencies, and blockers."""
        if audit_log:
            audit_log.log_tool_execution("extract_deadlines", "started")
        extracted["deadlines"] = extract_deadlines_tool(cleaned_text, retry_feedback)
        if audit_log:
            audit_log.log_tool_execution("extract_deadlines", "completed")
        return "Deadline extraction completed."

    @tool
    def extract_risks() -> str:
        """Extract document-grounded risks and consequences."""
        if audit_log:
            audit_log.log_tool_execution("extract_risks", "started")
        extracted["risks"] = extract_risks_tool(cleaned_text, retry_feedback)
        if audit_log:
            audit_log.log_tool_execution("extract_risks", "completed")
        return "Risk extraction completed."

    extraction_agent = create_agent(
        model=get_llm(),
        tools=[
            extract_decisions,
            extract_owners,
            extract_deadlines,
            extract_risks,
        ],
        system_prompt=(
            "You are the extraction coordinator for a document-to-decision "
            "system. Call each available extraction tool exactly once: "
            "extract_decisions, extract_owners, extract_deadlines, and "
            "extract_risks. Do not answer from memory. After all four tools "
            "have completed, respond only with 'Extraction completed'."
        ),
    )

    extraction_agent.invoke({
        "messages": [{
            "role": "user",
            "content": "Run the required extraction tools for the uploaded document.",
        }]
    })

    # The closure dictionary proves that the agent actually called every tool.
    missing = [
        key for key in ("decisions", "owners", "deadlines", "risks")
        if key not in extracted
    ]
    if missing:
        raise RuntimeError(
            "LangChain extraction agent did not call required tools: "
            + ", ".join(missing)
        )

    return (
        extracted["decisions"],
        extracted["owners"],
        extracted["deadlines"],
        extracted["risks"],
    )


def build_retry_feedback(errors):
    """Convert validation errors into guidance for the next extraction attempt."""
    return (
        "The previous extraction output failed validation. Fix only the "
        "missing or malformed schema fields or source evidence problems "
        "below and keep all content grounded in the document:\n"
        f"{'; '.join(errors)}"
    )


def parse_validation_error(exc: ValidationError) -> list:
    """Convert Pydantic validation details into readable messages."""
    errors = []
    for error in exc.errors():
        field = ".".join(str(item) for item in error["loc"])
        msg = error["msg"]
        errors.append(f"Field '{field}': {msg}")
    return errors


def normalize_for_evidence_check(text: str) -> str:
    """Normalize text so source quote checks survive line-break differences."""
    return re.sub(r"\s+", " ", text or "").strip().lower()


def evidence_exists_in_document(document_text: str, evidence: str) -> bool:
    """Return True when the claimed evidence is present in the source text."""
    normalized_document = normalize_for_evidence_check(document_text)
    normalized_evidence = normalize_for_evidence_check(evidence)

    if not normalized_evidence:
        return False

    return normalized_evidence in normalized_document


def verify_source_traceability(cleaned_text, decisions, owners, deadlines, risks):
    """Check whether extracted items cite evidence present in the document."""
    errors = []

    for index, decision in enumerate(decisions.get("decisions", []), start=1):
        if not evidence_exists_in_document(cleaned_text, decision.get("source_quote")):
            errors.append(f"Decision {index}: source_quote not found in document")

    for index, owner in enumerate(owners.get("owners", []), start=1):
        if not evidence_exists_in_document(cleaned_text, owner.get("source_quote")):
            errors.append(f"Owner {index}: source_quote not found in document")

    for index, deadline in enumerate(deadlines.get("deadlines", []), start=1):
        if not evidence_exists_in_document(cleaned_text, deadline.get("source_quote")):
            errors.append(f"Deadline {index}: source_quote not found in document")

    for index, urgency in enumerate(
        deadlines.get("implicit_urgency", []),
        start=1,
    ):
        if not evidence_exists_in_document(cleaned_text, urgency.get("source_quote")):
            errors.append(
                f"Implicit urgency {index}: source_quote not found in document"
            )

    for index, risk in enumerate(risks.get("risks", []), start=1):
        if not evidence_exists_in_document(cleaned_text, risk.get("inferred_from")):
            errors.append(f"Risk {index}: inferred_from evidence not found in document")

    return errors


def log_source_traceability_warnings(source_errors: list[str]) -> None:
    """Print source evidence warnings without stopping valid extractions."""
    if not source_errors:
        return

    print("Source traceability warnings:")
    for error in source_errors:
        print(f"   - {error}")


def validate_outputs(decisions, owners, deadlines, risks):
    """Validate all four extraction outputs against their Pydantic schemas."""
    detailed_errors = {}
    simple_errors = []

    try:
        validated = DecisionOutput(**decisions).model_dump()
        decisions.clear()
        decisions.update(validated)
    except ValidationError as exc:
        detailed_errors["Decisions"] = parse_validation_error(exc)
        simple_errors.append("Decisions: Invalid structure")

    try:
        validated = OwnerOutput(**owners).model_dump()
        owners.clear()
        owners.update(validated)
    except ValidationError as exc:
        detailed_errors["Owners"] = parse_validation_error(exc)
        simple_errors.append("Owners: Invalid structure")

    try:
        validated = DeadlineOutput(**deadlines).model_dump()
        deadlines.clear()
        deadlines.update(validated)
    except ValidationError as exc:
        detailed_errors["Deadlines"] = parse_validation_error(exc)
        simple_errors.append("Deadlines: Invalid structure")

    try:
        validated = RiskOutput(**risks).model_dump()
        risks.clear()
        risks.update(validated)
    except ValidationError as exc:
        detailed_errors["Risks"] = parse_validation_error(exc)
        simple_errors.append("Risks: Invalid structure")

    return simple_errors, detailed_errors


def run_direct_extraction_pipeline(
    cleaned_text: str,
    retry_feedback: str,
    audit_log=None,
):
    """Fallback path that calls tools directly if agent coordination fails."""
    if audit_log:
        audit_log.log_tool_execution("extract_decisions", "started")
    decisions = extract_decisions_tool(cleaned_text, retry_feedback)
    if audit_log:
        audit_log.log_tool_execution("extract_decisions", "completed")

    if audit_log:
        audit_log.log_tool_execution("extract_owners", "started")
    owners = extract_owners_tool(cleaned_text, retry_feedback)
    if audit_log:
        audit_log.log_tool_execution("extract_owners", "completed")

    if audit_log:
        audit_log.log_tool_execution("extract_deadlines", "started")
    deadlines = extract_deadlines_tool(cleaned_text, retry_feedback)
    if audit_log:
        audit_log.log_tool_execution("extract_deadlines", "completed")

    if audit_log:
        audit_log.log_tool_execution("extract_risks", "started")
    risks = extract_risks_tool(cleaned_text, retry_feedback)
    if audit_log:
        audit_log.log_tool_execution("extract_risks", "completed")

    return decisions, owners, deadlines, risks


def run_chunked_extraction(cleaned_text: str, audit_log=None) -> dict:
    """Extract from large documents chunk by chunk, then merge the results."""
    chunks = split_text_into_chunks(cleaned_text)
    chunk_results = []

    print(f"Large document detected. Processing {len(chunks)} chunks...")

    for chunk_index, chunk_text in enumerate(chunks, start=1):
        retry_feedback = ""
        print(f"\n--- Chunk {chunk_index}/{len(chunks)} ---")

        for attempt in range(1, MAX_RETRIES + 1):
            if audit_log:
                audit_log.start_extraction_attempt(
                    f"chunk_{chunk_index}_attempt_{attempt}"
                )

            decisions, owners, deadlines, risks = run_direct_extraction_pipeline(
                chunk_text,
                retry_feedback,
                audit_log=audit_log,
            )

            schema_errors, detailed_errors = validate_outputs(
                decisions,
                owners,
                deadlines,
                risks,
            )

            source_errors = []
            if not schema_errors:
                source_errors = verify_source_traceability(
                    chunk_text,
                    decisions,
                    owners,
                    deadlines,
                    risks,
                )

            if not schema_errors and not source_errors:
                if audit_log:
                    audit_log.end_extraction_attempt()

                chunk_results.append({
                    "decisions": decisions,
                    "owners": owners,
                    "deadlines": deadlines,
                    "risks": risks,
                })
                break

            # Source quote matching is useful, but long documents often cause the
            # model to cite a shortened phrase. After one corrective retry, keep
            # schema-valid data instead of failing the whole large document.
            if (
                not schema_errors
                and source_errors
                and attempt == MAX_RETRIES
            ):
                log_source_traceability_warnings(source_errors)
                if audit_log:
                    audit_log.log_validation_errors(source_errors)
                    audit_log.end_extraction_attempt()

                chunk_results.append({
                    "decisions": decisions,
                    "owners": owners,
                    "deadlines": deadlines,
                    "risks": risks,
                })
                break

            errors = schema_errors or source_errors
            if source_errors:
                detailed_errors["Source Traceability"] = source_errors

            if audit_log:
                audit_log.log_validation_errors(errors)
                audit_log.end_extraction_attempt()

            if attempt < MAX_RETRIES:
                retry_feedback = build_retry_feedback(errors)
            else:
                raise RuntimeError(
                    "Could not extract valid outputs from "
                    f"chunk {chunk_index} after {MAX_RETRIES} attempts: "
                    + "; ".join(errors)
                )

    decisions, owners, deadlines, risks = merge_chunk_outputs(chunk_results)

    if audit_log:
        audit_log.log_tool_execution("generate_action_plan", "started")

    evidence_context = build_evidence_context(decisions, owners, deadlines, risks)
    action_plan_markdown = generate_action_plan_tool(
        cleaned_text=evidence_context,
        decisions=decisions,
        owners=owners,
        deadlines=deadlines,
        risks=risks,
    )

    if audit_log:
        audit_log.log_tool_execution("generate_action_plan", "completed")

    return {
        "status": "success",
        "decisions": decisions,
        "owners": owners,
        "deadlines": deadlines,
        "risks": risks,
        "action_plan": action_plan_markdown,
        "extraction_attempts": len(chunks),
        "chunked": True,
        "chunks_processed": len(chunks),
    }


def run_agent(cleaned_text: str, audit_log=None) -> dict:
    """Run extraction, validation, retry handling, and final plan generation."""
    if should_chunk_document(cleaned_text):
        return run_chunked_extraction(cleaned_text, audit_log=audit_log)

    retry_feedback = ""

    for attempt in range(1, MAX_RETRIES + 1):
        print(f"\n--- Extraction Attempt {attempt} ---")

        if audit_log:
            audit_log.start_extraction_attempt(attempt)

        print("Running LangChain extraction agent...")
        try:
            decisions, owners, deadlines, risks = run_langchain_extraction_agent(
                cleaned_text,
                retry_feedback,
                audit_log=audit_log,
            )
        except Exception as exc:
            # The demo should still work if the agent coordination step fails.
            print(f"LangChain agent coordination failed: {exc}")
            print("Falling back to direct extraction pipeline...")
            if audit_log:
                audit_log.log_tool_execution(
                    "langchain_extraction_agent",
                    "fallback",
                    error=str(exc),
                )
            decisions, owners, deadlines, risks = run_direct_extraction_pipeline(
                cleaned_text,
                retry_feedback,
                audit_log=audit_log,
            )

        print("Validating outputs...")
        schema_errors, detailed_errors = validate_outputs(
            decisions,
            owners,
            deadlines,
            risks,
        )

        source_errors = []
        if not schema_errors:
            source_errors = verify_source_traceability(
                cleaned_text,
                decisions,
                owners,
                deadlines,
                risks,
            )

        if not schema_errors and (
            not source_errors or attempt == MAX_RETRIES
        ):
            if source_errors:
                log_source_traceability_warnings(source_errors)

            print("Validation passed. Generating action plan...")

            if audit_log:
                if source_errors:
                    audit_log.log_validation_errors(source_errors)
                audit_log.log_tool_execution("generate_action_plan", "started")

            action_plan_markdown = generate_action_plan_tool(
                cleaned_text=cleaned_text,
                decisions=decisions,
                owners=owners,
                deadlines=deadlines,
                risks=risks,
            )

            if audit_log:
                audit_log.log_tool_execution("generate_action_plan", "completed")
                audit_log.end_extraction_attempt()

            return {
                "status": "success",
                "decisions": decisions,
                "owners": owners,
                "deadlines": deadlines,
                "risks": risks,
                "action_plan": action_plan_markdown,
                "extraction_attempts": attempt,
            }

        errors = schema_errors or source_errors
        if source_errors:
            detailed_errors["Source Traceability"] = source_errors

        print(f"\nValidation failed on attempt {attempt}:")
        for error_summary in errors:
            print(f"   - {error_summary}")

        if audit_log:
            audit_log.log_validation_errors(errors)
            audit_log.end_extraction_attempt()

        if attempt < MAX_RETRIES:
            print("\nRetrying with corrected prompt...")
            retry_feedback = build_retry_feedback(errors)

    raise RuntimeError(
        f"Could not extract valid outputs after {MAX_RETRIES} attempts."
    )
