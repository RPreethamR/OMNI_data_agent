"""MCP server — exposes read-only data tools for Claude Desktop / any MCP client.

No LLM, LangChain, or Groq imports. The MCP client does the reasoning.
Reuses the shared query core (db.py) for all SQL logic.

Run:  uv run mcp_server.py
Test: npx @modelcontextprotocol/inspector uv run mcp_server.py
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from config import settings
import db

mcp = FastMCP("data-agent")


@mcp.tool()
def list_tables() -> str:
    """List all available tables in the database with their row counts.
    Call this FIRST to discover what data is available."""
    return db.list_tables()


@mcp.tool()
def describe_table(table: str) -> str:
    """Describe a table's columns, types, and show 5 sample rows.
    Use this to understand a table's schema before writing SQL.

    Args:
        table: The exact table name (from list_tables).
    """
    return db.describe_table(table)


@mcp.tool()
def run_query(sql: str) -> str:
    """Execute a read-only SQL query (SELECT or WITH/CTE only) and return results as a markdown table.
    Uses the DuckDB SQL dialect. Only a single statement is allowed.

    Args:
        sql: A single SELECT or WITH statement in DuckDB SQL dialect.
    """
    return db.run_query(sql, max_rows=settings.max_rows)


@mcp.tool()
def search_table(table: str, column: str, term: str) -> str:
    """Case-insensitive search within a table column (ILIKE %term%).
    Useful for finding rows that contain a specific keyword.

    Args:
        table: The exact table name.
        column: The exact column name to search.
        term: The search term.
    """
    return db.search_table(table, column, term, max_rows=settings.max_rows)


if __name__ == "__main__":
    mcp.run()
