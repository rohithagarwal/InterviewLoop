# Meeting Intelligence Architecture

## Unified Capture-to-Analysis Architecture

```mermaid
flowchart TD
    UI["MeetingIntelligencePage.tsx"] -->|"Meeting Bot"| BOT["RecallAIMeetingBotProvider"]
    UI -->|"Built-in Mic"| MIC["MediaRecorder + Web Audio API"]
    BOT -->|"HMAC Webhook"| API["meeting_routes.py"]
    MIC -->|"POST /recordings"| ST["StorageService (database/recordings)"]
    API -->|"Post-recording STT"| STT["GeminiAudio / Deepgram"]
    API -->|"WebSocket"| UI
    STT --> SEG["TranscriptSegment + SpeakerMapping"]
    SEG --> ANA["InterviewAnalysisService"]
    ANA --> HITL["Human Review Gate"]
```

## Bot & Webhook Sequence

```mermaid
sequenceDiagram
    participant R as Interviewer
    participant API as FastAPI
    participant P as Recall.ai Provider
    participant DB as SQLite/PostgreSQL

    R->>API: POST /sessions/{id}/consent
    API->>DB: Save RecordingConsent
    R->>API: POST /sessions/{id}/bot/join
    API->>P: create_bot(meeting_url)
    P-->>API: external_bot_id (joining)
    P->>API: POST /webhooks/recall (HMAC-SHA256)
    API->>DB: Verify signature, check idempotency_key, store TranscriptSegment
    API-->>R: Broadcast live segment via WebSocket
```
