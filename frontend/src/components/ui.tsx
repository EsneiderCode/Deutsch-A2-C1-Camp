import type { ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function Markdown({ children }: { children: string }) {
  return (
    <div className="prose-dh">
      <ReactMarkdown remarkPlugins={[remarkGfm]}>{children}</ReactMarkdown>
    </div>
  );
}

export function Kbd({ children }: { children: ReactNode }) {
  return <kbd>{children}</kbd>;
}

export function Bar({ value, className = "" }: { value: number; className?: string }) {
  return (
    <div className={`h-1.5 w-full rounded-full bg-zinc-800 overflow-hidden ${className}`}>
      <div className="h-full rounded-full bg-amber-500 transition-all" style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
    </div>
  );
}

export function LevelBadge({ level }: { level: string }) {
  const color: Record<string, string> = {
    A1: "bg-emerald-500/15 text-emerald-300",
    A2: "bg-emerald-500/15 text-emerald-300",
    B1: "bg-sky-500/15 text-sky-300",
    B2: "bg-violet-500/15 text-violet-300",
    C1: "bg-rose-500/15 text-rose-300",
  };
  return <span className={`rounded px-1.5 py-0.5 text-xs font-semibold ${color[level] ?? "bg-zinc-800"}`}>{level}</span>;
}

export function Button({
  children,
  onClick,
  variant = "primary",
  disabled,
  className = "",
  type = "button",
  title,
}: {
  children: ReactNode;
  onClick?: () => void;
  variant?: "primary" | "ghost" | "subtle" | "danger";
  disabled?: boolean;
  className?: string;
  type?: "button" | "submit";
  title?: string;
}) {
  const styles = {
    primary: "bg-amber-500 text-zinc-950 hover:bg-amber-400",
    ghost: "border border-zinc-700 text-zinc-200 hover:bg-zinc-800",
    subtle: "bg-zinc-800 text-zinc-200 hover:bg-zinc-700",
    danger: "border border-red-900 text-red-300 hover:bg-red-950",
  }[variant];
  return (
    <button
      type={type}
      title={title}
      disabled={disabled}
      onClick={onClick}
      className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-40 ${styles} ${className}`}
    >
      {children}
    </button>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`rounded-xl border border-zinc-800 bg-zinc-900/60 ${className}`}>{children}</div>;
}

export function Loading() {
  return <div className="py-20 text-center text-zinc-500">Cargando…</div>;
}

export function ErrorBox({ error }: { error: string }) {
  return <div className="rounded-lg border border-red-900 bg-red-950/40 p-4 text-sm text-red-300">{error}</div>;
}

export function Multiline({ text, className = "" }: { text: string; className?: string }) {
  return <div className={`whitespace-pre-line ${className}`}>{text}</div>;
}
