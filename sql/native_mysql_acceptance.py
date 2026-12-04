"""Native MySQL acceptance runner. Creates a NEW schema only; never drops existing data.
Requires MySQL 8.0+ client/server and pandas/numpy. See NATIVE_ACCEPTANCE.md.
"""
import argparse, io, json, re, shutil, subprocess, sys, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from verify_reference import build, compare, KEY

ROOT = Path(__file__).resolve().parent
KEYS = {'core_kpi':['kpi_scope','scope_key'], 'daily_kpi':['Date'],
        'weekly_kpi':['period_start'], 'monthly_kpi':['period_start'],
        'product_month_rank':['month_start','Product ID'], 'quality_checks':['check_name']}

def parse_sections(output):
    sections = {}; current = None
    for line in output.splitlines():
        if line.startswith('__RETAIL_ACCEPTANCE__'):
            current = line.removeprefix('__RETAIL_ACCEPTANCE__')
            if current in sections: raise RuntimeError(f'Duplicate section: {current}')
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
        elif line.strip(): raise RuntimeError(f'Unexpected output: {line}')
    return sections

def table(lines, columns):
    if not lines: raise RuntimeError(f'Empty result set: {columns}')
    if any(len(x.split('\t')) != len(columns) for x in lines):
        raise RuntimeError(f'Unexpected result width: {columns}')
    return pd.read_csv(io.StringIO('\n'.join(lines)), sep='\t', header=None,
                       names=columns, keep_default_na=False, na_values=['NULL', r'\N'])

def compare_kpis(actual, expected, keys):
    a = actual.sort_values(keys).reset_index(drop=True)
    e = expected.sort_values(keys).reset_index(drop=True)
    if list(a.columns)!=list(e.columns) or len(a)!=len(e) or a.duplicated(keys).any():
        raise RuntimeError('KPI schema, rows or grain mismatch')
    for col in e:
        if pd.api.types.is_numeric_dtype(e[col]):
            np.testing.assert_allclose(pd.to_numeric(a[col], errors='raise'), e[col],
                                       rtol=1e-8, atol=1e-7, equal_nan=True, err_msg=col)
        else:
            pd.testing.assert_series_equal(a[col], e[col], check_dtype=False)

def marker(name): return f"SELECT '__RETAIL_ACCEPTANCE__{name}';\n"
def select(cols, view, suffix=''):
    return 'SELECT '+','.join(f'`{c}`' for c in cols)+f' FROM `{view}` '+suffix+';\n'

