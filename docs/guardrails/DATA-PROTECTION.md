# Data & Upload Protection

- **Concept:** Protecting audio, transcript, and PDF uploads against spoofed extensions, oversized payloads, and path traversal.
- **Implementation:** [`backend/app/services/storage_service.py`](../../backend/app/services/storage_service.py) (`StorageService.save_audio`) and [`backend/app/api/routes.py`](../../backend/app/api/routes.py) (`upload_transcript_file`, `upload_transcript_text`).
- **Checks:** Extension allowlist, MIME allowlist, 25 MB audio limit, 50,000-char transcript limit, `%PDF` signature verification, executable/HTML prefix rejection, and path resolution containment.
- **Tests:** `test_upload_signature_and_transcript_size_limits`.
