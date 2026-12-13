import type { FindingStatus, RuleStatus, Severity } from "@/lib/types";

export const SEV_COLOR: Record<Severity, string> = {
  Critical: "var(--color-critical)",
  Major: "var(--color-major)",
  Minor: "var(--color-minor)",
  Advisory: "var(--color-advisory)",
};

export function SeverityTag({ severity }: { severity: Severity }) {
  return (
    <span
      className="inline-flex items-center gap-1.5 text-[12px] font-semibold"
      style={{ color: SEV_COLOR[severity] }}
    >
      <span className="inline-block size-2 rounded-[2px]" style={{ background: SEV_COLOR[severity] }} aria-hidden />
      {severity}
    </span>
  );
}

const STATUS_STYLE: Record<string, string> = {
  open: "border-line text-muted",
  accepted: "border-ok/40 bg-ok/8 text-ok",
  dismissed: "border-line bg-line-soft text-faint",
  verified: "border-ok/40 bg-ok/8 text-ok",
  approved: "border-brand/40 bg-brand/8 text-brand",
  unverified: "border-major/40 bg-major/8 text-major",
  rejected: "border-line bg-line-soft text-faint",
};

export function StatusPill({ status }: { status: FindingStatus | RuleStatus }) {
  return (
    <span className={`rounded-full border px-2 py-px text-[11px] font-medium capitalize ${STATUS_STYLE[status]}`}>
      {status}
    </span>
  );
}

export function PageHeader({ title, lede, children }: { title: string; lede?: string; children?: React.ReactNode }) {
  return (
    <header className="mb-6 flex items-end justify-between gap-6">
      <div>
        <h1 className="text-[24px] font-semibold tracking-tight">{title}</h1>
        {lede && <p className="mt-1 max-w-2xl text-muted">{lede}</p>}
      </div>
      {children}
    </header>
  );
}

export function Card({ title, children, className = "" }: { title?: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={`rounded-md border border-line bg-surface ${className}`}>
      {title && (
        <h2 className="border-b border-line-soft px-4 py-2.5 text-[12px] font-semibold uppercase tracking-[0.08em] text-muted">
          {title}
        </h2>
      )}
      {children}
    </section>
  );
}

type BtnProps = React.ButtonHTMLAttributes<HTMLButtonElement> & { tone?: "primary" | "quiet" | "danger" };

export function Button({ tone = "quiet", className = "", ...rest }: BtnProps) {
  const tones = {
    primary: "bg-brand text-white hover:bg-[#0b4a73] disabled:bg-faint",
    quiet: "border border-line bg-surface text-ink hover:bg-paper disabled:text-faint",
    danger: "border border-critical/40 bg-surface text-critical hover:bg-critical/6 disabled:opacity-50",
  };
  return (
    <button
      {...rest}
      className={`rounded px-3 py-1.5 text-[13px] font-medium transition-colors disabled:cursor-not-allowed ${tones[tone]} ${className}`}
    />
  );
}

export function Notice({ children, tone = "info" }: { children: React.ReactNode; tone?: "info" | "error" }) {
  const cls = tone === "error" ? "border-critical/30 bg-critical/6 text-critical" : "border-line bg-surface text-muted";
  return <div className={`rounded border px-4 py-3 text-[13px] ${cls}`}>{children}</div>;
}

export function Loading({ what }: { what: string }) {
  return <p className="py-10 text-center text-muted">Loading {what}…</p>;
}
