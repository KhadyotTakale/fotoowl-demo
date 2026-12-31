"use client";

import Image from "next/image";
import Link from "next/link";
import { useState } from "react";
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

const count = (number: number, word: string) =>
  `${number} ${word}${number === 1 ? "" : "s"}`;

export function Results({
  albumId,
  photos,
  skipped,
  onMakeAlbum,
  onChange,
}: {
  albumId: string;
  photos: Photo[];
  skipped: AlbumStatus["skipped"];
  onMakeAlbum: () => void;
  onChange: (photo: Photo) => void;
}) {
  const kept = photos.filter((photo) => !photo.is_spare);
  const unsure = kept.filter((photo) => photo.needs_review).length;

  return (
    <div className="space-y-14">
      <header className="space-y-3">
        <h1 className="font-display text-5xl">Your photos, by ceremony</h1>
        <p className="text-quiet">
          {count(kept.length, "photo")} kept,{" "}
          {count(photos.length - kept.length, "repeat")} set aside
          {unsure > 0 && `, ${unsure} to check`}
        </p>
        {skipped.length > 0 && (
          <details className="text-sm text-quiet">
            <summary className="cursor-pointer">
              {count(skipped.length, "file")} skipped
            </summary>
            <ul className="mt-2 space-y-1">
              {skipped.map((file, index) => (
                <li key={index}>
                  {file.file_name}: {file.reason}
                </li>
              ))}
            </ul>
          </details>
        )}
        <div className="flex items-center gap-4 pt-3">
          <button
            type="button"
            onClick={onMakeAlbum}
            className="cursor-pointer bg-ink px-6 py-3 text-paper"
          >
            Make the album
          </button>
          <Link
            href={`/albums/${albumId}/people`}
            className="border border-line px-6 py-3"
          >
            Name the people
          </Link>
        </div>
      </header>
      {CEREMONIES.map((ceremony) => {
        const group = kept.filter((photo) => photo.ceremony === ceremony);
        if (group.length === 0) return null;
        return (
          <section key={ceremony} className="space-y-5">
            <h2 className="flex items-baseline gap-3 border-b border-line pb-3 font-display text-3xl capitalize">
              {ceremony}
              <span className="font-sans text-sm text-quiet">{group.length}</span>
            </h2>
            <ul className="flex flex-wrap gap-x-4 gap-y-8">
              {group.map((photo) => (
                <PhotoCard
                  key={photo.id}
                  albumId={albumId}
                  photo={photo}
                  spares={photos.filter(
                    (other) =>
                      other.is_spare && other.repeat_group === photo.repeat_group,
                  )}
                  onChange={onChange}
                />
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

function PhotoCard({
  albumId,
  photo,
  spares,
  onChange,
}: {
  albumId: string;
  photo: Photo;
  spares: Photo[];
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
    <li className="space-y-2">
      <Image
        unoptimized
        src={photoUrl(albumId, photo.id)}
        alt={`Photo ${photo.id}, ${photo.file_name}`}
        width={photo.width}
        height={photo.height}
        className="h-56 w-auto max-w-full object-contain"
      />
      <div className="flex items-center gap-3 text-sm">
        <select
          aria-label={`Ceremony of photo ${photo.id}`}
          value={photo.ceremony ?? ""}
          disabled={saving}
          onChange={(event) => correct(event.target.value as Ceremony)}
          className={`cursor-pointer border bg-paper px-2 py-1 capitalize ${
            photo.needs_review ? "border-henna" : "border-line"
          }`}
        >
          {CEREMONIES.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
        {photo.needs_review && <span className="text-henna">Please check</span>}
        {photo.ceremony_source === "time" && (
          <span className="text-quiet">From nearby photos</span>
        )}
        {photo.ceremony_source === "user" && (
          <span className="text-quiet">Your choice</span>
        )}
      </div>
      {spares.length > 0 && (
        <div className="flex items-center gap-2">
          {spares.map((spare) => (
            <Image
              key={spare.id}
              unoptimized
              src={photoUrl(albumId, spare.id)}
              alt={`Repeat, ${spare.file_name}`}
              width={spare.width}
              height={spare.height}
              className="h-12 w-auto opacity-70"
            />
          ))}
          <span className="text-xs text-quiet">Set aside</span>
        </div>
      )}
      {problem && (
        <p role="alert" className="text-sm text-henna">
          {problem}
        </p>
      )}
    </li>
  );
}
