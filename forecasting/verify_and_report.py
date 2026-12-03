"""Secondary diagnostics, safety-stock sensitivity, and reproducibility checks."""
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from run_forecasting_v2 import Engine, load, summary, protection, K, D, Y, VAL, END, sha

def main(a):
    p=Path(a.out); d=load(a.baseline,a.raw); e=Engine(d); meta=json.loads((p/'run_metadata.json').read_text()); winner=meta['winner']; fits=e.fit(VAL,[winner]);
    # Known scenario versus no scenario, identical event-start dates, same fitted model.
    frames=[]
    for origin in ['2023-10-09','2023-11-23']:
        for sc in ['historical','none']:
            f=e.forecast(winner,fits,origin,7,sc).merge(d[[D]+K+[Y,'Campaign Name']],on=[D]+K,validate='one_to_one'); f['scenario_information']='Recorded flags assumed known' if sc=='historical' else 'No-event flags'; frames.append(f)
    scenario=pd.concat(frames); summary(scenario,['Campaign Name','scenario_information']).to_csv(p/'campaign_scenario_information.csv',index=False)
    # Mutation test: changing actuals AFTER origin must not change fixed-origin predictions.
    names=[winner,'LightGBM scenario+lags']; models=e.fit(VAL,names)
    origin=pd.Timestamp('2023-09-30'); checks=[]
    for n in names:
        first=e.forecast(n,models,origin,14).forecast.to_numpy(); backup=e.actual.copy(); e.actual[e.dates>origin]+=9999
        second=e.forecast(n,models,origin,14).forecast.to_numpy(); e.actual=backup
        np.testing.assert_array_equal(first,second); checks.append({'model':n,'post_origin_actual_mutation':'PASS'})
    # Policy sensitivity: 2 or 5 day lead time + 7 day review. 95% and 99% residual quantiles.
    # Use same pre-test calibration and test origins as main pipeline, no retuning on test results.
    c=e.evaluate(fits,pd.date_range('2023-04-30','2023-09-17',freq='7D'),12,[winner],'planning_calibration')
    t=e.evaluate(fits,pd.date_range('2023-09-30','2024-03-19',freq='7D'),12,[winner],'planning_test')
    def cumulative(f,n):
        x=f[f.horizon<=n].copy(); x['error']=x[Y]-x.forecast
        x=x.groupby(['origin']+K+['Category']).agg(days=('horizon','size'),actual=(Y,'sum'),pred=('forecast','sum'),error=('error','sum'),promo=('Promotion','max'),epidemic=('Epidemic','max')).reset_index()
        return x[x.days.eq(n)&x.promo.eq(0)&x.epidemic.eq(0)]
    base=pd.read_csv(p/'forecasts.csv'); ds=pd.read_csv(p/'decision_support_store_product.csv'); rows=[]; portfolio=[]
    for lead in [2,5]:
        n=lead+7; cc=cumulative(c,n); tt=cumulative(t,n); needs=base[base.horizon<=n].groupby(K).forecast.sum().rename('protection_forecast').reset_index();
        for q in [.95,.99]:
            res=cc.groupby('Category').error.quantile(q).clip(lower=0).rename('buffer').reset_index(); z=tt.merge(res,on='Category'); z['protected']=z.error<=z.buffer
            s=ds[K+['Category','closing_on_hand']].merge(needs,on=K).merge(res,on='Category'); s['order_gap']=np.maximum(0,np.ceil(s.protection_forecast+s.buffer)-s.closing_on_hand)
            for cat,g in z.groupby('Category'):
                rows.append(dict(lead_days=lead,review_days=7,nominal_quantile=q,Category=cat,n=len(g),empirical_protection=g.protected.mean(),safety_stock=g.buffer.iloc[0],indicative_order_gap=s.loc[s.Category.eq(cat),'order_gap'].sum()))
            portfolio.append(dict(lead_days=lead,review_days=7,nominal_quantile=q,n=len(z),empirical_protection=z.protected.mean(),indicative_order_gap=s.order_gap.sum()))
    pd.DataFrame(rows).to_csv(p/'inventory_sensitivity_by_category.csv',index=False); pd.DataFrame(portfolio).to_csv(p/'inventory_sensitivity.csv',index=False)
    # Future campaign exposure, not future inventory position or order recommendation.
    b=base[base.Date.between('2024-05-01','2024-05-07')].groupby(K+['Category']).forecast.sum().rename('ordinary_7d_demand').reset_index()
    s=pd.read_csv(p/'forecast_campaign_stress.csv'); s=s[s.Date.between('2024-05-01','2024-05-07')].groupby(K).forecast.sum().rename('stress_7d_demand').reset_index(); b=b.merge(s,on=K); b['incremental_stress_units']=b.stress_7d_demand-b.ordinary_7d_demand; b.to_csv(p/'campaign_planning_exposure.csv',index=False)
    # Acceptance checks on deliverables.
    assert len(base)==6000 and not base.duplicated([D]+K).any() and base.forecast.ge(0).all() and base.lo90.le(base.hi90).all()
    assert base[D].min()=='2024-04-01' and base[D].max()=='2024-05-30' and len(ds)==100
    assert ds.closing_on_hand.sum()==d.loc[d[D].eq(END),'Inventory Level'].sum()
    assert (ds.indicative_order_gap==np.maximum(0,ds.order_up_to_scenario-ds.closing_on_hand)).all()
    prod=pd.read_csv(p/'decision_support.csv'); assert len(prod)==20 and prod.indicative_order_gap.sum()==ds.indicative_order_gap.sum(); np.testing.assert_allclose(prod.forecast_60d_demand.sum(),base.forecast.sum())
    ti=pd.read_csv(p/'selected_test_intervals.csv'); cov=ti.covered.mean(); prot=pd.read_csv(p/'inventory_protection_predictions.csv').protected.mean();
    report=dict(status='PASS',scope='data, leakage mutation tests and deliverable invariants; NOT service-level certification',checks=checks,forecast_rows=len(base),series=len(ds),product_rows=len(prod),ordinary_interval_coverage=cov,inventory_protection_coverage=prot,inventory_target=.95,inventory_target_met=bool(prot>=.95),baseline_sha256=sha(a.baseline),raw_sha256=sha(a.raw))
    (p/'forecast_acceptance.json').write_text(json.dumps(report,indent=2))
    # Plot exports for portfolio use.
    m=pd.read_csv(p/'model_metrics.csv').sort_values('WAPE'); fig,ax=plt.subplots(figsize=(9,5)); ax.barh(m.model,m.WAPE*100); ax.invert_yaxis(); ax.set(xlabel='WAPE (%) — lower is better',title='60-day fixed-origin holdout comparison'); ax.bar_label(ax.containers[0],fmt='%.1f%%',padding=3); ax.set_xlim(0,m.WAPE.max()*120); fig.tight_layout(); fig.savefig(p/'model_comparison.png',dpi=150); plt.close(fig)
    t=pd.read_csv(p/'backtest_predictions.csv'); t=t[t.model.eq(winner)].groupby('Date')[[Y,'forecast']].sum(); fig,ax=plt.subplots(figsize=(11,4)); t.plot(ax=ax); ax.set(title='Held-out daily portfolio demand: actual vs forecast',ylabel='Units',xlabel='Date'); fig.tight_layout(); fig.savefig(p/'backtest_daily.png',dpi=150); plt.close(fig)
    f=base.groupby(D).forecast.sum(); s=pd.read_csv(p/'forecast_campaign_stress.csv').groupby(D).forecast.sum(); fig,ax=plt.subplots(figsize=(11,4)); pd.DataFrame({'Ordinary':f,'Hypothetical 3.5x campaign':s}).plot(ax=ax); ax.set(title='60-day forecast scenarios from March 31, 2024',ylabel='Demand units',xlabel='Date'); fig.tight_layout(); fig.savefig(p/'forecast_scenarios.png',dpi=150); plt.close(fig)
    print(json.dumps(report,indent=2)); print(pd.DataFrame(portfolio).to_string(index=False)); print(summary(scenario,['Campaign Name','scenario_information']).to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--baseline',required=True); p.add_argument('--raw',required=True); p.add_argument('--out',default='outputs'); main(p.parse_args())
