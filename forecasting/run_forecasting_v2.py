"""Retail v2: fixed-origin forecasting, calibrated uncertainty and inventory scenarios."""
import argparse, hashlib, json, zipfile, platform
from pathlib import Path
import numpy as np
import pandas as pd
import sklearn, lightgbm as lgb
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import PoissonRegressor
from sklearn.metrics import r2_score
import joblib
K=['Store ID','Product ID']; D='Date'; Y='Demand'; SC=['Promotion','Epidemic']; L=[1,7,14,30]; W=[7,14,30]
H=[f'demand_lag_{i}' for i in L]+[f'demand_roll_mean_{i}' for i in W]+['demand_roll_std_7']
CAT=K+['Category','Region','Seasonality','DayOfWeek','Month']; CAL=CAT+['IsWeekend']
TRAIN='2022-12-31'; VAL='2023-04-30'; CALEND='2023-09-30'; END=pd.Timestamp('2024-03-31')
NAMES=['Naive','Seasonal naive','Trailing 30D mean','Weekday mean 8W','LightGBM calendar+lags','LightGBM scenario+lags','Poisson scenario']
LEAD=5; REVIEW=7; PROTECT=12

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def season(m): return {12:'Winter',1:'Winter',2:'Winter',3:'Spring',4:'Spring',5:'Spring',6:'Summer',7:'Summer',8:'Summer',9:'Fall',10:'Fall',11:'Fall'}[m]
def load(baseline,raw):
    if zipfile.is_zipfile(baseline):
        with zipfile.ZipFile(baseline) as z:
            names=[n for n in z.namelist() if n.endswith('forecast_baseline_mysql.csv')]; assert len(names)==1
            b=pd.read_csv(z.open(names[0]),na_values=['NULL'],parse_dates=[D])
    else: b=pd.read_csv(baseline,na_values=['NULL'],parse_dates=[D])
    r=pd.read_csv(raw,parse_dates=[D]); k=K+[D]
    assert b.shape==(82100,34) and r.shape==(82100,20)
    assert not b.duplicated(k).any() and not r.duplicated(k).any()
    assert b.Missing_Record.eq(0).all() and b.Date_Gap_Flag.eq(0).all() and b.History_Ready_30D.sum()==79100
    assert b[D].min()==pd.Timestamp('2022-01-01') and b[D].max()==END
    assert b[Y].sum()==2754670 and b['Units Sold'].sum()==2717325 and r['Lost Demand'].sum()==37345
    assert b.groupby(K)[D].nunique().eq(821).all() and b.groupby(K).ngroups==100
    b=b.merge(r[k+['Category','Region','Seasonality',Y,'Units Sold']+SC+['Inventory Level','Lost Demand','Stockout Flag','Campaign Name']],on=k,suffixes=('','_raw'),validate='one_to_one')
    for c in ['Category','Region','Seasonality',Y,'Units Sold']: assert b[c].eq(b.pop(c+'_raw')).all(),c
    b=b.sort_values(K+[D]).reset_index(drop=True); g=b.groupby(K)[Y]
    for i in L: np.testing.assert_allclose(b[f'demand_lag_{i}'],g.shift(i),atol=1e-7,rtol=1e-9,equal_nan=True)
    for i in W: np.testing.assert_allclose(b[f'demand_roll_mean_{i}'],g.transform(lambda s:s.shift().rolling(i).mean()),atol=1e-7,rtol=1e-9,equal_nan=True)
    np.testing.assert_allclose(b['demand_roll_std_7'],g.transform(lambda s:s.shift().rolling(7).std()),atol=1e-7,rtol=1e-9,equal_nan=True)
    assert b.DayOfWeek.eq(b[D].dt.dayofweek).all() and b.Month.eq(b[D].dt.month).all() and b.Seasonality.eq(b.Month.map(season)).all()
    assert b.groupby(D)[SC].nunique().eq(1).all().all()
    return b
