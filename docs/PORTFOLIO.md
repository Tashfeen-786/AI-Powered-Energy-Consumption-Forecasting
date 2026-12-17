# Portfolio and repository notes

**Repository name suggestion:** `ai-energy-consumption-forecasting`

**Repository description:** Chronologically evaluated energy-demand forecasting demo with UCI household data, scikit-learn MLP/Random Forest models, a saved Joblib artifact, Flask API, and responsive guest dashboard.

**Topics:** `energy-forecasting`, `time-series`, `scikit-learn`, `flask`, `machine-learning`, `data-visualization`

**LinkedIn project description:** Built an end-to-end energy forecasting demonstration using UCI household power data. Prepared minute-level readings into hourly demand, compared a persistence baseline, Random Forest and an MLP using a chronological holdout, and served recursive forecasts through a Flask API and interactive dashboard. Documented dataset scope and evaluation limitations; no live-grid or savings claims.

**Resume bullets (accurate to implementation):**
- Developed a Flask-backed energy forecasting dashboard using UCI household meter data, chronological feature engineering, Random Forest and MLP regressors, and Joblib model persistence.
- Evaluated models on a time-ordered holdout (RF MAE 0.331 kW, RMSE 0.475 kW, R² 0.5475) and exposed validated 1–168-hour recursive forecasts through JSON endpoints.
- Added CSV structure/data validation, six automated tests, model comparison, and genuine Playwright screenshots; documented limitations and guest-only auth scope.

**Suggested commits:**
1. `feat: add public household dataset ingestion and hourly preparation`
2. `feat: add chronological baseline, random forest, and MLP evaluation`
3. `feat: persist selected model and expose Flask forecast endpoints`
4. `feat: build responsive guest forecasting dashboard`
5. `test: add API checks and capture live app screenshots`
6. `docs: document data source, evaluation, setup, and deployment`

No Git remote or public repository was created or updated.
