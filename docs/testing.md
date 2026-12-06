# Testing & Accuracy Evaluation Guide

## Frontend Checks
```powershell
cd C:\Users\GOKULAKANNAN\OneDrive\Desktop\ESG\frontend
npm run typecheck
npm run lint
npm test
npm run build
```

## Backend Checks
```powershell
cd C:\Users\GOKULAKANNAN\OneDrive\Desktop\ESG\backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\black.exe --check app tests
.\.venv\Scripts\mypy.exe app
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\python.exe -m scripts.verify_apple_public_source
.\.venv\Scripts\python.exe -m scripts.health_stress --requests 100 --workers 10
```

The live Apple check validates retrieval of five manually specified claims from a public
page; it is not a metric-extraction accuracy benchmark. The health stress script issues
bounded GET requests only to localhost. It does not measure document-processing or
workflow throughput.

## Ground-Truth Metrics Formulae
- **Extraction Accuracy**: `(Correct extracted fields / Expected fields) × 100`
- **Auto-fill Accuracy**: `(Correct evaluated answers / Total evaluated answers) × 100`
- **Evidence Coverage**: `(Answers with valid evidence / Total answers) × 100`
- **Validation Pass Rate**: `(Expected metrics matched with evidence and no open conflict / Expected metric labels) × 100`

### Submit Verified Labels
The dashboard's **Measure Accuracy Against Verified Labels** panel submits labels to
`POST /api/v1/evaluations/ground-truth`. Labels must be transcribed from a trusted source;
generated output is not valid ground truth. An example metric evaluation payload:

```json
{
  "company_id": "<company-id>",
  "reporting_year": 2025,
  "expected_metrics": [
    {
      "metric_name": "Scope 1 Emissions",
      "normalized_value": 150,
      "normalized_unit": "tCO2e"
    }
  ],
  "expected_answers": []
}
```

For questionnaire scoring, add verified entries such as
`{"question_id":"<question-id>","answer":"<verified answer>"}` to `expected_answers`.
Evaluations are retained in `quality_evaluations`; the dashboard uses the latest evaluation
for each company and weights accuracy by its number of labeled metrics or answers. An
accuracy score is not inferred from synthetic tests, model confidence, or the absence of
errors. The three-field synthetic-PDF test is a deterministic parser regression check;
it must not be reported as real-world accuracy.
