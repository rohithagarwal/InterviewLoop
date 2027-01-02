import { useEffect, useState } from "react";
import {
  Activity,
  BookOpen,
  Briefcase,
  Calendar,
  Cpu,
  FileText,
  Headphones,
  LayoutGrid,
  Menu,
  ShieldCheck,
  Sparkles,
  Users,
  Video,
  X,
} from "lucide-react";
import { api } from "./api/client";
import AssistantDrawer from "./components/AssistantDrawer";
import CandidatesPage from "./pages/CandidatesPage";
import CopilotPage from "./pages/CopilotPage";
import ExecutionHistoryPage from "./pages/ExecutionHistoryPage";
import IntegrityPage from "./pages/IntegrityPage";
import IntelligencePage from "./pages/IntelligencePage";
import JobsPage from "./pages/JobsPage";
import MeetingIntelligencePage from "./pages/MeetingIntelligencePage";
import MentorDemoPage from "./pages/MentorDemoPage";
import OverviewPage from "./pages/OverviewPage";
import PreparationPage from "./pages/PreparationPage";
import SchedulingPage from "./pages/SchedulingPage";

const NAV_SECTIONS = [
  {
    title: "Recruiting",
    items: [
      { id: "overview", label: "Overview", icon: LayoutGrid },
      { id: "jobs", label: "Jobs", icon: Briefcase },
      { id: "candidates", label: "Candidates", icon: Users },
      { id: "schedule", label: "Schedule", icon: Calendar },
    ],
  },
  {
    title: "Interviews",
    items: [
      { id: "preparation", label: "Preparation", icon: BookOpen },
      { id: "copilot", label: "Copilot", icon: Headphones },
      { id: "summaries", label: "Summaries", icon: FileText },
      { id: "meetings", label: "Meetings", icon: Video },
      { id: "integrity", label: "Integrity", icon: ShieldCheck },
    ],
  },
  {
    title: "System",
    items: [
      { id: "history", label: "AI Logs", icon: Activity },
      { id: "mentor", label: "Demo Setup", icon: Cpu },
    ],
  },
];

