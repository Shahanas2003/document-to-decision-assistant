"""LLM tool wrappers used by the extraction agent.

Each function in this module prepares one prompt, sends it to the configured
LLM client, and returns either parsed JSON or the final Markdown briefing.
"""

import json
import re

from langchain_core.exceptions import OutputParserException
from langchain_core.output_parsers import JsonOutputParser

from agent.llm import get_llm
from prompts.templates import (
    ACTION_PLAN_PROMPT,
    DEADLINES_PROMPT,
    DECISIONS_PROMPT,
    OWNERS_PROMPT,
    RISKS_PROMPT,
)
from validator.schemas import (
    DeadlineOutput,
    DecisionOutput,
    OwnerOutput,
    RiskOutput,
)

llm = get_llm()


def parse_json_fallback(text: str) -> dict:
    """Parse JSON manually if the LangChain parser cannot handle the reply."""
    cleaned = text.strip()

    # LLMs sometimes wrap JSON in markdown fences or add text around it.
    cleaned = cleaned.replace("```json", "").replace("```", "").strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        cleaned = match.group(0)

    return json.loads(cleaned)


def parse_llm_json(text: str, pydantic_model=None) -> dict:
    """Parse LLM JSON using LangChain first, with manual parsing as fallback."""
    try:
        parser = JsonOutputParser(pydantic_object=pydantic_model)
        return parser.parse(text)
    except (OutputParserException, json.JSONDecodeError, ValueError):
        return parse_json_fallback(text)


def run_llm(prompt: str, pydantic_model=None) -> dict:
    """Send an extraction prompt to the LLM and parse the JSON response."""
    response = llm.invoke(prompt)
    text = response.content.strip()
    return parse_llm_json(text, pydantic_model)


def extract_decisions_tool(cleaned_text: str, retry_feedback: str = "") -> dict:
    """Extract key decisions from the cleaned document text."""
    prompt = DECISIONS_PROMPT.format(
        cleaned_text=cleaned_text,
        retry_feedback=retry_feedback or "None",
    )
    return run_llm(prompt, DecisionOutput)


def extract_owners_tool(cleaned_text: str, retry_feedback: str = "") -> dict:
    """Extract owners, roles, and responsibilities from the document."""
    prompt = OWNERS_PROMPT.format(
        cleaned_text=cleaned_text,
        retry_feedback=retry_feedback or "None",
    )
    return run_llm(prompt, OwnerOutput)


def extract_deadlines_tool(cleaned_text: str, retry_feedback: str = "") -> dict:
    """Extract dates, urgency signals, dependencies, and blockers."""
    prompt = DEADLINES_PROMPT.format(
        cleaned_text=cleaned_text,
        retry_feedback=retry_feedback or "None",
    )
    return run_llm(prompt, DeadlineOutput)


def extract_risks_tool(cleaned_text: str, retry_feedback: str = "") -> dict:
    """Extract risks and consequences grounded in the document."""
    prompt = RISKS_PROMPT.format(
        cleaned_text=cleaned_text,
        retry_feedback=retry_feedback or "None",
    )
    return run_llm(prompt, RiskOutput)


def generate_action_plan_tool(
    cleaned_text: str,
    decisions: dict,
    owners: dict,
    deadlines: dict,
    risks: dict,
) -> str:
    """Generate the final self-contained Markdown briefing."""
    prompt = ACTION_PLAN_PROMPT.format(
        cleaned_text=cleaned_text,
        decisions=json.dumps(decisions, ensure_ascii=False),
        owners=json.dumps(owners, ensure_ascii=False),
        deadlines=json.dumps(deadlines, ensure_ascii=False),
        risks=json.dumps(risks, ensure_ascii=False),
    )

    response = llm.invoke(prompt)
    text = response.content.strip()

    # The final response should be Markdown text, not a fenced code block.
    return text.replace("```markdown", "").replace("```", "").strip()
