"""
VM Control Package
Connection management and VM interaction for AI-OS.
"""

from .connection_manager import (
    ConnectionPool,
    CircuitBreaker,
    CircuitState,
    RetryStrategy,
    ConnectionMetrics,
    connection_pool,
    retry_strategy,
    get_connection,
    execute_with_retry
)

__all__ = [
    "ConnectionPool",
    "CircuitBreaker",
    "CircuitState",
    "RetryStrategy",
    "ConnectionMetrics",
    "connection_pool",
    "retry_strategy",
    "get_connection",
    "execute_with_retry"
]