export default function App() {
  const [activeTab, setActiveTab] = useState("overview");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [isSynthetic, setIsSynthetic] = useState(false);
  const [bannerDismissed, setBannerDismissed] = useState(false);

  const checkDemoStatus = async () => {
    try {
      const st = await api.getDemoStatus();
      setIsSynthetic(Boolean(st.has_synthetic_data));
    } catch {
      // ignore if backend not ready yet
    }
  };

  useEffect(() => {
    checkDemoStatus();
  }, [refreshKey]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setAssistantOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const selectTab = (id: string) => {
    setActiveTab(id);
    setMobileNavOpen(false);
  };

  const renderPage = () => {
    switch (activeTab) {
      case "overview":
        return <OverviewPage key={refreshKey} onNavigate={selectTab} />;
      case "jobs":
        return <JobsPage key={refreshKey} />;
      case "candidates":
        return <CandidatesPage key={refreshKey} />;
      case "schedule":
        return <SchedulingPage key={refreshKey} />;
      case "preparation":
        return <PreparationPage key={refreshKey} />;
      case "copilot":
        return <CopilotPage key={refreshKey} />;
      case "meetings":
        return <MeetingIntelligencePage key={refreshKey} />;
      case "summaries":
        return <IntelligencePage key={refreshKey} />;
      case "integrity":
        return <IntegrityPage key={refreshKey} />;
      case "history":
        return <ExecutionHistoryPage key={refreshKey} />;
      case "mentor":
        return <MentorDemoPage key={refreshKey} onDataChanged={() => setRefreshKey((k) => k + 1)} />;
      default:
        return <OverviewPage key={refreshKey} onNavigate={selectTab} />;
    }
  };

  const navList = (
    <nav className="flex-1 space-y-4 overflow-y-auto p-3" aria-label="Primary navigation">
      {NAV_SECTIONS.map((section) => (
        <div key={section.title}>
          <div className="mb-1 px-3 text-[10px] font-semibold uppercase tracking-wider text-ink-subtle">
            {section.title}
          </div>
          <div className="space-y-0.5">
            {section.items.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => selectTab(item.id)}
                  className={`flex w-full items-center gap-2.5 rounded-md px-3 py-1.5 text-sm transition ${
                    active
                      ? "bg-accent-tint font-medium text-accent"
                      : "text-ink-muted hover:bg-stonebg hover:text-ink"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0 stroke-[1.75]" />
                  <span className="truncate">{item.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );

  return (
    <div className="flex min-h-screen flex-col bg-paper text-ink lg:flex-row">
      {/* Mobile Header */}
      <header className="flex items-center justify-between border-b border-line bg-white px-4 py-3 lg:hidden">
        <div className="flex items-center gap-2">
          <button
            onClick={() => setMobileNavOpen(true)}
            aria-label="Open navigation"
            className="rounded p-1.5 text-ink-muted hover:bg-stonebg"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="font-serif text-lg font-medium tracking-tight text-ink">InterviewLoop</span>
        </div>
        <button
          onClick={() => setAssistantOpen(true)}
          className="inline-flex items-center gap-1.5 rounded-md border border-line bg-paper px-2.5 py-1.5 text-xs font-medium text-ink hover:border-accent"
        >
          <Sparkles className="h-3.5 w-3.5 text-accent" /> AI
        </button>
      </header>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-40 flex bg-ink/20 lg:hidden">
          <aside className="flex w-64 flex-col border-r border-line bg-white">
            <div className="flex items-center justify-between border-b border-line px-4 py-3.5">
              <span className="font-serif text-lg font-medium text-ink">InterviewLoop</span>
              <button onClick={() => setMobileNavOpen(false)} aria-label="Close navigation" className="p-1 text-ink-muted">
                <X className="h-4 w-4" />
              </button>
            </div>
            {navList}
          </aside>
        </div>
      )}

      {/* Desktop Sidebar */}
      <aside className="hidden w-60 shrink-0 flex-col border-r border-line bg-white lg:flex">
        <div className="border-b border-line px-5 py-4">
          <div className="font-serif text-xl font-medium tracking-tight text-ink">InterviewLoop</div>
          <div className="mt-0.5 text-[11px] text-ink-subtle">Recruitment Operations</div>
        </div>
        {navList}
        <div className="border-t border-line p-3">
          <button
            onClick={() => setAssistantOpen(true)}
            className="flex w-full items-center justify-between rounded-md border border-line bg-paper px-3 py-2 text-xs font-medium text-ink transition hover:border-accent"
          >
            <span className="inline-flex items-center gap-2">
              <Sparkles className="h-3.5 w-3.5 text-accent" /> AI Coordinator
            </span>
            <kbd className="font-mono text-[10px] text-ink-subtle">Ctrl K</kbd>
          </button>
        </div>
      </aside>

      {/* Main Workspace */}
      <main className="flex-1 overflow-y-auto px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
        <div className="mx-auto max-w-6xl">
          {isSynthetic && !bannerDismissed && (
            <div className="mb-5 flex items-center justify-between rounded-md border border-line bg-white px-3.5 py-2 text-xs text-ink-muted">
              <span>
                <span className="font-medium text-ink">Demo Workspace</span> · Using synthetic sample records.
              </span>
              <div className="flex items-center gap-3">
                <button onClick={() => selectTab("mentor")} className="font-medium text-accent hover:underline">
                  Manage data
                </button>
                <button
                  onClick={() => setBannerDismissed(true)}
                  aria-label="Dismiss notice"
                  className="text-ink-subtle hover:text-ink"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          )}
          {renderPage()}
        </div>
      </main>

      <AssistantDrawer
        open={assistantOpen}
        onClose={() => setAssistantOpen(false)}
        onDataChanged={() => setRefreshKey((k) => k + 1)}
      />
    </div>
  );
}
