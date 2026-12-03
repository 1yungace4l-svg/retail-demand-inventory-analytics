"""Repair the supplied PBIR source. Run from project root; no source data changes."""
from pathlib import Path
import json, copy, hashlib, uuid
R=Path(__file__).resolve().parent
P=R/'Retail.Report/definition/pages'
NAVY='#142C45'; TEAL='#087F7A'; INK='#243B53'; MUTED='#52677B'; BG='#EFF3F7'; WHITE='#FFFFFF'; BORDER='#D8E2EC'; AMBER='#FFF0DF'; MINT='#E0F3EF'; ORANGE='#A94C16'

def read(p): return json.loads(p.read_text(encoding='utf-8'))
def write(p,j): p.write_text(json.dumps(j,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def lit(x):
    v=('true' if x else 'false') if isinstance(x,bool) else str(x)+'D' if isinstance(x,(float,int)) else "'"+str(x).replace("'","''")+"'"
    return {'expr':{'Literal':{'Value':v}}}
def color(x): return {'solid':{'color':lit(x)}}
def obj(**kw): return [{'properties':kw}]
def vco(v,title=None,bg=WHITE, title_size=12):
    o=v.setdefault('visualContainerObjects',{})
    o['background']=obj(show=lit(True),color=color(bg),transparency=lit(0))
    o['border']=obj(show=lit(True),color=color(BORDER))
    if title is not None: o['title']=obj(show=lit(True),text=lit(title),fontColor=color(MUTED),fontSize=lit(title_size),fontFamily=lit('Segoe UI'))
    return o

def textobj(v,txt,size=12,bold=False,c=INK):
    v['objects']={'general':[{'properties':{'paragraphs':[{'textRuns':[{'value':txt,'textStyle':{'fontFamily':'Segoe UI','fontSize':str(size)+'pt','fontWeight':'bold' if bold else 'normal','color':c}}]}]}}]}

def pos(j,x,y,w,h): j['position'].update(x=x,y=y,width=w,height=h)
def proj(j): return next(iter(j['visual']['query']['queryState'].values()))['projections'][0]
def prop(j):
    f=proj(j)['field']; return next(iter(f.values()))['Property']
def ent(j): return next(iter(proj(j)['field'].values()))['Expression']['SourceRef']['Entity']
def title(j):
    try: return j['visual']['visualContainerObjects']['title'][0]['properties']['text']['expr']['Literal']['Value'].strip("'")
    except KeyError: return ''

def card(j, caption, size=26, bg=WHITE, text=False):
    v=j['visual']; q=v['query']['queryState']; p=next(iter(q.values()))['projections'][0]; p['nativeQueryRef']=p['field']['Measure']['Property']; v['visualType']='card'; v['query']['queryState']={'Values':{'projections':[p]}}
    v['objects']={'labels':obj(color=color(INK),fontSize=lit(size),labelDisplayUnits=lit(0)), 'categoryLabels':obj(show=lit(False))}
    vco(v,caption,bg,11 if text else 12)

def layout_grid(items,x,y,w,h,gap=12):
    n=len(items)
    for i,j in enumerate(items):
        a=x+round(i*(w+gap)/n); b=x+round((i+1)*(w+gap)/n)-gap; pos(j,a,y,b-a,h)

def mktext(folder,template,key,x,y,w,h,txt,sz=12,bg=WHITE,c=INK,bold=False):
    j=copy.deepcopy(template); name=uuid.uuid5(uuid.NAMESPACE_URL,folder.name+'repair'+key).hex[:20]; j['name']=name; j['position']['z']=1000+len(list(folder.glob('visuals/*'))); j['position']['tabOrder']=j['position']['z']; pos(j,x,y,w,h); textobj(j['visual'],txt,sz,bold,c); vco(j['visual'],bg=bg); d=folder/'visuals'/name; d.mkdir(parents=True,exist_ok=True); write(d/'visual.json',j); return j

pages=read(P/'pages.json')['pageOrder']; report_names=['Overview','Campaigns','Demand outlook','Forecast accuracy','Inventory']
subtitles=[
'Synthetic retail data  |  Jan 2022 – Mar 2024  |  Historical actuals',
'Historical promotion demand and stock availability  |  Descriptive, not causal',
'Poisson scenario model  |  60 days: Apr 1 – May 30, 2024  |  Origin: Mar 31, 2024',
'Held-out demand forecasts  |  Three fixed origins, 60 days each  |  Conditional event flags',
'Poisson model  |  Origin: Mar 31, 2024  |  5-day lead + 7-day review = 12-day protection']
header_names=['Retail performance','Campaign performance','Demand outlook','Forecast accuracy','Inventory priorities']
meta=[
'Model: historical actuals  |  Scenario: historical  |  Forecast origin / horizon: N/A\nUncertainty: observed synthetic demand  |  Inventory: last available ending-stock snapshot, never a sum over dates.',
'Model: historical actuals  |  Scenario: historical  |  Forecast origin: N/A  |  Horizon: observed events\nUncertainty: descriptive comparison  |  Inventory: lost demand is not a purchase-order quantity.',
'Model: Poisson regression  |  Horizon: 60 days  |  Forecast origin: 2024-03-31\nScenario and uncertainty: see live labels above. Inventory: demand forecast only; no order inferred.',
'Scenario: held-out evaluation, not future baseline/stress.  |  Uncertainty: ordinary Poisson rows only; nominal 90%.\nInventory: demand forecast accuracy, not fill rate. Clearing model = Poisson for KPIs; ranking shows each model.',
'Model: Poisson regression  |  Forecast origin: 2024-03-31  |  Horizon: 12-day protection  |  Scenario: see selector\nUncertainty: cumulative-error coverage, not fill rate  |  Inventory: inbound and backorders assumed zero; gaps not approved orders.']
counts={}
for i,page in enumerate(pages):
    folder=P/page; pagej=read(folder/'page.json'); pagej['displayName']=report_names[i]; pagej['height']=800;pagej['width']=1280;pagej['objects']={'background':obj(color=color(BG),transparency=lit(0))};write(folder/'page.json',pagej)
    files={f:read(f) for f in folder.glob('visuals/*/visual.json')}; js=list(files.values());
    cards={prop(j):j for j in js if j['visual']['visualType'] in ('cardVisual','card')}; slicers=sorted([j for j in js if j['visual']['visualType']=='slicer'],key=lambda j:j['position']['x']); texts=sorted([j for j in js if j['visual']['visualType']=='textbox'],key=lambda j:j['position']['y']); charts=[j for j in js if j['visual']['visualType'] in ('lineChart','clusteredBarChart','tableEx')]
    # title strip, two independent textboxes to avoid clipped subtitle; native page tabs remain navigation.
    pos(texts[0],16,12,1248,46);textobj(texts[0]['visual'],header_names[i],24,True,WHITE);vco(texts[0]['visual'],bg=NAVY);texts[0]['visual']['visualContainerObjects']['border']=obj(show=lit(False))
    pos(texts[1],16,58,1248,36);textobj(texts[1]['visual'],subtitles[i],12,False,WHITE);vco(texts[1]['visual'],bg=NAVY);texts[1]['visual']['visualContainerObjects']['border']=obj(show=lit(False))
    # existing five/ four slicers: full-width, with explicit compact headings.
    layout_grid(slicers,16,106,1248,74)
    names={'Store ID':'Store','Product ID':'Product','Category':'Category','Year Month':'Month','Campaign Planning':'Campaign group','Scenario':'Scenario (All = baseline)','horizon':'Horizon day','model':'Model (All = Poisson KPIs)','origin':'Forecast origin','attention_flag':'Attention flag'}
    for j in slicers:
        v=j['visual']; pr=proj(j); pr['nativeQueryRef']=prop(j);vco(v,names[prop(j)],WHITE,11)
        # use title rather than duplicate built-in field header
        v['objects']['header']=obj(show=lit(False));
        if prop(j) in ('Scenario','model'):
            v['objects']['selection']=obj(singleSelect=lit(True),selectAllCheckboxEnabled=lit(False))
    # All card objects have a classic single-measure binding, explicit foreground and safe font.
    config=[
      [('Demand Units','Demand units',WHITE),('Sales Units','Units sold',WHITE),('Lost Units','Lost demand units',AMBER),('Fulfilment Rate','Fulfilment rate',MINT)],
      [('Promotional Demand','Promotional demand',WHITE),('Understocked Campaign Lost Units','Understocked losses',AMBER),('Understocked Share of Lost Demand','Share of all lost units',WHITE),('Promotional Lost Units','Promotional lost units',WHITE)],
      [('Forecast Demand','Forecast demand · units',MINT),('Forecast Days','Forecast days in view',WHITE),('Forecast Interval Rows','Rows with 90% bands',WHITE)],
      [('WAPE','WAPE · weighted error',MINT),('MAE','MAE · units',WHITE),('RMSE','RMSE · units',WHITE),('Bias','Forecast bias',WHITE),('Empirical Interval Coverage','90% interval coverage',AMBER)],
      [('Closing On Hand','Closing stock · units',WHITE),('Indicative Order Gap','Indicative gap · units',AMBER),('Below Target Series','Series below target',WHITE),('Lead Time Risk Series','Series at lead-time risk',AMBER),('Empirical Protection','Protection coverage',AMBER)]
    ][i]
    top=[cards[n] for n,_,_ in config];layout_grid(top,16,192,1248,96)
    for n,label,bg in config: card(cards[n],label,25 if len(top)<5 else 23,bg)
    # Core visuals occupy clear, non-overlapping middle row.
    ordered=sorted(charts,key=lambda j:j['position']['x']); leftw=[772,500,772,610,790][i]
    pos(ordered[0],16,300,leftw,300);pos(ordered[1],28+leftw,300,1248-leftw-12,300)
    charttitles=[['Monthly demand and units sold','Lost demand by category'],['Lost units by campaign group','Campaign detail'],['Daily forecast demand','Forecast demand by category'],['WAPE by model · lower is better','Actual and forecast demand'],['Store–product priorities','Protection coverage vs 95% target']][i]
    for j,ttl in zip(ordered,charttitles): vco(j['visual'],ttl,WHITE,13)
    if i==1:
        # Lost demand chart has one explicit measure, matching screenshot.
        j=ordered[0]; q=j['visual']['query']; q['queryState']['Y']['projections']=[p for p in q['queryState']['Y']['projections'] if p['field']['Measure']['Property']=='Lost Units'];q['sortDefinition']={'sort':[{'field':q['queryState']['Y']['projections'][0]['field'],'direction':'Descending'}]}
    # labels are kept live rather than replaced by static text. Larger metadata tiles.
    if i==0:
        bottom=[('Stockout Rate','Stockout rate',22),('Ending Stock','Ending stock · units',22),('Stock Snapshot Label','Stock snapshot date',14)]
        layout_grid([cards[n] for n,_,_ in bottom],16,612,1248,84)
        for n,l,s in bottom:card(cards[n],l,s,text=n.endswith('Label'))
        # Former extra header note becomes footer; original footer reused as explanation panel.
        extra=texts[2];pos(extra,16,708,1248,76);textobj(extra['visual'],meta[i],11,c=MUTED);vco(extra['visual'],bg=WHITE)
        for t in texts[3:]:
            # No redundant footer boxes: remove original duplicates.
            for f,j in list(files.items()):
                if j is t: f.unlink(); del files[f]; break
    elif i==1:
        footer=texts[-1];pos(footer,16,612,1248,172);textobj(footer['visual'], 'Campaign interpretation\nUnderstocked means demand was not fully served, not that the promotion failed to create demand.\n\n'+meta[i],12,c=INK);vco(footer['visual'],bg=WHITE)
    else:
        bottom={2:[('Scenario Label','Scenario in use',15),('Forecast Scope Label','Uncertainty scope',12),('Forecast Assumption Label','Scenario assumptions',12)],3:[('Evaluation Model Label','Model in use',14),('Evaluation Origin Label','Evaluation origins',13),('Evaluation Horizon Label','Evaluation horizon',13)],4:[('Decision Scope Label','Planning scope',15)]}[i]
        # wider label boxes for text, with ample space for the longest stress message.
        widths={2:[246,454,524],3:[334,474,416],4:[1248]}[i];x=16
        for (n,l,s),w in zip(bottom,widths):
            j=cards[n];pos(j,x,612,w,88);card(j,l,s,MINT if n=='Scenario Label' else AMBER if n=='Decision Scope Label' else WHITE,True);x+=w+12
        footer=texts[-1];pos(footer,16,712,1248,72);textobj(footer['visual'],meta[i],11,c=MUTED);vco(footer['visual'],bg=WHITE)
    # Recolor chart series via theme; explicit accent for single-measure loss charts.
    for j in charts:
        if ('Lost' in title(j)) and j['visual']['visualType']=='clusteredBarChart': j['visual'].setdefault('objects',{})['dataPoint']=obj(defaultColor=color(ORANGE))
    for f,j in files.items():write(f,j)
    counts[report_names[i]]=len(files)
# Update local theme and actual resource. Explicit card foreground prevents unreadable white-on-white labels.
theme={'name':'Retail Analytics | Navy and Teal','dataColors':[TEAL,NAVY,ORANGE,'#607C97','#786899','#A58B4D'],'background':BG,'foreground':INK,'tableAccent':TEAL}
write(R/'retail_theme.json',theme)
base=copy.deepcopy(theme);base['name']='CY25SU12';write(R/'Retail.Report/StaticResources/SharedResources/BaseThemes/CY25SU12.json',base)
# Leave all numerical DAX and relationships unchanged. Use a separate extraction path by default.
modelpath=R/'Retail.SemanticModel/model.bim'; m=read(modelpath)
for ex in m['model']['expressions']:
    if ex['name']=='DataFolder':ex['expression']='"C:\\RetailBI_Fixed\\data" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]'
write(modelpath,m)
# Static structural and layout tests.
measure_names={q['name'] for t in m['model']['tables'] for q in t.get('measures',[])}
card_count=0
for page in pages:
    f=P/page; vv=[read(p) for p in f.glob('visuals/*/visual.json')]
    for j in vv:
        z=j['position']; assert z['x']>=0 and z['y']>=0 and z['x']+z['width']<=1280 and z['y']+z['height']<=800,(f,j['name'],z)
        if j['visual']['visualType']=='card':
            card_count+=1; assert prop(j) in measure_names and 'Values' in j['visual']['query']['queryState']
        assert j['visual']['visualType']!='cardVisual'
    for a_idx,a in enumerate(vv):
        for b in vv[a_idx+1:]:
            x,y=a['position'],b['position']; assert not (min(x['x']+x['width'],y['x']+y['width'])>max(x['x'],y['x']) and min(x['y']+x['height'],y['y']+y['height'])>max(x['y'],y['y'])),(page,a['name'],b['name'])
assert len(m['model']['relationships'])==15 and all(r['toTable'] in ['Date','Store','Product'] for r in m['model']['relationships'])
print('Repaired',counts,'cards',card_count)
