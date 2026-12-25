import { ReactNode } from "react";
import { LucideIcon } from "lucide-react";

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
}) {
  return (
    <header className="mb-6 flex flex-col gap-3 border-b border-line pb-5 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="font-serif text-2xl font-medium tracking-tight text-ink sm:text-[28px]">
          {title}
        </h1>
        {subtitle && <p className="mt-1 text-sm text-ink-muted">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: LucideIcon;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-line bg-white px-6 py-14 text-center">
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full border border-line bg-paper text-ink-muted">
        <Icon className="h-5 w-5 stroke-[1.75]" />
      </div>
      <h2 className="text-base font-medium text-ink">{title}</h2>
      <p className="mt-1 max-w-md text-sm text-ink-muted">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Notice({
  tone = "neutral",
  children,
}: {
  tone?: "neutral" | "success" | "warning" | "error";
  children: ReactNode;
}) {
  const styles = {
    neutral: "border-line bg-stonebg text-ink-muted",
    success: "border-accent-border bg-accent-tint text-accent",
    warning: "border-amber-200 bg-amber-50/80 text-amber-900",
    error: "border-rose-200 bg-rose-50 text-rose-800",
  }[tone];

  return <div className={`rounded-md border px-3.5 py-2.5 text-sm ${styles}`}>{children}</div>;
}

export function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    confirmed: "border-accent-border bg-accent-tint text-accent",
    approved: "border-accent-border bg-accent-tint text-accent",
    finalised: "border-accent-border bg-accent-tint text-accent",
    open: "border-accent-border bg-accent-tint text-accent",
    pending_approval: "border-amber-200 bg-amber-50 text-amber-900",
    draft: "border-amber-200 bg-amber-50 text-amber-900",
    shortlisted: "border-line bg-stonebg text-ink",
    scheduled: "border-accent-border bg-accent-tint text-accent",
    completed: "border-line bg-stonebg text-ink-muted",
    cancelled: "border-rose-200 bg-rose-50 text-rose-800",
  };
  const cls = map[status] || "border-line bg-stonebg text-ink-muted";
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium capitalize ${cls}`}>
      {status.replace(/_/g, " ")}
    </span>
  );
}

export function parseUtcDate(iso: string): Date {
  const normalized = iso.endsWith("Z") || /[+-]\d{2}:\d{2}$/.test(iso) ? iso : `${iso}Z`;
  return new Date(normalized);
}
