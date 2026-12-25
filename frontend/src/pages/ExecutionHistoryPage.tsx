import { useEffect, useState } from "react";
import { Activity, BookOpen, Wrench } from "lucide-react";
import { api } from "../api/client";
import { EmptyState, PageHeader, StatusBadge } from "../components/ui";

export default function ExecutionHistoryPage() {
  const [traces, setTraces] = useState<any[]>([]);
  const [research, setResearch] = useState<any[]>([]);
  const [tools, setTools] = useState<any[]>([]);
  const [guardrails, setGuardrails] = useState<any[]>([]);
  const [tab, setTab] = useState<"traces" | "research" | "tools" | "guardrails">("traces");

  useEffect(() => {
    (async () => {
      const [t, r, tl, gr] = await Promise.all([
        api.getAgentTraces(),
        api.getResearchExecutions(),
        api.getTools(),
        api.getGuardrailAudit(),
      ]);
      setTraces(t);
      setResearch(r);
      setTools(tl);
      setGuardrails(gr);
    })();
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Execution History"
        subtitle="Inspect persisted agent traces, 4-stage research runs, and registered MCP tools."
        actions={
          <div className="flex gap-1.5">
            {[
              { id: "traces", label: `Traces (${traces.length})` },
              { id: "research", label: `Research Runs (${research.length})` },
              { id: "tools", label: `MCP Tools (${tools.length})` },
              { id: "guardrails", label: `Guardrail Audit (${guardrails.length})` },
            ].map((item) => (
              <button
                key={item.id}
                onClick={() => setTab(item.id as any)}
                className={`rounded-md px-3 py-1.5 text-xs font-medium ${
                  tab === item.id ? "bg-accent text-white" : "border border-line bg-white text-ink-muted hover:bg-stonebg"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        }
      />

      {tab === "traces" && (
        traces.length === 0 ? (
          <EmptyState
            icon={Activity}
            title="No AI execution traces yet."
            description="Send a message in the AI Coordinator or Mentor Demo Mode to inspect execution traces."
          />
        ) : (
          <div className="space-y-3">
            {traces.map((t) => (
              <details key={t.request_id} className="rounded-lg border border-line bg-white p-4">
                <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-2 text-sm">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-ink-subtle">{t.request_id}</span>
                    <span className="font-medium text-ink">{t.detected_intent}</span>
                    {t.selected_skill && (
                      <span className="rounded border border-line bg-paper px-2 py-0.5 font-mono text-xs text-ink-muted">
                        {t.selected_skill}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-ink-subtle">{t.duration_ms}ms</span>
                    <StatusBadge status={t.execution_status} />
                  </div>
                </summary>
                <div className="mt-3 space-y-2 border-t border-line pt-3 text-xs">
                  <div className="font-mono text-ink-muted">Session: {t.session_id}</div>
                  {t.mcp_tool_calls?.length > 0 && (
                    <div className="font-mono text-accent">
                      MCP Calls: {JSON.stringify(t.mcp_tool_calls)}
                    </div>
                  )}
                  {t.execution_trace?.length > 0 && (
                    <div className="divide-y divide-line rounded border border-line bg-paper">
                      {t.execution_trace.map((st: any, idx: number) => (
                        <div key={idx} className="px-3 py-1.5">
                          <strong>{st.stage}:</strong> <span className="font-mono text-ink-muted">{st.detail}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </details>
            ))}
          </div>
        )
      )}

      {tab === "research" && (
        research.length === 0 ? (
          <EmptyState
            icon={BookOpen}
            title="No research executions yet."
            description="Ask the AI Coordinator to prepare an interview guide for a job position to inspect the 4-stage pipeline."
          />
        ) : (
          <div className="space-y-4">
            {research.map((r) => (
              <div key={r.id} className="space-y-3 rounded-lg border border-line bg-white p-5 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-ink">Research Run #{r.id} (Job #{r.job_id})</span>
                  <StatusBadge status={r.execution_status} />
                </div>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                  <div className="rounded border border-line bg-paper p-3">
                    <div className="font-semibold text-ink">1. Planner</div>
                    <pre className="mt-1 whitespace-pre-wrap font-mono text-[11px] text-ink-muted">
                      {JSON.stringify(r.research_plan, null, 2)}
                    </pre>
                  </div>
                  <div className="rounded border border-line bg-paper p-3">
                    <div className="font-semibold text-ink">2. Researcher (RAG Hits: {r.retrieved_evidence?.length || 0})</div>
                    <ul className="mt-1 list-disc pl-4 text-ink-muted">
                      {(r.retrieved_evidence || []).map((ev: any, i: number) => (
                        <li key={i}>{ev.title} (score: {ev.relevance_score})</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded border border-line bg-paper p-3">
                    <div className="font-semibold text-ink">3. Evaluator</div>
                    <pre className="mt-1 whitespace-pre-wrap font-mono text-[11px] text-ink-muted">
                      {JSON.stringify(r.evaluation, null, 2)}
                    </pre>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )
      )}

      {tab === "tools" && (
        <div className="overflow-x-auto rounded-lg border border-line bg-white">
          <table className="min-w-full divide-y divide-line text-xs">
            <thead className="bg-paper text-left font-medium uppercase text-ink-subtle">
              <tr>
                <th className="px-4 py-3">Tool Name</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Mode</th>
                <th className="px-4 py-3">Description</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {tools.map((tl) => (
                <tr key={tl.name}>
                  <td className="px-4 py-2.5 font-mono font-medium text-accent">
                    <span className="inline-flex items-center gap-1.5">
                      <Wrench className="h-3.5 w-3.5" /> {tl.name}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 capitalize text-ink-muted">{tl.category}</td>
                  <td className="px-4 py-2.5 font-mono text-ink-muted">{tl.mode}</td>
                  <td className="px-4 py-2.5 text-ink">{tl.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "guardrails" && (
        <div className="overflow-x-auto rounded-lg border border-line bg-white">
          <table className="min-w-full divide-y divide-line text-xs">
            <thead className="bg-paper text-left font-medium uppercase text-ink-subtle">
              <tr>
                <th className="px-4 py-3">Event</th>
                <th className="px-4 py-3">Guardrail</th>
                <th className="px-4 py-3">Outcome</th>
                <th className="px-4 py-3">Reason</th>
                <th className="px-4 py-3">Actor / Session</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {guardrails.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-ink-muted">No guardrail audit events recorded yet.</td>
                </tr>
              ) : (
                guardrails.map((g) => (
                  <tr key={g.id}>
                    <td className="px-4 py-2.5 font-medium text-ink">{g.event_type}</td>
                    <td className="px-4 py-2.5 font-mono text-accent">{g.guardrail_id}</td>
                    <td className="px-4 py-2.5"><StatusBadge status={g.outcome} /></td>
                    <td className="px-4 py-2.5 font-mono text-ink-muted">{g.reason_code || "—"}</td>
                    <td className="px-4 py-2.5 font-mono text-ink-subtle">{g.actor} · {g.session_id}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
