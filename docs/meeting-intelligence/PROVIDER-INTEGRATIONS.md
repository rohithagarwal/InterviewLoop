# Provider Integrations & Capabilities

InterviewLoop uses dependency-injected provider abstractions in [`backend/app/services/meeting_providers.py`](../../backend/app/services/meeting_providers.py) so vendors can be swapped without rewriting routes or UI.

| Category | Provider | Status | Required Env Vars | Honest Limitations |
| :--- | :--- | :--- | :--- | :--- |
| **Meeting Bot** | `RecallAIMeetingBotProvider` | Implemented; requires credentials | `RECALL_API_KEY`, `RECALL_REGION`, `RECALL_WEBHOOK_SECRET` | Shows `integration_not_configured` when key is missing; never fakes a join. |
| **Recording** | `BrowserMicRecordingProvider` | Implemented (local browser) | None | Captures interviewer's local mic only; cannot capture remote Zoom/Meet system audio. |
| **Transcription** | `GeminiAudioTranscriptionProvider` | Implemented via `google-genai` | `LLM_PROVIDER=gemini`, `GEMINI_API_KEY` | Post-recording audio transcription; no live streaming STT. |
| **Transcription** | `DeepgramTranscriptionProvider` | Implemented via REST | `DEEPGRAM_API_KEY` | Native diarization (`diarize=true`); requires Deepgram account when enabled. |
