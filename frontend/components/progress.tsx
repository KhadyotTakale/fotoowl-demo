import Image from "next/image";
import Link from "next/link";
import { Button, Icon, look } from "@/components/ui";
import { type AlbumStatus, type Photo, photoUrl } from "@/lib/api";

const STEPS: Record<string, string> = {
  clean: "Checking the photos",
  embed: "Looking at every photo",
  ceremony: "Finding each ceremony",
  repeats: "Setting repeats aside",
  faces: "Finding faces, so none is cut",
  people: "Seeing who is who",
  build: "Designing the pages",
};
const NAMES = Object.keys(STEPS);

export function Progress({
  albumId,
  status,
  photos,
  onTryAgain,
}: {
  albumId: string;
  status: AlbumStatus;
  photos: Photo[];
  onTryAgain: () => void;
}) {
  const done = status.done_steps.length;
  const failed = status.state === "failed";
  const label = status.step
    ? (STEPS[status.step] ?? "Working on your album")
    : "Waiting for another album to finish";
  const badPhotos = failed && status.step === "clean"; // the same files would fail again
  const share = Math.max(6, Math.round((done / NAMES.length) * 100));

  return (
    <section className="space-y-8 pt-6">
      <header className="mx-auto max-w-2xl space-y-7 text-center">
        <h1 className="text-4xl font-semibold tracking-[-0.03em] md:text-[54px] md:leading-tight">
          {badPhotos
            ? "These photos did not work"
            : failed
              ? "Something went wrong"
              : "Making your album"}
        </h1>
        {failed ? (
          <div className="space-y-6">
            <p role="alert" className="text-lg text-quiet">
              {status.error}
            </p>
            {badPhotos ? (
              <Link href="/" className={look.primary}>
                Choose other photos
              </Link>
            ) : (
              <Button kind="primary" onClick={onTryAgain}>
                Try again
              </Button>
            )}
          </div>
        ) : (
          <div className={`${look.card} flex items-center gap-4 p-5 text-left`}>
            <span className="grid size-11 shrink-0 place-items-center rounded-full bg-gold-soft/60 text-earth">
              <Icon name="spark" className="size-5" />
            </span>
            <div className="min-w-0 flex-1 space-y-2.5">
              <p className="flex justify-between gap-4 font-semibold">
                <span aria-live="polite">{label}</span>
                <span className="font-normal text-quiet tabular-nums">
                  {Math.min(done + 1, NAMES.length)} / {NAMES.length}
                </span>
              </p>
              <div className="h-1.5 overflow-hidden rounded-full bg-ink/8">
                <div
                  className="h-full rounded-full bg-gold transition-[width] duration-700"
                  style={{ width: `${share}%` }}
                />
              </div>
            </div>
          </div>
        )}
      </header>
      <ul className="grid grid-cols-4 gap-2 sm:grid-cols-6 lg:grid-cols-9">
        {photos.map((photo, index) => (
          <li
            key={photo.id}
            className={`relative animate-arrive overflow-hidden rounded-xl transition-opacity duration-700 ${
              photo.is_spare ? "opacity-30" : ""
            }`}
            style={{ animationDelay: `${Math.min(index * 18, 700)}ms` }}
          >
            <Image
              unoptimized
              src={photoUrl(albumId, photo.id)}
              alt=""
              width={photo.width}
              height={photo.height}
              className="aspect-square w-full object-cover object-[50%_25%]"
            />
            {photo.ceremony && !photo.is_spare && (
              <span className="absolute bottom-1.5 left-1.5 animate-arrive rounded-full bg-surface/90 px-2 py-0.5 font-label text-[11px] font-semibold capitalize">
                {photo.ceremony}
              </span>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
