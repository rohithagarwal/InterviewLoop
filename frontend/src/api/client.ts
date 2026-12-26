export const API_ORIGIN = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
const BASE = `${API_ORIGIN}/api`;

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options?.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "API request failed");
  }
  return res.json();
}

export const api = {
  getDashboard: () => request<any>("/dashboard"),
  getJobs: () => request<any[]>("/jobs"),
  createJob: (data: any) => request<any>("/jobs", { method: "POST", body: JSON.stringify(data) }),
  updateJob: (id: number, data: any) => request<any>(`/jobs/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteJob: (id: number) => request<any>(`/jobs/${id}`, { method: "DELETE" }),
  getCandidates: () => request<any[]>("/candidates"),
  createCandidate: (data: any) => request<any>("/candidates", { method: "POST", body: JSON.stringify(data) }),
  updateCandidate: (id: number, data: any) => request<any>(`/candidates/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteCandidate: (id: number) => request<any>(`/candidates/${id}`, { method: "DELETE" }),
  importCandidatesCsv: async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(`${BASE}/candidates/import-csv`, { method: "POST", body: fd });
    if (!res.ok) throw new Error("CSV import failed");
    return res.json();
  },
  getInterviewers: () => request<any[]>("/interviewers"),
  createInterviewer: (data: any) => request<any>("/interviewers", { method: "POST", body: JSON.stringify(data) }),
  deleteInterviewer: (id: number) => request<any>(`/interviewers/${id}`, { method: "DELETE" }),
  addAvailability: (interviewerId: number, data: { start_time: string; end_time: string; note?: string }) =>
    request<any>(`/interviewers/${interviewerId}/availability`, { method: "POST", body: JSON.stringify(data) }),
  deleteAvailability: (slotId: number) => request<any>(`/availability/${slotId}`, { method: "DELETE" }),
  getInterviews: () => request<any[]>("/interviews"),
  proposeSchedule: (data: any) => request<any>("/scheduling/propose", { method: "POST", body: JSON.stringify(data) }),
  approveSchedule: (interview_ids: number[]) =>
    request<any>("/scheduling/approve", { method: "POST", body: JSON.stringify({ interview_ids, approved_by: "Recruiter" }) }),
  rescheduleInterview: (interview_id: number, preferred_day?: string) =>
    request<any>("/scheduling/reschedule", { method: "POST", body: JSON.stringify({ interview_id, preferred_day }) }),
  cancelInterview: (interview_id: number) => request<any>(`/scheduling/cancel/${interview_id}`, { method: "POST" }),
  generateGuide: (data: any) => request<any>("/preparation/generate", { method: "POST", body: JSON.stringify(data) }),
  getGuides: () => request<any[]>("/preparation/guides"),
  updateGuide: (id: number, data: any) => request<any>(`/preparation/guides/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  updateCopilot: (id: number, data: any) => request<any>(`/copilot/interviews/${id}`, { method: "PATCH", body: JSON.stringify(data) }),
  generateFollowUp: (interview_id: number, question: string, candidate_answer: string) =>
    request<any>("/copilot/follow-up", { method: "POST", body: JSON.stringify({ interview_id, question, candidate_answer }) }),
  uploadTranscriptText: (interview_id: number, raw_text: string, consent_recorded = true) =>
    request<any>("/intelligence/transcripts", {
      method: "POST",
      body: JSON.stringify({ interview_id, raw_text, source_type: "text", consent_recorded }),
    }),
  uploadTranscriptFile: async (interview_id: number, file: File, consent_recorded = true) => {
    const fd = new FormData();
    fd.append("interview_id", String(interview_id));
    fd.append("consent_recorded", String(consent_recorded));
    fd.append("file", file);
    const res = await fetch(`${BASE}/intelligence/transcripts/upload`, { method: "POST", body: fd });
    if (!res.ok) throw new Error("Transcript upload failed");
    return res.json();
  },
  getIntelligence: (interview_id: number) => request<any>(`/intelligence/interviews/${interview_id}`),
  summariseInterview: (interview_id: number) => request<any>(`/intelligence/summarise/${interview_id}`, { method: "POST" }),
  updateSummary: (interview_id: number, data: any) =>
    request<any>(`/intelligence/summaries/${interview_id}`, { method: "PATCH", body: JSON.stringify(data) }),
  updateFeedback: (interview_id: number, data: any) =>
    request<any>(`/intelligence/feedback/${interview_id}`, { method: "PATCH", body: JSON.stringify(data) }),
  recordIntegrityEvent: (data: any) => request<any>("/integrity/events", { method: "POST", body: JSON.stringify(data) }),
  getIntegrityReport: (interview_id: number) => request<any>(`/integrity/report/${interview_id}`),
  agentChat: (message: string, session_id = "recruiter-main") =>
    request<any>("/agent/chat", { method: "POST", body: JSON.stringify({ message, session_id }) }),
  getAgentSuggestions: () => request<any>("/agent/suggestions"),
  getTools: () => request<any[]>("/agent/tools"),
  getSkills: () => request<any[]>("/agent/skills"),
  getWorkflows: () => request<any[]>("/workflows"),
  getAgentTraces: (sessionId?: string) =>
    request<any[]>(sessionId ? `/agent/traces?session_id=${encodeURIComponent(sessionId)}` : "/agent/traces"),
  getDemoStatus: () => request<any>("/demo/status"),
  seedDemoData: () => request<any>("/demo/seed", { method: "POST" }),
  resetDemoData: () => request<any>("/demo/reset", { method: "POST" }),
  getRagDocuments: () => request<any[]>("/rag/documents"),
  getResearchExecutions: () => request<any[]>("/research/executions"),
  // Meeting Intelligence
  getMeetingProviders: () => request<any>("/meetings/providers"),
  listMeetingSessions: () => request<any[]>("/meetings/sessions"),
  createMeetingSession: (data: any) => request<any>("/meetings/sessions", { method: "POST", body: JSON.stringify(data) }),
  getMeetingSession: (id: number) => request<any>(`/meetings/sessions/${id}`),
  recordMeetingConsent: (id: number, data: any) =>
    request<any>(`/meetings/sessions/${id}/consent`, { method: "POST", body: JSON.stringify(data) }),
  joinMeetingBot: (id: number, bot_name = "InterviewLoop Notetaker") =>
    request<any>(`/meetings/sessions/${id}/bot/join`, { method: "POST", body: JSON.stringify({ bot_name }) }),
  leaveMeetingBot: (id: number) => request<any>(`/meetings/sessions/${id}/bot/leave`, { method: "POST" }),
  uploadMeetingRecording: async (id: number, blob: Blob, durationSeconds: number, filename = "recording.webm") => {
    const fd = new FormData();
    fd.append("duration_seconds", String(durationSeconds));
    fd.append("file", blob, filename);
    const res = await fetch(`${BASE}/meetings/sessions/${id}/recordings`, { method: "POST", body: fd });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || "Recording upload failed");
    }
    return res.json();
  },
  deleteMeetingRecording: (assetId: number) => request<any>(`/meetings/recordings/${assetId}`, { method: "DELETE" }),
  transcribeMeetingSession: (id: number, provider = "gemini_audio", recording_asset_id?: number) =>
    request<any>(`/meetings/sessions/${id}/transcribe`, {
      method: "POST",
      body: JSON.stringify({ provider, recording_asset_id }),
    }),
  addMeetingSegments: (id: number, segments: any[], transcript_completeness = "complete") =>
    request<any>(`/meetings/sessions/${id}/segments`, {
      method: "POST",
      body: JSON.stringify({ segments, transcript_completeness }),
    }),
  correctMeetingSegment: (segmentId: number, data: any) =>
    request<any>(`/meetings/segments/${segmentId}`, { method: "PATCH", body: JSON.stringify(data) }),
  mapMeetingSpeaker: (id: number, data: { provider_speaker_id: string; mapped_role: string; mapped_name?: string }) =>
    request<any>(`/meetings/sessions/${id}/speaker-mappings`, { method: "POST", body: JSON.stringify(data) }),
  analyzeMeetingSession: (id: number) => request<any>(`/meetings/sessions/${id}/analyze`, { method: "POST" }),
  reviewMeetingAnalysis: (id: number, data: { human_reviewed: boolean; technical_feedback?: string }) =>
    request<any>(`/meetings/sessions/${id}/analyze/review`, { method: "PATCH", body: JSON.stringify(data) }),
  getGuardrailAudit: () => request<any[]>("/guardrails/audit"),
  getGuardrailApprovals: () => request<any[]>("/guardrails/approvals"),
  approveAndSendEmail: (data: { draft_id: number; subject?: string; body?: string }) =>
    request<any>("/agent/email/approve-send", { method: "POST", body: JSON.stringify(data) }),
};
