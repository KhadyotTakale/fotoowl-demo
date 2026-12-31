import { Icon, type IconName } from "@/components/ui";
import type { Action } from "@/lib/api";

const TOOLS: [
  "set_hero" | "make_bigger" | "swap_photo" | "remove_photo",
  string,
  IconName,
][] = [
  ["set_hero", "Main photo", "star"],
  ["make_bigger", "Bigger", "grow"],
  ["swap_photo", "Swap", "swap"],
  ["remove_photo", "Remove", "bin"],
];

/** What can be done with the photo that was clicked. */
export function PhotoTools({
  page,
  photoId,
  busy,
  onAction,
  onClose,
}: {
  page: number;
  photoId: number;
  busy: boolean;
  onAction: (action: Action) => void;
  onClose: () => void;
}) {
  return (
    <div
      role="toolbar"
      aria-label={`Photo ${photoId}`}
      className="flex animate-arrive items-center gap-1 rounded-full bg-navy p-1.5 text-surface shadow-album"
    >
      {TOOLS.map(([action, label, icon]) => (
        <button
          key={action}
          type="button"
          disabled={busy}
          onClick={() => onAction({ action, page, photo_id: photoId })}
          className="flex h-10 cursor-pointer items-center gap-2 rounded-full px-4 font-label text-sm font-medium transition hover:bg-surface/15 disabled:cursor-default disabled:opacity-50"
        >
          <Icon name={icon} />
          <span className="max-sm:sr-only">{label}</span>
        </button>
      ))}
      <button
        type="button"
        aria-label="Close"
        onClick={onClose}
        className="grid size-10 cursor-pointer place-items-center rounded-full transition hover:bg-surface/15"
      >
        <Icon name="close" />
      </button>
    </div>
  );
}
