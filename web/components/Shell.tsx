"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/", label: "Overview", hint: "Run and summary" },
  { href: "/findings", label: "Findings", hint: "Review observations" },
  { href: "/evidence", label: "Evidence", hint: "Source pages" },
  { href: "/rules", label: "Learned rules", hint: "Approve requirements" },
  { href: "/export", label: "Export", hint: "XLSX, HTML, PDF" },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col bg-navy text-white">
        <div className="border-b border-white/10 px-5 py-5">
          <div className="text-[11px] font-medium uppercase tracking-[0.14em] text-saffron">NHAI Hackathon 8.0</div>
          <div className="mt-1 text-[17px] font-semibold leading-tight">DPR Review Assistant</div>
        </div>
        <nav className="flex-1 px-3 py-4" aria-label="Primary">
          {NAV.map((n) => {
            const active = n.href === "/" ? path === "/" : path.startsWith(n.href);
            return (
              <Link
                key={n.href}
                href={n.href}
                aria-current={active ? "page" : undefined}
                className={`mb-0.5 block rounded px-3 py-2 transition-colors ${
                  active ? "bg-white/12 text-white" : "text-white/70 hover:bg-white/6 hover:text-white"
                }`}
              >
                <span className="block text-[14px] font-medium">{n.label}</span>
                <span className="block text-[12px] text-white/45">{n.hint}</span>
              </Link>
            );
          })}
        </nav>
        <p className="border-t border-white/10 px-5 py-4 text-[12px] leading-snug text-white/55">
          Findings are machine-generated and do not replace the reviewing officer.
        </p>
      </aside>
      <div className="min-w-0 flex-1">
        <div className="border-b border-line bg-surface px-8 py-2 text-[12px] font-medium uppercase tracking-[0.1em] text-major">
          For officer review · nothing here is an approval or a rejection
        </div>
        <main className="px-8 py-7">{children}</main>
      </div>
    </div>
  );
}
