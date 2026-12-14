#!/usr/bin/env python3
"""Download and analyze CMS Medicare Part D spending data with Python and SQLite."""

import argparse
import csv
import hashlib
import json
import sqlite3
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DATASET_ID = "da5ff50b-e5da-42de-b68b-6cfac1f64f35"
API_URL = f"https://data.cms.gov/data-api/v1/dataset/{DATASET_ID}/data"
PAGE_SIZE = 5000
ROOT = Path(__file__).resolve().parent
RAW_FILE = ROOT / "data" / "raw" / "medicare_part_d_spending.json"
DB_FILE = ROOT / "data" / "medicare_part_d.sqlite"
OUTPUT_DIR = ROOT / "output"
COLUMNS = [
    "Brnd_Name", "Gnrc_Name", "Tot_Mftr", "Mftr_Name",
    *[
        f"{metric}_{year}"
        for year in range(2020, 2025)
        for metric in (
            "Tot_Spndng", "Tot_Dsg_Unts", "Tot_Clms", "Tot_Benes",
            "Avg_Spnd_Per_Dsg_Unt_Wghtd", "Avg_Spnd_Per_Clm",
            "Avg_Spnd_Per_Bene", "Outlier_Flag",
        )
    ],
    "Chg_Avg_Spnd_Per_Dsg_Unt_23_24",
    "CAGR_Avg_Spnd_Per_Dsg_Unt_20_24",
]


def download_dataset() -> list[dict]:
    records = []
    offset = 0
    while True:
        url = f"{API_URL}?size={PAGE_SIZE}&offset={offset}"
        request = urllib.request.Request(url, headers={"User-Agent": "PartDSpendingPipeline/1.0"})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    page = json.load(response)
                break
            except (urllib.error.URLError, TimeoutError) as error:
                if attempt == 3:
                    raise RuntimeError(f"CMS request failed at offset {offset}") from error
                time.sleep(2 ** attempt)
        if not isinstance(page, list):
            raise RuntimeError(f"Unexpected CMS API response at offset {offset}")
        records.extend(page)
        print(f"Downloaded {len(records):,} rows", flush=True)
        if len(page) < PAGE_SIZE:
            return records
        offset += len(page)


def parse_number(value):
    if value is None or str(value).strip() in ("", "NaN", "NA", "null"):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def write_csv(path: Path, headers: list[str], rows) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as output:
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(rows)


def load_database(records: list[dict]) -> None:
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_FILE) as connection:
        connection.execute("DROP TABLE IF EXISTS cms_drug_spending")
        definitions = []
        for column in COLUMNS:
            if column in ("Brnd_Name", "Gnrc_Name", "Mftr_Name"):
                definitions.append(f'"{column}" TEXT')
            elif column == "Tot_Mftr":
                definitions.append(f'"{column}" INTEGER')
            else:
                definitions.append(f'"{column}" REAL')
        connection.execute(
            "CREATE TABLE cms_drug_spending (" + ", ".join(definitions) + ")"
        )
        placeholders = ",".join("?" for _ in COLUMNS)
        insert = f"INSERT INTO cms_drug_spending VALUES ({placeholders})"
        normalized = []
        for record in records:
            row = []
            for column in COLUMNS:
                value = record.get(column)
                row.append(value if column in ("Brnd_Name", "Gnrc_Name", "Mftr_Name") else parse_number(value))
            normalized.append(row)
        connection.executemany(insert, normalized)
        connection.execute("""
            CREATE INDEX idx_cms_drug_mfr
            ON cms_drug_spending (Mftr_Name, Brnd_Name, Gnrc_Name)
        """)
        connection.executescript((ROOT / "sql" / "analysis.sql").read_text(encoding="utf-8"))


def export_results() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    with sqlite3.connect(DB_FILE) as connection:
        summary = connection.execute("SELECT * FROM yearly_summary ORDER BY year").fetchall()
        write_csv(
            OUTPUT_DIR / "yearly_summary.csv",
            ["year", "reported_spending_usd", "claims", "dosage_units", "overall_drug_rows"],
            summary,
        )
        changes = connection.execute("""
            SELECT brand_name, generic_name, spending_2020, spending_2024,
                   spending_change_usd, spending_change_pct,
                   dosage_units_2020, dosage_units_2024, weighted_unit_spending_2020,
                   weighted_unit_spending_2024, unit_spending_change_pct
            FROM drug_spending_changes
            ORDER BY ABS(spending_change_usd) DESC
        """).fetchall()
        write_csv(
            OUTPUT_DIR / "drug_spending_changes.csv",
            ["brand_name", "generic_name", "spending_2020_usd", "spending_2024_usd",
             "spending_change_usd", "spending_change_pct",
             "dosage_units_2020", "dosage_units_2024", "weighted_unit_spending_2020_usd",
             "weighted_unit_spending_2024_usd", "unit_spending_change_pct"], 
            changes,
        )
        quality = connection.execute("SELECT check_name, check_value FROM data_quality").fetchall()
        write_csv(OUTPUT_DIR / "data_quality.csv", ["check_name", "check_value"], quality)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use the previously downloaded CMS snapshot.")
    args = parser.parse_args()
    RAW_FILE.parent.mkdir(parents=True, exist_ok=True)

    if args.offline:
        records = json.loads(RAW_FILE.read_text(encoding="utf-8"))
    else:
        records = download_dataset()
        RAW_FILE.write_text(json.dumps(records, separators=(",", ":")), encoding="utf-8")

    if not records:
        raise RuntimeError("CMS returned no rows")
    missing_columns = set(COLUMNS) - set(records[0])
    if missing_columns:
        raise RuntimeError(f"CMS schema changed. Missing columns: {sorted(missing_columns)}")

    load_database(records)
    export_results()
    digest = hashlib.sha256(RAW_FILE.read_bytes()).hexdigest()
    print(f"CMS rows loaded: {len(records):,}")
    print(f"Overall drug rows: {sum(row.get('Mftr_Name') == 'Overall' for row in records):,}")
    print(f"Raw snapshot SHA-256: {digest}")
    print(f"Results written to {OUTPUT_DIR}")
    print(f"Snapshot time: {datetime.now(timezone.utc).isoformat()}")


if __name__ == "__main__":
    main()
