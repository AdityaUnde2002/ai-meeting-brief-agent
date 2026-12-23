import { useState } from "react";
import { Bell, Check, Copy, FileText, Globe, Sparkles } from "lucide-react";
import type { ActionItem, BriefBundle, Meeting } from "../api/client";

interface BriefViewerProps {
  meeting: Meeting | null;
  bundle: BriefBundle | null;
  isBusy: boolean;
  onPrepMeeting: (meetingId: number) => void;
  onToggleActionItem: (item: ActionItem) => void;
  onCopied: (message: string) => void;
}

function parseLines(markdown: string): string[] {
  return markdown
    .split("\n")
    .map((line) => line.replace(/^(\d+\.\s*|-\s*)/, "").trim())
    .filter(Boolean);
}

export function BriefViewer({
  meeting,
  bundle,
  isBusy,
  onPrepMeeting,
  onToggleActionItem,
  onCopied,
}: BriefViewerProps) {
  const [copied, setCopied] = useState(false);

  if (!meeting) {
    return (
      <section
        aria-labelledby="brief-viewer-empty-heading"
        className="flex min-h-[420px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 bg-slate-900/40 p-8 text-center"
      >
        <FileText className="mb-3 h-8 w-8 text-slate-500" aria-hidden="true" />
        <h2 id="brief-viewer-empty-heading" className="text-base font-semibold text-slate-200">
          Select a meeting
        </h2>
        <p className="mt-1 max-w-md text-sm text-slate-400">
          Choose an upcoming Teams or Google Meet invite from the list to inspect its 1-page
          brief, pending action items, and suggested agenda.
        </p>
      </section>
    );
  }

  if (!bundle) {
    return (
      <section
        aria-labelledby="brief-unprepped-heading"
        className="flex min-h-[420px] flex-col items-center justify-center rounded-xl border border-slate-800 bg-slate-900/70 p-8 text-center"
      >
        <Sparkles className="mb-3 h-8 w-8 text-sky-400" aria-hidden="true" />
        <h2 id="brief-unprepped-heading" className="text-lg font-semibold text-slate-100">
          {meeting.title}
        </h2>
        <p className="mt-1.5 max-w-md text-sm text-slate-400">
          This meeting has not been analyzed yet. Run the LangGraph pipeline to scan past
          transcripts, extract pending action items, score priority, and draft an agenda.
        </p>
        <button
          type="button"
          disabled={isBusy}
          onClick={() => onPrepMeeting(meeting.id)}
          className="mt-5 inline-flex min-h-9 items-center gap-2 rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Sparkles className="h-4 w-4" aria-hidden="true" />
          Generate Brief Now
        </button>
      </section>
    );
  }

  const { brief, action_items: actionItems } = bundle;
  const agendaLines = parseLines(brief.agenda_markdown);
  const talkingPoints = parseLines(brief.talking_points_markdown);
  const externalLines = parseLines(brief.external_intel_markdown);
  const citations = brief.citations
    .split(",")
    .map((c) => c.trim())
    .filter(Boolean);

  async function handleCopyAgenda() {
    const text = [
      `${meeting!.title} — Proposed Agenda`,
      "",
      brief.agenda_markdown,
      "",
      "Talking Points:",
      brief.talking_points_markdown,
    ].join("\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      onCopied(`Copied agenda for ${meeting!.title}`);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      onCopied("Clipboard copy failed in this browser context");
    }
  }

  return (
    <article
      aria-labelledby="brief-title-heading"
      className="space-y-5 rounded-xl border border-slate-800 bg-slate-900/70 p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-4">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs font-medium text-slate-300">
              {meeting.project_hint}
            </span>
            <span className="inline-flex items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
              <Bell className="h-3 w-3 text-rose-400" aria-hidden="true" />
              Alert: {brief.notification_channel}
            </span>
          </div>
          <h2 id="brief-title-heading" className="mt-2 text-lg font-semibold text-slate-100">
            {meeting.title}
          </h2>
          {brief.priority_reasons && (
            <p className="mt-1 text-xs text-slate-400">
              Priority {brief.priority_score}/100 ({brief.priority_level.toUpperCase()}):{" "}
              {brief.priority_reasons}
            </p>
          )}
        </div>

        <button
          type="button"
          onClick={handleCopyAgenda}
          className="inline-flex min-h-8 items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              Copied
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              Copy Agenda
            </>
          )}
        </button>
      </div>

      <section aria-labelledby="context-snapshot-heading">
        <h3 id="context-snapshot-heading" className="text-xs font-semibold uppercase tracking-wider text-sky-400">
          Context Snapshot
        </h3>
        <p className="mt-1.5 text-sm leading-relaxed text-slate-200">{brief.recap}</p>
      </section>

      <section aria-labelledby="pending-actions-heading">
        <h3 id="pending-actions-heading" className="text-xs font-semibold uppercase tracking-wider text-amber-400">
          Pending Action Items ({actionItems.filter((i) => i.status === "open").length} open)
        </h3>

        {actionItems.length === 0 ? (
          <p className="mt-1.5 text-sm text-slate-400">
            No pending action items carried over from earlier transcripts.
          </p>
        ) : (
          <div className="mt-2 space-y-2">
            {actionItems.map((item) => {
              const checkboxId = `action-item-${item.id}`;
              const isDone = item.status === "completed";
              return (
                <div
                  key={item.id}
                  className="flex items-start gap-3 rounded-lg border border-slate-800 bg-slate-950/60 p-3"
                >
                  <input
                    id={checkboxId}
                    type="checkbox"
                    checked={isDone}
                    onChange={() => onToggleActionItem(item)}
                    className="mt-0.5 h-4 w-4 rounded border-slate-600 bg-slate-900 accent-emerald-500"
                  />
                  <label htmlFor={checkboxId} className="flex-1 cursor-pointer text-sm">
                    <span className={isDone ? "text-slate-500 line-through" : "text-slate-100"}>
                      <strong className="font-semibold text-slate-200">{item.owner}:</strong>{" "}
                      {item.task}
                    </span>
                    <span className="mt-1 flex flex-wrap gap-2 text-xs text-slate-400">
                      {item.due_date && <span>Due: {item.due_date}</span>}
                      {item.source_file && (
                        <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[11px] text-slate-300">
                          {item.source_file}
                        </span>
                      )}
                    </span>
                  </label>
                </div>
              );
            })}
          </div>
        )}
      </section>

      <div className="grid gap-4 md:grid-cols-2">
        <section
          aria-labelledby="proposed-agenda-heading"
          className="rounded-lg border border-slate-800 bg-slate-950/50 p-3.5"
        >
          <h3 id="proposed-agenda-heading" className="text-xs font-semibold uppercase tracking-wider text-emerald-400">
            Proposed Agenda
          </h3>
          <ol className="mt-2 list-decimal space-y-1.5 pl-4 text-sm text-slate-200">
            {agendaLines.map((line, idx) => (
              <li key={idx}>{line}</li>
            ))}
          </ol>
        </section>

        <section
          aria-labelledby="talking-points-heading"
          className="rounded-lg border border-slate-800 bg-slate-950/50 p-3.5"
        >
          <h3 id="talking-points-heading" className="text-xs font-semibold uppercase tracking-wider text-indigo-400">
            Smart Questions & Talking Points
          </h3>
          <ul className="mt-2 list-disc space-y-1.5 pl-4 text-sm text-slate-200">
            {talkingPoints.map((line, idx) => (
              <li key={idx}>{line}</li>
            ))}
          </ul>
        </section>
      </div>

      {externalLines.length > 0 && (
        <section
          aria-labelledby="external-intel-heading"
          className="rounded-lg border border-purple-500/20 bg-purple-950/20 p-3.5"
        >
          <div className="flex items-center gap-1.5">
            <Globe className="h-3.5 w-3.5 text-purple-400" aria-hidden="true" />
            <h3 id="external-intel-heading" className="text-xs font-semibold uppercase tracking-wider text-purple-300">
              External Signals
            </h3>
          </div>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-slate-200">
            {externalLines.map((line, idx) => (
              <li key={idx}>{line}</li>
            ))}
          </ul>
        </section>
      )}

      {citations.length > 0 && (
        <footer className="flex flex-wrap items-center gap-1.5 border-t border-slate-800 pt-3 text-xs text-slate-400">
          <span>Sources:</span>
          {citations.map((src) => (
            <span
              key={src}
              className="rounded border border-slate-800 bg-slate-950 px-2 py-0.5 font-mono text-[11px] text-slate-300"
            >
              {src}
            </span>
          ))}
        </footer>
      )}
    </article>
  );
}
