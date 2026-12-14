# Medicare Part D Drug Spending Pipeline

A reproducible data pipeline using CMS's real Medicare Part D drug-spending data. It downloads the full paginated CMS dataset, keeps a raw snapshot, loads drug-level rows into SQLite, runs SQL data checks, and exports analysis tables.

CMS reports annual drug spending and utilization metrics for 2020–2024. The source contains both overall drug rows and manufacturer rows. This pipeline uses only rows where `Mftr_Name = Overall` for drug-level totals, so manufacturer detail is not added again to the overall amount. CMS suppresses some beneficiary and spending metrics when disclosure thresholds apply, so blank values remain null and are counted in the quality report.

## Run on Windows with Python 3.11

Open this folder in VS Code, then use the integrated PowerShell terminal:

```powershell
python pipeline.py
```

This downloads the current CMS dataset to `data/raw/medicare_part_d_spending.json`, builds `data/medicare_part_d.sqlite`, and writes CSV outputs to `output/`. The raw dataset can be several megabytes. A normal internet connection is needed for the first run. To rebuild from the saved snapshot without downloading again:

```powershell
python pipeline.py --offline
```

The pipeline uses only the Python standard library and SQLite, which ships with Python.

## Project question

How did total reported Part D drug spending, claim volume, and average reported spending per claim change from 2020 to 2024? The observed change is descriptive. It does not isolate price changes from drug mix, dosage, utilization, or other factors.

The outputs distinguish totals from per-unit measures. CMS defines spending as gross drug cost, including Medicare, plan, and beneficiary payments, before manufacturer rebates or other price concessions. CMS data are summarized from 100% final-action Part D prescription claims, excluding over-the-counter claims.

## Outputs

- `output/yearly_summary.csv` — reported total spending, claims, and dosage units across overall drug rows. Spend per claim can be derived from these measures.
- `output/drug_spending_changes.csv` — per-drug 2020 and 2024 spending, absolute and percentage spending changes, dosage units, and weighted average per dosage unit. Rows are ranked by the absolute dollar change.
- `output/data_quality.csv` — source row counts, overall drug counts, duplicate key checks, and null counts for key measures.
- `data/medicare_part_d.sqlite` — queryable normalized table and SQL views.

## Stack and boundaries

Python handles API pagination, raw-file capture, loading, and output generation. SQLite provides durable local storage and SQL transformations. The data are public, aggregated CMS statistics, not member-level claims or protected health information. The pipeline does not claim to reproduce insurer payment adjudication or net costs after rebates. Results describe the dataset snapshot downloaded from CMS and should be interpreted with suppression and source definitions in mind.
