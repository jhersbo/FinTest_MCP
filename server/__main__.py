from mcp.server.fastmcp import FastMCP

from .tools import register_tools
from .logger import get_logger

L = get_logger(__name__)

mcp = FastMCP("FinTest DB")

register_tools(mcp)

if __name__ == "__main__":
    L.info("Starting FinTest MCP server (STDIO)")
    mcp.run(transport="stdio")
