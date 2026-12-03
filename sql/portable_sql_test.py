"""Portable SQL window/relational semantics test, not a native MySQL execution.
Run verify_reference.py first. Uses in-memory SQLite and does not mutate the source CSV.
"""
import sys,re,sqlite3,math,json,argparse
from pathlib import Path
import pandas as pd,numpy as np
p=Path(__file__).resolve().parent;sys.path.insert(0,str(p));from verify_reference import build,compare
parser=argparse.ArgumentParser();parser.add_argument('raw',type=Path);parser.add_argument('--out',type=Path,default=p/'reference');args=parser.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
raw,b,manifest=build(pd.read_csv(args.raw))
c=sqlite3.connect(':memory:'); c.execute('PRAGMA temp_store=MEMORY')
c.create_function('MONTH',1,lambda d:int(d[5:7]) if d else None);c.create_function('WEEKDAY',1,lambda d:pd.Timestamp(d).weekday() if d else None)
c.create_function('DAY',1,lambda d:int(d[8:10]) if d else None); c.create_function('LAST_DAY',1,lambda d:(pd.Timestamp(d)+pd.offsets.MonthEnd(0)).strftime('%Y-%m-%d') if d else None)
c.create_function('DATEDIFF',2,lambda a,b:(pd.Timestamp(a)-pd.Timestamp(b)).days if a and b else None);c.create_function('SQRT',1,lambda x:math.sqrt(max(0,x)) if x is not None else None);c.create_function('FLOOR',1,lambda x:math.floor(x) if x is not None else None)
raw.Date=raw.Date.dt.strftime('%Y-%m-%d');raw.insert(0,'raw_id',np.arange(1,len(raw)+1))
raw.to_sql('retail_raw',c,index=False);c.execute('CREATE INDEX ix_raw_grain ON retail_raw (`Store ID`,`Product ID`,`Date`)')
raw[['Store ID','Region']].drop_duplicates().to_sql('dim_store',c,index=False);raw[['Product ID','Category']].drop_duplicates().to_sql('dim_product',c,index=False)
raw[raw.Promotion.eq(1)].groupby(['Campaign Key','Campaign Name','Campaign Type'],as_index=False).agg(start_date=('Date','min'),end_date=('Date','max')).to_sql('dim_campaign',c,index=False)
m={'snapshot_id':1,'start_date':manifest['start'],'end_date':manifest['end'],'expected_rows':manifest['rows'],'expected_demand':manifest['Demand'],'expected_sales':manifest['Units Sold'],'expected_lost':manifest['Lost Demand'],'expected_stockouts':manifest['Stockout Flag'],'expected_inventory_sum':manifest['Inventory Level'],'expected_promotions':manifest['Promotion'],'expected_epidemic_rows':manifest['Epidemic']};pd.DataFrame([m]).to_sql('snapshot_manifest',c,index=False)
def adapt(s):
 s=s.replace('CREATE OR REPLACE SQL SECURITY INVOKER VIEW','CREATE VIEW').replace('<=>','IS')
 s=s.replace('DATE_ADD(m.start_date, INTERVAL o.n DAY)',"date(m.start_date, '+'||o.n||' days')")
 s=s.replace('DATE_SUB(`Date`, INTERVAL WEEKDAY(`Date`) DAY)',"date(`Date`, '-'||WEEKDAY(`Date`)||' days')")
 s=s.replace("CAST(DATE_FORMAT(`Date`,'%Y-%m-01') AS DATE)","date(`Date`,'start of month')")
 s=s.replace('DATE_SUB(period_start,INTERVAL 7 DAY)',"date(period_start,'-7 days')").replace('DATE_SUB(period_start,INTERVAL 1 MONTH)',"date(period_start,'-1 month')")
 s=s.replace('DECIMAL(24,8)','REAL')
 s=re.sub(r'STDDEV_SAMP\((`[^`]+`)\) OVER w7',lambda m:f'SQRT((SUM({m[1]}*{m[1]}) OVER w7 - 1.0*(SUM({m[1]}) OVER w7)*(SUM({m[1]}) OVER w7)/NULLIF(COUNT({m[1]}) OVER w7,0))/NULLIF((COUNT({m[1]}) OVER w7)-1,0))',s)
 return s
for fname in ['03_analytical_views.sql','04_quality_and_parity.sql']:
 for s in re.findall(r'CREATE OR REPLACE SQL SECURITY INVOKER VIEW .*?;', (p/fname).read_text(),re.S): c.execute(adapt(s))
