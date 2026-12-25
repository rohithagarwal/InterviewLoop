# Testing Meeting Intelligence

## Automated Test Suite

Run all Meeting Intelligence tests (isolated temporary SQLite DB, mocked external providers):

```powershell
cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop\backend
.\.venv\Scripts\pytest.exe tests\test_meeting_intelligence.py -v
```

Run the complete backend suite + frontend production build:

```powershell
cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop\backend
.\.venv\Scripts\pytest.exe -v
cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop\frontend
npm run build
```

## What Is Mocked vs. Live
- **Mocked in `pytest`**: `RecallAIMeetingBotProvider` (`create_bot`, `leave_bot`, HMAC webhook payloads) and `DeepgramTranscriptionProvider.transcribe_file`.
- **Real in `pytest`**: URL validation, `StorageService` file writes/deletes, SQLite persistence, `TranscriptCorrection` audit trail, `SpeakerMapping`, `InterviewAnalysisService`, WebSocket `/api/meetings/ws/{id}`, MCP tools, and 7 Meeting Intelligence skills.