def make_sql(schema, server_csv, reference_tables, basecols, rawcols):
    def module(name): return (ROOT/name).read_text(encoding='utf-8').replace('retail_analytics_v2',schema)
    # No IF NOT EXISTS: this refuses to overwrite or append to an existing database.
    ddl=module('01_schema.sql').replace('CREATE DATABASE IF NOT EXISTS','CREATE DATABASE',1)
    load=module('02_load_raw.sql').replace('/EDIT/ABSOLUTE/PATH/sales_data_v2 (1).csv',server_csv)
    sql=marker('schema')+ddl+'\n'+marker('load')+load+'\n'
    sql+=marker('views')+module('03_analytical_views.sql')+'\n'
    sql+=marker('gate')+module('04_quality_and_parity.sql')+'\n'
    sql+='SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;\nSTART TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY;\nCALL assert_v2_quality();\n'
    sql+=marker('session')+"SELECT VERSION(), @@session.sql_mode, @@session.div_precision_increment;\n"
    for name, ref in reference_tables.items():
        sql+=marker(name)+select(list(ref.columns),'v_'+name)
    recon=['raw_rows','clean_rows','baseline_rows','raw_start','raw_end','raw_dates','raw_demand','clean_demand','baseline_demand','raw_sales','clean_sales','baseline_sales','raw_lost','clean_lost','raw_stockouts','clean_stockouts','baseline_missing','parity_status']
    sql+=marker('reconciliation')+select(recon,'v_reconciliation')
    sql+=marker('baseline')+select(basecols,'v_forecast_baseline','ORDER BY `Store ID`,`Product ID`,`Date`')
    sql+=marker('fact')+select(rawcols,'v_clean_fact','ORDER BY `Store ID`,`Product ID`,`Date`')
    sql+='COMMIT;\n'+marker('done')+'SELECT 1;\n'
    return sql,recon

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw', type=Path);p.add_argument('--server-csv', required=True, help='Absolute path readable by MySQL SERVER (secure_file_priv)')
    p.add_argument('--mysql',default='mysql',help='mysql executable or full path to mysql.exe')
    p.add_argument('--login-path',default='retail');p.add_argument('--schema',default='retail_analytics_v2_acceptance')
    p.add_argument('--out',type=Path,default=Path('native_acceptance_results'));a=p.parse_args()
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}',a.schema): p.error('Invalid schema name')
    server_csv=a.server_csv.replace('\\','/')
    if any(x in server_csv for x in ["'",'\n','\r','\x00']): p.error('Server path must not contain apostrophes or control characters')
    # Avoid stale success artifacts or accidental overwrite.
    a.out.mkdir(parents=True,exist_ok=False)
    report={'status':'NOT RUN','native_mysql_execution':'NOT RUN','schema':a.schema,'source_sha256':hashlib.sha256(a.raw.read_bytes()).hexdigest()}
    def save(): (a.out/'native_acceptance_report.json').write_text(json.dumps(report,indent=2)+'\n')
    save()
    try:
        raw, baseline, metrics=build(pd.read_csv(a.raw)); report['raw_reconciliation']=metrics
        ref={n:pd.read_csv(ROOT/'reference'/f'{n}_reference.csv') for n in KEYS}
        compare(pd.read_csv(ROOT/'reference/forecast_baseline_reference.csv'),baseline)
        report['independent_reference']='PASS'
        exe=shutil.which(a.mysql)
        if not exe: raise RuntimeError('MySQL CLI not found; use --mysql with the full path to mysql.exe')
        cmd=[exe,f'--login-path={a.login_path}','--batch','--raw','--skip-column-names','--default-character-set=utf8mb4']
        def execute(sql):
            result=subprocess.run(cmd,input=sql.encode('utf-8'),capture_output=True)
            (a.out/'mysql_stderr.log').write_bytes(result.stderr)
            if result.returncode:
                (a.out/'mysql_partial_output.tsv').write_bytes(result.stdout)
                raise RuntimeError(f'MySQL returned exit code {result.returncode}: {result.stderr.decode("utf-8",errors="replace")[-2000:]}')
            return result.stdout.decode('utf-8')
        preflight=execute('SELECT VERSION(), @@version_comment, @@secure_file_priv;\n').strip().split('\t')
        if len(preflight)!=3: raise RuntimeError('Unexpected MySQL preflight result')
        version,comment,secure=preflight
        report.update(server_version=version,version_comment=comment,secure_file_priv=secure)
        match=re.match(r'(\d+)\.(\d+)',version)
        if not match or tuple(map(int,match.groups()))<(8,0) or 'mariadb' in (version+comment).lower():
            raise RuntimeError(f'Requires native MySQL 8.0+; got {version} ({comment})')
        if secure=='NULL': raise RuntimeError('Server-side LOAD DATA INFILE is disabled (secure_file_priv=NULL)')
        rawcols=list(pd.read_csv(a.raw,nrows=0).columns)
        sql,reconcols=make_sql(a.schema,server_csv,ref,list(baseline.columns),rawcols)
        (a.out/'native_acceptance_run.sql').write_text(sql,encoding='utf-8')
        report['native_mysql_execution']='ATTEMPTED';save()
        print(f'Executing against MySQL {version}; new schema {a.schema}',flush=True)
        sections=parse_sections(execute(sql))
        if sections.get('load')!=['0']: raise RuntimeError(f'Unexpected import output/warnings: {sections.get("load")}')
        if sections.get('done')!=['1']: raise RuntimeError('SQL script did not reach completion')
        sess=sections['session'][0].split('\t')
        if 'ONLY_FULL_GROUP_BY' not in sess[1].split(',') or sess[2]!='8': raise RuntimeError('Strict session configuration missing')
        report['sql_mode']=sess[1];report['div_precision_increment']=int(sess[2])
        checks={}
        for name, expected in ref.items():
            actual=table(sections[name],list(expected.columns));compare_kpis(actual,expected,KEYS[name]);checks[name]='PASS'
            actual.to_csv(a.out/f'{name}_mysql.csv',index=False)
        r=table(sections['reconciliation'],reconcols)
        if len(r)!=1 or r.parity_status.iloc[0]!='PASS': raise RuntimeError('Raw/clean/baseline parity failed')
        r.to_csv(a.out/'reconciliation_mysql.csv',index=False);checks['reconciliation']='PASS'
        actual=table(sections['baseline'],list(baseline.columns));compare(actual,baseline);checks['forecast_baseline']='PASS (all rows and columns)'
        fact=table(sections['fact'],rawcols); fact['Date']=pd.to_datetime(fact['Date'],errors='raise')
        compare_kpis(fact,raw[rawcols],KEY);checks['historical_fact']='PASS (all 20 source columns)'
        # Publish exports only after ALL native results have passed independent comparison.
        actual.to_csv(a.out/'forecast_baseline_mysql.csv',index=False)
        fact.to_csv(a.out/'fact_retail_mysql.csv',index=False,date_format='%Y-%m-%d')
        report.update(status='PASS',native_mysql_execution='PASS',checks=checks,baseline_rows=len(actual),baseline_columns=len(actual.columns),history_ready_rows=int(actual.History_Ready_30D.sum()))
        save();print(json.dumps(report,indent=2));return 0
    except Exception as exc:
        report.update(status='BLOCKED' if report['native_mysql_execution']=='NOT RUN' else 'FAIL',error=str(exc));save();print(str(exc),file=sys.stderr);return 1

if __name__=='__main__': sys.exit(main())
