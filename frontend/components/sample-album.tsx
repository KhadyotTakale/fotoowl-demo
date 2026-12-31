"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { CreditLine } from "@/components/credit-line";
import { Spread } from "@/components/spread";
import { Icon, look } from "@/components/ui";
import { type Album, type Sample, api } from "@/lib/api";

const SECONDS = 4;

/** A finished album on the first screen. Hidden until the sample was made once. */
export function SampleAlbum() {
  const [sample, setSample] = useState<Sample | null>(null);
  const [album, setAlbum] = useState<Album | null>(null);
  const [current, setCurrent] = useState(0);

  useEffect(() => {
    let active = true;
    async function load() {
      const found = await api<Sample>("/sample");
      if (!found.album_id) return;
      const made = await api<Album>(`/albums/${found.album_id}`);
      if (!active) return;
      setSample(found);
      setAlbum(made);
    }
    load().catch(() => null);
    return () => {
      active = false;
    };
  }, []);

  const pages = album?.pages.length ?? 0;
  useEffect(() => {
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (pages < 2 || still) return;
    const timer = setInterval(
      () => setCurrent((now) => (now + 1) % pages),
      SECONDS * 1000,
    );
    return () => clearInterval(timer);
  }, [pages]);

  if (!album || !sample) return null;
  const page = album.pages[current];
  return (
    <section
      aria-label="A finished sample album"
      className="animate-arrive pb-24"
    >
      <Link
        href={`/albums/${album.album_id}/book`}
        aria-label="Open the finished sample album"
        className={`${look.card} block p-3 shadow-album sm:p-5`}
      >
        <div className="overflow-hidden rounded-xl">
          <div key={page.page} className="animate-turn">
            <Spread albumId={album.album_id} page={page} />
          </div>
        </div>
      </Link>
      <div className="mt-5 flex flex-wrap items-center justify-between gap-4 px-2">
        <CreditLine credit={sample.credit} />
        <Link
          href={`/albums/${album.album_id}/book`}
          className={`${look.text} flex items-center gap-2`}
        >
          Open this album <Icon name="arrow" className="size-3.5" />
        </Link>
      </div>
    </section>
  );
}
