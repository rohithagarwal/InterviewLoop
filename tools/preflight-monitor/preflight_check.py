"""Disclosed Pre-Flight Desktop Monitor for InterviewLoop.

Checks running processes, virtual audio loopback drivers, and display count
with explicit user consent before an interview begins, and optionally submits
a preflight_desktop_check event to InterviewLoop's integrity timeline API.
"""

import argparse
import ctypes
import json
import platform
import subprocess
import sys
from typing import Any, Dict, List

import httpx

COPILOT_PROCESS_KEYWORDS = (
    "parakeet",
    "girgit",
    "cluely",
    "finalround",
    "lockedin",
    "ultrainterview",
    "interviewcoder",
    "sensei",
)

VIRTUAL_AUDIO_KEYWORDS = (
    "vb-audio",
    "voicemeeter",
    "blackhole",
    "soundflower",
    "vac",
)


def _list_processes() -> List[str]:
    system = platform.system().lower()
    try:
        if system == "windows":
            out = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"], text=True, errors="ignore")
            return [line.split(",")[0].strip('"').lower() for line in out.splitlines() if line.strip()]
        out = subprocess.check_output(["ps", "-eo", "comm="], text=True, errors="ignore")
        return [line.strip().lower() for line in out.splitlines() if line.strip()]
    except Exception:
        return []


def _count_monitors() -> int:
    if platform.system().lower() == "windows":
        try:
            return int(ctypes.windll.user32.GetSystemMetrics(80))  # SM_CMONITORS
        except Exception:
            return 1
    return 1


def run_preflight() -> Dict[str, Any]:
    procs = _list_processes()
    flagged_procs = sorted({p for p in procs if any(kw in p for kw in COPILOT_PROCESS_KEYWORDS)})
    virtual_audio = sorted({p for p in procs if any(kw in p for kw in VIRTUAL_AUDIO_KEYWORDS)})
    monitor_count = _count_monitors()

    flags: List[str] = []
    if flagged_procs:
        flags.append(f"Suspicious overlay/copilot process(es): {', '.join(flagged_procs)}")
    if virtual_audio:
        flags.append(f"Virtual audio loopback driver(s): {', '.join(virtual_audio)}")
    if monitor_count > 1:
        flags.append(f"Multiple displays detected ({monitor_count} monitors)")

    return {
        "os": platform.platform(),
        "processes_scanned": len(procs),
        "flagged_processes": flagged_procs,
        "virtual_audio_drivers": virtual_audio,
        "monitor_count": monitor_count,
        "flags": flags,
        "severity": "warning" if flags else "info",
        "note": "; ".join(flags) if flags else f"Passed desktop pre-flight ({len(procs)} processes, {monitor_count} display).",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="InterviewLoop Disclosed Pre-Flight Desktop Check")
    parser.add_argument("--interview-id", type=int, help="Interview ID to report pre-flight check to")
    parser.add_argument("--api-url", default="https://interviewloop-api.onrender.com", help="InterviewLoop API base URL")
    parser.add_argument("--consent", action="store_true", help="Explicitly confirm candidate consent to run & submit")
    args = parser.parse_args()

    result = run_preflight()
    print(json.dumps(result, indent=2))

    if args.interview_id:
        if not args.consent:
            print("Refusing to submit without --consent flag.", file=sys.stderr)
            return 2
        url = f"{args.api_url.rstrip('/')}/api/integrity/events"
        payload = {
            "interview_id": args.interview_id,
            "event_type": "preflight_desktop_check",
            "severity": result["severity"],
            "details": result,
            "consent_acknowledged": True,
        }
        resp = httpx.post(url, json=payload, timeout=20.0)
        resp.raise_for_status()
        print("Submitted preflight_desktop_check:", resp.json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
