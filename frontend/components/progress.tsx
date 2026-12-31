import type { AlbumStatus } from "@/lib/api";

const STEPS = [
  ["clean", "Checking and turning the photos upright"],
  ["embed", "Looking at every photo"],
  ["ceremony", "Finding the ceremony"],
  ["repeats", "Setting repeats aside"],
];

export function Progress({
  status,
  onTryAgain,
}: {
  status: AlbumStatus;
  onTryAgain: () => void;
}) {
  return (
    <section className="max-w-xl space-y-6">
      <h1 className="font-display text-4xl">Sorting your photos</h1>
      <ol aria-live="polite" className="space-y-3">
        {STEPS.map(([name, label]) => {
          const done = status.done_steps.includes(name);
          const current = status.step === name && !done;
          return (
            <li
              key={name}
              className={`flex items-center justify-between border-b border-line pb-3 ${
                done || current ? "" : "text-quiet"
              }`}
            >
              <span>{label}</span>
              <span className="text-sm text-quiet">
                {done
                  ? "Done"
                  : current
                    ? status.state === "failed"
                      ? "Stopped"
                      : "Working…"
                    : ""}
              </span>
            </li>
          );
        })}
      </ol>
      {status.state === "failed" && (
        <div className="space-y-4">
          <p role="alert" className="text-henna">
            {status.error}
          </p>
          <button
            type="button"
            onClick={onTryAgain}
            className="cursor-pointer bg-ink px-6 py-3 text-paper"
          >
            Try again
          </button>
        </div>
      )}
    </section>
  );
}
