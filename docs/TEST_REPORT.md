# Verification report

## Automated CI — December 19, 2026

Workflow: [Project 3 Quality Checks](https://github.com/Tashfeen-786/AI-Powered-Energy-Consumption-Forecasting/actions/runs/50527388160)  
Tested branch commit: `1b9d3433c5ce1214403fbdb2dba4f4da0d1d3c41`  
CI runtime: Python 3.11.18 on Ubuntu; the deployed Render service remains pinned to Python 3.11.11.

| Check | Result |
|---|---|
| Pinned dependency installation | PASS |
| Python compile check (`app.py`, `src/`, `tests/`) | PASS |
| Embedded dashboard JavaScript syntax (`node --check`) | PASS |
| API / regression suite | PASS — 16 tests |
| Workflow conclusion | SUCCESS |

### Regression coverage

- Health response and model metadata.
- Cached summary data, historical series, metrics, and test predictions.
- Valid 6-hour forecast and non-negative output.
- Invalid horizon values: unsupported integer, boolean, and string.
- Invalid / non-object JSON request body.
- Upload validation: no file, wrong extension, missing columns, insufficient valid rows.
- Upload handling: invalid dates, duplicate timestamps, bounded preview, and non-persistence disclosure.
- Upload limit configuration.
- Unknown API endpoint returns JSON 404.
- Homepage includes the exact developer credit.

## Render deployment evidence before this release

- The existing service was configured on Render Free, Singapore, one instance, Python 3.11.11.
- The latest pre-fix deploy was recorded as live.
- Render's periodic `GET /api/health` checks returned HTTP 200.
- The available seven-day HTTP 5xx request-log query returned no entries.
- The Render runtime-error log query returned a platform-side 503, so this report does not attribute a specific pre-fix production traceback to the app.

The post-merge deployment must be separately checked for a live deploy and successful health requests. CI success alone is not deployment verification.

## Historical model and UI verification

The packaged evaluation report records a chronological train/validation/test procedure with a held-out final period (5,021 observations). The selected Random Forest's saved test metrics are MAE 0.3275 kW, RMSE 0.4721 kW, and R² 0.5528; these are dataset-specific results, not utility-grade performance guarantees.

Existing screenshots were captured from the running local application. This CI workflow checks the dashboard JavaScript syntax but does not run a new browser automation session.

## Scope and limitations

- One household dataset; no live meters, grid integration, or utility dispatch.
- Recursive multi-step forecasts use earlier predictions as lag history; uncertainty compounds at longer horizons.
- CSV upload is in-memory validation and preview only. It does not persist, retrain, or replace the packaged dataset/model.
- Guest-only display; authentication, OAuth, email verification, billing, and account persistence are not configured.
- Render Free may spin down after inactivity. No persistent disk is attached; do not treat transient filesystem writes as durable.
- This remains an educational demonstration, not a production energy-management service.
