# Transcription & Speaker Diarization Pipeline

## Unified Transcript Sources
Every `MeetingSession` tracks `transcript_source` (`meeting_bot`, `builtin_recording`, `manual_upload`, `pasted_transcript`) and `transcript_completeness` (`none`, `partial`, `complete`).

## Segments & Diarization Mapping
1. Transcription providers emit anonymous `speaker_id` values (`speaker_0`, `speaker_1`) and millisecond timestamps (`start_ms`, `end_ms`).
2. **Diarization vs. Identity:** Diarization only separates voices. Mapping `speaker_0` → `"Interviewer"` or `"Candidate"` is performed explicitly by the interviewer via `POST /api/meetings/sessions/{id}/speaker-mappings` (`SpeakerMapping`). No voiceprints or biometrics are used.
3. **Corrections Audit Trail:** Editing any segment via `PATCH /api/meetings/segments/{segment_id}` records an immutable `TranscriptCorrection` row with previous/new text and speaker label.
4. **Legacy Sync:** `_sync_unified_transcript()` keeps `InterviewTranscript` synchronized so existing Copilot & Summary tabs continue working seamlessly.
