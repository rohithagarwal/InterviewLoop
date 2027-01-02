import { useEffect, useRef, useState } from "react";
import { Maximize2, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import { EmptyState, Notice, PageHeader } from "../components/ui";
import { Interview } from "../types";

export default function IntegrityPage() {
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [selectedId, setSelectedId] = useState<number | "">("");
  const [report, setReport] = useState<any>(null);
  const [consentGranted, setConsentGranted] = useState(false);
  const [monitoringActive, setMonitoringActive] = useState(false);
  const [questionAskedAt, setQuestionAskedAt] = useState<number | null>(null);
  const sandboxRef = useRef<HTMLDivElement | null>(null);

  const loadReport = async (id: number) => {
    setReport(await api.getIntegrityReport(id));
  };

  useEffect(() => {
    (async () => {
      const ivs = await api.getInterviews();
      setInterviews(ivs);
      if (ivs.length) {
        setSelectedId(ivs[0].id);
        await loadReport(ivs[0].id);
      }
    })();
  }, []);

  useEffect(() => {
    if (!monitoringActive || !selectedId) return;

    const logEvent = async (event_type: string, severity = "info", details: Record<string, unknown> = {}) => {
      await api.recordIntegrityEvent({
        interview_id: Number(selectedId),
        event_type,
        severity,
        details,
        consent_acknowledged: consentGranted,
      });
      await loadReport(Number(selectedId));
    };

    const onVisibility = () => {
      if (document.hidden) logEvent("tab_visibility_hidden", "info", { note: "Browser tab visibility changed." });
    };
    const onBlur = () => logEvent("window_blur", "info", { note: "Browser window focus changed." });
    const onFullscreen = () => {
      if (!document.fullscreenElement) logEvent("fullscreen_exited", "info", { note: "Fullscreen mode exited." });
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "F12" || ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === "i")) {
        logEvent("devtools_shortcut_pressed", "warning", { note: "Developer tools shortcut pressed." });
      }
    };

    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("blur", onBlur);
    document.addEventListener("fullscreenchange", onFullscreen);
    window.addEventListener("keydown", onKeyDown);

    return () => {
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("blur", onBlur);
      document.removeEventListener("fullscreenchange", onFullscreen);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [monitoringActive, selectedId, consentGranted]);

  const startSession = async () => {
    if (!consentGranted || !selectedId) return;
    setMonitoringActive(true);
    await api.recordIntegrityEvent({
      interview_id: Number(selectedId),
      event_type: "consent_granted",
      severity: "info",
      details: { message: "Candidate consented to transparent browser integrity signals." },
      consent_acknowledged: true,
    });
    if (sandboxRef.current?.requestFullscreen) {
      sandboxRef.current.requestFullscreen().catch(() => {});
    }
    await loadReport(Number(selectedId));
  };

  const markAnswerStarted = async () => {
    if (!monitoringActive || !selectedId || !questionAskedAt) return;
    const latencySec = Number(((Date.now() - questionAskedAt) / 1000).toFixed(1));
    setQuestionAskedAt(null);
    await api.recordIntegrityEvent({
      interview_id: Number(selectedId),
      event_type: "response_latency_flag",
      severity: latencySec >= 4.0 ? "warning" : "info",
      details: {
        latency_seconds: latencySec,
        note: `Response latency ${latencySec}s${latencySec >= 4.0 ? " (>= 4s pause)" : ""}`,
      },
      consent_acknowledged: consentGranted,
    });
    await loadReport(Number(selectedId));
  };

  const handlePaste = async (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
    if (!monitoringActive || !selectedId) return;
    const len = e.clipboardData.getData("text").length;
    await api.recordIntegrityEvent({
      interview_id: Number(selectedId),
      event_type: "clipboard_paste",
      severity: "info",
      details: { length: len, target: "assessment_editor" },
      consent_acknowledged: consentGranted,
    });
    await loadReport(Number(selectedId));
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Interview Integrity"
        subtitle="Transparent, consent-based browser signals for human review."
        actions={
          interviews.length > 0 && (
            <select
              value={selectedId}
              onChange={(e) => {
                const id = Number(e.target.value);
                setSelectedId(id);
                loadReport(id);
              }}
              className="rounded-md border border-line bg-white px-3 py-2 text-sm"
            >
              {interviews.map((iv) => (
                <option key={iv.id} value={iv.id}>
                  #{iv.id} · {iv.candidate_name} ({iv.round_name})
                </option>
              ))}
            </select>
          )
        }
      />

      {interviews.length === 0 ? (
        <EmptyState
          icon={ShieldCheck}
          title="No interviews available for integrity review."
          description="Once an interview is scheduled, disclosed browser signals and candidate consent logs will appear here."
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <section ref={sandboxRef} className="space-y-4 rounded-lg border border-line bg-white p-6">
            <h2 className="text-sm font-semibold text-ink">Disclosed monitoring &amp; candidate consent</h2>
            <div className="space-y-1.5 rounded-md border border-line bg-paper p-3.5 text-xs leading-relaxed text-ink-muted">
              <p>
                <strong className="text-ink">Signals recorded while active:</strong> fullscreen exits, browser tab visibility changes, window focus changes, and clipboard paste events inside this editor.
              </p>
              <p>
                <strong className="text-ink">Privacy boundary:</strong> no hidden keylogging, no OS-wide surveillance, no facial recognition or biometric profiling.
              </p>
            </div>
            <label className="flex items-center gap-2 text-sm text-ink">
              <input
                type="checkbox"
                checked={consentGranted}
                onChange={(e) => setConsentGranted(e.target.checked)}
                className="h-4 w-4 rounded border-line text-accent"
              />
              Candidate consent acknowledged
            </label>
            <div className="flex flex-wrap gap-2">
              <button
                disabled={!consentGranted || monitoringActive}
                onClick={startSession}
                className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3.5 py-2 text-xs font-medium text-white hover:bg-accent-hover disabled:opacity-40"
              >
                <Maximize2 className="h-3.5 w-3.5" /> {monitoringActive ? "Session active" : "Start integrity session"}
              </button>
              {monitoringActive && (
                <>
                  {!questionAskedAt ? (
                    <button
                      onClick={() => setQuestionAskedAt(Date.now())}
                      className="rounded-md border border-line bg-paper px-3 py-2 text-xs font-medium text-ink hover:border-accent"
                    >
                      Mark question asked
                    </button>
                  ) : (
                    <button
                      onClick={markAnswerStarted}
                      className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900"
                    >
                      Mark answer started
                    </button>
                  )}
                  <button
                    onClick={() => setMonitoringActive(false)}
                    className="rounded-md border border-line px-3 py-2 text-xs font-medium text-ink-muted hover:bg-stonebg"
                  >
                    End session
                  </button>
                </>
              )}
            </div>
            <textarea
              rows={5}
              onPaste={handlePaste}
              placeholder="Assessment editor..."
              className="w-full rounded-md border border-line bg-paper p-3 font-mono text-sm focus:border-accent focus:outline-none"
            />
          </section>

          <section className="space-y-4 rounded-lg border border-line bg-white p-6">
            <h2 className="text-sm font-semibold text-ink">Recorded event timeline</h2>
            {report && (
              <>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                  {[
                    { label: "Fullscreen exits", val: report.fullscreen_exits },
                    { label: "Tab changes", val: report.tab_visibility_changes },
                    { label: "Focus changes", val: report.focus_changes },
                    { label: "Clipboard", val: report.clipboard_events },
                    { label: "Latency flags", val: report.response_latency_flags ?? 0 },
                    {
                      label: "Pre-flight checks",
                      val: report.preflight_checks_count
                        ? `${report.preflight_checks_count} (${report.preflight_flags_count ?? 0} flags)`
                        : "Not run",
                    },
                  ].map((s) => (
                    <div key={s.label} className="rounded-md border border-line bg-paper p-3">
                      <div className="font-mono text-base font-medium text-ink">{s.val}</div>
                      <div className="text-[11px] text-ink-muted">{s.label}</div>
                    </div>
                  ))}
                </div>

                <Notice tone="neutral">{report.disclaimer}</Notice>

                {report.timeline.length === 0 ? (
                  <p className="text-sm text-ink-muted">No integrity events recorded for this interview.</p>
                ) : (
                  <div className="max-h-60 divide-y divide-line overflow-y-auto rounded-md border border-line">
                    {report.timeline.map((ev: any) => (
                      <div key={ev.id} className="flex items-center justify-between px-3.5 py-2.5 text-xs">
                        <div>
                          <span className="font-medium text-ink">{ev.event_type}</span>
                          <span className="ml-2 text-ink-muted">{ev.details?.note || ev.details?.message || ""}</span>
                        </div>
                        <span className="font-mono text-[11px] text-ink-subtle">
                          {new Date(ev.occurred_at).toLocaleTimeString()}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
