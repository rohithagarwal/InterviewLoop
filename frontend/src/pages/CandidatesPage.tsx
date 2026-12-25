import { useEffect, useMemo, useState } from "react";
import { ArrowUpDown, Download, Plus, Search, Trash2, Upload, Users } from "lucide-react";
import { API_ORIGIN, api } from "../api/client";
import { EmptyState, Notice, PageHeader } from "../components/ui";
import { Candidate, Job } from "../types";

export default function CandidatesPage() {
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [sortAsc, setSortAsc] = useState(true);
  const [showAdd, setShowAdd] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    location: "",
    years_experience: 0,
    skills: "",
    job_id: "" as string | number,
    interview_status: "shortlisted",
    notes: "",
  });

  const load = async () => {
    setLoading(true);
    try {
      const [c, j] = await Promise.all([api.getCandidates(), api.getJobs()]);
      setCandidates(c);
      setJobs(j);
      if (j.length > 0 && form.job_id === "") {
        setForm((f) => ({ ...f, job_id: j[0].id }));
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMsg("");
    if (!form.full_name.trim() || !form.email.trim()) {
      setError("Full name and email are required.");
      return;
    }
    try {
      await api.createCandidate({
        ...form,
        job_id: form.job_id ? Number(form.job_id) : null,
        skills: form.skills.split(",").map((s) => s.trim()).filter(Boolean),
      });
      setShowAdd(false);
      setForm({ ...form, full_name: "", email: "", phone: "", location: "", skills: "", notes: "" });
      setMsg("Candidate added.");
      await load();
    } catch (err: any) {
      setError(err.message || "Could not add candidate.");
    }
  };

  const handleCsvImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    try {
      const res = await api.importCandidatesCsv(file);
      setMsg(`CSV imported: ${res.created} added, ${res.skipped} skipped.`);
      await load();
    } catch (err: any) {
      setError(err.message || "CSV import failed.");
    }
  };

  const handleDelete = async (id: number) => {
    await api.deleteCandidate(id);
    setConfirmDeleteId(null);
    setMsg("Candidate removed.");
    await load();
  };

  const jobMap = useMemo(() => Object.fromEntries(jobs.map((j) => [j.id, j.title])), [jobs]);

  const visible = useMemo(() => {
    const q = search.toLowerCase();
    return candidates
      .filter((c) => {
        if (filterStatus && c.interview_status !== filterStatus) return false;
        if (!q) return true;
        return (
          c.full_name.toLowerCase().includes(q) ||
          c.email.toLowerCase().includes(q) ||
          c.skills.some((s) => s.toLowerCase().includes(q))
        );
      })
      .sort((a, b) =>
        sortAsc ? a.full_name.localeCompare(b.full_name) : b.full_name.localeCompare(a.full_name)
      );
  }, [candidates, filterStatus, search, sortAsc]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Candidates"
        subtitle="Manage candidate profiles, job assignments, and CSV imports."
        actions={
          <>
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-line bg-white px-3 py-2 text-sm font-medium text-ink hover:bg-stonebg">
              <Upload className="h-4 w-4 text-ink-muted" /> Import CSV
              <input type="file" accept=".csv" onChange={handleCsvImport} className="hidden" />
            </label>
            {candidates.length > 0 && (
              <a
                href={`${API_ORIGIN}/api/candidates/export-csv`}
                className="inline-flex items-center gap-1.5 rounded-md border border-line bg-white px-3 py-2 text-sm font-medium text-ink hover:bg-stonebg"
              >
                <Download className="h-4 w-4 text-ink-muted" /> Export CSV
              </a>
            )}
            <button
              onClick={() => setShowAdd(!showAdd)}
              className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3.5 py-2 text-sm font-medium text-white hover:bg-accent-hover"
            >
              <Plus className="h-4 w-4" /> Add candidate
            </button>
          </>
        }
      />

      {error && <Notice tone="error">{error}</Notice>}
      {msg && <Notice tone="success">{msg}</Notice>}

      {showAdd && (
        <form onSubmit={handleAdd} className="space-y-4 rounded-lg border border-line bg-white p-6">
          <h2 className="text-sm font-semibold text-ink">New candidate</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-ink-muted">Full name *</label>
              <input
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-ink-muted">Email *</label>
              <input
                required
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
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
              <label className="mb-1 block text-xs font-medium text-ink-muted">Job position</label>
              <select
                value={form.job_id}
                onChange={(e) => setForm({ ...form, job_id: e.target.value ? Number(e.target.value) : "" })}
                className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
              >
                <option value="">Unassigned</option>
                {jobs.map((j) => (
                  <option key={j.id} value={j.id}>{j.title}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-ink-muted">Years of experience</label>
              <input
                type="number"
                min={0}
                value={form.years_experience}
                onChange={(e) => setForm({ ...form, years_experience: Number(e.target.value) })}
                className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-ink-muted">Status</label>
              <select
                value={form.interview_status}
                onChange={(e) => setForm({ ...form, interview_status: e.target.value })}
                className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
              >
                <option value="shortlisted">shortlisted</option>
                <option value="screening">screening</option>
                <option value="scheduled">scheduled</option>
                <option value="completed">completed</option>
              </select>
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-ink-muted">Skills (comma-separated)</label>
            <input
              value={form.skills}
              onChange={(e) => setForm({ ...form, skills: e.target.value })}
              placeholder="Python, FastAPI, SQLAlchemy"
              className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
            />
          </div>
          <div className="flex items-center gap-2">
            <button type="submit" className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover">
              Save candidate
            </button>
            <button
              type="button"
              onClick={() => setShowAdd(false)}
              className="rounded-md border border-line px-4 py-2 text-sm font-medium text-ink-muted hover:bg-stonebg"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <p className="text-sm text-ink-muted">Loading candidates...</p>
      ) : candidates.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No candidates yet."
          description="Add a candidate or import an existing candidate list."
          action={
            <button
              onClick={() => setShowAdd(true)}
              className="inline-flex items-center gap-1.5 rounded-md bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover"
            >
              <Plus className="h-4 w-4" /> Add candidate
            </button>
          }
        />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="relative max-w-xs flex-1">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-ink-subtle" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name, email, or skill..."
                className="w-full rounded-md border border-line bg-white py-2 pl-9 pr-3 text-sm focus:border-accent focus:outline-none"
              />
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {["", "shortlisted", "screening", "scheduled", "completed"].map((st) => (
                <button
                  key={st || "all"}
                  onClick={() => setFilterStatus(st)}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium capitalize ${
                    filterStatus === st
                      ? "bg-accent text-white"
                      : "border border-line bg-white text-ink-muted hover:bg-stonebg"
                  }`}
                >
                  {st || "All"}
                </button>
              ))}
              <button
                onClick={() => setSortAsc(!sortAsc)}
                className="inline-flex items-center gap-1 rounded-md border border-line bg-white px-2.5 py-1 text-xs font-medium text-ink-muted hover:bg-stonebg"
              >
                <ArrowUpDown className="h-3.5 w-3.5" /> Name
              </button>
            </div>
          </div>

          <div className="overflow-x-auto rounded-lg border border-line bg-white">
            <table className="min-w-full divide-y divide-line text-sm">
              <thead className="bg-paper text-left text-xs font-medium uppercase tracking-wider text-ink-subtle">
                <tr>
                  <th className="px-4 py-3">Candidate</th>
                  <th className="px-4 py-3">Position</th>
                  <th className="px-4 py-3">Skills</th>
                  <th className="px-4 py-3">Exp</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {visible.map((c) => (
                  <tr key={c.id} className="hover:bg-paper/70">
                    <td className="px-4 py-3">
                      <div className="font-medium text-ink">{c.full_name}</div>
                      <div className="text-xs text-ink-muted">{c.email}{c.location ? ` · ${c.location}` : ""}</div>
                    </td>
                    <td className="px-4 py-3 text-ink-muted">{c.job_id ? jobMap[c.job_id] || "—" : "—"}</td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {c.skills.slice(0, 4).map((s) => (
                          <span key={s} className="rounded border border-line bg-paper px-1.5 py-0.5 text-xs text-ink">
                            {s}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-ink-muted">{c.years_experience}y</td>
                    <td className="px-4 py-3">
                      <select
                        aria-label={`Status for ${c.full_name}`}
                        value={c.interview_status}
                        onChange={async (e) => {
                          const next = e.target.value;
                          await api.updateCandidate(c.id, { interview_status: next });
                          setMsg(`Updated ${c.full_name} status to ${next}.`);
                          await load();
                        }}
                        className="rounded border border-line bg-paper px-2 py-1 text-xs font-medium text-ink focus:border-accent focus:outline-none"
                      >
                        <option value="shortlisted">shortlisted</option>
                        <option value="screening">screening</option>
                        <option value="scheduled">scheduled</option>
                        <option value="completed">completed</option>
                      </select>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {confirmDeleteId === c.id ? (
                        <span className="inline-flex items-center gap-1.5">
                          <button
                            onClick={() => handleDelete(c.id)}
                            className="rounded bg-rose-700 px-2 py-1 text-xs font-medium text-white"
                          >
                            Confirm
                          </button>
                          <button
                            onClick={() => setConfirmDeleteId(null)}
                            className="rounded border border-line px-2 py-1 text-xs text-ink-muted"
                          >
                            Cancel
                          </button>
                        </span>
                      ) : (
                        <button
                          onClick={() => setConfirmDeleteId(c.id)}
                          aria-label={`Delete ${c.full_name}`}
                          className="rounded p-1 text-ink-subtle hover:bg-stonebg hover:text-rose-700"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
