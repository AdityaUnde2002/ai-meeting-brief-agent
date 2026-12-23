import asyncio
from collections import deque
import threading

from app.agents.base import BaseAgent


class AgentLogBus:
    """Thread-safe + asyncio-safe pub/sub bus for real-time agent log streaming."""

    def __init__(self, maxlen: int = 100) -> None:
        self._recent: deque[dict] = deque(maxlen=maxlen)
        self._subscribers: list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict]]] = []
        self._lock = threading.Lock()

    def publish(self, event: dict) -> None:
        with self._lock:
            self._recent.append(event)
            subscribers = list(self._subscribers)

        for loop, queue in subscribers:
            try:
                loop.call_soon_threadsafe(queue.put_nowait, event)
            except RuntimeError:
                pass

    def subscribe(self) -> tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict]]:
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=200)
        sub = (loop, queue)
        with self._lock:
            self._subscribers.append(sub)
        return sub

    def unsubscribe(self, sub: tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict]]) -> None:
        with self._lock:
            if sub in self._subscribers:
                self._subscribers.remove(sub)

    def recent(self) -> list[dict]:
        with self._lock:
            return list(self._recent)


log_bus = AgentLogBus()
BaseAgent.register_listener(log_bus.publish)
