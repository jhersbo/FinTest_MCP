import logging
from logging import Logger


def get_logger(name:str = "mcp") -> Logger:
    L = logging.getLogger(name=name)
    L.setLevel(logging.INFO)
    # StreamHandler defaults to stderr — critical for STDIO transport
    # since stdout is reserved for MCP JSON-RPC protocol messages
    stream_handler = logging.StreamHandler()
    formatter = logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    stream_handler.setFormatter(formatter)
    if not L.hasHandlers():
        L.addHandler(stream_handler)
    return L
