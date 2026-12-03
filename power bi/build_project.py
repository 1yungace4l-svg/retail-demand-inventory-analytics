"""Build the editable PBIP project from the accepted v2 snapshot and forecast outputs.
Usage: python build_project.py --raw <csv> --forecast-dir <outputs> --out <folder>
Requires pandas and numpy. Power BI Desktop is required for native refresh/render.
"""
import argparse, hashlib, json, math, uuid, shutil
from pathlib import Path
import pandas as pd
import numpy as np

ap=argparse.ArgumentParser(); ap.add_argument('--raw',required=True,type=Path); ap.add_argument('--forecast-dir',required=True,type=Path); ap.add_argument('--out',required=True,type=Path); a=ap.parse_args()
root=a.out; root.mkdir(parents=True,exist_ok=True); data=root/'data'; data.mkdir(exist_ok=True)
modeldir=root/'Retail.SemanticModel'; reportdir=root/'Retail.Report'; definition=reportdir/'definition'; modeldir.mkdir(exist_ok=True); definition.mkdir(parents=True,exist_ok=True)
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(name): return pd.read_csv(a.forecast_dir/(name+'.csv'))
raw=pd.read_csv(a.raw); meta=json.loads((a.forecast_dir/'run_metadata.json').read_text()); assert sha(a.raw)==meta['raw_sha256']
keys=['Date','Store ID','Product ID']; assert len(raw)==82100 and not raw.duplicated(keys).any()
assert raw[['Demand','Units Sold','Lost Demand','Stockout Flag']].sum().tolist()==[2754670,2717325,37345,525]
assert (raw.Demand-raw['Units Sold']==raw['Lost Demand']).all()
store=raw[['Store ID','Region']].drop_duplicates().sort_values('Store ID'); product=raw[['Product ID','Category']].drop_duplicates().sort_values('Product ID')
assert len(store)==5 and store['Store ID'].is_unique and len(product)==20 and product['Product ID'].is_unique
assert dict(zip(store['Store ID'],store.Region))=={'Store_1':'North','Store_2':'South','Store_3':'East','Store_4':'West','Store_5':'North'}
assert all(r.Category==['Electronics','Groceries','Apparel','Home'][(int(r['Product ID'].split('_')[1])-1)//5] for _,r in product.iterrows())
base=read('forecasts'); stress=read('forecast_campaign_stress');
for f in [base,stress]:
    assert len(f)==6000 and not f.duplicated(keys).any() and f.origin.eq('2024-03-31').all() and f.horizon.between(1,60).all()
    assert f.merge(product,on='Product ID',suffixes=('','_dim')).eval('Category == Category_dim').all()
assert set(map(tuple,base[keys].values))==set(map(tuple,stress[keys].values))
f=pd.concat([base.assign(scenario='baseline'),stress.assign(scenario='stress')],ignore_index=True).drop(columns='Category')
assert not f.duplicated(keys+['scenario']).any(); assert f.loc[f.regime.eq('Campaign'),['lo90','hi90']].isna().all().all()
joined=base.merge(stress,on=keys,suffixes=('_b','_s')); event=joined.Date.between('2024-05-01','2024-05-07'); assert event.sum()==700 and np.allclose(joined.loc[event,'forecast_s'],3.5*joined.loc[event,'forecast_b']) and np.allclose(joined.loc[~event,'forecast_s'],joined.loc[~event,'forecast_b'])
bt=read('backtest_predictions'); intervals=read('selected_test_intervals'); bk=keys+['origin','model']; assert not bt.duplicated(bk).any() and not intervals.duplicated(bk).any()
assert bt.merge(raw[keys+['Demand']],on=keys,suffixes=('','_raw'),validate='many_to_one').eval('Demand == Demand_raw').all()
bt=bt.merge(intervals[bk+['lo90','hi90','covered','width']],on=bk,how='left',validate='one_to_one').drop(columns='Category')
bt['Absolute Error']=(bt['Demand']-bt['forecast']).abs(); bt['Signed Error']=bt['forecast']-bt['Demand']; bt['Squared Error']=bt['Signed Error']**2
assert len(bt)==126000 and bt.groupby('model').size().eq(18000).all(); assert bt.loc[bt.regime.eq('Campaign'),'covered'].isna().all()
inv=read('decision_support_store_product'); assert len(inv)==100 and not inv.duplicated(keys[1:]).any(); inv=inv.merge(raw.loc[raw.Date.eq('2024-03-31'),keys[1:]+['Inventory Level']],on=keys[1:],validate='one_to_one'); assert inv.closing_on_hand.eq(inv['Inventory Level']).all()
inv=inv.drop(columns=['Category','Region','Inventory Level']); inv.insert(0,'Snapshot Date','2024-03-31'); inv['scenario']='baseline'
for c in ['lead_time_risk','excess_30d_exposure','recurring_stockout','high_lost_contribution']: inv[c]=inv[c].astype(int)
prot=read('inventory_protection_predictions').drop(columns='Category'); prot['protected']=prot['protected'].astype(int); assert len(prot)==2000 and not prot.duplicated(['origin']+keys[1:]).any()
cal=pd.DataFrame({'Date':pd.date_range(raw.Date.min(),f.Date.max())}); cal['Year']=cal.Date.dt.year; cal['Month Number']=cal.Date.dt.month; cal['Year Month']=cal.Date.dt.strftime('%Y-%m'); cal['Month Name']=cal.Date.dt.strftime('%b'); cal['Day Name']=cal.Date.dt.strftime('%a'); cal['Day of Week']=cal.Date.dt.dayofweek+1; cal['Is Weekend']=(cal.Date.dt.dayofweek>=5).astype(int); cal['Date']=cal.Date.dt.strftime('%Y-%m-%d')
scenario=pd.DataFrame({'Scenario':['baseline','stress']})
hist=raw.drop(columns=['Category','Region']); hist['Campaign Display']=hist['Campaign Name'].fillna('No campaign'); hist['Campaign Planning']=hist['Campaign Type'].map({'Successful':'Well-stocked','Failed':'Understocked'}).fillna('No campaign')
# Semantic types: keep categorical columns available only where needed; all fact numerics default to Do not summarize.
tables={ 'Date':(cal,'Date',{'Date'}), 'Store':(store,None,set()), 'Product':(product,None,set()), 'Scenario':(scenario,None,set()), 'Historical':(hist,'Date',{'Date'}), 'Forecast':(f,'Date',{'Date','origin'}), 'Backtest':(bt,'Date',{'Date','origin'}), 'Decision':(inv,'Snapshot Date',{'Snapshot Date'}), 'Protection':(prot,'origin',{'origin'}) }
visible={'Historical':{'Campaign Display','Campaign Planning','Seasonality','Weather Condition','Promotion','Epidemic'},'Forecast':{'horizon','regime'},'Backtest':{'model','origin','horizon','horizon_band','regime','Campaign Name'},'Decision':{'attention_flag'},'Protection':set()}
# Include only existing conformed Date, Store, Product as connected dimensions; scenario is disconnected.
relationships=[]; modeltables=[]; columns={}; measures={}; file_manifest={}
for name,(df,datekey,dates) in tables.items():
    file=name+'.csv'; df.to_csv(data/file,index=False,lineterminator='\n',float_format='%.15g'); file_manifest[name]={'rows':len(df),'columns':len(df.columns),'sha256':sha(data/file)}
    cs=[]; mt=[]
    for c in df.columns:
        if c in dates: dt,typ='dateTime','type date'
        elif pd.api.types.is_integer_dtype(df[c]): dt,typ='int64','Int64.Type'
        elif pd.api.types.is_numeric_dtype(df[c]): dt,typ='double','type number'
        else: dt,typ='string','type text'
        col={'name':c,'dataType':dt,'sourceColumn':c,'summarizeBy':'none','isHidden':name in visible and c not in visible[name]}
        if dt=='dateTime': col['formatString']='yyyy-MM-dd'
        if name=='Date' and c=='Date': col['isKey']=True
        if name=='Store' and c=='Store ID' or name=='Product' and c=='Product ID': col['isKey']=True
        if name=='Date' and c=='Month Name': col['sortByColumn']='Month Number'
        if name=='Date' and c=='Day Name': col['sortByColumn']='Day of Week'
        cs.append(col); mt.append('{'+json.dumps(c)+', '+typ+'}')
    # Explicit blank handling before numeric conversion, particularly campaign fields and interval bounds.
    expr=['let',f'    Source = Csv.Document(File.Contents(DataFolder & "\\{file}"), [Delimiter=",", Columns={len(cs)}, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),','    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),','    BlanksAsNull = Table.ReplaceValue(Headers, "", null, Replacer.ReplaceValue, Table.ColumnNames(Headers)),','    Typed = Table.TransformColumnTypes(BlanksAsNull, {'+', '.join(mt)+'}, "en-US")','in','    Typed']
    t={'name':name,'columns':cs,'partitions':[{'name':name,'mode':'import','source':{'type':'m','expression':expr}}]}
    if name=='Date': t['dataCategory']='Time'
    modeltables.append(t); columns[name]=set(df.columns)
    if name in visible:
        for fk,dim,pk in [(datekey,'Date','Date'),('Store ID','Store','Store ID'),('Product ID','Product','Product ID')]:
            assert df[fk].notna().all() and set(df[fk])<=set(tables[dim][0][pk]), (name,fk)
            relationships.append({'name':f'{name}_{dim}','fromTable':name,'fromColumn':fk,'fromCardinality':'many','toTable':dim,'toColumn':pk,'toCardinality':'one','crossFilteringBehavior':'oneDirection','isActive':True})
# One measure table, no relationships. Numeric columns stay hidden to discourage invalid implicit aggregation.
measuretable={'name':'Metrics','columns':[{'name':'Placeholder','dataType':'int64','sourceColumn':'Placeholder','isHidden':True,'summarizeBy':'none'}],'partitions':[{'name':'Metrics','mode':'import','source':{'type':'m','expression':'#table(type table [Placeholder=Int64.Type], {{1}})'}}],'measures':[]}
modeltables.append(measuretable); columns['Metrics']={'Placeholder'}
def m(name,exp,fmt='#,0',folder='Historical',hidden=False,description=None):
    v={'name':name,'expression':exp,'formatString':fmt,'displayFolder':folder,'isHidden':hidden}
    if description:v['description']=description
    measuretable['measures'].append(v); measures[name]=v
pct='0.00%;-0.00%;0.00%'; dec='#,0.00'; integer='#,0'
m('Demand Units',"SUM('Historical'[Demand])")
m('Sales Units',"SUM('Historical'[Units Sold])")
m('Lost Units',"SUM('Historical'[Lost Demand])")
m('Fulfilment Rate','DIVIDE([Sales Units], [Demand Units])',pct)
m('Lost Demand Share','DIVIDE([Lost Units], [Demand Units])',pct)
m('Historical Rows',"COUNTROWS('Historical')")
m('Stockout Rows',"SUM('Historical'[Stockout Flag])")
m('Stockout Rate','DIVIDE([Stockout Rows], [Historical Rows])',pct)
m('Ending Stock Date',"MAX('Historical'[Date])",'yyyy-mm-dd',description='Last available historical date in the current filter context; no future carry-forward.')
m('Ending Stock',"VAR d = [Ending Stock Date]\nRETURN IF(NOT ISBLANK(d), CALCULATE(SUM('Historical'[Inventory Level]), KEEPFILTERS('Date'[Date] = d)))",description='Semi-additive: sum stores and products only at one last visible historical date; never across dates.')
m('Stock Snapshot Label','VAR d = [Ending Stock Date] RETURN IF(ISBLANK(d), "No historical snapshot", "Ending stock as of " & FORMAT(d,"yyyy-mm-dd"))','',description='Dynamic as-of label')
m('Promotional Demand',"CALCULATE([Demand Units], KEEPFILTERS('Historical'[Promotion] = 1))",folder='Campaign')
m('Promotional Lost Units',"CALCULATE([Lost Units], KEEPFILTERS('Historical'[Promotion] = 1))",folder='Campaign')
m('Promotion Share of Lost Demand',"DIVIDE([Promotional Lost Units], [Lost Units])",pct,'Campaign')
m('Understocked Campaign Lost Units',"CALCULATE([Lost Units], KEEPFILTERS('Historical'[Campaign Planning] = \"Understocked\"))",folder='Campaign')
m('Understocked Share of Lost Demand','DIVIDE([Understocked Campaign Lost Units], [Lost Units])',pct,'Campaign')
# Scenario selection is fail-closed on explicit ambiguous filters; unfiltered defaults to baseline.
m('Selected Scenario',"IF(NOT ISFILTERED('Scenario'[Scenario]), \"baseline\", SELECTEDVALUE('Scenario'[Scenario]))",'', 'Forecast', True)
m('Scenario Label','VAR s = [Selected Scenario] RETURN IF(ISBLANK(s), "Scenario: select exactly one", "Scenario: " & s & IF(NOT ISFILTERED(\'Scenario\'[Scenario]), " (default)", ""))','', 'Forecast')
def fcmeasure(n,col,fmt=integer): m(n,f"VAR s = [Selected Scenario]\nRETURN IF(NOT ISBLANK(s), CALCULATE(SUM('Forecast'[{col}]), KEEPFILTERS(TREATAS({{s}}, 'Forecast'[scenario]))))",fmt,'Forecast')
fcmeasure('Forecast Demand','forecast')
m('Forecast Rows',"VAR s = [Selected Scenario] RETURN IF(NOT ISBLANK(s), CALCULATE(COUNTROWS('Forecast'), KEEPFILTERS(TREATAS({s}, 'Forecast'[scenario]))))",integer,'Forecast')
m('Forecast Days',"VAR s = [Selected Scenario] RETURN IF(NOT ISBLANK(s), CALCULATE(DISTINCTCOUNT('Forecast'[Date]), KEEPFILTERS(TREATAS({s}, 'Forecast'[scenario]))))",integer,'Forecast')
m('Forecast Model Label','"Model: Poisson scenario"','', 'Forecast')
m('Forecast Origin Label','"Forecast origin: 2024-03-31"','', 'Forecast')
m('Forecast Horizon Label','"Horizon: 60 days (Apr 1 - May 30, 2024)"','', 'Forecast')
m('Forecast Scope Label','SWITCH([Selected Scenario], "baseline", "Uncertainty: ordinary row-level 90% empirical bands", "stress", "Uncertainty: no bands for May 1-7 stress rows", "Uncertainty: select one scenario")','', 'Forecast')
m('Forecast Assumption Label','SWITCH([Selected Scenario], "baseline", "Inventory assumption: no promotion / epidemic", "stress", "Inventory assumption: hypothetical 3.5x May 1-7; no stress order policy", "Select one scenario")','', 'Forecast')
m('Forecast Interval Rows',"VAR s=[Selected Scenario] RETURN IF(NOT ISBLANK(s),CALCULATE(COUNT('Forecast'[lo90]),KEEPFILTERS(TREATAS({s},'Forecast'[scenario]))))",integer,'Forecast')
m('Forecast Interval Row Share','DIVIDE([Forecast Interval Rows],[Forecast Rows])',pct,'Forecast')
for nm,col in [('Row Lower 90','lo90'),('Row Upper 90','hi90')]:
    m(nm,f"VAR s=[Selected Scenario] RETURN IF([Forecast Rows]=1, CALCULATE(SELECTEDVALUE('Forecast'[{col}]),KEEPFILTERS(TREATAS({{s}},'Forecast'[scenario]))))",dec,'Forecast',description='Only valid for one store-product-date-scenario row; not additive.')
# Model comparison: per model grouping, default selected winner for unfiltered cards, blank explicit multi-select.
m('Selected Evaluation Model',"IF(ISFILTERED('Backtest'[model]), SELECTEDVALUE('Backtest'[model]), \"Poisson scenario\")",'', 'Backtest', True)
for nm,col,fmt in [('Backtest Actual','Demand',integer),('Backtest Forecast','forecast',integer),('Absolute Error Units','Absolute Error',dec),('Signed Error Units','Signed Error',dec),('Squared Error Units','Squared Error',dec),('Covered Rows','covered',integer)]:
    m(nm,f"VAR k=[Selected Evaluation Model] RETURN IF(NOT ISBLANK(k),CALCULATE(SUM('Backtest'[{col}]),KEEPFILTERS('Backtest'[model]=k)))",fmt,'Backtest')
m('Backtest Rows',"VAR k=[Selected Evaluation Model] RETURN IF(NOT ISBLANK(k),CALCULATE(COUNTROWS('Backtest'),KEEPFILTERS('Backtest'[model]=k)))",integer,'Backtest')
m('WAPE','DIVIDE([Absolute Error Units], [Backtest Actual])',pct,'Backtest',description='Ratio of sums, computed in current model and dimensional filter context. No averaging of percentages.')
m('MAE','DIVIDE([Absolute Error Units], [Backtest Rows])',dec,'Backtest')
m('RMSE','SQRT(DIVIDE([Squared Error Units], [Backtest Rows]))',dec,'Backtest')
m('Bias','DIVIDE([Signed Error Units], [Backtest Actual])',pct,'Backtest')
m('R Squared',"VAR k=[Selected Evaluation Model] VAR n=[Backtest Rows] VAR s=[Backtest Actual] VAR sq=CALCULATE(SUMX('Backtest','Backtest'[Demand]*'Backtest'[Demand]),KEEPFILTERS('Backtest'[model]=k)) VAR sst=sq-DIVIDE(s*s,n) RETURN IF(NOT ISBLANK(k) && sst>0, 1-DIVIDE([Squared Error Units],sst))",'0.000','Backtest')
m('Interval Evaluated Rows',"VAR k=[Selected Evaluation Model] RETURN IF(k=\"Poisson scenario\", CALCULATE(COUNT('Backtest'[covered]),KEEPFILTERS('Backtest'[model]=k)))",integer,'Backtest')
m('Empirical Interval Coverage','DIVIDE([Covered Rows],[Interval Evaluated Rows])',pct,'Backtest')
m('Evaluation Model Label','"Model: " & COALESCE([Selected Evaluation Model],"select exactly one")','', 'Backtest')
m('Evaluation Origin Label',"VAR d=SELECTEDVALUE('Backtest'[origin]) RETURN IF(NOT ISBLANK(d),\"Forecast origin: \" & FORMAT(d,\"yyyy-mm-dd\"),\"Forecast origins: Sep 30, Nov 29, Jan 28\")",'', 'Backtest')
m('Evaluation Horizon Label',"VAR h=SELECTEDVALUE('Backtest'[horizon]) RETURN IF(NOT ISBLANK(h),\"Horizon: day \" & FORMAT(h,\"0\"),\"Horizon: fixed-origin days 1-60\")",'', 'Backtest')
# Decision snapshots baseline only; all totals guard scenario and latest available decision date.
m('Decision Date',"IF([Selected Scenario]=\"baseline\", MAX('Decision'[Snapshot Date]))",'yyyy-mm-dd','Inventory',True)
for nm,col in [('Closing On Hand','closing_on_hand'),('Forecast Lead Demand','forecast_lead_demand'),('Protection Demand','forecast_protection_demand'),('Decision Forecast 30D','forecast_30d_demand'),('Safety Stock','safety_stock'),('Target Inventory Position','order_up_to_scenario'),('Inventory Position Proxy','inventory_position_proxy'),('Indicative Order Gap','indicative_order_gap'),('Lead Time Risk Series','lead_time_risk')]:
    m(nm,f"VAR d=[Decision Date] RETURN IF(NOT ISBLANK(d),CALCULATE(SUM('Decision'[{col}]),KEEPFILTERS('Date'[Date]=d),KEEPFILTERS('Decision'[scenario]=\"baseline\")))",integer,'Inventory')
m('Below Target Series',"VAR d=[Decision Date] RETURN IF(NOT ISBLANK(d),CALCULATE(COUNTROWS('Decision'),KEEPFILTERS('Date'[Date]=d),KEEPFILTERS('Decision'[scenario]=\"baseline\"),KEEPFILTERS('Decision'[indicative_order_gap]>0)))",integer,'Inventory')
m('Decision Series',"VAR d=[Decision Date] RETURN IF(NOT ISBLANK(d),CALCULATE(COUNTROWS('Decision'),KEEPFILTERS('Date'[Date]=d),KEEPFILTERS('Decision'[scenario]=\"baseline\")))",integer,'Inventory')
m('Days of Supply Proxy','DIVIDE([Closing On Hand], DIVIDE([Decision Forecast 30D],30))',dec,'Inventory',description='Ratio of aggregate stock to aggregate daily forecast, not average individual days of supply.')
m('Protection Tests',"IF([Selected Scenario]=\"baseline\",COUNTROWS('Protection'))",integer,'Inventory')
m('Empirical Protection',"IF([Selected Scenario]=\"baseline\",DIVIDE(SUM('Protection'[protected]),[Protection Tests]))",pct,'Inventory')
m('Protection Target','IF([Selected Scenario]="baseline",0.95)',pct,'Inventory')
m('Decision Scope Label','SWITCH([Selected Scenario],"baseline","Baseline only | indicative gaps, not orders","stress","Stress: no validated replenishment policy; figures withheld","Select exactly one scenario")','', 'Inventory')
# Keep local parameter separate; user can edit in Power Query or use Set_Data_Folder.ps1 before opening.
model={'name':'RetailAnalyticsV2','compatibilityLevel':1600,'model':{'culture':'en-US','sourceQueryCulture':'en-US','defaultPowerBIDataSourceVersion':'powerBI_V3','discourageImplicitMeasures':True,'tables':modeltables,'relationships':relationships,'expressions':[{'name':'DataFolder','kind':'m','expression':'"C:\\RetailBI\\data" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]'}],'annotations':[{'name':'__PBI_TimeIntelligenceEnabled','value':'0'},{'name':'PBI_QueryOrder','value':json.dumps(['DataFolder']+list(tables)+['Metrics'])}]}}
write(modeldir/'model.bim',model)
S='https://developer.microsoft.com/json-schemas/fabric/'
write(modeldir/'definition.pbism',{'$schema':S+'item/semanticModel/definitionProperties/1.0.0/schema.json','version':'1.0','settings':{}})
write(root/'Retail.pbip',{'$schema':S+'pbip/pbipProperties/1.0.0/schema.json','version':'1.0','artifacts':[{'report':{'path':'Retail.Report'}}],'settings':{'enableAutoRecovery':True}})
write(reportdir/'definition.pbir',{'$schema':S+'item/report/definitionProperties/2.0.0/schema.json','version':'4.0','datasetReference':{'byPath':{'path':'../Retail.SemanticModel'}}})
D=S+'item/report/definition/'
write(definition/'version.json',{'$schema':D+'versionMetadata/1.0.0/schema.json','version':'2.0.0'})
write(definition/'report.json',{'$schema':D+'report/3.1.0/schema.json','themeCollection':{'baseTheme':{'name':'CY25SU12','reportVersionAtImport':{'visual':'2.5.0','report':'3.1.0','page':'2.3.0'},'type':'SharedResources'}},'resourcePackages':[{'name':'SharedResources','type':'SharedResources','items':[{'name':'CY25SU12','path':'BaseThemes/CY25SU12.json','type':'BaseTheme'}]}],'settings':{'defaultFilterActionIsDataFilter':True,'defaultDrillFilterOtherVisuals':True}})
# Report authoring: PBIR enhanced format, native visuals, measure-only quantitative bindings.
pages=[]; allvisuals=[]; p=None; vi=0

def lit(v):
    val=('true' if v else 'false') if isinstance(v,bool) else (str(v)+'D' if isinstance(v,(int,float)) else "'"+str(v).replace("'","''")+"'")
    return {'expr':{'Literal':{'Value':val}}}
def field(t,c):
    kind='Measure' if t=='Metrics' and c in measures else 'Column'; assert c in (measures if kind=='Measure' else columns[t]),(t,c)
    return {kind:{'Expression':{'SourceRef':{'Entity':t}},'Property':c}}
def proj(t,c): return {'field':field(t,c),'queryRef':t+'.'+c,'active':True}
def visual(kind,x,y,w,h,title=None,roles=None,objects=None,sort=None):
    global vi
    vi+=1; name=uuid.uuid5(uuid.NAMESPACE_URL,p+str(vi)).hex[:20]; v={'visualType':kind,'drillFilterOtherVisuals':True}
    if roles:
        v['query']={'queryState':{r:{'projections':[proj(t,c) for t,c in fs]} for r,fs in roles.items()}}
        if sort:
            t,c,direction=sort; v['query']['sortDefinition']={'sort':[{'field':field(t,c),'direction':direction}]}
    if objects: v['objects']=objects
    if title: v['visualContainerObjects']={'title':[{'properties':{'show':lit(True),'text':lit(title)}}]}
    o={'$schema':D+'visualContainer/2.7.0/schema.json','name':name,'position':{'x':x,'y':y,'z':vi*10,'width':w,'height':h,'tabOrder':vi*10},'visual':v}
    assert x>=0 and y>=0 and x+w<=1280 and y+h<=800
    write(definition/'pages'/p/'visuals'/name/'visual.json',o); allvisuals.append(o)

def text(x,y,w,h,value,size=12,bold=False,color='#26374A'):
    visual('textbox',x,y,w,h,objects={'general':[{'properties':{'paragraphs':[{'textRuns':[{'value':value,'textStyle':{'fontFamily':'Segoe UI','fontSize':str(size)+'pt','fontWeight':'bold' if bold else 'normal','color':color}}]}]}}]})
def card(x,y,w,h,n,title=None): visual('cardVisual',x,y,w,h,title,{'Data':[('Metrics',n)]})
def slicer(x,y,w,h,t,c,single=False):
    obj={'data':[{'properties':{'mode':lit('Dropdown')}}], 'selection':[{'properties':{'singleSelect':lit(single),'selectAllCheckboxEnabled':lit(False)}}]}
    visual('slicer',x,y,w,h,None,{'Values':[(t,c)]},obj)
def chart(kind,x,y,w,h,title,t,c,ms,sort=None): visual(kind,x,y,w,h,title,{'Category':[(t,c)],'Y':[('Metrics',n) for n in ms]},sort=sort)
def table(x,y,w,h,title,fields,sort=None): visual('tableEx',x,y,w,h,title,{'Values':fields},sort=sort)
def begin(num,title,subtitle):
    global p
    p=uuid.uuid5(uuid.NAMESPACE_URL,'RetailBI'+str(num)).hex[:20]; pages.append(p); write(definition/'pages'/p/'page.json',{'$schema':D+'page/2.1.0/schema.json','name':p,'displayName':f'{num:02d} | {title}','displayOption':'FitToPage','height':800,'width':1280})
    text(16,8,1248,42,f'{num:02d}  /  {title}',23,True,'#142C45'); text(16,52,1248,36,subtitle,11)
def dims(y=100):
    slicer(16,y,240,74,'Store','Store ID'); slicer(266,y,240,74,'Product','Category'); slicer(516,y,240,74,'Product','Product ID')

def cards(y,names):
    w=(1248-(len(names)-1)*10)//len(names)
    for i,n in enumerate(names): card(16+i*(w+10),y,w,102,n)

begin(1,'Executive overview','Historical synthetic retail | Jan 2022-Mar 2024 | Demand is latent; sales are inventory constrained.')
dims(); slicer(766,100,240,74,'Date','Year Month'); text(1018,100,246,74,'Stock = last available date within selected period. No sums across dates.',11)
cards(184,['Demand Units','Sales Units','Lost Units','Fulfilment Rate','Stockout Rate','Ending Stock'])
card(16,292,430,56,'Stock Snapshot Label')
chart('lineChart',16,354,790,300,'Monthly demand and fulfilled sales','Date','Year Month',['Demand Units','Sales Units'],('Date','Year Month','Ascending'))
chart('clusteredBarChart',816,354,448,300,'Lost units by category','Product','Category',['Lost Units'],('Metrics','Lost Units','Descending'))
text(16,666,1248,75,'Model: historical actuals | Horizon: not applicable | Scenario: historical | Forecast origin: not applicable | Uncertainty scope: observed synthetic values | Inventory assumption: ending stock snapshot, not receipts or inventory flow.',11)
begin(2,'Campaign performance','Historical actuals | Failed campaigns were understocked, not demand-generation failures.')
dims(); slicer(766,100,240,74,'Date','Year Month'); slicer(1016,100,248,74,'Historical','Campaign Planning')
cards(184,['Promotional Demand','Promotional Lost Units','Understocked Campaign Lost Units','Understocked Share of Lost Demand'])
chart('clusteredBarChart',16,296,620,337,'Demand, sales and lost units by campaign group','Historical','Campaign Planning',['Demand Units','Sales Units','Lost Units'])
table(646,296,618,337,'Campaign detail',[('Historical','Campaign Display'),('Metrics','Demand Units'),('Metrics','Sales Units'),('Metrics','Lost Units'),('Metrics','Lost Demand Share'),('Metrics','Stockout Rate')],('Metrics','Lost Units','Descending'))
text(16,646,1248,94,'Model: historical actuals | Horizon: observed events | Scenario: historical | Forecast origin: N/A | Uncertainty scope: descriptive historical comparison, not causal uplift | Inventory assumption: historical lost units do not equal an advance order quantity.',11)
begin(3,'Demand outlook','Conditional 60-day simulation | Choose one scenario; cleared selection defaults to baseline. No simultaneous scenario totals.')
dims(); slicer(766,100,240,74,'Scenario','Scenario',True); slicer(1016,100,248,74,'Forecast','horizon')
cards(184,['Forecast Demand','Forecast Days','Forecast Interval Rows','Scenario Label'])
chart('lineChart',16,296,790,278,'Daily demand forecast — selected scenario','Date','Date',['Forecast Demand'],('Date','Date','Ascending'))
chart('clusteredBarChart',816,296,448,278,'Demand by category','Product','Category',['Forecast Demand'],('Metrics','Forecast Demand','Descending'))
text(16,584,1248,50,'Model: Poisson scenario | Horizon: 60 days, Apr 1-May 30, 2024 | Forecast origin: Mar 31, 2024 | Inventory assumption: no orders inferred from demand forecast.',11)
card(16,640,1248,62,'Forecast Scope Label'); card(16,710,1248,70,'Forecast Assumption Label')
begin(4,'Forecast accuracy','Held-out fixed-origin test | 3 origins, 60 days each | Recorded event flags assumed known for scenario-aware models.')
dims(); slicer(766,100,240,74,'Backtest','model',True); slicer(1016,100,248,74,'Backtest','origin')
cards(184,['WAPE','MAE','RMSE','Bias','Empirical Interval Coverage'])
chart('clusteredBarChart',16,296,605,285,'WAPE by model (ratio of sums)','Backtest','model',['WAPE'],('Metrics','WAPE','Ascending'))
chart('lineChart',631,296,633,285,'Actual vs forecast — selected model','Date','Date',['Backtest Actual','Backtest Forecast'],('Date','Date','Ascending'))
card(16,592,410,65,'Evaluation Model Label'); card(436,592,410,65,'Evaluation Origin Label'); card(856,592,408,65,'Evaluation Horizon Label')
text(16,668,1248,112,'Scenario: historical held-out evaluation, not future baseline/stress | Uncertainty scope: ordinary Poisson rows only; nominal 90%, observed 88.10% overall. Model comparison uses each model separately; cleared model selection defaults to Poisson for cards. Inventory assumption: demand accuracy, not actual fill rate.',11)
begin(5,'Inventory decision support','Snapshot Mar 31, 2024 | Baseline only; stress hides orders. Attention flag filters decision rows, not protection tests.')
dims(); slicer(766,100,240,74,'Scenario','Scenario',True); slicer(1016,100,248,74,'Decision','attention_flag')
cards(184,['Closing On Hand','Indicative Order Gap','Below Target Series','Lead Time Risk Series','Empirical Protection'])
table(16,296,780,338,'Store-product priority (indicative gaps)',[('Store','Store ID'),('Product','Product ID'),('Metrics','Closing On Hand'),('Metrics','Days of Supply Proxy'),('Metrics','Safety Stock'),('Metrics','Indicative Order Gap'),('Metrics','Lead Time Risk Series')],('Metrics','Indicative Order Gap','Descending'))
chart('clusteredBarChart',806,296,458,338,'Protection coverage vs 95% target','Product','Category',['Empirical Protection','Protection Target'])
card(16,644,1248,54,'Decision Scope Label')
text(16,704,1248,78,'Model: Poisson scenario | Horizon: 5-day lead + 7-day review = 12-day protection | Forecast origin: 2024-03-31 | Scenario: see selector | Uncertainty scope: empirical cumulative-error proxy; 86% vs 95% target overall | Inventory assumption: inbound and backorders zero; not verified purchase orders.',10)
write(definition/'pages'/'pages.json',{'$schema':D+'pagesMetadata/1.0.0/schema.json','pageOrder':pages,'activePageName':pages[0]})
# Validation: recompute additive primitives and nonadditive semantics independent of DAX runtime.
checks={}; expected={}
expected['history']={'rows':len(hist),'demand':int(hist.Demand.sum()),'sales':int(hist['Units Sold'].sum()),'lost':int(hist['Lost Demand'].sum()),'stockouts':int(hist['Stockout Flag'].sum()),'ending_stock':int(hist.loc[hist.Date.eq(hist.Date.max()),'Inventory Level'].sum()),'all_dates_stock_sum_NOT_KPI':int(hist['Inventory Level'].sum())}
assert expected['history']['ending_stock']==24656 and expected['history']['all_dates_stock_sum_NOT_KPI']!=24656
expected['ending_stock_feb_2024']=int(hist.loc[hist.Date.eq('2024-02-29'),'Inventory Level'].sum())
expected['scenarios']={s:{'rows':len(g),'demand':float(g.forecast.sum()),'interval_rows':int(g.lo90.count())} for s,g in f.groupby('scenario')}
assert np.isclose(expected['scenarios']['baseline']['demand'],181991.9226,atol=.01) and expected['scenarios']['stress']['interval_rows']==5300
assert expected['scenarios']['baseline']['interval_rows']==6000
expected['models']={k:{'rows':len(g),'actual':float(g.Demand.sum()),'abs_error':float(g['Absolute Error'].sum()),'wape':float(g['Absolute Error'].sum()/g.Demand.sum()),'mae':float(g['Absolute Error'].mean()),'rmse':float(np.sqrt(g['Squared Error'].mean())),'bias':float(g['Signed Error'].sum()/g.Demand.sum())} for k,g in bt.groupby('model')}
metrics=read('model_metrics'); assert all(np.isclose(expected['models'][r.model]['wape'],r.WAPE) for r in metrics.itertuples())
# Unequal denominators: sum-of-sums must reconcile across category; simple mean of group WAPEs is wrong.
win=bt[bt.model.eq('Poisson scenario')].merge(product,on='Product ID'); bycat=win.groupby('Category').agg(abs_error=('Absolute Error','sum'),actual=('Demand','sum')); weighted=bycat.abs_error.sum()/bycat.actual.sum(); unweighted=(bycat.abs_error/bycat.actual).mean(); assert np.isclose(weighted,expected['models']['Poisson scenario']['wape']) and not np.isclose(weighted,unweighted)
expected['wape_weighting_test']={'weighted':float(weighted),'unweighted_category_mean_INVALID':float(unweighted)}
expected['interval_coverage']=float(win.covered.mean()); expected['decision']={'rows':len(inv),'stock':int(inv.closing_on_hand.sum()),'order_gap':int(inv.indicative_order_gap.sum()),'below_target':int(inv.indicative_order_gap.gt(0).sum()),'lead_risk':int(inv.lead_time_risk.sum()),'protection':float(prot.protected.mean())}
assert expected['decision']=={'rows':100,'stock':24656,'order_gap':13534,'below_target':98,'lead_risk':9,'protection':.86}
expected['protection_by_category']={k:float(g.protected.mean()) for k,g in prot.merge(product,on='Product ID').groupby('Category')}
assert len(relationships)==15 and all(r['toTable'] in ['Date','Store','Product'] and r['fromTable'] in visible and r['crossFilteringBehavior']=='oneDirection' for r in relationships)
# Layout/binding validation already performed during construction. Check each quantitative field is explicit measure.
for v in allvisuals:
    for role,rs in v['visual'].get('query',{}).get('queryState',{}).items():
        for pr in rs['projections']:
            if role=='Y' or v['visual']['visualType']=='cardVisual': assert 'Measure' in pr['field']
assert len(pages)==5
write(root/'validation_reference.json',{'status':'PASS: independent data and static definition checks; native Desktop validation pending','source_hashes':{'raw':sha(a.raw),**{n:sha(a.forecast_dir/(n+'.csv')) for n in ['forecasts','forecast_campaign_stress','decision_support_store_product','backtest_predictions','selected_test_intervals','inventory_protection_predictions']}},'tables':file_manifest,'relationships':len(relationships),'pages':len(pages),'visuals':len(allvisuals),'measures':len(measures),'expected':expected})
# DAX library and relationship documentation generated from exact model.
(root/'measures.dax').write_text('\n\n'.join(v['name']+' =\n'+v['expression'] for v in measuretable['measures'])+'\n',encoding='utf-8')
pd.DataFrame(relationships).to_csv(root/'relationships.csv',index=False)
write(root/'retail_theme.json',{'name':'Retail Analytics | Slate and Teal','dataColors':['#247D85','#547CA0','#D67A4A','#A5AAB4','#785C98','#B3A25F'],'background':'#F5F7FA','foreground':'#172B40','tableAccent':'#247D85'})
# Local authored theme resource; not a copy of the Microsoft built-in theme.
write(reportdir/'StaticResources'/'SharedResources'/'BaseThemes'/'CY25SU12.json', {'name':'CY25SU12','dataColors':['#247D85','#547CA0','#D67A4A','#A5AAB4','#785C98','#B3A25F'],'background':'#F5F7FA','foreground':'#172B40','tableAccent':'#247D85'})
for folder,typ in [(reportdir,'Report'),(modeldir,'SemanticModel')]:
    write(folder/'.platform',{'$schema':S+'gitIntegration/platformProperties/2.0.0/schema.json','metadata':{'type':typ,'displayName':'Retail Analytics v2'},'config':{'version':'2.0','logicalId':str(uuid.uuid5(uuid.NAMESPACE_URL,'RetailBI-'+typ))}})
(root/'.gitignore').write_text('**/.pbi/localSettings.json\n**/.pbi/cache.abf\n',encoding='utf-8')
print(json.dumps({'tables':file_manifest,'visuals':len(allvisuals),'measures':len(measures),'expected':expected},indent=2))
