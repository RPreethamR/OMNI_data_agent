"""Shared query core — read-only DuckDB access, validation, and formatting.

No LLM, LangChain, Groq, or MCP imports. Both the LangChain tools (tools.py)
and the MCP server (mcp_server.py) are thin wrappers over this module.
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb

from config import settings

_conn: duckdb.DuckDBPyConnection | None = None


def _get_conn() -> duckdb.DuckDBPyConnection:
    """Return the shared read-only DuckDB connection, opening it on first use."""
    global _conn
    if _conn is not None:
        return _conn

    db_path = Path(settings.duckdb_path)
    if not db_path.exists():
        raise FileNotFoundError(
            f"Database not found at {db_path.resolve()}. "
            "Run `uv run ingest.py` first to create it."
        )
    _conn = duckdb.connect(str(db_path), read_only=True)
    return _conn


def _catalog_tables() -> set[str]:
    """Return the set of table names in the database."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
    ).fetchall()
    return {r[0] for r in rows}


def _catalog_columns(table: str) -> list[tuple[str, str]]:
    """Return (column_name, data_type) pairs for a validated table."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = 'main' AND table_name = ?",
        [table],
    ).fetchall()
    return [(r[0], r[1]) for r in rows]


def _validate_table(table: str) -> str | None:
    """Return an error string if *table* is not in the catalog, else None."""
    tables = _catalog_tables()
    if table not in tables:
        return f"Table '{table}' not found. Available tables: {', '.join(sorted(tables))}"
    return None


def _validate_column(table: str, column: str) -> str | None:
    """Return an error string if *column* is not in *table*, else None."""
    cols = {name for name, _ in _catalog_columns(table)}
    if column not in cols:
        return f"Column '{column}' not found in table '{table}'. Available columns: {', '.join(sorted(cols))}"
    return None


def _format_rows(columns: list[str], rows: list[tuple], max_rows: int) -> str:
    """Format rows as a markdown table, capping at *max_rows*."""
    truncated = len(rows) > max_rows
    rows = rows[:max_rows]

    # Build markdown table
    header = "| " + " | ".join(columns) + " |"
    sep = "| " + " | ".join("---" for _ in columns) + " |"
    body_lines = []
    for row in rows:
        cells = [str(v) if v is not None else "NULL" for v in row]
        body_lines.append("| " + " | ".join(cells) + " |")

    parts = [header, sep, *body_lines]
    if truncated:
        parts.append(f"\n(Results capped at {max_rows} rows.)")
    return "\n".join(parts)


# ── Public API ──────────────────────────────────────────────────────────


def list_tables() -> str:
    """List all available tables in the database with row counts."""
    conn = _get_conn()
    tables = sorted(_catalog_tables())
    if not tables:
        return "No tables found in the database."

    lines = ["Available tables:", ""]
    for t in tables:
        count = conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        lines.append(f"- **{t}** ({count:,} rows)")
    return "\n".join(lines)


def describe_table(table: str) -> str:
    """Describe a table's columns and show 5 sample rows.

    Args:
        table: The exact table name (use list_tables to discover names).
    """
    err = _validate_table(table)
    if err:
        return err

    conn = _get_conn()
    cols = _catalog_columns(table)

    # Column listing
    col_lines = ["| Column | Type |", "| --- | --- |"]
    for name, dtype in cols:
        col_lines.append(f"| {name} | {dtype} |")

    # Sample rows
    col_names = [c[0] for c in cols]
    sample = conn.execute(f'SELECT * FROM "{table}" LIMIT 5').fetchall()
    sample_md = _format_rows(col_names, sample, max_rows=5)

    return f"**Table: {table}**\n\n" + "\n".join(col_lines) + f"\n\n**Sample rows:**\n\n{sample_md}"


def run_query(sql: str, max_rows: int | None = None) -> str:
    """Execute a read-only SQL query and return results as a markdown table.

    Args:
        sql: A single SELECT or WITH (CTE) statement. DuckDB SQL dialect.
        max_rows: Maximum rows to return (default from config).
    """
    if max_rows is None:
        max_rows = settings.max_rows

    # Reject multiple statements
    stripped = sql.strip().rstrip(";")
    if ";" in stripped:
        return "Error: only a single SQL statement is allowed. Remove extra semicolons."

    # Only allow SELECT / WITH
    first_word = stripped.split()[0].upper() if stripped.split() else ""
    if first_word not in ("SELECT", "WITH"):
        return (
            "Error: only SELECT and WITH (CTE) statements are allowed. "
            "The database is read-only."
        )

    conn = _get_conn()
    try:
        result = conn.execute(stripped)
        columns = [desc[0] for desc in result.description]
        rows = result.fetchmany(max_rows + 1)
        return _format_rows(columns, rows, max_rows)
    except duckdb.Error as e:
        return f"SQL error: {e}"


def search_table(table: str, column: str, term: str, max_rows: int | None = None) -> str:
    """Case-insensitive search within a table column using ILIKE.

    Args:
        table: The exact table name.
        column: The exact column name to search.
        term: The search term (will be wrapped in %term%).
    """
    if max_rows is None:
        max_rows = settings.max_rows

    err = _validate_table(table)
    if err:
        return err
    err = _validate_column(table, column)
    if err:
        return err

    conn = _get_conn()
    try:
        result = conn.execute(
            f'SELECT * FROM "{table}" WHERE "{column}" ILIKE ? LIMIT ?',
            [f"%{term}%", max_rows + 1],
        )
        columns = [desc[0] for desc in result.description]
        rows = result.fetchall()
        if not rows:
            return f"No rows in '{table}' where '{column}' matches '{term}'."
        return _format_rows(columns, rows, max_rows)
    except duckdb.Error as e:
        return f"SQL error: {e}"
