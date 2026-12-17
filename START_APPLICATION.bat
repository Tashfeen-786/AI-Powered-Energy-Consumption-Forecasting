@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Creating isolated environment. Python 3.12 or later is recommended.
  py -3.12 -m venv .venv 2>nul || py -3 -m venv .venv
  if errorlevel 1 (echo Could not create venv. Install Python 3.12+ and retry.& pause & exit /b 1)
  .venv\Scripts\python -m pip install -r requirements.txt
  if errorlevel 1 (echo Dependency installation failed.& pause & exit /b 1)
)
.venv\Scripts\python -c "import flask,sklearn,pandas,numpy,joblib" >nul 2>&1
if errorlevel 1 .venv\Scripts\python -m pip install -r requirements.txt
if not exist models\forecast.joblib (echo Trained model is missing. Restore included model artifact.& pause & exit /b 1)
echo Starting energy forecasting dashboard at http://127.0.0.1:5000
.venv\Scripts\python app.py
pause
