# omni — AI Data-Query Agent

A natural-language data agent that answers questions about your local datasets by writing and running SQL. Works **two ways from one codebase**:

1. **Standalone agent** — command-line REPL (and optional HTTP endpoint) powered by **LangChain + LangGraph** with a model served by the **Groq API** (free tier).
2. **MCP server** — exposes the same read-only data tools via the Model Context Protocol so any MCP client (e.g. **Claude Desktop**) can query your data. No Groq key needed.

Both paths share a single query core (`db.py`) — all SQL execution, identifier validation, SELECT-only enforcement, row capping, and result formatting live in one place.

## Prerequisites

- **Python 3.10+**
- **[uv](https://docs.astral.sh/uv/)** — Python package manager
- **Free Groq API key** (standalone path only) — get one at https://console.groq.com
- **Claude Desktop** (MCP path only) — https://claude.ai/download

## Quick Start

```bash
# 1. Clone / enter the project
cd data-agent

# 2. Copy env and add your Groq key (standalone path only)
cp .env.example .env
# Edit .env → set GROQ_API_KEY=gsk_...

# 3. Install dependencies
uv sync

# 4. Ingest data (generates sample data if ./data is empty)
uv run ingest.py

# 5a. Run the standalone CLI
uv run cli.py

# 5b. OR run the MCP server (no Groq key needed)
uv run mcp_server.py
```

## Data Ingestion

`ingest.py` loads every `.csv`, `.tsv`, `.json`, `.ndjson`, and `.parquet` file from `./data/` into a DuckDB database (`data.duckdb`), one table per file. If `./data/` is empty, it generates sample `customers.csv` and `sales.csv` files.

```bash
uv run ingest.py
```

The script is re-runnable — it rebuilds the database fresh each time. Drop your own data files into `./data/` and re-run.

Optional: the script contains commented-out blocks for snapshotting tables from **Postgres** (e.g. a free Supabase project) and **SQLite** via DuckDB extensions.

## Standalone CLI

```bash
uv run cli.py
```

On startup, the CLI shows the active provider/model and lists available tables. Ask natural-language questions — the agent will discover the schema, write SQL, execute it, recover from errors, and explain the answer.

**Commands:**
- `/tables` — list available tables
- `/reset` — reset conversation memory
- `/model` — show current provider and model
- `/help` — show commands
- `/quit` — exit

**Example session:**
```
You: What is total revenue by product category?
  -> Calling list_tables({})
  -> Calling describe_table({'table': 'sales'})
  -> Calling run_query({'sql': 'SELECT category, SUM(amount) ...'})

Agent: Here are the total revenues by product category: ...
```

## MCP Server (Claude Desktop)

The MCP server exposes the same four tools (`list_tables`, `describe_table`, `run_query`, `search_table`) to any MCP client. Claude Desktop acts as the reasoning agent — **no Groq key is needed**.

### Testing with the MCP Inspector

```bash
npx @modelcontextprotocol/inspector uv run mcp_server.py
```

Confirm the four tools appear and return correct results.

### Connecting to Claude Desktop

1. Open Claude Desktop → **Settings** → **Developer** → **Edit Config**
2. Paste this config block (adjust the path to your project):

```json
{
  "mcpServers": {
    "data-agent": {
      "command": "uv",
      "args": ["--directory", "your directory path", "run", "mcp_server.py"]
    }
  }
}
```

3. **Fully quit** and reopen Claude Desktop
4. The `data-agent` tools appear under the tools/connectors icon

**Common gotcha:** GUI apps may not find `uv` on PATH. If it fails with `spawn uv ENOENT`, replace `"uv"` with the absolute path (run `which uv` or `where uv` to find it). For example:

```json
"command": "your system uv absolute path"
```

**Note:** `uv run ingest.py` must have been run at least once so `data.duckdb` exists.

## Optional: HTTP API

```bash
uv run uvicorn api:app --reload
```

Then:
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What tables do you have?", "thread_id": "session1"}'
```

## Configuration

All settings are loaded from environment variables (or `.env`):

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `groq` | Model provider: `groq`, `ollama`, `anthropic`, `openai` |
| `LLM_MODEL` | `openai/gpt-oss-120b` | Model ID (provider-specific) |
| `GROQ_API_KEY` | — | Required for standalone/Groq path only |
| `DUCKDB_PATH` | `./data.duckdb` | Path to the DuckDB database |
| `MAX_ROWS` | `100` | Maximum rows returned per query |
| `AGENT_RECURSION_LIMIT` | `25` | Max agent reasoning steps |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `ANTHROPIC_API_KEY` | — | For Anthropic provider |
| `OPENAI_API_KEY` | — | For OpenAI provider |

### Switching Models

Change `LLM_PROVIDER` and `LLM_MODEL` in your `.env` — no code changes needed:

```bash
# Groq (default) — free tier
LLM_PROVIDER=groq
LLM_MODEL=openai/gpt-oss-120b

# Lighter Groq alternatives (fewer tokens, still good tool callers)
LLM_MODEL=openai/gpt-oss-20b
LLM_MODEL=qwen/qwen3-32b

# Free local via Ollama
LLM_PROVIDER=ollama
LLM_MODEL=qwen3:32b

# Paid providers
LLM_PROVIDER=anthropic
LLM_MODEL=claude-sonnet-4-20250514

LLM_PROVIDER=openai
LLM_MODEL=gpt-4o
```

For Ollama/Anthropic/OpenAI, install the optional dependency:
```bash
uv add langchain-ollama    # or langchain-anthropic, langchain-openai
```

### Recommended Model

**`openai/gpt-oss-120b`** is Groq's flagship open-weight reasoning model with strong, reliable tool calling — best fit for the multi-step "discover schema -> write SQL -> fix errors" workflow.

**Lighter alternatives** (fewer tokens against the free-tier rate limit):
- `openai/gpt-oss-20b` — fast and capable
- `qwen/qwen3-32b` — good tool caller, very light on tokens

### Free-Tier Rate Limits

The standalone Groq path runs on Groq's free tier. If you hit a 429 rate-limit error, the agent will automatically retry with exponential backoff. If it persists:
- Wait a minute and retry
- Switch to a lighter model: `LLM_MODEL=openai/gpt-oss-20b`
- See current limits at https://console.groq.com

Model IDs are namespaced (e.g. `openai/gpt-oss-120b`, `qwen/qwen3-32b`) — use them verbatim. If a model ID is rejected, check https://console.groq.com/docs/models for the current list.

## Architecture

```
data-agent/
├─ pyproject.toml        # Dependencies and project metadata
├─ .env.example          # Template for environment variables
├─ .gitignore            # Ignores .env, data/, *.duckdb
├─ README.md             # This file
├─ config.py             # Typed settings from env (lazy validation)
├─ ingest.py             # Build data.duckdb from ./data (re-runnable)
├─ db.py                 # SHARED CORE: read-only DuckDB, all query/validation/format logic
├─ tools.py              # LangChain @tool wrappers (thin; calls db.py)
├─ llm.py                # Model factory (Groq default; Ollama/Anthropic/OpenAI swap-in)
├─ agent.py              # LangGraph agent (system prompt + memory + rate-limit handling)
├─ cli.py                # Interactive REPL — standalone entry point
├─ mcp_server.py         # MCP server — exposes same tools for Claude Desktop
├─ api.py                # Optional FastAPI /chat endpoint
└─ data/                 # Drop CSV/JSON/Parquet here (gitignored)
```

### Design Principles

- **One shared query core.** `db.py` contains all SQL execution, identifier validation, SELECT-only enforcement, row capping, and result formatting. Both `tools.py` (LangChain) and `mcp_server.py` (MCP) are thin wrappers — no logic duplication.
- **db.py has no LLM imports.** It is pure data access — no LangChain, Groq, or MCP dependencies.
- **MCP server has no LLM dependency.** It imports only `db.py` and the MCP SDK. The MCP client (e.g. Claude Desktop) does the reasoning.
- **Lazy key validation.** `GROQ_API_KEY` is only required when the Groq provider actually runs — the MCP server starts without it.
- **Safety enforced once.** Read-only DuckDB connection, SELECT/WITH-only queries, single-statement enforcement, row caps, and catalog-validated identifiers — all in `db.py`, shared by both paths.

### Data Flow

```
Standalone path:
  User -> cli.py -> agent.py (LangGraph + Groq) -> tools.py -> db.py -> DuckDB

MCP path:
  Claude Desktop -> mcp_server.py (stdio) -> db.py -> DuckDB
```
