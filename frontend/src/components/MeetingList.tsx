import { Calendar, ExternalLink, Play, Video } from "lucide-react";
import type { BriefBundle, Meeting } from "../api/client";

interface MeetingListProps {
  meetings: Meeting[];
  briefsByMeetingId: Map<number, BriefBundle>;
  selectedMeetingId: number | null;
  preppingMeetingId: number | null;
  isBusy: boolean;
  onSelectMeeting: (meetingId: number) => void;
  onPrepMeeting: (meetingId: number) => void;
}

const dateFormatter = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  month: "short",
  day: "numeric",
  hour: "numeric",
  minute: "2-digit",
});

function formatMeetingTime(iso: string): string {
  const parsed = new Date(iso);
  return Number.isNaN(parsed.getTime()) ? iso : dateFormatter.format(parsed);
}

function platformBadge(platform: string) {
  if (platform === "teams") {
    return { label: "Microsoft Teams", classes: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30" };
  }
  if (platform === "google_meet") {
    return { label: "Google Meet", classes: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30" };
  }
  return { label: "Meeting", classes: "bg-slate-700/60 text-slate-300 border-slate-600" };
}

function priorityBadge(bundle?: BriefBundle) {
  if (!bundle) {
    return { label: "Not prepped", classes: "bg-slate-800 text-slate-400 border-slate-700" };
  }
  const { priority_score: score, priority_level: level } = bundle.brief;
  if (level === "high") {
    return { label: `High (${score})`, classes: "bg-rose-500/15 text-rose-300 border-rose-500/30" };
  }
  if (level === "medium") {
    return { label: `Medium (${score})`, classes: "bg-amber-500/15 text-amber-300 border-amber-500/30" };
  }
  return { label: `Low (${score})`, classes: "bg-sky-500/15 text-sky-300 border-sky-500/30" };
}

export function MeetingList({
  meetings,
  briefsByMeetingId,
  selectedMeetingId,
  preppingMeetingId,
  isBusy,
  onSelectMeeting,
  onPrepMeeting,
}: MeetingListProps) {
  return (
    <section
      aria-labelledby="upcoming-meetings-heading"
      className="rounded-xl border border-slate-800 bg-slate-900/70 p-4"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Calendar className="h-4 w-4 text-sky-400" aria-hidden="true" />
          <h2 id="upcoming-meetings-heading" className="text-sm font-semibold text-slate-100">
            Upcoming Meetings ({meetings.length})
          </h2>
        </div>
      </div>

      {meetings.length === 0 ? (
        <p className="rounded-lg border border-dashed border-slate-800 p-4 text-sm text-slate-400">
          No upcoming meetings found in your configured calendar source.
        </p>
      ) : (
        <ul role="list" className="space-y-2.5">
          {meetings.map((meeting) => {
            const bundle = briefsByMeetingId.get(meeting.id);
            const platform = platformBadge(meeting.platform);
            const prio = priorityBadge(bundle);
            const isSelected = selectedMeetingId === meeting.id;
            const isPrepping = preppingMeetingId === meeting.id;

            return (
              <li
                key={meeting.id}
                className={`rounded-lg border p-3 transition-colors ${
                  isSelected
                    ? "border-sky-500/70 bg-slate-800/90"
                    : "border-slate-800 bg-slate-950/60 hover:border-slate-700"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => onSelectMeeting(meeting.id)}
                    aria-pressed={isSelected}
                    className="min-w-0 flex-1 text-left"
                  >
                    <span className="block truncate text-sm font-medium text-slate-100">
                      {meeting.title}
                    </span>
                    <span className="mt-0.5 block text-xs text-slate-400">
                      {formatMeetingTime(meeting.start_time)}
                    </span>
                  </button>

                  <span
                    className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-medium ${prio.classes}`}
                  >
                    {prio.label}
                  </span>
                </div>

                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span
                      className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] ${platform.classes}`}
                    >
                      <Video className="h-3 w-3" aria-hidden="true" />
                      {platform.label}
                    </span>

                    {meeting.is_external && (
                      <span className="rounded border border-purple-500/30 bg-purple-500/15 px-1.5 py-0.5 text-[11px] text-purple-300">
                        External
                      </span>
                    )}

                    {bundle && bundle.open_action_count > 0 && (
                      <span className="rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 text-[11px] text-amber-300">
                        {bundle.open_action_count} open
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-1.5">
                    {meeting.join_url && (
                      <a
                        href={meeting.join_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        aria-label={`Join ${meeting.title}`}
                        className="inline-flex min-h-7 items-center gap-1 rounded border border-slate-700 bg-slate-800 px-2 py-1 text-xs font-medium text-slate-200 hover:bg-slate-700"
                      >
                        Join
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                    )}

                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => onPrepMeeting(meeting.id)}
                      aria-label={`Prep ${meeting.title}`}
                      className="inline-flex min-h-7 items-center gap-1 rounded bg-sky-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-sky-500 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <Play className="h-3 w-3" aria-hidden="true" />
                      {isPrepping ? "Prepping..." : bundle ? "Re-prep" : "Prep"}
                    </button>
                  </div>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
