# Deployment readiness and security notes

This is a local educational demo, not a production deployment. No public deployment or domain is configured.

## Local
Use `START_APPLICATION.bat` on Windows or create a Python virtual environment, install `requirements.txt`, and run `python app.py`. Flask currently binds to `0.0.0.0:5000` for the workspace preview; on a personal computer, restrict network access as appropriate.

## Production work required before exposure
- Use a production WSGI server (e.g. Waitress on Windows or Gunicorn on Linux), not Flask's development server.
- Add HTTPS termination, restrictive host/origin and CORS rules, request limits, rate limits, secure headers, structured logs, and monitoring.
- Configure a strong `SECRET_KEY` via an external secret manager; do not commit `.env`.
- Implement persistent user/dataset storage with authorization and retention policies before multi-user use. Current dashboard is guest-only and upload data is not persisted.
- Store models in controlled artifact storage with versioning and checksums; only load trusted Joblib artifacts.
- For Google OAuth, register client credentials and exact callback URLs with Google, store secrets in a secret manager, and implement state/nonce/session protections. OAuth is not implemented in this package.
- For email verification, configure a reputable SMTP/email service, sender domain, token expiry and abuse controls. Email verification is not implemented.
- Add a managed database and migrations if forecasts, accounts, or reports need durable storage.
- Configure a custom domain's DNS to the chosen hosting service, issue TLS certificates, and set provider-specific callback URLs. No domain purchase/deployment is included.
- Assess dataset attribution, privacy, model drift, and operational forecasting requirements for the deployment jurisdiction.

`.env.example` lists placeholders only; it contains no working credentials.