class Engine:
    def __init__(self,d):
        self.d=d; self.series=d[K+['Category','Region']].drop_duplicates().sort_values(K).reset_index(drop=True); assert len(self.series)==100
        self.dates=pd.DatetimeIndex(sorted(d[D].unique())); self.actual=d.pivot(index=D,columns=K,values=Y).reindex(columns=pd.MultiIndex.from_frame(self.series[K])).to_numpy(float)
        self.schedule=d.groupby(D)[SC].first(); self.categories={c:sorted(d[c].unique()) for c in CAT}
        self.categories.update(Seasonality=['Fall','Spring','Summer','Winter'],DayOfWeek=list(range(7)),Month=list(range(1,13)))
    def lx(self,f,scenario):
        x=f[CAL+H+(SC if scenario else [])].copy()
        for c in CAT: x[c]=pd.Categorical(x[c],categories=self.categories[c])
        return x
    @staticmethod
    def px(f):
        return pd.DataFrame({'series':f['Store ID'].astype(str)+'|'+f['Product ID'].astype(str),'category_season':f.Category.astype(str)+'|'+f.Seasonality.astype(str),'weekday':f.DayOfWeek.astype(str),'category_epidemic':f.Category.astype(str)+'|'+f.Epidemic.astype(str),'Promotion':f.Promotion.astype(float)})
    def fit(self,cutoff,names):
        tr=self.d[(self.d[D]<=pd.Timestamp(cutoff))&self.d.History_Ready_30D.eq(1)]; out={}
        for n in names:
            if n.startswith('LightGBM'):
                m=lgb.LGBMRegressor(objective='regression_l1',n_estimators=250,learning_rate=.05,num_leaves=31,min_child_samples=80,reg_lambda=2,random_state=42,n_jobs=2,verbosity=-1,deterministic=True,force_col_wise=True)
                m.fit(self.lx(tr,'scenario' in n),tr[Y]); out[n]=m
            elif n=='Poisson scenario':
                enc=ColumnTransformer([('cat',OneHotEncoder(handle_unknown='ignore'),['series','category_season','weekday','category_epidemic'])],remainder='passthrough')
                m=make_pipeline(enc,PoissonRegressor(alpha=.0001,max_iter=1000,tol=1e-7)); m.fit(self.px(tr),tr[Y]); out[n]=m
        return out
    def pred(self,n,m,f): return np.maximum(0,m.predict(self.px(f) if n=='Poisson scenario' else self.lx(f,'scenario' in n)))
    def forecast(self,n,models,origin,horizon,scenario='historical'):
        origin=pd.Timestamp(origin); pos=self.dates.get_loc(origin); hist=self.actual[:pos+1]; dates=pd.date_range(origin+pd.Timedelta(days=1),periods=horizon)
        if isinstance(scenario,pd.DataFrame): flags=scenario.reindex(dates)[SC].to_numpy(int)
        elif scenario=='historical': flags=self.schedule.loc[dates,SC].to_numpy(int)
        else: flags=np.zeros((horizon,2),int)
        f=pd.concat([self.series]*horizon,ignore_index=True); f[D]=np.repeat(dates,100); f['Seasonality']=f[D].dt.month.map(season); f['DayOfWeek']=f[D].dt.dayofweek; f['Month']=f[D].dt.month; f['IsWeekend']=f.DayOfWeek.ge(5).astype(int); f[SC]=np.repeat(flags,100,axis=0)
        if n=='Poisson scenario': p=self.pred(n,models[n],f).reshape(horizon,100)
        elif n=='Naive': p=np.tile(hist[-1],(horizon,1))
        elif n=='Seasonal naive': p=np.tile(hist[-7:],(int(np.ceil(horizon/7)),1))[:horizon]
        elif n=='Trailing 30D mean': p=np.tile(hist[-30:].mean(axis=0),(horizon,1))
        elif n=='Weekday mean 8W':
            past=self.dates[:pos+1][-56:]; p=np.stack([hist[-56:][past.dayofweek==d.dayofweek].mean(axis=0) for d in dates])
        else:
            ps=[]; rolling=hist[-30:].copy()
            for i in range(horizon):
                row=f.iloc[i*100:(i+1)*100].copy()
                for j in L: row[f'demand_lag_{j}']=rolling[-j]
                for j in W: row[f'demand_roll_mean_{j}']=rolling[-j:].mean(axis=0)
                row['demand_roll_std_7']=rolling[-7:].std(axis=0,ddof=1)
                q=self.pred(n,models[n],row); ps.append(q); rolling=np.vstack([rolling[1:],q])
            p=np.stack(ps)
        f['forecast']=p.ravel(); f['origin']=origin; f['horizon']=np.repeat(np.arange(1,horizon+1),100); f['model']=n
        return f[[D]+K+['Category']+SC+['origin','horizon','model','forecast']]
    def evaluate(self,models,origins,horizon,names,phase):
        f=pd.concat([self.forecast(n,models,o,horizon) for o in origins for n in names],ignore_index=True).merge(self.d[[D]+K+[Y,'Campaign Name']],on=[D]+K,validate='many_to_one'); f['phase']=phase; return f

