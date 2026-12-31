import Image from "next/image";
import { type AlbumPage, type Box, photoUrl } from "@/lib/api";

// One album page is a full spread, in inches. The backend decides every position.
const WIDTH = 36;
const HEIGHT = 12;

const place = (box: Box) => ({
  left: `${(box.x / WIDTH) * 100}%`,
  top: `${(box.y / HEIGHT) * 100}%`,
  width: `${(box.w / WIDTH) * 100}%`,
  height: `${(box.h / HEIGHT) * 100}%`,
});

export function Spread({
  albumId,
  page,
  fold = true,
  size = "image",
  picked,
  onPick,
}: {
  albumId: string;
  page: AlbumPage;
  fold?: boolean;
  size?: "image" | "original";
  picked?: number | null;
  onPick?: (photoId: number) => void;
}) {
  // Text sizes follow the page width, so the screen and the print look the same.
  const titleSize = page.text.w >= 10 ? 3.4 : page.text.w >= 7 ? 2.5 : 1.9;

  return (
    <div
      data-page={page.page}
      className="@container relative aspect-[3/1] w-full overflow-hidden bg-white"
    >
      {page.placements.map(({ photo_id, box, crop }) => (
        <div
          key={photo_id}
          className="absolute overflow-hidden"
          style={place(box)}
        >
          <Image
            unoptimized
            loading="eager"
            src={photoUrl(albumId, photo_id, size)}
            alt={`Photo ${photo_id}`}
            width={1024}
            height={1024}
            className="absolute max-w-none"
            style={{
              width: `${100 / crop.w}%`,
              height: `${100 / crop.h}%`,
              left: `${(-crop.x / crop.w) * 100}%`,
              top: `${(-crop.y / crop.h) * 100}%`,
            }}
          />
          {onPick && (
            <button
              type="button"
              aria-label={`Change photo ${photo_id}`}
              aria-pressed={picked === photo_id}
              onClick={() => onPick(photo_id)}
              className={`absolute inset-0 cursor-pointer transition focus-visible:-outline-offset-4 ${
                picked === photo_id
                  ? "ring-4 ring-gold ring-inset"
                  : "hover:bg-ink/5 hover:ring-2 hover:ring-gold hover:ring-inset"
              }`}
            />
          )}
        </div>
      ))}
      {page.title && (
        <div className="absolute flex items-end" style={place(page.text)}>
          <h2
            className="font-album leading-[1.12] text-balance"
            style={{ color: page.colour, fontSize: `${titleSize}cqw` }}
          >
            {page.title}
          </h2>
        </div>
      )}
      {fold && (
        <div
          aria-hidden
          className="pointer-events-none absolute inset-y-0 left-1/2 w-[3%] -translate-x-1/2 bg-linear-to-r from-transparent via-black/15 to-transparent"
        />
      )}
    </div>
  );
}
