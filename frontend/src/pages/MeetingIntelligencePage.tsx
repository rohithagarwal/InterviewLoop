import { useEffect, useRef, useState } from "react";
import {
  Bot,
  Check,
  Download,
  Mic,
  Pause,
  Play,
  Radio,
  Search,
  Sparkles,
  Square,
  Trash2,
  UserCheck,
  Video,
} from "lucide-react";
import { API_ORIGIN, api } from "../api/client";
import { EmptyState, Notice, PageHeader, StatusBadge } from "../components/ui";
import { Interview } from "../types";

export default function MeetingIntelligencePage() {
  const [interviews, setInterviews] = useState<Interview[]>([]);
  const [sessions, setSessions] = useState<any[]>([]);
  const [providers, setProviders] = useState<any>(null);
  const [selectedSession, setSelectedSession] = useState<any>(null);

  // Create session form
  const [selectedInterviewId, setSelectedInterviewId] = useState<number | "">("");
  const [captureMethod, setCaptureMethod] = useState<"builtin_recording" | "meeting_bot">("builtin_recording");
  const [meetingUrl, setMeetingUrl] = useState("");
  const [consentChecked, setConsentChecked] = useState(false);

  // Built-in MediaRecorder + Web Audio API state
  const [mics, setMics] = useState<MediaDeviceInfo[]>([]);
  const [selectedMicId, setSelectedMicId] = useState("");
  const [micStatus, setMicStatus] = useState("Idle");
  const [micLevel, setMicLevel] = useState(0);
  const [recState, setRecState] = useState<"idle" | "recording" | "paused" | "stopped">("idle");
  const [recSeconds, setRecSeconds] = useState(0);
  const [recordedBlob, setRecordedBlob] = useState<Blob | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string>("");

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);

  // Transcript viewer & speaker mapping state
  const [searchTerm, setSearchTerm] = useState("");
  const [editingSegId, setEditingSegId] = useState<number | null>(null);
  const [editingText, setEditingText] = useState("");
  const [speakerRoleMap, setSpeakerRoleMap] = useState<Record<string, string>>({});
  const [transcribeProvider, setTranscribeProvider] = useState<"gemini_audio" | "deepgram">("gemini_audio");
  const [feedbackEdit, setFeedbackEdit] = useState("");
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const loadAll = async (preserveSessionId?: number) => {
    const [ivs, sess, prov] = await Promise.all([
      api.getInterviews(),
      api.listMeetingSessions(),
      api.getMeetingProviders(),
    ]);
    setInterviews(ivs);
    setSessions(sess);
    setProviders(prov);
    if (ivs.length && selectedInterviewId === "") setSelectedInterviewId(ivs[0].id);
    const targetId = preserveSessionId ?? selectedSession?.id ?? sess[0]?.id;
    if (targetId) {
      const fresh = sess.find((s: any) => s.id === targetId) || sess[0];
      setSelectedSession(fresh || null);
      if (fresh?.analysis?.feedback_draft?.technical_feedback) {
        setFeedbackEdit(fresh.analysis.feedback_draft.technical_feedback);
      }
    }
  };

  useEffect(() => {
    loadAll();
    if (navigator.mediaDevices?.enumerateDevices) {
      navigator.mediaDevices.enumerateDevices().then((devs) => {
        const audioInputs = devs.filter((d) => d.kind === "audioinput");
        setMics(audioInputs);
        if (audioInputs.length) setSelectedMicId(audioInputs[0].deviceId);
      }).catch(() => {});
    }
    return () => {
      releaseMedia();
    };
  }, []);

  useEffect(() => {
    if (recState !== "recording") return;
    const t = setInterval(() => setRecSeconds((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [recState]);

  // WebSocket live transcript updates for selected session
  useEffect(() => {
    if (!selectedSession?.id) return;
    const wsBase = API_ORIGIN
      ? API_ORIGIN.replace(/^http/, "ws")
      : `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}`;
    const ws = new WebSocket(`${wsBase}/api/meetings/ws/${selectedSession.id}`);
    ws.onmessage = () => {
      loadAll(selectedSession.id);
    };
    return () => {
      ws.close();
    };
  }, [selectedSession?.id]);

  const releaseMedia = () => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setMicLevel(0);
  };

  const handleCreateSession = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMsg("");
    if (!selectedInterviewId) return;
    try {
      const created = await api.createMeetingSession({
        interview_id: Number(selectedInterviewId),
        capture_method: captureMethod,
        meeting_url: captureMethod === "meeting_bot" ? meetingUrl : "",
      });
      setMsg(`Created meeting session #${created.id}.`);
      setMeetingUrl("");
      await loadAll(created.id);
    } catch (err: any) {
      setError(err.message || "Failed to create meeting session.");
    }
  };

  const handleGrantConsent = async () => {
    if (!selectedSession) return;
    setError("");
    await api.recordMeetingConsent(selectedSession.id, {
      consent_granted: true,
      disclosed_to_participants: true,
      recorded_by: "Interviewer",
    });
    setMsg("Participant recording & transcription consent recorded.");
    await loadAll(selectedSession.id);
  };

  const handleJoinBot = async () => {
    if (!selectedSession) return;
    setError("");
    try {
      const res = await api.joinMeetingBot(selectedSession.id);
      if (!res.ok) setError(res.message);
      else setMsg(res.message);
      await loadAll(selectedSession.id);
    } catch (err: any) {
      setError(err.message || "Failed to request bot join.");
    }
  };

  const handleLeaveBot = async () => {
    if (!selectedSession) return;
    await api.leaveMeetingBot(selectedSession.id);
    setMsg("Bot termination requested.");
    await loadAll(selectedSession.id);
  };

  const testMicrophone = async () => {
    setError("");
    try {
      releaseMedia();
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: selectedMicId ? { deviceId: { exact: selectedMicId } } : true,
      });
      streamRef.current = stream;
      setMicStatus("Microphone connected");
      const ctx = new AudioContext();
      audioCtxRef.current = ctx;
      const src = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      src.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);
      const tick = () => {
        analyser.getByteFrequencyData(data);
        const avg = data.reduce((a, b) => a + b, 0) / data.length;
        setMicLevel(Math.min(100, Math.round((avg / 128) * 100)));
        rafRef.current = requestAnimationFrame(tick);
      };
      tick();
    } catch {
      setMicStatus("Permission denied or microphone unavailable");
      setError("Microphone access was denied or no microphone is available.");
    }
  };

  const startRecording = async () => {
    if (!selectedSession?.consent_granted) {
      setError("Participant consent must be recorded before starting audio capture.");
      return;
    }
    setError("");
    try {
      const stream =
        streamRef.current ||
        (await navigator.mediaDevices.getUserMedia({
          audio: selectedMicId ? { deviceId: { exact: selectedMicId } } : true,
        }));
      streamRef.current = stream;
      chunksRef.current = [];
      const mr = new MediaRecorder(stream);
      mr.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      mr.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: mr.mimeType || "audio/webm" });
        setRecordedBlob(blob);
        if (previewUrl) URL.revokeObjectURL(previewUrl);
        setPreviewUrl(URL.createObjectURL(blob));
        setRecState("stopped");
        releaseMedia();
        setMicStatus("Idle");
      };
      mediaRecorderRef.current = mr;
      mr.start(1000);
      setRecSeconds(0);
      setRecordedBlob(null);
      setRecState("recording");
      setMicStatus("Recording microphone audio");
    } catch {
      setError("Could not start recording. Check microphone permissions.");
    }
  };

  const pauseOrResume = () => {
    const mr = mediaRecorderRef.current;
    if (!mr) return;
    if (recState === "recording" && mr.state === "recording") {
      mr.pause();
      setRecState("paused");
    } else if (recState === "paused" && mr.state === "paused") {
      mr.resume();
      setRecState("recording");
    }
  };

  const stopRecording = () => {
    mediaRecorderRef.current?.stop();
  };

  const saveRecording = async () => {
    if (!selectedSession || !recordedBlob) return;
    setError("");
    try {
      await api.uploadMeetingRecording(selectedSession.id, recordedBlob, recSeconds);
      setRecordedBlob(null);
      setRecState("idle");
      setMsg("Recording saved securely to local storage.");
      await loadAll(selectedSession.id);
    } catch (err: any) {
      setError(err.message || "Could not save recording.");
    }
  };

  const runTranscription = async () => {
    if (!selectedSession) return;
    setError("");
    setMsg("");
    const res = await api.transcribeMeetingSession(selectedSession.id, transcribeProvider);
    if (!res.ok) setError(res.message);
    else setMsg(`Transcribed ${res.segment_count} segment(s).`);
    await loadAll(selectedSession.id);
  };

  const runAnalysis = async () => {
    if (!selectedSession) return;
    setError("");
    try {
      await api.analyzeMeetingSession(selectedSession.id);
      setMsg("Grounded AI interview analysis completed.");
      await loadAll(selectedSession.id);
    } catch (err: any) {
      setError(err.message || "Analysis failed.");
    }
  };

  const fmtTime = (s: number) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

  const botCap = providers?.bot_providers?.[0];
  const sttProviders = providers?.transcription_providers || [];
  const filteredSegments = (selectedSession?.segments || []).filter((seg: any) =>
    !searchTerm.trim() ||
    seg.text.toLowerCase().includes(searchTerm.toLowerCase()) ||
    seg.speaker_label.toLowerCase().includes(searchTerm.toLowerCase())
  );
  const uniqueSpeakerIds: string[] = Array.from(
    new Set((selectedSession?.segments || []).map((s: any) => s.speaker_id))
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Meeting Intelligence"
        subtitle="Capture interviews via external meeting bots or built-in browser recording, transcribe, map speakers, and run grounded AI analysis."
      />

      {error && <Notice tone="error">{error}</Notice>}
      {msg && <Notice tone="success">{msg}</Notice>}

      {/* New Meeting Capture Session */}
      <form onSubmit={handleCreateSession} className="grid grid-cols-1 gap-3 rounded-lg border border-line bg-white p-5 md:grid-cols-4">
        <div>
          <label className="mb-1 block text-xs font-medium text-ink-muted">Interview</label>
          <select
            value={selectedInterviewId}
            onChange={(e) => setSelectedInterviewId(Number(e.target.value))}
            className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
          >
            {interviews.length === 0 && <option value="">No interviews available</option>}
            {interviews.map((iv) => (
              <option key={iv.id} value={iv.id}>
                #{iv.id} · {iv.candidate_name} ({iv.job_title || "Role"})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-ink-muted">Capture Method</label>
          <select
            value={captureMethod}
            onChange={(e) => setCaptureMethod(e.target.value as any)}
            className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
          >
            <option value="builtin_recording">Built-in Browser Recording</option>
            <option value="meeting_bot">Online Meeting Bot (Meet / Zoom / Teams)</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-ink-muted">
            {captureMethod === "meeting_bot" ? "Meeting URL *" : "Capture Scope"}
          </label>
          {captureMethod === "meeting_bot" ? (
            <input
              required
              value={meetingUrl}
              onChange={(e) => setMeetingUrl(e.target.value)}
              placeholder="https://meet.google.com/abc-defg-hij"
              className="w-full rounded-md border border-line bg-paper px-3 py-2 text-sm"
            />
          ) : (
            <div className="rounded-md border border-line bg-paper px-3 py-2 text-xs text-ink-muted">
              Local microphone only (MediaRecorder)
            </div>
          )}
        </div>
        <div className="flex items-end">
          <button
            type="submit"
            disabled={!selectedInterviewId}
            className="w-full rounded-md bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover disabled:opacity-40"
          >
            Create Session
          </button>
        </div>
      </form>

      {sessions.length === 0 ? (
        <EmptyState
          icon={Video}
          title="No meeting intelligence sessions yet."
          description="Select an interview above and create a capture session to use Meeting Bots or Built-in Recording."
        />
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
          {/* Session Selector */}
          <div className="space-y-2">
            <div className="text-xs font-semibold uppercase tracking-wider text-ink-subtle">Sessions</div>
            {sessions.map((s) => (
              <button
                key={s.id}
                onClick={() => setSelectedSession(s)}
                className={`w-full rounded-md border p-3 text-left text-xs transition ${
                  selectedSession?.id === s.id ? "border-accent bg-accent-tint/50" : "border-line bg-white hover:bg-stonebg/60"
                }`}
              >
                <div className="flex items-center justify-between font-medium text-ink">
                  <span>Session #{s.id} · {s.candidate_name || "Interview"}</span>
                </div>
                <div className="mt-1 flex items-center justify-between text-ink-muted">
                  <span className="font-mono">{s.platform}</span>
                  <StatusBadge status={s.lifecycle_state} />
                </div>
              </button>
            ))}
          </div>

          {/* Active Session Workspace */}
          {selectedSession && (
            <div className="lg:col-span-3 space-y-6">
              {/* Consent & Status Header */}
              <section className="rounded-lg border border-line bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-serif text-xl font-medium text-ink">
                      Session #{selectedSession.id} — {selectedSession.candidate_name} ({selectedSession.job_title})
                    </h2>
                    <p className="font-mono text-xs text-ink-muted">
                      Method: {selectedSession.capture_method} · Platform: {selectedSession.platform} · Transcript: {selectedSession.transcript_completeness}
                    </p>
                  </div>
                  <StatusBadge status={selectedSession.lifecycle_state} />
                </div>

                {!selectedSession.consent_granted ? (
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
                    <label className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={consentChecked}
                        onChange={(e) => setConsentChecked(e.target.checked)}
                        className="h-4 w-4 rounded"
                      />
                      All participants have been informed and explicitly consent to audio recording and transcription.
                    </label>
                    <button
                      disabled={!consentChecked}
                      onClick={handleGrantConsent}
                      className="rounded bg-accent px-3 py-1.5 font-medium text-white hover:bg-accent-hover disabled:opacity-40"
                    >
                      Confirm Consent
                    </button>
                  </div>
                ) : (
                  <Notice tone="success">Participant recording &amp; transcription consent recorded.</Notice>
                )}

                {/* Capture Controls: A. Bot OR B. Built-in Recording */}
                {selectedSession.capture_method === "meeting_bot" ? (
                  <div className="space-y-3 rounded-md border border-line bg-paper p-4">
                    <div className="flex items-center justify-between">
                      <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink">
                        <Bot className="h-4 w-4 text-accent" /> Online Meeting Bot ({selectedSession.bot_provider})
                      </span>
                      <span className="font-mono text-xs text-ink-muted">{selectedSession.meeting_url}</span>
                    </div>
                    {botCap && !botCap.configured && (
                      <Notice tone="warning">{botCap.status_message}</Notice>
                    )}
                    <div className="flex gap-2">
                      <button
                        disabled={!selectedSession.consent_granted || !botCap?.configured}
                        onClick={handleJoinBot}
                        className="rounded-md bg-accent px-3.5 py-2 text-xs font-medium text-white hover:bg-accent-hover disabled:opacity-40"
                      >
                        Request Bot Join
                      </button>
                      <button
                        onClick={handleLeaveBot}
                        className="rounded-md border border-line bg-white px-3.5 py-2 text-xs font-medium text-ink hover:bg-stonebg"
                      >
                        Stop Bot
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-3 rounded-md border border-line bg-paper p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink">
                        <Mic className="h-4 w-4 text-accent" /> Built-in Browser Recording
                      </span>
                      <span className="font-mono text-xs text-ink-muted">
                        Mic: {micStatus} · Level: {micLevel}% · {fmtTime(recSeconds)}
                      </span>
                    </div>
                    <p className="text-xs text-ink-muted">
                      Captures local microphone audio via MediaRecorder &amp; Web Audio API. Does not capture remote Zoom/Meet system audio.
                    </p>
                    <div className="flex flex-wrap items-center gap-2">
                      <select
                        value={selectedMicId}
                        onChange={(e) => setSelectedMicId(e.target.value)}
                        className="rounded-md border border-line bg-white px-2.5 py-1.5 text-xs"
                      >
                        {mics.length === 0 && <option value="">Default Microphone</option>}
                        {mics.map((m, i) => (
                          <option key={m.deviceId || i} value={m.deviceId}>{m.label || `Microphone ${i + 1}`}</option>
                        ))}
                      </select>
                      <button
                        type="button"
                        onClick={testMicrophone}
                        className="inline-flex items-center gap-1 rounded-md border border-line bg-white px-3 py-1.5 text-xs font-medium text-ink hover:bg-stonebg"
                      >
                        <Radio className="h-3.5 w-3.5 text-accent" /> Test Mic
                      </button>
                      {recState === "idle" || recState === "stopped" ? (
                        <button
                          type="button"
                          disabled={!selectedSession.consent_granted}
                          onClick={startRecording}
                          className="inline-flex items-center gap-1 rounded-md bg-accent px-3 py-1.5 text-xs font-medium text-white hover:bg-accent-hover disabled:opacity-40"
                        >
                          <Play className="h-3.5 w-3.5" /> Start Recording
                        </button>
                      ) : (
                        <>
                          <button
                            type="button"
                            onClick={pauseOrResume}
                            className="inline-flex items-center gap-1 rounded-md border border-line bg-white px-3 py-1.5 text-xs font-medium text-ink"
                          >
                            {recState === "paused" ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                            {recState === "paused" ? "Resume" : "Pause"}
                          </button>
                          <button
                            type="button"
                            onClick={stopRecording}
                            className="inline-flex items-center gap-1 rounded-md bg-rose-700 px-3 py-1.5 text-xs font-medium text-white"
                          >
                            <Square className="h-3.5 w-3.5" /> Stop
                          </button>
                        </>
                      )}
                    </div>

                    {recordedBlob && previewUrl && (
                      <div className="flex flex-wrap items-center gap-3 border-t border-line pt-3">
                        <audio controls src={previewUrl} className="h-8" />
                        <button
                          onClick={saveRecording}
                          className="rounded-md bg-accent px-3 py-1.5 text-xs font-medium text-white hover:bg-accent-hover"
                        >
                          Save Recording
                        </button>
                        <button
                          onClick={() => {
                            setRecordedBlob(null);
                            setRecState("idle");
                          }}
                          className="rounded-md border border-line bg-white px-3 py-1.5 text-xs text-ink-muted"
                        >
                          Discard
                        </button>
                      </div>
                    )}

                    {selectedSession.recordings?.length > 0 && (
                      <div className="space-y-2 border-t border-line pt-3">
                        <div className="text-xs font-semibold text-ink">Saved Recordings &amp; Transcription</div>
                        {selectedSession.recordings.map((rec: any) => (
                          <div key={rec.id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-line bg-white p-2.5 text-xs">
                            <span className="font-mono text-ink-muted">
                              #{rec.id} · {rec.original_filename} ({Math.round(rec.size_bytes / 1024)} KB)
                            </span>
                            <div className="flex items-center gap-2">
                              <audio controls src={`${API_ORIGIN}/api/meetings/recordings/${rec.id}/audio`} className="h-7" />
                              <button
                                onClick={async () => {
                                  await api.deleteMeetingRecording(rec.id);
                                  await loadAll(selectedSession.id);
                                }}
                                aria-label="Delete recording"
                                className="text-ink-subtle hover:text-rose-700"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          </div>
                        ))}
                        <div className="flex flex-wrap items-center gap-2">
                          <select
                            value={transcribeProvider}
                            onChange={(e) => setTranscribeProvider(e.target.value as any)}
                            className="rounded-md border border-line bg-white px-2.5 py-1.5 text-xs"
                          >
                            {sttProviders.map((p: any) => (
                              <option key={p.provider_id} value={p.provider_id}>
                                {p.name} ({p.configured ? "Configured" : "Not configured"})
                              </option>
                            ))}
                          </select>
                          <button
                            onClick={runTranscription}
                            className="rounded-md bg-ink px-3 py-1.5 text-xs font-medium text-white hover:bg-ink/90"
                          >
                            Transcribe Recording
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </section>

              {/* Unified Transcript Viewer + Speaker Mapping */}
              <section className="rounded-lg border border-line bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-ink">
                    Unified Transcript ({selectedSession.segments?.length || 0} segments)
                  </h3>
                  <div className="flex items-center gap-2">
                    <div className="relative">
                      <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-ink-subtle" />
                      <input
                        value={searchTerm}
                        onChange={(e) => setSearchTerm(e.target.value)}
                        placeholder="Search transcript..."
                        className="rounded-md border border-line bg-paper py-1.5 pl-8 pr-2.5 text-xs"
                      />
                    </div>
                    <a
                      href={`${API_ORIGIN}/api/meetings/sessions/${selectedSession.id}/export?format=markdown`}
                      className="inline-flex items-center gap-1 rounded-md border border-line px-2.5 py-1.5 text-xs text-ink hover:bg-stonebg"
                    >
                      <Download className="h-3.5 w-3.5" /> Export MD
                    </a>
                  </div>
                </div>

                {uniqueSpeakerIds.length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 rounded-md border border-line bg-paper p-3 text-xs">
                    <span className="inline-flex items-center gap-1 font-medium text-ink">
                      <UserCheck className="h-3.5 w-3.5 text-accent" /> Speaker Mapping:
                    </span>
                    {uniqueSpeakerIds.map((spId) => (
                      <div key={spId} className="flex items-center gap-1">
                        <span className="font-mono text-ink-muted">{spId} &rarr;</span>
                        <select
                          value={speakerRoleMap[spId] || "Interviewer"}
                          onChange={(e) => setSpeakerRoleMap({ ...speakerRoleMap, [spId]: e.target.value })}
                          className="rounded border border-line bg-white px-2 py-1 text-xs"
                        >
                          <option value="Interviewer">Interviewer</option>
                          <option value="Candidate">Candidate</option>
                          <option value="Participant">Participant</option>
                        </select>
                        <button
                          onClick={async () => {
                            await api.mapMeetingSpeaker(selectedSession.id, {
                              provider_speaker_id: spId,
                              mapped_role: speakerRoleMap[spId] || "Interviewer",
                            });
                            setMsg(`Mapped ${spId} to ${speakerRoleMap[spId] || "Interviewer"}.`);
                            await loadAll(selectedSession.id);
                          }}
                          className="rounded bg-accent px-2 py-1 text-[11px] font-medium text-white"
                        >
                          Apply
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                {filteredSegments.length === 0 ? (
                  <p className="text-sm text-ink-muted">No transcript segments yet.</p>
                ) : (
                  <div className="max-h-72 divide-y divide-line overflow-y-auto rounded-md border border-line">
                    {filteredSegments.map((seg: any) => (
                      <div key={seg.id} className="p-3 text-xs">
                        <div className="flex items-center justify-between">
                          <div>
                            <span className="font-mono text-ink-subtle">[{Math.floor(seg.start_ms / 1000)}s]</span>{" "}
                            <strong className="text-ink">{seg.speaker_label}</strong>
                            <span className="ml-2 font-mono text-[10px] text-ink-subtle">({seg.source_provider})</span>
                          </div>
                          <button
                            onClick={() => {
                              setEditingSegId(seg.id);
                              setEditingText(seg.text);
                            }}
                            className="text-accent hover:underline"
                          >
                            Edit
                          </button>
                        </div>
                        {editingSegId === seg.id ? (
                          <div className="mt-2 flex gap-2">
                            <input
                              value={editingText}
                              onChange={(e) => setEditingText(e.target.value)}
                              className="flex-1 rounded border border-line bg-paper px-2 py-1 text-xs"
                            />
                            <button
                              onClick={async () => {
                                await api.correctMeetingSegment(seg.id, { text: editingText });
                                setEditingSegId(null);
                                setMsg("Transcript correction saved to audit trail.");
                                await loadAll(selectedSession.id);
                              }}
                              className="rounded bg-accent px-2.5 py-1 text-white"
                            >
                              Save
                            </button>
                          </div>
                        ) : (
                          <p className="mt-1 text-ink-muted">{seg.text}</p>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                <div className="flex justify-end">
                  <button
                    disabled={(selectedSession.segments?.length || 0) === 0}
                    onClick={runAnalysis}
                    className="inline-flex items-center gap-1.5 rounded-md bg-accent px-4 py-2 text-xs font-medium text-white hover:bg-accent-hover disabled:opacity-40"
                  >
                    <Sparkles className="h-3.5 w-3.5" /> Run Grounded AI Analysis
                  </button>
                </div>
              </section>

              {/* Grounded AI Analysis & Human Review */}
              {selectedSession.analysis && (
                <section className="rounded-lg border border-line bg-white p-5 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-ink">AI Interview Analysis (Human Review Required)</h3>
                    <StatusBadge status={selectedSession.analysis.human_reviewed ? "finalised" : "draft"} />
                  </div>
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
                    <div className="rounded border border-line bg-paper p-3">
                      <div className="font-semibold text-ink">Observed Evidence</div>
                      <ul className="mt-1 list-disc space-y-1 pl-4 text-ink-muted">
                        {(selectedSession.analysis.observed_evidence || []).map((e: string, i: number) => <li key={i}>{e}</li>)}
                      </ul>
                    </div>
                    <div className="rounded border border-line bg-paper p-3">
                      <div className="font-semibold text-ink">AI Interpretations</div>
                      <ul className="mt-1 list-disc space-y-1 pl-4 text-ink-muted">
                        {(selectedSession.analysis.ai_interpretations || []).map((e: string, i: number) => <li key={i}>{e}</li>)}
                      </ul>
                    </div>
                    <div className="rounded border border-line bg-paper p-3">
                      <div className="font-semibold text-ink">Uncertain / Missing</div>
                      <ul className="mt-1 list-disc space-y-1 pl-4 text-ink-muted">
                        {(selectedSession.analysis.uncertain_or_missing || []).map((e: string, i: number) => <li key={i}>{e}</li>)}
                      </ul>
                    </div>
                  </div>
                  <div className="space-y-2">
                    <label className="block text-xs font-medium text-ink-muted">Feedback Draft (Editable)</label>
                    <textarea
                      rows={3}
                      value={feedbackEdit}
                      onChange={(e) => setFeedbackEdit(e.target.value)}
                      className="w-full rounded-md border border-line bg-paper p-2.5 text-xs"
                    />
                    <button
                      onClick={async () => {
                        await api.reviewMeetingAnalysis(selectedSession.id, {
                          human_reviewed: true,
                          technical_feedback: feedbackEdit,
                        });
                        setMsg("Feedback reviewed and finalised by human interviewer.");
                        await loadAll(selectedSession.id);
                      }}
                      className="inline-flex items-center gap-1.5 rounded-md bg-accent px-3.5 py-1.5 text-xs font-medium text-white hover:bg-accent-hover"
                    >
                      <Check className="h-3.5 w-3.5" /> Finalise Human Review
                    </button>
                  </div>
                </section>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