# SQLite is only a portable relational/window semantics test; native MySQL not run.
actual=pd.read_sql_query('SELECT '+','.join(f'`{k}`' for k in b.columns)+' FROM v_forecast_baseline ORDER BY `Store ID`,`Product ID`,`Date`',c)
compare(actual,b);print('Baseline all rows/all columns match Pandas reference',flush=True)
quality=pd.read_sql_query('SELECT check_name,violations FROM v_quality_checks',c);assert quality.violations.eq(0).all(),quality
print('All quality checks pass',flush=True)
recon=pd.read_sql_query('SELECT parity_status,raw_rows,clean_rows,baseline_rows,raw_demand,clean_demand,baseline_demand,raw_sales,clean_sales,baseline_sales FROM v_reconciliation',c);assert recon.parity_status.eq('PASS').all(),recon
print('Reconciliation passed',flush=True)
core=pd.read_sql_query('SELECT kpi_scope,scope_key,records,demand_units,sold_units,lost_units,stockout_rows,avg_closing_inventory,avg_demand,avg_sales,lost_demand_share,fulfilment_rate,stockout_rate,sales_rank,lost_units_rank FROM v_core_kpi ORDER BY kpi_scope,sales_rank,scope_key',c)
for scope,key in [('Portfolio',None),('Product','Product ID'),('Store','Store ID'),('Category','Category'),('Region','Region'),('Campaign Group','Campaign Type'),('Campaign','Campaign Name')]:
 x=raw.copy();x['_key']=x[key].fillna('No Campaign') if key else 'ALL';e=x.groupby('_key').agg(records=('Demand','size'),demand_units=('Demand','sum'),sold_units=('Units Sold','sum'),lost_units=('Lost Demand','sum'),stockout_rows=('Stockout Flag','sum'),avg_closing_inventory=('Inventory Level','mean'));e['sales_rank']=e.sold_units.rank(method='dense',ascending=False);e['lost_units_rank']=e.lost_units.rank(method='dense',ascending=False);e['avg_demand']=e.demand_units/e.records;e['avg_sales']=e.sold_units/e.records;e['lost_demand_share']=e.lost_units/e.demand_units;e['fulfilment_rate']=e.sold_units/e.demand_units;e['stockout_rate']=e.stockout_rows/e.records
 z=core[core.kpi_scope.eq(scope)].set_index('scope_key').sort_index();pd.testing.assert_frame_equal(z[e.columns],e.sort_index(),check_dtype=False,check_names=False)
print('All KPI scopes and dense ranks match',flush=True)
# Period and window views compared against independent Pandas grouping.
d=raw.groupby('Date').agg(demand_units=('Demand','sum'),sold_units=('Units Sold','sum'),lost_units=('Lost Demand','sum'),stockout_rows=('Stockout Flag','sum'));d.index=pd.to_datetime(d.index)
q=pd.read_sql_query('SELECT `Date`,demand_units,sold_units,lost_units,stockout_rows,demand_same_weekday_wow,demand_prior_7d_avg,demand_prior_30d_avg FROM v_daily_kpi ORDER BY `Date`',c);assert len(q)==821
for col in d.columns: np.testing.assert_allclose(q[col],d[col])
np.testing.assert_allclose(q.demand_same_weekday_wow,d.demand_units/d.demand_units.shift(7)-1,equal_nan=True);np.testing.assert_allclose(q.demand_prior_7d_avg,d.demand_units.shift(1).rolling(7).mean(),equal_nan=True);np.testing.assert_allclose(q.demand_prior_30d_avg,d.demand_units.shift(1).rolling(30).mean(),equal_nan=True)
for kind in ['weekly','monthly']:
 x=d.copy(); x['period_start']=x.index-pd.to_timedelta(x.index.weekday,unit='D') if kind=='weekly' else x.index.to_period('M').to_timestamp();e=x.groupby('period_start').agg(demand_units=('demand_units','sum'),sold_units=('sold_units','sum'),calendar_days=('demand_units','size'));e['period_complete']=e.calendar_days.eq(7 if kind=='weekly' else e.index.days_in_month).astype(int);e.loc[e.period_complete.eq(0),['demand_units','sold_units']]=np.nan
 g='wow' if kind=='weekly' else 'mom';z=pd.read_sql_query(f'SELECT period_start,calendar_days,period_complete,demand_units,sold_units,demand_{g},sales_{g} FROM v_{kind}_kpi ORDER BY period_start',c)
 for col in ['calendar_days','period_complete','demand_units','sold_units']:np.testing.assert_allclose(z[col],e[col],equal_nan=True)
 np.testing.assert_allclose(z[f'demand_{g}'],e.demand_units/e.demand_units.shift(1)-1,equal_nan=True);np.testing.assert_allclose(z[f'sales_{g}'],e.sold_units/e.sold_units.shift(1)-1,equal_nan=True)
 z.to_csv(out/f'{kind}_kpi_reference.csv',index=False)
