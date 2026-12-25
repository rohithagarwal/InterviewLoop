# InterviewLoop Meeting Intelligence System

The Meeting Intelligence System unifies **external meeting bots** (Google Meet, Zoom, Microsoft Teams) and **built-in browser recording** (`MediaRecorder` + Web Audio API) into a single transcription, speaker-mapping, and grounded AI analysis pipeline.

## Documentation Index

- [Implementation Plan](./IMPLEMENTATION-PLAN.md)
- [Architecture & Sequence Diagrams](./ARCHITECTURE.md)
- [Provider Integrations & Capabilities](./PROVIDER-INTEGRATIONS.md)
- [Transcription & Diarization Pipeline](./TRANSCRIPTION-PIPELINE.md)
- [Consent, Privacy & Security](./CONSENT-AND-SECURITY.md)
- [Testing & Verification Guide](./TESTING.md)

## Quick Source Walkthrough (Mentor Presentation)

1. [`backend/app/models/meeting.py`](../../backend/app/models/meeting.py) — 10 SQLAlchemy models (`MeetingSession`, `RecordingConsent`, `RecordingAsset`, `TranscriptionJob`, `TranscriptSegment`, `TranscriptCorrection`, `SpeakerMapping`, `MeetingProviderEvent`, `InterviewAnalysis`, `MeetingParticipant`).
2. [`backend/app/services/storage_service.py`](../../backend/app/services/storage_service.py) — Local disk audio storage (`database/recordings/`) with MIME/size validation.
3. [`backend/app/services/meeting_providers.py`](../../backend/app/services/meeting_providers.py) — `MeetingBotProvider` (`RecallAIMeetingBotProvider`), `RecordingProvider`, `TranscriptionProvider` (`GeminiAudioTranscriptionProvider`, `DeepgramTranscriptionProvider`), and `InterviewAnalysisService`.
4. [`backend/app/api/meeting_routes.py`](../../backend/app/api/meeting_routes.py) — REST + WebSocket (`/api/meetings/ws/{session_id}`) + HMAC-verified webhook endpoints.
5. [`backend/app/skills/meeting_skills.py`](../../backend/app/skills/meeting_skills.py) & [`backend/app/mcp/server.py`](../../backend/app/mcp/server.py) — 7 Meeting Intelligence skills and 6 MCP tools.
6. [`frontend/src/pages/MeetingIntelligencePage.tsx`](../../frontend/src/pages/MeetingIntelligencePage.tsx) — Unified UI for bot capture, built-in `MediaRecorder` + mic testing, transcript editing, speaker mapping, and human-reviewed AI analysis.
