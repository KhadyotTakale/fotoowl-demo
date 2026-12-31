"use client";

import Image from "next/image";
import { useState } from "react";
import { Problem, look } from "@/components/ui";
import { UpdateBar } from "@/components/update-bar";
import {
  type AlbumStatus,
  CEREMONIES,
  type Ceremony,
  type Photo,
  api,
  messageOf,
  photoUrl,
  sendJson,
} from "@/lib/api";

type Filter = Ceremony | "all" | "check" | "repeats";

export function Results({
  albumId,
  photos,
  skipped,
  outdated,
  onUpdateAlbum,
  onChange,
}: {
  albumId: string;
  photos: Photo[];
  skipped: AlbumStatus["skipped"];
  outdated: boolean;
  onUpdateAlbum: () => void;
  onChange: (photo: Photo) => void;
}) {
  const [filter, setFilter] = useState<Filter>("all");
  const [changed, setChanged] = useState(false);
  const kept = photos.filter((photo) => !photo.is_spare);

  const groups: [Filter, string, Photo[]][] = [
    ["all", "All photos", kept],
    ["check", "Please check", kept.filter((photo) => photo.needs_review)],
    ...CEREMONIES.map((name): [Filter, string, Photo[]] => [
      name,
      name,
      kept.filter((photo) => photo.ceremony === name),
    ]),
    ["repeats", "Repeats", photos.filter((photo) => photo.is_spare)],
  ];
  const shown = groups.find(([name]) => name === filter)?.[2] ?? kept;

  return (
    <div className="space-y-8">
      <header className="space-y-3">
        <h1 className="text-4xl font-semibold tracking-[-0.03em] md:text-[54px] md:leading-tight">
          Your photos, sorted
        </h1>
        <p className="max-w-2xl text-lg text-quiet">
          If a photo is in the wrong ceremony, choose the right one below it.
          Repeats stay out of the album.
        </p>
      </header>
      <div role="group" aria-label="Show" className="flex flex-wrap gap-2">
        {groups
          .filter(([name, , list]) => name === "all" || list.length > 0)
          .map(([name, label, list]) => (
            <button
              key={name}
              type="button"
              aria-pressed={filter === name}
              onClick={() => setFilter(name)}
              className={`h-10 cursor-pointer rounded-full border px-4 font-label text-sm font-medium transition first-letter:uppercase ${
                filter === name
                  ? "border-ink bg-ink text-surface"
                  : "border-line bg-surface text-quiet hover:border-ink/30 hover:text-ink"
              }`}
            >
              {label}
              <span className="ml-2 tabular-nums opacity-60">{list.length}</span>
            </button>
          ))}
      </div>
      <ul className="grid grid-cols-2 gap-x-4 gap-y-7 sm:grid-cols-3 lg:grid-cols-5">
        {shown.map((photo) => (
          <PhotoCard
            key={photo.id}
            albumId={albumId}
            photo={photo}
            onChange={(next) => {
              onChange(next);
              setChanged(true);
            }}
          />
        ))}
      </ul>
      {skipped.length > 0 && (
        <details className={`${look.card} px-6 py-4 text-quiet`}>
          <summary className="cursor-pointer">
            {skipped.length} file{skipped.length === 1 ? " was" : "s were"} left
            out
          </summary>
          <ul className="mt-3 space-y-1 text-sm">
            {skipped.map((file, index) => (
              <li key={index}>
                {file.file_name}: {file.reason}
              </li>
            ))}
          </ul>
        </details>
      )}
      {(changed || outdated) && (
        <UpdateBar
          albumId={albumId}
          text="Your correction is saved."
          onUpdate={onUpdateAlbum}
        />
      )}
    </div>
  );
}

function PhotoCard({
  albumId,
  photo,
  onChange,
}: {
  albumId: string;
  photo: Photo;
  onChange: (photo: Photo) => void;
}) {
  const [saving, setSaving] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  async function correct(ceremony: Ceremony) {
    setSaving(true);
    setProblem(null);
    try {
      onChange(
        await api<Photo>(
          `/albums/${albumId}/photos/${photo.id}`,
          sendJson("PATCH", { ceremony }),
        ),
      );
    } catch (error) {
      setProblem(messageOf(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <li className="space-y-3">
      <Image
        unoptimized
        src={photoUrl(albumId, photo.id)}
        alt={`Photo ${photo.id}, ${photo.file_name}`}
        width={photo.width}
        height={photo.height}
        className="aspect-square w-full rounded-2xl object-cover object-[50%_25%]"
      />
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <select
          aria-label={`Ceremony of photo ${photo.id}`}
          value={photo.ceremony ?? ""}
          disabled={saving}
          onChange={(event) => correct(event.target.value as Ceremony)}
          className={`h-9 cursor-pointer rounded-full border bg-surface px-3 font-label text-sm font-medium capitalize ${
            photo.needs_review ? "border-gold bg-gold-soft/30" : "border-line"
          }`}
        >
          {CEREMONIES.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
        {photo.needs_review && <span className="text-earth">Please check</span>}
        {photo.ceremony_source === "user" && (
          <span className="text-quiet">Your choice</span>
        )}
      </div>
      <Problem>{problem}</Problem>
    </li>
  );
}
