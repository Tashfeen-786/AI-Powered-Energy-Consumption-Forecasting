# Architecture and data flow

```text
UCI source archive -> ingestion/clean -> hourly kW series -> calendar + lag features
                                                  |-> chronological split
                                                  |-> persistence/RF/MLP evaluation
                                                  |-> selected Joblib model + metrics
Browser dashboard <-> Flask API -> load model + hourly history -> recursive forecast JSON
CSV upload -> type/column/date/number validation -> preview (memory only; never executed or persisted)
```

- `src/train.py`: UCI semicolon CSV parsing, missing-value handling, hourly resampling, feature generation, chronological training/evaluation, serialization.
- `models/forecast.joblib`: estimator, model name/version, ordered feature list. Joblib files are trusted local artifacts; do not load untrusted pickle files.
- `app.py`: Flask serves static dashboard and health/summary/forecast/upload endpoints.
- `web/index.html`: responsive user experience, canvas charts, request handling.
- `outputs/`: measured metrics and aligned holdout predictions.

**Evaluation nuance:** the first 70% of eligible timestamps fits candidates, the next 15% selects the model, and the latest 15% is final test. The selected estimator is refit on the first 85% after validation-based selection. During test evaluation, lag features can use previously observed consumption as it becomes available (rolling one-step evaluation); API multi-step requests use recursive predictions instead. The two protocols answer different operational questions.
