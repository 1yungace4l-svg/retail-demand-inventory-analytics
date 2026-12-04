# Native MySQL acceptance — v2

## Status as delivered
- Original v2 CSV revalidated; independent Pandas baseline and all existing reference files matched. Adapted SQLite semantic tests rerun successfully, including gap and duplicate mutations.
- Native MySQL is **NOT RUN**: server/client unavailable in the assistant environment, and repository DNS resolution failed. See `checkpoint/native_acceptance_report.json`.
- The new runner was syntax checked; SQL generation, TSV parser and all comparison routines were tested with simulated client output, not a MySQL server.
- The original SQL modules are unchanged. The new runner creates a **fresh** database `retail_analytics_v2_acceptance`; it refuses existing schemas. Choose `--schema retail_analytics_v2` only if that database does not already exist. Failed attempts may leave a partially populated new schema; use a different fresh name for retry. No automatic drop or destructive reset.

## Run on Windows
1. Install/verify MySQL Server 8.0+ and its `mysql.exe` and `mysql_config_editor.exe` clients. Workbench alone is not a server. Use an account authorized to create the new database, create routines/views, load server-side files (`FILE` privilege), and read/write the new schema. Use your local development server, not a production database.
2. In Workbench, run `SELECT VERSION();` and `SHOW VARIABLES LIKE 'secure_file_priv';`. Copy your original `sales_data_v2 (1).csv` into the permitted server-side folder (the exact path is installation-specific). If `secure_file_priv` is NULL, use the manual import approach with an administrator-approved configuration; do not weaken security settings. Keep the original LF CSV intact.
3. Extract the ZIP. Open PowerShell in `retail_mysql_v2`. If mysql is not on PATH, use the full executable path, e.g. `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe` (actual path may differ). Configure a login path once; this prompts for your password locally:

```powershell
mysql_config_editor set --login-path=retail --host=localhost --user=root --password
```

Prefer a dedicated development account over root when available. No password is embedded in the script. Install Python dependencies if needed:

```powershell
python -m pip install pandas numpy
```

4. Run the command (replace both paths with your actual locations; server path must be accessible to MySQL itself):

```powershell
python native_mysql_acceptance.py "C:/path/sales_data_v2 (1).csv" --server-csv "C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/sales_data_v2 (1).csv" --out native_acceptance_results
```

If mysql is not on PATH, append `--mysql "C:/Program Files/MySQL/MySQL Server 8.0/bin/mysql.exe"`. The login path defaults to `retail` and may be changed with `--login-path`. A new output folder is required for each attempt. No `--force` is used. Import warnings block publication of accepted exports. The runner checks the SQL configuration, native version, integrity gate, reconciliation, core/daily/weekly/monthly KPIs, rankings, all 34 baseline columns, and all 20 historical fact columns against the references. The source CSV SHA-256 is recorded. It generates the SQL from modules 01–04 and an explicit acceptance/export query sequence equivalent to module 05 (with additional full-table comparisons); it does not directly run module 05. It does not rerun mutations on the native server. The gap/duplicate mutation tests are portable-only.

5. Check `native_acceptance_results/native_acceptance_report.json`. Only `status: PASS` and `native_mysql_execution: PASS` mean the automated native acceptance passed. `BLOCKED` indicates an environmental or preflight failure, `FAIL` an attempted execution/comparison failure. The accepted `forecast_baseline_mysql.csv` and `fact_retail_mysql.csv` are published only after all comparisons pass. A failure may still leave diagnostic KPI CSVs and a new database for inspection. Use `mysql_stderr.log` and `mysql_partial_output.tsv` (if present) to troubleshoot. Do not share credentials. Share the report and accepted forecast export with ChatGPT to proceed to forecasting.

## Workbench-only fallback
Use the five original modules in order, change the server path in module 02, inspect SHOW WARNINGS (must be empty), and stop on any error. Disable result row limits. Export the full baseline with headers, preserving NULLs. Run `python verify_reference.py "C:/path/sales_data_v2 (1).csv" --out native_check --mysql-export forecast_baseline_mysql.csv`. Share the native parity and quality result grids as well as the comparator report. The comparator alone is not evidence that the server executed the SQL.

## Expected native results
- 82,100 raw, clean and baseline records; 821 dates; 2022-01-01 through 2024-03-31.
- Demand 2,754,670; fulfilled sales 2,717,325; lost demand 37,345; stockouts 525.
- All quality violations zero; parity PASS; 34 baseline columns; 79,100 history-ready rows and 3,000 warm-up rows.
