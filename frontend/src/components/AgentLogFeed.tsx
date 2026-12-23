import { useEffect, useRef } from "react";
import { Terminal, Trash2 } from "lucide-react";
import type { AgentLogEvent } from "../api/client";

interface AgentLogFeedProps {
  logs: AgentLogEvent[];
  connected: boolean;
  onClear: () => void;
}

const AGENT_BADGE_COLORS: Record<string, string> = {
  cyan: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
  blue: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  amber: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  purple: "bg-purple-500/15 text-purple-300 border-purple-500/30",
  emerald: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  rose: "bg-rose-500/15 text-rose-300 border-rose-500/30",
};

const timeFormatter = new Intl.DateTimeFormat(undefined, {
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});

function formatLogTime(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : timeFormatter.format(d);
}

export function AgentLogFeed({ logs, connected, onClear }: AgentLogFeedProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (el) {
      el.scrollTop = el.scrollHeight;
    }
  }, [logs]);

  return (
    <section
      aria-labelledby="agent-log-heading"
      className="rounded-xl border border-slate-800 bg-slate-900/70 p-4"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Terminal className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          <h2 id="agent-log-heading" className="text-sm font-semibold text-slate-100">
            Live LangGraph Agent Logs
          </h2>
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium ${
              connected
                ? "bg-emerald-500/15 text-emerald-300"
                : "bg-amber-500/15 text-amber-300"
            }`}
          >
            <span
              aria-hidden="true"
              className={`h-1.5 w-1.5 rounded-full ${
                connected ? "bg-emerald-400" : "bg-amber-400"
              }`}
            />
            {connected ? "SSE Live" : "Reconnecting"}
          </span>
        </div>

        <button
          type="button"
          onClick={onClear}
          aria-label="Clear agent logs"
          className="inline-flex min-h-7 items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 text-xs text-slate-300 hover:bg-slate-700"
        >
          <Trash2 className="h-3 w-3" aria-hidden="true" />
          Clear
        </button>
      </div>

      <div
        ref={scrollRef}
        className="h-64 overflow-y-auto rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-xs"
      >
        {logs.length === 0 ? (
          <p className="text-slate-500">
            Waiting for agent activity... Click &ldquo;Run Prep All&rdquo; or &ldquo;Prep&rdquo; on a meeting.
          </p>
        ) : (
          <ul role="list" className="space-y-1.5">
            {logs.map((entry, idx) => {
              const badgeClass =
                AGENT_BADGE_COLORS[entry.color] ?? "bg-slate-800 text-slate-300 border-slate-700";
              return (
                <li key={`${entry.timestamp}-${idx}`} className="flex items-start gap-2 leading-relaxed">
                  <span className="shrink-0 text-slate-500">{formatLogTime(entry.timestamp)}</span>
                  <span className={`shrink-0 rounded border px-1.5 py-0.2 text-[10px] ${badgeClass}`}>
                    {entry.agent}
                  </span>
                  <span className="text-slate-200">{entry.message}</span>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </section>
  );
}
