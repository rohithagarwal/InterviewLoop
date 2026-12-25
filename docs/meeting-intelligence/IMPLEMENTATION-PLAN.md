# InterviewLoop Meeting Intelligence — Implementation Plan

## 1. Existing Architecture Audit

InterviewLoop already provides:
- **Backend**: FastAPI (`backend/app/main.py`), SQLAlchemy 2.0 (`SQLite` local default / `PostgreSQL` configurable), `AgentLoop` (`IntentDetector` → `IntentValidator` → `SkillSelector`/`SkillExecutor` → `WorkflowOrchestrator`), official `mcp` SDK (`MCPServer` in `backend/app/mcp/server.py`), and `GeminiLLMProvider` (`google-genai`).
- **Existing Copilot & Transcripts**: `InterviewTranscript`, `InterviewSummary`, `InterviewFeedback` in `backend/app/models/entities.py`, text/file transcript upload in `backend/app/api/routes.py`, and `CopilotPage.tsx` / `IntelligencePage.tsx`.
- **Gap**: No unified `MeetingSession` model, no external meeting bot provider abstraction, no browser `MediaRecorder` / Web Audio capture, no audio storage service, no timestamped/diarized `TranscriptSegment` + `SpeakerMapping` + `TranscriptCorrection` audit trail, and no WebSocket live segment feed.

## 2. Technical Research & Provider Comparison

### A. External Meeting Bots (Google Meet, Zoom, Microsoft Teams)
- **Native Platform Bots**:
  - *Zoom*: Requires Zoom Meeting SDK (native C++/Electron/Linux container) + Zoom App Marketplace review + OAuth.
  - *Microsoft Teams*: Requires Azure Bot Service + Graph Communications API + Windows/Container media bot hosting.
  - *Google Meet*: Has no public headless audio-capture bot API; requires Media API (limited access) or headless browser media capture (fragile against anti-bot/UI changes).
- **Unified Meeting Bot Aggregators (Recommended Abstraction)**:
  - **Recall.ai** (or **Meeting BaaS**): Single REST + Webhook API supporting Google Meet, Zoom, and Microsoft Teams bots, returning bot lifecycle events (`joining`, `in_call_recording`, `done`) and real-time/post-call transcript webhooks.
  - **Cost & Access**: Usage-based per-hour billing (no free production bot minutes without account/credits). Therefore, InterviewLoop implements a real `RecallAIMeetingBotProvider` using `httpx` + HMAC-SHA256 webhook verification, and surfaces an explicit **`integration_not_configured`** status when `RECALL_API_KEY` is absent—never faking a live bot join.

### B. Built-in Browser Recording
- **APIs**: `navigator.mediaDevices.getUserMedia`, `MediaRecorder` (`audio/webm` / `audio/mp4`), and **Web Audio API** (`AudioContext` + `AnalyserNode`) for real-time microphone level testing.
- **Limitation**: Browser `getUserMedia` captures only the interviewer's local microphone (not remote system audio from a separate Zoom/Meet tab). A desktop/system-audio `RecordingProvider` can be plugged in later.
- **Storage**: Local disk storage (`database/recordings/`) behind a `StorageService` abstraction (swappable to S3/R2), never storing raw audio blobs in SQLite rows and never exposing public unauthenticated URLs.

### C. Speech-to-Text & Speaker Diarization
- **Selected Providers**:
  1. **Gemini Audio (`GeminiAudioTranscriptionProvider`)**: Uses the already-configured `google-genai` SDK (`GEMINI_API_KEY`) to transcribe uploaded audio files (`audio/webm`, `audio/mp3`, `audio/wav`) into structured timestamped segments when `GEMINI_API_KEY` is set.
  2. **Deepgram (`DeepgramTranscriptionProvider`)**: REST/streaming STT with native `diarize=true` support when `DEEPGRAM_API_KEY` is configured.
- **Diarization vs. Identity**: Provider diarization assigns anonymous speaker IDs (`speaker_0`, `speaker_1`). Mapping those IDs to `"Interviewer"` or `"Candidate"` is an explicit human-assisted `SpeakerMapping` step—never voice-biometric identification.

## 3. Security & Privacy Model
- Explicit participant `RecordingConsent` required before bot join or browser recording starts.
- HMAC-SHA256 webhook signature verification + event `idempotency_key` replay protection.
- Strict file MIME/extension and size validation (25 MB limit) on uploaded audio.
- Human-in-the-loop required for final feedback; AI never auto-rejects or auto-selects candidates.

## 4. Phased Implementation Plan
1. **Phase 1 & 9**: Database models (`backend/app/models/meeting.py`), `StorageService`, and provider abstractions (`meeting_providers.py`).
2. **Phase 2–7**: FastAPI REST + WebSocket endpoints (`meeting_routes.py`), bot lifecycle, webhook verification, transcription, diarization mapping, unified transcript viewer, and evidence-backed AI analysis.
3. **Phase 8**: 7 Meeting Intelligence skills + MCP tools registered on `MCPServer` / `FullMCPToolbox`.
4. **Phase 10 & 13**: Frontend `MeetingIntelligencePage.tsx` + Mentor Demo Mode synthetic fixture walkthrough.
5. **Phase 12 & 14**: Automated `pytest` suite (`test_meeting_intelligence.py`), `tsc && vite build`, and `docs/meeting-intelligence/` suite.
