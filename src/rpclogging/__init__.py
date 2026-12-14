"""Common logging for XML-RPC and JSON-RPC calls.

Usage (the logger is chosen via isinstance on the response; other responses are ignored)::

    import rpclogging
    rpclogging.log_before(request, method, response)
    rpclogging.log_ok(response, ret)
    rpclogging.log_exception(response, errortext)
"""
from .logger import (  # noqa: F401
    RPCLogger,
    get_logger,
    get_logger_for,
    log_before,
    log_ok,
    log_exception,
)
