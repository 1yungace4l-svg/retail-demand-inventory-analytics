"""Independent Pandas baseline builder and optional MySQL export comparator.
Usage: python verify_reference.py /path/to/raw.csv --out reference [--mysql-export mysql.csv]
No MySQL server needed for this independent check. CSV export must retain headers and NULLs.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import pandas as pd

KEY = ['Store ID','Product ID','Date']
EXPECTED = {'rows':82100,'dates':821,'start':'2022-01-01','end':'2024-03-31','Demand':2754670,'Units Sold':2717325,'Lost Demand':37345,'Stockout Flag':525,'Inventory Level':20918822,'Promotion':3500,'Epidemic':9100}
BASECOLS = json.loads(Path(__file__).with_name('baseline_columns.json').read_text())

def build(raw):
    d = raw.copy()
    d['Date'] = pd.to_datetime(d['Date'], errors='raise')
    d = d.sort_values(KEY).reset_index(drop=True)
    m = {'rows':len(d),'dates':d.Date.nunique(),'start':d.Date.min().strftime('%Y-%m-%d'),'end':d.Date.max().strftime('%Y-%m-%d'),**{k:int(d[k].sum()) for k in ['Demand','Units Sold','Lost Demand','Stockout Flag','Inventory Level','Promotion','Epidemic']}}
    assert m == EXPECTED, (m, EXPECTED)
    assert not d.duplicated(KEY).any()
    assert not d.drop(columns=['Campaign Key','Campaign Name','Campaign Type']).isna().any().any()
    assert set(d['Store ID']) == {f'Store_{i}' for i in range(1,6)}
    assert set(d['Product ID']) == {f'Prod_{i}' for i in range(1,21)}
    dates = pd.date_range(EXPECTED['start'], EXPECTED['end'])
    grid = pd.MultiIndex.from_product([sorted(d['Store ID'].unique()),sorted(d['Product ID'].unique()),dates],names=KEY)
    assert d.set_index(KEY).index.equals(grid)
    category_map = {f'Prod_{i}': ['Electronics','Groceries','Apparel','Home'][(i-1)//5] for i in range(1,21)}
    region_map = dict(zip([f'Store_{i}' for i in range(1,6)],['North','South','East','West','North']))
    assert d['Category'].eq(d['Product ID'].map(category_map)).all()
    assert d['Region'].eq(d['Store ID'].map(region_map)).all()
    assert d.groupby(['Store ID','Date'])['Weather Condition'].nunique().eq(1).all()
    assert d['Weather Condition'].isin(['Sunny','Rainy','Cloudy','Snowy']).all()
    assert (d['Demand']>=0).all() and (d['Units Sold']>=0).all() and (d['Units Sold']<=d['Demand']).all()
    assert d['Lost Demand'].eq(d['Demand']-d['Units Sold']).all()
    assert (d['Inventory Level']>=0).all() and d['Stockout Flag'].eq(d['Inventory Level'].eq(0)).all()
    assert d['Price'].gt(0).all() and d['Competitor Pricing'].gt(0).all() and d['Discount'].between(0,1).all()
    assert d['Promotion'].isin([0,1]).all() and d['Epidemic'].isin([0,1]).all()
    camp = d[['Campaign Key','Campaign Name','Campaign Type']]
    assert camp[d.Promotion.eq(0)].isna().all().all() and camp[d.Promotion.eq(1)].notna().all().all()
    assert d.loc[d.Promotion.eq(0),'Discount'].eq(0).all()
    expected_campaigns = [(1,'Spring Refresh','Successful','2022-03-10','2022-03-16'),(2,'Summer Sale','Successful','2022-06-15','2022-06-21'),(3,'Back To School','Successful','2022-08-15','2022-08-21'),(4,'Mega Sale','Failed','2023-10-10','2023-10-16'),(5,'Black Friday','Failed','2023-11-24','2023-11-30')]
    planned = pd.Series(False,index=d.index)
    for key,name,kind,start,end in expected_campaigns:
        mask=d.Date.between(start,end); planned |= mask
        assert d.loc[mask,'Campaign Key'].eq(key).all() and d.loc[mask,'Campaign Name'].eq(name).all() and d.loc[mask,'Campaign Type'].eq(kind).all()
    assert d.Promotion.eq(planned).all()
    assert d.Epidemic.eq(d.Date.between('2022-10-01','2022-11-15') | d.Date.between('2023-04-01','2023-05-15')).all()
    season_map = {12:'Winter',1:'Winter',2:'Winter',3:'Spring',4:'Spring',5:'Spring',6:'Summer',7:'Summer',8:'Summer',9:'Fall',10:'Fall',11:'Fall'}
    assert d.Seasonality.eq(d.Date.dt.month.map(season_map)).all()
    b=d[['Date','Store ID','Product ID','Category','Region','Seasonality','Demand','Units Sold']].copy()
    b['DayOfWeek']=b.Date.dt.dayofweek; b['Month']=b.Date.dt.month; b['IsWeekend']=b.DayOfWeek.ge(5).astype(int)
    b['Missing_Record']=0; b['Date_Gap_Flag']=0
    g=b.groupby(KEY[:2],sort=False)
    b['Previous_Observed_Date']=g.Date.shift(1)
    for n in [7,14,30]: b[f'history_count_{n}']=g.cumcount().clip(upper=n)
    b['History_Ready_30D']=b.history_count_30.eq(30).astype(int)
    for target,prefix in [('Demand','demand'),('Units Sold','sales')]:
        for lag in [1,7,14,30]: b[f'{prefix}_lag_{lag}']=g[target].shift(lag)
        for n in [7,14,30]: b[f'{prefix}_roll_mean_{n}']=g[target].transform(lambda x:x.shift(1).rolling(n,min_periods=n).mean())
        b[f'{prefix}_roll_std_7']=g[target].transform(lambda x:x.shift(1).rolling(7,min_periods=7).std(ddof=1))
    assert b.History_Ready_30D.sum()==79100
    return d,b[BASECOLS],m

def compare(actual,expected):
    actual=actual.copy(); expected=expected.copy()
    assert list(actual.columns)==list(expected.columns),'Unexpected column order or names'
    for a in [actual,expected]:
        for c in ['Date','Previous_Observed_Date']: a[c]=pd.to_datetime(a[c],errors='raise')
        a.sort_values(KEY,inplace=True); a.reset_index(drop=True,inplace=True)
    assert len(actual)==len(expected) and not actual.duplicated(KEY).any()
    for c in expected:
        if pd.api.types.is_numeric_dtype(expected[c]):
            np.testing.assert_allclose(pd.to_numeric(actual[c],errors='raise'),expected[c],rtol=1e-9,atol=1e-7,equal_nan=True,err_msg=c)
        else: pd.testing.assert_series_equal(actual[c],expected[c],check_dtype=False,check_names=False)

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('raw',type=Path); parser.add_argument('--out',type=Path,default=Path('reference')); parser.add_argument('--mysql-export',type=Path); a=parser.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    d,b,m=build(pd.read_csv(a.raw))
    b.to_csv(a.out/'forecast_baseline_reference.csv',index=False,float_format='%.10f',date_format='%Y-%m-%d')
    report={'source_sha256':hashlib.sha256(a.raw.read_bytes()).hexdigest(),'raw_reconciliation':m,'quality_checks':'PASS (Pandas independent reference)','forecast_baseline_rows':len(b),'baseline_demand':int(b.Demand.sum()),'baseline_sales':int(b['Units Sold'].sum()),'missing_rows':int(b.Missing_Record.sum()),'date_gap_flags':int(b.Date_Gap_Flag.sum()),'history_ready_30d_rows':int(b.History_Ready_30D.sum()),'warmup_rows':int(b.History_Ready_30D.eq(0).sum()),'mysql_native_execution':'NOT RUN'}
    if a.mysql_export:
        compare(pd.read_csv(a.mysql_export,na_values=['NULL','\\N']),b); report['mysql_export_comparison']='PASS: all rows and columns, aligned on natural key'
    (a.out/'reference_verification.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report,indent=2))
