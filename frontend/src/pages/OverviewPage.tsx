import { useEffect, useState } from "react";
import { ArrowRight, Briefcase, Calendar, Check, FileText, Users } from "lucide-react";
import { api } from "../api/client";
import { EmptyState, PageHeader, StatusBadge, parseUtcDate } from "../components/ui";
import { Interview } from "../types";

export default function OverviewPage({ onNavigate }: { onNavigate: (tab: string) => void }) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      setData(await api.getDashboard());
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const approveOne = async (id: number) => {
    await api.approveSchedule([id]);
    await load();
  };

  if (loading) return <div className="py-12 text-sm text-ink-muted">Loading workspace...</div>;
  if (!data) return null;

  const { metrics, upcoming_interviews, pending_confirmations, awaiting_feedback } = data;
  const isWorkspaceEmpty =
    metrics.total_candidates === 0 &&
    metrics.upcoming_interviews === 0 &&
    metrics.pending_approvals === 0 &&
    metrics.awaiting_feedback === 0;

  return (
    <div className="space-y-8">
      <PageHeader
        title="Overview"
        subtitle="Current interview operations, pending approvals, and feedback tasks."
      />

      {isWorkspaceEmpty ? (
        <div className="space-y-6">
          <EmptyState
            icon={Briefcase}
            title="Your interview workspace is ready."
            description="Create your first job position to get started, then add candidates and configure interviewer availability."
            action={
              <button
                onClick={() => onNavigate("jobs")}
                className="inline-flex items-center gap-2 rounded-md bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover"
              >
                Create job position <ArrowRight className="h-4 w-4" />
              </button>
            }
          />

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {[
              { step: "01", title: "Define a job position", desc: "Add role requirements, skills, and reference notes.", tab: "jobs", icon: Briefcase },
              { step: "02", title: "Add candidates", desc: "Create profiles or import an existing CSV list.", tab: "candidates", icon: Users },
              { step: "03", title: "Configure interviewers", desc: "Set specialisations and available time windows.", tab: "schedule", icon: Calendar },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.step}
                  onClick={() => onNavigate(item.tab)}
                  className="group flex flex-col items-start rounded-lg border border-line bg-white p-5 text-left transition hover:border-accent-border"
                >
                  <div className="flex w-full items-center justify-between">
                    <span className="font-mono text-xs text-ink-subtle">{item.step}</span>
                    <Icon className="h-4 w-4 text-ink-subtle group-hover:text-accent" />
                  </div>
                  <div className="mt-3 text-sm font-medium text-ink">{item.title}</div>
                  <div className="mt-1 text-xs leading-relaxed text-ink-muted">{item.desc}</div>
                </button>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="space-y-8">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              { label: "Candidates", value: metrics.total_candidates },
              { label: "Confirmed upcoming", value: metrics.upcoming_interviews },
              { label: "Pending approvals", value: metrics.pending_approvals },
              { label: "Awaiting feedback", value: metrics.awaiting_feedback },
            ].map((m) => (
              <div key={m.label} className="rounded-lg border border-line bg-white px-5 py-4">
                <div className="text-xs font-medium text-ink-muted">{m.label}</div>
                <div className="mt-1.5 font-serif text-3xl font-medium text-ink">{m.value}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="rounded-lg border border-line bg-white p-5">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-ink">Pending approvals</h2>
                <button onClick={() => onNavigate("schedule")} className="text-xs font-medium text-accent hover:underline">
                  View schedule
                </button>
              </div>
              {pending_confirmations.length === 0 ? (
                <p className="text-sm text-ink-muted">No pending interview proposals.</p>
              ) : (
                <div className="divide-y divide-line">
                  {pending_confirmations.map((iv: Interview) => (
                    <div key={iv.id} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                      <div className="min-w-0">
                        <div className="truncate text-sm font-medium text-ink">{iv.candidate_name}</div>
                        <div className="text-xs text-ink-muted">
                          {iv.job_title || "Role"} · {iv.interviewer_name} ·{" "}
                          {iv.scheduled_start ? parseUtcDate(iv.scheduled_start).toLocaleString() : "TBD"}
                        </div>
                      </div>
                      <button
                        onClick={() => approveOne(iv.id)}
                        className="inline-flex shrink-0 items-center gap-1 rounded bg-accent px-2.5 py-1 text-xs font-medium text-white hover:bg-accent-hover"
                      >
                        <Check className="h-3.5 w-3.5" /> Approve
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </section>

            <section className="rounded-lg border border-line bg-white p-5">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-ink">Upcoming interviews</h2>
                <button onClick={() => onNavigate("copilot")} className="text-xs font-medium text-accent hover:underline">
                  Open copilot
                </button>
              </div>
              {upcoming_interviews.length === 0 ? (
                <p className="text-sm text-ink-muted">No confirmed interviews scheduled yet.</p>
              ) : (
                <div className="divide-y divide-line">
                  {upcoming_interviews.map((iv: Interview) => (
                    <div key={iv.id} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                      <div className="min-w-0">
                        <div className="truncate text-sm font-medium text-ink">{iv.candidate_name}</div>
                        <div className="text-xs text-ink-muted">
                          {iv.round_name} · {iv.interviewer_name} ·{" "}
                          {iv.scheduled_start ? parseUtcDate(iv.scheduled_start).toLocaleString() : "TBD"}
                        </div>
                      </div>
                      <StatusBadge status={iv.status} />
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          <section className="rounded-lg border border-line bg-white p-5">
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4 text-ink-muted" />
                <h2 className="text-sm font-semibold text-ink">Completed interviews awaiting feedback</h2>
              </div>
              <button onClick={() => onNavigate("summaries")} className="text-xs font-medium text-accent hover:underline">
                Review summaries
              </button>
            </div>
            {awaiting_feedback.length === 0 ? (
              <p className="text-sm text-ink-muted">No completed interviews are awaiting feedback.</p>
            ) : (
              <div className="divide-y divide-line">
                {awaiting_feedback.map((iv: Interview) => (
                  <div key={iv.id} className="flex items-center justify-between py-2.5 text-sm">
                    <span className="font-medium text-ink">{iv.candidate_name}</span>
                    <span className="text-xs text-ink-muted">
                      {iv.job_title} · {iv.interviewer_name}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
