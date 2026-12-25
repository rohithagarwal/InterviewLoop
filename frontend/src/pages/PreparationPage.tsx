import { useEffect, useState } from "react";
import { BookOpen, Download, Sparkles } from "lucide-react";
import { api } from "../api/client";
import { EmptyState, Notice, PageHeader } from "../components/ui";
import { Candidate, InterviewGuide } from "../types";

export default function PreparationPage() {
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [guides, setGuides] = useState<InterviewGuide[]>([]);
  const [selectedCandidateId, setSelectedCandidateId] = useState<number | "">("");
  const [duration, setDuration] = useState<number>(45);
  const [activeGuide, setActiveGuide] = useState<InterviewGuide | null>(null);
  const [notes, setNotes] = useState("");
  const [generating, setGenerating] = useState(false);
  const [msg, setMsg] = useState("");

  const load = async () => {
    const [cands, gs] = await Promise.all([api.getCandidates(), api.getGuides()]);
    setCandidates(cands);
    setGuides(gs);
    if (cands.length && selectedCandidateId === "") setSelectedCandidateId(cands[0].id);
    if (gs.length && !activeGuide) {
      setActiveGuide(gs[0]);
      setNotes(gs[0].interviewer_notes || "");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleGenerate = async () => {
    if (!selectedCandidateId) return;
    setGenerating(true);
    setMsg("");
    try {
      await api.generateGuide({ candidate_id: Number(selectedCandidateId), duration_minutes: duration });
      const gs = await api.getGuides();
      setGuides(gs);
      if (gs.length) {
        setActiveGuide(gs[0]);
        setNotes(gs[0].interviewer_notes || "");
      }
      setMsg("Interview guide generated.");
    } finally {
      setGenerating(false);
    }
  };

  const saveNotes = async () => {
    if (!activeGuide) return;
    await api.updateGuide(activeGuide.id, { interviewer_notes: notes });
    setMsg("Notes saved.");
    await load();
  };

  const exportMarkdown = () => {
    if (!activeGuide) return;
    const md = [
      `# Interview Guide: ${activeGuide.candidate_name} (${activeGuide.job_title})`,
      `Duration: ${activeGuide.duration_minutes} minutes\n`,
      `## Agenda`,
      ...activeGuide.agenda.map((a) => `- ${a.section}: ${a.minutes} mins`),
      `\n## Technical Questions`,
      ...activeGuide.technical_questions.map((q) => `- [${q.topic}] ${q.question}`),
      `\n## Practical Scenarios`,
      ...activeGuide.practical_scenarios.map((s) => `- [${s.topic}] ${s.scenario}`),
      `\n## Behavioural Questions`,
      ...activeGuide.behavioural_questions.map((q) => `- [${q.topic}] ${q.question}`),
      `\n## Follow-up Questions`,
      ...activeGuide.follow_up_questions.map((f) => `- ${f}`),
      `\n## Interviewer Notes\n${notes}`,
    ].join("\n");
    const blob = new Blob([md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `interview-guide-${activeGuide.candidate_name.toLowerCase().replace(/\s+/g, "-")}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interview Preparation"
        subtitle="Generate structured, document-style interview guides grounded in actual job requirements."
        actions={
          candidates.length > 0 && (
            <>
              <select
                value={selectedCandidateId}
                onChange={(e) => setSelectedCandidateId(Number(e.target.value))}
                className="rounded-md border border-line bg-white px-3 py-2 text-sm"
              >
                {candidates.map((c) => (
                  <option key={c.id} value={c.id}>{c.full_name}</option>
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
                disabled={generating}
                onClick={handleGenerate}
                className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3.5 py-2 text-sm font-medium text-white hover:bg-accent-hover disabled:opacity-50"
              >
                <Sparkles className="h-4 w-4" /> {generating ? "Generating..." : "Generate guide"}
              </button>
            </>
          )
        }
      />

      {msg && <Notice tone="success">{msg}</Notice>}

      {guides.length === 0 ? (
        <EmptyState
          icon={BookOpen}
          title="No interview guides yet."
          description={
            candidates.length === 0
              ? "Add a job position and candidate first, then generate a structured interview guide."
              : "Select a candidate above and generate a structured interview guide."
          }
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
          <div className="space-y-2">
            <div className="text-xs font-medium uppercase tracking-wider text-ink-subtle">Saved guides</div>
            {guides.map((g) => (
              <button
                key={g.id}
                onClick={() => {
                  setActiveGuide(g);
                  setNotes(g.interviewer_notes || "");
                }}
                className={`w-full rounded-md border p-3 text-left text-sm transition ${
                  activeGuide?.id === g.id ? "border-accent bg-accent-tint/50" : "border-line bg-white hover:bg-stonebg/60"
                }`}
              >
                <div className="font-medium text-ink">{g.candidate_name}</div>
                <div className="text-xs text-ink-muted">{g.job_title} · {g.duration_minutes}m</div>
              </button>
            ))}
          </div>

          {activeGuide && (
            <article className="lg:col-span-3 space-y-6 rounded-lg border border-line bg-white p-6 sm:p-8">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-5">
                <div>
                  <h2 className="font-serif text-2xl font-medium text-ink">
                    {activeGuide.candidate_name}
                  </h2>
                  <p className="mt-0.5 text-sm text-ink-muted">
                    {activeGuide.job_title} · {activeGuide.duration_minutes}-minute interview plan
                  </p>
                </div>
                <button
                  onClick={exportMarkdown}
                  className="inline-flex items-center gap-1.5 rounded-md border border-line px-3 py-1.5 text-xs font-medium text-ink hover:bg-stonebg"
                >
                  <Download className="h-3.5 w-3.5" /> Export Markdown
                </button>
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {activeGuide.agenda.map((a) => (
                  <div key={a.section} className="rounded-md border border-line bg-paper p-3">
                    <div className="font-mono text-xs text-ink-subtle">{a.minutes} min</div>
                    <div className="mt-0.5 text-xs font-medium text-ink">{a.section}</div>
                  </div>
                ))}
              </div>

              <section className="space-y-2.5">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-subtle">Technical Questions</h3>
                <div className="divide-y divide-line rounded-md border border-line">
                  {activeGuide.technical_questions.map((q) => (
                    <div key={q.id} className="p-3.5 text-sm leading-relaxed text-ink">
                      <span className="mr-2 rounded border border-line bg-paper px-1.5 py-0.5 text-xs font-medium text-ink-muted">
                        {q.topic}
                      </span>
                      {q.question}
                    </div>
                  ))}
                </div>
              </section>

              <section className="space-y-2.5">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-subtle">Practical Scenarios</h3>
                <div className="space-y-2">
                  {activeGuide.practical_scenarios.map((s) => (
                    <div key={s.id} className="rounded-md border border-line bg-paper p-3.5 text-sm leading-relaxed text-ink">
                      <span className="mr-2 rounded border border-line bg-white px-1.5 py-0.5 text-xs font-medium text-ink-muted">
                        {s.topic}
                      </span>
                      {s.scenario}
                    </div>
                  ))}
                </div>
              </section>

              <section className="space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-subtle">Behavioural &amp; Follow-ups</h3>
                <ul className="list-disc space-y-1.5 pl-5 text-sm text-ink">
                  {activeGuide.behavioural_questions.map((b) => (
                    <li key={b.id}>{b.question}</li>
                  ))}
                  {activeGuide.follow_up_questions.map((f, idx) => (
                    <li key={idx} className="text-ink-muted">{f}</li>
                  ))}
                </ul>
              </section>

              {activeGuide.sources.length > 0 && (
                <section className="rounded-md border border-line bg-paper p-4">
                  <div className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-ink-subtle">Grounded References</div>
                  {activeGuide.sources.map((src, i) => (
                    <div key={i} className="text-xs text-ink-muted">
                      {src.title} — {src.source}
                    </div>
                  ))}
                </section>
              )}

              <section className="space-y-2 border-t border-line pt-5">
                <label className="block text-xs font-semibold uppercase tracking-wider text-ink-subtle">Interviewer Notes</label>
                <textarea
                  rows={3}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="w-full rounded-md border border-line bg-paper p-3 text-sm focus:border-accent focus:outline-none"
                />
                <button
                  onClick={saveNotes}
                  className="rounded-md bg-ink px-3.5 py-1.5 text-xs font-medium text-white hover:bg-ink/90"
                >
                  Save notes
                </button>
              </section>
            </article>
          )}
        </div>
      )}
    </div>
  );
}
