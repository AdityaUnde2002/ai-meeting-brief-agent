import { useCallback, useEffect, useState } from "react";
import { Cpu } from "lucide-react";
import type { HealthStatus } from "./api/client";
import { Dashboard } from "./pages/Dashboard";

type TabId = "dashboard" | "knowledge" | "settings";

export function App() {
  const [activeTab, setActiveTab] = useState<TabId>("dashboard");
  const [health, setHealth] = useState<HealthStatus | null>(null);

  const handleHealthUpdate = useCallback((next: HealthStatus) => {
    setHealth(next);
  }, []);

  useEffect(() => {
    const titles: Record<TabId, string> = {
      dashboard: "Dashboard | AI Meeting Brief Agent",
      knowledge: "Knowledge Base | AI Meeting Brief Agent",
      settings: "Settings | AI Meeting Brief Agent",
    };
    document.title = titles[activeTab];
  }, [activeTab]);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <a
        href="#main-content"
        className="visually-hidden fixed left-3 top-3 z-50 rounded bg-sky-600 px-3 py-2 text-sm font-medium text-white"
      >
        Skip to main content
      </a>

      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500/20 text-sky-400">
              <Cpu className="h-4 w-4" aria-hidden="true" />
            </span>
            <div>
              <p className="text-sm font-semibold text-slate-100">AI Meeting Brief Agent</p>
              <p className="text-xs text-slate-400">Teams &amp; Google Meet Prep Pipeline</p>
            </div>
          </div>

          <nav aria-label="Primary" className="flex items-center gap-1.5">
            {(
              [
                { id: "dashboard", label: "Dashboard" },
                { id: "knowledge", label: "Knowledge Base" },
                { id: "settings", label: "Settings" },
              ] as const
            ).map((tab) => {
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  aria-current={active ? "page" : undefined}
                  className={`min-h-8 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors ${
                    active
                      ? "bg-slate-800 text-sky-300"
                      : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-200"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </nav>

          <div className="flex items-center gap-2 text-xs">
            {health ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-emerald-300">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" aria-hidden="true" />
                {health.llm_provider}: {health.llm_model} ({health.vector_chunks} chunks)
              </span>
            ) : (
              <span className="rounded-full border border-slate-700 bg-slate-800 px-2.5 py-1 text-slate-400">
                Connecting API...
              </span>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {activeTab === "dashboard" && <Dashboard onHealthUpdate={handleHealthUpdate} />}

        {activeTab === "knowledge" && (
          <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-8 text-center">
            <h1 id="main-content" tabIndex={-1} className="text-lg font-semibold text-slate-100">
              Knowledge Base (Day 5)
            </h1>
            <p className="mt-2 text-sm text-slate-400">
              Drag-and-drop transcript upload, quick post-meeting notes dump, and ChromaDB cluster
              map arrive in Day 5.
            </p>
          </section>
        )}

        {activeTab === "settings" && (
          <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-8 text-center">
            <h1 id="main-content" tabIndex={-1} className="text-lg font-semibold text-slate-100">
              Settings (Day 5)
            </h1>
            <p className="mt-2 text-sm text-slate-400">
              Runtime provider switching, OneDrive/Google Drive watched folder config, and webhook
              testing arrive in Day 5.
            </p>
          </section>
        )}
      </main>
    </div>
  );
}

export default App;
