const SUSPICIOUS_KEYWORDS = [
  "parakeet",
  "girgit",
  "interview copilot",
  "final round",
  "lockedin",
  "sensei",
  "cluely",
  "ai assistant",
  "interview answer"
];

const consentBox = document.getElementById("consent");
const runBtn = document.getElementById("runBtn");
const out = document.getElementById("output");

consentBox.addEventListener("change", () => {
  runBtn.disabled = !consentBox.checked;
});

runBtn.addEventListener("click", async () => {
  const apiUrl = document.getElementById("apiUrl").value.trim().replace(/\/+$/, "");
  const interviewId = Number(document.getElementById("interviewId").value);
  if (!interviewId || !consentBox.checked) {
    out.textContent = "Please enter a valid Interview ID and check consent.";
    return;
  }

  out.textContent = "Checking enabled extensions...";
  try {
    const extensions = await chrome.management.getAll();
    const enabled = extensions.filter((e) => e.enabled && e.type === "extension" && e.id !== chrome.runtime.id);
    const flagged = enabled
      .filter((e) => {
        const hay = `${e.name} ${e.description || ""}`.toLowerCase();
        return SUSPICIOUS_KEYWORDS.some((kw) => hay.includes(kw));
      })
      .map((e) => ({ name: e.name, id: e.id }));

    const severity = flagged.length > 0 ? "warning" : "info";
    const note = flagged.length > 0
      ? `Flagged ${flagged.length} extension(s): ${flagged.map((f) => f.name).join(", ")}`
      : `Passed: ${enabled.length} enabled extension(s) checked, 0 flagged.`;

    const res = await fetch(`${apiUrl}/api/integrity/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        interview_id: interviewId,
        event_type: "preflight_extension_check",
        severity,
        details: {
          note,
          checked_count: enabled.length,
          flagged_extensions: flagged
        },
        consent_acknowledged: true
      })
    });

    if (!res.ok) {
      throw new Error(`API returned ${res.status}`);
    }
    out.textContent = `${note}\nReported to InterviewLoop Interview #${interviewId}.`;
  } catch (err) {
    out.textContent = `Error: ${err.message}`;
  }
});
