"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Spread } from "@/components/spread";
import { type Album, api, messageOf } from "@/lib/api";

export function Book({ albumId }: { albumId: string }) {
  const [album, setAlbum] = useState<Album | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [current, setCurrent] = useState(0);

  useEffect(() => {
    let active = true;
    api<Album>(`/albums/${albumId}`)
      .then((found) => active && setAlbum(found))
      .catch((error) => active && setProblem(messageOf(error)));
    return () => {
      active = false;
    };
  }, [albumId]);

  const last = album ? album.pages.length - 1 : 0;

  useEffect(() => {
    function turn(event: KeyboardEvent) {
      if (event.target instanceof HTMLInputElement) return;
      if (event.key === "ArrowRight") setCurrent((now) => Math.min(now + 1, last));
      if (event.key === "ArrowLeft") setCurrent((now) => Math.max(now - 1, 0));
    }
    window.addEventListener("keydown", turn);
    return () => window.removeEventListener("keydown", turn);
  }, [last]);

  if (problem)
    return (
      <p role="alert" className="text-henna">
        {problem}
      </p>
    );
  if (!album) return <p className="text-quiet">Opening the album</p>;

  const page = album.pages[current];
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between text-sm text-quiet">
        <Link href={`/albums/${albumId}`} className="hover:text-ink">
          Back to the photos
        </Link>
        <p aria-live="polite" className="tabular-nums">
          Page {current + 1} of {album.pages.length}
        </p>
      </div>
      <div className="overflow-hidden shadow-[0_18px_50px_-18px_rgb(0_0_0/0.35)]">
        <div key={current} className="motion-safe:animate-[turn_420ms_ease-out]">
          <Spread albumId={albumId} page={page} />
        </div>
      </div>
      <div className="flex items-center gap-4">
        <TurnButton
          label="Previous page"
          sign="←"
          disabled={current === 0}
          onClick={() => setCurrent(current - 1)}
        />
        <ol className="flex flex-1 gap-2 overflow-x-auto p-1">
          {album.pages.map((item, index) => (
            <li key={item.page} className="w-28 shrink-0">
              <button
                type="button"
                aria-label={`Go to page ${item.page}`}
                aria-current={index === current ? "page" : undefined}
                onClick={() => setCurrent(index)}
                className={`block w-full cursor-pointer border ${
                  index === current ? "border-ink" : "border-line"
                }`}
              >
                <Spread albumId={albumId} page={item} />
              </button>
            </li>
          ))}
        </ol>
        <TurnButton
          label="Next page"
          sign="→"
          disabled={current === last}
          onClick={() => setCurrent(current + 1)}
        />
      </div>
    </div>
  );
}

function TurnButton({
  label,
  sign,
  disabled,
  onClick,
}: {
  label: string;
  sign: string;
  disabled: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className="size-11 shrink-0 cursor-pointer border border-line text-lg disabled:cursor-default disabled:opacity-30"
    >
      {sign}
    </button>
  );
}
