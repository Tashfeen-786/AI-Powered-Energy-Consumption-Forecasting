# Project 3 reliability audit and fixes

## Deployment evidence at audit time

- Render service: `AI-Powered-Energy-Consumption-Forecasting`
- Service ID: `srv-dciq6sutlv9c738m7900`
- Public URL: https://ai-powered-energy-consumption-forecasting-bgvm.onrender.com
- Region / plan: Singapore / Free, one instance, Python 3.11.11, automatic deploys from `main`.
- Most recent pre-fix deploy: `dep-dciql96k1f9s73bu4e6g`, commit `3d488aa824c5a13eed7d95262f31d7def6890a6b`; Render recorded it as live.
- Render's periodic `GET /api/health` requests were HTTP 200. The available seven-day 5xx request-log query returned no entries.
- The runtime error-log query itself encountered a Render log-service 503, so this audit does not claim that every application exception was ruled out. No user-facing 500 stack trace was available to attribute to one incident.

The fixes below address reproducible code-level failure paths and unnecessary work found in source inspection, rather than pretending a specific unobserved production stack trace was captured.

## Functions and failure causes

| Function / area | Defect or risk | Change |
|---|---|---|
| `forecast()` | `isinstance(True, int)` is true in Python, so a JSON boolean could be accepted as a one-hour horizon. String / malformed payloads were not handled as clearly as they could be. | Strictly require a JSON object and `type(horizon) is int`; return explicit 400 for invalid values. |
| `upload()` | No request/file size cap; parsing could allocate too much memory. A broad `except Exception` hid the underlying fault and reported every failure as a user-input 400. Timestamp / numeric quality checks were incomplete. | 16 MiB request cap, 250,000-row cap, parsed timestamp validation, finite non-negative numeric checks, de-duplication, bounded preview, 413 response for excess size/rows, and server-side exception logging for unexpected errors. |
| `series()` / `summary()` | The same hourly CSV and holdout predictions were read from disk on each request. Repeated requests caused needless I/O and repeated DataFrame creation. | Validate and cache the read-only history, metrics, and prediction sample once at startup; forecasts work on an isolated series copy. |
| `app.py` model import | Runtime imported `src.train` only to access its feature function, pulling training dependencies into the web process. | Move shared feature engineering into `src/features.py`; training and inference import the same implementation. |
| Saved Random Forest inference | Training serialized an estimator configured with `n_jobs=-1`. Leaving that setting in place can oversubscribe a small hosted instance. | Set inference estimators to one job and serialize prediction calls with a lock. Training can still use all local CPU cores. |
| Artifact loading | Missing or malformed model/data files could cause unrelated API handlers to fail later with opaque 500s. | Validate model, feature manifest, metrics, history, and evaluation files once at startup; fail early with an actionable Render log message. |
| Flask API error handling | Unknown API routes and unexpected exceptions could return HTML or generic responses without a server-side traceback. | JSON error responses for API routes and structured exception logging. |
| Dashboard `init()` / API handlers | An unsuccessful or non-JSON API response could leave dashboard tiles blank and create uncaught browser errors. | Shared response parser, visible initialization failure message, and caught upload/forecast errors. |
| Dependency reproducibility | SciPy and Gunicorn were transitively / separately resolved instead of being explicitly pinned with the application dependencies. | Pin compatible SciPy and Gunicorn versions in `requirements.txt`. |
| Test coverage | The existing suite covered six happy-path checks but missed boolean horizons, invalid upload rows, duplicates, CSV schema, JSON 404, and forecast response quality. | Expand the API regression suite and add Python 3.11 GitHub Actions CI. |

## Operational boundaries

- The project remains an educational, single-household forecasting demo. Metrics are historical dataset results and are not utility-grade guarantees.
- CSV uploads are in-memory validation previews only; they do not retrain the model or persist user data.
- Render Free can spin down after inactivity. There is no persistent disk attached; the app's bundled model and dataset artifacts are part of the deployment image, while transient filesystem writes would not be durable.
- No authentication, OAuth, SMTP, billing, live meter integration, or grid dispatch functionality is claimed.
