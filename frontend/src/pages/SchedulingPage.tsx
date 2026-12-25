import { useEffect, useState } from "react";
import { Calendar, Check, Plus, RefreshCw, Trash2, XCircle } from "lucide-react";
import { api } from "../api/client";
import { EmptyState, Notice, PageHeader, StatusBadge, parseUtcDate } from "../components/ui";
import { Interview, Interviewer, Job } from "../types";

export default function SchedulingPage() {
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [interviewers, setInterviewers] = useState<Interviewer[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [jobQuery, setJobQuery] = useState("");
  const [duration, setDuration] = useState(30);
  const [showAddIv, setShowAddIv] = useState(false);
  const [ivForm, setIvForm] = useState({ full_name: "", email: "", role_title: "", specialisations: "" });
  const [slotForm, setSlotForm] = useState<{ interviewerId: number | null; start: string; end: string }>({
    interviewerId: null,
    start: "",
    end: "",
  });
  const [msg, setMsg] = useState("");
  const [conflicts, setConflicts] = useState<{ candidate_name: string; reason: string }[]>([]);
  const [error, setError] = useState("");

  const load = async () => {
    const [ivs, ivrs, js] = await Promise.all([api.getInterviews(), api.getInterviewers(), api.getJobs()]);
    setInterviews(ivs);
    setInterviewers(ivrs);
    setJobs(js);
    if (js.length && !jobQuery) setJobQuery(js[0].title);
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreateInterviewer = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.createInterviewer({
        ...ivForm,
        specialisations: ivForm.specialisations.split(",").map((s) => s.trim()).filter(Boolean),
      });
      setIvForm({ full_name: "", email: "", role_title: "", specialisations: "" });
      setShowAddIv(false);
      setMsg("Interviewer added.");
      await load();
    } catch (err: any) {
      setError(err.message || "Could not add interviewer.");
    }
  };

  const handleAddSlot = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!slotForm.interviewerId || !slotForm.start || !slotForm.end) return;
    setError("");
    try {
      await api.addAvailability(slotForm.interviewerId, {
        start_time: new Date(slotForm.start).toISOString(),
        end_time: new Date(slotForm.end).toISOString(),
        note: "Manual availability",
      });
      setSlotForm({ interviewerId: null, start: "", end: "" });
      setMsg("Availability window added.");
      await load();
    } catch (err: any) {
      setError(err.message || "Could not add availability window.");
    }
  };

  const handlePropose = async () => {
    setError("");
    const res = await api.proposeSchedule({ job_title_query: jobQuery || undefined, duration_minutes: duration });
    setConflicts(res.conflicts || []);
    setMsg(`Proposed ${res.proposed.length} interview(s) awaiting approval. Conflicts/skipped: ${res.conflicts.length}.`);
    await load();
  };

  const handleApproveAll = async () => {
    const pendingIds = interviews.filter((i) => i.status === "pending_approval").map((i) => i.id);
    if (!pendingIds.length) return;
    await api.approveSchedule(pendingIds);
    setMsg(`Confirmed ${pendingIds.length} booking(s).`);
    await load();
  };

  const handleReschedule = async (id: number) => {
    const res = await api.rescheduleInterview(id);
    setMsg(
      res.rescheduled
        ? `Proposed new slot for Interview #${id} at ${new Date(res.new_start).toLocaleString()}.`
        : res.reason
    );
    await load();
  };

  const handleCancel = async (id: number) => {
    await api.cancelInterview(id);
    setMsg(`Cancelled Interview #${id}.`);
    await load();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interview Schedule"
        subtitle="Configure interviewers and availability, match shortlisted candidates, and approve bookings."
        actions={
          <>
            {jobs.length > 0 && (
              <>
                <select
                  value={jobQuery}
                  onChange={(e) => setJobQuery(e.target.value)}
                  className="rounded-md border border-line bg-white px-3 py-2 text-sm"
                >
                  {jobs.map((j) => (
                    <option key={j.id} value={j.title}>{j.title}</option>
                  ))}
                </select>
                <select
                  value={duration}
                  onChange={(e) => setDuration(Number(e.target.value))}
                  className="rounded-md border border-line bg-white px-3 py-2 text-sm"
                >
                  <option value={30}>30 min</option>
                  <option value={45}>45 min</option>
                  <option value={60}>60 min</option>
                </select>
                <button
                  onClick={handlePropose}
                  disabled={interviewers.length === 0}
                  className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3.5 py-2 text-sm font-medium text-white hover:bg-accent-hover disabled:opacity-40"
                >
                  <Calendar className="h-4 w-4" /> Propose slots
                </button>
              </>
            )}
            {interviews.some((i) => i.status === "pending_approval") && (
              <button
                onClick={handleApproveAll}
                className="inline-flex items-center gap-1.5 rounded-md border border-accent bg-accent-tint px-3.5 py-2 text-sm font-medium text-accent hover:bg-accent hover:text-white"
              >
                <Check className="h-4 w-4" /> Approve pending
              </button>
            )}
          </>
        }
      />

      {error && <Notice tone="error">{error}</Notice>}
      {msg && <Notice tone="success">{msg}</Notice>}
      {conflicts.length > 0 && (
        <Notice tone="warning">
          <div className="font-medium">Scheduling conflicts / skipped candidates:</div>
          <ul className="mt-1 list-disc pl-4 text-xs">
            {conflicts.map((c, idx) => (
              <li key={idx}>
                <strong>{c.candidate_name}:</strong> {c.reason}
              </li>
            ))}
          </ul>
        </Notice>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-4">
          {interviews.length === 0 ? (
            <EmptyState
              icon={Calendar}
              title="No interviews scheduled."
              description="Create an interview after adding a candidate, job position, and interviewer availability."
            />
          ) : (
            <div className="divide-y divide-line rounded-lg border border-line bg-white">
              {interviews.map((iv) => (
                <div key={iv.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-ink-subtle">#{iv.id}</span>
                      <span className="font-medium text-ink">{iv.candidate_name}</span>
                      <span className="text-xs text-ink-muted">({iv.job_title || "Role"})</span>
                    </div>
                    <div className="mt-0.5 text-xs text-ink-muted">
                      {iv.interviewer_name || "Unassigned"} ·{" "}
                      {iv.scheduled_start ? parseUtcDate(iv.scheduled_start).toLocaleString() : "Unscheduled"} ·{" "}
                      {iv.duration_minutes}m
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={iv.status} />
                    {iv.status === "pending_approval" && (
                      <button
                        onClick={async () => {
                          await api.approveSchedule([iv.id]);
                          await load();
                        }}
                        className="rounded bg-accent px-2.5 py-1 text-xs font-medium text-white hover:bg-accent-hover"
                      >
                        Approve
                      </button>
                    )}
                    {iv.status !== "completed" && iv.status !== "cancelled" && (
                      <>
                        <button
                          onClick={() => handleReschedule(iv.id)}
                          title="Find alternative slot"
                          className="rounded border border-line p-1.5 text-ink-muted hover:bg-stonebg"
                        >
                          <RefreshCw className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => handleCancel(iv.id)}
                          title="Cancel interview"
                          className="rounded border border-line p-1.5 text-rose-700 hover:bg-rose-50"
                        >
                          <XCircle className="h-3.5 w-3.5" />
                        </button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-4">
          <div className="rounded-lg border border-line bg-white p-5">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-ink">Interviewers &amp; Availability</h2>
              <button
                onClick={() => setShowAddIv(!showAddIv)}
                className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
              >
                <Plus className="h-3.5 w-3.5" /> Add interviewer
              </button>
            </div>

            {showAddIv && (
              <form onSubmit={handleCreateInterviewer} className="mb-4 space-y-2.5 rounded-md border border-line bg-paper p-3">
                <input
                  required
                  placeholder="Full name *"
                  value={ivForm.full_name}
                  onChange={(e) => setIvForm({ ...ivForm, full_name: e.target.value })}
                  className="w-full rounded border border-line bg-white px-2.5 py-1.5 text-xs"
                />
                <input
                  required
                  type="email"
                  placeholder="Email *"
                  value={ivForm.email}
                  onChange={(e) => setIvForm({ ...ivForm, email: e.target.value })}
                  className="w-full rounded border border-line bg-white px-2.5 py-1.5 text-xs"
                />
                <input
                  required
                  placeholder="Role title *"
                  value={ivForm.role_title}
                  onChange={(e) => setIvForm({ ...ivForm, role_title: e.target.value })}
                  className="w-full rounded border border-line bg-white px-2.5 py-1.5 text-xs"
                />
                <input
                  placeholder="Specialisations (comma-separated)"
                  value={ivForm.specialisations}
                  onChange={(e) => setIvForm({ ...ivForm, specialisations: e.target.value })}
                  className="w-full rounded border border-line bg-white px-2.5 py-1.5 text-xs"
                />
                <button type="submit" className="w-full rounded bg-accent py-1.5 text-xs font-medium text-white">
                  Save interviewer
                </button>
              </form>
            )}

            {interviewers.length === 0 ? (
              <p className="text-xs text-ink-muted">No interviewers configured yet. Add an interviewer to set availability.</p>
            ) : (
              <div className="space-y-3">
                {interviewers.map((iv) => (
                  <div key={iv.id} className="rounded-md border border-line p-3">
                    <div className="flex items-start justify-between">
                      <div>
                        <div className="text-sm font-medium text-ink">{iv.full_name}</div>
                        <div className="text-xs text-ink-muted">{iv.role_title}</div>
                      </div>
                      <button
                        onClick={async () => {
                          await api.deleteInterviewer(iv.id);
                          await load();
                        }}
                        aria-label={`Remove ${iv.full_name}`}
                        className="text-ink-subtle hover:text-rose-700"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1">
                      {iv.specialisations.map((s) => (
                        <span key={s} className="rounded border border-line bg-paper px-1.5 py-0.5 text-[11px] text-ink">
                          {s}
                        </span>
                      ))}
                    </div>
                    <div className="mt-2.5 space-y-1 border-t border-line pt-2">
                      {iv.availability_slots.length === 0 ? (
                        <div className="text-[11px] text-ink-subtle">No availability windows added.</div>
                      ) : (
                        iv.availability_slots.map((sl) => (
                          <div key={sl.id} className="flex items-center justify-between text-[11px] text-ink-muted">
                            <span>
                              {parseUtcDate(sl.start_time).toLocaleString()} – {parseUtcDate(sl.end_time).toLocaleTimeString()}
                            </span>
                            <button
                              onClick={async () => {
                                await api.deleteAvailability(sl.id);
                                await load();
                              }}
                              className="text-ink-subtle hover:text-rose-700"
                            >
                              ×
                            </button>
                          </div>
                        ))
                      )}
                      <button
                        onClick={() => setSlotForm({ interviewerId: iv.id, start: "", end: "" })}
                        className="text-[11px] font-medium text-accent hover:underline"
                      >
                        + Add availability window
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {slotForm.interviewerId && (
              <form onSubmit={handleAddSlot} className="mt-4 space-y-2 rounded-md border border-accent-border bg-accent-tint/40 p-3">
                <div className="text-xs font-medium text-ink">New availability window</div>
                <input
                  required
                  type="datetime-local"
                  value={slotForm.start}
                  onChange={(e) => setSlotForm({ ...slotForm, start: e.target.value })}
                  className="w-full rounded border border-line bg-white px-2 py-1 text-xs"
                />
                <input
                  required
                  type="datetime-local"
                  value={slotForm.end}
                  onChange={(e) => setSlotForm({ ...slotForm, end: e.target.value })}
                  className="w-full rounded border border-line bg-white px-2 py-1 text-xs"
                />
                <div className="flex gap-2">
                  <button type="submit" className="rounded bg-accent px-3 py-1 text-xs font-medium text-white">
                    Save slot
                  </button>
                  <button
                    type="button"
                    onClick={() => setSlotForm({ interviewerId: null, start: "", end: "" })}
                    className="rounded border border-line bg-white px-3 py-1 text-xs text-ink-muted"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
