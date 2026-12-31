import type { ComponentProps, ReactNode } from "react";

/** The looks shared by buttons and links. Gold is only for the main action of a screen. */
export const look = {
  primary:
    "inline-flex h-12 cursor-pointer items-center justify-center gap-2.5 rounded-full bg-gold px-6 font-label text-sm font-semibold text-ink transition hover:brightness-95 active:scale-[0.98] disabled:cursor-default disabled:opacity-50",
  secondary:
    "inline-flex h-12 cursor-pointer items-center justify-center gap-2.5 rounded-full border border-line bg-surface px-6 font-label text-sm font-semibold text-ink transition hover:border-ink/30 active:scale-[0.98] disabled:cursor-default disabled:opacity-50",
  text: "cursor-pointer border-b border-ink/25 pb-0.5 font-label text-sm font-medium text-ink transition hover:border-ink disabled:cursor-default disabled:opacity-50",
  card: "rounded-3xl border border-line bg-surface shadow-card",
  chip: "inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1.5 font-label text-xs font-medium text-quiet",
  micro: "font-label text-xs font-medium uppercase tracking-[0.12em]",
};

const PATHS = {
  arrow: "M5 12h14M13 6l6 6-6 6",
  back: "M19 12H5M11 6l-6 6 6 6",
  upload: "M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3",
  download: "M12 4v12M7 11l5 5 5-5M4 20h16",
  undo: "M9 14 4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3",
  spark: "M12 3l1.9 5.6L19.5 10.5 13.9 12.4 12 18l-1.9-5.6L4.5 10.5l5.6-1.9zM19 16v4M17 18h4",
  check: "M5 12.5l4.5 4.5L19 7.5",
  close: "M6 6l12 12M18 6L6 18",
  star: "M12 4l2.5 5.1 5.6.8-4 4 .9 5.6-5-2.7-5 2.7.9-5.6-4-4 5.6-.8z",
  grow: "M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7",
  swap: "M4 8h14M14 4l4 4-4 4M20 16H6M10 12l-4 4 4 4",
  bin: "M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13",
  photos: "M4 5h16v14H4zM4 16l5-5 4 4 2-2 5 5M15.5 9.5h.01",
  people:
    "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M16 4.5a3.5 3.5 0 0 1 0 6.4M18 14.5c1.9.9 3 2.9 3 5.5",
  book: "M12 6c-2-1.5-5-2-8-2v14c3 0 6 .5 8 2 2-1.5 5-2 8-2V4c-3 0-6 .5-8 2zM12 6v14",
};

export type IconName = keyof typeof PATHS;

export function Icon({
  name,
  className = "size-4",
}: {
  name: IconName;
  className?: string;
}) {
  return (
    <svg
      aria-hidden
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
    >
      <path d={PATHS[name]} />
    </svg>
  );
}

export function Button({
  kind = "secondary",
  className = "",
  ...rest
}: ComponentProps<"button"> & { kind?: "primary" | "secondary" | "text" }) {
  return (
    <button type="button" className={`${look[kind]} ${className}`} {...rest} />
  );
}

export function Problem({ children }: { children: ReactNode }) {
  if (!children) return null;
  return (
    <p
      role="alert"
      className="rounded-2xl border border-danger/20 bg-danger/5 px-5 py-3 text-danger"
    >
      {children}
    </p>
  );
}
