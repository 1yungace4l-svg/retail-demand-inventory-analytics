from pathlib import Path
import json,hashlib
import pandas as pd,numpy as np
R=Path(__file__).resolve().parent
ref=json.loads((R/'validation_reference.json').read_text()); m=json.loads((R/'Retail.SemanticModel/model.bim').read_text())['model']; tabs={t['name']:t for t in m['tables']}; cols={n:{c['name'] for c in t.get('columns',[])} for n,t in tabs.items()}; measures={n:{x['name'] for x in t.get('measures',[])} for n,t in tabs.items()}
for n,info in ref['tables'].items():
 p=R/'data'/f'{n}.csv'; assert hashlib.sha256(p.read_bytes()).hexdigest()==info['sha256']; df=pd.read_csv(p); assert df.shape==(info['rows'],info['columns'])
base=R/'Retail.Report/definition/pages'; files=list(base.glob('*/visuals/*/visual.json')); cards=0
for p in files:
 j=json.loads(p.read_text()); v=j['visual']; assert p.parent.name==j['name'];
 if v['visualType']=='card': cards+=1; assert len(v['query']['queryState']['Values']['projections'])==1
 for role,r in v.get('query',{}).get('queryState',{}).items():
  for pr in r['projections']:
   f=pr['field']; k,expr=next(iter(f.items())); t=expr['Expression']['SourceRef']['Entity']; assert expr['Property'] in (measures if k=='Measure' else cols)[t],(p,expr)
   if role=='Y' or v['visualType']=='card': assert k=='Measure'
assert len(m['relationships'])==15 and all(r['toTable'] in ['Date','Store','Product'] and r['crossFilteringBehavior']=='oneDirection' for r in m['relationships'])
h=pd.read_csv(R/'data/Historical.csv'); f=pd.read_csv(R/'data/Forecast.csv'); b=pd.read_csv(R/'data/Backtest.csv'); d=pd.read_csv(R/'data/Decision.csv'); p=pd.read_csv(R/'data/Protection.csv'); winner=b[b.model=='Poisson scenario'];
actual={'historical_rows':len(h),'demand':int(h.Demand.sum()),'sales':int(h['Units Sold'].sum()),'lost':int(h['Lost Demand'].sum()),'ending_stock':int(h.loc[h.Date==h.Date.max(),'Inventory Level'].sum()),'baseline_forecast':float(f.loc[f.scenario=='baseline','forecast'].sum()),'stress_forecast':float(f.loc[f.scenario=='stress','forecast'].sum()),'wape':float(winner['Absolute Error'].sum()/winner.Demand.sum()),'first_origin_wape':float(winner.loc[winner.origin=='2023-09-30','Absolute Error'].sum()/winner.loc[winner.origin=='2023-09-30','Demand'].sum()),'order_gap':int(d.indicative_order_gap.sum()),'protection':float(p.protected.mean())}
assert actual['historical_rows']==82100 and actual['demand']==2754670 and actual['sales']==2717325 and actual['lost']==37345 and actual['ending_stock']==24656 and actual['order_gap']==13534 and np.isclose(actual['wape'],.186896429) and np.isclose(actual['baseline_forecast'],181991.9226) and np.isclose(actual['stress_forecast'],235465.66,atol=1) and actual['protection']==.86
report={'status':'PASS: offline bindings, source checksums and numeric reconciliation; native Desktop rendering/refresh/DAX pending','visuals':len(files),'classic_cards':cards,'measures':sum(map(len,measures.values())),'relationships':len(m['relationships']),'expected':actual}
(R/'repair_validation.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report,indent=2))
