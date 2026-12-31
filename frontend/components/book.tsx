"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { ArtDirector } from "@/components/art-director";
import { Chat } from "@/components/chat";
import { Spread } from "@/components/spread";
import {
  type Album,
  type Look,
  api,
  messageOf,
  runJob,
} from "@/lib/api";

function download(address: string) {
  const link = document.createElement("a");
  link.href = address;
  link.download = "album-print.zip";
  link.click();
}

export function Book({ albumId }: { albumId: string }) {
  const [album, setAlbum] = useState<Album | null>(null);
  const [looks, setLooks] = useState<Look[]>([]);
  const [problem, setProblem] = useState<string | null>(null);
  const [working, setWorking] = useState<"review" | "print" | null>(null);
  const [current, setCurrent] = useState(0);

  const load = useCallback(async () => {
    const [nextAlbum, nextLooks] = await Promise.all([
      api<Album>(`/albums/${albumId}`),
      api<Look[]>(`/albums/${albumId}/reviews`),
    ]);
    setAlbum(nextAlbum);
    setLooks(nextLooks);
  }, [albumId]);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- state is set after the request
    load().catch((error) => setProblem(messageOf(error)));
  }, [load]);

  const last = album ? album.pages.length - 1 : 0;

  useEffect(() => {
    function turn(event: KeyboardEvent) {
      if (event.target instanceof HTMLInputElement) return;
      if (event.key === "ArrowRight")
        setCurrent((now) => Math.min(now + 1, last));
      if (event.key === "ArrowLeft") setCurrent((now) => Math.max(now - 1, 0));
    }
    window.addEventListener("keydown", turn);
    return () => window.removeEventListener("keydown", turn);
  }, [last]);

  async function start(job: "review" | "print") {
    setWorking(job);
    setProblem(null);
    try {
      await runJob(albumId, job);
      if (job === "review") await load();
      else download(`/api/albums/${albumId}/print`);
    } catch (error) {
      setProblem(messageOf(error));
    } finally {
      setWorking(null);
    }
  }

  if (!album)
    return problem ? (
      <p role="alert" className="text-henna">
        {problem}
      </p>
    ) : (
      <p className="text-quiet">Opening the album</p>
    );

  const page = album.pages[Math.min(current, last)];
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-6 text-sm text-quiet">
        <Link href={`/albums/${albumId}`} className="hover:text-ink">
          Back to the photos
        </Link>
        <p aria-live="polite" className="tabular-nums">
          Page {current + 1} of {album.pages.length}
        </p>
        <div className="flex gap-3">
          <JobButton disabled={working !== null} onClick={() => start("review")}>
            {working === "review"
              ? "The art director is looking…"
              : "Ask the art director"}
          </JobButton>
          <JobButton disabled={working !== null} onClick={() => start("print")}>
            {working === "print" ? "Making print files…" : "Print files"}
          </JobButton>
        </div>
      </div>
      {problem && (
        <p role="alert" className="text-henna">
          {problem}
        </p>
      )}
      <div className="overflow-hidden shadow-[0_18px_50px_-18px_rgb(0_0_0/0.35)]">
        <div
          key={`${current}-${album.version}`}
          className="motion-safe:animate-[turn_420ms_ease-out]"
        >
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
      <Chat
        albumId={albumId}
        page={page.page}
        canUndo={album.version > 1}
        locked={working !== null}
        onChange={async (changed) => {
          await load();
          if (changed) setCurrent(changed - 1);
        }}
      />
      <ArtDirector
        albumId={albumId}
        looks={looks.filter((look) => look.page === page.page)}
      />
    </div>
  );
}

function JobButton({
  disabled,
  onClick,
  children,
}: {
  disabled: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      className="cursor-pointer border border-line px-4 py-2 text-ink disabled:cursor-default disabled:opacity-60"
    >
      {children}
    </button>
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
