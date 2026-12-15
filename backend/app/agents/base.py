from datetime import datetime, timezone
import logging
from typing import Callable

logger = logging.getLogger("meeting_agents")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("[%(asctime)s] %(message)s", "%H:%M:%S"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


class BaseAgent:
    name: str = "Agent"
    color: str = "blue"  # used later by React UI badges

    _listeners: list[Callable[[dict], None]] = []

    @classmethod
    def register_listener(cls, fn: Callable[[dict], None]) -> None:
        cls._listeners.append(fn)

    @classmethod
    def unregister_listener(cls, fn: Callable[[dict], None]) -> None:
        if fn in cls._listeners:
            cls._listeners.remove(fn)

    def log(self, message: str) -> None:
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "agent": self.name,
            "color": self.color,
            "message": message,
        }
        logger.info("[%s] %s", self.name, message)
        for listener in list(self._listeners):
            try:
                listener(event)
            except Exception:
                pass