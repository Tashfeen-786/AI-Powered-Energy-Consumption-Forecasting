from pathlib import Path
import pandas as pd, numpy as np, joblib, json, time
from sklearn.ensemble import RandomForestRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
ROOT=Path(__file__).resolve().parents[1]
def load_hourly():
 p=ROOT/'data/household_power_consumption.txt'
 df=pd.read_csv(p,sep=';',na_values='?',usecols=['Date','Time','Global_active_power'],low_memory=False)
 df['timestamp']=pd.to_datetime(df['Date']+' '+df['Time'],dayfirst=True,errors='coerce')
 df['kw']=pd.to_numeric(df['Global_active_power'],errors='coerce')
 s=df.dropna(subset=['timestamp']).set_index('timestamp')['kw'].sort_index().resample('h').mean().interpolate(limit=3).dropna()
 return s.rename('consumption_kw')
def features(index,series):
 x=pd.DataFrame(index=index); x['hour']=index.hour; x['dow']=index.dayofweek; x['month']=index.month; x['doy']=index.dayofyear
 for col,period in [('hour',24),('dow',7),('month',12)]:
  x[col+'_sin']=np.sin(2*np.pi*x[col]/period); x[col+'_cos']=np.cos(2*np.pi*x[col]/period)
 for lag in [1,24,168]: x[f'lag_{lag}']=series.reindex(index-pd.Timedelta(hours=lag)).to_numpy()
 return x

def make_models():
 return {'Random Forest':RandomForestRegressor(n_estimators=100,max_depth=12,min_samples_leaf=3,n_jobs=-1,random_state=42), 'MLP Regressor':make_pipeline(StandardScaler(),MLPRegressor(hidden_layer_sizes=(64,32),early_stopping=True,max_iter=250,random_state=42,learning_rate_init=.001))}
def score(y,p): return {'MAE_kW':float(mean_absolute_error(y,p)),'RMSE_kW':float(mean_squared_error(y,p)**.5),'R2':float(r2_score(y,p))}
def train():
 s=load_hourly(); s=s.iloc[-min(len(s),35000):]
 idx=s.index[168:]; X=features(idx,s).dropna(); y=s.reindex(X.index)
 n=len(X); a=int(n*.70); b=int(n*.85)
 Xtr,ytr=X.iloc[:a],y.iloc[:a]; Xval,yval=X.iloc[a:b],y.iloc[a:b]; Xte,yte=X.iloc[b:],y.iloc[b:]
 candidates=make_models(); validation={}; fit_times={}
 for name,m in candidates.items():
  t=time.time(); m.fit(Xtr,ytr); fit_times[name]=time.time()-t
  validation[name]=score(yval,m.predict(Xval))
 selected=min(validation,key=lambda name:validation[name]['MAE_kW'])
 # Refit all estimators on train+validation, never the final test; final comparisons use test once.
 Xfit,yfit=X.iloc[:b],y.iloc[:b]; final_models=make_models(); rows=[]; fitted={}
 for name,m in final_models.items():
  t=time.time(); m.fit(Xfit,yfit); fit_times[name]=round(time.time()-t,2)
  pred=m.predict(Xte); row={'model':name,**score(yte,pred),'fit_seconds':fit_times[name],'validation_MAE_kW':validation[name]['MAE_kW']}; rows.append(row); fitted[name]=m
 base=Xte['lag_24'].to_numpy(); rows.append({'model':'Previous-day baseline',**score(yte,base),'fit_seconds':0,'validation_MAE_kW':float(mean_absolute_error(yval,Xval['lag_24']))})
 joblib.dump({'estimator':fitted[selected],'features':list(X.columns),'model_name':selected,'version':'1.0'},ROOT/'models/forecast.joblib')
 pred=fitted[selected].predict(Xte)
 pd.DataFrame({'timestamp':Xte.index,'actual_kw':yte.values,'predicted_kw':pred}).to_csv(ROOT/'outputs/test_predictions.csv',index=False)
 s.rename_axis('timestamp').to_csv(ROOT/'data/hourly_energy.csv')
 (ROOT/'outputs/metrics.json').write_text(json.dumps({'rows_hourly':len(s),'test_rows':len(Xte),'train_rows':len(Xtr),'validation_rows':len(Xval),'selected':selected,'selection':'lowest validation MAE among Random Forest and MLP; final test was not used for selection','validation_metrics':validation,'metrics':rows,'start':str(s.index.min()),'end':str(s.index.max()),'unit':'kW average demand'},indent=2))
 print((ROOT/'outputs/metrics.json').read_text())
if __name__=='__main__': train()
