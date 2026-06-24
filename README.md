# Document-to-Decision Assistant

An AI-based assistant that converts unstructured documents into structured
decision briefings.

The system accepts documents such as PDFs, DOCX files, emails, and text notes,
then extracts decisions, owners, deadlines, risks, next steps, and missing
information. The final result is displayed as a clear briefing that the user can
review, refine, approve, and download.

## Project Purpose

Important project information is often hidden inside long or messy documents.
Decisions, responsibilities, deadlines, dependencies, and risks may be mixed
inside paragraphs or meeting notes. Manually reading and organizing this
information takes time and important actions can be missed.

This project solves that problem by converting unstructured document content
into a structured decision-support briefing.

## Key Output

The generated briefing includes:

- Summary
- Decision
- Risk assessment
- Action plan
- Recommended next steps
- Missing information

## Workflow

```text
User uploads document
        ↓
Flask backend receives file
        ↓
Document loader extracts clean text
        ↓
LangChain agent coordinates extraction tools
        ↓
Groq LLaMA processes prompt templates
        ↓
Decisions, owners, deadlines, and risks are extracted as JSON
        ↓
Pydantic validates the JSON outputs
        ↓
If validation fails, extraction is retried with stronger guidance
        ↓
If validation passes, final action-plan briefing is generated
        ↓
Frontend displays the briefing
        ↓
User can approve, refine, or download the result
```

## Active AI Tools

The current workflow uses five main AI tools:

1. `extract_decisions_tool`
   Extracts key decisions from the document.

2. `extract_owners_tool`
   Extracts responsible people, teams, roles, and tasks.

3. `extract_deadlines_tool`
   Extracts exact dates, urgency signals, dependencies, and blockers.

4. `extract_risks_tool`
   Extracts document-grounded risks and consequences.

5. `generate_action_plan_tool`
   Generates the final structured briefing, including missing information.

Missing information is handled inside the final action-plan prompt. Pydantic
validation is used separately to check whether extracted JSON follows the
expected schema.

## Technology Stack

- Python
- Flask
- LangChain
- Groq LLaMA 3.3 70B through `langchain-groq`
- Pydantic
- UnstructuredLoader
- PyPDF
- python-docx
- HTML, CSS, and JavaScript
- Local file storage

## Supported File Types

- PDF
- DOCX
- EML
- TXT

## Folder Structure

```text
document_decision_assistant/
├── agent/
│   ├── agent.py
│   ├── llm.py
│   └── tools.py
├── audit/
│   └── audit_logger.py
├── loader/
│   └── document_loader.py
├── output/
│   └── formatter.py
├── prompts/
│   └── templates.py
├── static/
│   └── js/
├── templates/
│   └── index.html
├── validator/
│   └── schemas.py
├── sample_docs/
├── uploads/
├── outputs/
├── app.py
├── main.py
├── requirements.txt
└── README.md
```

## Main Files

### `app.py`

Main Flask web application. It handles document upload, refinement, approval,
rejection, download, and communication between frontend and backend.

### `loader/document_loader.py`

Loads uploaded documents and converts them into clean plain text.

### `agent/agent.py`

Controls the AI workflow. It runs the LangChain extraction agent, validates
outputs, handles retry, and generates the final briefing.

### `agent/tools.py`

Contains the tool functions that send prompt templates to the Groq LLaMA model.

### `prompts/templates.py`

Stores the prompt templates used for decision extraction, owner extraction,
deadline extraction, risk extraction, and final action-plan generation.

### `validator/schemas.py`

Defines Pydantic schemas used to validate extracted JSON outputs.

### `output/formatter.py`

Formats and saves final outputs as JSON and text files.

### `audit/audit_logger.py`

Tracks extraction attempts, tool execution, validation errors, user feedback,
and approval decisions.

## Setup

Create and activate a virtual environment:

```powershell
python -m venv venv
.\venv\Scripts\activate
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Create a `.env` file in the project root and add your Groq API key:

```text
GROQ_API_KEY=your_groq_api_key_here
```

## Running the Flask App

```powershell
python app.py
```

Then open:

```text
http://127.0.0.1:5000
```

## Running the CLI Version

The project also includes a command-line version for quick testing:

```powershell
python main.py
```

## Output Files

Approved or saved results are stored in the `outputs/` folder.

The system can save:

- Extracted result JSON
- Formatted action-plan text file
- Audit log JSON
- Downloadable DOCX briefing from the web app

## Notes

- Exact dates are not invented when the document does not provide them.
- Missing information is shown clearly in the final briefing.
- Risks are kept grounded in the document context.
- Validation errors are handled internally using Pydantic and retry logic.

