import { useEffect, useState } from "react";
import { Briefcase, Plus, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { EmptyState, Notice, PageHeader, StatusBadge } from "../components/ui";
import { Job } from "../types";

export default function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [form, setForm] = useState({
    title: "",
    department: "",
    location: "Remote / Hybrid",
    experience_level: "Mid-Level (2-5 years)",
    required_skills: "",
    description: "",
  });

  const load = async () => {
    setLoading(true);
    try {
      setJobs(await api.getJobs());
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    if (!form.title.trim() || !form.department.trim() || !form.description.trim()) {
      setError("Title, department, and job description are required.");
      return;
    }
    try {
      await api.createJob({
        ...form,
        required_skills: form.required_skills.split(",").map((s) => s.trim()).filter(Boolean),
      });
      setForm({
        title: "",
        department: "",
        location: "Remote / Hybrid",
        experience_level: "Mid-Level (2-5 years)",
        required_skills: "",
        description: "",
      });
      setShowForm(false);
      setSuccess("Job position created.");
      await load();
    } catch (err: any) {
      setError(err.message || "Could not create job position.");
    }
  };

  const handleDelete = async (id: number) => {
    await api.deleteJob(id);
    setConfirmDeleteId(null);
    setSuccess("Job position removed.");
    await load();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Jobs"
        subtitle="Define open positions, required technical skills, and role descriptions."
        actions={
          <button
            onClick={() => setShowForm(!showForm)}
            className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3.5 py-2 text-sm font-medium text-white hover:bg-accent-hover"
          >
            <Plus className="h-4 w-4" /> New job position
          </button>
        }
      />

      {error && <Notice tone="error">{error}</Notice>}
      {success && <Notice tone="success">{success}</Notice>}

      {showForm && (
        <form onSubmit={handleSubmit} className="space-y-4 rounded-lg border border-line bg-white p-6">
          <h2 className="text-sm font-semibold text-ink">Create job position</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-ink-muted">Role title *</label>
              <input
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g. Senior Python Developer"
                className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-ink-muted">Department *</label>
              <input
                required
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
                placeholder="e.g. Platform Engineering"
                className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-ink-muted">Location</label>
              <input
                value={form.location}
                onChange={(e) => setForm({ ...form, location: e.target.value })}
                className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-ink-muted">Experience level</label>
              <input
                value={form.experience_level}
                onChange={(e) => setForm({ ...form, experience_level: e.target.value })}
                className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-ink-muted">Required skills (comma-separated)</label>
            <input
              value={form.required_skills}
              onChange={(e) => setForm({ ...form, required_skills: e.target.value })}
              placeholder="Python, FastAPI, PostgreSQL, Pytest"
              className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-ink-muted">Role description *</label>
            <textarea
              required
              rows={4}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Describe core responsibilities and technical expectations..."
              className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
            />
          </div>
          <div className="flex items-center gap-2">
            <button type="submit" className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover">
              Save job
            </button>
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-md border border-line px-4 py-2 text-sm font-medium text-ink-muted hover:bg-stonebg"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <p className="text-sm text-ink-muted">Loading jobs...</p>
      ) : jobs.length === 0 ? (
        <EmptyState
          icon={Briefcase}
          title="No job positions yet."
          description="Create a job position to define required skills, generate tailored interview guides, and match candidates."
          action={
            <button
              onClick={() => setShowForm(true)}
              className="inline-flex items-center gap-1.5 rounded-md bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover"
            >
              <Plus className="h-4 w-4" /> Create first job
            </button>
          }
        />
      ) : (
        <div className="divide-y divide-line rounded-lg border border-line bg-white">
          {jobs.map((job) => (
            <div key={job.id} className="flex flex-col justify-between gap-4 p-5 sm:flex-row sm:items-start">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h3 className="text-base font-semibold text-ink">{job.title}</h3>
                  <StatusBadge status={job.status} />
                </div>
                <p className="text-xs text-ink-muted">
                  {job.department} · {job.location} · {job.experience_level}
                </p>
                <p className="max-w-3xl text-sm leading-relaxed text-ink-muted">{job.description}</p>
                {job.required_skills.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {job.required_skills.map((s) => (
                      <span key={s} className="rounded border border-line bg-paper px-2 py-0.5 text-xs text-ink">
                        {s}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              <div className="shrink-0">
                {confirmDeleteId === job.id ? (
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleDelete(job.id)}
                      className="rounded bg-rose-700 px-2.5 py-1 text-xs font-medium text-white hover:bg-rose-800"
                    >
                      Confirm delete
                    </button>
                    <button
                      onClick={() => setConfirmDeleteId(null)}
                      className="rounded border border-line px-2.5 py-1 text-xs text-ink-muted"
                    >
                      Cancel
                    </button>
                  </div>
                ) : (
                  <button
                    onClick={() => setConfirmDeleteId(job.id)}
                    aria-label={`Delete ${job.title}`}
                    className="rounded p-1.5 text-ink-subtle hover:bg-stonebg hover:text-rose-700"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
