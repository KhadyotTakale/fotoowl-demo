"use client";

import Image from "next/image";
import type { Look } from "@/lib/api";

/** What the art director saw on one page: every look, with its score and reason. */
export function ArtDirector({
  albumId,
  looks,
}: {
  albumId: string;
  looks: Look[];
}) {
  if (looks.length === 0) return null;
  return (
    <section className="space-y-4 border-t border-line pt-6">
      <h2 className="font-display text-2xl">What the art director saw</h2>
      <ol className="grid gap-6 md:grid-cols-3">
        {looks.map((look) => (
          <li key={look.look} className="space-y-2">
            <Image
              unoptimized
              src={`/api/albums/${albumId}/reviews/${look.picture}`}
              alt={`Page ${look.page}, look ${look.look}`}
              width={1800}
              height={600}
              className={`h-auto w-full border-2 ${
                look.kept ? "border-henna" : "border-line"
              }`}
            />
            <p className="flex items-baseline gap-3">
              <span className="font-display text-xl tabular-nums">
                {look.score}/10
              </span>
              {look.kept && <span className="text-sm text-henna">Kept</span>}
            </p>
            <p className="text-sm text-quiet">{look.reason}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
