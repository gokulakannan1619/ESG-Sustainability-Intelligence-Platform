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
```

## Ground-Truth Metrics Formulae
- **Extraction Accuracy**: `(Correct extracted fields / Expected fields) × 100`
- **Auto-fill Accuracy**: `(Correct evaluated answers / Total evaluated answers) × 100`
- **Evidence Coverage**: `(Answers with valid evidence / Total answers) × 100`
- **Validation Pass Rate**: `(Answers passing validation / Total validated answers) × 100`