def metrics(f):
    a=f[Y].to_numpy(); p=f.forecast.to_numpy(); e=p-a
    return dict(n=len(f),MAE=np.abs(e).mean(),RMSE=np.sqrt(np.mean(e**2)),R2=r2_score(a,p),WAPE=np.abs(e).sum()/a.sum(),Bias=e.sum()/a.sum(),actual_demand=a.sum(),forecast_demand=p.sum())
def summary(f,by): return pd.DataFrame([{**dict(zip(by,k if isinstance(k,tuple) else (k,))),**metrics(g)} for k,g in f.groupby(by,sort=False,observed=True,dropna=False)])
def regime(f):
    f=f.copy(); f['regime']=np.select([f.Promotion.eq(1),f.Epidemic.eq(1)],['Campaign','Epidemic'],default='Ordinary'); return f
def band(h): return pd.cut(h,[0,7,14,30,60],labels=['1-7','8-14','15-30','31-60'])
def calibrate(f):
    c=regime(f); c=c[c.regime.eq('Ordinary')].copy(); c['band']=band(c.horizon); c['error']=c[Y]-c.forecast
    return c.groupby(['Category','band'],observed=True).error.agg(n='size',lo=lambda x:x.quantile(.05),hi=lambda x:x.quantile(.95)).reset_index()
def intervals(f,t):
    f=regime(f); f['band']=band(f.horizon); f=f.merge(t,on=['Category','band'],validate='many_to_one'); ordinary=f.regime.eq('Ordinary'); f['lo90']=np.where(ordinary,np.maximum(0,f.forecast+f.lo),np.nan); f['hi90']=np.where(ordinary,np.maximum(f.lo90,f.forecast+f.hi),np.nan); return f.drop(columns=['n','lo','hi'])
def protection(f):
    f=f[f.horizon<=PROTECT].copy(); f['error']=f[Y]-f.forecast
    z=f.groupby(['origin']+K+['Category']).agg(days=('horizon','size'),actual=(Y,'sum'),pred=('forecast','sum'),error=('error','sum'),promo=('Promotion','max'),epidemic=('Epidemic','max')).reset_index()
    return z[z.days.eq(PROTECT)&z.promo.eq(0)&z.epidemic.eq(0)]
