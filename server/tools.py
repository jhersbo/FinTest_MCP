import json
from datetime import date, datetime

from mcp.server.fastmcp import FastMCP

from .db import execute_query
from .logger import get_logger

L = get_logger(__name__)


def _serialize(obj):
    """JSON serializer for date/datetime objects."""
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def _format_results(rows:list[dict], limit:int = 100) -> str:
    """Formats query results as JSON string, truncating if needed."""
    truncated = len(rows) > limit
    output = rows[:limit]
    result = {
        "row_count": len(rows),
        "truncated": truncated,
        "rows": output
    }
    return json.dumps(result, default=_serialize, indent=2)


def register_tools(mcp:FastMCP) -> None:
    """Registers all MCP tools on the given FastMCP server instance."""

    @mcp.tool()
    def query(sql:str) -> str:
        """
        Execute a read-only SQL query against the FinTest PostgreSQL database.
        The database user is read-only; only SELECT queries will succeed.

        Available tables:
        - global_id: Global ID registry (gid, claimed, table_name, class_name, created)
        - core_token: API tokens (gid, token, ip_address, status, created, expiration)
        - core_ticker: Stock tickers (gid, ticker, name, primary_exchange, market, type, currency, active, last_audit, created)
        - stock_history: Historical OHLCV data (decode, date, ticker, _open, high, low, close, volume)
        - ticker_dailyagg: Daily aggregated data (s_id, gid_ticker, opn, cls, high, low, vol, date, timestamp)
        - ticker_sma: Simple moving averages (s_id, gid_ticker, value, series_type, timespan, window, date, timestamp)
        - model_type: ML model definitions (gid, model_name, is_available, trainer_name, predictor_name, default_config)
        - training_run: Training execution records (gid, gid_model_type, gid_job_unit, data, status, created)
        - job_unit: Job tracking (gid, rq_token, failed, ack, created, start, end)
        - job_stats: Job statistics (s_id, gid_job_unit, key, value)
        - job_log: Job logs (s_id, gid_job_unit, msg, timestamp)

        View:
        - vw_ticker_timeseries: Joined ticker + daily agg + SMA data
          (ticker_gid, ticker, date, open, close, high, low, volume, sma_value, sma_series_type, sma_timespan, sma_window, sma_date, sma_timestamp)

        Results are returned as JSON with row_count, truncated flag, and rows array.
        Large result sets are truncated to 100 rows. Use LIMIT in your SQL for control.
        """
        L.info(f"Executing query: {sql}")
        try:
            rows = execute_query(sql)
            return _format_results(rows)
        except Exception as e:
            L.error(f"Query failed: {str(e)}")
            return json.dumps({"error": str(e)})

    @mcp.tool()
    def list_tables() -> str:
        """
        List all tables and views in the FinTest database with their column details.
        Returns schema information for every table the read-only user can access.
        """
        sql = """
            SELECT
                t.table_name,
                t.table_type,
                c.column_name,
                c.data_type,
                c.is_nullable
            FROM information_schema.tables t
            JOIN information_schema.columns c
                ON t.table_name = c.table_name
                AND t.table_schema = c.table_schema
            WHERE t.table_schema = 'public'
            ORDER BY t.table_name, c.ordinal_position
        """
        try:
            rows = execute_query(sql)
            return _format_results(rows, limit=500)
        except Exception as e:
            L.error(f"list_tables failed: {str(e)}")
            return json.dumps({"error": str(e)})

    @mcp.tool()
    def get_tickers() -> str:
        """
        Get all stock tickers tracked in the system.
        Returns ticker symbol, name, exchange, market, type, currency, and active status.
        """
        sql = """
            SELECT ticker, name, primary_exchange, market, type, currency, active, last_audit, created
            FROM core_ticker
            ORDER BY ticker
        """
        try:
            rows = execute_query(sql)
            return _format_results(rows)
        except Exception as e:
            L.error(f"get_tickers failed: {str(e)}")
            return json.dumps({"error": str(e)})

    @mcp.tool()
    def get_ticker_history(ticker:str, limit:int = 30) -> str:
        """
        Get recent price history for a specific ticker.
        Returns OHLCV data ordered by date descending.

        Args:
            ticker: The ticker symbol (e.g., "AAPL")
            limit: Number of recent records to return (default 30)
        """
        sql = """
            SELECT date, ticker, _open, high, low, close, volume
            FROM stock_history
            WHERE ticker = %s
            ORDER BY date DESC
            LIMIT %s
        """
        try:
            rows = execute_query(sql, (ticker, limit))
            return _format_results(rows)
        except Exception as e:
            L.error(f"get_ticker_history failed: {str(e)}")
            return json.dumps({"error": str(e)})

    @mcp.tool()
    def get_training_runs(status:str = None) -> str:
        """
        Get training run records, optionally filtered by status.

        Args:
            status: Optional filter - one of PENDING, RUNNING, COMPLETE, FAILED.
                    If not provided, returns all runs.
        """
        try:
            if status:
                sql = """
                    SELECT tr.gid, tr.status, tr.created, tr.data,
                           mt.model_name
                    FROM training_run tr
                    JOIN model_type mt ON tr.gid_model_type = mt.gid
                    WHERE tr.status = %s
                    ORDER BY tr.created DESC
                """
                rows = execute_query(sql, (status,))
            else:
                sql = """
                    SELECT tr.gid, tr.status, tr.created, tr.data,
                           mt.model_name
                    FROM training_run tr
                    JOIN model_type mt ON tr.gid_model_type = mt.gid
                    ORDER BY tr.created DESC
                """
                rows = execute_query(sql)
            return _format_results(rows)
        except Exception as e:
            L.error(f"get_training_runs failed: {str(e)}")
            return json.dumps({"error": str(e)})

    @mcp.tool()
    def get_job_details(gid_job_unit:int) -> str:
        """
        Get full details for a specific job including its logs and stats.

        Args:
            gid_job_unit: The global ID of the job unit
        """
        try:
            job = execute_query(
                "SELECT * FROM job_unit WHERE gid = %s",
                (gid_job_unit,)
            )
            stats = execute_query(
                "SELECT key, value FROM job_stats WHERE gid_job_unit = %s ORDER BY s_id",
                (gid_job_unit,)
            )
            logs = execute_query(
                "SELECT msg, timestamp FROM job_log WHERE gid_job_unit = %s ORDER BY timestamp",
                (gid_job_unit,)
            )
            result = {
                "job": job[0] if job else None,
                "stats": stats,
                "logs": logs
            }
            return json.dumps(result, default=_serialize, indent=2)
        except Exception as e:
            L.error(f"get_job_details failed: {str(e)}")
            return json.dumps({"error": str(e)})

    @mcp.tool()
    def get_timeseries(ticker:str, limit:int = 50) -> str:
        """
        Get joined timeseries data for a ticker from the vw_ticker_timeseries view.
        Includes daily aggregated OHLCV data with SMA indicators.

        Args:
            ticker: The ticker symbol (e.g., "AAPL")
            limit: Number of recent records to return (default 50)
        """
        sql = """
            SELECT *
            FROM vw_ticker_timeseries
            WHERE ticker = %s
            ORDER BY date DESC
            LIMIT %s
        """
        try:
            rows = execute_query(sql, (ticker, limit))
            return _format_results(rows)
        except Exception as e:
            L.error(f"get_timeseries failed: {str(e)}")
            return json.dumps({"error": str(e)})
