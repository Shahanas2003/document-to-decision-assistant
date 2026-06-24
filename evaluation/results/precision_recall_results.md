# Precision, Recall, and F1 Evaluation

This evaluation compares manually prepared ground truth with the saved extraction JSON files. It does not rerun the LLM.

| Document | Category | Expected | Extracted | Correct | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| memo | decisions | 6 | 8 | 6 | 0.750 | 1.000 | 0.857 |
| memo | owners | 8 | 10 | 8 | 0.800 | 1.000 | 0.889 |
| memo | deadlines | 6 | 9 | 2 | 0.222 | 0.333 | 0.267 |
| memo | risks | 6 | 5 | 5 | 1.000 | 0.833 | 0.909 |
| notes | decisions | 8 | 8 | 7 | 0.875 | 0.875 | 0.875 |
| notes | owners | 7 | 7 | 7 | 1.000 | 1.000 | 1.000 |
| notes | deadlines | 7 | 6 | 6 | 1.000 | 0.857 | 0.923 |
| notes | risks | 5 | 5 | 4 | 0.800 | 0.800 | 0.800 |
| transcript | decisions | 8 | 7 | 7 | 1.000 | 0.875 | 0.933 |
| transcript | owners | 8 | 7 | 7 | 1.000 | 0.875 | 0.933 |
| transcript | deadlines | 8 | 8 | 7 | 0.875 | 0.875 | 0.875 |
| transcript | risks | 5 | 4 | 3 | 0.750 | 0.600 | 0.667 |
| sample_email | decisions | 5 | 5 | 5 | 1.000 | 1.000 | 1.000 |
| sample_email | owners | 4 | 4 | 4 | 1.000 | 1.000 | 1.000 |
| sample_email | deadlines | 5 | 3 | 2 | 0.667 | 0.400 | 0.500 |
| sample_email | risks | 5 | 5 | 4 | 0.800 | 0.800 | 0.800 |

## Macro Average By Category

| Category | Precision | Recall | F1 |
|---|---:|---:|---:|
| decisions | 0.906 | 0.938 | 0.916 |
| owners | 0.950 | 0.969 | 0.956 |
| deadlines | 0.691 | 0.616 | 0.641 |
| risks | 0.838 | 0.758 | 0.794 |