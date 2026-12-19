# AI-Powered Energy Consumption Forecasting

A runnable forecasting demonstration built around public household electricity records. It combines transparent data processing, chronological evaluation, a saved scikit-learn model, a Flask JSON API, and a responsive dashboard. **Developed by Mohammad Tashfeen**

## What it does
- Aggregates UCI one-minute household active-power observations into hourly mean kW.
- Extracts calendar cycles and historical lags (1, 24, 168 hours).
- Compares a previous-day baseline, Random Forest, and scaled MLP Regressor.
- Uses chronological 70% train / 15% validation / 15% held-out test split; no random shuffle. Model selection uses validation MAE; final estimators refit on the first 85% before the untouched test.
- Saves the selected estimator and feature manifest with Joblib.
- Serves health, data summary, CSV preview validation, and recursive 1/6/24/168-hour forecasts.
- Presents observed demand, model metrics, forecast values, peaks, and a guest demo dashboard.

## Actual evaluation
Data is from the UCI Individual household electric power consumption dataset. Evaluation uses a held-out final chronological period (5,021 observations); model selection chose Random Forest by lowest validation MAE among implemented ML estimators. Results in `outputs/metrics.json`:

| Model | MAE (kW) | RMSE (kW) | R² |
|---|---:|---:|---:|
| Random Forest | 0.3275 | 0.4721 | 0.5528 |
| MLP Regressor | 0.3306 | 0.4747 | 0.5479 |
| Previous-day baseline | 0.5065 | 0.7527 | -0.1370 |

A negative R² means the baseline performed worse than predicting the test-set mean. These are dataset-specific historical results, not a promise of utility-grade performance. The first 70% fits candidates, the next 15% selects the model, and the final selected estimator is refit on the first 85%; the final 15% remains untouched for test. Features on later test timestamps can use observations earlier in time including earlier test actuals as lag history. Thus the reported test is rolling-origin one-step evaluation with observed history available at each forecast origin, not a fixed-origin multi-day backtest. Multi-step endpoint requests instead recurse predictions without future actuals.

## Quick start
Requirements: Python 3.10+ (tested in this workspace on Python 3.13.18), pip.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:5000`. Guest analyst is **Mohammad Tashfeen**; no login required. Windows shortcut: `START_APPLICATION.bat`. Stop with Ctrl+C or `STOP_APPLICATION.bat`.

## API
- `GET /api/health`
- `GET /api/summary`
- `POST /api/forecast` JSON `{"horizon":24}`; supported: 1, 6, 24, 168.
- `POST /api/upload` multipart CSV for in-memory validation/preview only. Required columns: timestamp/date and consumption_kw/energy/consumption/global_active_power. Uploads do not retrain or persist.

Forecast values include timestamps, predicted kW, model and a recursive-method disclosure. No confidence interval is claimed.

## Structure
`app.py` Flask API and static app · `src/train.py` preprocessing/training · `data/hourly_energy.csv` prepared series · `data/uci.zip` source archive · `models/forecast.joblib` persisted selected model · `outputs/metrics.json` measured results · `outputs/test_predictions.csv` held-out aligned output · `web/` frontend · `tests/` tests · `screenshots/` real browser captures · `docs/` technical notes · `presentation/` PowerPoint.

## Models and options considered
- **A (beginner baseline):** linear regression/random forest on calendar features; quick CPU operation, but calendar-only inputs cannot represent recent demand shocks.
- **B (selected):** MLP plus Random Forest and persistence baseline, scaling pipeline, Joblib, Flask API, chronological evaluation. CPU-friendly and aligns with the project brief's MLP/API workflow.
- **C (advanced):** ARIMA/LSTM; not packaged. ARIMA requires careful stationarity/seasonality selection; LSTM adds training/deployment complexity and no GPU is assumed. The selected tree/MLP route is reproducible and practical on the available CPU environment.

## Design and methodology
`docs/ARCHITECTURE.md` details modules and flow. Feature scaler is inside the sklearn pipeline and fit only on training rows. Calendar features are timestamp-derived; lag values are strictly historical. Recursive API forecast appends each predicted value as future history. Dataset details, attribution, units, and cleaning choices: `docs/DATASET.md`.

## Tests and evidence
Run `python -m unittest discover -s tests -v`. The included report is `docs/TEST_REPORT.md`. Genuine screenshots of the running local application are in `screenshots/`.

## Limitations / honest scope
- One household dataset; no real-time metering, grid integration, account auth, email verification, Google OAuth, cost tariff, or emissions factor.
- Guest-only profile is demonstrative, not an account system. OAuth/email need credential/provider configuration and are not claimed as implemented.
- Upload endpoint validates/returns a preview summary; it does not save the upload, train a new model, or forecast from it.
- Baseline/test metrics are specific to this data and rolling-origin evaluation. Recursive horizon accuracy degrades as the horizon grows.
- The hosted service is an educational demo, not a production energy-management system. It has no authentication, live meter integration, grid dispatch, or durable user-data storage. See `docs/RELIABILITY_AUDIT.md` for the runtime hardening scope and limitations.

## Rebuild model
Data archive is bundled; extract `household_power_consumption.txt` into `data/`, then run `python src/train.py`. This overwrites the prepared dataset, persisted model, predictions, and metrics.

## GitHub preparation
Suggested repository: `ai-energy-consumption-forecasting`; topics: `energy-forecasting`, `time-series`, `scikit-learn`, `flask`, `machine-learning`. Suggested commits: `feat: add UCI ingestion and hourly preprocessing`; `feat: train chronological RF and MLP baselines`; `feat: expose saved forecasts through Flask`; `feat: add guest dashboard and validation`; `docs: add evaluation, screenshots, and architecture`. No remote repo has been published.
