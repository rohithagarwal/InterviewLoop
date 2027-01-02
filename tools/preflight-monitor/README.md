# InterviewLoop Pre-Flight Integrity Tools (Layer 1)

These two **disclosed, consent-gated** tools run *before* an interview starts to detect software-based interview copilots (such as Parakeet AI, GirGit AI, or browser overlay extensions) and report advisory readiness signals to `POST /api/integrity/events`.

## 1. Companion Browser Extension (`tools/browser-extension/`)
1. Open `chrome://extensions` (or `edge://extensions`) and enable **Developer mode**.
2. Click **Load unpacked** and select `tools/browser-extension/`.
3. Open the extension popup, enter your **Interview ID** and **API URL** (`https://interviewloop-api.onrender.com` or `http://localhost:8000`), check consent, and click **Run Pre-Flight Check**.

## 2. Desktop Pre-Flight Monitor (`tools/preflight-monitor/preflight_check.py`)
Run locally (with explicit `--consent` to submit):
```bash
python tools/preflight-monitor/preflight_check.py --interview-id 1 --consent --api-url https://interviewloop-api.onrender.com
```

## Honest Limitations
- Neither tool performs secret surveillance; both require explicit candidate consent.
- Software running on one laptop cannot detect an external second phone or tablet off-camera—pair these pre-flight checks with InterviewLoop's **AI Follow-Up Probes** in Interview Copilot.
