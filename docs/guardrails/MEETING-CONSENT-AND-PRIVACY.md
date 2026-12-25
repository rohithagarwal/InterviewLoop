# Meeting Consent & Privacy

- **Concept:** Explicit participant consent before bot join or browser recording, plus webhook signature verification and replay protection.
- **Implementation:** [`backend/app/api/meeting_routes.py`](../../backend/app/api/meeting_routes.py) (`_has_valid_consent`, `recall_webhook`) and [`backend/app/services/meeting_providers.py`](../../backend/app/services/meeting_providers.py) (`verify_webhook_signature`).
- **Tests:** `test_03_consent_enforcement_and_recording_storage`, `test_04_bot_lifecycle_and_webhook_security`.
