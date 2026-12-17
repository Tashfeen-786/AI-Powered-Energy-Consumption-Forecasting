from flask import Flask,request,jsonify,send_from_directory
from pathlib import Path
import pandas as pd, numpy as np, joblib, json
from src.train import features,ROOT
app=Flask(__name__,static_folder='web',static_url_path='')
model_bundle=joblib.load(ROOT/'models/forecast.joblib')
metrics=json.loads((ROOT/'outputs/metrics.json').read_text())
def series(): return pd.read_csv(ROOT/'data/hourly_energy.csv',parse_dates=['timestamp']).set_index('timestamp')['consumption_kw']
@app.get('/')
def home(): return send_from_directory('web','index.html')
@app.get('/api/health')
def health(): return jsonify(status='ok',model=model_bundle['model_name'],version=model_bundle['version'])
@app.get('/api/summary')
def summary():
 s=series(); p=pd.read_csv(ROOT/'outputs/test_predictions.csv',parse_dates=['timestamp'])
 return jsonify(unit='kW',observations=len(s),start=str(s.index.min()),end=str(s.index.max()),average=round(float(s.mean()),3),peak=round(float(s.max()),3),latest=round(float(s.iloc[-1]),3),selected=metrics['selected'],metrics=metrics['metrics'],history=s.tail(168).round(3).tolist(),predictions=p.tail(96).to_dict('records'))
@app.post('/api/forecast')
def forecast():
 body=request.get_json(silent=True) or {}; h=body.get('horizon',24)
 if not isinstance(h,int) or h not in [1,6,24,168]: return jsonify(error='horizon must be one of 1, 6, 24, 168 hours'),400
 s=series(); vals=[]; times=[]
 for _ in range(h):
  t=s.index[-1]+pd.Timedelta(hours=1); x=features(pd.DatetimeIndex([t]),s)
  if x.isna().any().any(): return jsonify(error='Insufficient lag history'),422
  val=float(model_bundle['estimator'].predict(x[model_bundle['features']])[0]); val=max(0,val); s.loc[t]=val; vals.append(round(val,3)); times.append(t.isoformat())
 return jsonify(model=model_bundle['model_name'],unit='kW average demand',horizon_hours=h,forecast=[{'timestamp':t,'predicted_kw':v} for t,v in zip(times,vals)],note='Recursive forecast: each predicted hour becomes lag history for the next step; no future actuals are used.')
@app.post('/api/upload')
def upload():
 f=request.files.get('file')
 if not f or not f.filename.lower().endswith('.csv'): return jsonify(error='Please provide a CSV file.'),400
 try:
  d=pd.read_csv(f); cols={c.lower():c for c in d.columns}; tc=next((cols[k] for k in ['timestamp','datetime','date'] if k in cols),None); vc=next((cols[k] for k in ['consumption_kw','energy','consumption','global_active_power'] if k in cols),None)
  if not tc or not vc: return jsonify(error='CSV needs a timestamp/date column and an energy/consumption column.'),400
  d['timestamp']=pd.to_datetime(d[tc],errors='coerce'); d['value']=pd.to_numeric(d[vc],errors='coerce'); n=len(d); d=d.dropna(subset=['timestamp','value']).drop_duplicates('timestamp').sort_values('timestamp')
  if len(d)<200: return jsonify(error='At least 200 valid observations are required.'),400
  return jsonify(rows_received=n,valid_rows=len(d),duplicates_or_invalid=n-len(d),first=str(d.timestamp.min()),last=str(d.timestamp.max()),preview=d.head(8).astype(str).to_dict('records'),note='Validated preview only; uploads are not persisted or used to retrain the packaged model.')
 except Exception: return jsonify(error='Could not parse this CSV.'),400
if __name__=='__main__': app.run(host='0.0.0.0',port=5000,debug=False)
