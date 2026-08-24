# CLAUDE.md

## Project Overview

**FinTest MCP Server** — a read-only MCP (Model Context Protocol) server exposing the FinTest PostgreSQL database to Claude over STDIO. Sibling project to `FinTest_PS` (the prediction service that owns the database); this server only reads from it.

## Tech Stack

- **FastMCP** (`mcp.server.fastmcp`) — MCP server framework
- **psycopg2** — PostgreSQL connectivity, connection-per-query
- **Docker** / **Docker Compose** — containerized deployment, joins the `fintest_ps_default` network created by the parent stack
- **Python 3.11**
- **STDIO** transport (JSON-RPC over stdin/stdout) — registered as `fintest-db` in `.mcp.json`

## Architecture

### Directory Structure

```
server/
├── __init__.py
├── __main__.py    # Entry point; builds FastMCP("FinTest DB"), registers tools, runs STDIO transport
├── db.py          # get_connection() (psycopg2, read-only session), execute_query(sql, params)
├── logger.py      # get_logger() — stderr-only handler (stdout is reserved for MCP JSON-RPC)
└── tools.py        # register_tools(mcp) — all @mcp.tool() definitions + result formatting
```

### Key Patterns

**1. Read-only enforcement (defense in depth)**
- Dedicated Postgres user `claude_readonly`
- Connection opened with `default_transaction_read_only=on` (`db.py:get_connection`)
- Only `SELECT` statements can succeed regardless of what SQL a tool passes through

**2. Query execution**
- `execute_query(sql, params)` opens a new connection per call, uses `RealDictCursor`, always closes in `finally`
- No connection pooling — simplicity over throughput; call volume is low (interactive tool calls, not a service)

**3. Result formatting**
- `_format_results()` in `tools.py` wraps rows as `{"row_count", "truncated", "rows"}` JSON, truncated to 100 rows by default (500 for `list_tables`)
- `_serialize()` handles `date`/`datetime` → ISO string for `json.dumps`

**4. Tools** (`tools.py`, registered via `register_tools(mcp)`)
- `query(sql)` — arbitrary read-only SQL; docstring lists the known table/view schema so the model can write correct queries without calling `list_tables` first
- `list_tables()` — introspects `information_schema` for all tables/views/columns
- `get_tickers()`, `get_ticker_history(ticker, limit)`, `get_timeseries(ticker, limit)` — ticker-scoped convenience queries
- `get_training_runs(status)` — optional status filter (`PENDING`/`RUNNING`/`COMPLETE`/`FAILED`)
- `get_job_details(gid_job_unit)` — joins `job_unit` + `job_stats` + `job_log` into one response

**5. Config**
- All DB connection params are env vars with defaults matching the Docker network (`MCP_DB_HOST=postgresql_ps`, `MCP_DB_PORT=5432`, `MCP_DB_NAME=ps`, `MCP_DB_USER=claude_readonly`), set via `.env`
- No `pydantic-settings` layer here (unlike `FinTest_PS`) — reads `os.environ.get()` directly in `db.py`

## Code Style

Same conventions as [FinTest_PS](../FinTest_PS/CLAUDE.md):
- Double-quotes; `key:type` annotations (no space before colon); modern generics (`list[dict]`, not `List[Dict]`)
- `L = get_logger(__name__)` at module level, from `.logger` (local to this project — distinct from `FinTest_PS`'s `app.core.utils.logger`)
- Response bodies from tools are JSON strings shaped `{"row_count", "truncated", "rows"}` or `{"error": "..."}` — not the `{"result":"Ok","subject":{...}}` envelope used by `FinTest_PS`'s HTTP API, since these are MCP tool returns, not REST responses

## Schema Reference

The table/column list a model needs to write queries against lives in the `query` tool's docstring in [server/tools.py](server/tools.py) — keep it in sync with `FinTest_PS`'s actual schema (`app/core/models/`, `app/ml/data/models/`, `app/batch/models/`) when either side changes.
