import { useEffect, useState } from "react";
import { Check, Clock, Headphones, Play, Sparkles, Square, Upload } from "lucide-react";
import { api } from "../api/client";
import { EmptyState, Notice, PageHeader } from "../components/ui";
import { Interview, InterviewGuide } from "../types";

export default function CopilotPage() {
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [guides, setGuides] = useState<InterviewGuide[]>([]);
  const [selectedId, setSelectedId] = useState<number | "">("");
  const [notes, setNotes] = useState("");
  const [covered, setCovered] = useState<string[]>([]);
  const [seconds, setSeconds] = useState(0);
  const [running, setRunning] = useState(false);
  const [transcriptText, setTranscriptText] = useState("");
  const [consentChecked, setConsentChecked] = useState(false);
  const [probeQ, setProbeQ] = useState("");
  const [probeA, setProbeA] = useState("");
  const [followUp, setFollowUp] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      const [ivs, gs] = await Promise.all([api.getInterviews(), api.getGuides()]);
      setInterviews(ivs);
      setGuides(gs);
      if (ivs.length) {
        setSelectedId(ivs[0].id);
        setNotes(ivs[0].copilot_notes || "");
        setCovered(ivs[0].covered_questions || []);
      }
    })();
  }, []);

  useEffect(() => {
    if (!running) return;
    const t = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [running]);

  const activeIv = interviews.find((i) => i.id === selectedId);
  const activeGuide = guides.find((g) => g.interview_id === selectedId || g.candidate_id === activeIv?.candidate_id);

  const selectInterview = (id: number) => {
    setSelectedId(id);
    const iv = interviews.find((i) => i.id === id);
    setNotes(iv?.copilot_notes || "");
    setCovered(iv?.covered_questions || []);
    setSeconds(0);
    setRunning(false);
  };

  const toggleQuestion = (q: string) => {
    setCovered((prev) => (prev.includes(q) ? prev.filter((x) => x !== q) : [...prev, q]));
  };

  const saveSession = async () => {
    if (!selectedId) return;
    await api.updateCopilot(Number(selectedId), { copilot_notes: notes, covered_questions: covered });
    setStatusMsg("Session notes saved.");
  };

  const submitTranscript = async () => {
    setError("");
    setStatusMsg("");
    if (!selectedId) return;
    if (!consentChecked) {
      setError("Confirm participant consent before saving a transcript.");
      return;
    }
    if (!transcriptText.trim()) {
      setError("Enter transcript text before saving.");
      return;
    }
    await api.uploadTranscriptText(Number(selectedId), transcriptText, consentChecked);
    setStatusMsg("Transcript saved.");
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !selectedId) return;
    setError("");
    if (!consentChecked) {
      setError("Confirm participant consent before uploading a transcript.");
      return;
    }
    await api.uploadTranscriptFile(Number(selectedId), file, consentChecked);
    setStatusMsg(`Uploaded transcript '${file.name}'.`);
  };

  const requestFollowUp = async () => {
    if (!selectedId || !probeQ.trim()) return;
    const res = await api.generateFollowUp(Number(selectedId), probeQ, probeA);
    setFollowUp(res.follow_up_question);
  };

  const fmtTime = (s: number) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interview Copilot"
        subtitle="Distraction-free live interview workspace for questions, notes, timing, and transcripts."
        actions={
          interviews.length > 0 && (
            <div className="flex flex-wrap items-center gap-2.5">
              <select
                value={selectedId}
                onChange={(e) => selectInterview(Number(e.target.value))}
                className="rounded-md border border-line bg-white px-3 py-2 text-sm"
              >
                {interviews.map((iv) => (
                  <option key={iv.id} value={iv.id}>
                    #{iv.id} · {iv.candidate_name} ({iv.status})
                  </option>
                ))}
              </select>
              <div className="flex items-center gap-2 rounded-md border border-line bg-white px-3 py-2 font-mono text-sm text-ink">
                <Clock className="h-4 w-4 text-accent" />
                <span>{fmtTime(seconds)}</span>
                <button
                  onClick={() => setRunning(!running)}
                  aria-label={running ? "Stop timer" : "Start timer"}
                  className="ml-1 text-accent hover:text-accent-hover"
                >
                  {running ? <Square className="h-4 w-4" /> : <Play className="h-4 w-4" />}
                </button>
              </div>
            </div>
          )
        }
      />

      {error && <Notice tone="error">{error}</Notice>}
      {statusMsg && <Notice tone="success">{statusMsg}</Notice>}

      {interviews.length === 0 ? (
        <EmptyState
          icon={Headphones}
          title="No active interview sessions."
          description="Schedule an interview first to open the live Interview Copilot workspace."
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="space-y-5 rounded-lg border border-line bg-white p-6">
            <h2 className="text-sm font-semibold text-ink">Prepared questions</h2>
            {!activeGuide ? (
              <p className="text-sm text-ink-muted">No guide linked to this candidate yet. Generate one in Interview Preparation.</p>
            ) : (
              <div className="space-y-2">
                {[...activeGuide.technical_questions.map((q) => q.question), ...activeGuide.behavioural_questions.map((b) => b.question)].map(
                  (q) => (
                    <label key={q} className="flex cursor-pointer items-start gap-2.5 rounded-md border border-line bg-paper p-3 text-sm">
                      <input
                        type="checkbox"
                        checked={covered.includes(q)}
                        onChange={() => toggleQuestion(q)}
                        className="mt-1 h-4 w-4 rounded border-line text-accent"
                      />
                      <span className={covered.includes(q) ? "text-ink-subtle line-through" : "text-ink"}>{q}</span>
                    </label>
                  )
                )}
              </div>
            )}

            <div className="space-y-2 pt-2">
              <label className="block text-sm font-semibold text-ink">Interview notes</label>
              <textarea
                rows={6}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Record observations and follow-up points..."
                className="w-full rounded-md border border-line bg-paper p-3 text-sm focus:border-accent focus:outline-none"
              />
              <button
                onClick={saveSession}
                className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3.5 py-2 text-xs font-medium text-white hover:bg-accent-hover"
              >
                <Check className="h-3.5 w-3.5" /> Save notes
              </button>
            </div>
          </div>

          <div className="space-y-6">
            <div className="space-y-3 rounded-lg border border-line bg-white p-6">
              <h2 className="text-sm font-semibold text-ink">Follow-up question probe</h2>
              <input
                value={probeQ}
                onChange={(e) => setProbeQ(e.target.value)}
                placeholder="Question asked..."
                className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm focus:border-accent focus:outline-none"
              />
              <textarea
                rows={2}
                value={probeA}
                onChange={(e) => setProbeA(e.target.value)}
                placeholder="Candidate's response..."
                className="w-full rounded-md border border-line bg-paper p-2.5 text-sm focus:border-accent focus:outline-none"
              />
              <button
                onClick={requestFollowUp}
                disabled={!probeQ.trim()}
                className="inline-flex items-center gap-1.5 rounded-md bg-ink px-3.5 py-2 text-xs font-medium text-white hover:bg-ink/90 disabled:opacity-40"
              >
                <Sparkles className="h-3.5 w-3.5" /> Suggest follow-up
              </button>
              {followUp && (
                <div className="rounded-md border border-accent-border bg-accent-tint/60 p-3 text-sm text-ink">
                  {followUp}
                </div>
              )}
            </div>

            <div className="space-y-3 rounded-lg border border-line bg-white p-6">
              <h2 className="text-sm font-semibold text-ink">Transcript capture</h2>
              <label className="flex items-center gap-2 text-xs text-ink-muted">
                <input
                  type="checkbox"
                  checked={consentChecked}
                  onChange={(e) => setConsentChecked(e.target.checked)}
                  className="h-4 w-4 rounded border-line text-accent"
                />
                Participant consent recorded (required before storing transcripts)
              </label>
              <textarea
                rows={5}
                value={transcriptText}
                onChange={(e) => setTranscriptText(e.target.value)}
                placeholder="Interviewer: ...&#10;Candidate: ..."
                className="w-full rounded-md border border-line bg-paper p-3 text-sm focus:border-accent focus:outline-none"
              />
              <div className="flex flex-wrap items-center gap-2">
                <button
                  onClick={submitTranscript}
                  className="rounded-md bg-accent px-3.5 py-2 text-xs font-medium text-white hover:bg-accent-hover"
                >
                  Save transcript
                </button>
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-md border border-line px-3 py-2 text-xs font-medium text-ink hover:bg-stonebg">
                  <Upload className="h-3.5 w-3.5 text-ink-muted" /> Upload .txt / .pdf
                  <input type="file" accept=".txt,.md,.pdf" onChange={handleFileUpload} className="hidden" />
                </label>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