def main(a):
    out=Path(a.out); out.mkdir(parents=True,exist_ok=True)
    def save(f,n): f.to_csv(out/(n+'.csv'),index=False)
    d=load(a.baseline,a.raw); e=Engine(d); print('SQL baseline and eight historical features verified',flush=True)
    fits=e.fit(TRAIN,NAMES); val=e.evaluate(fits,['2022-12-31','2023-03-01'],60,NAMES,'validation'); vm=summary(val,['model']).sort_values('WAPE'); save(vm,'validation_metrics'); save(val,'validation_predictions'); winner=vm.iloc[0].model; print(vm.to_string(index=False),flush=True)
    fits=e.fit(VAL,NAMES); origins=pd.date_range('2023-04-30','2023-07-31',freq='14D'); c=e.evaluate(fits,origins,60,[winner],'calibration'); save(c,'calibration_predictions'); t=calibrate(c); save(t,'interval_calibration')
    test_origins=['2023-09-30','2023-11-29','2024-01-28']; test=regime(e.evaluate(fits,test_origins,60,NAMES,'test')); test['horizon_band']=band(test.horizon)
    for by,n in [(['model'],'model_metrics'),(['model','regime'],'metrics_by_regime'),(['model','horizon_band'],'metrics_by_horizon'),(['model','origin'],'metrics_by_origin'),(['model','Category'],'metrics_by_category')]: save(summary(test,by).sort_values('WAPE'),n)
    save(test,'backtest_predictions'); print('Test metrics\n',summary(test,['model']).sort_values('WAPE').to_string(index=False),flush=True)
    one=d[d[D]>pd.Timestamp(CALEND)].copy(); fs=[]
    for n in NAMES:
        x=one[[D]+K+['Category']+SC+[Y]].copy(); x['model']=n
        if n=='Naive': p=one.demand_lag_1
        elif n=='Seasonal naive': p=one.demand_lag_7
        elif n=='Trailing 30D mean': p=one.demand_roll_mean_30
        elif n=='Weekday mean 8W': p=(sum(d.groupby(K)[Y].shift(j) for j in range(7,57,7))/8).loc[one.index]
        else: p=e.pred(n,fits[n],one)
        x['forecast']=np.asarray(p); fs.append(x)
    save(summary(pd.concat(fs),['model']),'one_step_metrics')
    events=e.evaluate(fits,['2023-10-09','2023-11-23'],7,NAMES,'campaign_stress'); save(summary(events,['model','Campaign Name']),'campaign_backtest_metrics'); save(events,'campaign_backtest_predictions')
    ti=intervals(test[test.model.eq(winner)],t); ti['covered']=np.where(ti.lo90.notna(),(ti[Y]>=ti.lo90)&(ti[Y]<=ti.hi90),np.nan); ti['width']=ti.hi90-ti.lo90; save(ti,'selected_test_intervals'); save(ti[ti.lo90.notna()].groupby(['Category','band'],observed=True).agg(n=('covered','size'),coverage=('covered','mean'),mean_width=('width','mean')).reset_index(),'interval_test_coverage')
    pc=protection(e.evaluate(fits,pd.date_range('2023-04-30','2023-09-17',freq='7D'),PROTECT,[winner],'planning_calibration')); reserve=pc.groupby('Category').error.agg(n='size',safety_stock=lambda s:max(0.,s.quantile(.95))).reset_index(); save(reserve,'safety_stock_calibration')
    pt=protection(e.evaluate(fits,pd.date_range('2023-09-30','2024-03-19',freq='7D'),PROTECT,[winner],'planning_test')).merge(reserve,on='Category'); pt['protected']=pt.actual<=pt.pred+pt.safety_stock; save(pt,'inventory_protection_predictions'); save(pt.groupby('Category').agg(n=('protected','size'),empirical_protection=('protected','mean')).reset_index(),'inventory_protection_backtest')
    final=e.fit(END,[winner]); joblib.dump({'model_name':winner,'model':final.get(winner),'categories':e.categories,'training_end':str(END.date())},out/'selected_model.joblib')
    base=intervals(e.forecast(winner,final,END,60,'none'),t); base['scenario']='Ordinary: no promotion or epidemic'; save(base,'forecasts')
    stress=base.copy(); mask=stress[D].between('2024-05-01','2024-05-07'); stress.loc[mask,'forecast']*=3.5; stress.loc[mask,'Promotion']=1; stress.loc[mask,'regime']='Campaign'; stress.loc[mask,['lo90','hi90']]=np.nan; stress['scenario']='Hypothetical 3.5x demand May 1-7'; save(stress,'forecast_campaign_stress')
    if winner in ['Poisson scenario','LightGBM scenario+lags']:
        sc=pd.DataFrame(0,index=pd.date_range('2024-04-01',periods=60),columns=SC); sc.loc['2024-05-01':'2024-05-07','Promotion']=1; sf=e.forecast(winner,final,END,60,sc); sf['scenario']='Learned generic promotion May 1-7'; save(sf,'forecast_learned_campaign_scenario')
    recent=d[d[D]>END-pd.Timedelta(days=30)].groupby(K).agg(recent_30d_demand=(Y,'sum'),recent_30d_sales=('Units Sold','sum'),recent_30d_lost=('Lost Demand','sum'),avg_closing_inventory=('Inventory Level','mean'),recent_stockout_rows=('Stockout Flag','sum')).reset_index()
    hist=d.groupby(K).agg(historical_stockout_rows=('Stockout Flag','sum'),historical_lost_units=('Lost Demand','sum'),historical_rows=(Y,'size')).reset_index(); latest=d[d[D].eq(END)][K+['Category','Region','Inventory Level']].rename(columns={'Inventory Level':'closing_on_hand'}); f=base.groupby(K).forecast.sum().rename('forecast_60d_demand').reset_index()
    for days,n in [(LEAD,'forecast_lead_demand'),(PROTECT,'forecast_protection_demand'),(30,'forecast_30d_demand')]: f=f.merge(base[base.horizon<=days].groupby(K).forecast.sum().rename(n).reset_index(),on=K)
    ds=latest.merge(recent,on=K).merge(hist,on=K).merge(f,on=K).merge(reserve[['Category','safety_stock']],on='Category'); ds['assumed_inbound']=0; ds['assumed_backorders']=0; ds['inventory_position_proxy']=ds.closing_on_hand; ds['days_supply_proxy']=ds.closing_on_hand/(ds.forecast_30d_demand/30).replace(0,np.nan); ds['forecast_gap_30d']=ds.forecast_30d_demand-ds.recent_30d_demand; ds['order_up_to_scenario']=np.ceil(ds.forecast_protection_demand+ds.safety_stock).astype(int); ds['indicative_order_gap']=np.maximum(0,ds.order_up_to_scenario-ds.inventory_position_proxy).astype(int); ds['lead_time_risk']=ds.closing_on_hand<ds.forecast_lead_demand; ds['excess_30d_exposure']=ds.closing_on_hand>ds.forecast_30d_demand; ds['historical_stockout_rate']=ds.historical_stockout_rows/ds.historical_rows; ds['recurring_stockout']=ds.recent_stockout_rows>=2; ds['high_lost_contribution']=ds.historical_lost_units>=ds.historical_lost_units.quantile(.9); ds['attention_flag']=np.select([ds.lead_time_risk,ds.indicative_order_gap.gt(0),ds.excess_30d_exposure,ds.recurring_stockout,ds.high_lost_contribution,ds.forecast_gap_30d.gt(0)],['LEAD_TIME_RISK','BELOW_TARGET','EXCESS_30D','RECURRING_STOCKOUT','HIGH_HISTORICAL_LOSS','DEMAND_RISING'],default='MONITOR'); save(ds,'decision_support_store_product')
    product=ds.groupby(['Product ID','Category']).agg(closing_on_hand=('closing_on_hand','sum'),recent_30d_demand=('recent_30d_demand','sum'),recent_30d_sales=('recent_30d_sales','sum'),recent_30d_lost=('recent_30d_lost','sum'),avg_total_daily_closing_inventory=('avg_closing_inventory','sum'),forecast_30d_demand=('forecast_30d_demand','sum'),forecast_60d_demand=('forecast_60d_demand','sum'),indicative_order_gap=('indicative_order_gap','sum'),lead_risk_stores=('lead_time_risk','sum'),historical_stockout_rows=('historical_stockout_rows','sum'),historical_rows=('historical_rows','sum'),historical_lost_units=('historical_lost_units','sum')).reset_index(); product['days_supply_proxy']=product.closing_on_hand/(product.forecast_30d_demand/30).replace(0,np.nan); product['forecast_gap_30d']=product.forecast_30d_demand-product.recent_30d_demand; product['historical_stockout_rate']=product.historical_stockout_rows/product.historical_rows; save(product,'decision_support')
    imp=[]
    for n,m in fits.items():
        if n.startswith('LightGBM'): imp.extend({'model':n,'feature':x,'gain':v} for x,v in zip(m.booster_.feature_name(),m.booster_.feature_importance('gain')))
    save(pd.DataFrame(imp).sort_values(['model','gain'],ascending=[True,False]),'feature_importance')
    meta=dict(winner=winner,selection_metric='validation fixed-origin WAPE; scenario flags assumed known',train_end=TRAIN,validation_end=VAL,calibration_end=CALEND,test_end=str(END.date()),test_fit_end=VAL,test_origins=test_origins,calibration_origins=[str(x.date()) for x in origins],fixed_test_days=180,one_step_test_days=int(one[D].nunique()),forecast_start='2024-04-01',forecast_end='2024-05-30',baseline_sha256=sha(a.baseline),raw_sha256=sha(a.raw),seed=42,interval_nominal=.90,interval_method='ordinary category/horizon-band signed residual quantiles; overlapping origins; final refit not recalibrated',inventory_assumptions=dict(lead_days=LEAD,review_days=REVIEW,protection_days=PROTECT,target_cycle_service_proxy=.95,inbound=0,backorders=0),versions=dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,sklearn=sklearn.__version__,lightgbm=lgb.__version__))
    (out/'run_metadata.json').write_text(json.dumps(meta,indent=2)); print('DONE',winner,'interval coverage',ti.covered.mean(),'protection coverage',pt.protected.mean(),'forecast total',base.forecast.sum(),'order gap',ds.indicative_order_gap.sum(),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--baseline',required=True); p.add_argument('--raw',required=True); p.add_argument('--out',default='outputs'); main(p.parse_args())
