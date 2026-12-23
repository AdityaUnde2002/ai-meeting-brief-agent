import { useCallback, useEffect, useState } from "react";
import type { AgentLogEvent } from "../api/client";

const MAX_LOGS = 150;

export function useAgentStream() {
  const [logs, setLogs] = useState<AgentLogEvent[]>([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const source = new EventSource("/api/logs/stream");

    source.onopen = () => {
      setConnected(true);
    };

    source.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data) as AgentLogEvent;
        setLogs((prev) => {
          const isDup = prev.some(
            (e) =>
              e.timestamp === parsed.timestamp &&
              e.agent === parsed.agent &&
              e.message === parsed.message,
          );
          if (isDup) return prev;
          return [...prev.slice(-(MAX_LOGS - 1)), parsed];
        });
      } catch {
        // ignore keepalive or malformed frame
      }
    };

    source.onerror = () => {
      setConnected(false);
    };

    return () => {
      source.close();
      setConnected(false);
    };
  }, []);

  const clearLogs = useCallback(() => {
    setLogs([]);
  }, []);

  return { logs, connected, clearLogs };
}
