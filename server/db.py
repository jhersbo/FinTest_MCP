import os

import psycopg2
import psycopg2.extras

from .logger import get_logger

L = get_logger(__name__)


def get_connection():
    """Creates a new psycopg2 connection to the FinTest PostgreSQL database."""
    return psycopg2.connect(
        host=os.environ.get("MCP_DB_HOST", "postgresql_ps"),
        port=int(os.environ.get("MCP_DB_PORT", "5432")),
        dbname=os.environ.get("MCP_DB_NAME", "ps"),
        user=os.environ.get("MCP_DB_USER", "claude_readonly"),
        password=os.environ.get("MCP_DB_PASSWORD", "claude"),
        options="-c default_transaction_read_only=on"
    )


def execute_query(sql:str, params:tuple = None) -> list[dict]:
    """
    Executes a read-only SQL query and returns results as list of dicts.
    Connection-per-query for simplicity. Read-only enforced at the
    PostgreSQL level via default_transaction_read_only=on.
    """
    conn = get_connection()
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
            return [dict(row) for row in rows]
    finally:
        conn.close()
