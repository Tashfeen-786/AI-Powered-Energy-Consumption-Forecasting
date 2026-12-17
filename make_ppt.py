from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pathlib import Path
import json
R=Path(__file__).parent; prs=Presentation();prs.slide_width=Inches(13.33);prs.slide_height=Inches(7.5)
GREEN=RGBColor(22,116,86);DARK=RGBColor(20,37,30);MINT=RGBColor(232,245,238)
def slide(title,subtitle=None,items=None,img=None):
 s=prs.slides.add_slide(prs.slide_layouts[6]);s.background.fill.solid();s.background.fill.fore_color.rgb=RGBColor(248,250,248)
 sh=s.shapes.add_shape(1,0,0,prs.slide_width, Inches(.18));sh.fill.solid();sh.fill.fore_color.rgb=GREEN;sh.line.fill.background()
 tb=s.shapes.add_textbox(Inches(.65), Inches(.45), Inches(12), Inches(.65));p=tb.text_frame.paragraphs[0];p.text=title;p.font.size=Pt(29);p.font.bold=True;p.font.color.rgb=DARK
 if subtitle:
  tb=s.shapes.add_textbox(Inches(.68), Inches(1.17), Inches(12), Inches(.38));p=tb.text_frame.paragraphs[0];p.text=subtitle;p.font.size=Pt(13);p.font.color.rgb=GREEN
 if items:
  tb=s.shapes.add_textbox(Inches(.85), Inches(1.8), Inches(11.6), Inches(4.9));tf=tb.text_frame;tf.word_wrap=True
  for i,text in enumerate(items):
   p=tf.paragraphs[0] if i==0 else tf.add_paragraph();p.text='•  '+text;p.font.size=Pt(20 if len(items)<5 else 17);p.font.color.rgb=DARK;p.space_after=Pt(17)
 if img:
  s.shapes.add_picture(str(R/'screenshots'/img), Inches(.8), Inches(1.7), width=Inches(11.75))
 tb=s.shapes.add_textbox(Inches(.7), Inches(7.05), Inches(12), Inches(.25));p=tb.text_frame.paragraphs[0];p.text='Developed by Mohammad Tashfeen  ·  AI Energy Forecasting';p.font.size=Pt(9);p.font.color.rgb=GREEN
 return s
m=json.loads((R/'outputs/metrics.json').read_text());met=m['metrics']
slide('AI-Powered Energy Consumption Forecasting','A practical machine-learning demonstration for demand planning', ['Historical household electricity → hourly demand patterns → evaluated forecasts','Public dataset · Scikit-learn · Joblib · Flask · responsive dashboard','Developed by Mohammad Tashfeen'])
slide('Why forecast energy demand?','Planning begins with an estimate of what comes next.', ['Demand varies by hour, weekday, and season.','Better estimates can inform building operations and energy planning.','This prototype demonstrates the workflow; it does not control a live grid.'])
slide('Project objectives','A reproducible proof of work, not a hardcoded demo.', ['Validate and clean public meter records.','Compare persistence, Random Forest, and an MLP Regressor.','Evaluate on later timestamps without random shuffling.','Expose a saved model through a JSON forecasting API.'])
slide('Use cases and scope','Virtual household scenario with industry-relevant methods.', ['Smart buildings: anticipate high-load intervals.','Facility teams: inspect historical peaks and plan operations.','Utilities and renewable operators: forecasting concepts at larger scales.','This dataset is one household—not a city or industrial fleet.'])
slide('Technology stack','Selected intermediate approach (Option B)', ['Python, Pandas, NumPy, Scikit-learn, Joblib','Random Forest + scaled MLP Regressor + previous-day baseline','Flask JSON API and a responsive HTML/CSS/JavaScript dashboard','CPU-trained; no GPU required. ARIMA/LSTM were not included.'])
slide('Dataset','UCI Individual household electric power consumption', ['One household, Sceaux, France · Dec 2006–Nov 2010','1-minute source data; Global_active_power in kW, aggregated to hourly mean kW','UCI record and CC BY 4.0 attribution in docs/DATASET.md','Short missing gaps (≤3 hours) interpolated; longer gaps dropped.'])
slide('Architecture and data flow','From historical records to dashboard response', ['Source archive → parsing and hourly resampling → calendar + lag features','Chronological train / temporal gap / held-out test → model comparison','Selected Joblib estimator → Flask forecast endpoint → browser charts','CSV validation is preview-only; uploads are not persisted or trained.'])
slide('Feature engineering & evaluation','Leakage-aware chronological evaluation', ['Features: hour, weekday, month cycles; lag-1, lag-24, lag-168','70% fit candidates · 15% validation selects · final 15% test; refit on first 85%','Scaler is part of MLP pipeline and fit only on training data.','Rolling one-step test uses prior observed lags; API multi-step forecast is recursive.'])
slide('Model comparison','Measured held-out metrics · kW', [f"{x['model']}: MAE {x['MAE_kW']:.4f} kW · RMSE {x['RMSE_kW']:.4f} kW · R² {x['R2']:.4f}" for x in met]+['Random Forest selected by lowest ML-model MAE. Negative baseline R² means worse than test-mean prediction.'])
slide('Forecasting dashboard','Real interface and measured model results',img='01_Dashboard.png')
slide('Forecast run','Recursive predictions from the packaged saved estimator',img='06_Forecast_Generated.png')
slide('Evaluation view','Actual and predicted held-out measurements',img='05_Model_Evaluation.png')
slide('Testing, limitations & next steps','Honest scope of the delivered prototype', ['6 automated API/UI-content checks pass; browser screenshots captured from live app.','Forecast uncertainty grows with recursive horizon; no confidence interval claimed.','No authentication provider, email service, tariff or emissions factor configured.','Next: weather-aligned features, multi-building data, fixed-origin backtests, OAuth, deployment.'])
slide('Thank you','Portfolio-ready local project · guest access enabled', ['Guest analyst: Mohammad Tashfeen','Run START_APPLICATION.bat on Windows or use documented Python commands.','Developed by Mohammad Tashfeen'])
prs.save(R/'presentation/AI_Energy_Forecasting_Presentation.pptx')
