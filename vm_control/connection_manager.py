"""
Connection Manager - Hybrid Architecture Component
Persistent WebSocket connections with circuit breaker and retry logic.

Key patterns from Open Computer Use:
- Connection pooling (reuse connections)
- Circuit breaker (fail fast on repeated errors)
- Exponential backoff (smart retries)
- Heartbeat monitoring (detect dead connections)

Impact: 4-5x faster multi-step execution.
"""

import asyncio
import time
import logging
from typing import Dict, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Blocking calls due to failures
    HALF_OPEN = "half_open"  # Testing if service recovered


@dataclass
class ConnectionMetrics:
    """Track connection health metrics."""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    total_latency: float = 0.0
    last_success: Optional[float] = None
    last_failure: Optional[float] = None
    consecutive_failures: int = 0
    consecutive_successes: int = 0
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate."""
        if self.total_requests == 0:
            return 1.0
        return self.successful_requests / self.total_requests
    
    @property
    def average_latency(self) -> float:
        """Calculate average latency in seconds."""
        if self.successful_requests == 0:
            return 0.0
        return self.total_latency / self.successful_requests


@dataclass
class CircuitBreaker:
    """
    Circuit breaker for connection management.
    
    States:
    - CLOSED: Normal operation, all calls go through
    - OPEN: Too many failures, reject all calls
    - HALF_OPEN: Testing recovery, allow one call
    
    Transitions:
    - CLOSED → OPEN: After failure_threshold consecutive failures
    - OPEN → HALF_OPEN: After timeout seconds
    - HALF_OPEN → CLOSED: After success_threshold consecutive successes
    - HALF_OPEN → OPEN: On any failure
    """
    failure_threshold: int = 5       # Failures before opening
    success_threshold: int = 3       # Successes to close again
    timeout: float = 30.0            # Seconds before half-open
    state: CircuitState = CircuitState.CLOSED
    metrics: ConnectionMetrics = field(default_factory=ConnectionMetrics)
    last_state_change: float = field(default_factory=time.time)
    
    def record_success(self, latency: float = 0.0) -> None:
        """Record a successful operation."""
        self.metrics.total_requests += 1
        self.metrics.successful_requests += 1
        self.metrics.consecutive_successes += 1
        self.metrics.consecutive_failures = 0
        self.metrics.last_success = time.time()
        self.metrics.total_latency += latency
        
        # State transitions
        if self.state == CircuitState.HALF_OPEN:
            if self.metrics.consecutive_successes >= self.success_threshold:
                self._transition_to(CircuitState.CLOSED)
                logger.info(f"Circuit breaker CLOSED after {self.metrics.consecutive_successes} successes")
    
    def record_failure(self) -> None:
        """Record a failed operation."""
        self.metrics.total_requests += 1
        self.metrics.failed_requests += 1
        self.metrics.consecutive_failures += 1
        self.metrics.consecutive_successes = 0
        self.metrics.last_failure = time.time()
        
        # State transitions
        if self.state == CircuitState.CLOSED:
            if self.metrics.consecutive_failures >= self.failure_threshold:
                self._transition_to(CircuitState.OPEN)
                logger.warning(f"Circuit breaker OPEN after {self.metrics.consecutive_failures} failures")
        elif self.state == CircuitState.HALF_OPEN:
            self._transition_to(CircuitState.OPEN)
            logger.warning("Circuit breaker OPEN again after failure in half-open state")
    
    def can_execute(self) -> bool:
        """Check if operation can be executed."""
        if self.state == CircuitState.CLOSED:
            return True
        elif self.state == CircuitState.OPEN:
            # Check if timeout has passed
            if time.time() - self.last_state_change >= self.timeout:
                self._transition_to(CircuitState.HALF_OPEN)
                logger.info("Circuit breaker entering HALF_OPEN state for testing")
                return True
            return False
        elif self.state == CircuitState.HALF_OPEN:
            return True
        return False
    
    def _transition_to(self, new_state: CircuitState) -> None:
        """Transition to a new state."""
        old_state = self.state
        self.state = new_state
        self.last_state_change = time.time()
        
        if new_state == CircuitState.CLOSED:
            self.metrics.consecutive_failures = 0
            self.metrics.consecutive_successes = 0
        
        logger.debug(f"Circuit breaker: {old_state.value} → {new_state.value}")
    
    def get_status(self) -> Dict[str, Any]:
        """Get current circuit breaker status."""
        return {
            "state": self.state.value,
            "success_rate": round(self.metrics.success_rate, 3),
            "avg_latency": round(self.metrics.average_latency, 3),
            "consecutive_failures": self.metrics.consecutive_failures,
            "total_requests": self.metrics.total_requests,
            "last_state_change": datetime.fromtimestamp(self.last_state_change).isoformat()
        }


class RetryStrategy:
    """
    Retry strategy with exponential backoff and jitter.
    
    Delay calculation: min(initial_delay * (base ^ attempt), max_delay)
    With jitter: delay * random(0.5, 1.5)
    """
    
    def __init__(
        self,
        max_retries: int = 7,
        initial_delay: float = 0.5,
        max_delay: float = 15.0,
        exponential_base: float = 2.0,
        jitter: bool = True
    ):
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter
    
    def get_delay(self, attempt: int) -> float:
        """Calculate delay for given attempt number."""
        import random
        
        # Exponential backoff
        delay = min(
            self.initial_delay * (self.exponential_base ** attempt),
            self.max_delay
        )
        
        # Add jitter to prevent thundering herd
        if self.jitter:
            delay = delay * (0.5 + random.random())
        
        return delay
    
    async def execute_with_retry(
        self,
        func: Callable,
        *args,
        circuit_breaker: Optional[CircuitBreaker] = None,
        **kwargs
    ) -> Any:
        """
        Execute function with retry logic.
        
        Args:
            func: Async function to execute
            *args: Positional arguments for func
            circuit_breaker: Optional circuit breaker to use
            **kwargs: Keyword arguments for func
            
        Returns:
            Result of func
            
        Raises:
            Last exception if all retries fail
        """
        last_exception = None
        
        for attempt in range(self.max_retries):
            # Check circuit breaker
            if circuit_breaker and not circuit_breaker.can_execute():
                raise ConnectionError("Circuit breaker is OPEN - service unavailable")
            
            try:
                start_time = time.time()
                result = await func(*args, **kwargs)
                latency = time.time() - start_time
                
                # Record success
                if circuit_breaker:
                    circuit_breaker.record_success(latency)
                
                return result
                
            except Exception as e:
                last_exception = e
                
                # Record failure
                if circuit_breaker:
                    circuit_breaker.record_failure()
                
                if attempt < self.max_retries - 1:
                    delay = self.get_delay(attempt)
                    logger.info(f"Retry {attempt + 1}/{self.max_retries} after {delay:.2f}s: {e}")
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"All {self.max_retries} retry attempts failed: {e}")
        
        raise last_exception


class ConnectionPool:
    """
    Connection pool with health monitoring.
    
    Features:
    - Reuses connections if used recently (< 60s)
    - Quick ping test for idle connections
    - Automatic reconnection on failure
    - Circuit breaker per machine
    """
    
    def __init__(self, max_connections_per_machine: int = 3):
        self.max_connections = max_connections_per_machine
        self.connections: Dict[str, Any] = {}  # machine_id -> connection
        self.last_used: Dict[str, float] = {}  # machine_id -> timestamp
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}
        self.connection_locks: Dict[str, asyncio.Lock] = {}
        self.heartbeat_tasks: Dict[str, asyncio.Task] = {}
        
        # Settings
        self.reuse_threshold = 60.0  # Reuse without ping if used within 60s
        self.ping_timeout = 2.0      # Ping timeout in seconds
        self.heartbeat_interval = 30.0  # Heartbeat ping interval
        self.max_heartbeat_failures = 3  # Failures before marking dead
    
    async def get_connection(self, machine_id: str, connect_func: Callable) -> Any:
        """
        Get a connection for a machine.
        
        Args:
            machine_id: Unique machine identifier
            connect_func: Async function to create new connection
            
        Returns:
            Active WebSocket connection
        """
        # Initialize structures if needed
        if machine_id not in self.circuit_breakers:
            self.circuit_breakers[machine_id] = CircuitBreaker()
        
        if machine_id not in self.connection_locks:
            self.connection_locks[machine_id] = asyncio.Lock()
        
        # Check circuit breaker
        breaker = self.circuit_breakers[machine_id]
        if not breaker.can_execute():
            raise ConnectionError(f"Circuit breaker OPEN for {machine_id}")
        
        # Check if we have a valid connection
        if machine_id in self.connections:
            conn = self.connections[machine_id]
            
            # If used recently, trust it's still alive
            if time.time() - self.last_used.get(machine_id, 0) < self.reuse_threshold:
                self.last_used[machine_id] = time.time()
                return conn
            
            # Otherwise, quick ping test
            if await self._is_connection_alive(conn):
                self.last_used[machine_id] = time.time()
                return conn
            
            # Connection is dead, remove it
            await self._remove_connection(machine_id)
        
        # Need to create new connection
        async with self.connection_locks[machine_id]:
            # Double-check after acquiring lock
            if machine_id in self.connections:
                return self.connections[machine_id]
            
            # Create new connection
            try:
                conn = await connect_func(machine_id)
                self.connections[machine_id] = conn
                self.last_used[machine_id] = time.time()
                
                # Start heartbeat monitoring
                self._start_heartbeat(machine_id)
                
                breaker.record_success()
                logger.info(f"New connection established to {machine_id}")
                return conn
                
            except Exception as e:
                breaker.record_failure()
                raise ConnectionError(f"Failed to connect to {machine_id}: {e}")
    
    async def _is_connection_alive(self, conn: Any) -> bool:
        """Check if connection is still alive with a ping."""
        try:
            # Try to ping (works for WebSocket connections)
            if hasattr(conn, 'ping'):
                await asyncio.wait_for(conn.ping(), timeout=self.ping_timeout)
            # Check if closed
            if hasattr(conn, 'closed') and conn.closed:
                return False
            return True
        except:
            return False
    
    async def _remove_connection(self, machine_id: str) -> None:
        """Remove and close a connection."""
        if machine_id in self.connections:
            conn = self.connections.pop(machine_id)
            try:
                if hasattr(conn, 'close'):
                    await conn.close()
            except:
                pass
        
        if machine_id in self.last_used:
            del self.last_used[machine_id]
        
        if machine_id in self.heartbeat_tasks:
            self.heartbeat_tasks[machine_id].cancel()
            del self.heartbeat_tasks[machine_id]
    
    def _start_heartbeat(self, machine_id: str) -> None:
        """Start heartbeat monitoring for a connection."""
        if machine_id in self.heartbeat_tasks:
            self.heartbeat_tasks[machine_id].cancel()
        
        task = asyncio.create_task(self._heartbeat_loop(machine_id))
        self.heartbeat_tasks[machine_id] = task
    
    async def _heartbeat_loop(self, machine_id: str) -> None:
        """Periodic heartbeat to keep connection alive."""
        failures = 0
        
        while machine_id in self.connections:
            await asyncio.sleep(self.heartbeat_interval)
            
            if machine_id not in self.connections:
                break
            
            conn = self.connections[machine_id]
            
            if await self._is_connection_alive(conn):
                failures = 0
            else:
                failures += 1
                if failures >= self.max_heartbeat_failures:
                    logger.warning(f"Connection {machine_id} dead after {failures} heartbeat failures")
                    await self._remove_connection(machine_id)
                    break
    
    async def release_connection(self, machine_id: str) -> None:
        """Release a connection (keep in pool for reuse)."""
        # Just update last_used - connection stays in pool
        if machine_id in self.connections:
            self.last_used[machine_id] = time.time()
    
    async def close_connection(self, machine_id: str) -> None:
        """Explicitly close and remove a connection."""
        await self._remove_connection(machine_id)
    
    async def close_all(self) -> None:
        """Close all connections."""
        machine_ids = list(self.connections.keys())
        for machine_id in machine_ids:
            await self._remove_connection(machine_id)
    
    def get_status(self) -> Dict[str, Any]:
        """Get pool status."""
        return {
            "active_connections": len(self.connections),
            "machines": list(self.connections.keys()),
            "circuit_breakers": {
                mid: breaker.get_status()
                for mid, breaker in self.circuit_breakers.items()
            }
        }


# Global singleton instances
connection_pool = ConnectionPool()
retry_strategy = RetryStrategy()


# Convenience functions
async def get_connection(machine_id: str, connect_func: Callable) -> Any:
    """Get a connection from the global pool."""
    return await connection_pool.get_connection(machine_id, connect_func)


async def execute_with_retry(func: Callable, *args, **kwargs) -> Any:
    """Execute with retry using global strategy."""
    return await retry_strategy.execute_with_retry(func, *args, **kwargs)
