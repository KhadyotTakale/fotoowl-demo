"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Spread } from "@/components/spread";
import { look } from "@/components/ui";
import { type AlbumCard, api } from "@/lib/api";

/** The user's own albums, so closing the tab never loses one. */
export function MyAlbums() {
  const [albums, setAlbums] = useState<AlbumCard[]>([]);

  useEffect(() => {
    api<AlbumCard[]>("/albums")
      .then(setAlbums)
      .catch(() => null);
  }, []);

  if (albums.length === 0) return null;
  return (
    <section aria-label="Your albums" className="animate-arrive pb-24">
      <h2 className="text-2xl font-semibold tracking-[-0.01em]">Your albums</h2>
      <ul className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {albums.map((album) => (
          <li key={album.album_id}>
            <Link
              href={`/albums/${album.album_id}${album.first_page ? "/book" : ""}`}
              className={`${look.card} block p-3 transition hover:border-gold`}
            >
              <div className="aspect-[3/1] overflow-hidden rounded-xl bg-ink/5">
                {album.first_page && (
                  <Spread albumId={album.album_id} page={album.first_page} />
                )}
              </div>
              <p className="px-1 pt-3 text-sm text-quiet">
                {album.first_page
                  ? `${album.photos} photos, ${album.pages} pages`
                  : "Still being made"}
              </p>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
