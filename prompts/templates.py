"""LangChain prompt templates used by the extraction and briefing tools."""

from langchain_core.prompts import PromptTemplate


# Prompt templates are kept in one file so the LLM behavior is easy to review.

DECISIONS_PROMPT = PromptTemplate(
    input_variables=["cleaned_text", "retry_feedback"],
    template="""
You are a senior business analyst expert at identifying key decisions in business documents.

Carefully read the following document and extract all decisions that have been made or agreed upon.

Rules:
- Prefer explicit decisions from the document over inferred ones.
- Only infer a decision if the document strongly implies it.
- Keep the wording close to the source document.
- Do not rewrite a vague idea into an overly specific decision.
- If uncertain, lower the confidence instead of sounding definite.
- For every decision, include source_quote with the exact phrase or sentence from the document that supports it.
- If no decision is found, return an empty decisions list and set decisions_found to false.
- Return only valid JSON.
- Do not include markdown, explanation, or extra text.

Return this JSON structure:
{{
    "decisions": [
        {{
            "decision": "clear one-sentence description of decision",
            "confidence": "HIGH/MEDIUM/LOW",
            "inferred": true/false,
            "source_quote": "exact supporting phrase or sentence from the document"
        }}
    ],
    "decisions_found": true/false
}}

Document:
{cleaned_text}

Retry guidance:
{retry_feedback}
""",
    template_format="f-string",
)


OWNERS_PROMPT = PromptTemplate(
    input_variables=["cleaned_text", "retry_feedback"],
    template="""
You are an expert at identifying responsible persons and teams in business documents.

Rules:
- Keep the wording close to how the owner appears in the document.
- Do not invent a person, role, or team that is not supported by the document.
- If the document suggests a responsible function but not a named person, return the team or role instead of guessing a person.
- If ownership is unclear, keep confidence low instead of sounding certain.
- If an owner is mentioned but the assigned task is unclear, write "Not clearly specified" in the task field and set confidence to LOW.
- For every owner, include source_quote with the exact phrase or sentence from the document that supports the owner or responsibility.
- If no owner is found, return an empty owners list and set owners_found to false.
- Return only valid JSON.
- Do not include markdown, explanation, or extra text.

Return this JSON structure:
{{
    "owners": [
        {{
            "name": "person or team name",
            "role": "role or department",
            "task": "what they are responsible for",
            "is_team": true/false,
            "confidence": "HIGH/MEDIUM/LOW",
            "source_quote": "exact supporting phrase or sentence from the document"
        }}
    ],
    "owners_found": true/false
}}

Document:
{cleaned_text}

Retry guidance:
{retry_feedback}
""",
    template_format="f-string",
)


DEADLINES_PROMPT = PromptTemplate(
    input_variables=["cleaned_text", "retry_feedback"],
    template="""
You are an expert at identifying deadlines, urgency signals, dependencies, and blockers.

Rules:
- Do not invent exact calendar dates.
- If the document gives a time signal such as "before launch", "before audit", or "before monsoon", keep that wording.
- Do not convert vague timing into fake exact dates.
- If timing is inferred from dependency order, keep "date" as null and use urgency or dependency sequence.
- Be explicit when a date is not specified in the document.
- If the owner, blocker, or dependency is not specified, use null for that field.
- For every deadline or urgency signal, include source_quote with the exact phrase or sentence from the document that supports it.
- If no deadlines or urgency signals are found, return empty lists, set dates_found to false, and explain this in note.
- Return only valid JSON.
- Do not include markdown, explanation, or extra text.

Return this JSON structure:
{{
    "deadlines": [
        {{
            "task": "task name",
            "owner": "responsible person or team",
            "date": "exact date or null",
            "urgency": "CRITICAL/HIGH/MEDIUM/LOW",
            "implicit_signal": "phrase from document or null",
            "blocks": "what this task blocks or null",
            "depends_on": "what this task depends on or null",
            "source_quote": "exact supporting phrase or sentence from the document"
        }}
    ],
    "implicit_urgency": [
        {{
            "task": "task name",
            "urgency_signal": "why this is urgent",
            "inferred_priority": "HIGH/MEDIUM/LOW",
            "source_quote": "exact supporting phrase or sentence from the document"
        }}
    ],
    "dates_found": true/false,
    "note": "explanation if no exact dates found"
}}

Document:
{cleaned_text}

Retry guidance:
{retry_feedback}
""",
    template_format="f-string",
)


