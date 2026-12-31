import Image from "next/image";
import { look as styles } from "@/components/ui";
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
    <section className={`${styles.card} space-y-6 p-7`}>
      <header className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-2xl font-semibold tracking-[-0.01em]">
          What the art director saw
        </h2>
        <p className="text-sm text-quiet">
          Scores are the AI&rsquo;s opinion, out of 10
        </p>
      </header>
      <ol className="grid gap-6 md:grid-cols-3">
        {looks.map((look) => (
          <li key={look.look} className="space-y-3">
            <Image
              unoptimized
              src={`/api/albums/${albumId}/reviews/${look.picture}`}
              alt={`Page ${look.page}, look ${look.look}`}
              width={1800}
              height={600}
              className={`h-auto w-full rounded-lg ring-2 ${
                look.kept ? "ring-gold" : "ring-line"
              }`}
            />
            <p className="flex items-center gap-3">
              <span className="text-xl font-semibold tabular-nums">
                {look.score}
              </span>
              {look.kept && (
                <span className={`${styles.chip} bg-gold-soft/40 text-ink`}>
                  Kept
                </span>
              )}
            </p>
            <p className="leading-6 text-quiet">{look.reason}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}
