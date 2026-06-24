# Evaluation Evidence

This folder contains a small, reproducible evaluation setup for the
Document-to-Decision Assistant.

The goal is not to prove production-level accuracy. The goal is to show clear
proof that the proof-of-concept was tested on multiple documents and that the
results were saved for review.

## What The Evaluation Measures

The evaluation runner records:

- document name and file type
- extracted character count
- total processing time
- extraction attempts
- generated briefing text
- extracted JSON result

The generated files can be used as evidence in the project report.

## How To Run

From the project root:

```powershell
python evaluation\run_evaluation.py
```

Optional: pass specific documents:

```powershell
python evaluation\run_evaluation.py sample_docs\memo.txt sample_docs\sample_memo.txt
```

## Output Files

The script creates files inside `evaluation/results/`:

- `evaluation_timings.csv`
- `evaluation_summary.md`
- one JSON file per document
- one TXT briefing per document

## Manual Scoring

After running the script, open each generated briefing and score it manually
using this scale:

- `3` = correct and complete
- `2` = partially correct
- `1` = incorrect, missing, or hallucinated

Suggested criteria:

- Decision correctness
- Owner extraction
- Deadline extraction
- Risk grounding
- Missing information handling
- Action plan usefulness
