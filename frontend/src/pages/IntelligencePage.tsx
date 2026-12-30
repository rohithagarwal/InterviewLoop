import { useEffect, useState } from "react";
import { Check, FileText, Sparkles } from "lucide-react";
import { api } from "../api/client";
import { EmptyState, Notice, PageHeader, StatusBadge } from "../components/ui";
import { Interview } from "../types";

interface CriterionScore {
  criterion: string;
  score: number;
  max_score?: number;
  rationale?: string;
}

export default function IntelligencePage() {
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [selectedId, setSelectedId] = useState<number | "">("");
  const [intel, setIntel] = useState<any>(null);
  const [summaryText, setSummaryText] = useState("");
  const [techFeedback, setTechFeedback] = useState("");
  const [criteria, setCriteria] = useState<CriterionScore[]>([]);
  const [improvementsText, setImprovementsText] = useState("");
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const loadIntel = async (id: number) => {
    const res = await api.getIntelligence(id);
    setIntel(res);
    setSummaryText(res.summary?.concise_summary || "");
    setTechFeedback(res.feedback?.technical_feedback || "");
    const rawCrit = res.feedback?.evaluation_criteria || res.summary?.technical_observations?.evaluation_criteria || [];
    setCriteria(rawCrit);
    const rawImp = res.feedback?.improvement_suggestions || res.summary?.technical_observations?.improvement_suggestions || [];
    setImprovementsText(Array.isArray(rawImp) ? rawImp.join("\n") : "");
  };

  useEffect(() => {
    (async () => {
      const ivs = await api.getInterviews();
      setInterviews(ivs);
      if (ivs.length) {
        const preferred = ivs.find((i: Interview) => i.status === "completed") || ivs[0];
        setSelectedId(preferred.id);
        await loadIntel(preferred.id);
      }
    })();
  }, []);

  const handleSummarise = async () => {
    if (!selectedId) return;
    setError("");
    setMsg("");
    const res = await api.summariseInterview(Number(selectedId));
    if (res.status === "missing_transcript") {
      setError(res.message);
      return;
    }
    await loadIntel(Number(selectedId));
    setMsg("Summary and draft feedback generated from transcript.");
  };

  const handleSaveEdits = async (finalise = false) => {
    if (!selectedId) return;
    if (intel?.summary) {
      await api.updateSummary(Number(selectedId), { concise_summary: summaryText, human_reviewed: true });
    }
    if (intel?.feedback) {
      await api.updateFeedback(Number(selectedId), {
        technical_feedback: techFeedback,
        evaluation_criteria: criteria,
        improvement_suggestions: improvementsText
          .split("\n")
          .map((s) => s.trim())
          .filter(Boolean),
        status: finalise ? "finalised" : "draft",
        reviewed_by: "Recruiter",
      });
    }
    await loadIntel(Number(selectedId));
    setMsg(finalise ? "Feedback finalised after human review." : "Draft saved.");
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interview Summaries"
        subtitle="Transcript-grounded summaries and human-reviewed feedback. Never auto-rejects or auto-selects candidates."
        actions={
          interviews.length > 0 && (
            <>
              <select
                value={selectedId}
                onChange={(e) => {
                  const id = Number(e.target.value);
                  setSelectedId(id);
                  loadIntel(id);
                }}
                className="rounded-md border border-line bg-white px-3 py-2 text-sm"
              >
                {interviews.map((iv) => (
                  <option key={iv.id} value={iv.id}>
                    #{iv.id} · {iv.candidate_name} ({iv.status})
                  </option>
                ))}
              </select>
              <button
                onClick={handleSummarise}
                className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3.5 py-2 text-sm font-medium text-white hover:bg-accent-hover"
              >
                <Sparkles className="h-4 w-4" /> Summarise transcript
              </button>
            </>
          )
        }
      />

      {error && <Notice tone="warning">{error}</Notice>}
      {msg && <Notice tone="success">{msg}</Notice>}

      {interviews.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No interview summaries yet."
          description="Completed interview transcripts and structured feedback will appear here once recorded."
        />
      ) : (
        intel && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <section className="space-y-4 rounded-lg border border-line bg-white p-6">
              <h2 className="text-sm font-semibold text-ink">Transcript evidence</h2>
              {!intel.transcript ? (
                <p className="text-sm text-ink-muted">
                  No transcript uploaded for this interview yet. Add or upload one in Interview Copilot.
                </p>
              ) : (
                <pre className="max-h-80 overflow-y-auto whitespace-pre-wrap rounded-md border border-line bg-paper p-3.5 font-sans text-xs leading-relaxed text-ink">
                  {intel.transcript.raw_text}
                </pre>
              )}

              {intel.summary && (
                <div className="space-y-3 border-t border-line pt-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-ink-subtle">
                    Grounded technical observations
                  </h3>
                  <div className="rounded-md border border-line bg-paper p-3 text-xs text-ink">
                    <div className="font-medium">Concepts explained</div>
                    <ul className="mt-1 list-disc space-y-1 pl-4 text-ink-muted">
                      {(intel.summary.technical_observations?.concepts_explained_correctly || []).map((c: string, i: number) => (
                        <li key={i}>{c}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="rounded-md border border-line bg-paper p-3 text-xs text-ink">
                    <div className="font-medium">Areas requiring deeper assessment</div>
                    <ul className="mt-1 list-disc space-y-1 pl-4 text-ink-muted">
                      {(intel.summary.areas_requiring_assessment || []).map((a: string, i: number) => (
                        <li key={i}>{a}</li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
            </section>

            <section className="space-y-4 rounded-lg border border-line bg-white p-6">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-ink">Summary &amp; feedback document</h2>
                {intel.feedback && <StatusBadge status={intel.feedback.status} />}
              </div>

              {!intel.summary ? (
                <p className="text-sm text-ink-muted">
                  Upload a transcript and click “Summarise transcript” to generate a draft summary for human review.
                </p>
              ) : (
                <>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink-muted">Concise summary</label>
                    <textarea
                      rows={4}
                      value={summaryText}
                      onChange={(e) => setSummaryText(e.target.value)}
                      className="w-full rounded-md border border-line bg-paper p-3 text-sm leading-relaxed focus:border-accent focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink-muted">Technical feedback</label>
                    <textarea
                      rows={3}
                      value={techFeedback}
                      onChange={(e) => setTechFeedback(e.target.value)}
                      className="w-full rounded-md border border-line bg-paper p-3 text-sm leading-relaxed focus:border-accent focus:outline-none"
                    />
                  </div>

                  {criteria.length > 0 && (
                    <div className="space-y-2.5 rounded-md border border-line bg-paper p-3.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-ink">
                          AI Suggested Evaluation Criteria (Editable /10)
                          {intel.interview?.job_title ? ` · ${intel.interview.job_title}` : ""}
                        </span>
                        <span className="rounded border border-line bg-white px-2 py-0.5 font-mono text-xs font-semibold text-accent">
                          Avg:{" "}
                          {(
                            criteria.reduce((acc, c) => acc + Number(c.score || 0), 0) / criteria.length
                          ).toFixed(1)}{" "}
                          / 10
                        </span>
                      </div>
                      <div className="space-y-2">
                        {criteria.map((item, idx) => (
                          <div key={item.criterion} className="rounded border border-line bg-white p-2.5 text-xs">
                            <div className="flex items-center justify-between gap-3">
                              <span className="font-medium text-ink">{item.criterion}</span>
                              <div className="flex items-center gap-1.5">
                                <input
                                  type="number"
                                  min={0}
                                  max={10}
                                  step={0.5}
                                  aria-label={`Score for ${item.criterion}`}
                                  value={item.score}
                                  onChange={(e) => {
                                    const val = Math.max(0, Math.min(10, Number(e.target.value) || 0));
                                    setCriteria((prev) =>
                                      prev.map((c, i) => (i === idx ? { ...c, score: val } : c))
                                    );
                                  }}
                                  className="w-16 rounded border border-line bg-paper px-2 py-0.5 text-right font-mono text-xs font-semibold text-ink focus:border-accent focus:outline-none"
                                />
                                <span className="text-ink-subtle">/ 10</span>
                              </div>
                            </div>
                            <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-stonebg">
                              <div
                                className="h-full bg-accent transition-all"
                                style={{ width: `${Math.max(0, Math.min(100, (Number(item.score) / 10) * 100))}%` }}
                              />
                            </div>
                            {item.rationale && <p className="mt-1 text-[11px] text-ink-muted">{item.rationale}</p>}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  <div>
                    <label className="mb-1 block text-xs font-medium text-ink-muted">
                      Improvement suggestions (one per line)
                    </label>
                    <textarea
                      rows={3}
                      value={improvementsText}
                      onChange={(e) => setImprovementsText(e.target.value)}
                      placeholder="Actionable improvement suggestions for the candidate..."
                      className="w-full rounded-md border border-line bg-paper p-3 text-xs leading-relaxed focus:border-accent focus:outline-none"
                    />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => handleSaveEdits(false)}
                      className="rounded-md border border-line px-3.5 py-2 text-xs font-medium text-ink hover:bg-stonebg"
                    >
                      Save draft
                    </button>
                    <button
                      onClick={() => handleSaveEdits(true)}
                      className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3.5 py-2 text-xs font-medium text-white hover:bg-accent-hover"
                    >
                      <Check className="h-3.5 w-3.5" /> Mark human-reviewed &amp; finalise
                    </button>
                  </div>
                </>
              )}
            </section>
          </div>
        )
      )}
    </div>
  );
}