print('Daily/weekly/monthly KPIs and growth match',flush=True)
rank=pd.read_sql_query('SELECT month_start,`Product ID`,demand_units,sold_units,lost_units,sales_rank,lost_units_rank FROM v_product_month_rank ORDER BY month_start,`Product ID`',c)
x=raw.copy();x['month_start']=x.Date.str[:7]+'-01';e=x.groupby(['month_start','Product ID'],as_index=False).agg(demand_units=('Demand','sum'),sold_units=('Units Sold','sum'),lost_units=('Lost Demand','sum'));e['sales_rank']=e.groupby('month_start').sold_units.rank(method='dense',ascending=False);e['lost_units_rank']=e.groupby('month_start').lost_units.rank(method='dense',ascending=False);pd.testing.assert_frame_equal(rank,e,check_dtype=False);print('Monthly product ranks match',flush=True)
# Mutation tests: delete one day from one series; check gap, exact lag, and rolling invalidation.
c.execute("DELETE FROM retail_raw WHERE `Store ID`='Store_1' AND `Product ID`='Prod_1' AND `Date`='2022-03-01'")
gap=pd.read_sql_query("SELECT `Date`,Missing_Record,Date_Gap_Flag,history_count_7,History_Ready_30D,demand_lag_7,demand_roll_mean_7 FROM v_forecast_baseline WHERE `Store ID`='Store_1' AND `Product ID`='Prod_1' AND `Date` BETWEEN '2022-03-01' AND '2022-04-01' ORDER BY `Date`",c).set_index('Date')
assert gap.loc['2022-03-01','Missing_Record']==1 and gap.loc['2022-03-02','Date_Gap_Flag']==1 and pd.isna(gap.loc['2022-03-08','demand_lag_7']) and pd.isna(gap.loc['2022-03-08','demand_roll_mean_7']) and pd.notna(gap.loc['2022-03-09','demand_roll_mean_7']) and gap.loc['2022-03-31','History_Ready_30D']==0 and gap.loc['2022-04-01','History_Ready_30D']==1
# duplicate mutation: exact then conflicting; assign the next synthetic raw_id explicitly in SQLite.
columns=','.join(f'`{k}`' for k in raw.columns if k!='raw_id'); c.execute(f'INSERT INTO retail_raw (raw_id,{columns}) SELECT (SELECT MAX(raw_id)+1 FROM retail_raw),{columns} FROM retail_raw WHERE raw_id=1');dup=c.execute('SELECT raw_rows,distinct_variants FROM v_duplicate_keys').fetchone();assert dup==(2,1),dup
c.execute('UPDATE retail_raw SET `Demand`=`Demand`+1 WHERE rowid=(SELECT MAX(rowid) FROM retail_raw)');dup=c.execute('SELECT raw_rows,distinct_variants FROM v_duplicate_keys').fetchone();assert dup==(2,2),dup
print('Gap and duplicate mutation tests passed',flush=True)
q.to_csv(out/'daily_kpi_reference.csv',index=False);core.to_csv(out/'core_kpi_reference.csv',index=False);quality.to_csv(out/'quality_checks_reference.csv',index=False);rank.to_csv(out/'product_month_rank_reference.csv',index=False)
report_path=out/'reference_verification.json';report=json.loads(report_path.read_text());report['portable_sql_semantics_test']={'engine':'SQLite, adapted date functions, decimal casts and sample standard deviation; not native MySQL','baseline_full_row_column_parity':'PASS','quality_checks':'PASS','reconciliation':'PASS','all_kpi_scopes_and_ranks':'PASS','daily_weekly_monthly_growth':'PASS','monthly_product_ranks':'PASS','single_missing_day_and_duplicate_mutations':'PASS'};report_path.write_text(json.dumps(report,indent=2)+'\n')
