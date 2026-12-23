export interface HealthStatus {
  status: string;
  llm_provider: string;
  llm_model: string;
  transcripts_dir: string;
  vector_chunks: number;
}

export interface Meeting {
  id: number;
  external_id: string;
  title: string;
  start_time: string;
  end_time: string;
  platform: "teams" | "google_meet" | "other" | string;
  join_url: string;
  attendees: string;
  description: string;
  project_hint: string;
  is_external: boolean;
  last_analyzed_at: string | null;
}

export interface ActionItem {
  id: number;
  meeting_id: number | null;
  project: string;
  owner: string;
  task: string;
  due_date: string;
  status: "open" | "completed";
  source_file: string;
  created_at: string;
}

export interface MeetingBrief {
  id: number;
  meeting_id: number;
  priority_score: number;
  priority_level: "low" | "medium" | "high" | string;
  priority_reasons: string;
  recap: string;
  agenda_markdown: string;
  talking_points_markdown: string;
  external_intel_markdown: string;
  full_brief_markdown: string;
  citations: string;
  notified: boolean;
  notification_channel: string;
  updated_at: string;
}

export interface BriefBundle {
  brief: MeetingBrief;
  meeting: Meeting | null;
  action_items: ActionItem[];
  open_action_count: number;
}

export interface AgentLogEvent {
  timestamp: string;
  agent: string;
  color: string;
  message: string;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`;
    try {
      const errBody = await resp.json();
      if (typeof errBody?.detail === "string") {
        detail = errBody.detail;
      }
    } catch {
      // keep generic status message
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export function fetchHealth(): Promise<HealthStatus> {
  return requestJson<HealthStatus>("/api/health");
}

export function fetchUpcomingMeetings(includeAll = true): Promise<{ count: number; meetings: Meeting[] }> {
  return requestJson(`/api/meetings/upcoming?include_all=${includeAll}`);
}

export function fetchBriefs(): Promise<{ count: number; briefs: BriefBundle[] }> {
  return requestJson("/api/briefs");
}

export function fetchBriefForMeeting(meetingId: number): Promise<BriefBundle> {
  return requestJson(`/api/briefs/${meetingId}`);
}

export function triggerPrepMeeting(meetingId: number): Promise<BriefBundle> {
  return requestJson(`/api/runs/prep/${meetingId}`, { method: "POST" });
}

export function triggerPrepAll(
  includeAll = true,
): Promise<{ sync: Record<string, unknown>; processed: number; briefs: BriefBundle[] }> {
  return requestJson(`/api/runs/prep-all?include_all=${includeAll}`, { method: "POST" });
}

export function updateActionItemStatus(
  itemId: number,
  status: "open" | "completed",
): Promise<ActionItem> {
  return requestJson(`/api/action-items/${itemId}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}
