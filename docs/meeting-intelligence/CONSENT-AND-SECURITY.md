# Consent, Privacy & Security

1. **Consent Before Capture:** `POST /api/meetings/sessions/{id}/bot/join` and `POST /api/meetings/sessions/{id}/recordings` reject requests with HTTP `400` unless `RecordingConsent` (`consent_granted=True`, `disclosed_to_participants=True`) exists.
2. **Webhook Security:** `POST /api/meetings/webhooks/recall` verifies `x-recall-signature` using HMAC-SHA256 (`RECALL_WEBHOOK_SECRET`) and enforces replay protection via `MeetingProviderEvent.idempotency_key`.
3. **Upload & Storage Safety:** `StorageService` restricts audio uploads to approved MIME types (`audio/webm`, `audio/ogg`, `audio/wav`, `audio/mpeg`, `audio/mp4`) and a 25 MB limit, storing files outside the database in `database/recordings/` with path-traversal checks.
4. **Human-in-the-Loop:** `InterviewAnalysisService` separates observed evidence from AI interpretations and uncertain/missing evidence, and never auto-rejects or auto-selects candidates.

> **Legal Disclaimer:** Technical consent controls support transparent disclosure, but organizations remain responsible for local recording-consent laws in their jurisdiction.
