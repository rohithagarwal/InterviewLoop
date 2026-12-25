# Resend Candidate Email Delivery

1. Verify a sender domain in Resend and create an API key.
2. Set in Render:
   - `EMAIL_PROVIDER=resend`
   - `RESEND_API_KEY=<key>`
   - `RESEND_FROM=recruiting@yourdomain.com`
3. All candidate emails are drafted, edited, and explicitly approved inside the **AI Coordinator** (`Ctrl + K`) via `CandidateEmailSkill`, `ApprovalService`, and `send_candidate_email`.
4. When `RESEND_API_KEY` is not configured, drafts are saved and marked `unconfigured` without faking delivery.