RISKS_PROMPT = PromptTemplate(
    input_variables=["cleaned_text", "retry_feedback"],
    template="""
You are a senior risk analyst. Identify only risks that are directly grounded in the document text.

Strict rules:
- Do not generate generic database, IT, or project risks.
- Do not speculate about technical failures unless the document mentions them.
- Only flag risks that come from what the document explicitly states or clearly implies.
- Prefer fewer risks over generic filler risks.
- Keep the wording close to the document where possible.
- For inferred_from, use an exact phrase or sentence from the document.
- Do not invent dramatic consequences that are not supported by the document.
- If the impact is unclear, say "not specified in document".
- Missing dates, unclear roles, or unclear ownership can be risks if they affect the plan.
- If no risk is found, return an empty risks list and set risks_found to false.
- Do not create a missing-deadline risk if the document gives a deadline,
  review period, response period, or approval period for that item.
- If the document gives a review/comment period, use that exact period instead
  of saying no deadline is specified.
- A very short document should have at most one or two risks.
- Return only valid JSON.
- Do not include markdown, explanation, or extra text.

Bad risks:
- "Database upgrade failure -> system downtime" if the document does not mention system downtime.
- "Insufficient expertise -> upgrade delays" if the document does not mention expertise.

Good risks:
- "No deadline specified -> hard to track completion."
- "John has no specified role -> unclear accountability."

Return this JSON structure:
{{
    "risks": [
        {{
            "risk": "clear description grounded in document",
            "severity": "HIGH/MEDIUM/LOW",
            "inferred_from": "exact quote or phrase from document",
            "consequence": "consequence from document or not specified in document",
            "affected_tasks": ["list of affected tasks"]
        }}
    ],
    "risks_found": true/false
}}

Document:
{cleaned_text}

Retry guidance:
{retry_feedback}
""",
    template_format="f-string",
)


ACTION_PLAN_PROMPT = PromptTemplate(
    input_variables=[
        "cleaned_text",
        "decisions",
        "owners",
        "deadlines",
        "risks",
    ],
    template="""
You are creating a document briefing for someone who has not read the original document.

Strict rules:
- Match the output length to the document length.
- Short document means short briefing.
- Long document means detailed briefing.
- Keep the output faithful to the source document and extracted data.
- Never invent facts, consequences, dates, owners, or risks.
- Never duplicate action items for the same person or team.
- Do not convert the main decision into an action item unless the document assigns it as a task.
- Do not over-specify vague document language into overly precise actions.
- If a consequence is not in the document, write "Not specified in document".
- If a date is not in the document, use the exact urgency signal from the document such as "soon", "before audit", or "before launch".
- Never invent a specific date.
- If a role is not mentioned, write "role not specified".
- If an owner or task is unclear, mention it under MISSING INFORMATION instead of guessing.
- Do not put uncertain ownership in ACTION PLAN.
- Do not use uncertainty words in ACTION PLAN, including "possibly", "potentially", "maybe", "may", or "unclear".
- Only list risks that are directly grounded in the document.
- If nothing is missing, write "None - document contained sufficient information".

Original Document:
{cleaned_text}

Extracted Data:
Decisions: {decisions}
Owners: {owners}
Deadlines: {deadlines}
Risks: {risks}

Write the briefing in this exact format:

📖 WHAT IS THIS ABOUT?
[1-3 sentences. Explain who, what, why, and urgency using only the document.]

🎯 WHAT WAS DECIDED?
[One clear sentence. Only what the document states.]

⚠️ WHAT COULD GO WRONG?
[Only document-grounded risks.
Format:
🔴/🟠/🟡/🟢 [Risk] -> [Consequence from document]
If no consequence is stated, write "impact not specified".]

✅ ACTION PLAN
[One action item per person or team.
Only include owners mentioned in the document.
Do not include uncertain ownership.
Format:
N. 🔴/🟠/🟡/🟢 [Name] ([Role or "role not specified"])
   Task: [Clear action close to the document wording]
   When: [Exact date or exact urgency phrase from document]
   If missed: [From document or "Not specified in document"]
   Depends on: [From document or "Nothing - start immediately"]
   Blocks: [From document or "Nothing specified"]]

🚀 START HERE - DO THIS FIRST
[Short document: 1-2 steps.
Long document: 3-4 steps.
Prioritize dependencies, blockers, and urgent tasks.]


❓ MISSING INFORMATION
[Write only genuine gaps that affect the plan.
Use clear and non-repetitive wording.
Do not repeat the same missing item in different words.
Mention missing exact dates, unclear owners, missing roles, missing consequences, or missing dependencies.
If nothing is missing, write exactly:
"None - document contained sufficient information".]
""",
    template_format="f-string",
)
