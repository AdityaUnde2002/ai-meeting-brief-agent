import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, Sparkles } from "lucide-react";
import {
  fetchBriefs,
  fetchHealth,
  fetchUpcomingMeetings,
  triggerPrepAll,
  triggerPrepMeeting,
  updateActionItemStatus,
  type ActionItem,
  type BriefBundle,
  type HealthStatus,
  type Meeting,
} from "../api/client";
import { AgentLogFeed } from "../components/AgentLogFeed";
import { BriefViewer } from "../components/BriefViewer";
import { MeetingList } from "../components/MeetingList";
import { useAgentStream } from "../hooks/useAgentStream";

interface DashboardProps {
  onHealthUpdate: (health: HealthStatus) => void;
}

export function Dashboard({ onHealthUpdate }: DashboardProps) {
  const [meetings, setMeetings] = useState<Meeting[]>([]);
  const [briefs, setBriefs] = useState<BriefBundle[]>([]);
  const [selectedMeetingId, setSelectedMeetingId] = useState<number | null>(null);
  const [preppingMeetingId, setPreppingMeetingId] = useState<number | null>(null);
  const [runningAll, setRunningAll] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>("");

  const { logs, connected, clearLogs } = useAgentStream();

  const loadDashboard = useCallback(async () => {
    setError(null);
    try {
      const [healthRes, meetingsRes, briefsRes] = await Promise.all([
        fetchHealth(),
        fetchUpcomingMeetings(true),
        fetchBriefs(),
      ]);
      onHealthUpdate(healthRes);
      setMeetings(meetingsRes.meetings);
      setBriefs(briefsRes.briefs);
      setSelectedMeetingId((prev) =>
        prev ?? meetingsRes.meetings[0]?.id ?? null,
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard data");
    } finally {
      setLoading(false);
    }
  }, [onHealthUpdate]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const briefsByMeetingId = useMemo(() => {
    const map = new Map<number, BriefBundle>();
    for (const bundle of briefs) {
      if (bundle.meeting) {
        map.set(bundle.meeting.id, bundle);
      } else {
        map.set(bundle.brief.meeting_id, bundle);
      }
    }
    return map;
  }, [briefs]);

  const selectedMeeting = useMemo(
    () => meetings.find((m) => m.id === selectedMeetingId) ?? null,
    [meetings, selectedMeetingId],
  );

  const selectedBundle = useMemo(
    () => (selectedMeetingId ? briefsByMeetingId.get(selectedMeetingId) ?? null : null),
    [briefsByMeetingId, selectedMeetingId],
  );

  async function handlePrepMeeting(meetingId: number) {
    setError(null);
    setPreppingMeetingId(meetingId);
    setSelectedMeetingId(meetingId);
    try {
      const updated = await triggerPrepMeeting(meetingId);
      setBriefs((prev) => {
        const filtered = prev.filter((b) => b.brief.meeting_id !== updated.brief.meeting_id);
        return [...filtered, updated];
      });
      setStatusMessage(`Generated brief for ${updated.meeting?.title ?? "meeting"}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run LangGraph prep");
    } finally {
      setPreppingMeetingId(null);
    }
  }

  async function handleRunPrepAll() {
    setError(null);
    setRunningAll(true);
    try {
      const res = await triggerPrepAll(true);
      await loadDashboard();
      setStatusMessage(`Prep complete: processed ${res.processed} meeting(s).`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run Prep All");
    } finally {
      setRunningAll(false);
    }
  }

  async function handleToggleActionItem(item: ActionItem) {
    const nextStatus: ActionItem["status"] =
      item.status === "completed" ? "open" : "completed";
    // Optimistic update
    setBriefs((prev) =>
      prev.map((bundle) => {
        if (bundle.brief.meeting_id !== item.meeting_id) return bundle;
        const nextItems = bundle.action_items.map((a) =>
          a.id === item.id ? { ...a, status: nextStatus } : a,
        );
        return {
          ...bundle,
          action_items: nextItems,
          open_action_count: nextItems.filter((a) => a.status === "open").length,
        };
      }),
    );

    try {
      await updateActionItemStatus(item.id, nextStatus);
      setStatusMessage(`Marked '${item.task}' as ${nextStatus}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update action item");
      await loadDashboard();
    }
  }

  const isBusy = runningAll || preppingMeetingId !== null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 id="main-content" tabIndex={-1} className="text-xl font-semibold text-slate-100">
            Pre-Meeting Command Center
          </h1>
          <p className="text-sm text-slate-400">
            LangGraph multi-agent preparation across Microsoft Teams &amp; Google Meet invites.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={loading || isBusy}
            onClick={() => void loadDashboard()}
            className="inline-flex min-h-9 items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-sm font-medium text-slate-200 hover:bg-slate-800 disabled:opacity-50"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Refresh
          </button>

          <button
            type="button"
            disabled={isBusy}
            onClick={() => void handleRunPrepAll()}
            className="inline-flex min-h-9 items-center gap-2 rounded-lg bg-sky-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-sky-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" aria-hidden="true" />
            {runningAll ? "Running LangGraph..." : "Run Prep All"}
          </button>
        </div>
      </div>

      <div aria-live="polite" className="visually-hidden">
        {statusMessage}
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-sm text-rose-200"
        >
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-slate-400">Loading meetings and briefs...</p>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12">
          <div className="space-y-5 lg:col-span-5">
            <MeetingList
              meetings={meetings}
              briefsByMeetingId={briefsByMeetingId}
              selectedMeetingId={selectedMeetingId}
              preppingMeetingId={preppingMeetingId}
              isBusy={isBusy}
              onSelectMeeting={setSelectedMeetingId}
              onPrepMeeting={(id) => void handlePrepMeeting(id)}
            />
            <AgentLogFeed logs={logs} connected={connected} onClear={clearLogs} />
          </div>

          <div className="lg:col-span-7">
            <BriefViewer
              meeting={selectedMeeting}
              bundle={selectedBundle}
              isBusy={isBusy}
              onPrepMeeting={(id) => void handlePrepMeeting(id)}
              onToggleActionItem={(item) => void handleToggleActionItem(item)}
              onCopied={setStatusMessage}
            />
          </div>
        </div>
      )}
    </div>
  );
}
