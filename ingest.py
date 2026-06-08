"""Build data.duckdb from files in ./data (re-runnable).

Loads every .csv/.tsv/.json/.ndjson/.parquet into a DuckDB database,
one table per file, named after the filename (sanitized).
If ./data is empty, generates small sample datasets.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import duckdb

from config import settings

DATA_DIR = Path("./data")
SUPPORTED_EXTENSIONS = {".csv", ".tsv", ".json", ".ndjson", ".parquet"}


def _sanitize_name(filename: str) -> str:
    """Turn a filename into a safe SQL identifier."""
    name = Path(filename).stem
    name = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    name = re.sub(r"_+", "_", name).strip("_").lower()
    if not name or name[0].isdigit():
        name = "t_" + name
    return name


def _generate_sample_data() -> None:
    """Create small sample CSVs for testing."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # customers.csv
    customers = [
        {"customer_id": 1, "name": "Alice Johnson", "country": "US", "segment": "Enterprise"},
        {"customer_id": 2, "name": "Bob Smith", "country": "US", "segment": "SMB"},
        {"customer_id": 3, "name": "Carlos Rivera", "country": "Mexico", "segment": "Enterprise"},
        {"customer_id": 4, "name": "Diana Chen", "country": "China", "segment": "Mid-Market"},
        {"customer_id": 5, "name": "Eva Mueller", "country": "Germany", "segment": "SMB"},
        {"customer_id": 6, "name": "Frank Tanaka", "country": "Japan", "segment": "Enterprise"},
        {"customer_id": 7, "name": "Grace Kim", "country": "US", "segment": "Mid-Market"},
        {"customer_id": 8, "name": "Hassan Ali", "country": "India", "segment": "SMB"},
    ]
    with open(DATA_DIR / "customers.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["customer_id", "name", "country", "segment"])
        w.writeheader()
        w.writerows(customers)

    # sales.csv
    sales = [
        {"order_id": 1001, "customer_id": 1, "product": "Widget A", "category": "Widgets", "amount": 250.00, "order_date": "2024-01-15"},
        {"order_id": 1002, "customer_id": 2, "product": "Gadget B", "category": "Gadgets", "amount": 125.50, "order_date": "2024-01-20"},
        {"order_id": 1003, "customer_id": 1, "product": "Widget C", "category": "Widgets", "amount": 340.00, "order_date": "2024-02-03"},
        {"order_id": 1004, "customer_id": 3, "product": "Gadget B", "category": "Gadgets", "amount": 125.50, "order_date": "2024-02-10"},
        {"order_id": 1005, "customer_id": 4, "product": "Doohickey D", "category": "Doohickeys", "amount": 89.99, "order_date": "2024-02-14"},
        {"order_id": 1006, "customer_id": 5, "product": "Widget A", "category": "Widgets", "amount": 250.00, "order_date": "2024-03-01"},
        {"order_id": 1007, "customer_id": 1, "product": "Gadget E", "category": "Gadgets", "amount": 410.00, "order_date": "2024-03-05"},
        {"order_id": 1008, "customer_id": 6, "product": "Doohickey D", "category": "Doohickeys", "amount": 89.99, "order_date": "2024-03-12"},
        {"order_id": 1009, "customer_id": 7, "product": "Widget C", "category": "Widgets", "amount": 340.00, "order_date": "2024-03-20"},
        {"order_id": 1010, "customer_id": 2, "product": "Widget A", "category": "Widgets", "amount": 250.00, "order_date": "2024-04-01"},
        {"order_id": 1011, "customer_id": 8, "product": "Gadget B", "category": "Gadgets", "amount": 125.50, "order_date": "2024-04-05"},
        {"order_id": 1012, "customer_id": 3, "product": "Widget C", "category": "Widgets", "amount": 340.00, "order_date": "2024-04-15"},
        {"order_id": 1013, "customer_id": 4, "product": "Gadget E", "category": "Gadgets", "amount": 410.00, "order_date": "2024-04-22"},
        {"order_id": 1014, "customer_id": 7, "product": "Doohickey D", "category": "Doohickeys", "amount": 89.99, "order_date": "2024-05-01"},
        {"order_id": 1015, "customer_id": 1, "product": "Widget A", "category": "Widgets", "amount": 250.00, "order_date": "2024-05-10"},
    ]
    with open(DATA_DIR / "sales.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["order_id", "customer_id", "product", "category", "amount", "order_date"])
        w.writeheader()
        w.writerows(sales)

    print("Generated sample data: customers.csv, sales.csv")


def _load_file(conn: duckdb.DuckDBPyConnection, path: Path) -> str:
    """Load a single file into DuckDB, returning the table name."""
    table_name = _sanitize_name(path.name)
    ext = path.suffix.lower()

    if ext in (".csv", ".tsv"):
        conn.execute(f'CREATE OR REPLACE TABLE "{table_name}" AS SELECT * FROM read_csv_auto(?)', [str(path)])
    elif ext == ".json":
        conn.execute(f'CREATE OR REPLACE TABLE "{table_name}" AS SELECT * FROM read_json_auto(?)', [str(path)])
    elif ext == ".ndjson":
        conn.execute(f'CREATE OR REPLACE TABLE "{table_name}" AS SELECT * FROM read_json_auto(?, format=\'newline_delimited\')', [str(path)])
    elif ext == ".parquet":
        conn.execute(f'CREATE OR REPLACE TABLE "{table_name}" AS SELECT * FROM read_parquet(?)', [str(path)])

    return table_name


def ingest() -> None:
    """Main ingestion: load files from ./data into data.duckdb."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Check for data files
    data_files = [f for f in DATA_DIR.iterdir() if f.suffix.lower() in SUPPORTED_EXTENSIONS]
    if not data_files:
        print("No data files found in ./data — generating sample data...")
        _generate_sample_data()
        data_files = [f for f in DATA_DIR.iterdir() if f.suffix.lower() in SUPPORTED_EXTENSIONS]

    # Rebuild fresh
    db_path = settings.duckdb_path
    conn = duckdb.connect(db_path)

    print(f"Loading into {db_path}...")
    for path in sorted(data_files):
        table_name = _load_file(conn, path)
        count = conn.execute(f'SELECT COUNT(*) FROM "{table_name}"').fetchone()[0]
        print(f"  {path.name} -> {table_name} ({count:,} rows)")

    conn.close()
    print("Done.")

    # ── Optional: snapshot from Postgres (e.g. free Supabase) ──
    # Uncomment and set PG_CONNECTION_STRING in .env to use.
    #
    # import os
    # pg_conn = os.environ.get("PG_CONNECTION_STRING")
    # if pg_conn:
    #     conn = duckdb.connect(db_path)
    #     conn.execute("INSTALL postgres; LOAD postgres;")
    #     conn.execute(f"ATTACH '{pg_conn}' AS pg (TYPE postgres, READ_ONLY)")
    #     conn.execute("CREATE OR REPLACE TABLE pg_users AS SELECT * FROM pg.public.users")
    #     conn.close()
    #     print("  Snapshotted pg.public.users -> pg_users")

    # ── Optional: snapshot from SQLite ──
    # Uncomment and set SQLITE_PATH in .env to use.
    #
    # import os
    # sqlite_path = os.environ.get("SQLITE_PATH")
    # if sqlite_path:
    #     conn = duckdb.connect(db_path)
    #     conn.execute("INSTALL sqlite; LOAD sqlite;")
    #     conn.execute(f"ATTACH '{sqlite_path}' AS sq (TYPE sqlite, READ_ONLY)")
    #     # Copy all tables from the SQLite database
    #     tables = conn.execute("SELECT name FROM sq.sqlite_master WHERE type='table'").fetchall()
    #     for (t,) in tables:
    #         conn.execute(f'CREATE OR REPLACE TABLE "sq_{t}" AS SELECT * FROM sq."{t}"')
    #         print(f"  Snapshotted SQLite {t} -> sq_{t}")
    #     conn.close()


if __name__ == "__main__":
    ingest()
