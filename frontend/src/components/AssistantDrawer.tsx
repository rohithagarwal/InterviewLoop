import { useEffect, useRef, useState } from "react";
import {
  BookOpen,
  Briefcase,
  Calendar,
  Check,
  CornerDownLeft,
  EyeOff,
  Headphones,
  Mail,
  ShieldCheck,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { api } from "../api/client";

interface Message {
  role: "user" | "assistant";
  content: string;
  meta?: any;
  isError?: boolean;
}

interface PromptCategory {
  id: string;
  label: string;
  icon: string;
  prompts: string[];
}

const DEFAULT_WELCOME =
  "Hi! I'm your InterviewLoop AI Coordinator. I can help you manage candidates, schedule interviews, prepare interview guides, and analyze interviews. What would you like to do?";

function CategoryIcon({ name }: { name: string }) {
  const cls = "h-3.5 w-3.5 text-accent";
  switch (name) {
    case "users":
      return <Users className={cls} />;
    case "briefcase":
      return <Briefcase className={cls} />;
    case "calendar":
      return <Calendar className={cls} />;
    case "book-open":
      return <BookOpen className={cls} />;
    case "headphones":
      return <Headphones className={cls} />;
    case "shield-check":
      return <ShieldCheck className={cls} />;
    default:
      return <Sparkles className={cls} />;
  }
}

function getSessionId(): string {
  const key = "interviewloop_agent_session_id";
  let id = sessionStorage.getItem(key);
  if (!id) {
    id = `sess-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    sessionStorage.setItem(key, id);
  }
  return id;
}

export default function AssistantDrawer({
  open,
  onClose,
  onDataChanged,
}: {
  open: boolean;
  onClose: () => void;
  onDataChanged?: () => void;
}) {
  const [sessionId] = useState<string>(() => getSessionId());
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content: DEFAULT_WELCOME,
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [categories, setCategories] = useState<PromptCategory[]>([]);
  const [selectedCat, setSelectedCat] = useState<string>("quick");
  const [suggestionsDismissed, setSuggestionsDismissed] = useState(false);
  const [draftEdits, setDraftEdits] = useState<Record<number, { subject: string; body: string }>>({});
  const inFlightRef = useRef(false);

  useEffect(() => {
    if (open) {
      api
        .getAgentSuggestions()
        .then((res) => {
          if (Array.isArray(res?.categories)) setCategories(res.categories);
          if (res?.welcome_message) {
            setMessages((prev) =>
              prev.length === 1 && prev[0].role === "assistant" && !prev[0].meta
                ? [{ role: "assistant", content: res.welcome_message }]
                : prev
            );
          }
        })
        .catch(() => {});
    }
  }, [open]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && open) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const send = async (overrideText?: string) => {
    const query = (overrideText ?? input).trim();
    if (!query || loading || inFlightRef.current) return;
    inFlightRef.current = true;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: query }]);
    setLoading(true);
    try {
      const res = await api.agentChat(query, sessionId);
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          content: res.message,
          meta: res,
          isError: res.status === "error" || res.status === "failed" || res.status === "blocked",
        },
      ]);
    } catch (err: any) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: err.message || "Unable to reach the AI Coordinator.", isError: true },
      ]);
    } finally {
      setLoading(false);
      inFlightRef.current = false;
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-ink/20">
      <div
        className="flex h-full w-full max-w-lg flex-col border-l border-line bg-paper"
        role="dialog"
        aria-label="InterviewLoop AI Coordinator"
      >
        <div className="flex items-center justify-between border-b border-line bg-white px-5 py-4">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-accent" />
            <span className="text-sm font-semibold text-ink">AI Coordinator</span>
          </div>
          <button
            onClick={onClose}
            aria-label="Close assistant"
            className="rounded p-1 text-ink-muted hover:bg-stonebg hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto p-5">
          {messages.map((m, idx) => (
            <div key={idx} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[88%] rounded-lg px-3.5 py-2.5 text-sm leading-relaxed ${
                  m.role === "user"
                    ? "bg-accent text-white"
                    : m.isError
                    ? "border border-rose-200 bg-rose-50 text-rose-900"
                    : "border border-line bg-white text-ink"
                }`}
              >
                {m.role === "assistant" && m.meta?.intent && (
                  <div className="mb-1.5 flex flex-wrap items-center gap-1.5 text-[11px] font-medium text-ink-subtle">
                    <span>{m.meta.intent}</span>
                    {m.meta.tool_calls?.length > 0 && (
                      <span className="rounded border border-line bg-paper px-1.5 py-0.5 font-mono text-[10px]">
                        MCP: {m.meta.tool_calls.map((t: any) => t.tool).join(", ")}
                      </span>
                    )}
                  </div>
                )}
                <p className="whitespace-pre-wrap">{m.content}</p>
                {m.meta?.data?.kind === "email_draft" && m.meta?.data?.draft && (
                  <div className="mt-2.5 space-y-2 rounded-md border border-line bg-paper p-3 text-xs">
                    <div className="flex items-center justify-between font-medium text-ink">
                      <span className="inline-flex items-center gap-1.5">
                        <Mail className="h-3.5 w-3.5 text-accent" /> Email Preview
                      </span>
                      <span className="font-mono text-[10px] text-ink-muted">
                        To: {m.meta.data.draft.recipient_email}
                      </span>
                    </div>
                    <input
                      value={draftEdits[m.meta.data.draft.draft_id]?.subject ?? m.meta.data.draft.subject}
                      onChange={(e) =>
                        setDraftEdits((prev) => ({
                          ...prev,
                          [m.meta.data.draft.draft_id]: {
                            subject: e.target.value,
                            body: prev[m.meta.data.draft.draft_id]?.body ?? m.meta.data.draft.body,
                          },
                        }))
                      }
                      aria-label="Email subject"
                      className="w-full rounded border border-line bg-white px-2 py-1 text-xs font-medium text-ink"
                    />
                    <textarea
                      rows={5}
                      value={draftEdits[m.meta.data.draft.draft_id]?.body ?? m.meta.data.draft.body}
                      onChange={(e) =>
                        setDraftEdits((prev) => ({
                          ...prev,
                          [m.meta.data.draft.draft_id]: {
                            subject: prev[m.meta.data.draft.draft_id]?.subject ?? m.meta.data.draft.subject,
                            body: e.target.value,
                          },
                        }))
                      }
                      aria-label="Email body"
                      className="w-full rounded border border-line bg-white p-2 text-xs leading-relaxed text-ink"
                    />
                    <button
                      onClick={async () => {
                        const d = m.meta.data.draft;
                        const edited = draftEdits[d.draft_id];
                        const res = await api.approveAndSendEmail({
                          draft_id: d.draft_id,
                          subject: edited?.subject ?? d.subject,
                          body: edited?.body ?? d.body,
                        });
                        setMessages((prev) => [
                          ...prev,
                          {
                            role: "assistant",
                            content: res.message,
                            isError: !res.ok && res.error_code !== "email_provider_not_configured",
                          },
                        ]);
                      }}
                      className="inline-flex items-center gap-1 rounded bg-accent px-2.5 py-1 text-xs font-medium text-white hover:bg-accent-hover"
                    >
                      <Check className="h-3.5 w-3.5" /> Approve &amp; Send
                    </button>
                  </div>
                )}
                {m.meta?.data?.proposed?.length > 0 && (
                  <div className="mt-2.5 border-t border-line pt-2">
                    <button
                      onClick={async () => {
                        const ids = m.meta.data.proposed.map((p: any) => p.interview_id);
                        await api.approveSchedule(ids);
                        setMessages((prev) => [
                          ...prev,
                          { role: "assistant", content: `Approved ${ids.length} booking(s) and persisted to database.` },
                        ]);
                        onDataChanged?.();
                      }}
                      className="inline-flex items-center gap-1 rounded bg-accent px-2.5 py-1 text-xs font-medium text-white hover:bg-accent-hover"
                    >
                      <Check className="h-3.5 w-3.5" /> Approve Booking
                    </button>
                  </div>
                )}
                {m.role === "assistant" &&
                  idx === messages.length - 1 &&
                  Array.isArray(m.meta?.suggested_followups) &&
                  m.meta.suggested_followups.length > 0 && (
                    <div className="mt-2.5 border-t border-line pt-2">
                      <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wide text-ink-subtle">
                        Suggested follow-ups
                      </p>
                      <div className="flex flex-wrap gap-1.5">
                        {m.meta.suggested_followups.map((fp: string) => (
                          <button
                            key={fp}
                            type="button"
                            disabled={loading}
                            onClick={() => send(fp)}
                            className="rounded-md border border-line bg-paper px-2 py-1 text-left text-[11px] text-ink transition hover:border-accent hover:bg-white disabled:opacity-50"
                          >
                            {fp}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
              </div>
            </div>
          ))}
          {messages.length === 1 && categories.length > 0 && !suggestionsDismissed && (
            <div className="space-y-2.5 pt-1" data-testid="initial-prompt-suggestions">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-ink-subtle">
                  Suggested prompts
                </span>
                <button
                  type="button"
                  onClick={() => setSuggestionsDismissed(true)}
                  className="inline-flex items-center gap-1 text-[11px] text-ink-muted hover:text-ink"
                >
                  <EyeOff className="h-3 w-3" /> Hide
                </button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                <button
                  type="button"
                  onClick={() => setSelectedCat("quick")}
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition ${
                    selectedCat === "quick"
                      ? "border-accent bg-accent-tint text-accent"
                      : "border-line bg-white text-ink-muted hover:text-ink"
                  }`}
                >
                  Quick Start
                </button>
                {categories.map((cat) => (
                  <button
                    key={cat.id}
                    type="button"
                    onClick={() => setSelectedCat(cat.id)}
                    className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition ${
                      selectedCat === cat.id
                        ? "border-accent bg-accent-tint text-accent"
                        : "border-line bg-white text-ink-muted hover:text-ink"
                    }`}
                  >
                    <CategoryIcon name={cat.icon} />
                    <span>{cat.label.replace("Interview ", "").replace(" Management", "")}</span>
                  </button>
                ))}
              </div>
              <div className="flex flex-col gap-1.5">
                {(selectedCat === "quick"
                  ? categories.map((c) => c.prompts[0]).filter(Boolean)
                  : categories.find((c) => c.id === selectedCat)?.prompts || []
                ).map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    disabled={loading}
                    onClick={() => send(prompt)}
                    className="rounded-md border border-line bg-white px-3 py-2 text-left text-xs text-ink transition hover:border-accent hover:bg-paper disabled:opacity-50"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages.length === 1 && suggestionsDismissed && categories.length > 0 && (
            <div>
              <button
                type="button"
                onClick={() => setSuggestionsDismissed(false)}
                className="text-xs font-medium text-accent hover:underline"
              >
                Show suggested prompts
              </button>
            </div>
          )}
          {loading && <p className="text-xs text-ink-subtle">Processing request...</p>}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            send();
          }}
          className="border-t border-line bg-white p-4"
        >
          <div className="flex items-end gap-2 rounded-md border border-line bg-paper px-3 py-2 focus-within:border-accent">
            <textarea
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask about jobs, candidates, availability... (Enter to send, Shift+Enter for newline)"
              className="max-h-28 flex-1 resize-none bg-transparent text-sm text-ink placeholder:text-ink-subtle focus:outline-none"
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              aria-label="Send instruction"
              className="rounded bg-accent p-1.5 text-white hover:bg-accent-hover disabled:opacity-40"
            >
              <CornerDownLeft className="h-3.5 w-3.5" />
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
