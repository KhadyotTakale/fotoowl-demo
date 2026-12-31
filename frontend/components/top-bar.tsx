"use client";

import Link from "next/link";
import { useParams, usePathname } from "next/navigation";
import { BackendStatus } from "@/components/backend-status";
import { Icon, type IconName } from "@/components/ui";

const STEPS: [string, string, IconName][] = [
  ["", "Photos", "photos"],
  ["/people", "People", "people"],
  ["/book", "Album", "book"],
];

/** The floating bar on every screen. Inside an album it also shows the three parts of the work. */
export function TopBar() {
  const { id } = useParams<{ id?: string }>();
  const path = usePathname();
  const base = `/albums/${id}`;

  return (
    <div className="sticky top-4 z-30 mx-auto w-full max-w-7xl px-4">
      <header className="flex h-16 items-center justify-between gap-4 rounded-3xl border border-line bg-surface/85 pr-3 pl-5 shadow-card backdrop-blur-md">
        <Link
          href="/"
          className="flex items-center gap-2.5 text-lg font-semibold tracking-tight text-navy"
        >
          <span className="grid size-8 place-items-center rounded-xl bg-gold text-ink">
            <Icon name="book" />
          </span>
          <span className="max-sm:sr-only">Album Maker</span>
        </Link>
        {id ? (
          <>
            <nav aria-label="Album" className="flex gap-1">
              {STEPS.map(([end, label, icon]) => {
                const here = path === base + end;
                return (
                  <Link
                    key={label}
                    href={base + end}
                    aria-current={here ? "page" : undefined}
                    className={`flex h-10 items-center gap-2 rounded-full px-4 font-label text-sm font-medium transition ${
                      here
                        ? "bg-navy text-surface"
                        : "text-quiet hover:bg-ink/5 hover:text-ink"
                    }`}
                  >
                    <Icon name={icon} />
                    <span className="max-sm:sr-only">{label}</span>
                  </Link>
                );
              })}
            </nav>
            <Link
              href="/"
              className="flex h-10 items-center rounded-full border border-line px-4 whitespace-nowrap font-label text-sm font-semibold transition hover:border-ink/30"
            >
              New album
            </Link>
          </>
        ) : (
          <a
            href="#how"
            className="px-3 font-label text-sm font-medium text-navy hover:text-ink"
          >
            How it works
          </a>
        )}
      </header>
      <BackendStatus />
    </div>
  );
}
